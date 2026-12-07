# Quản lý cấu hình, schema và phiên bản đồ thị

Một chương trình dataflow không chỉ là tập hợp operator nối với nhau. Để chạy lại được, triển khai an toàn và phục hồi sau sự cố, hệ thống còn phải biết graph được mô tả bằng cấu hình nào, cấu hình đó tuân theo schema nào, mỗi node nhận và phát loại dữ liệu gì, state được lưu theo định dạng nào và phiên bản nào đang chạy.

Nếu các thông tin này bị trộn lẫn, một thay đổi nhỏ như đổi tên field, thay topic, thêm input hoặc nâng phiên bản operator có thể làm graph không khởi động được, đọc sai dữ liệu hoặc không phục hồi được checkpoint cũ. Vì vậy, thiết kế chương trình dataflow cần quản lý riêng **cấu hình, schema, định nghĩa graph, phiên bản thực thi và phiên bản state**, đồng thời xác định quy tắc tương thích giữa chúng.

Bài thuộc chương **Thiết kế chương trình** của module DATAFLOW_PROGRAMMING. Nội dung trình bày cấu hình khai báo, schema validation, graph validation, schema evolution, graph identity và fingerprint, state/checkpoint compatibility, rollout, rollback và ví dụ Java 17.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt cấu hình runtime, định nghĩa graph, schema dữ liệu và schema state.
2. Thiết kế cấu hình khai báo có mặc định, kiểm tra kiểu và quy tắc precedence rõ ràng.
3. Phân biệt validation cú pháp, validation schema, validation ngữ nghĩa và validation graph.
4. Mô tả cách kiểm tra node, port, edge, kiểu dữ liệu và chu trình.
5. Giải thích backward, forward và full compatibility khi schema thay đổi.
6. Lập kế hoạch thêm, đổi tên, xóa field hoặc thay đổi port mà không làm hỏng consumer cũ.
7. Phân biệt graph version, config schema version, event schema version và checkpoint/state version.
8. Dùng graph fingerprint để nhận diện chính xác một định nghĩa đã chuẩn hóa.
9. Thiết kế migration state và checkpoint khi thay đổi operator hoặc topology.
10. Triển khai rollout, canary, rollback và audit cấu hình theo revision.

## 2. Những loại thông tin cần quản lý riêng

Một chương trình dataflow thường có nhiều lớp thông tin:

| Thành phần | Mô tả | Ví dụ |
| --- | --- | --- |
| Runtime configuration | Tham số vận hành có thể thay đổi theo môi trường | Parallelism, retry, timeout |
| Graph definition | Các node, edge, port và quan hệ phụ thuộc | Source → Validate → Sink |
| Configuration schema | Quy tắc cấu trúc và giá trị hợp lệ của config | parallelism là số nguyên dương |
| Event/data schema | Cấu trúc record đi qua graph | OrderCreated v2 |
| Operator contract | Input/output, state và semantics của operator | ValidateOrder nhận Order, phát ValidOrder |
| State/checkpoint schema | Định dạng state cần phục hồi | AggregateState v3 |
| Deployment revision | Bản triển khai cụ thể đã được phát hành | revision 42 |
| Runtime/build version | Phiên bản engine và thư viện đang thực thi | dataflow-runtime 2.6 |

Các lớp này có quan hệ nhưng không thể dùng chung một trường version. Ví dụ, đổi số worker từ 4 lên 8 có thể tạo deployment revision mới mà không cần đổi event schema. Ngược lại, thay cấu trúc event có thể yêu cầu nâng event schema dù topology graph không đổi.

### 2.1. Cấu hình không phải dữ liệu đầu vào

Cấu hình mô tả cách chương trình vận hành; event là dữ liệu chương trình xử lý. Không nên lưu dữ liệu nhạy cảm hoặc dữ liệu nghiệp vụ thay đổi liên tục trong graph definition.

Ví dụ:
- Topic Kafka, consumer group và partition strategy thuộc cấu hình source.
- OrderId, amount và customerId thuộc event schema.
- Retry count và timeout thuộc runtime policy.
- Tên operator, port và edge thuộc graph definition.

Phân chia rõ giúp schema validation và quản lý phiên bản có phạm vi nhỏ, dễ kiểm tra hơn.

## 3. Thiết kế cấu hình khai báo

Cấu hình khai báo (declarative configuration) mô tả trạng thái mong muốn của graph. Runtime đọc cấu hình, kiểm tra rồi tạo execution plan. Người vận hành khai báo source, operator, sink, kết nối và tham số; runtime chịu trách nhiệm khởi tạo theo contract.

Một cấu hình nên có:
- Định danh graph ổn định.
- Phiên bản schema cấu hình.
- Phiên bản/revision graph.
- Danh sách node và edge.
- Runtime settings như parallelism, checkpoint, retry và timeout.
- Tham chiếu tới secret, không chứa secret thô.
- Metadata về owner, môi trường và thời điểm phát hành nếu cần audit.

Ví dụ YAML rút gọn:

~~~yaml
configSchemaVersion: 2

graph:
  id: order-validation
  version: 1.4.0
  revision: 17

  nodes:
    - id: orders-source
      operator: kafka-source
      config:
        topic: orders.v1
        consumerGroup: order-validation
        credentialsRef: secret/orders-kafka

    - id: validate-order
      operator: validate-order
      config:
        rejectUnknownFields: true

    - id: orders-sink
      operator: database-sink
      config:
        table: validated_orders
        credentialsRef: secret/orders-db

  edges:
    - from: orders-source.out
      to: validate-order.in
    - from: validate-order.valid
      to: orders-sink.in

runtime:
  parallelism: 8
  checkpoint:
    enabled: true
    interval: 30s
    mode: exactly-once
  retry:
    maxAttempts: 3
    initialBackoff: 500ms
  shutdown:
    drainTimeout: 20s
~~~

Đây là một cấu hình minh họa; tên field và cú pháp duration cần được định nghĩa trong schema của ứng dụng. Runtime không nên tự đoán đơn vị của một số như 30: có thể là giây, mili giây hoặc số record.

### 3.1. Defaults và precedence

Một hệ thống có thể nhận cấu hình từ nhiều lớp:

1. Giá trị mặc định trong code hoặc schema.
2. Cấu hình mặc định của module.
3. Cấu hình theo môi trường triển khai.
4. Tham số override của lần chạy.
5. Secret được resolve từ secret manager.

Phải công bố thứ tự ưu tiên. Ví dụ, override của deployment có thể thay giá trị module default nhưng không được ghi đè một trường bất biến do policy bảo vệ.

Sau khi hợp nhất, tạo một **configuration snapshot** bất biến cho mỗi graph revision. Worker của cùng revision phải dùng cùng snapshot, tránh trường hợp một nửa worker đọc timeout cũ còn nửa kia đọc timeout mới.

### 3.2. Tách cấu hình tĩnh và cấu hình có thể reload

Một số thay đổi có thể áp dụng khi graph đang chạy:
- Log level.
- Sampling rate.
- Ngưỡng cảnh báo.
- Một số rate limit có cơ chế cập nhật nguyên tử.

Một số thay đổi thường cần restart, drain hoặc migration:
- Thêm/bớt node hoặc edge.
- Đổi partition key.
- Đổi loại operator hoặc port contract.
- Đổi state serializer.
- Đổi semantics window hoặc checkpoint.

Schema nên đánh dấu hoặc tài liệu hóa khả năng reload của từng trường. Không nên cho phép hot reload topology bằng cách sửa object dùng chung giữa các worker.

## 4. Schema validation: kiểm tra cấu trúc trước khi chạy

Schema mô tả cấu trúc dữ liệu cấu hình và các ràng buộc cơ bản. Với mỗi field, cần xác định:
- Kiểu dữ liệu.
- Bắt buộc hay tùy chọn.
- Giá trị mặc định.
- Miền giá trị.
- Đơn vị.
- Enum hợp lệ.
- Có chấp nhận field chưa biết hay không.
- Có chứa secret hoặc chỉ chứa secret reference hay không.

Ví dụ quy tắc:
- parallelism là integer và lớn hơn 0.
- retry.maxAttempts là integer không âm.
- checkpoint.interval là duration dương nếu checkpoint được bật.
- graph.id là chuỗi không rỗng và ổn định.
- node.id phải duy nhất trong graph.
- operator phải tồn tại trong registry.
- credentialsRef phải là reference hợp lệ, không phải mật khẩu thô.

### 4.1. Bốn tầng validation

| Tầng | Câu hỏi | Ví dụ |
| --- | --- | --- |
| Syntax validation | Tài liệu có parse được không? | YAML/JSON đúng cú pháp |
| Schema validation | Field có đúng kiểu và miền giá trị không? | parallelism là số nguyên dương |
| Semantic validation | Các giá trị có hợp lý khi xét cùng nhau không? | exactly-once yêu cầu sink hỗ trợ transaction |
| Graph validation | Các node/edge có tạo thành graph hợp lệ không? | Port tồn tại, kiểu tương thích, không có cycle trái phép |

Một cấu hình parse thành công chưa chắc chạy được. Ví dụ, cả parallelism=8 và partitionCount=4 đều hợp lệ riêng lẻ nhưng policy của hệ thống có thể yêu cầu parallelism không vượt quá giới hạn partition.

### 4.2. Fail fast trước khi cấp phát tài nguyên

Nên hoàn tất validation trước khi:
- Mở kết nối tới broker hoặc database.
- Tạo thread pool.
- Đăng ký consumer.
- Khởi tạo state backend.
- Bắt đầu phát side effect.

Nếu config sai, runtime trả lỗi chỉ rõ path và rule vi phạm, chẳng hạn runtime.parallelism must be greater than zero. Không nên đợi tới lúc worker chạy mới phát hiện một port không tồn tại.

### 4.3. Unknown fields

Có hai chính sách thường gặp:
- **Strict:** từ chối field không biết, giúp phát hiện typo và config viết sai.
- **Permissive:** bỏ qua field chưa biết, giúp reader cũ đọc config mới có field bổ sung.

Strict hữu ích trong deployment nội bộ đã kiểm soát version. Permissive hữu ích cho một số schema trao đổi cần forward compatibility. Dù chọn cách nào, phải nhất quán và có cảnh báo khi bỏ qua field để tránh lỗi cấu hình bị che giấu.

## 5. Kiểm tra graph: node, port, edge và kiểu dữ liệu

Graph definition cần được kiểm tra như một chương trình có kiểu.

### 5.1. Node identity và operator contract

Mỗi node nên có:
- ID duy nhất trong graph.
- Operator type hoặc implementation reference.
- Input ports và output ports.
- Schema/type của từng port.
- Cardinality: một input, nhiều input hay input tùy chọn.
- State contract nếu operator có state.
- Config riêng đã được validate theo operator schema.

Node ID cần ổn định qua những lần deploy nếu runtime dùng nó để gắn state, metric hoặc checkpoint. Đổi tên node tùy tiện có thể khiến runtime xem đó là operator mới và không tìm thấy state cũ.

### 5.2. Edge validation

Mỗi edge cần kiểm tra:
1. Node nguồn và node đích tồn tại.
2. Output port và input port tồn tại.
3. Kiểu dữ liệu tương thích.
4. Cardinality của input không bị vi phạm.
5. Không tạo edge trùng nếu graph contract không cho phép.
6. Ranh giới serialization và partitioning được khai báo nếu edge đi qua network.
7. Có adapter tường minh khi cần chuyển schema hoặc kiểu.

~~~mermaid
flowchart LR
    S["Source<br/>OrderV1"] -->|"out: OrderV1"| A["Adapter<br/>OrderV1 → OrderV2"]
    A -->|"out: OrderV2"| V["Validator<br/>input: OrderV2"]
    V -->|"valid: ValidOrder"| K["Sink<br/>input: ValidOrder"]
~~~

Nếu output port phát OrderV1 nhưng input port nhận OrderV2, không nên coi hai kiểu là tương thích chỉ vì tên gần giống. Cần schema compatibility rule hoặc adapter có phiên bản rõ ràng.

### 5.3. Kiểm tra chu trình

Nhiều dataflow graph là DAG và có thể được sắp thứ tự topo để lập lịch. Một cycle trong graph DAG thường là lỗi cấu hình.

Một số hệ thống hỗ trợ feedback loop, iteration hoặc cyclic dataflow. Khi đó cycle phải được khai báo bằng construct chuyên biệt, có semantics về state, termination, iteration limit hoặc watermark. Không nên chấp nhận mọi cycle một cách mặc định.

~~~mermaid
flowchart TD
    A["Parse config"] --> B["Validate node IDs"]
    B --> C["Validate ports and types"]
    C --> D["Validate cardinality"]
    D --> E["Validate DAG / explicit feedback"]
    E --> F["Build execution plan"]
    F --> G["Allocate resources and run"]
~~~

## 6. Schema dữ liệu và compatibility

Event schema thay đổi theo thời gian khi sản phẩm thêm field, đổi kiểu hoặc thay cấu trúc. Producer và consumer có thể được deploy ở thời điểm khác nhau, vì vậy cần định nghĩa compatibility.

Ba khái niệm thường dùng, xét từ góc nhìn reader:

- **Backward compatibility:** reader phiên bản mới có thể đọc dữ liệu được writer phiên bản cũ tạo ra.
- **Forward compatibility:** reader phiên bản cũ có thể đọc dữ liệu do writer phiên bản mới tạo ra.
- **Full compatibility:** cả hai chiều đều được hỗ trợ.

Ý nghĩa chính xác còn phụ thuộc schema format và registry. Không nên chỉ dựa vào tên compatibility mode; cần kiểm tra rule của hệ thống đang dùng.

### 6.1. Thay đổi thường tương thích

Các ví dụ có thể tương thích nếu reader/writer tuân theo quy tắc schema:
- Thêm field optional có default hợp lệ.
- Thêm metadata mà reader cũ được phép bỏ qua.
- Thêm một field không làm thay đổi ý nghĩa field cũ.
- Thêm enum value nếu consumer có default/unknown handling.

### 6.2. Thay đổi thường phá vỡ tương thích

- Thêm field bắt buộc mà không có default.
- Xóa field mà consumer cũ vẫn cần.
- Đổi tên field mà không có alias hoặc migration.
- Đổi integer thành string mà không có conversion contract.
- Đổi đơn vị từ milliseconds sang seconds nhưng giữ cùng tên field.
- Thay semantics null, empty và missing.
- Thêm enum value khi consumer cũ reject mọi giá trị không biết.

Một thay đổi có thể parse được nhưng vẫn phá vỡ ý nghĩa nghiệp vụ. Ví dụ field amount vẫn là decimal nhưng đổi từ VND sang USD mà không đổi schema hoặc unit metadata.

### 6.3. Missing, null và default

Cần phân biệt:
- Field không xuất hiện.
- Field xuất hiện với giá trị null.
- Field xuất hiện với giá trị mặc định.
- Field xuất hiện với giá trị rỗng.

Consumer có thể xử lý bốn trường hợp khác nhau. Default phải được áp dụng theo một quy tắc thống nhất; không nên để mỗi operator tự suy diễn.

## 7. Quy trình schema evolution

Một thay đổi schema an toàn thường theo các bước:

1. Khai báo schema mới và rule compatibility.
2. Kiểm tra schema mới với các schema đã phát hành.
3. Triển khai consumer có thể đọc cả định dạng cũ và mới.
4. Chuyển producer sang phát định dạng mới.
5. Theo dõi dữ liệu cũ còn tồn tại trong topic, queue hoặc storage.
6. Chỉ xóa alias/field cũ khi không còn consumer hoặc dữ liệu cần hỗ trợ.
7. Cập nhật tài liệu, registry và compatibility test.

~~~mermaid
flowchart LR
    O["Schema v1"] --> C["Consumer supports v1 and v2"]
    C --> P["Producer emits v2"]
    P --> M["Migrate retained data if needed"]
    M --> R["Retire v1 after usage reaches zero"]
~~~

### 7.1. Expand-and-contract

Khi đổi field, có thể dùng chiến lược expand-and-contract:
- Giai đoạn expand: thêm field mới, vẫn đọc field cũ.
- Giai đoạn chuyển tiếp: producer ghi field mới; consumer ưu tiên field mới nhưng còn fallback field cũ.
- Giai đoạn contract: sau khi toàn bộ consumer và dữ liệu lưu trữ đã chuyển, mới bỏ field cũ.

Cách này giảm yêu cầu deploy đồng thời tất cả producer và consumer.

### 7.2. Adapter ở ranh giới graph

Nếu source phát schema cũ nhưng operator downstream yêu cầu schema mới, đặt adapter rõ ràng ở ranh giới. Adapter cần có version, test và metric cho số record conversion thất bại.

Không nên âm thầm ép kiểu trong mọi operator vì sẽ làm khó truy vết khi một record bị chuyển sai.

## 8. Phiên bản graph và graph fingerprint

Graph version mô tả một lần phát hành định nghĩa graph. Revision có thể tăng theo mỗi lần thay đổi cấu hình. Fingerprint là hash của biểu diễn graph đã chuẩn hóa, dùng để nhận diện nội dung chính xác.

Ba giá trị này khác nhau:

| Giá trị | Mục đích | Có cần ổn định không? |
| --- | --- | --- |
| graphId | Định danh graph qua các lần phát hành | Ổn định |
| graphVersion/revision | Theo dõi lịch sử phát hành | Tăng hoặc đổi theo policy |
| graphFingerprint | Nhận diện nội dung cấu hình cụ thể | Giống nhau nếu nội dung chuẩn hóa giống nhau |

Ví dụ:
- graphId: order-validation.
- graphVersion: 1.4.0.
- revision: 17.
- fingerprint: SHA-256 của canonical graph definition.

### 8.1. Vì sao cần canonicalization?

Hai YAML có thể mô tả cùng một graph nhưng khác thứ tự key hoặc format. Nếu hash trực tiếp byte gốc, fingerprint có thể khác dù semantics giống nhau.

Canonicalization nên:
- Chuẩn hóa thứ tự key trong map.
- Chuẩn hóa cách biểu diễn duration, enum và number.
- Áp dụng default trước khi hash nếu default là một phần semantics.
- Chuẩn hóa thứ tự node/edge khi thứ tự khai báo không có ý nghĩa.
- Giữ thứ tự nếu operator contract yêu cầu thứ tự.
- Loại bỏ comment và formatting.
- Xác định rõ field metadata nào không ảnh hưởng execution.

Không đưa secret value vào fingerprint. Nên hash secret reference/version hoặc policy reference, đồng thời bảo vệ fingerprint khỏi việc tiết lộ thông tin cấu hình nhạy cảm.

### 8.2. Fingerprint không thay thế version

Fingerprint trả lời “nội dung này có giống nội dung kia không?”. Version trả lời “đây là lần phát hành nào và quan hệ thay đổi ra sao?”. Hai lần phát hành có thể có fingerprint giống nhau nếu chỉ metadata release thay đổi; một fingerprint mới cũng không tự cho biết migration nào cần chạy.

## 9. Phân biệt các version trong vòng đời dataflow

Một graph có thể đồng thời chứa nhiều version:

| Version | Thay đổi khi nào? | Tác động chính |
| --- | --- | --- |
| Config schema version | Cấu trúc config thay đổi | Parser/validator và migration config |
| Graph version | Topology hoặc semantics graph thay đổi | Execution plan |
| Event schema version | Record qua port thay đổi | Producer/consumer compatibility |
| Operator implementation version | Code operator thay đổi | Runtime behavior và state contract |
| State schema version | Cấu trúc state thay đổi | Restore/checkpoint migration |
| Checkpoint format version | Engine đổi định dạng snapshot | Khả năng đọc checkpoint |
| Deployment revision | Mỗi lần phát hành cấu hình/runtime | Audit, rollout, rollback |

Không nên tăng tất cả version mỗi khi có một thay đổi. Chọn version theo contract bị thay đổi và ghi quan hệ tương thích giữa các lớp.

### 9.1. Semantic versioning

Nếu dùng semantic versioning:
- MAJOR cho thay đổi phá vỡ contract.
- MINOR cho thay đổi tương thích có thêm chức năng.
- PATCH cho sửa lỗi không đổi contract công khai.

Semantic version hữu ích cho API hoặc graph contract. Revision tăng đơn điệu hữu ích để audit từng lần deploy. Có thể dùng cả hai nhưng cần nói rõ ý nghĩa.

### 9.2. Version của operator và state

Operator code mới có thể giữ cùng input/output schema nhưng thay đổi cách biểu diễn state. Ngược lại, event schema có thể đổi mà state nội bộ operator không đổi.

Vì vậy, operator cần khai báo state schema version hoặc serializer snapshot riêng. Không suy ra khả năng restore chỉ từ graph version.

## 10. State và checkpoint compatibility

Checkpoint chứa state của operator, source offset, timer và metadata cần để phục hồi. Khi graph thay đổi, runtime phải xác định state cũ có thể gắn vào operator mới hay không.

Các câu hỏi:
- Operator ID có giữ ổn định không?
- Key và partitioning có đổi không?
- State serializer có đọc được dữ liệu cũ không?
- Operator mới có cần thêm/bớt state không?
- Window definition hoặc timer semantics có thay đổi không?
- Source offset và sink transaction có thể phục hồi cùng nhau không?

### 10.1. Ba trường hợp thay đổi

| Loại thay đổi | Hướng xử lý thường gặp |
| --- | --- |
| Thay đổi không ảnh hưởng state | Restore trực tiếp nếu runtime xác nhận tương thích |
| State schema thay đổi nhưng có mapping | Chạy migration hoặc transform state |
| State semantics không thể chuyển đổi | Drain/stop, tạo state mới hoặc replay từ nguồn |

Không được restore checkpoint chỉ vì file tồn tại. Runtime cần xác minh operator identity, state schema và checkpoint format.

### 10.2. Giữ operator identity ổn định

Nếu đổi tên node chỉ để làm đẹp config, runtime có thể không còn ánh xạ state cũ tới node mới. Nên tách display name khỏi stable operator ID.

Nếu thực sự thay operator bằng một implementation mới, phải khai báo mapping hoặc migration rõ ràng. Không tái sử dụng ID cho một operator có semantics hoàn toàn khác nếu điều đó khiến runtime gắn nhầm state.

### 10.3. Thay đổi key hoặc partitioning

Đổi key partition có thể chuyển state sang worker khác. Cần rescale/repartition state theo key mới hoặc replay dữ liệu. Chỉ tăng parallelism không luôn đơn giản nếu state backend gắn state với subtask index.

Hãy xem partition strategy là một phần của state contract và deployment plan.

## 11. Migration cấu hình và migration state

Migration cấu hình chuyển tài liệu cũ sang cấu trúc mới. Migration state chuyển dữ liệu runtime đang lưu sang cấu trúc mà operator mới hiểu.

Hai việc này có thể xảy ra độc lập.

Ví dụ:
- Config v1 dùng workers; config v2 dùng parallelism.
- State v1 lưu total và count; state v2 bổ sung lastUpdated.
- Event v1 dùng customer; event v2 tách customerId và region.

### 11.1. Migration config cần xác định nguồn gốc

Một migration tốt cần:
- Biết schema version đầu vào.
- Biết version đích.
- Chuyển đổi có tính xác định.
- Báo lỗi nếu không thể chuyển.
- Giữ lại bản config gốc để audit.
- Không tự động ghi đè tài liệu gốc khi chưa có transaction/version check.

Nếu workers được đổi thành parallelism, migration phải biết workers cũ có cùng ý nghĩa không. Nếu semantics thay đổi, cần migration logic chứ không chỉ rename field.

### 11.2. Migration state cần có kế hoạch phục hồi

State migration có thể:
- Chạy offline trước deployment.
- Chạy khi restore checkpoint.
- Dùng adapter đọc cả state cũ và mới trong giai đoạn chuyển tiếp.
- Replay event từ một checkpoint/offset cũ vào graph mới.

Phải đo thời gian, dung lượng và khả năng rollback. Một khi state đã chuyển đổi một chiều, rollback có thể cần migration ngược hoặc checkpoint/savepoint cũ.

## 12. Cập nhật cấu hình khi graph đang chạy

Hot reload có thể hữu ích nhưng cần semantics rõ ràng.

Một quy trình cập nhật an toàn:
1. Nhận cấu hình revision mới.
2. Parse và validate đầy đủ.
3. Tạo immutable snapshot.
4. Kiểm tra trường nào được phép reload.
5. Gửi snapshot/version tới worker.
6. Worker áp dụng tại ranh giới an toàn, ví dụ đầu batch hoặc epoch.
7. Coordinator xác nhận mọi worker đã áp dụng cùng revision.
8. Ghi audit và metric.

~~~mermaid
sequenceDiagram
    participant C as Config service
    participant M as Coordinator
    participant A as Worker A
    participant B as Worker B
    C->>M: New config revision 18
    M->>M: Parse, validate, classify changes
    M->>A: Apply snapshot 18
    M->>B: Apply snapshot 18
    A-->>M: Applied revision 18
    B-->>M: Applied revision 18
    M-->>C: Revision 18 active
~~~

Nếu một worker chưa áp dụng, coordinator cần retry, rollback revision hoặc tạm dừng graph. Không nên báo revision mới đã active khi các worker đang chạy hai cấu hình khác nhau mà semantics không cho phép.

### 12.1. Atomic snapshot

Không mutate từng field trong object cấu hình đang được nhiều thread đọc. Hãy xây snapshot mới, validate xong rồi thay reference nguyên tử hoặc áp dụng qua message có version.

Một task nên biết nó đang xử lý theo config revision nào. Với batch/epoch, giữ một revision cố định trong suốt đơn vị công việc để tránh một batch nửa cũ nửa mới.

## 13. Secrets và cấu hình nhạy cảm

Cấu hình graph thường cần credential cho broker, database hoặc API. Secret cần được quản lý riêng:

- Config lưu secret reference hoặc key name.
- Secret manager kiểm soát quyền đọc và rotation.
- Log chỉ ghi reference đã được phép, không ghi secret value.
- Fingerprint không chứa secret thô.
- Snapshot/config artifact có quyền truy cập phù hợp.
- Rotation cần xác định client reload secret hay cần reconnect.

Không nên commit password, token hoặc private key vào graph YAML, source control hay error message. Cũng không nên coi một secret reference là bằng chứng worker đã có quyền truy cập; quyền phải được kiểm tra ở runtime.

## 14. Rollout, canary và rollback graph

Một thay đổi graph nên đi qua pipeline phát hành:

1. Parse và schema validation.
2. Semantic và graph validation.
3. Kiểm tra operator registry và plugin availability.
4. Kiểm tra schema compatibility.
5. Lập execution plan và ước lượng tài nguyên.
6. Kiểm tra state/checkpoint compatibility.
7. Chạy canary hoặc shadow nếu có thể.
8. Rollout theo revision.
9. Theo dõi lỗi, throughput, lag, checkpoint và state.
10. Rollback hoặc pause nếu vượt ngưỡng.

~~~mermaid
flowchart TD
    C["Graph config revision"] --> V["Validate schema and graph"]
    V --> S["Check data/state compatibility"]
    S --> P["Build execution plan"]
    P --> K["Canary / shadow"]
    K --> Q{"Health checks pass?"}
    Q -->|"Yes"| R["Roll out revision"]
    Q -->|"No"| B["Rollback or reject"]
    R --> M["Monitor and record revision"]
~~~

### 14.1. Rollback không chỉ là đổi YAML về bản cũ

Nếu graph mới đã ghi state hoặc output theo schema mới, graph cũ có thể không đọc được. Rollback cần xem:
- Checkpoint/savepoint nào còn dùng được?
- State có cần migrate ngược không?
- Sink có ghi record theo event schema mới không?
- Source offset đã commit tới đâu?
- Side effect đã xảy ra có thể đảo ngược hay không?

Một deployment revision cũ không đồng nghĩa dữ liệu runtime tự quay lại trạng thái cũ.

### 14.2. Canary và shadow

Canary chạy một phần traffic hoặc một partition trên graph mới, rồi so sánh metric và kết quả với graph cũ. Shadow có thể gửi bản sao input vào graph mới nhưng không commit side effect, giúp so sánh output.

Cần bảo đảm shadow không gửi email, thanh toán hoặc ghi dữ liệu nghiệp vụ trùng. Sink của shadow nên bị giới hạn hoặc ghi vào namespace riêng.

## 15. Java 17: cấu hình có kiểu và kiểm tra graph trước khi chạy

Ví dụ sau minh họa hai phần:
- RuntimeConfig kiểm tra tham số vận hành.
- GraphDefinition và GraphValidator kiểm tra node, port, kiểu dữ liệu, cardinality và cycle của graph DAG.

~~~java
import java.time.Duration;
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public class GraphConfigurationExample {
    record RuntimeConfig(
        int parallelism,
        Duration checkpointInterval,
        Duration shutdownTimeout,
        int maxRetries
    ) {
        RuntimeConfig {
            Objects.requireNonNull(checkpointInterval);
            Objects.requireNonNull(shutdownTimeout);

            if (parallelism < 1) {
                throw new IllegalArgumentException(
                    "parallelism must be positive");
            }
            if (checkpointInterval.isNegative()
                    || checkpointInterval.isZero()) {
                throw new IllegalArgumentException(
                    "checkpointInterval must be positive");
            }
            if (shutdownTimeout.isNegative()
                    || shutdownTimeout.isZero()) {
                throw new IllegalArgumentException(
                    "shutdownTimeout must be positive");
            }
            if (maxRetries < 0) {
                throw new IllegalArgumentException(
                    "maxRetries cannot be negative");
            }
        }
    }

    record NodeSpec(
        String id,
        Map<String, String> inputPorts,
        Map<String, String> outputPorts,
        Set<String> requiredInputs,
        Set<String> multiInputPorts
    ) {
        NodeSpec {
            if (id == null || id.isBlank()) {
                throw new IllegalArgumentException(
                    "node id cannot be blank");
            }
            inputPorts = Map.copyOf(inputPorts);
            outputPorts = Map.copyOf(outputPorts);
            requiredInputs = Set.copyOf(requiredInputs);
            multiInputPorts = Set.copyOf(multiInputPorts);

            if (!inputPorts.keySet().containsAll(requiredInputs)) {
                throw new IllegalArgumentException(
                    "required input is not declared for node " + id);
            }
            if (!inputPorts.keySet().containsAll(multiInputPorts)) {
                throw new IllegalArgumentException(
                    "multi-input port is not declared for node " + id);
            }
        }
    }

    record Edge(
        String fromNode,
        String fromPort,
        String toNode,
        String toPort
    ) {}

    record GraphDefinition(
        String graphId,
        int configSchemaVersion,
        String graphVersion,
        List<NodeSpec> nodes,
        List<Edge> edges
    ) {
        GraphDefinition {
            if (graphId == null || graphId.isBlank()) {
                throw new IllegalArgumentException(
                    "graphId cannot be blank");
            }
            if (configSchemaVersion != 2) {
                throw new IllegalArgumentException(
                    "unsupported config schema version");
            }
            Objects.requireNonNull(graphVersion);
            nodes = List.copyOf(nodes);
            edges = List.copyOf(edges);
        }
    }

    static final class GraphValidator {
        static List<String> validateAndOrder(GraphDefinition graph) {
            Map<String, NodeSpec> byId = new LinkedHashMap<>();
            for (NodeSpec node : graph.nodes()) {
                if (byId.putIfAbsent(node.id(), node) != null) {
                    throw new IllegalArgumentException(
                        "duplicate node id: " + node.id());
                }
            }

            Map<String, List<String>> outgoing = new HashMap<>();
            Map<String, Integer> indegree = new HashMap<>();
            Map<String, Map<String, Integer>> inputCounts =
                new HashMap<>();

            for (String nodeId : byId.keySet()) {
                outgoing.put(nodeId, new ArrayList<>());
                indegree.put(nodeId, 0);
                inputCounts.put(nodeId, new HashMap<>());
            }

            Set<Edge> uniqueEdges = new HashSet<>();

            for (Edge edge : graph.edges()) {
                if (!uniqueEdges.add(edge)) {
                    throw new IllegalArgumentException(
                        "duplicate edge: " + edge);
                }

                NodeSpec source = byId.get(edge.fromNode());
                NodeSpec target = byId.get(edge.toNode());

                if (source == null || target == null) {
                    throw new IllegalArgumentException(
                        "edge references an unknown node: " + edge);
                }

                String outputType =
                    source.outputPorts().get(edge.fromPort());
                String inputType =
                    target.inputPorts().get(edge.toPort());

                if (outputType == null || inputType == null) {
                    throw new IllegalArgumentException(
                        "edge references an unknown port: " + edge);
                }

                if (!outputType.equals(inputType)) {
                    throw new IllegalArgumentException(
                        "port type mismatch: " + edge);
                }

                Map<String, Integer> counts =
                    inputCounts.get(edge.toNode());
                int count = counts.merge(edge.toPort(), 1, Integer::sum);

                if (count > 1
                        && !target.multiInputPorts().contains(edge.toPort())) {
                    throw new IllegalArgumentException(
                        "input port accepts only one edge: "
                            + edge.toNode() + "." + edge.toPort());
                }

                outgoing.get(edge.fromNode()).add(edge.toNode());
                indegree.merge(edge.toNode(), 1, Integer::sum);
            }

            for (NodeSpec node : byId.values()) {
                Map<String, Integer> counts = inputCounts.get(node.id());
                for (String required : node.requiredInputs()) {
                    if (counts.getOrDefault(required, 0) == 0) {
                        throw new IllegalArgumentException(
                            "missing required input: "
                                + node.id() + "." + required);
                    }
                }
            }

            ArrayDeque<String> ready = new ArrayDeque<>();
            indegree.forEach((nodeId, degree) -> {
                if (degree == 0) {
                    ready.addLast(nodeId);
                }
            });

            List<String> order = new ArrayList<>();
            while (!ready.isEmpty()) {
                String current = ready.removeFirst();
                order.add(current);

                for (String next : outgoing.get(current)) {
                    int remaining = indegree.merge(next, -1, Integer::sum);
                    if (remaining == 0) {
                        ready.addLast(next);
                    }
                }
            }

            if (order.size() != byId.size()) {
                throw new IllegalArgumentException(
                    "cycle detected; declare a supported feedback construct");
            }

            return List.copyOf(order);
        }
    }

    public static void main(String[] args) {
        RuntimeConfig runtime = new RuntimeConfig(
            8,
            Duration.ofSeconds(30),
            Duration.ofSeconds(20),
            3
        );

        NodeSpec source = new NodeSpec(
            "orders-source",
            Map.of(),
            Map.of("out", "OrderV2"),
            Set.of(),
            Set.of()
        );

        NodeSpec validator = new NodeSpec(
            "validate-order",
            Map.of("in", "OrderV2"),
            Map.of("valid", "ValidOrder"),
            Set.of("in"),
            Set.of()
        );

        NodeSpec sink = new NodeSpec(
            "orders-sink",
            Map.of("in", "ValidOrder"),
            Map.of(),
            Set.of("in"),
            Set.of()
        );

        GraphDefinition graph = new GraphDefinition(
            "order-validation",
            2,
            "1.4.0",
            List.of(source, validator, sink),
            List.of(
                new Edge("orders-source", "out",
                         "validate-order", "in"),
                new Edge("validate-order", "valid",
                         "orders-sink", "in")
            )
        );

        List<String> executionOrder =
            GraphValidator.validateAndOrder(graph);

        System.out.println("parallelism=" + runtime.parallelism());
        System.out.println("graphVersion=" + graph.graphVersion());
        System.out.println("executionOrder=" + executionOrder);
    }
}
~~~

Kết quả dự kiến:

~~~text
parallelism=8
graphVersion=1.4.0
executionOrder=[orders-source, validate-order, orders-sink]
~~~

Ví dụ dùng schema version 2 và chỉ validate graph DAG. Runtime thực tế cần bổ sung operator registry, schema registry, adapter, feedback construct, security policy và state compatibility. Kiểm tra kiểu trong ví dụ dùng tên type chính xác; hệ thống thực tế có thể cần quy tắc tương thích schema thay vì so sánh chuỗi đơn giản.

## 16. Kiểm thử cấu hình và phiên bản

Cấu hình và graph definition nên được kiểm thử trước deployment, không chỉ kiểm thử khi worker đang chạy.

| Kịch bản | Kết quả cần xác minh |
| --- | --- |
| Config parse sai | Báo lỗi cú pháp có vị trí |
| Thiếu field bắt buộc | Báo đúng config path |
| Giá trị ngoài miền | Reject trước khi cấp phát resource |
| Field không biết | Xử lý đúng strict/permissive policy |
| Node ID trùng | Graph validation thất bại |
| Edge trỏ tới node/port không tồn tại | Reject graph |
| Port type không tương thích | Yêu cầu adapter hoặc schema rule |
| Required input chưa nối | Reject graph |
| Cycle ngoài feedback construct | Reject graph DAG |
| Schema mới thêm optional field | Compatibility test pass theo policy |
| Schema đổi field bắt buộc | Compatibility check phát hiện breaking change |
| Restore checkpoint cũ | Xác minh operator/state compatibility |
| Config reload một phần worker thất bại | Không công bố revision active sai |
| Rollback sau state migration | Khôi phục được checkpoint hoặc migration ngược |

### 16.1. Golden config và compatibility test

Lưu các cấu hình đại diện đã phát hành làm test fixture. Với mỗi thay đổi schema:
- Parse cấu hình cũ bằng reader mới.
- Kiểm tra migration cũ → mới.
- Validate graph sau migration.
- So sánh execution plan nếu thay đổi được cho là không ảnh hưởng semantics.
- Kiểm tra config mới với policy strict/permissive đã chọn.

### 16.2. Kiểm thử fingerprint

Tạo hai tài liệu khác formatting nhưng cùng semantics; sau canonicalization, fingerprint phải giống nhau. Thay đổi một field ảnh hưởng execution thì fingerprint phải khác.

Test cần xác định rõ field nào có ý nghĩa execution và field nào chỉ là metadata. Nếu không, fingerprint có thể thay đổi quá thường xuyên hoặc bỏ sót thay đổi quan trọng.

## 17. Lỗi thiết kế thường gặp

| Dấu hiệu | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Graph chạy được ở dev nhưng lỗi ở production | Defaults và override không được quản lý thống nhất | Snapshot config sau khi resolve precedence |
| Worker dùng cấu hình khác revision | Hot reload không nguyên tử | Apply immutable snapshot theo epoch |
| Config parse được nhưng graph không chạy | Chỉ kiểm tra syntax, thiếu semantic/graph validation | Validate trước khi cấp phát tài nguyên |
| Node không phục hồi được state cũ | Đổi node ID hoặc state schema không có migration | Stable operator ID và state migration |
| Consumer lỗi sau khi thêm field | Compatibility policy không phù hợp | Test backward/forward compatibility |
| Rollback không đọc được checkpoint | State đã chuyển đổi một chiều | Giữ savepoint và kế hoạch migration ngược |
| Fingerprint đổi dù graph không đổi | Hash byte YAML trực tiếp | Canonicalize trước khi hash |
| Secret lộ trong log/config artifact | Lưu credential thô hoặc in toàn config | Dùng secret reference và redaction |
| Graph có cycle ngoài dự kiến | Không kiểm tra DAG/feedback construct | Cycle validation và loop contract |
| Version tăng không có ý nghĩa | Dùng chung một version cho mọi lớp | Tách config, graph, event, operator và state version |
| Adapter chuyển đổi âm thầm | Không có version/metric/test | Khai báo adapter tường minh và theo dõi conversion |

## 18. Bài tập thực hành

Một graph xử lý đơn hàng có source Kafka, operator ValidateOrder, operator EnrichCustomer, aggregate theo customerId và database sink.

Phiên bản hiện tại:
- Config schema version 1.
- Graph version 1.2.0.
- Event schema OrderV1 có orderId, customerId và amount.
- Aggregate state version 1 lưu sum và count.
- Parallelism là 4.

Yêu cầu thay đổi:
- Thêm field currency vào Order.
- Đổi config workers thành parallelism.
- Tăng parallelism lên 8.
- Thêm operator FraudCheck trước sink.
- Thay aggregate state để lưu thêm lastUpdated.
- Triển khai graph mới trong khi graph cũ vẫn đang chạy.

Hãy trả lời:

1. Phân loại mỗi thay đổi thuộc config schema, graph topology, event schema, runtime config hay state schema.
2. Đề xuất cách thêm currency để consumer cũ vẫn xử lý được dữ liệu trong giai đoạn chuyển tiếp.
3. Viết quy tắc migration workers → parallelism và xác định trường hợp migration không thể tự động.
4. Giải thích vì sao tăng parallelism có thể cần rescale state theo customerId.
5. Xác định input/output port và type contract của FraudCheck.
6. Cho biết khi nào cần tăng graph version hoặc deployment revision.
7. Thiết kế cách migration aggregate state version 1 sang version 2.
8. Nêu cách tạo graph fingerprint ổn định khi thứ tự key YAML thay đổi.
9. Đề xuất rollout/canary và điều kiện rollback.
10. Liệt kê các compatibility test cần chạy trước khi phát hành.

### Gợi ý đối chiếu

- currency là event schema change; workers → parallelism là config schema migration; thêm FraudCheck là graph topology/operator contract change; lastUpdated là state schema change; parallelism 8 là runtime configuration.
- Có thể thêm currency optional với default rõ ràng hoặc adapter đọc cả OrderV1 và OrderV2; không được đoán đơn vị tiền tệ.
- Nếu workers và parallelism có cùng semantics, migration có thể rename; nếu workers từng biểu diễn số worker vật lý còn parallelism là số subtask, cần mapping có chủ đích.
- Rescale phải phân phối lại state theo key group/partition contract, không chỉ đổi số thread.
- FraudCheck nhận ValidOrder và phát ApprovedOrder/RejectedOrder hoặc một union type có contract rõ.
- Graph version thay khi topology/semantics công khai đổi; deployment revision tăng mỗi lần phát hành; config schema version tăng khi cấu trúc config thay đổi.
- State migration bổ sung lastUpdated với default/migration rule xác định; giữ checkpoint cũ để rollback.
- Fingerprint dựa trên canonical representation sau khi resolve defaults và chuẩn hóa field có ý nghĩa execution.
- Canary cần tránh side effect trùng; rollback phải kiểm tra checkpoint, sink schema và state migration.
- Compatibility test bao gồm config migration, event reader/writer, graph ports, state restore, fingerprint và rollout consistency.

## 19. Ghi nhớ

- Cấu hình runtime, graph definition, event schema, operator contract và state schema là các lớp khác nhau.
- Cấu hình khai báo cần defaults, precedence, units và immutable snapshot rõ ràng.
- Validation gồm syntax, schema, semantic và graph validation; nên fail fast trước khi mở resource.
- Graph cần kiểm tra node ID, port, type, cardinality, edge và cycle/feedback contract.
- Backward, forward và full compatibility phải được định nghĩa từ góc nhìn reader/writer và schema registry thực tế.
- Thay đổi field cần xem missing, null, default, unit và semantics; expand-and-contract giúp triển khai theo giai đoạn.
- graphId, graphVersion/revision và graphFingerprint có mục đích khác nhau.
- Config schema, event schema, operator, state, checkpoint và deployment đều có version riêng.
- Restore checkpoint cần xác minh operator identity, state schema, partitioning và checkpoint format.
- Rollback cần xem state, offset, sink và side effect; đổi config về bản cũ chưa đủ.
- Secret chỉ nên được tham chiếu qua secret manager; không ghi giá trị thô vào config hoặc fingerprint.
- Cập nhật runtime phải áp dụng snapshot nhất quán cho worker theo revision/epoch.

Khi thiết kế một chương trình dataflow, hãy xác định **cấu hình nào mô tả graph, schema nào bảo vệ contract dữ liệu, version nào điều khiển migration và checkpoint nào có thể phục hồi**. Các ranh giới rõ ràng giúp graph có thể được kiểm tra, triển khai, nâng cấp và quay lui một cách có kiểm soát.
