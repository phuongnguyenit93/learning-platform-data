# Đánh giá Apache Iceberg, Delta Lake và Apache Hudi theo nhu cầu

Apache Iceberg, Delta Lake và Apache Hudi đều được dùng để xây các bảng dữ liệu có quản lý trên nền lưu trữ của lakehouse. Chúng bổ sung những cơ chế để reader biết trạng thái hợp lệ của bảng, writer công bố thay đổi có kiểm soát và hệ thống duy trì dữ liệu qua nhiều lần ghi.

Chọn một phương án không nên bắt đầu bằng câu hỏi “định dạng nào tốt nhất?”. Cần hỏi **bảng phục vụ workload nào, những bộ máy nào phải đọc hoặc ghi, ngữ nghĩa thay đổi cần gì và nhóm có thể vận hành các dịch vụ bảng ra sao**. Một tính năng được định dạng mô tả chưa có nghĩa mọi connector trong hệ thống đã hỗ trợ đầy đủ.

Trong chương kiến trúc lakehouse của mô-đun kỹ thuật dữ liệu, bài này giúp bạn:

- Phân biệt định dạng tệp, cơ chế bảng, catalog và bộ máy tính toán.
- Hiểu những điểm cần đánh giá ở Iceberg, Delta Lake và Hudi.
- Phân tích cập nhật, xóa, đọc thay đổi và tính tương thích.
- So sánh hiệu năng cùng chi phí bảo trì trên một workload đại diện.
- Thiết kế thử nghiệm, điều kiện chấp nhận và kế hoạch chuyển đổi.

Bài tập trung vào nguyên tắc đánh giá và liên kết tới tài liệu chính thức. Khi triển khai, phải ghi phiên bản engine, connector, định dạng hoặc protocol, catalog và tính năng thực tế. Các khả năng có thể khác nhau giữa những tổ hợp đó.

## 1. Những lớp cần được tách biệt

| Lớp | Vai trò | Điều không nên suy ra |
| --- | --- | --- |
| Lưu trữ | Giữ object hoặc tệp bền vững | Có lưu trữ là đã có bảng giao dịch |
| Định dạng tệp | Biểu diễn dữ liệu bên trong tệp | Đọc Parquet là đọc đúng mọi thay đổi của bảng |
| Cơ chế hoặc định dạng bảng | Mô tả trạng thái, phiên bản, thay đổi và metadata bảng | Mọi engine hỗ trợ cùng toàn bộ tính năng |
| Catalog | Ánh xạ tên, metadata và cơ chế phối hợp theo thiết kế | Cùng tên catalog là tự có cùng quyền hoặc commit semantics |
| Bộ máy đọc/ghi | Thực thi truy vấn và thao tác theo tích hợp cụ thể | Read support đồng nghĩa write support |
| Nền tảng vận hành | Điều phối, quyền, quan sát, bảo trì, hỗ trợ | Chọn định dạng làm mất các trách nhiệm này |

Một bảng có thể chứa tệp Parquet nhưng còn phụ thuộc metadata để áp dụng xóa, chọn phiên bản hoặc hợp nhất trạng thái. Đọc đệ quy mọi tệp bằng Parquet reader có thể trả kết quả khác giao diện bảng đúng.

```mermaid
flowchart TB
    A[Reader và writer được kiểm chứng] --> B[Catalog, protocol và metadata bảng]
    B --> C[Phiên bản hợp lệ và quy tắc đọc thay đổi]
    C --> D[Tệp dữ liệu và cấu trúc bổ sung]
    D --> E[Lưu trữ]
    F[Quyền, DataOps, chất lượng và bảo trì] -.-> A
    F -.-> B
    F -.-> D
```

## 2. Viết hồ sơ nhu cầu trước khi so sánh

Một hồ sơ cần làm rõ:

- Bảng chủ yếu append hay thường xuyên update và delete?
- Thay đổi tập trung vào dữ liệu mới hay rải trên lịch sử?
- Nguồn có khóa, phiên bản và trạng thái nền đáng tin cậy không?
- Cần đọc trạng thái mới nhất, đọc theo phiên bản hay nhận từng thay đổi?
- Reader và writer nào bắt buộc, ở phiên bản nào?
- Độ mới, tải đồng thời và cửa sổ hoàn tất là gì?
- Cần đổi schema, partition và cách tổ chức dữ liệu như thế nào?
- Có bao nhiêu writer, tác vụ bảo trì và đường đọc?
- Nhóm có thể hỗ trợ những dịch vụ, cấu hình và quy trình nào?
- Cần giữ lịch sử, dữ liệu cho backfill và bằng chứng công bố trong bao lâu?

Một bảng sự kiện chỉ thêm mới và một bảng trạng thái đơn cập nhật liên tục có thể cần cách ghi, bảo trì và phục vụ khác nhau. Không nên lấy một benchmark quét toàn bảng làm đại diện cho cả hai.

## 3. Apache Iceberg: đánh giá metadata, snapshot và tích hợp

Iceberg tổ chức trạng thái bảng qua metadata và snapshot, theo dõi những tệp thuộc phiên bản. Thiết kế commit cùng khả năng đọc snapshot được mô tả tại [Iceberg Reliability](https://iceberg.apache.org/docs/latest/reliability/).

Những điểm nên đưa vào đánh giá:

- Catalog và cơ chế commit mà các writer sẽ sử dụng.
- Khả năng đọc đúng snapshot, schema và những thay đổi cấp dòng của từng engine.
- Phân vùng, pruning, thay đổi schema và thay đổi partition.
- Cách thực hiện merge, update, delete trong bộ máy cụ thể.
- Bảo trì tệp dữ liệu, metadata, snapshot và những cấu trúc xóa tương ứng.

### 3.1. Phân vùng là một điểm cần kiểm chứng

Iceberg có cơ chế hidden partitioning để biểu thị quan hệ giữa cột logic và phép biến đổi partition. Partition evolution cho phép quản lý các quy tắc partition qua thời gian; dữ liệu cũ không tự được viết lại chỉ vì đổi spec. Xem [Partitioning](https://iceberg.apache.org/docs/latest/partitioning/) và [Evolution](https://iceberg.apache.org/docs/latest/evolution/).

Điều này hữu ích khi workload hoặc khối lượng đổi, nhưng cần xem reader thực tế có hỗ trợ đầy đủ những spec và tính năng đang dùng không. Hiệu năng truy vấn phần lịch sử cũ có thể khác phần mới.

### 3.2. Không đánh đồng hỗ trợ định dạng với hỗ trợ mọi lệnh

Một engine đọc bảng Iceberg không vì thế có cùng khả năng ghi, merge hoặc thực hiện bảo trì như một engine khác. Ví dụ, tài liệu [Iceberg Spark Writes](https://iceberg.apache.org/docs/latest/spark-writes/) nêu điều kiện cấu hình và hỗ trợ cho những thao tác Spark tương ứng.

Khi đánh giá, phải thực hiện những lệnh mà pipeline cần trong tổ hợp thật. Không nên gán Iceberg chỉ cho append rồi bỏ qua các đường cập nhật được hỗ trợ; cũng không nên mặc định mọi tích hợp đều có cùng đường cập nhật.

## 4. Delta Lake: đánh giá transaction log, tính năng và client

Delta Lake dùng transaction log để quản lý phiên bản cùng những thay đổi của bảng theo protocol. Khi nhiều engine tham gia, cần xem từng client hiểu những tính năng được bật trên bảng đến mức nào.

Tài liệu [Delta Lake feature compatibility](https://docs.delta.io/versioning/) giải thích protocol và table features: bật một tính năng có thể yêu cầu những client phù hợp hơn, nên phải kiểm tra toàn bộ workload đang dùng bảng.

Những điểm nên đánh giá:

- Engine hoặc connector nào đọc và ghi trong hệ thống thực tế.
- Các table feature đã bật và yêu cầu reader/writer tương ứng.
- Merge, update, delete và tính nhất quán trong đường sử dụng được hỗ trợ.
- Đọc thay đổi, streaming và khả năng tiếp tục sau gián đoạn.
- Tổ chức dữ liệu, tệp nhỏ, lưu giữ và công việc dọn.

### 4.1. Cạnh tranh ghi

Delta Lake mô tả optimistic concurrency control với các bước đọc, tạo tệp thay đổi, kiểm tra và commit. Những thao tác có thể xung đột cần được xử lý theo cơ chế thực tế. Xem [Concurrency control](https://docs.delta.io/concurrency-control/).

Không nên diễn giải có giao dịch thành “mọi writer ghi cùng lúc luôn thành công”. Một thao tác có thể phải thử lại hoặc thất bại do xung đột; mức ảnh hưởng tùy phạm vi dữ liệu, loại lệnh và cấu hình được hỗ trợ.

### 4.2. Change Data Feed

Delta Change Data Feed theo dõi thay đổi cấp dòng giữa các phiên bản khi được bật. Tài liệu nêu nó không tự ghi lại những thay đổi trước khi bật, và dữ liệu thay đổi chịu chính sách lưu giữ tương ứng. Xem [Delta Change Data Feed](https://docs.delta.io/delta-change-data-feed/).

Đây là đầu vào quan trọng nếu downstream cần xử lý tăng dần. Cần kiểm tra schema, loại thay đổi, mốc bắt đầu, điều kiện hết dữ liệu lịch sử và hành vi khi schema đổi. Không mặc định CDF là kho audit tồn tại vô thời hạn.

Delta Lake cũng không nên được mô tả đơn giản là chỉ đọc được bằng Spark. Có các tích hợp khác nhau; phạm vi đọc, ghi và feature phải được xác minh cho những client mà tổ chức cần.

## 5. Apache Hudi: đánh giá cập nhật theo khóa và các kiểu truy vấn

Hudi tổ chức dữ liệu cùng timeline, khóa bản ghi và những dịch vụ bảng. Những lựa chọn về kiểu bảng, cách hợp nhất và truy vấn tạo ra các đánh đổi cần xem trực tiếp.

Hai tên thường gặp là Copy-on-Write và Merge-on-Read. Ở mức ý tưởng, Copy-on-Write đưa phần hợp nhất vào đường ghi dữ liệu cơ sở; Merge-on-Read có thể giữ thay đổi cùng log và hợp nhất khi đọc hoặc qua compaction theo thiết kế. Tài liệu [Hudi Table & Query Types](https://hudi.apache.org/docs/table_types/) mô tả các kiểu cùng những cách đọc liên quan.

### 5.1. Chọn kiểu đọc là chọn trạng thái được quan sát

Với những đường sử dụng được hỗ trợ, snapshot query và read-optimized query có thể khác nhau về phần dữ liệu đã được hợp nhất, độ mới và công việc đọc. Không nên chọn một kiểu chỉ vì nhanh hơn mà không xem nó phản ánh thay đổi đến đâu.

Một bài thử phải xác nhận reader thấy đúng insert, update, delete và cùng mốc commit theo hợp đồng. Đọc trực tiếp tệp cơ sở không tự tương đương đọc trạng thái hợp lệ của toàn bảng.

### 5.2. Incremental latest state khác CDC

Hudi phân biệt những cách đọc tăng dần, trong đó latest-state tập trung vào trạng thái mới nhất của các khóa đã đổi, còn CDC có ngữ nghĩa thay đổi với thao tác và ảnh trước/sau theo khả năng được cấu hình. Cần chọn đúng loại, không chỉ ghi chung “có incremental”.

Nếu downstream cần mọi lần chuyển trạng thái, chỉ nhận trạng thái cuối của mỗi khóa có thể chưa đủ. Nếu downstream chỉ cần cập nhật một bảng hiện hành, giữ mọi lần thay đổi có thể là công việc không cần thiết cho mục đích đó.

### 5.3. Concurrency và dịch vụ bảng

Hudi có các mô hình phối hợp writer, reader và table services; lựa chọn cùng cấu hình liên quan được trình bày tại [Concurrency Control](https://hudi.apache.org/docs/concurrency_control/).

Cần đánh giá số writer, cơ chế phối hợp, compaction, clustering và dọn theo mô hình thực tế. Không mặc định mọi cấu hình đơn writer có thể chuyển sang nhiều writer chỉ bằng chạy thêm một tác vụ.

Hudi không chỉ phù hợp với một luồng liên tục duy nhất; phải đánh giá theo tải ghi, đọc và năng lực vận hành cụ thể.

## 6. Ma trận định hướng đánh giá

Bảng này nêu trọng tâm cần kiểm chứng, không phải bảng xếp hạng hay danh sách năng lực loại trừ nhau.

| Khía cạnh | Iceberg | Delta Lake | Hudi |
| --- | --- | --- | --- |
| Trạng thái bảng | Snapshot cùng metadata tệp và catalog/commit tương ứng | Phiên bản theo transaction log và protocol | Timeline, phiên bản dữ liệu và kiểu truy vấn |
| Tương thích | Spec, tính năng, engine và catalog | Reader/writer protocol cùng table features | Phiên bản bảng, engine, kiểu đọc và cấu hình |
| Thay đổi dữ liệu | Đường merge/update/delete theo engine và chế độ được hỗ trợ | DML cùng các tính năng bảng đang bật | Upsert, hợp nhất theo khóa và những chế độ được hỗ trợ |
| Tăng dần | Kiểm tra chính xác loại thay đổi và giới hạn tích hợp | CDF và streaming theo cấu hình, schema và lưu giữ | Latest-state hoặc CDC theo loại truy vấn và cấu hình |
| Tổ chức dữ liệu | Partition, spec evolution, sắp xếp và metadata | Partition hoặc cơ chế tổ chức được client hỗ trợ | Partition, file group, index và clustering theo thiết kế |
| Bảo trì | Snapshot, metadata, tệp dữ liệu và cấu trúc xóa | Log, tệp, tối ưu và lưu giữ theo tính năng | Compaction, clustering, cleaning và timeline theo mô hình |
| Thử nghiệm quan trọng | Nhiều reader/writer đọc đúng cùng dữ liệu và feature | Client không bị mất tương thích khi bật tính năng | Độ mới của kiểu đọc cùng chi phí hợp nhất và dịch vụ bảng |

Một phương án có thể hỗ trợ nhiều cách tối ưu cùng lúc. Không kết luận rằng một đặc điểm xuất hiện nổi bật ở cột này thì hai phương án kia hoàn toàn không có khả năng liên quan.

## 7. Phân biệt ba loại nhu cầu đọc

| Nhu cầu | Câu hỏi |
| --- | --- |
| Trạng thái hiện hành | Mỗi khóa đang có giá trị nào ở phiên bản bảng cần dùng? |
| Đọc một phiên bản hoặc mốc | Bảng có trạng thái gì tại phiên bản được hỗ trợ? |
| Đọc thay đổi | Những thay đổi nào được ghi nhận giữa hai mốc, theo ngữ nghĩa nào? |

Một API quét những tệp được thêm mới không mặc nhiên là CDC cấp dòng đầy đủ. Một kết quả latest-state cũng không mặc nhiên chứa mọi lần update trung gian hoặc ảnh trước thay đổi.

Cần xác định:

- Có trả insert, update, delete không?
- Có ảnh trước và sau không, hoặc chỉ trạng thái mới nhất?
- Mốc là commit, phiên bản, thời gian hay vị trí nào?
- Điểm đầu/cuối được bao gồm theo quy tắc gì?
- Khởi tạo một consumer mới nhận snapshot hay chỉ thay đổi?
- Nếu consumer chậm quá cửa sổ lưu thì tiếp tục thế nào?
- Schema được dùng là schema của mốc nào?

### 7.1. Thay đổi của bảng không tự là mọi sự kiện của nguồn

Nếu pipeline gom nhiều thay đổi nguồn thành một trạng thái cuối rồi mới ghi bảng, feed của bảng có thể không còn mọi trạng thái trung gian ở nguồn.

Muốn phân tích từng hành động nghiệp vụ, cần giữ đầu vào sự kiện hoặc lịch sử phù hợp. Chọn định dạng có change feed không tự phục hồi những thông tin đã bị loại ở trước bước ghi.

### 7.2. Phiên bản vật lý khác hiệu lực nghiệp vụ

Time travel trả lời về trạng thái bảng tại một phiên bản hoặc mốc theo cơ chế của nó. Nó không tự xác định một thuộc tính khách đã có hiệu lực trong nghiệp vụ từ khi nào.

Sửa hồi tố, SCD loại 2 hoặc hai chiều thời gian vẫn cần mô hình rõ. Nếu cần giải thích báo cáo cũ, còn phải giữ logic, tham chiếu và mốc đầu vào cần thiết theo cam kết.

## 8. Ghi tương thích cần một ma trận cụ thể

Mỗi đường thực tế cần một dòng kiểm chứng, chẳng hạn:

| Đường sử dụng | Thông tin phải ghi | Bằng chứng cần có |
| --- | --- | --- |
| Spark ghi bảng hiện hành | Spark, connector, thư viện bảng, catalog, cấu hình | Insert/update/delete, retry và phiên bản nguồn đúng |
| Engine SQL đọc BI | Engine, connector, tính năng bảng được bật | Đọc đúng trạng thái sau mọi thao tác cần dùng |
| Consumer tăng dần | API đọc, mốc lưu, kiểu thay đổi | Không mất hoặc đếm trùng khi tiếp tục, xử lý được giới hạn đã nêu |
| Tác vụ bảo trì | Phiên bản công cụ, phạm vi, quyền | Không phá reader/writer đang dùng trong tình huống được hỗ trợ |
| Công cụ phục hồi | Cơ chế snapshot/phiên bản và lưu giữ | Khôi phục hoặc tái tạo theo yêu cầu có thể kiểm chứng |

Không chỉ ghi “hỗ trợ Iceberg” hoặc “hỗ trợ Delta”. Cần biết hỗ trợ read-only hay write, có đọc được tính năng xóa đang dùng không và có dùng cùng cơ chế catalog/commit không.

### 8.1. Đừng bỏ qua protocol khi bật tính năng

Một writer mới có thể bật một khả năng mà reader cũ không hiểu. Khi đó cùng tên bảng và cùng tệp Parquet không làm reader trở nên tương thích.

Quy trình thay đổi cần kiểm kê client, thử tính năng, triển khai theo điều kiện và có đường xử lý khi một bên chưa thể nâng cấp. Không coi nâng cấp thư viện của một tác vụ là việc hoàn toàn cục bộ nếu nó có thể đổi yêu cầu của bảng dùng chung.

### 8.2. Cơ chế đa định dạng cần được xem đúng phạm vi

Một cơ chế xuất metadata hoặc cung cấp đọc qua định dạng khác có thể giúp tương tác. Nó không tự đồng nghĩa mọi engine được phép ghi trực tiếp và cùng có giao dịch phối hợp.

Cần xác định bên nào là writer có thẩm quyền, metadata nào là nguồn, độ trễ đồng bộ và những tính năng nào được biểu diễn đầy đủ. Thử đúng thao tác sau update, delete và đổi schema thay vì chỉ thử một bảng append đơn giản.

## 9. Tính đúng khi áp dụng thay đổi theo khóa

Ba phương án đều cần pipeline hiểu ngữ nghĩa nguồn. Xét dữ liệu giả định:

- O01 phiên bản 1: PAID, amount 100.
- O01 phiên bản 2: PAID, amount 110.
- O01 phiên bản 3: CANCELLED, amount 110.
- O02 phiên bản 1: PAID, amount 60.
- Phiên bản 1 của O02 được gửi lại.

Yêu cầu bảng hiện hành là một dòng mỗi đơn, chọn phiên bản nguồn mới nhất. Kết quả phải có:

| Đơn | Phiên bản | Trạng thái | amount |
| --- | ---: | --- | ---: |
| O01 | 3 | CANCELLED | 110 |
| O02 | 1 | PAID | 60 |

Chỉ số giá trị đơn hiện PAID là 60 theo quy tắc ví dụ. Amount giữ đơn vị giả định của dữ liệu, không gắn một loại tiền cụ thể.

Những điều cần kiểm tra trên mỗi phương án:

- Nhận lại O02 không tạo hai dòng.
- Nhận muộn O01 phiên bản 1 không làm nó trở lại PAID.
- Trạng thái bị hủy được giữ và áp dụng đúng, không lọc bỏ trước chọn phiên bản.
- Cùng khóa và phiên bản nhưng khác nội dung phải được phát hiện theo hợp đồng.
- Đường đọc BI thấy đúng kết quả đã commit.

Có lệnh merge hoặc upsert không tự làm các điều kiện này đúng. Khóa đầy đủ, thứ tự phiên bản, cách hợp nhất và dữ liệu nguồn của lệnh cần được thiết kế.

## 10. Copy-on-Write và Merge-on-Read là đánh đổi công việc

Ở mức khái niệm:

- Copy-on-Write có thể ghi lại những đơn vị dữ liệu cơ sở chứa thay đổi, để đường đọc dùng trạng thái đã được hợp nhất theo cơ chế bảng.
- Merge-on-Read có thể giữ thêm biểu diễn thay đổi và thực hiện một phần hợp nhất khi đọc hoặc qua bảo trì.

Đây là cách nói về họ cơ chế, không phải lời khẳng định ba dự án dùng cấu trúc hay thuật ngữ hoàn toàn giống nhau. Cần xem chế độ được engine và phiên bản thực tế hỗ trợ.

### 10.1. Đo cả ghi và đọc

Nếu thay đổi ít nhưng rải trên nhiều tệp, lượng dữ liệu phải viết lại có thể lớn hơn nhiều so với phần thay đổi. Nếu dồn thay đổi vào log hoặc cấu trúc bổ sung, lượng ghi trước mắt có thể giảm nhưng reader hoặc tác vụ hợp nhất còn công việc phía sau.

Những chỉ số nên đo:

```text
Dữ liệu mới hoặc thay đổi theo cùng cơ sở đo đã định
Byte được đọc và ghi trong ingestion
Byte cùng thời gian của compaction hoặc rewrite
Độ trễ truy vấn trước và sau bảo trì
Số tệp, cấu trúc bổ sung và metadata được giữ
Tài nguyên của những lần retry hoặc xung đột
```

### 10.2. Ví dụ đánh giá theo cửa sổ

Giả sử cùng một phạm vi có 1 GiB dữ liệu thay đổi theo cơ sở đo thống nhất:

- Phương án A tạo 20 GiB dữ liệu đầu ra trong đường cập nhật.
- Phương án B tạo 2 GiB lúc tiếp nhận nhưng tạo thêm 18 GiB trong bảo trì của cửa sổ so sánh.

Tổng ghi quan sát được của cả hai là 20 GiB trong ví dụ, dù đường tiếp nhận B nhẹ hơn. Chưa thể kết luận chi phí tổng hoặc độ trễ bằng nhau: còn phải đo đọc, tài nguyên, mức giữ phiên bản, truy vấn và thời điểm công việc diễn ra.

Không dùng số liệu này để gán cho một định dạng cụ thể. Nó chỉ minh họa vì sao benchmark phải bao phủ một chu kỳ vận hành, không dừng ngay sau khi batch đầu được ghi.

## 11. Nhiều writer và nhiều bảng cần điều kiện riêng

Một thử nghiệm nên có:

- Hai writer append vào phạm vi rời nhau.
- Hai writer cập nhật những khóa có giao nhau.
- Một backfill trong lúc ingestion mới tiếp tục.
- Bảo trì diễn ra đồng thời với đọc hoặc ghi theo mô hình được hỗ trợ.
- Lỗi trước và sau điểm commit, sau đó chạy lại.

Cần xem kết quả, xung đột, retry, phần dữ liệu bị ghi lại và trạng thái người đọc quan sát. Không chỉ đếm số tác vụ thành công.

Bảo đảm commit của một bảng không tự là bảo đảm công bố nhiều bảng cùng mốc. Nếu báo cáo cần các bảng đơn, chi tiết và tổng hợp nhất quán theo một lần công bố, kiến trúc phải có cơ chế hoặc hợp đồng tương ứng.

Checkpoint nguồn, trạng thái điều phối và gửi thông báo cũng không mặc nhiên nằm trong cùng giao dịch bảng. Phải thiết kế điều kiện tiến mốc và khôi phục để không mất hoặc nhân dữ liệu.

## 12. Bảo trì, lịch sử và lưu giữ

Mỗi phương án đều cần chính sách vòng đời phù hợp. Những tên như snapshot expiration, vacuum, cleaning, compaction hoặc rewrite có thể chỉ các trách nhiệm khác nhau; không sao chép một câu lệnh từ hệ này sang hệ khác bằng cách đổi tên.

Cần hỏi:

- Những phiên bản nào còn được dùng cho đọc lịch sử hoặc khôi phục?
- Consumer tăng dần có thể chậm bao lâu?
- Tệp nào còn được một phiên bản hoặc tác vụ cần đến?
- Metadata, log và cấu trúc bổ sung tăng ra sao?
- Ai chạy, theo dõi và xử lý thất bại của bảo trì?
- Khi dọn xong, khả năng tái xử lý còn trong phạm vi nào?

Tài liệu [Iceberg Maintenance](https://iceberg.apache.org/docs/latest/maintenance/) phân biệt những công việc liên quan snapshot, metadata và tệp. Với từng phương án khác cũng phải dùng đúng cơ chế cùng điều kiện của nó.

### 12.1. Đọc lịch sử không phải cam kết vô hạn

Nếu phiên bản hoặc tệp cần thiết đã được dọn theo chính sách, một yêu cầu đọc quá khứ có thể không còn thực hiện được. Downstream chậm cũng có thể cần khởi tạo lại thay vì tiếp tục từ một mốc không còn dữ liệu thay đổi.

Cần thử tình huống consumer ngừng lâu và phục hồi. Không giữ một checkpoint hợp lệ về hình thức rồi mặc định nó luôn đủ để đọc lại.

### 12.2. Không sửa tệp ngoài giao thức bảng

Xóa, di chuyển hoặc sửa trực tiếp tệp có thể làm metadata và dữ liệu không còn nhất quán. Reader phải dùng giao diện hiểu bảng; tác vụ dọn phải tôn trọng tham chiếu cùng cơ chế nền tảng.

Quyền object storage, catalog và engine cũng phải phù hợp. Một định dạng bảng không tự ngăn người có quyền lưu trữ rộng đọc hoặc làm hỏng dữ liệu qua đường khác.

## 13. Thiết kế benchmark theo sản phẩm cần phục vụ

Một bộ thử nghiệm hợp lý nên gồm:

| Nhóm | Tình huống |
| --- | --- |
| Nạp nền | Tạo bảng từ phạm vi lịch sử đại diện |
| Append | Dữ liệu mới cùng những lần nhận lại |
| Update/delete | Khóa tập trung và rải trên nhiều phần dữ liệu |
| Đến muộn | Thay đổi cũ hơn trạng thái đang có hoặc sửa ngày nghiệp vụ |
| Truy vấn | Phạm vi ngắn, dài, tra cứu khóa, tổng hợp và đồng thời |
| Đọc thay đổi | Mốc bắt đầu, update trước/sau, delete, tiếp tục và thiếu lịch sử |
| Evolution | Thêm hoặc đổi schema, partition, tính năng theo nhu cầu |
| Concurrency | Writer, backfill và bảo trì có giao nhau |
| Phục hồi | Lỗi, retry, đọc phiên bản và tình huống hết cửa sổ |

Dùng cùng định nghĩa kết quả, dữ liệu đủ đại diện và phạm vi tài nguyên được ghi rõ. Không so một cấu hình đã tối ưu nhiều ngày với một cấu hình mặc định rồi kết luận khác biệt chỉ do định dạng.

### 13.1. Các bằng chứng cần thu thập

- Kết quả cùng grain, khóa, số dòng và giá trị được đối soát.
- Độ trễ từ thay đổi nguồn đến lúc reader cuối truy vấn được.
- Thời gian và tài nguyên của nạp, truy vấn, bảo trì, retry.
- Byte đọc, ghi, truyền và dung lượng giữ trong chu kỳ.
- Số tệp, metadata và phần việc còn chờ hợp nhất.
- Tương thích của mọi client bắt buộc sau các thao tác.
- Công việc vận hành và khả năng người khác làm theo runbook.

Một phương án nhanh hơn có thể dùng nhiều tài nguyên hơn. Một ingestion nhanh hơn có thể đẩy công việc sang reader. Cần đánh giá cùng mức phục vụ và chu kỳ đủ để thấy phần việc được chuyển đi.

## 14. Ba tình huống lựa chọn minh họa

### 14.1. Nhiều engine phân tích, nhu cầu thay đổi partition

Ưu tiên kiểm chứng những phương án đáp ứng đầy đủ reader và writer bắt buộc, catalog chung hoặc giao thức phối hợp, schema cùng partition evolution. Iceberg là một ứng viên cần thử khi những đặc điểm đó khớp hệ sinh thái đang dùng.

Không dừng ở một engine đọc được một bảng đơn giản. Phải thử update, delete, tính năng và phần lịch sử có nhiều layout.

### 14.2. Nền tảng hiện có tích hợp Delta tốt

Nếu các workload bắt buộc đã có đường đọc/ghi Delta được hỗ trợ, việc dùng tiếp có thể giảm công việc tích hợp. Cần kiểm chứng các tính năng, protocol, CDF nếu dùng, và tổng chi phí vận hành.

Không mặc định giữ hiện trạng luôn tốt nhất. Nếu thêm reader hoặc yêu cầu mới, phải xem lại ma trận tương thích thay vì bật một tính năng rồi phát hiện bên khác không đọc được.

### 14.3. Cập nhật theo khóa thường xuyên và downstream tăng dần

Hudi là một ứng viên đáng thử khi các khả năng cập nhật theo khóa, kiểu truy vấn và dịch vụ bảng phù hợp workload. Cần so sánh lựa chọn CoW/MoR, cách hợp nhất, độ mới thực tế của reader và tài nguyên bảo trì.

Cũng cần thử các phương án khác đáp ứng cùng hợp đồng. Tên một dự án gắn với ingestion không phải bằng chứng nó luôn nhanh hoặc rẻ hơn trong mọi cấu hình.

Những tình huống là điểm bắt đầu đánh giá, không phải quy tắc chọn tự động theo một dòng mô tả.

## 15. Ghi quyết định kiến trúc và quản lý độ phức tạp

Một hồ sơ quyết định nên ghi:

1. Sản phẩm, workload và điều kiện bắt buộc.
2. Các phiên bản cùng ma trận client đã kiểm chứng.
3. Cách đọc trạng thái, lịch sử và thay đổi.
4. Catalog, lưu trữ, commit, quyền và chủ sở hữu.
5. Kết quả thử nghiệm cùng giới hạn.
6. Bảo trì, lưu giữ, phục hồi và chi phí dự kiến.
7. Phương án được chọn, phạm vi áp dụng và điều kiện xem lại.
8. Kế hoạch chuyển đổi hoặc bổ sung client.

Có thể dùng nhiều định dạng trong tổ chức nếu có lý do, nhưng mỗi định dạng bổ sung kéo theo kiến thức, công cụ, kiểm tra và runbook. Không nên mặc định mỗi nhóm tự chọn một định dạng chỉ vì có thể; cần lợi ích tương xứng với công việc vận hành.

Ngược lại, một tiêu chuẩn chung cũng cần đường ngoại lệ khi một workload có yêu cầu quan trọng không được đáp ứng. Quyết định cần dựa trên bằng chứng cùng người chịu trách nhiệm.

## 16. Vị trí của dbt, Spark và DataOps

Spark là một bộ máy có thể thực thi các đường đọc, ghi hoặc bảo trì qua những tích hợp tương ứng. Phiên bản Spark và thư viện bảng phải tương thích, cùng catalog và cấu hình phù hợp.

Trong dbt, adapter và nền tảng đích quyết định những cách lưu, tăng dần, merge hoặc cấu hình bảng có thể dùng. dbt không tự làm mọi engine hỗ trợ cùng một định dạng hoặc biến đổi ngữ nghĩa CDC giữa các công nghệ.

DataOps cần kiểm soát phiên bản thư viện, cấu hình, protocol và chính sách; kiểm tra trước khi bật feature; theo dõi độ mới, tệp và bảo trì; lưu bằng chứng lần chạy cùng bản công bố. Khi đổi định dạng hoặc đường writer, phải xem cả dữ liệu đã tồn tại và những consumer đang giữ mốc cũ.

Đổi định dạng không tự sửa mô hình nghiệp vụ. Grain, thời gian, khóa, đơn vị và quy tắc chất lượng vẫn cần được thiết kế và đối soát độc lập.

## 17. Những nhầm lẫn cần tránh

| Nhầm lẫn | Cách hiểu phù hợp hơn |
| --- | --- |
| Có chung Parquet nên mọi reader đọc được như nhau | Metadata, thay đổi và feature bảng có thể khác |
| Read support nghĩa là đầy đủ write support | Phải kiểm chứng từng đường và loại lệnh |
| Iceberg chỉ append, Delta chỉ Spark, Hudi chỉ streaming | Những nhãn rút gọn này bỏ qua khả năng cùng giới hạn của tích hợp thực tế |
| Có merge/upsert thì khóa và thứ tự tự đúng | Pipeline vẫn cần định danh, phiên bản và quy tắc hợp nhất |
| Có feed là giữ mọi sự kiện nguồn | Feed phản ánh thay đổi đã được ghi ở lớp tương ứng |
| Có time travel là có mọi lịch sử nghiệp vụ | Cần hiệu lực, lưu giữ và logic phù hợp |
| Có ACID nghĩa là mọi writer luôn cùng thành công | Cần hiểu phạm vi, xung đột và cách retry |
| MoR chắc chắn rẻ hơn CoW | Công việc có thể chuyển giữa ghi, đọc và bảo trì |
| Bật feature chỉ ảnh hưởng writer hiện tại | Có thể làm client khác mất tương thích |
| Định dạng bảng thay thế catalog, quyền và DataOps | Đây là những trách nhiệm cần phối hợp trong kiến trúc |

## 18. Bài tập tự đánh giá

Một nhóm có Spark để nạp dữ liệu, một engine SQL khác để phục vụ BI và một consumer muốn nhận mọi lần thay đổi trạng thái. Nguồn gửi lại bản ghi và đôi khi gửi phiên bản cũ sau phiên bản mới. Bảng cần update/delete, lịch sử ba tháng và hỗ trợ backfill cùng lúc ingestion. Nhóm chỉ thử đọc một bảng append bằng ba định dạng rồi kết luận cả ba tương đương.

Hãy thực hiện:

1. Nêu những điều thử nghiệm hiện tại chưa chứng minh.
2. Lập ma trận những phiên bản, feature và đường đọc/ghi cần kiểm tra.
3. Giải thích latest-state khác mọi thay đổi trạng thái như thế nào.
4. Đề xuất kiểm tra cho gửi lại, sai thứ tự và update/delete qua reader BI.
5. Nêu công việc bảo trì và tình huống phục hồi cần đưa vào chu kỳ đo.
6. Viết điều kiện đủ để chấp nhận một phương án trong phạm vi yêu cầu.

**Gợi ý tự đối chiếu:** đọc append chưa kiểm chứng update, delete, schema, protocol, cạnh tranh hoặc loại feed. Cần biết chính xác phiên bản engine, connector, catalog, định dạng và các tính năng bật trên bảng. Nếu pipeline đã bỏ trạng thái trung gian trước khi ghi, feed của bảng không tự khôi phục chúng. Kiểm tra phải chứng minh một khóa có trạng thái mới nhất đúng, nhận lại không nhân dòng và mọi reader bắt buộc đọc đúng sau thay đổi. Chu kỳ đo phải gồm hợp nhất, tối ưu, lưu giữ, dọn, retry, backfill và consumer chậm. Phương án chỉ được chấp nhận trong phạm vi đã có bằng chứng về tính đúng, tương thích, mức phục vụ, khả năng vận hành và nguồn lực phù hợp.
