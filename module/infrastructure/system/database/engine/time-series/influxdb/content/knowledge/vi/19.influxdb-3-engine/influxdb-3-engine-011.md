# Phân biệt bộ máy lưu trữ của Core và các lựa chọn Enterprise

## Mục tiêu: hiểu đúng định dạng lưu trữ, topology và phạm vi tính năng

InfluxDB 3 có hai sản phẩm tự quản lý thường được đem ra so sánh: **InfluxDB 3 Core** và **InfluxDB 3 Enterprise**. Cả hai cùng thuộc thế hệ InfluxDB 3, dùng mô hình dữ liệu và các API truy vấn của v3, nhưng khác nhau về cách triển khai, khả năng vận hành nhiều node, truy vấn dữ liệu lịch sử và lựa chọn storage engine.

Điểm dễ gây nhầm là gọi Core là “Parquet” và Enterprise là “Pacha Tree” như thể tên sản phẩm luôn quyết định duy nhất định dạng dữ liệu. Thực tế cần phân biệt hai lớp:

1. **Edition/sản phẩm:** Core hay Enterprise quyết định license, topology và tập tính năng được cung cấp.
2. **Storage engine đang hoạt động:** Parquet hay storage engine nâng cấp của Enterprise (`.pt`, thường được gọi theo tên Pacha Tree) quyết định cách dữ liệu được tổ chức, ghi, compaction và đọc trên đĩa/object store.

Theo tài liệu InfluxDB 3 hiện hành được đối chiếu ở dòng 3.12:

- InfluxDB 3 Core **luôn dùng Parquet storage engine**.
- InfluxDB 3 Enterprise hỗ trợ storage engine nâng cấp bên cạnh Parquet.
- Cluster Enterprise mới mặc định dùng storage engine nâng cấp.
- Cluster Enterprise khởi tạo từ 3.10 trở xuống có thể vẫn chạy Parquet cho đến khi được nâng cấp rõ ràng.

Vì vậy, khi điều tra một hệ thống Enterprise, phải xác định cả phiên bản và engine đang hoạt động. Chỉ nhìn tên binary hoặc license là chưa đủ.

Sau bài học, bạn có thể:

- Phân biệt Core, Enterprise, Cloud và các lựa chọn triển khai liên quan.
- Mô tả luồng ghi và persistence của Parquet engine.
- Giải thích file `.pt`, column families và compaction của storage engine nâng cấp.
- Hiểu các trường hợp Enterprise vẫn còn dùng Parquet.
- Đọc đúng ý nghĩa của hybrid query trong migration.
- Đánh giá tác động của HA, read replicas, object store và node modes.
- Chọn sản phẩm/engine theo tải ingest, kiểu query, thời gian lưu trữ và yêu cầu sẵn sàng.

## 1. Hai lớp cần tách biệt: sản phẩm và storage engine

### 1.1. Core và Enterprise là edition

InfluxDB 3 Core là bản mã nguồn mở, miễn phí, chạy single-node. Nó phù hợp với edge, phát triển, thử nghiệm và workload mà một node đáp ứng đủ thông lượng cũng như yêu cầu sẵn sàng.

InfluxDB 3 Enterprise được xây dựng trên Core và bổ sung các khả năng phục vụ production, gồm:

- High availability và triển khai nhiều node.
- Read replicas.
- Khả năng truy vấn lịch sử và single-series indexing.
- Các tùy chọn vận hành, hỗ trợ và chứng nhận dành cho Enterprise.
- Storage engine nâng cấp để tối ưu truy vấn chuỗi chọn lọc, schema rộng và compaction.

Một số tính năng trên trang tổng quan sản phẩm có thể mang nhãn “coming soon” hoặc thay đổi theo phiên bản/license. Không coi mọi tính năng được quảng bá là đã có trong mọi bản Enterprise; kiểm tra release notes và feature matrix của đúng phiên bản.

Hai capability Enterprise cũng cần được hiểu riêng với định dạng file:

- **Historical query capability:** mở rộng khả năng truy vấn dữ liệu lịch sử dài hạn; Core được tối ưu cho dữ liệu recent và real-time.
- **Single-series indexing:** bổ sung cách index phục vụ truy vấn chọn lọc một series. Đây là khả năng index/query, không phải tên của storage engine và cũng không đồng nghĩa với column family.

### 1.2. Parquet và .pt là hai storage engine

| Sản phẩm / trạng thái triển khai | Storage engine | Ý nghĩa |
|---|---|---|
| InfluxDB 3 Core | Parquet | Core luôn ghi và lưu dữ liệu bằng Parquet |
| Enterprise cluster mới theo mặc định hiện hành | Storage engine nâng cấp, file .pt | Tổ chức dữ liệu theo column family và series key; compaction được cải tiến |
| Enterprise cluster khởi tạo trên 3.10 hoặc cũ hơn, chưa migration | Parquet | Vẫn chạy engine cũ cho đến khi nâng cấp |
| Enterprise cluster đang migration | Parquet + .pt | Hybrid query đọc cả hai storage layer |
| Enterprise cluster đã nâng cấp xong | .pt | Dữ liệu đã chuyển sang engine nâng cấp; Parquet engine options cũ không còn tác dụng |

Điểm cần nhớ: **Enterprise không đồng nghĩa mọi cluster đều đang chạy .pt**. Một cluster Enterprise cũ vẫn có thể đang dùng Parquet. Ngược lại, Core không có tùy chọn bật storage engine .pt.

## 2. Kiến trúc Parquet của InfluxDB 3 Core

### 2.1. Vai trò của Parquet

Apache Parquet là định dạng lưu trữ dạng cột. Dữ liệu được tổ chức thành các cột và nhóm hàng, hỗ trợ nén theo kiểu dữ liệu và chỉ đọc những cột cần thiết cho query. Điều này phù hợp với truy vấn phân tích, tổng hợp và đọc nhiều chuỗi trong một khoảng thời gian.

Trong Core:

- Parquet là định dạng persistence lâu dài.
- Dữ liệu có thể được lưu trên object storage hoặc local file storage.
- Core là single-node; object storage không biến Core thành một cluster nhiều node.
- Core tối ưu cho ingest và query real-time/recent data. Với nhu cầu truy vấn lịch sử dài hạn và tổ chức dữ liệu phục vụ workload production, tài liệu InfluxData định hướng dùng Enterprise.

### 2.2. Luồng ghi và persistence

Luồng ghi Parquet của Core có thể hình dung:

```mermaid
flowchart TD
    A["Client gửi line protocol"] --> B["Validate schema và dữ liệu"]
    B --> C["Write buffer trong RAM"]
    C --> D["WAL được flush"]
    D --> E["Dữ liệu vào queryable buffer"]
    E --> F["Query đọc dữ liệu mới"]
    E --> G["Persistence thành Parquet"]
    G --> H["Object store hoặc local file"]
    H --> I["In-memory file cache"]
    I --> J["Query dữ liệu đã persist"]
```

Các bước:

1. **Validate và write buffer:** server xác thực line protocol, kiểu dữ liệu và schema trước khi nhận dữ liệu.
2. **WAL persistence:** write buffer được flush xuống Write-Ahead Log để dữ liệu có thể phục hồi. Theo mặc định được tài liệu mô tả, WAL flush diễn ra mỗi giây.
3. **Queryable buffer:** sau khi WAL persistence hoàn tất, dữ liệu chuyển vào vùng queryable buffer để query đọc được.
4. **Parquet persistence:** dữ liệu cũ hơn trong queryable buffer được ghi thành Parquet trên object store. Mặc định hiện hành được tài liệu mô tả là khoảng 10 phút mỗi lần; phần dữ liệu gần nhất (mặc định khoảng 5 phút) tiếp tục ở trong bộ nhớ.
5. **In-memory file cache:** các Parquet file mới được cache trong RAM để query gần đây giảm số lần đọc object storage.

Các khoảng 1 giây, 10 phút, 5 phút và giới hạn WAL buffer là **giá trị mặc định**, không phải cam kết thời gian cố định. Chúng có thể thay đổi theo cấu hình, phiên bản và tải hệ thống.

### 2.3. WAL, queryable buffer và Parquet không phải một thứ

| Thành phần | Chức năng | Vai trò đối với query |
|---|---|---|
| Write buffer | Nhận dữ liệu mới trong RAM | Chưa phải nơi persistence lâu dài |
| WAL | Ghi bền vững write trước khi Parquet hóa | WAL đã flush được phản ánh vào queryable buffer |
| Queryable buffer | Giữ dữ liệu gần đây để query | Phục vụ truy vấn real-time/recent |
| Parquet file | Lưu dữ liệu lâu dài trên object store/local file | Phục vụ query sau khi persistence |
| In-memory file cache | Cache file đã persist gần đây | Giảm I/O tới object store |

WAL không phải định dạng dữ liệu phân tích lâu dài. Parquet cũng không thay thế WAL trong đường bảo đảm durability của write. Queryable buffer cho phép dữ liệu mới được đọc trước khi nó được tổ chức thành Parquet file.

### 2.4. Object storage và local file

Core hỗ trợ các lựa chọn object store như Amazon S3, Google Cloud Storage, Azure Blob Storage và các hệ thống S3-compatible như MinIO. Core cũng có thể dùng local file storage để triển khai một node không phụ thuộc dịch vụ object storage bên ngoài.

Nếu dùng object storage, cần kiểm tra semantics mà catalog yêu cầu:

- Strong read-after-write: đọc ngay sau PUT phải thấy object mới.
- Strong list-after-write: LIST ngay sau PUT phải thấy key vừa tạo.
- Conditional PUT/PUT-if-not-exists: hai thao tác tạo cùng key phải được tuần tự hóa, chỉ một thao tác thành công.

Backend không đáp ứng các semantics này có thể gây catalog split-brain, stale read khi khởi động hoặc cảnh báo trạng thái node. Không phải mọi dịch vụ “tương thích S3” đều mặc nhiên đáp ứng đầy đủ các yêu cầu này.

## 3. Storage engine nâng cấp của Enterprise: .pt và column families

### 3.1. Vì sao Enterprise bổ sung engine mới?

Parquet engine phù hợp cho analytical workload. Tuy nhiên, workload có cardinality cao, bảng rộng, schema thưa và query rất chọn lọc theo một series có thể cần:

- Truy vấn một series nhanh hơn.
- Giảm I/O khi chỉ cần một nhóm field nhỏ trong bảng rất rộng.
- Kiểm soát mức dùng CPU/RAM của persistence và compaction tốt hơn.
- Thêm cột động mà không phải viết lại toàn bộ bảng.
- Tổ chức compaction hiệu quả hơn khi ingest liên tục hoặc backfill nhiều khoảng thời gian.

Storage engine nâng cấp của Enterprise giải quyết các mục tiêu này bằng định dạng file .pt, column families và mô hình compaction mới.

### 3.2. File .pt được sắp xếp thế nào?

Dữ liệu trong file .pt được sắp xếp theo:

1. Column family key.
2. Series key.
3. Timestamp.

Cách sắp xếp này hỗ trợ lọc theo family/series/time và tổ chức compaction. Định dạng dùng compression theo kiểu dữ liệu, ví dụ:

- Timestamp: delta-delta RLE.
- Float: Gorilla encoding.
- Chuỗi có cardinality thấp: dictionary encoding.
- Các kiểu khác: encoder phù hợp với đặc tính dữ liệu.

Đây vẫn là định dạng cột phục vụ time-series, nhưng không phải Parquet file. File .pt có cấu trúc và đường compaction riêng; không đọc nó như Parquet bằng công cụ ngoài.

### 3.3. Column family gom những field có quan hệ

Column family nhóm các field liên quan để query chỉ phải đọc vùng dữ liệu cần thiết. Khi ghi line protocol vào Enterprise đang chạy engine nâng cấp, có thể dùng dấu phân cách :: trong field key:

```text
metrics,host=server-a cpu::usage_user=55.2,cpu::usage_sys=12.1,cpu::usage_idle=32.7 1000000000
metrics,host=server-a mem::free=2048i,mem::used=6144i,mem::cached=1024i 1000000000
metrics,host=server-a disk::read_bytes=50000i,disk::write_bytes=32000i 1000000000
```

Kết quả tổ chức:

| Column family | Field |
|---|---|
| cpu | usage_user, usage_sys, usage_idle |
| mem | free, used, cached |
| disk | read_bytes, write_bytes |

Nếu query chỉ đọc field mem::free, storage layer có thể đọc block thuộc family mem và bỏ qua dữ liệu cpu cùng disk. Lợi ích rõ nhất xuất hiện với bảng rất rộng, nhiều field nhưng mỗi query chỉ dùng một nhóm nhỏ.

Quy tắc delimiter:

- Phần trước :: là family name.
- Phần sau :: là field name.
- Chỉ dấu :: đầu tiên có ý nghĩa phân tách; ví dụ a::b::c tạo family a, field b::c.
- Field không khai báo :: được đưa vào các family tự sinh như __0, __1; mỗi family tự sinh chứa tối đa 100 field theo tài liệu hiện hành.

**Phạm vi quan trọng:** column-family syntax là tính năng của storage engine nâng cấp Enterprise. Không coi cpu::usage_user là quy ước bắt buộc của InfluxDB 3 Core hoặc của Enterprise đang chạy Parquet. Nếu ứng dụng ghi schema này nhưng đích đến không chạy engine hỗ trợ column families, không được giả định nó sẽ có cùng hiệu quả lưu trữ.

### 3.4. Schema rộng và thưa

Một bảng telemetry có thể chứa hàng trăm hoặc hàng nghìn field khác nhau:

- Máy chủ A gửi CPU, memory và disk.
- Máy chủ B gửi CPU và network.
- Thiết bị C gửi nhiệt độ, độ ẩm và trạng thái relay.

Nếu schema thay đổi theo thiết bị/phần mềm, nhiều cột có thể không có giá trị ở từng hàng. Engine nâng cấp hướng đến wide-and-sparse schema, hỗ trợ schema evolution và số cột rất lớn mà không cần full-table rewrite cho mỗi lần thêm field.

Column family giúp giảm chi phí đọc khi các field có liên quan được nhóm có chủ đích. Tuy vậy, việc chia family phải dựa trên pattern query thực tế; tạo quá nhiều family nhỏ hoặc gom field không liên quan vào một family có thể làm giảm lợi ích.

## 4. WAL, snapshot, Gen0 và compaction trong Enterprise engine nâng cấp

### 4.1. Luồng ghi khác với Parquet persistence

Với engine nâng cấp, đường ghi có thể mô tả:

```mermaid
flowchart TD
    A["Write validation"] --> B["Memory write buffer"]
    B --> C["WAL trên object store"]
    C --> D["Snapshot"]
    D --> E["Gen0 files"]
    E --> F["Compaction"]
    F --> G["File .pt đã tổ chức"]
    G --> H["Query và file cache"]
```

Các giai đoạn:

1. Write được xác thực và nhận vào memory buffer.
2. WAL được flush lên object store để bảo đảm durability.
3. WAL được gom thành snapshot.
4. Snapshot được hợp nhất thành Gen0 files.
5. Compactor sắp xếp, hợp nhất và nâng dữ liệu qua các run set/level.
6. File .pt đã compact được query trực tiếp; cache file giúp giảm truy cập object storage.

Khác biệt cần nhớ: ở Parquet engine, queryable buffer được persistence thành Parquet theo chu kỳ; ở engine nâng cấp, snapshot và Gen0 là các bước quan trọng trước khi compaction tạo file .pt.

### 4.2. Compaction là một phần của thiết kế đọc

Compaction hợp nhất các file/run set nhỏ, sắp xếp lại theo family/series/time, giảm phân mảnh và kiểm soát chi phí đọc. Engine nâng cấp có mô hình compaction theo thời gian và nhiều mức/run set.

Tài liệu hiện hành mô tả:

- Storage engine nâng cấp mới dùng time-disjoint two-level compaction mặc định.
- Các L1 run set ở vùng dữ liệu mới nhất có thể tạm thời chồng lấn time range khi ingest cao; compactor sẽ hòa giải về trạng thái disjoint trong công việc nền.
- Cluster cũ khởi tạo trên 3.10 trở xuống và chưa nâng cấp giữ mô hình compaction bốn level L1–L4 cũ.
- Các checkpoint cũ giữ layout đã ghi nhận cho đến khi được nâng cấp rõ ràng.

Không nên nhìn tên L1–L4 trong bảng tuning rồi kết luận mọi Enterprise cluster đều dùng cùng một thuật toán compaction. Layout phụ thuộc engine, phiên bản và checkpoint đã được nâng cấp hay chưa.

### 4.3. Vì sao compaction ảnh hưởng cả ingest lẫn query?

Nếu compaction không theo kịp ingest:

- Nhiều snapshot/Gen0 hoặc run set phải chờ hợp nhất.
- Số file cần kiểm tra khi query có thể tăng.
- Query phải xử lý nhiều nguồn hơn.
- Backfill hoặc write tập trung vào một time range có thể làm compactor bận lâu.
- CPU, memory và I/O tranh chấp với ingest/query nếu tài nguyên không được phân bổ hợp lý.

Engine nâng cấp hướng đến bounded CPU/memory cho persistence và compaction, cùng khả năng chạy nhiều công việc ở vùng leading edge. Enterprise còn có các tham số điều khiển WAL, snapshot, file cache và compactor; chỉ nên tuning sau khi đo được backlog và bottleneck.

## 5. Enterprise vẫn có thể đang dùng Parquet

### 5.1. Cluster mới và cluster cũ

Theo tài liệu Enterprise hiện hành:

| Trạng thái cluster | Engine mặc định |
|---|---|
| Enterprise cluster mới theo mặc định hiện hành | Engine nâng cấp .pt |
| Cluster đã khởi tạo trên 3.10 hoặc cũ hơn, chưa migration | Parquet |
| Cluster cũ đã thực hiện migration | .pt sau khi hoàn tất |

Một license Enterprise không tự động biến toàn bộ Parquet file cũ thành .pt. Cần kiểm tra cluster có chạy upgrade hay chưa.

### 5.2. Bật migration từ Parquet

Với cluster Enterprise cũ đang dùng Parquet, tài liệu hiện hành hướng dẫn khởi động lại cluster bằng flag:

```bash
influxdb3 serve \
  --node-id host01 \
  --cluster-id cluster01 \
  --object-store s3 \
  --bucket influxdb-storage \
  --upgrade-pacha-tree
```

Đây là ví dụ cú pháp rút gọn. Khi triển khai thật, phải giữ nguyên các tham số cluster, credential, node mode và cấu hình đang dùng. Flag này là một migration storage engine, không phải tùy chọn query có thể bật/tắt tùy ý trên một request.

### 5.3. Hybrid query trong lúc chuyển đổi

Quá trình migration:

1. Cluster phát hiện Parquet data và chuyển vào hybrid mode.
2. Ingest node xử lý WAL legacy và đưa Parquet file qua conversion pipeline.
3. Dữ liệu chuyển đổi được tích hợp vào engine nâng cấp thông qua compaction.
4. Khi tất cả dữ liệu cần thiết đã chuyển xong, cluster tự chuyển sang trạng thái engine nâng cấp.

Trong hybrid mode, query đọc kết quả từ cả Parquet và .pt. Nếu cùng series key và timestamp có xung đột, dữ liệu trong storage layer nâng cấp được ưu tiên.

Hybrid query cho phép hệ thống tiếp tục truy vấn trong lúc chuyển đổi. Nó không có nghĩa dữ liệu đã migration xong, cũng không có nghĩa có thể bỏ qua kiểm tra tiến độ từng ingest node.

### 5.4. Tài nguyên và kiểm tra trước migration

Migration cần đọc Parquet, chuyển đổi, ghi file mới và chạy compaction; vì vậy tiêu thụ thêm CPU, RAM và object-storage I/O. Trước khi chạy trên production:

- Thử quy trình trên staging với bản sao dữ liệu đại diện.
- Xác nhận mọi ingest node trong upgrade roster có thể hoàn thành migration.
- Dọn các node đã nghỉ khỏi roster sau khi compactor đã hấp thụ Parquet file của chúng.
- Kiểm tra dung lượng object storage và quyền đọc/ghi.
- Theo dõi trạng thái upgrade và hybrid query qua system data/log.
- Kiểm tra cấu hình thread cũ của Parquet engine; một số cấu hình thread có thể không phù hợp với engine nâng cấp.

Tài liệu hiện hành khuyến nghị dùng release 3.11.x hoặc 3.12.x mới nhất cho quy trình upgrade. Một số bản sửa ở 3.11.8 và 3.12.2 cải thiện việc xử lý ingest node đã bị remove khỏi roster.

### 5.5. Downgrade không phải rollback không mất dữ liệu

Enterprise có lệnh downgrade về Parquet, nhưng thao tác này xóa các .pt file khỏi object storage. Dữ liệu được ghi sau khi nâng cấp và chỉ tồn tại trong .pt có thể bị mất; dữ liệu Parquet gốc trước upgrade mới được giữ lại. Cần dừng toàn bộ node, kiểm tra khả năng biểu diễn schema trong Parquet và chạy dry-run trước khi thực hiện.

Không dùng downgrade như một cách “đổi engine thử rồi quay lại” trên production. Phải có backup, kế hoạch khôi phục và hiểu rõ tập dữ liệu nào còn sau downgrade.

## 6. Topology Enterprise: shared object store, HA và read replicas

### 6.1. Storage engine và topology là hai quyết định riêng

Parquet hay .pt quyết định định dạng/đường tổ chức dữ liệu. Single-node hay multi-node quyết định cách các node cùng ingest, query, xử lý và compaction. Hai quyết định liên quan nhưng không phải một:

- Core là single-node, dù có thể lưu dữ liệu trên object storage.
- Enterprise có thể chạy single-node hoặc multi-node.
- Multi-node Enterprise cần một shared object store để các node truy cập cùng dữ liệu.
- Object store file chỉ phù hợp single-node; không chia sẻ cùng data-dir cho nhiều node, kể cả qua network filesystem.

### 6.2. Các node mode

Enterprise cho phép chọn các subprocess mà một node chạy:

| Mode | Trách nhiệm |
|---|---|
| all | Chạy các subprocess cần thiết; là mode mặc định |
| ingest | Nhận và xử lý write |
| query | Xử lý query |
| process | Chạy Processing Engine và plugin |
| compact | Chạy compactor để tối ưu dữ liệu trong object store |

Một node có thể chạy nhiều mode. Ví dụ node vừa ingest vừa query có thể dùng --mode ingest,query. Với kiến trúc tách workload, có thể dành node ingest cho write, node query cho read và node compact cho compaction.

### 6.3. Shared object store là nền tảng của multi-node

Trong cluster Enterprise, các node cùng kết nối một object store dùng chung. Các lựa chọn được tài liệu hướng dẫn gồm:

- Amazon S3 hoặc S3-compatible như MinIO.
- Azure Blob Storage.
- Google Cloud Storage.

Không triển khai multi-node bằng cách cho nhiều server cùng mở một local data-dir. Object store phải đáp ứng consistency semantics mà catalog và storage path yêu cầu. Hạ tầng object store là một phần của kiến trúc database, không phải một thư mục phụ có thể thay thế tùy ý.

### 6.4. HA và read replicas

Một cấu hình HA cơ bản cần tối thiểu hai node. Các node cùng truy cập object store và có thể nhận write/query theo topology được cấu hình. Read replicas cho phép query node có dữ liệu gần đây được replicate từ ingest node, đồng thời tăng khả năng phục vụ query và cô lập workload.

Ví dụ topology:

```mermaid
flowchart TB
    W["Telegraf / Applications"] --> I1["Ingest node 1"]
    W --> I2["Ingest node 2"]
    I1 --> O["Shared object store"]
    I2 --> O
    I1 -. "WAL replication" .-> Q1["Query replica 1"]
    I2 -. "WAL replication" .-> Q1
    I1 -. "WAL replication" .-> Q2["Query replica 2"]
    I2 -. "WAL replication" .-> Q2
    Q1 --> O
    Q2 --> O
    C["Compactor"] --> O
    Q1 --> R["SQL / InfluxQL clients"]
    Q2 --> R
```

Đây là sơ đồ logic; routing, node mode, replication và failover phải được cấu hình theo cluster guide của phiên bản. Read replica không thay thế backup. Object-store durability, catalog backup, WAL recovery và quy trình khôi phục vẫn cần được thiết kế riêng.

### 6.5. Tách workload khi tải tăng

Một cluster có thể tách vai trò:

- Ingest nodes nhận write burst và duy trì WAL.
- Query nodes phục vụ dashboard, SQL/InfluxQL và truy vấn lịch sử.
- Process node chạy plugin/trigger để tránh tranh chấp với ingest/query.
- Compactor xử lý tổ chức file và compaction nền.

Việc tách node không tự động làm query nhanh hơn nếu object store, mạng, catalog, file cache hoặc compactor vẫn là bottleneck. Cần đo write latency, query latency, WAL replication lag, file cache hit, compaction backlog và object-store I/O.

## 7. Các lựa chọn Enterprise trong hệ sinh thái InfluxDB 3

| Lựa chọn | Cách triển khai | Khi nào phù hợp |
|---|---|---|
| Enterprise self-managed, single-node | Tự vận hành trên VM/hardware; có thể dùng local file hoặc object store | Cần tính năng Enterprise nhưng chưa cần nhiều node |
| Enterprise self-managed, multi-node | Nhiều node dùng chung object store; có thể tách ingest/query/process/compact | Cần HA, read replicas, workload isolation và scale |
| InfluxDB 3 Cloud | Enterprise được InfluxData vận hành như dịch vụ managed, single-tenant | Cần tính năng Enterprise nhưng không muốn tự quản lý hạ tầng |
| InfluxDB Clustered | Lựa chọn triển khai InfluxDB 3 trên Kubernetes theo mô hình cluster | Môi trường đã chuẩn hóa Kubernetes và vận hành database qua nền tảng đó |
| InfluxDB Cloud Serverless | Dịch vụ multi-tenant, self-service, usage-based chạy trên v3 engine | Workload nhỏ hơn, muốn dịch vụ managed đa tenant |

Cloud Serverless không đồng nghĩa với Enterprise Cloud:

- Cloud Serverless là multi-tenant và tính phí theo usage.
- Dùng endpoint tương thích v1/v2 để ghi; không cung cấp native v3 write API.
- Không có Processing Engine như Enterprise.
- SQL và InfluxQL được hỗ trợ; Flux không được hỗ trợ chính thức trong InfluxDB 3.

InfluxDB 3 Cloud là dịch vụ managed single-tenant dựa trên Enterprise, có native v3 write/query API. Nếu yêu cầu full Enterprise API surface, Processing Engine và single-tenant, không nhầm Cloud Serverless với Cloud.

Storage engine Parquet hay .pt không đổi query language của InfluxDB 3: Core và Enterprise đều hỗ trợ SQL và InfluxQL. Flux không được hỗ trợ chính thức trên các sản phẩm InfluxDB 3; nếu hệ thống đang phụ thuộc Flux, cần tính cả công việc chuyển query sang SQL/InfluxQL khi đánh giá migration.

## 8. Bảng so sánh Core, Enterprise Parquet và Enterprise .pt

| Tiêu chí | Core — Parquet | Enterprise — Parquet cũ | Enterprise — engine nâng cấp |
|---|---|---|---|
| Edition | Open source | Enterprise | Enterprise |
| Định dạng persistence | Parquet | Parquet | .pt |
| Storage engine | Parquet | Parquet | Pacha Tree / upgraded engine |
| Triển khai | Single-node | Single-node hoặc multi-node | Single-node hoặc multi-node |
| Object storage | Tùy chọn; có thể local file | Multi-node cần shared object store | Multi-node cần shared object store |
| HA/read replicas | Không có cluster HA | Có theo topology Enterprise | Có theo topology Enterprise |
| Historical query capability | Tập trung recent data | Enterprise feature | Enterprise feature |
| Single-series indexing | Không thuộc Core feature set | Enterprise feature | Enterprise feature |
| Column families qua :: | Không | Không thuộc Parquet engine | Có |
| Compaction | Parquet persistence/compaction | Parquet compaction | Snapshot, Gen0 và compaction engine nâng cấp |
| Wide/sparse schema | Theo giới hạn Core/Parquet | Theo giới hạn Parquet engine | Cải thiện schema rộng và evolution |
| Upgrade path | Không có .pt | Migration sang .pt | Đã nâng cấp |

Đừng dùng bảng này như feature matrix hợp đồng cho mọi minor release. Các giới hạn cột, bảo mật, UI, delete, retention, compaction và API có thể thay đổi theo version/license; xác minh tài liệu chính thức trước khi chốt thiết kế.

## 9. Ví dụ lựa chọn và triển khai

### 9.1. Edge gateway chỉ cần một node

Một gateway tại nhà máy thu thập nhiệt độ, độ rung và trạng thái máy. Mất kết nối mạng không ảnh hưởng tới việc ghi cục bộ; query chủ yếu phục vụ dashboard gần thời điểm hiện tại.

Core có thể phù hợp:

```bash
influxdb3 serve \
  --node-id edge-01 \
  --object-store file \
  --data-dir ./influxdb3-data
```

Ưu điểm:

- Không cần cluster control plane.
- Có thể chạy local storage trên gateway.
- Không phải vận hành object store dùng chung.

Giới hạn:

- Một node là điểm lỗi duy nhất.
- Không có HA/read replicas.
- Core dùng Parquet; không bật .pt column families.
- Nếu yêu cầu query lịch sử dài hạn, cần đánh giá Enterprise hoặc hệ thống phân tích ngoài phù hợp.

### 9.2. Nền tảng production cần HA và query riêng

Một hệ thống APM có nhiều ứng dụng gửi hàng triệu metric, cần nhiều query dashboard đồng thời và muốn cô lập write với read. Enterprise multi-node có thể dùng shared S3/MinIO/Azure/GCS object store, tách ingest/query/compact nodes và read replicas.

Ví dụ lệnh khung cho một ingest node:

```bash
influxdb3 serve \
  --node-id ingest-01 \
  --cluster-id metrics-prod \
  --mode ingest \
  --object-store s3 \
  --bucket metrics-prod-data
```

Ví dụ khung cho query node:

```bash
influxdb3 serve \
  --node-id query-01 \
  --cluster-id metrics-prod \
  --mode query \
  --object-store s3 \
  --bucket metrics-prod-data
```

Đây là ví dụ cấu trúc, không phải cấu hình production hoàn chỉnh. Cần bổ sung credential, network/internode connectivity, license, catalog và các thiết lập bảo mật theo môi trường. Các node trong cùng cluster phải dùng đúng cluster ID và object store chung.

### 9.3. Bảng rất rộng và query thường chỉ đọc vài field

Một hệ thống giám sát máy chủ ghi hàng trăm field cho CPU, memory, disk, network và process. Dashboard CPU chỉ đọc nhóm CPU; dashboard memory chỉ đọc nhóm memory.

Với Enterprise engine nâng cấp, có thể thiết kế field family:

```text
host_metrics,host=server-a cpu::user=42.1,cpu::system=8.2,mem::free=4096i,mem::used=8192i,disk::read_bytes=90000i 1796631000000000000
```

Khi query chỉ dùng field thuộc family cpu, engine có thể bỏ qua family mem và disk trong storage read. Thiết kế này phù hợp khi:

- Schema có nhiều field.
- Các query thường chỉ chọn một vài nhóm field.
- Field trong một family có pattern truy vấn gần nhau.

Nếu phần lớn query luôn đọc mọi field cùng lúc, lợi ích của family pruning nhỏ hơn. Không cần tạo family chỉ để làm schema trông có cấu trúc.

## 10. Cách xác định engine đang hoạt động

Trước khi tối ưu hoặc migration, cần thu thập bằng chứng:

1. Xác định binary/product là Core hay Enterprise.
2. Xác định version chính xác từ release/CLI/startup log.
3. Với Enterprise, kiểm tra cluster đã chạy --upgrade-pacha-tree hay chưa.
4. Kiểm tra startup log và system data để xác nhận engine, migration/hybrid state và compaction state.
5. Kiểm tra file format trong object store qua công cụ quản trị được hỗ trợ; không tự sửa hoặc xóa file để thử nhận diện.
6. Kiểm tra các engine options đang có hiệu lực. Một số Parquet options cũ vẫn được chấp nhận khi cluster còn chạy Parquet, nhưng sẽ bị bỏ qua sau migration.

Không kết luận engine chỉ dựa vào việc thấy Parquet file trong object store. Trong hybrid migration hoặc sau export, Parquet file có thể vẫn tồn tại dù cluster đang chuyển hoặc đã dùng engine nâng cấp.

## 11. Những lỗi hiểu nhầm thường gặp

| Nhầm lẫn | Thực tế | Cách xử lý |
|---|---|---|
| Enterprise luôn chạy .pt | Cluster Enterprise cũ có thể vẫn Parquet | Kiểm tra version và trạng thái migration |
| Core có thể bật Pacha Tree | Core luôn dùng Parquet | Muốn .pt, cần Enterprise |
| Object storage đồng nghĩa multi-node | Core single-node cũng có thể dùng object storage | Phân biệt backend persistence với topology |
| Local file dùng được cho mọi cluster | file object store chỉ hỗ trợ single-node | Multi-node dùng shared S3/GCS/Azure/MinIO |
| WAL là file dữ liệu lâu dài | WAL là tầng durability/recovery trước persistence | Theo dõi WAL và Parquet/.pt riêng |
| Query hybrid nghĩa migration đã xong | Hybrid đọc cả hai engine trong thời gian chuyển đổi | Theo dõi upgrade state đến khi hoàn tất |
| .pt là Parquet đổi phần mở rộng | .pt có file format và cách tổ chức riêng | Dùng công cụ/export path được hỗ trợ |
| Column family là tính năng mặc định của Core | :: family thuộc upgraded Enterprise engine | Xác nhận engine trước khi thay line protocol |
| Read replica là backup | Replica phục vụ read/HA; không thay thế backup | Có quy trình backup/restore object store và catalog |
| Downgrade chỉ đổi cờ engine | Downgrade xóa .pt files, có thể mất dữ liệu ghi sau upgrade | Backup, dry-run và xác nhận data set trước khi làm |
| Mọi Enterprise cluster dùng cùng compaction | Layout phụ thuộc engine, version và checkpoint | Đọc storage engine/compaction docs của đúng version |
| Cloud Serverless là Cloud Enterprise | Serverless multi-tenant, API surface khác | Chọn đúng sản phẩm theo API, tenant và Processing Engine |

## 12. Bài tập tự luyện và đáp án

### Bài A — Xác định engine từ tình huống

Một hệ thống dùng InfluxDB 3 Enterprise, được khởi tạo từ 3.10 và chưa chạy migration. Engine nào đang hoạt động?

**Đáp án:** Parquet. License Enterprise không tự động chuyển cluster cũ sang .pt.

### Bài B — Chọn Core hay Enterprise

Một edge gateway cần một node, lưu local và query dữ liệu gần đây. Một nền tảng APM khác cần HA, read replicas và truy vấn lịch sử dài hạn.

**Đáp án:**

- Edge gateway: Core có thể phù hợp nếu chấp nhận single-node và giới hạn về historical query.
- Nền tảng APM: Enterprise phù hợp hơn vì có HA, read replicas, historical query và khả năng multi-node.

### Bài C — Chọn Parquet hay .pt

Một bảng có 700 field. Query A chỉ đọc cpu fields; query B chỉ đọc memory fields; query C đọc toàn bộ field.

**Đáp án:** Column families trong .pt có lợi cho query A/B vì storage có thể chỉ đọc family cần thiết. Query C đọc mọi family nên ít được lợi từ family pruning.

### Bài D — Hiểu hybrid query

Trong migration, Parquet và .pt cùng có point của một series key/timestamp nhưng giá trị khác nhau. Query trả giá trị nào?

**Đáp án:** Trong hybrid mode theo tài liệu Enterprise hiện hành, dữ liệu từ storage engine nâng cấp được ưu tiên khi cùng series key và timestamp xung đột.

### Bài E — Chọn object store

Một cluster có hai ingest node, hai query node và một compactor. Có thể dùng cùng một local data-dir trên NFS không?

**Đáp án:** Không. Multi-node cần shared object store được hỗ trợ như S3, S3-compatible MinIO, Azure Blob Storage hoặc Google Cloud Storage. Không chia sẻ data-dir cho nhiều node.

## 13. Checklist thiết kế và vận hành

- [ ] Đã xác định Core hay Enterprise.
- [ ] Đã ghi nhận chính xác version và build.
- [ ] Với Enterprise, đã xác định engine đang là Parquet hay .pt.
- [ ] Đã phân biệt cluster mới với cluster cũ khởi tạo trên 3.10 trở xuống.
- [ ] Đã chọn local file hay object storage theo topology.
- [ ] Multi-node dùng shared object store có consistency semantics phù hợp.
- [ ] Đã xác định yêu cầu HA, read replicas, historical query và workload isolation.
- [ ] Đã quyết định có cần column families cho schema rộng hay không.
- [ ] Nếu dùng ::, đã xác nhận tất cả write target chạy upgraded Enterprise engine.
- [ ] Đã kiểm tra WAL, queryable buffer, Parquet persistence hoặc snapshot/Gen0 phù hợp với engine.
- [ ] Đã theo dõi compaction backlog, file cache, object-store latency và query latency.
- [ ] Migration Parquet sang .pt đã được thử ở staging và có kế hoạch khôi phục.
- [ ] Đã hiểu hybrid query và precedence khi conflict.
- [ ] Đã backup catalog/dữ liệu theo quy trình sản phẩm.
- [ ] Không xem downgrade là rollback không mất dữ liệu.
- [ ] Đã phân biệt Cloud Enterprise, Cloud Serverless và Clustered.

## 14. Tài liệu chính thức để đối chiếu

1. [InfluxDB 3 Core — Storage engine](https://docs.influxdata.com/influxdb3/core/reference/internals/storage-engine/) — Core luôn dùng Parquet storage engine.
2. [InfluxDB 3 Core — Data durability](https://docs.influxdata.com/influxdb3/core/reference/internals/durability/) — write buffer, WAL, queryable buffer, Parquet persistence và in-memory cache.
3. [InfluxDB 3 Core — Configure object storage](https://docs.influxdata.com/influxdb3/core/object-storage/) — object store provider và consistency requirements.
4. [InfluxDB 3 Enterprise — Storage engine](https://docs.influxdata.com/influxdb3/enterprise/reference/internals/storage-engine/) — engine nâng cấp, .pt, column families, migration, hybrid query và downgrade.
5. [InfluxDB 3 Enterprise — Data durability and compaction](https://docs.influxdata.com/influxdb3/enterprise/reference/internals/durability/) — WAL, snapshot, Gen0 và compaction.
6. [InfluxDB 3 Enterprise — Storage engine configuration](https://docs.influxdata.com/influxdb3/enterprise/reference/storage-engine-config-options/) — WAL, snapshot, Gen0, file cache, replication và compactor options.
7. [InfluxDB 3 Enterprise — Create a multi-node cluster](https://docs.influxdata.com/influxdb3/enterprise/get-started/multi-server/) — shared object store, node modes, HA và read replicas.
8. [Which InfluxDB 3 should I use?](https://docs.influxdata.com/influxdb3/which-influxdb-3/) — Core, Enterprise, Cloud, Cloud Serverless và Clustered.

**Ghi nhớ:** Core luôn dùng Parquet và là single-node; Enterprise bổ sung HA, read replicas, historical query, single-series indexing và engine nâng cấp .pt. Cluster Enterprise mới mặc định dùng .pt, nhưng cluster cũ có thể còn Parquet cho đến khi migration. Parquet và .pt khác nhau ở cách tổ chức file, column family và compaction; topology multi-node lại là quyết định riêng, cần shared object store. Trước khi tuning, nâng cấp hoặc downgrade, hãy xác định chính xác version, engine đang hoạt động và trạng thái dữ liệu trong từng storage layer.
