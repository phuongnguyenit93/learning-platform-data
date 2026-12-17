# Kết nối nguồn, xử lý và đích theo hợp đồng dữ liệu

Một streaming pipeline thường được vẽ thành ba khối: nguồn, bộ xử lý và đích. Nhưng ba khối kết nối thành công chưa chứng minh kết quả đúng. Nguồn có thể phát lại một bản ghi, bộ xử lý có thể hiểu nhầm bản ghi snapshot là sự kiện mới, còn đích có thể dùng phép thêm dòng cho một tập dữ liệu cần cập nhật theo khóa.

Hợp đồng dữ liệu mô tả điều mỗi bên cung cấp, điều mỗi bên được phép giả định và cách xử lý khi giả định không còn đúng. Nó nối ý nghĩa dữ liệu với cách truyền, biến đổi, lưu trữ và vận hành. Trong kỹ thuật dữ liệu, đây là cơ sở để xây luồng có thể kiểm tra chất lượng, truy vết, phục hồi và thay đổi có kiểm soát.

Sau bài học, bạn có thể:

- Chuyển yêu cầu nghiệp vụ thành hợp đồng cho nguồn, phép biến đổi và đích.
- Phân biệt schema với ngữ nghĩa sự kiện, khóa, thứ tự và thời gian.
- Chọn cách ghi append, upsert hoặc delete phù hợp với đầu ra.
- Giải thích điều kiện cần cho retry, checkpoint và kết quả không bị nhân đôi.
- Thiết kế kiểm tra hợp đồng, đường xử lý lỗi và trình tự nâng cấp tương thích.

## 1. Hợp đồng là lời hứa có điều kiện và có người chịu trách nhiệm

Schema trả lời “bản ghi có những trường và kiểu nào?”. Một hợp đồng đầy đủ còn trả lời:

- Bản ghi đại diện cho một sự kiện, một ảnh trạng thái hay một phần chênh lệch?
- Key nhận diện thực thể hay nhận diện lần thay đổi?
- Thời gian trong bản ghi là thời điểm nghiệp vụ, thay đổi ở nguồn hay thời điểm thu thập?
- Bản ghi trùng, đến muộn, đổi thứ tự hoặc bị xóa được diễn giải thế nào?
- Khi nào dữ liệu được coi là đã ghi thành công và có thể phục hồi từ đâu?
- Ai sửa lỗi nguồn, ai quản lý phép biến đổi, ai xác nhận đầu ra đủ dùng?

Ví dụ, hai bản ghi sau có thể cùng schema:

```json
{"shipment_id":"S17","count":1}
{"shipment_id":"S17","count":1}
```

Nếu `count` là “thêm một lần quét”, cộng cả hai có thể đúng khi đó là hai sự kiện khác nhau. Nếu `count` là “số kiện hiện có”, cộng cả hai tạo kết quả sai. Nếu bản ghi thứ hai là retry của bản ghi thứ nhất, ngay cả cách diễn giải sự kiện cũng cần chống trùng.

Không có kiểu `integer` hay nút nối nào tự trả lời câu hỏi này.

### 1.1 Ba ranh giới cần mô tả

| Ranh giới | Bên cung cấp phải nói rõ | Bên nhận phải thực hiện |
| --- | --- | --- |
| Nguồn → bộ thu thập | Ngữ nghĩa dữ liệu, khóa, thay đổi và quyền truy cập | Thu thập đúng phạm vi, giữ metadata, phát hiện gián đoạn |
| Đầu vào → bộ xử lý | Schema, thời gian, thứ tự, khả năng đọc lại | Giải mã, xác thực, biến đổi và phân loại lỗi |
| Bộ xử lý → đích | Dạng kết quả, khóa ghi, cập nhật/xóa, phiên bản | Ghi theo ngữ nghĩa đã chọn và trả xác nhận đủ tin cậy |

Một pipeline nhiều tầng có thể có hợp đồng cho từng ranh giới và một hợp đồng đầu cuối. Các hợp đồng cục bộ phải ghép được với nhau.

Ví dụ, đầu vào cho phép phát lại nhưng đích không có cách nhận diện bản sao thì đầu cuối chưa đáp ứng mục tiêu “retry không làm tăng số kiện”. Đầu vào có lệnh xóa nhưng đích chỉ hỗ trợ thêm dòng thì cần một mô hình biểu diễn xóa hoặc một tầng materialize thích hợp.

### 1.2 Các phần tối thiểu của hợp đồng

| Nhóm | Nội dung cần ghi |
| --- | --- |
| Danh tính | Tên luồng, phiên bản hợp đồng, chủ sở hữu và người dùng |
| Cấu trúc | Định dạng, kiểu, trường bắt buộc, null và đơn vị |
| Ngữ nghĩa | Grain, khóa, loại thay đổi, quy tắc xóa và ý nghĩa thời gian |
| Hành vi truyền | Trùng, thứ tự, partition, giới hạn kích thước và tốc độ |
| Biến đổi | Mapping, lọc, làm giàu, đầu ra và các bất biến |
| Đích | Khóa ghi, append/upsert/delete, giao dịch và cơ chế retry |
| Chất lượng | Điều kiện chấp nhận, cách ly và ngưỡng cần can thiệp |
| Phục hồi | Tiến độ, checkpoint, nguồn đọc lại và phạm vi dữ liệu giữ |
| Thay đổi | Kiểm tra tương thích, triển khai, ngừng phiên bản và quay lui |

Không nhất thiết đưa tất cả vào một file khổng lồ. Có thể tham chiếu schema, tài liệu ngữ nghĩa và runbook từ một định danh hợp đồng có phiên bản. Điều cần tránh là các tài liệu mâu thuẫn hoặc không biết phiên bản nào đang được triển khai.

## 2. Tình huống xuyên suốt: theo dõi trạng thái kiện giao hàng

Một hệ thống quản lý kho, gọi tắt là WMS, lưu bảng `shipments`. Nhóm dữ liệu cần cung cấp:

1. Lịch sử quan sát trạng thái để đối chiếu và điều tra.
2. Bảng hiện hành để tra cứu trạng thái mới nhất của từng kiện.
3. Chỉ số vận hành về độ trễ và số bản ghi không đáp ứng hợp đồng.

Đây là tình huống học tập độc lập. Các dữ kiện sau là giả định thiết kế của bài, không phải tính năng tự có của mọi nguồn CDC.

### 2.1 Hợp đồng của nguồn WMS

- Một hàng đại diện cho một kiện trong một tenant.
- Khóa nghiệp vụ là `source_system + tenant_id + shipment_id`.
- `entity_version` là số nguyên dương, tăng khi một thay đổi logic được chấp nhận.
- Cập nhật trạng thái và tăng version được ghi trong cùng giao dịch nguồn.
- Mỗi version của một kiện chỉ có một nội dung hợp lệ.
- Nguồn giữ ảnh đầy đủ các trường thuộc hợp đồng.
- Xóa logic dùng `is_deleted=true`, đồng thời tăng version; không xóa vật lý tùy ý.
- Snapshot ban đầu là quan sát trạng thái tại điểm chụp; nó không có nghĩa kiện vừa được tạo lúc connector chạy.

Một connector không tự tạo ra các bảo đảm nghiệp vụ này. Nhóm sở hữu nguồn phải triển khai và xác nhận chúng. Nếu nguồn không có version đáng tin cậy, thiết kế cần một cơ chế khác, chẳng hạn thứ tự từ log nguồn với phạm vi so sánh rõ ràng; không tự lấy thời gian nhận làm version.

### 2.2 Kiến trúc đề xuất

```mermaid
flowchart LR
    DB[(WMS shipments)] --> CDC[Bộ thu thập thay đổi]
    CDC --> RAW[Luồng raw có metadata nguồn]
    RAW --> N[Chuẩn hóa và kiểm tra hợp đồng]
    N --> OBS[Bảng quan sát đã chuẩn hóa]
    N --> Q[Vùng cách ly có lý do lỗi]
    OBS --> M[Bộ dựng trạng thái]
    M --> CUR[Bảng shipment_current]
    RAW --> A[Archive và bằng chứng phạm vi]
    N --> MET[Chỉ số chất lượng và tiến độ]
    M --> MET
```

Trong một triển khai, Kafka có thể vận chuyển luồng raw, Spark xử lý và các bảng lakehouse lưu lịch sử cùng trạng thái. Công cụ cụ thể phải được chọn theo khả năng thực tế của connector và sink.

Bảng quan sát là một ranh giới bền vững hữu ích: dữ liệu đã được chuẩn hóa được công bố trước, sau đó mỗi đầu ra được xây dựng từ cùng hợp đồng. Cách này giảm việc một hàm xử lý phải coi nhiều đích độc lập như một giao dịch chung. Nó vẫn cần cơ chế chống ghi trùng và công bố thành công cho chính bảng quan sát.

### 2.3 Hai đầu ra có grain khác nhau

| Đầu ra | Grain | Khóa logic | Cách thay đổi |
| --- | --- | --- | --- |
| `shipment_observations` | Một version quan sát của một kiện | `event_id` | Chỉ thêm quan sát mới hợp lệ |
| `shipment_current` | Một kiện | Khóa nghiệp vụ | Thay thế khi version cao hơn; ghi dấu xóa |
| `shipment_quarantine` | Một lỗi xử lý gắn với bản ghi và lần kiểm tra | Định danh lỗi được thiết kế riêng | Ghi bằng chứng, theo dõi xử lý |

“Chỉ thêm” ở bảng quan sát nói về tập quan sát logic. Retry vẫn có thể đưa cùng quan sát tới nhiều lần; cách ghi phải ngăn tạo nhiều bản sao logic.

Bảng raw có thể lưu mỗi lần giao nhận cùng vị trí vận chuyển để điều tra retry. Nó khác bảng quan sát đã khử trùng. Không gọi cả hai là “một dòng cho mỗi sự kiện” nếu chưa phân biệt sự kiện với lần giao nhận.

## 3. Định nghĩa bản ghi chuẩn trước khi viết phép nối

Giả sử bộ chuẩn hóa xuất bản ghi sau:

```json
{
  "contract_version": 1,
  "event_id": "wms|T01|S17|3",
  "source_system": "wms",
  "tenant_id": "T01",
  "shipment_id": "S17",
  "entity_version": 3,
  "operation": "UPSERT",
  "capture_mode": "change",
  "source_changed_at": "2026-11-12T08:03:00Z",
  "ingested_at": "2026-11-12T08:03:04Z",
  "payload": {
    "status": "DELIVERED",
    "destination_zone": "Z2",
    "promised_at": "2026-11-12T12:00:00Z"
  }
}
```

Đây là envelope chuẩn do bài thiết kế, không phải định dạng gốc của một connector cụ thể.

### 3.1 Ý nghĩa các trường

| Trường | Quy tắc |
| --- | --- |
| `contract_version` | Xác định hợp đồng chuẩn hóa; khác phiên bản thực thể |
| `event_id` | Định danh ổn định của một version logic |
| `source_system`, `tenant_id`, `shipment_id` | Tạo khóa thực thể, không bỏ tenant |
| `entity_version` | Thứ tự thay đổi của cùng thực thể theo hợp đồng nguồn |
| `operation` | `UPSERT` hoặc `DELETE` |
| `capture_mode` | `snapshot` hoặc `change`; phục vụ diễn giải và đối soát |
| `source_changed_at` | Thời điểm nguồn ghi thay đổi logic, chuẩn hóa UTC |
| `ingested_at` | Thời điểm hạ tầng thu thập nhận bản ghi |
| `payload` | Ảnh đầy đủ của các thuộc tính khi UPSERT; null khi DELETE |

Trong ví dụ, định danh dạng ghép dùng dấu `|`. Một hệ thống thật phải quy định escape hoặc mã hóa thành phần để tránh hai bộ giá trị khác nhau tạo cùng chuỗi. Không cho phép mã chứa dấu phân cách rồi ghép tùy ý.

Metadata vận chuyển, như cluster, topic, partition và offset, được lưu cùng bản ghi raw và lineage. Nó không thay thế khóa nghiệp vụ. Cùng sự kiện được đưa sang một topic khác có thể nhận offset mới.

### 3.2 Null, vắng trường và chuỗi rỗng là ba ý nghĩa khác nhau

Hợp đồng quy định:

- UPSERT phải có object `payload`, chứa `status` hợp lệ.
- `promised_at=null` nghĩa là chưa có thời gian hẹn; không tự điền ngày hiện tại.
- Thiếu `promised_at` trong contract v1 là lỗi cấu trúc, trừ khi quy tắc đọc phiên bản khác đã mô tả rõ cách chuyển đổi.
- Chuỗi `""` không phải giá trị timestamp và không được đổi âm thầm thành một ngày giả.
- DELETE có `payload=null`, nhưng vẫn phải có khóa, version và metadata bắt buộc.

Dùng một phép cast trả null cho mọi lỗi sẽ làm lẫn “nguồn chưa biết thời gian hẹn” với “nguồn gửi thời gian sai”. Bộ xử lý cần giữ khả năng phân biệt hai trường hợp.

### 3.3 Schema kỹ thuật và điều kiện ngữ nghĩa

Một schema có thể bắt buộc `entity_version` là integer. Quy tắc ngữ nghĩa còn yêu cầu nó dương và không có hai nội dung khác nhau cho cùng version của cùng kiện.

Tương tự, schema có thể chấp nhận `status` là string, nhưng hợp đồng v1 chỉ cho phép:

```text
CREATED, IN_TRANSIT, DELIVERED, CANCELLED
```

Một giá trị mới `RETURNED` vẫn là string. Nó có thể vượt qua kiểm tra kiểu nhưng làm hỏng một biểu đồ chỉ biết bốn trạng thái. Kiểm tra schema không thay kiểm tra ý nghĩa và người dùng đầu ra.

## 4. Nối nguồn với bộ xử lý: hiểu đúng giao diện nguồn

### 4.1 Sự kiện nghiệp vụ và thay đổi hàng dữ liệu

Một sự kiện `ShipmentDelivered` thể hiện một sự kiện nghiệp vụ đã được định nghĩa. Một thay đổi CDC ở bảng `shipments` thể hiện hàng dữ liệu đã đổi. Có thể một thao tác nghiệp vụ đổi nhiều hàng; cũng có thể một lần sửa trường kỹ thuật tạo CDC dù không có sự kiện nghiệp vụ mới.

Do đó, không đặt công thức “mỗi bản ghi CDC bằng một kiện vừa được tạo”. Đếm như vậy có thể tính cả snapshot, cập nhật và retry thành kiện mới.

Với nguồn ví dụ, bộ adapter diễn giải:

| Dạng nguồn | Bản ghi chuẩn | Hành vi |
| --- | --- | --- |
| Snapshot của hàng còn hiệu lực | UPSERT, capture_mode=snapshot | Ghi nhận trạng thái đã có |
| Tạo hoặc cập nhật, is_deleted=false | UPSERT, capture_mode=change | Ảnh trạng thái mới |
| Cập nhật, is_deleted=true | DELETE, capture_mode=change | Xóa logic theo version mới |
| Xóa vật lý không thuộc hợp đồng | Chưa tạo quan sát hợp lệ | Cách ly, cảnh báo và xử lý theo runbook |
| Loại record điều khiển của connector | Phân loại riêng | Không biến thành một kiện |

Không áp dụng bảng này cho connector khác mà chưa kiểm tra ngữ nghĩa của nó.

Debezium PostgreSQL dùng envelope thay đổi với các trường như `before`, `after`, `op` và metadata nguồn. Các thao tác có ngữ nghĩa khác nhau; ảnh trước thay đổi có thể không đầy đủ, tùy replica identity. Thời gian ở `source.ts_ms` và thời gian connector xử lý không phải cùng một mốc. Xem [Debezium: PostgreSQL change events](https://debezium.io/documentation/reference/stable/connectors/postgresql.html).

Khi chuẩn hóa từ CDC, phải kiểm tra dữ liệu thực tế của đúng phiên bản connector, serializer và cấu hình. Nếu một trường lớn có placeholder thay cho giá trị thực, adapter không được công bố rằng đó là ảnh đầy đủ hợp lệ.

### 4.2 Hợp đồng về snapshot và luồng thay đổi

Một lần khởi tạo thường cần ảnh ban đầu rồi tiếp tục thay đổi. Quy trình phải xác định:

1. Snapshot tương ứng với phạm vi hoặc điểm nhất quán nào.
2. Thay đổi xảy ra trong lúc chụp được bắt lại thế nào.
3. Bản ghi trùng giữa snapshot và log được xử lý ra sao.
4. Khi nào người dùng được biết trạng thái đã nạp đủ.

Trong ví dụ, snapshot và luồng change có thể cùng quan sát một version. Vì vậy, `capture_mode` không tham gia định danh version logic. Bảng quan sát có thể lưu một quan sát hợp lệ, còn bảng raw giữ các lần xuất hiện để đối soát quá trình thu thập.

Nếu snapshot cũ đến sau version mới, bộ dựng trạng thái không được lùi phiên bản. Chỉ “snapshot chạy xong” cũng chưa chứng minh tail đã theo kịp frontier cần phục vụ.

### 4.3 Tính đầy đủ từ nguồn

Bộ thu thập cần theo dõi vị trí đã xác nhận ở nguồn và khoảng dữ liệu có thể đọc lại. Khi mất log nguồn hoặc mất offset, cần nêu rõ khoảng nào không thể chứng minh đầy đủ và chọn phương án phục hồi.

Không dùng “không còn lỗi kết nối” làm bằng chứng rằng giai đoạn gián đoạn không mất dữ liệu. Một phép đếm hàng hiện hành cũng không chứng minh mọi thay đổi trung gian đã được thu thập.

Đối với giao dịch sửa nhiều bảng, việc tất cả thay đổi đã commit ở database không tự có nghĩa mọi sink sẽ cùng lúc nhìn thấy chúng. Nếu đầu ra cần tính nhất quán xuyên bảng, hợp đồng phải nêu cơ chế gom giao dịch, điểm công bố hoặc giới hạn quan sát được.

## 5. Hợp đồng biến đổi: ghi rõ đầu vào nào trở thành đầu ra nào

Phép biến đổi nên được mô tả như một tập quy tắc có thể kiểm tra. Không chỉ liệt kê tên các hàm trong job.

| Quy tắc | Đầu vào | Đầu ra hoặc hành vi |
| --- | --- | --- |
| Chuẩn hóa khóa | Ba thành phần khóa có giá trị hợp lệ | Khóa thực thể có biểu diễn thống nhất |
| Chuẩn hóa thời gian | Timestamp có múi giờ hoặc quy tắc nguồn rõ | Thời gian UTC; giữ giá trị gốc trong raw |
| Mapping thao tác | Loại thay đổi và is_deleted | UPSERT hoặc DELETE |
| Kiểm tra ảnh | UPSERT có đủ thuộc tính bắt buộc | Quan sát hợp lệ hoặc lỗi cụ thể |
| Kiểm tra trạng thái | Status thuộc tập đã thỏa thuận | Giữ nguyên ý nghĩa; không tự gộp trạng thái lạ |
| Kiểm tra định danh | Key, version và event_id khớp nhau | Chấp nhận hoặc lỗi định danh |
| Chống bản sao | Cùng event_id, cùng nội dung logic | Không tạo thêm quan sát logic |
| Phát hiện xung đột | Cùng event_id, khác nội dung logic | Cách ly và yêu cầu điều tra |

“Giữ nguyên ý nghĩa” quan trọng hơn việc tên cột có vẻ đẹp. Chuyển `DELIVERED` thành `DONE` chỉ hợp lệ khi người dùng hiểu cùng một định nghĩa. Nếu `DONE` trước đây bao gồm cả hủy và giao thành công, phép đổi tên làm sai nghĩa.

### 5.1 Viết đặc tả ngắn có thể liên kết với triển khai

Một đoạn đặc tả minh họa:

```yaml
contract:
  name: shipment-state-observation
  version: 1
  owner: warehouse-data-team
  grain: one-logical-entity-version

identity:
  entity_key:
    - source_system
    - tenant_id
    - shipment_id
  version_field: entity_version
  event_id_rule: stable-encoding-of-entity-key-and-version

semantics:
  payload_mode: full-image
  allowed_operations: [UPSERT, DELETE]
  same_version_same_logical_content: required
  missing_version_policy: reject
  delete_policy: retain-versioned-delete-marker

quality:
  invalid_record: quarantine-with-reason
  conflicting_identity: quarantine-and-alert
  unknown_operation: stop-publication-for-affected-scope
```

Đây là cách diễn đạt hợp đồng trong bài, không phải file cấu hình sẵn dùng của Kafka, Spark hay một chuẩn contract cụ thể. Khi đưa vào dự án, cần ánh xạ từng quy tắc sang nơi thực thi và phép kiểm chứng.

### 5.2 Cardinality và các bản ghi bị loại

Nếu một bản ghi nguồn hợp lệ tạo đúng một quan sát chuẩn, ghi rõ quy tắc 1:1 đó. Khi một sự kiện tách thành nhiều dòng, grain đầu ra và khóa dòng con phải được định nghĩa lại.

Ví dụ, `shipment_id` không đủ làm khóa bảng chứa từng mặt hàng của kiện. Có thể cần `shipment_id + line_id`. Nếu bộ xử lý bung mảng mà sink vẫn upsert theo shipment_id, các dòng sẽ ghi đè nhau.

Bản ghi bị lọc cần có lý do. Không dùng một phép `filter(payload != null)` chung vì nó có thể loại đúng các lệnh DELETE cần thiết. Cũng không loại mọi snapshot chỉ để tránh tăng số liệu; snapshot có thể là nguồn khởi tạo bắt buộc của bảng trạng thái.

### 5.3 Hợp đồng thời gian

Trong ví dụ:

- `source_changed_at` phục vụ diễn giải thời điểm thay đổi.
- `ingested_at` phục vụ đo chậm trễ thu thập.
- Thời điểm sink công bố phục vụ đo độ tươi đầu cuối.
- `entity_version` quyết định phiên bản hiện hành của một kiện.

Không chọn bản ghi có `ingested_at` lớn nhất để tìm trạng thái nghiệp vụ mới nhất. Bản ghi cũ phát lại hôm nay sẽ có thời gian nhận mới.

Timestamp cũng không phải thứ tự tuyệt đối nếu đồng hồ có sai số hoặc hai thay đổi có cùng độ phân giải. Nếu hợp đồng dựa vào thời gian để phân xử, phải định nghĩa cách xử lý bằng nhau và độ tin cậy của nguồn thời gian.

Nếu có tổng hợp theo cửa sổ, cần thêm thời gian sự kiện được dùng, giới hạn đến muộn và chính sách sửa kết quả. Watermark của một toán tử không thay thế quy tắc phiên bản của bảng hiện hành. Hai cơ chế phục vụ hai loại trạng thái khác nhau.

### 5.4 Làm giàu cũng có hợp đồng

Giả sử thêm tên vùng từ bảng tra cứu `destination_zone`.

Phải chọn một trong các ý nghĩa:

- Tên vùng hiện tại tại thời điểm xử lý.
- Tên vùng có hiệu lực tại thời điểm kiện thay đổi.
- Tên vùng theo một phiên bản danh mục đã chốt cho lần chạy.

Nếu replay dùng danh mục mới mà lần chạy cũ dùng danh mục cũ, đầu ra có thể đổi dù sự kiện không đổi. Cần lưu phiên bản dữ liệu tham chiếu hoặc duy trì lịch sử hiệu lực nếu bài toán đòi tái hiện.

Thiếu mã vùng không được tự đổi thành một vùng có thật. Có thể giữ mã gốc và trạng thái “chưa ánh xạ”, hoặc cách ly, tùy hợp đồng chất lượng.

## 6. Nối bộ xử lý với đích: chọn ngữ nghĩa ghi trước

Các sink có thể cùng nhận JSON nhưng khác khả năng lưu dữ liệu. Cần kiểm tra giao diện ghi theo ý nghĩa đầu ra.

| Ngữ nghĩa ghi | Phù hợp | Điều phải xác nhận |
| --- | --- | --- |
| Append | Lịch sử quan sát hoặc sự kiện | Cách ngăn bản sao logic khi retry |
| Upsert | Trạng thái hiện hành theo khóa | Khóa, version và thao tác nguyên tử |
| Delete vật lý | Loại một hàng khỏi đích | Cách ngăn bản ghi cũ tạo lại hàng |
| Dấu xóa có version | Trạng thái cần nhớ thứ tự xóa | Người đọc loại hàng đã xóa đúng cách |
| Ghi lại partition hoặc phiên bản bảng | Tính lại tập kết quả hữu hạn | Điểm công bố và cách đối soát |

Không suy ra rằng một sink hỗ trợ upsert chỉ vì nó có cột tên `id`. Khả năng và cú pháp phụ thuộc hệ lưu trữ, table format, connector và chế độ ghi.

### 6.1 Bảng quan sát: một định danh chỉ có một nội dung logic

Trước khi ghi, tính fingerprint của nội dung logic chuẩn hóa:

```text
logical_content =
  entity_key
  + entity_version
  + operation
  + source_changed_at
  + canonical_payload
```

Fingerprint không đưa `ingested_at`, `capture_mode` hoặc offset vận chuyển vào nội dung được dùng để xác định xung đột. Snapshot và change có thể quan sát cùng version tại hai thời điểm nhận khác nhau.

Canonical payload phải có quy tắc biểu diễn ổn định: thứ tự field, kiểu số, null và chuỗi được xử lý nhất quán. Hash là công cụ so sánh nội dung, không phải bằng chứng rằng hai thực thể có cùng danh tính. Với yêu cầu nghiêm ngặt, hệ thống cần cách đối chiếu nội dung khi có xung đột.

Mã giả cho bảng quan sát:

```text
write_observation(record):
    validate_contract(record)
    existing = find_by_event_id(record.event_id)

    if existing does not exist:
        atomically insert record with unique event_id
        return INSERTED

    if existing.logical_content == record.logical_content:
        return DUPLICATE_ACCEPTED

    durably record identity conflict
    alert owner
    return CONFLICT
```

Tra cứu rồi insert phải được bảo vệ bởi cơ chế nguyên tử của đích, chẳng hạn ràng buộc duy nhất và xử lý xung đột, hoặc giao thức commit thích hợp. Hai task cùng thấy “chưa tồn tại” không được phép cùng tạo hai quan sát logic.

Nếu một batch chứa cùng event_id nhưng nhiều nội dung, phải phát hiện trước hoặc trong lúc ghi. Chọn ngẫu nhiên một hàng theo `dropDuplicates` không giải quyết được sự mâu thuẫn.

### 6.2 Bảng hiện hành: so sánh version trong cùng thao tác ghi

Trạng thái của đích gồm:

```text
entity_key
entity_version
is_deleted
payload
logical_content
last_event_id
```

Mã giả:

```text
apply_current(record):
    perform atomically for record.entity_key:
        current = read current row

        if current does not exist:
            store record.version and its state, including DELETE
            return APPLIED

        if record.version > current.version:
            replace with record.version and its state
            return APPLIED

        if record.version < current.version:
            return STALE_IGNORED

        if record.logical_content == current.logical_content:
            return DUPLICATE_ACCEPTED

        return CONFLICT
```

Phép đọc, so sánh và ghi phải có hiệu lực nguyên tử theo khóa. Nếu chỉ so sánh trong bộ nhớ rồi ghi không điều kiện, task chậm có thể ghi version 2 đè version 3 sau đó.

Đối với DELETE version 2 của S18, đích giữ marker `is_deleted=true, entity_version=2`. Khi version 1 đến muộn, nó bị bỏ qua. Nếu xóa hàng vật lý mà không giữ version hoặc cơ chế chặn tương đương, đích có thể coi version 1 là khóa mới và làm “sống lại” kiện đã xóa.

Một view phục vụ người dùng có thể lọc `is_deleted=false`. Thời hạn giữ marker và phương án dọn marker phải gắn với phạm vi replay, không tùy ý xóa ngay khi người dùng không còn thấy hàng.

### 6.3 Thứ tự ở broker không thay thế điều kiện ghi

Kafka tổ chức log theo partition và cho phép các consumer theo dõi vị trí đọc. Các bảo đảm xử lý và ghi đầu cuối còn phụ thuộc ứng dụng và hệ thống đích. Giao dịch trong Kafka không tự bao trùm mọi database bên ngoài. Xem [Kafka: delivery semantics và giao dịch](https://kafka.apache.org/44/design/design/).

Trong thiết kế ví dụ, dùng key thực thể để định tuyến nhất quán. Tuy nhiên, xử lý song song, retry và nhiều nguồn ghi vẫn có thể gây cạnh tranh tại sink. Điều kiện version tại đích bảo vệ ý nghĩa trạng thái ngay cả khi thứ tự thực thi không trùng thứ tự nhận.

Nếu yêu cầu xử lý mọi chuyển trạng thái trung gian, chỉ giữ version lớn nhất trong batch có thể làm mất thông tin cần thiết. Có thể dùng cách đó để rút gọn phép ghi bảng hiện hành, nhưng phải giữ đầy đủ quan sát hợp lệ cho đầu ra lịch sử.

### 6.4 Khoảng nhảy version được hiểu thế nào?

Bảng hiện hành nhận version 5 sau version 2 có thể vẫn lưu đúng ảnh mới nhất nếu ảnh đầy đủ và hợp lệ. Nhưng nó không chứng minh version 3 và 4 đã được thu thập.

Hợp đồng nguồn trong bài chỉ hứa version tăng, chưa hứa không có số bị bỏ trống. Nếu muốn dùng khoảng nhảy để kết luận mất sự kiện, cần thêm cam kết version liên tiếp và định nghĩa các thay đổi nào làm tăng version.

Vì vậy:

- Chất lượng trạng thái mới nhất và tính đầy đủ của lịch sử là hai tiêu chí riêng.
- Bản ghi hiện hành đúng không xóa được một khoảng hở trong nguồn lịch sử.
- Muốn kiểm tra phạm vi đầy đủ, cần metadata nguồn và bằng chứng tiến độ ngoài giá trị version cuối.

## 7. Xác nhận thành công, retry và checkpoint phải ghép được

Xét chuỗi thao tác:

```text
đọc phạm vi nguồn → biến đổi → ghi đích → xác nhận tiến độ
```

Có hai cửa sổ lỗi cần xét:

| Lỗi | Điều xảy ra khi chạy lại | Điều kiện thiết kế |
| --- | --- | --- |
| Đích ghi xong, tiến độ chưa được xác nhận | Cùng dữ liệu được xử lý lại | Phép ghi idempotent hoặc cơ chế chống trùng |
| Tiến độ được xác nhận, đích chưa ghi bền vững | Có nguy cơ bỏ qua đầu ra thiếu | Chỉ xác nhận theo giao thức bảo đảm đầu ra đã đạt điều kiện |

Một lần gọi ghi trả về thành công phải có ý nghĩa rõ: dữ liệu đã bền vững, đã commit và/hoặc đã hiển thị theo mức cam kết nào. Ghi được vào một buffer trong tiến trình không tương đương commit tại đích.

### 7.1 Spark minh họa điều kiện ở ranh giới sink

Spark Structured Streaming hỗ trợ `foreachBatch` để tùy biến ghi mỗi micro-batch. Mặc định cách ghi này có bảo đảm at-least-once; `batchId` có thể tham gia cơ chế khử trùng đầu ra do ứng dụng xây dựng. Xem [Spark: foreachBatch và bảo đảm ghi](https://spark.apache.org/docs/latest/streaming/apis-on-dataframes-and-datasets.html).

Một giao thức minh họa cho sink có giao dịch:

```text
for each micro-batch:
    begin sink transaction

    if sink ledger contains (pipeline_generation, batch_id):
        finish as already committed
    else:
        validate and write this batch idempotently
        write ledger entry (pipeline_generation, batch_id)
        commit both data and ledger together

    return success only after durable commit
```

Đây là mã giả, không phải công thức dùng được cho mọi sink. Nó chỉ có ý nghĩa khi dữ liệu và ledger thực sự cùng nằm trong miền giao dịch phù hợp.

`batch_id` không phải định danh nghiệp vụ toàn cục. Một lần chạy với checkpoint mới hoặc một pipeline khác có thể dùng lại số batch. Vì vậy cần phạm vi như `pipeline_generation`, đồng thời vẫn cần định danh sự kiện ổn định cho replay độc lập.

Nếu không thể gộp ledger với dữ liệu, có thể chọn phép ghi lặp lại an toàn theo khóa/version hoặc một giao thức công bố khác. Không ghi ledger trước dữ liệu rồi coi việc chạy lại được bỏ qua là thành công.

### 7.2 Ghi nhiều đích không mặc nhiên là một giao dịch

Một hàm có thể thực hiện:

```text
ghi bảng quan sát → ghi bảng hiện hành → ghi vùng cách ly
```

Nếu dừng sau đích thứ nhất, ba đích có thể ở các frontier khác nhau. Việc đặt chúng trong cùng hàm không tạo giao dịch phân tán.

Các hướng thiết kế gồm:

- Công bố một bảng quan sát chuẩn làm nguồn bền vững, rồi dựng các đích bằng pipeline riêng có tiến độ riêng.
- Dùng khả năng giao dịch nhiều bảng nếu hệ lưu trữ thực sự cung cấp đúng phạm vi cần thiết.
- Dùng manifest hoặc trạng thái công bố để người đọc chỉ dùng các artifact đã hoàn tất.

Đầu ra có thể đạt nhất quán cuối cùng nếu hợp đồng cho phép. Khi đó cần công bố độ trễ và frontier của từng đích, thay vì làm người dùng tưởng chúng cùng phản ánh một thời điểm.

### 7.3 Checkpoint không thay thế hợp đồng phiên bản

Checkpoint lưu tiến độ và có thể lưu trạng thái của engine. Nó không tự kiểm tra rằng logic mới còn tương thích với trạng thái cũ hoặc schema đích.

Trước khi thay đổi query có trạng thái, phải xem giới hạn phục hồi của engine và connector đang dùng. Một thay đổi khóa state hoặc kiểu state có thể cần một thế hệ pipeline mới và backfill, thay vì tiếp tục tùy ý với checkpoint cũ.

Quyền xóa checkpoint cần được quản lý như một hành động ảnh hưởng đến cách đọc lại và kết quả. Không coi “xóa checkpoint cho job chạy được” là cách sửa lỗi mặc định.

## 8. Schema evolution phải đi cùng thay đổi ngữ nghĩa

Tương thích cấu trúc chỉ là một lớp của thay đổi. Một trường vẫn giữ kiểu string nhưng chuyển từ mã vùng nội bộ sang mã vùng của đối tác có thể phá mọi phép join.

Trong Schema Registry, backward mô tả reader mới đọc dữ liệu cũ; forward mô tả reader cũ đọc dữ liệu mới; full kết hợp cả hai. Chế độ transitive mở rộng phạm vi kiểm tra qua các phiên bản trước, thay vì chỉ phiên bản liền trước. Quy tắc chi tiết khác nhau giữa Avro, Protobuf và JSON Schema. Xem [Confluent: schema evolution và compatibility](https://docs.confluent.io/platform/current/schema-registry/fundamentals/schema-evolution.html).

### 8.1 Phân loại thay đổi theo tác động

| Đề xuất | Câu hỏi cấu trúc | Câu hỏi ngữ nghĩa |
| --- | --- | --- |
| Thêm trường nullable | Reader cũ có chấp nhận không? | Null có ý nghĩa rõ và có làm đổi phép tính không? |
| Thêm status RETURNED | Enum/reader có nhận giá trị mới không? | Người dùng phân loại và đếm trạng thái mới thế nào? |
| Đổi shipment_id thành số | Reader và sink có đọc được không? | Có mất số 0 đầu hoặc thay danh tính không? |
| Đổi đơn vị thời gian | Kiểu vật lý có đổi không? | Giây và mili giây có bị diễn giải lẫn không? |
| Đổi full image thành patch | Schema có thể vẫn hợp lệ | Sink cũ có vô tình xóa các thuộc tính không được gửi không? |
| Đổi khóa partition | Reader có còn giải mã được không? | Thứ tự, state và định tuyến khóa cũ được chuyển thế nào? |

Không kết luận “thêm trường luôn an toàn”. Tính tương thích phụ thuộc định dạng, schema cụ thể, cách đọc và điều kiện của người dùng. Nếu reader mới dùng default để đọc dữ liệu cũ, default đó cũng cần đúng về nghiệp vụ.

Một version hợp đồng không nên bị sửa ý nghĩa tại chỗ. Nếu `operation=DELETE` trước đây là xóa logic mà nay đổi thành “hủy một chặng vận chuyển”, cần một cách chuyển đổi hoặc một hợp đồng khác.

### 8.2 Trình tự nâng cấp

Ví dụ cần bổ sung `carrier_code` mà dữ liệu cũ chưa có:

1. Xác định ý nghĩa khi chưa biết hãng vận chuyển.
2. Thiết kế schema mới và kiểm tra đọc chéo với dữ liệu cũ còn trong phạm vi replay.
3. Nâng cấp adapter và consumer để chấp nhận cả dữ liệu cũ lẫn mới theo quy tắc chuyển đổi rõ ràng.
4. Nâng cấp producer để phát trường mới.
5. Chạy đối chiếu đầu ra, theo dõi lỗi schema và độ đầy đủ của trường.
6. Chỉ ngừng phiên bản cũ khi mọi người dùng và nguồn replay liên quan đã được xử lý.

Thứ tự cụ thể tùy hướng tương thích đã chọn. Không áp dụng một thứ tự cố định cho mọi kiểu thay đổi.

Nếu cần đổi khóa hoặc state không tương thích, có thể tạo luồng v2 và thế hệ xử lý mới, backfill vào đích mới, rồi đối soát trước khi chuyển người dùng. Khi chạy hai đường, phải quản lý tác động ở sink để cùng một thay đổi không bị áp dụng hai lần.

Phương án quay lui cần tính đến dữ liệu mới đã được phát. Hạ mã consumer về bản cũ chưa chắc đọc được record v2 đã nằm trong broker.

## 9. Lỗi hợp đồng cần đường xử lý riêng

### 9.1 Phân biệt lỗi record và lỗi hạ tầng

| Loại lỗi | Ví dụ | Hành vi đề xuất |
| --- | --- | --- |
| Vận chuyển tạm thời | Timeout khi ghi đích | Retry có giới hạn và backoff; chưa xác nhận hoàn tất |
| Giải mã hoặc cấu trúc | JSON hỏng, thiếu key | Cách ly bền vững kèm raw và metadata |
| Ngữ nghĩa record | Version âm, status chưa hỗ trợ | Cách ly theo chính sách và thông báo chủ sở hữu |
| Xung đột danh tính | Cùng event_id nhưng khác payload | Điều tra nguồn; không chọn tùy ý một bản |
| Mất phạm vi nguồn | Điểm cần đọc đã không còn | Dừng và chọn nguồn phục hồi phù hợp |
| Vi phạm hệ thống | Đích không thể bảo đảm kiểu ghi yêu cầu | Dừng công bố; sửa thiết kế hoặc cấu hình |

Retry một bản ghi sai schema hàng nghìn lần thường không làm nó trở thành hợp lệ. Ngược lại, cách ly mọi timeout như lỗi dữ liệu có thể che một sự cố sink và khiến đầu ra thiếu trên diện rộng.

### 9.2 Bằng chứng cần lưu trong vùng cách ly

Một mục cách ly nên có:

```text
error_id
contract_name và contract_version
validation_rule và reason_code
raw_record_reference
source_identity và transport_position
event_id hoặc entity_key nếu đọc được an toàn
transform_version và run_id
first_seen_at, last_attempt_at, attempt_count
resolution_status
```

Lưu tham chiếu raw thay vì sao chép tùy tiện mọi trường nhạy cảm vào hệ thống cảnh báo. Quyền đọc raw, dữ liệu chuẩn và metadata lỗi có thể khác nhau theo mục đích sử dụng.

Quarantine không phải nơi dữ liệu được “xử lý xong”. Cần người sở hữu, thời hạn xử lý và cách xác nhận sau khi sửa.

Nếu chọn cho pipeline tiếp tục sau khi lưu bền vững lỗi, hợp đồng đầu ra phải cho biết phạm vi chưa đầy đủ. Đã commit tiến độ qua bản ghi lỗi chỉ có nghĩa quy trình lỗi đã nhận trách nhiệm giữ bằng chứng và xử lý tiếp, không có nghĩa bản ghi nghiệp vụ đã xuất hiện ở sink.

### 9.3 Phát lại sau sửa lỗi

Một quy trình có thể đối soát gồm:

1. Xác định nguyên nhân và sửa nguồn, mapping hoặc schema.
2. Chọn tập lỗi cụ thể bằng error_id và phạm vi nguồn.
3. Chuẩn hóa lại bằng phiên bản biến đổi được ghi nhận.
4. Giữ định danh logic khi đó vẫn là cùng sự kiện.
5. Đưa qua cùng điều kiện ghi của sink và kiểm tra kết quả.
6. Đánh dấu lỗi đã xử lý bằng bằng chứng đầu ra.

Không tạo event_id mới chỉ để vượt qua cơ chế chống trùng. Nếu một sự kiện cũ đã được chấp nhận với nội dung sai và cần sửa nghĩa, hợp đồng cần định nghĩa correction hoặc quy trình tái dựng thích hợp; không âm thầm ghi đè lịch sử bất biến.

## 10. Quan sát đầu cuối theo hợp đồng

### 10.1 Theo dõi độ tươi và độ đầy đủ riêng

Một ví dụ mục tiêu dịch vụ:

```text
Đối với capture_mode=change, trong điều kiện nguồn và hạ tầng hoạt động:
95% quan sát hợp lệ được công bố vào shipment_current
trong vòng 30 giây từ source_changed_at.
Snapshot và replay được đo riêng.
```

Muốn đo bằng đồng hồ hai hệ thống, cần hiểu sai số và đồng bộ thời gian. Một giá trị độ trễ âm phải được điều tra, không đổi thành 0 rồi coi đã đáp ứng.

Độ tươi tốt không chứng minh đầy đủ. Job có thể rất nhanh vì bỏ qua 10% bản ghi sai. Cần thêm tỷ lệ và số lượng lỗi, phạm vi nguồn đã xử lý, khoảng đang thiếu và frontier của đầu ra.

Các chỉ số hữu ích:

| Nhóm | Ví dụ |
| --- | --- |
| Nguồn | Vị trí đọc, độ chậm log, snapshot hoàn tất đến đâu |
| Thu thập | Record/byte nhận, lỗi connector, thời gian gián đoạn |
| Kiểm tra | Số record hợp lệ, sai cấu trúc, sai ngữ nghĩa |
| Danh tính | Bản sao cùng nội dung, xung đột cùng event_id |
| Trạng thái | Version áp dụng, bản cũ bị bỏ qua, marker xóa |
| Đích | Thời gian commit, retry, lỗi ghi, frontier đã công bố |
| Đầu cuối | Độ tươi, phạm vi đầy đủ và backlog chưa giải quyết |

Mẫu số phải phù hợp. “Tỷ lệ bản sao” theo lần giao nhận khác với “tỷ lệ thực thể có thay đổi”. Không cộng số dòng bảng hiện hành với số dòng lịch sử để suy tổng số sự kiện.

### 10.2 Truy vết một dòng đầu ra

Từ một hàng `shipment_current`, người vận hành nên tìm được:

- Khóa và version đang có hiệu lực.
- `last_event_id` đã tạo trạng thái đó.
- Quan sát chuẩn và bằng chứng raw tương ứng.
- Phiên bản hợp đồng, mapping, query và dữ liệu tham chiếu.
- Lần chạy, checkpoint hoặc frontier liên quan.
- Các lỗi còn mở ảnh hưởng đến cùng phạm vi.

Lineage có thể được thu thập bằng metadata của nền tảng, bảng audit hoặc công cụ chuyên dụng. Điều cần kiểm tra là một người khác có lần theo được đường đi thật, không chỉ xem một sơ đồ kiến trúc dự kiến.

### 10.3 Giới hạn tải cũng thuộc hợp đồng kết nối

Cần nêu tốc độ trung bình, burst, kích thước record tối đa và khả năng xử lý của đích. Một connector đọc nhanh hơn khả năng commit của sink có thể tạo backlog không kiểm soát.

Ví dụ, đầu vào ổn định 4000 quan sát/s nhưng đích chỉ commit được 3000 quan sát/s. Backlog tăng xấp xỉ 1000 quan sát/s nếu các yếu tố khác không đổi. Tăng số task chỉ có ích nếu không vượt giới hạn sink và không làm mất điều kiện nguyên tử theo khóa.

Backpressure, giới hạn tốc độ và retention phải được ghép với nhau. Giảm tốc độ đọc bảo vệ sink nhưng kéo dài thời gian dữ liệu nằm chờ trong nguồn. Cần theo dõi thời gian còn lại trước khi phạm vi bắt buộc không còn đọc được.

## 11. Bộ dữ liệu nhỏ để kiểm tra đường đi

Dùng mười lần giao nhận dưới đây theo thứ tự A1 đến A10. Mọi record có khóa `wms|T01|shipment_id`. Những trường không ghi trong bảng đều hợp lệ.

Ký hiệu “giống A2” hoặc “giống A6” nghĩa cùng event_id và cùng nội dung logic; metadata giao nhận có thể khác.

| Lần nhận | Kiện | Version | Thao tác | Nội dung chính | Ghi chú |
| --- | --- | --- | --- | --- | --- |
| A1 | S17 | 1 | UPSERT | CREATED | Snapshot |
| A2 | S17 | 2 | UPSERT | IN_TRANSIT | Change |
| A3 | S17 | 2 | UPSERT | Giống A2 | Bản sao |
| A4 | S17 | 3 | UPSERT | DELIVERED | Change |
| A5 | S17 | 2 | UPSERT | Giống A2 | Bản cũ đến muộn |
| A6 | S18 | 1 | UPSERT | CREATED | Change |
| A7 | S18 | 2 | DELETE | payload=null | Xóa logic hợp lệ |
| A8 | S18 | 1 | UPSERT | Giống A6 | Bản cũ sau xóa |
| A9 | S19 | 1 | UPSERT | status=LOST | Giá trị ngoài hợp đồng v1 |
| A10 | S17 | 3 | UPSERT | IN_TRANSIT | Cùng event_id của A4, khác nội dung |

Kết quả kỳ vọng về mặt kỹ thuật của quy tắc đã nêu:

- Raw có bằng chứng cho 10 lần giao nhận.
- Bảng quan sát có 5 quan sát logic được chấp nhận: S17 version 1, 2, 3 và S18 version 1, 2.
- A3, A5 và A8 không tạo quan sát logic mới.
- A9 bị cách ly vì status không thuộc hợp đồng.
- A10 bị cách ly vì xung đột danh tính.
- Trạng thái được chấp nhận gần nhất của S17 là version 3, DELIVERED.
- S18 giữ marker xóa version 2; view người dùng không hiển thị kiện này.

A10 làm phát sinh vấn đề chưa giải quyết: hai nội dung cùng được gán danh tính của version 3. Giữ nguyên bản đã chấp nhận giúp đích không dao động tùy thứ tự retry, nhưng chưa chứng minh nội dung nào là sự thật của nguồn. Phạm vi S17 cần được đánh dấu có xung đột và điều tra. Không công bố “mọi dữ liệu đã đúng và đầy đủ” chỉ từ kết quả kỹ thuật trên.

Chạy lại bộ dữ liệu không được tạo thêm năm quan sát logic hoặc làm S18 xuất hiện lại. Các lần thử có thể tạo thêm audit vận hành theo chính sách riêng, nhưng tập dữ liệu nghiệp vụ phải tuân thủ định danh đã chốt.

## 12. Kiểm tra kết nối bằng các tình huống có ý nghĩa

Một lần gửi thử bản ghi tốt chỉ kiểm tra đường đi thuận lợi. Trước khi đưa pipeline vào sử dụng, cần kiểm tra các ranh giới của hợp đồng.

| Tình huống | Điều cần quan sát |
| --- | --- |
| Bản ghi hợp lệ mới | Giải mã đúng và có lineage tới sink |
| Snapshot trùng change | Không đếm thành hai quan sát logic |
| Cùng event_id, khác nội dung | Có xung đột, không chọn ngẫu nhiên |
| Version cũ đến sau version mới | Không làm lùi trạng thái |
| Bản cũ đến sau DELETE | Không làm sống lại thực thể |
| UPSERT thiếu trường bắt buộc | Có reason_code, raw và quy trình xử lý |
| Schema cũ còn trong replay | Reader mới chuyển đổi đúng |
| Sink ghi xong rồi tiến trình dừng | Chạy lại không nhân đôi kết quả |
| Một đích lỗi khi đích khác đã ghi | Frontier và mức nhất quán được phản ánh đúng |
| Nguồn không còn phạm vi cần đọc | Không tự nhảy qua khoảng thiếu |

Đối với pipeline cụ thể, bộ kiểm tra hợp đồng có thể nằm trong CI và môi trường tích hợp. Cần kiểm tra cả dữ liệu từ producer thật và khả năng của sink thật; mock luôn trả thành công không chứng minh điều kiện commit.

Một biên bản kết nối có thể ghi:

```text
Contract: shipment-state-observation/v1
Producer build: wms-change-adapter/<định danh bất biến>
Processor build: shipment-normalizer/<định danh bất biến>
Sink generation: shipment-current/<thế hệ>
Input fixture: A1–A10
Expected logical observations: 5
Expected open data issues: A9, A10
Expected deleted entity: wms|T01|S18 at version 2
Recovery case: stop after sink commit, before progress confirmation
Result and evidence: <ghi sau khi thực hiện>
```

Đây là mẫu biên bản; bài học không khẳng định đã triển khai hoặc chạy một pipeline thật.

## 13. Bài tập

Làm các bài tập trước khi xem phần gợi ý đáp án.

### Bài 1 — Schema đã đủ chưa?

Một luồng có schema gồm `id:string`, `status:string`, `timestamp:string`. Nhóm triển khai cho rằng consumer chỉ cần đọc được ba trường này.

Hãy nêu ít nhất sáu câu hỏi cần trả lời trước khi nối luồng với bảng trạng thái hiện hành.

### Bài 2 — Phân tích bộ dữ liệu A1–A10

Dùng bộ dữ liệu ở mục 11.

a. Có bao nhiêu lần giao nhận, bao nhiêu quan sát logic được chấp nhận và bao nhiêu record có vấn đề?

b. Những lần nhận nào là bản sao cùng nội dung?

c. Vì sao không thể tự chọn A10 thay A4 chỉ vì nó đến sau?

d. Trạng thái được chấp nhận gần nhất của S17 và S18 là gì?

### Bài 3 — Tìm lỗi trong phép ghi

Một task đọc version hiện tại bằng 2, rồi chuẩn bị ghi version 3. Trong lúc đó task khác đã ghi version 4. Task đầu tiên vẫn ghi version 3 không điều kiện.

a. Lỗi nằm ở đâu?

b. Cần điều kiện gì tại sink?

c. Nếu version 4 là DELETE và hàng bị xóa vật lý, nguy cơ nào xuất hiện khi version 3 chạy lại?

### Bài 4 — Khởi tạo từ CDC

Connector phát snapshot của 50000 hàng đang tồn tại, sau đó phát các cập nhật. Nhóm thống kê tăng chỉ số “kiện được tạo mới hôm nay” thêm 50000 từ snapshot.

a. Cách tính có hợp lệ không?

b. Snapshot vẫn có ích gì cho bảng hiện hành?

c. Cần những bằng chứng nào để biết đã khởi tạo đủ và tiếp tục đúng luồng thay đổi?

### Bài 5 — Thay đổi hợp đồng

Producer muốn:

- Thêm `carrier_code`, có thể chưa biết.
- Thêm status RETURNED.
- Đổi UPSERT từ ảnh đầy đủ thành chỉ gửi trường thay đổi.

Với mỗi thay đổi, nêu một rủi ro và cách chuẩn bị triển khai. Không giả định mọi consumer dùng cùng định dạng hoặc có cùng khả năng tương thích.

### Bài 6 — Giao thức retry

Pipeline ghi bảng quan sát thành công, nhưng tiến trình dừng trước khi ghi bảng hiện hành và xác nhận tiến độ.

a. Khi chạy lại, điều gì cần đúng ở bảng quan sát?

b. Có thể coi hai bảng đã cùng frontier không?

c. Đề xuất một cách tổ chức để lỗi của bảng hiện hành không làm mất nguồn đã chuẩn hóa.

### Bài 7 — Đo chất lượng đầu cuối

Trong một khoảng theo dõi có 10000 lần giao nhận: 9700 là quan sát mới hợp lệ, 200 là bản sao cùng nội dung và 100 không đáp ứng hợp đồng. Trong số 9700 quan sát mới, 9506 xuất hiện tại đích trong 30 giây.

a. Tỷ lệ đạt 30 giây trong nhóm quan sát mới hợp lệ là bao nhiêu?

b. Con số đó có chứng minh 100% dữ liệu đầu vào đã có ở đích không?

c. Cần công bố thêm những thông tin gì?

## 14. Gợi ý đáp án

### Bài 1

Các câu hỏi phù hợp gồm:

- Grain là sự kiện, ảnh trạng thái hay patch?
- Id nhận diện thực thể hay lần thay đổi; phạm vi tenant là gì?
- Có định danh sự kiện ổn định cho retry không?
- Status cho phép những giá trị và chuyển đổi nào?
- Timestamp biểu thị mốc nào, có múi giờ và độ phân giải nào?
- Thứ tự theo khóa được xác định bằng gì?
- Bản ghi đến muộn và trùng được xử lý thế nào?
- Xóa được biểu diễn ra sao?
- Đích dùng append, upsert hay delete; điều kiện commit là gì?
- Ai xử lý lỗi và nguồn đọc lại còn giữ bao lâu?

Điều cần đạt là làm rõ ngữ nghĩa đầu cuối, không phải chỉ bổ sung thêm cột.

### Bài 2

a. Có 10 lần giao nhận, 5 quan sát logic được chấp nhận và 2 record có vấn đề là A9, A10. Ba lần giao nhận còn lại là bản sao cùng nội dung.

b. A3 và A5 lặp quan sát của A2; A8 lặp quan sát của A6.

c. Cùng danh tính version phải có một nội dung logic hợp lệ. Thời điểm đến không cho biết bản nào đúng; chọn bản đến sau sẽ biến kết quả thành phụ thuộc retry và thứ tự thực thi.

d. S17 giữ bản đã chấp nhận version 3, DELIVERED, nhưng có xung đột đang mở. S18 có marker xóa version 2 và không xuất hiện trong view còn hiệu lực. Cần tách “trạng thái được lưu theo quy tắc” khỏi “mọi vấn đề nguồn đã được giải quyết”.

### Bài 3

a. Task dùng kết quả đọc cũ rồi ghi mà không bảo vệ điều kiện so sánh; đây là cạnh tranh giữa các phép cập nhật.

b. So sánh version và ghi phải có hiệu lực nguyên tử theo khóa. Version thấp hơn không được thay version cao hơn.

c. Nếu xóa vật lý làm mất bằng chứng version 4, version 3 có thể tạo lại hàng. Cần marker xóa có version hoặc cơ chế ngăn bản cũ tương đương.

### Bài 4

a. Không thể suy 50000 kiện vừa tạo hôm nay từ một snapshot của hàng đã tồn tại.

b. Snapshot cung cấp trạng thái khởi đầu để dựng bảng hiện hành, với điều kiện ngữ nghĩa và điểm nhất quán đã được xác định.

c. Cần phạm vi snapshot, điểm nối với log thay đổi, quy tắc trùng, tiến độ theo nguồn/partition và frontier đầu ra. Phải chứng minh không có khoảng hở giữa snapshot và tail, đồng thời xử lý được cập nhật đến trong lúc chụp.

### Bài 5

`carrier_code`: cần ý nghĩa “chưa biết”, schema/reader tương thích và cách dữ liệu cũ được chuyển đổi. Kiểm tra cả replay, không chỉ record mới.

`RETURNED`: có thể vượt qua kiểu string nhưng làm hỏng enum, biểu đồ hoặc phép phân loại. Cập nhật hợp đồng ngữ nghĩa và các consumer trước khi phát trong phạm vi đã thỏa thuận.

Đổi sang patch: sink nhận ảnh đầy đủ có thể hiểu thiếu trường là null hoặc xóa, làm mất dữ liệu. Cần ngữ nghĩa patch rõ ràng, adapter chuyển đổi hoặc một hợp đồng/luồng phiên bản mới; không đổi tại chỗ mà vẫn giữ lời hứa cũ.

### Bài 6

a. Ghi lại cùng quan sát không tạo bản sao logic. Bảng phải nhận diện cùng event_id/cùng nội dung và phát hiện trường hợp khác nội dung.

b. Không. Hai bảng có thể có tiến độ khác nhau sau lỗi. Người dùng và giám sát cần biết sự khác biệt.

c. Có thể công bố bảng quan sát chuẩn như nguồn bền vững, rồi dựng bảng hiện hành bằng pipeline có tiến độ riêng. Nó có thể bắt kịp từ dữ liệu chuẩn mà không phụ thuộc việc nguồn gốc còn giữ cùng phạm vi. Điều này vẫn cần hợp đồng lưu giữ và phục hồi cho bảng quan sát.

### Bài 7

a. `9506 / 9700 = 98%` trong nhóm quan sát mới hợp lệ.

b. Không. Có 100 lần giao nhận không đáp ứng hợp đồng, 200 bản sao và 194 quan sát mới hợp lệ chưa đạt mục tiêu 30 giây trong phép đo này. “Chưa đạt 30 giây” cũng không tự có nghĩa bị mất; chúng có thể đến muộn hơn.

c. Cần công bố mẫu số, cách phân loại, số lỗi và người xử lý, tình trạng các quan sát chậm, phạm vi nguồn đã xử lý và frontier đích. Tỷ lệ độ tươi không thay thế báo cáo độ đầy đủ.
