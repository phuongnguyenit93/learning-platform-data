# Lập kế hoạch cutover, đóng băng thay đổi và phương án quay lại

## Mục tiêu bài học

Di chuyển dữ liệu chưa hoàn tất khi dữ liệu đã được chép sang hệ thống mới. Việc chuyển người dùng, tác vụ và luồng dữ liệu sang nơi mới phải có một thời điểm được kiểm soát, tiêu chí chấp nhận rõ ràng và đường quay lại khả thi.

Trong chương **Di chuyển dữ liệu** của DATA_ENGINEERING, bài này hướng dẫn bạn:

- Xác định chính xác thứ gì được chuyển trong một lần cutover.
- Thiết kế cửa sổ đóng băng phù hợp, không nhầm đóng băng thay đổi với dừng toàn bộ dữ liệu.
- Viết runbook có người chịu trách nhiệm, mốc dữ liệu, bằng chứng và điểm quyết định.
- Đánh giá khi nào có thể rollback an toàn, đặc biệt sau khi hệ thống mới đã nhận ghi.
- Kết hợp điều phối, dbt, Spark, chất lượng dữ liệu, lineage và giám sát vận hành thành một quy trình có thể diễn tập.

Các mốc thời gian, khối lượng và ngưỡng trong ví dụ là dữ kiện giả lập phục vụ học tập, không phải cấu hình mặc định cho mọi hệ thống.

## 1. Cutover là chuyển quyền phục vụ, không chỉ đổi một địa chỉ

**Cutover** là quá trình chuyển có kiểm soát từ hệ thống cũ sang hệ thống mới trong phạm vi đã định. Phạm vi có thể là:

- Chuyển truy vấn phân tích từ warehouse cũ sang lakehouse.
- Chuyển nơi tiếp nhận dữ liệu từ một pipeline sang pipeline khác.
- Chuyển lịch chạy dbt hoặc Spark sang bộ điều phối mới.
- Chuyển cả quyền đọc và quyền ghi của một ứng dụng sang cơ sở dữ liệu mới.

Bốn trường hợp này có mức rủi ro khác nhau. Đổi một connection string chưa đủ nếu dashboard vẫn dùng bộ nhớ đệm cũ, job định kỳ vẫn ghi vào nơi cũ hoặc ứng dụng ghi đồng thời vào cả hai hệ thống ngoài thiết kế.

Một kế hoạch phải trả lời ít nhất bốn câu hỏi:

1. **Ai đọc ở đâu?** Bao gồm dashboard, API, notebook, xuất báo cáo và tác vụ downstream.
2. **Ai ghi ở đâu?** Bao gồm ingestion, CDC, dbt, Spark, backfill, tác vụ bảo trì và ghi trực tiếp.
3. **Mốc dữ liệu nào được coi là đã chuyển đầy đủ?**
4. **Khi có lỗi, nguồn nào còn đủ thẩm quyền và đủ dữ liệu để tiếp tục phục vụ?**

### 1.1. Ba lớp cần chuyển đồng bộ

| Lớp | Ví dụ | Lỗi nếu bỏ sót |
|---|---|---|
| Dữ liệu | Bảng, tệp, snapshot, checkpoint, offset CDC | Đọc thiếu dữ liệu hoặc xử lý lặp |
| Điều khiển | Lịch chạy, khóa writer, routing, secret reference, quyền truy cập | Hai job ghi cùng lúc hoặc consumer vẫn đi sai đích |
| Ngữ nghĩa | Định nghĩa chỉ số, timezone, kiểu tiền tệ, quy tắc khử trùng | Đủ số dòng nhưng báo cáo sai |

Trong lakehouse, các bảng có snapshot riêng không tự động tạo thành một snapshot nhất quán cho toàn bộ mô hình. Nếu bảng đơn hàng và chi tiết đơn hàng được chốt ở hai mốc khác nhau, kiểm tra khóa ngoại có thể thất bại dù từng bảng riêng lẻ không lỗi. Cần ghi rõ tập phiên bản bảng cùng thuộc một lần phát hành hoặc cùng một mốc nghiệp vụ.

### 1.2. Cutover khác với kết thúc migration

Cutover chuyển quyền phục vụ. Kết thúc migration còn đòi hỏi:

- Quan sát qua các chu kỳ nghiệp vụ quan trọng.
- Xác nhận báo cáo và tác vụ downstream.
- Quyết định đóng cửa sổ rollback.
- Lưu bằng chứng, chuyển giao vận hành.
- Thu hồi quyền và ngừng hệ thống cũ theo một thay đổi riêng.

Không xóa hệ thống cũ ngay sau lần truy vấn đầu tiên thành công.

## 2. Thiết lập hợp đồng thành công trước khi lên lịch

Không nên bắt đầu bằng câu hỏi “chuyển vào tối thứ mấy?”. Hãy bắt đầu bằng “điều kiện nào chứng minh đã chuyển đúng và khi nào phải dừng?”.

### 2.1. Xác định các mục tiêu khác nhau

| Khái niệm | Câu hỏi cần trả lời |
|---|---|
| RPO, mục tiêu điểm khôi phục | Tối đa chấp nhận mất bao nhiêu dữ liệu đã được xác nhận ghi? |
| RTO, mục tiêu thời gian khôi phục | Tối đa bao lâu để khôi phục mức phục vụ đã thỏa thuận sau mốc sự cố được định nghĩa? |
| Freshness, độ mới dữ liệu | Dữ liệu đến người dùng chậm hơn nguồn bao lâu? |
| Cửa sổ cutover | Khoảng thời gian dành cho thao tác chuyển đổi và dự phòng quay lại |
| Cửa sổ rollback | Khoảng thời gian mà đường quay lại vẫn được duy trì, kiểm tra và hỗ trợ |

RPO bằng 0 không có nghĩa độ trễ bằng 0. Dữ liệu có thể nằm đầy đủ trong nhật ký bền vững nhưng chưa được biến đổi để phục vụ. Ngược lại, dashboard phản hồi nhanh không chứng minh dữ liệu đã được bảo toàn.

Phải định nghĩa điểm bắt đầu và kết thúc đo RTO. Ví dụ: “Từ khi chỉ huy cutover công bố rollback đến khi dashboard quan trọng phục vụ từ hệ thống cũ, quyền truy cập đúng và độ mới trở lại dưới 5 phút”. Nếu tổ chức còn có ngân sách gián đoạn tổng thể, thời gian phát hiện và ra quyết định cũng phải được tính riêng vào ngân sách đó.

### 2.2. Chốt phạm vi và người quyết định

Tối thiểu cần những vai trò sau; một người có thể kiêm nhiệm ở hệ thống nhỏ nhưng không được bỏ trách nhiệm:

- **Chỉ huy cutover:** giữ trình tự, điều hành quyết định go/no-go và rollback.
- **Chủ pipeline:** kiểm soát ingestion, CDC, điều phối, checkpoint và replay.
- **Chủ dữ liệu:** xác nhận ngữ nghĩa, đối soát và chất lượng.
- **Chủ consumer:** kiểm thử dashboard, API và các tác vụ downstream.
- **Người vận hành hạ tầng/bảo mật:** kiểm tra quyền, năng lực và quan sát.
- **Người ghi nhận:** lưu thời điểm, bằng chứng và trạng thái từng bước.

Không dùng trạng thái “mọi người đều đồng ý” làm cơ chế ra quyết định. Runbook phải có một người quyết định cuối cùng và các điều kiện bắt buộc mà người đó không được bỏ qua tùy hứng.

### 2.3. Biến yêu cầu thành cổng kiểm soát

Ví dụ một bộ cổng cho migration dữ liệu tài chính phân tích:

| Cổng | Tiêu chí | Bằng chứng |
|---|---|---|
| Đầy đủ tại mốc H | Không thiếu giao dịch trong phạm vi H; khóa chính không trùng | Kết quả đối soát theo phân vùng và khóa |
| Ngữ nghĩa | Tổng tiền theo tiền tệ và ngày khớp; quy tắc làm tròn không đổi | Báo cáo so sánh với sai số đã phê duyệt |
| Phục vụ | Các truy vấn nghiệp vụ quan trọng cho kết quả đúng | Bộ kiểm thử consumer trên dữ liệu chốt |
| Vận hành | Backlog giảm; đủ năng lực; cảnh báo hoạt động | Đồ thị và log chạy thử |
| Quay lại | Hệ thống cũ sẵn sàng và có thể bắt kịp nguồn | Bằng chứng diễn tập rollback |
| Quyền truy cập | Tài khoản dịch vụ được phép; người không được phép bị chặn | Kết quả thử quyền theo vai trò |

Ngưỡng phải có đơn vị, cửa sổ đo và chủ sở hữu. “Hiệu năng ổn” hoặc “sai lệch nhỏ” không phải tiêu chí có thể thi hành.

## 3. Chọn chiến lược theo quan hệ đọc và ghi

### 3.1. Dừng ghi, đồng bộ cuối, rồi chuyển

Phù hợp khi cho phép gián đoạn ghi ngắn và có thể kiểm soát mọi writer.

Trình tự cơ bản:

1. Ngăn giao dịch mới đi vào nguồn trong phạm vi migration.
2. Chờ giao dịch đang chạy kết thúc hoặc xử lý theo chính sách đã duyệt.
3. Chốt mốc cuối, chuyển delta còn lại và đối soát.
4. Chuyển routing.
5. Mở ghi tại đích mới sau quyết định go.

Ưu điểm là dễ xác định ranh giới dữ liệu. Nhược điểm là thời gian dừng phụ thuộc lượng delta, tốc độ xử lý và kiểm tra. “Đã bật maintenance mode” chưa chứng minh mọi writer đã dừng: còn webhook, consumer hàng đợi, cron, tài khoản quản trị hoặc ứng dụng cũ.

### 3.2. Backfill trước, CDC bắt kịp, rồi chuyển

Phù hợp khi nguồn phải tiếp tục hoạt động. Dữ liệu lịch sử được nạp trước, sau đó luồng thay đổi đưa đích mới tiến gần nguồn.

Điểm khó không chỉ là độ trễ CDC. Phải giải quyết:

- Ranh giới giữa snapshot ban đầu và nhật ký thay đổi.
- Insert, update, delete và các giao dịch nhiều bản ghi.
- Trùng lặp do retry hoặc replay.
- Thứ tự thay đổi trong phạm vi mà công nghệ bảo đảm.
- Thời hạn lưu nhật ký đủ dài cho lỗi và quay lại.

Nếu nguồn vẫn nhận ghi, “bắt kịp hoàn toàn” ở một thời điểm rồi đổi endpoint không tạo ra một khoảng dừng ghi kỳ diệu. Với migration có chuyển writer, vẫn cần cơ chế bàn giao quyền ghi và ranh giới giao dịch rõ ràng.

### 3.3. Chuyển consumer theo đợt

Có thể chuyển một nhóm dashboard hoặc workload trước để giảm phạm vi ảnh hưởng.

Chỉ làm vậy khi:

- Phân nhóm consumer được rõ ràng.
- Hai nơi phục vụ có hợp đồng dữ liệu tương thích.
- Có cách xác minh consumer thực tế đang dùng đích nào.
- Kết quả đối chiếu lấy trên cùng mốc dữ liệu.

Không so dashboard mới ở thời điểm hiện tại với ảnh dashboard cũ từ hôm qua rồi kết luận có lỗi migration. Cũng không trộn ngẫu nhiên kết quả từ hai hệ thống trong cùng một báo cáo nếu chưa chứng minh tính nhất quán.

## 4. Đóng băng thay đổi: khóa đúng thứ, trong đúng khoảng

**Change freeze** là giới hạn những thay đổi làm tăng bất định trong thời gian chuyển đổi. Nó không mặc nhiên có nghĩa dừng toàn bộ dữ liệu kinh doanh.

| Loại đóng băng | Đối tượng | Mục đích |
|---|---|---|
| Đóng băng schema | DDL, schema event, hợp đồng bảng | Không để nguồn/đích lệch cấu trúc trong cutover |
| Đóng băng logic | Mã dbt, Spark, UDF, quy tắc chỉ số | Giữ kết quả đối soát có ý nghĩa |
| Đóng băng điều phối | Lịch, dependency, backfill, retry thủ công | Không phát sinh writer hoặc luồng ngoài kế hoạch |
| Đóng băng cấu hình | Routing, quyền, secret reference, network rule | Tránh thay đổi đích và quyền không truy vết |
| Chặn ghi nghiệp vụ | Writer ứng dụng thuộc phạm vi | Tạo ranh giới bàn giao khi cần chuyển quyền ghi |
| Tạm dừng apply | Job áp dụng CDC/biến đổi tại một mốc | Chốt dữ liệu để kiểm tra; capture có thể vẫn chạy |

### 4.1. Một thông báo freeze phải đủ khả năng thực thi

Thông báo cần ghi rõ:

- Phạm vi bảng, hệ thống, repository, scheduler và môi trường.
- Thời điểm bắt đầu/kết thúc, múi giờ.
- Những thay đổi bị chặn và những hoạt động vẫn được phép.
- Cơ chế thực thi: quyền, khóa triển khai, lịch bị vô hiệu hóa hoặc phê duyệt bắt buộc.
- Cách xử lý thay đổi khẩn cấp.
- Người có quyền gỡ freeze.

Chỉ gửi thông báo không thay thế cho kiểm soát kỹ thuật. Nếu backfill có thể ghi lại hàng tháng dữ liệu trong lúc đối soát, cần ngăn nó khởi chạy chứ không chỉ nhắc “đừng chạy”.

### 4.2. Ngoại lệ làm thay đổi bằng chứng

Một bản sửa nóng có thể là cần thiết. Tuy nhiên, nếu bản sửa thay đổi logic tính doanh thu hoặc schema:

1. Ghi lại ngoại lệ, mã thay đổi và người phê duyệt.
2. Đánh giá cổng kiểm tra nào không còn giá trị.
3. Chạy lại phần đối soát/diễn tập bị ảnh hưởng.
4. Chốt lại phiên bản trước khi tiếp tục.

Freeze không ngăn được mọi sự cố; nó giúp mỗi thay đổi được biết đến và đánh giá được.

## 5. Chốt mốc dữ liệu: phải nói rõ “đã đủ tới đâu”

### 5.1. Mốc H không nhất thiết là một timestamp

H là mốc kiểm soát dùng để chứng minh các hệ thống đã xử lý cùng một tập thay đổi. Tùy nguồn, H có thể là:

- Vị trí nhật ký tại ranh giới giao dịch.
- Tập offset theo partition.
- Manifest liệt kê những tệp đầu vào đã chấp nhận.
- Một batch ID có danh sách dữ liệu và phiên bản rõ ràng.

Với nhiều partition, H thường là một vector chứ không phải một số duy nhất. Với nhiều nguồn độc lập, không được tự coi các offset hoặc timestamp của chúng là cùng một thứ tự toàn cục.

Timestamp nghiệp vụ như thời điểm tạo đơn hàng không thay thế được vị trí đọc của CDC. Dữ liệu đến muộn, sửa lại đơn cũ và đồng hồ lệch đều có thể khiến phép lọc theo thời gian bỏ sót thay đổi.

### 5.2. Capture, apply và checkpoint là ba trạng thái khác nhau

- **Captured:** thay đổi đã được lấy khỏi nguồn và ghi bền vững vào tầng trung gian.
- **Applied:** thay đổi đã phản ánh vào bảng đích.
- **Checkpointed:** trạng thái tiến độ đã được ghi để hệ thống biết điểm tiếp tục.

Chỉ có captured đến H chưa chứng minh bảng phục vụ đã có dữ liệu đến H. Chỉ cập nhật checkpoint mà dữ liệu chưa commit có thể gây mất dữ liệu khi restart.

Không sửa offset thủ công để làm biểu đồ lag đẹp hơn. Cần dùng cơ chế commit/recovery của nền tảng và kiểm chứng quan hệ giữa dữ liệu đã commit với checkpoint. Khi việc ghi dữ liệu và checkpoint không nguyên tử, phải có khả năng retry an toàn, nhận diện trùng và phục hồi từ trạng thái không chắc chắn.

### 5.3. Manifest của một lần cutover

Ví dụ cấu trúc khái niệm dưới đây là tài liệu kiểm soát, không phải cấu hình cho một sản phẩm cụ thể:

~~~yaml
run_id: orders-lakehouse-cutover-01
timezone: UTC
scope:
  read_consumers: [sales_dashboard, finance_extract]
  writable_by_business: false
source_authority: order_service_database
boundary:
  type: transaction_log_position
  value: H
  rule: all_committed_changes_through_H
versions:
  transformation_release: release_A
  schema_contract: contract_B
snapshots:
  old_orders: old_snapshot_at_H
  new_orders: new_snapshot_at_H
routing:
  expected_before: old_catalog
  desired_after: new_catalog
decision_owner: cutover_lead
~~~

Trong một lần chạy thật, các nhãn H, release và snapshot phải được thay bằng định danh thực tế đã xác minh. Không ghi mật khẩu hoặc token vào manifest.

Đối với mô hình nhiều bảng, manifest phải liệt kê đủ bảng, phiên bản và mối quan hệ nhất quán. Lineage giúp tìm những consumer hoặc biến đổi dễ bị bỏ sót, nhưng bản thân biểu đồ lineage không chứng minh dữ liệu đúng.

## 6. Kiểm tra dữ liệu ở cùng mốc, không chỉ cùng số dòng

Một bộ đối soát có nhiều lớp:

1. **Cấu trúc:** tên cột, kiểu dữ liệu, nullability, timezone, precision/scale.
2. **Định danh:** khóa không null, duy nhất và không thiếu giữa hai bên.
3. **Nội dung:** giá trị bản ghi hoặc dấu vân tay đã chuẩn hóa.
4. **Tổng hợp nghiệp vụ:** số đơn, doanh thu, hoàn tiền, số khách theo phân vùng.
5. **Quan hệ:** chi tiết đơn tham chiếu được đơn, dimension và fact khớp.
6. **Vận hành:** insert/update/delete đến muộn, replay và restart.
7. **Consumer:** dashboard, export và các truy vấn quan trọng.

Đếm dòng bằng nhau có thể che giấu một bản ghi thiếu và một bản ghi thừa. Tổng tiền bằng nhau cũng có thể do hai sai lệch triệt tiêu.

### 6.1. Ví dụ đối soát theo phân vùng

Giả sử hai view kiểm soát đã được ghim vào snapshot H và chỉ chứa cùng phạm vi đơn hàng. Mỗi dòng có khóa order_id không null, business_date, currency và amount_minor là số nguyên theo đơn vị tiền nhỏ nhất đã thống nhất.

SQL minh họa sau phát hiện phân vùng thiếu hoặc lệch; không được chạy trực tiếp trên hai bảng đang biến động mà chưa chốt snapshot:

~~~sql
WITH old_summary AS (
    SELECT business_date, currency,
           COUNT(*) AS row_count,
           SUM(amount_minor) AS total_minor
    FROM old_orders_at_h
    GROUP BY business_date, currency
),
new_summary AS (
    SELECT business_date, currency,
           COUNT(*) AS row_count,
           SUM(amount_minor) AS total_minor
    FROM new_orders_at_h
    GROUP BY business_date, currency
)
SELECT
    COALESCE(o.business_date, n.business_date) AS business_date,
    COALESCE(o.currency, n.currency) AS currency,
    o.row_count AS old_count,
    n.row_count AS new_count,
    o.total_minor AS old_total,
    n.total_minor AS new_total
FROM old_summary o
FULL OUTER JOIN new_summary n
  ON o.business_date = n.business_date
 AND o.currency = n.currency
WHERE o.row_count IS NULL
   OR n.row_count IS NULL
   OR o.row_count <> n.row_count
   OR o.total_minor <> n.total_minor;
~~~

Ví dụ giả định business_date, currency và amount_minor đều không null. Nếu dữ liệu thật cho phép null, phải định nghĩa ý nghĩa của null và cách đối chiếu khóa phân vùng tương ứng, không tùy tiện đổi null thành 0.

Kết quả không có dòng chỉ cho biết các kiểm tra tổng hợp này đạt. Nó không thay thế kiểm tra đầy đủ khóa và giá trị.

### 6.2. Những chi tiết dễ gây báo động giả hoặc bỏ lọt lỗi

- Chuẩn hóa timezone trước khi so thời gian.
- Dùng kiểu decimal hoặc số nguyên có quy tắc đơn vị cho tiền; không tự cho phép sai số float.
- So tổng riêng theo tiền tệ; không cộng VND và USD thành một con số.
- Khi dùng hash, quy định thứ tự cột, encoding, biểu diễn null, decimal và timestamp. Hash sai khác cần truy ra bản ghi; hash trùng không phải chứng minh tuyệt đối.
- Kiểm tra delete và tombstone, không chỉ insert.
- Với SCD, kiểm tra khoảng hiệu lực, bản ghi hiện hành và surrogate key.
- Với dữ liệu đến muộn, phân biệt thời gian sự kiện với thời gian áp dụng.

dbt tests có thể kiểm tra hợp đồng dữ liệu và quy tắc nghiệp vụ; Spark có thể xử lý đối soát khối lượng lớn. Không công cụ nào tự xác định thay bạn mốc H hoặc ngưỡng chấp nhận.

## 7. Viết runbook như một máy trạng thái

Một runbook tốt có các bước có thể xác nhận, không phải một chuỗi ghi chú “chạy job, đổi config, kiểm tra”.

### 7.1. Các trạng thái điển hình

~~~mermaid
flowchart LR
    A[Chuẩn bị] --> B[Freeze và kiểm tra trước]
    B --> C[Chốt H và đối soát]
    C --> D[Chuyển consumer thử]
    D --> E[Chuyển phục vụ chính]
    E --> F[Theo dõi và bắt kịp]
    F --> G[Ổn định]
    B --> R[Dừng hoặc quay lại]
    C --> R
    D --> R
    E --> R
    F --> R
    R --> V[Xác minh hệ thống cũ phục vụ]
~~~

Mỗi lần chuyển trạng thái phải có điều kiện đầu vào và đầu ra. Không cho phép hai người điều phối chạy hai lần cutover song song.

### 7.2. Trường thông tin cho từng bước

| Trường | Ý nghĩa |
|---|---|
| ID và trạng thái | Chưa chạy, đang chạy, đạt, lỗi, bỏ qua có lý do |
| Người thực hiện | Ai thao tác và ai xác nhận |
| Điều kiện đầu vào | Snapshot, quyền, khóa và mốc dữ liệu đã có |
| Thao tác | Lệnh hoặc thủ tục đã được thử trong môi trường phù hợp |
| Kết quả mong đợi | Giá trị, số lượng hoặc trạng thái cụ thể |
| Bằng chứng | Log, run ID, manifest, ảnh hoặc báo cáo |
| Timeout | Bao lâu thì không tiếp tục chờ |
| Xử lý thất bại | Retry an toàn, dừng hay rollback |
| Khôi phục | Cách hoàn tác và cách xác minh hoàn tác |

Lệnh lặp lại phải được đánh giá tính an toàn. Đổi routing hai lần, chạy lại backfill hoặc mở writer hai lần không mặc nhiên vô hại. Các bước điều khiển nên kiểm tra trạng thái hiện tại và trạng thái kỳ vọng trước khi đổi, thay vì ghi đè mù.

### 7.3. Điều phối không được che mất điểm quyết định

Có thể dùng orchestrator để chạy dbt, Spark, kiểm thử và thu bằng chứng. Tuy nhiên:

- Cổng go/no-go phải hiển thị rõ.
- Retry không được tự vượt qua lỗi chất lượng.
- Không tự mở writer chỉ vì một task timeout đã được đánh dấu bỏ qua.
- Checkpoint phải gắn với run ID và phiên bản triển khai.
- Cần cơ chế dừng khẩn cấp không tạo thêm writer ngoài ý muốn.

Runbook có thể tự động hóa nhiều bước nhưng vẫn phải có người chịu trách nhiệm cho quyết định trong phạm vi rủi ro đã duyệt.

## 8. Tình huống xuyên suốt: chuyển tầng phân tích đơn hàng sang lakehouse

### 8.1. Dữ kiện và giới hạn

Một đội dữ liệu chuyển hai consumer đọc là dashboard bán hàng và export tài chính từ warehouse cũ sang lakehouse mới.

- Cơ sở dữ liệu của dịch vụ đơn hàng vẫn là nguồn nghiệp vụ có thẩm quyền.
- Consumer trong phạm vi chỉ đọc; không ghi ngược vào warehouse hoặc lakehouse.
- CDC capture vẫn chạy trong cutover; thay đổi được giữ bền vững.
- Hai nhánh apply cũ và mới đều có khả năng áp dụng đến cùng một mốc giao dịch H rồi tạm dừng.
- Schema và mã biến đổi đã được chốt trước đó.
- Nguồn phát sinh ổn định 1.000 sự kiện thay đổi/giây trong phép tính kế hoạch.
- Nhánh mới xử lý được 5.000 sự kiện/giây sau khi mở lại, đã đo trong diễn tập.
- Độ mới thông thường không quá 5 phút; trong cửa sổ cutover được chấp nhận tối đa 15 phút.
- Mục tiêu không mất thay đổi nguồn đã xác nhận ghi: RPO bằng 0.
- RTO rollback là 15 phút từ lúc công bố rollback đến khi hai consumer hoạt động từ hệ thống cũ với độ mới không quá 5 phút.
- Cửa sổ thao tác là 30 phút. Mốc quyết định rollback muộn nhất trong kế hoạch là T+15, để còn đủ 15 phút dự phòng.
- Cửa sổ giữ đường rollback là 24 giờ sau khi chuyển thành công; nhật ký CDC dự kiến giữ 72 giờ và phải theo dõi biên an toàn thực tế.

Các mục tiêu trên chỉ khả thi nếu năng lực, retention và cách replay đã được kiểm chứng. Con số retention trên cấu hình không đủ nếu log thực tế đã bị xóa, checkpoint hỏng hoặc quyền đọc nguồn hết hiệu lực.

### 8.2. Freeze ở đây không chặn nghiệp vụ bán hàng

Từ trước cutover, đội chặn:

- Thay đổi schema của dữ liệu đơn hàng.
- Triển khai mã dbt/Spark liên quan.
- Backfill và thay đổi lịch ngoài runbook.
- Chỉnh routing hoặc quyền của hai consumer ngoài nhóm phụ trách.

Dịch vụ đơn hàng vẫn nhận giao dịch. Khi chốt H, chỉ dừng **apply** ở hai tầng phân tích. CDC capture tiếp tục lưu các thay đổi sau H để bắt kịp sau đó.

Đây là lựa chọn phù hợp cho tình huống chỉ chuyển đọc. Không được áp nguyên kế hoạch này cho migration chuyển cơ sở dữ liệu ghi của dịch vụ đơn hàng.

### 8.3. Runbook rút gọn

Mọi mốc dưới đây là phút tương đối; nhật ký thật cần lưu thời gian tuyệt đối kèm múi giờ.

| Mốc mục tiêu | Thao tác | Điều kiện đạt / nhánh thất bại |
|---|---|---|
| Trước T | Xác nhận freeze, danh sách consumer, phiên bản, quyền và đường rollback | Không đầy đủ thì không bắt đầu |
| T | Chốt H tại ranh giới giao dịch; hai nhánh apply dừng sau H; capture tiếp tục | Không chứng minh cùng H thì giữ phục vụ cũ và dừng |
| T+2 đến T+5 | Đối soát snapshot H, khóa, tiền, quan hệ và truy vấn nghiệp vụ | Sai lệch chưa giải thích được thì no-go |
| T+5 đến T+7 | Chuyển nhóm consumer thử đã chỉ định sang đích mới | Kết quả sai hoặc lỗi quyền thì đưa nhóm thử về cũ |
| T+8 | Chuyển phần consumer còn lại; xác minh đích thực tế; mở lại apply cả hai nhánh | Không có writer ngoài kế hoạch; checkpoint đúng |
| T+8 đến T+12 | Theo dõi bắt kịp, độ mới, lỗi truy vấn và tải | Backlog không giảm như dự kiến thì đánh giá rollback ngay |
| Chậm nhất T+15 | Quyết định chấp nhận hoặc rollback | Chưa đạt cổng thì rollback, không tiếp tục chờ vô hạn |
| Đến T+30 | Hoàn tất xác minh trạng thái sau go hoặc rollback | Ghi nhận sự cố nếu vượt ngân sách |
| Sau đó 24 giờ | Duy trì nhánh cũ và kiểm tra các chu kỳ consumer | Chưa đủ bằng chứng thì không đóng đường quay lại |

Nếu dự báo ngay từ T+9 cho thấy không đạt T+15, phải quyết định sớm hơn. Deadline không phải chỉ thị chờ đến phút cuối.

### 8.4. Ước tính thời gian bắt kịp

Tạm dừng apply trong 8 phút tạo backlog ước tính:

~~~text
Backlog = 8 × 60 × 1.000 = 480.000 sự kiện

Tốc độ giảm backlog thuần = 5.000 - 1.000
                        = 4.000 sự kiện/giây

Thời gian bắt kịp = 480.000 / 4.000
                 = 120 giây = 2 phút
~~~

Theo mô hình đơn giản, nếu mở apply ở T+8 thì có thể bắt kịp khoảng T+10. Khoảng đến T+12 dành thêm thời gian quan sát.

Đây không phải bảo đảm. Update nặng, delete, skew, compaction hoặc nguồn tăng tải có thể làm tốc độ thực tế khác hẳn. Nếu tốc độ apply nhỏ hơn hoặc bằng tốc độ phát sinh, backlog không thể giảm bằng cách chỉ chờ. Cần bổ sung năng lực, giảm phạm vi hoặc quay lại.

“Sự kiện” không đồng nghĩa “dòng cuối cùng trong bảng”: một đơn hàng có thể phát sinh nhiều update.

## 9. Thiết kế rollback trước khi cho phép go

Rollback phải là một đường vận hành đã chuẩn bị, không phải câu “có lỗi thì trỏ lại”.

### 9.1. Xác định lỗi nào kích hoạt rollback

Ví dụ trong tình huống trên:

- Đối soát ở H có sai lệch tiền không giải thích được.
- Một consumer quan trọng không thể chạy do quyền hoặc ngữ nghĩa.
- Độ mới có nguy cơ vượt 15 phút và không còn đủ thời gian sửa trong cửa sổ.
- Có bằng chứng ghi không đúng checkpoint, bỏ sót delete hoặc xử lý trùng ảnh hưởng kết quả.
- Không xác định được routing hoặc writer hiện tại.
- Mất khả năng quan sát nên không thể chứng minh cổng an toàn.

Lỗi nhẹ có thể xử lý tại chỗ nếu có giới hạn thời gian và không phá bằng chứng. Không dùng áp lực “đã gần xong” để kéo dài cửa sổ tùy ý.

### 9.2. Runbook rollback cho tình huống chỉ chuyển đọc

1. Chỉ huy công bố rollback, ghi lý do và thời điểm.
2. Dừng thay đổi routing mới; vô hiệu hóa các hành động tự động có thể chuyển consumer trở lại đích lỗi.
3. Xác minh nhánh cũ còn đủ dữ liệu và bắt kịp đến mốc phục vụ cần thiết. Nếu phải mở lại apply, theo dõi đến khi đạt ngưỡng.
4. Chuyển hai consumer về endpoint/catalog cũ bằng cấu hình đã chốt.
5. Xử lý cache, connection pool hoặc phiên đang chạy theo thiết kế của consumer; xác minh đích thực tế.
6. Chạy truy vấn nghiệp vụ, thử quyền và kiểm tra độ mới từ phía consumer.
7. Cô lập tác vụ lỗi ở hệ thống mới, giữ snapshot/log để điều tra.
8. Ghi bằng chứng kết thúc và thông báo trạng thái cho những bên đã được xác định trong kế hoạch.

Có thể đưa consumer về cũ trước khi bắt kịp nếu mức dữ liệu tạm thời vẫn nằm trong hợp đồng phục vụ đã duyệt. Không tuyên bố “đã khôi phục” trước khi đủ tiêu chí kết thúc RTO.

Hệ thống cũ vẫn phải có công suất và quyền truy cập. Một endpoint tồn tại nhưng compute đã tắt hoặc credential bị thu hồi không phải đường rollback sẵn sàng.

### 9.3. Sau khi hệ thống mới nhận ghi: bài toán khác hẳn

Giả sử ứng dụng đã ghi một đơn hàng mới chỉ vào đích mới. Nếu đổi routing về nguồn cũ ngay, đơn hàng đó không có ở nguồn cũ. Đây có thể là mất dữ liệu nhìn từ ứng dụng dù bản ghi vẫn nằm trong đích mới.

Trước khi chuyển writer, phải chọn và diễn tập một chiến lược:

| Chiến lược | Điều kiện cần |
|---|---|
| Chưa mở ghi ở đích mới cho đến cổng cuối | Chấp nhận được thời gian chặn ghi |
| Đồng bộ ngược đã thiết kế | Hỗ trợ kiểu dữ liệu, thứ tự, delete, chống vòng lặp và xử lý xung đột |
| Dừng ghi mới rồi hòa giải delta về nguồn cũ | Có định danh, log và quy tắc hợp nhất; đủ thời gian RTO |
| Roll-forward, sửa để tiếp tục ở đích mới | Có bản sao bảo vệ, phương án phục hồi và quyết định chấp nhận rủi ro |

Không tự bật replication hai chiều trong lúc sự cố. Hai hệ thống cùng nhận ghi độc lập có thể tạo xung đột khóa, thứ tự cập nhật khác nhau hoặc nhân bản vòng.

Điểm sau đó không còn rollback tức thì phải được ghi rõ trong runbook. Nó thường liên quan đến lần ghi có thẩm quyền đầu tiên ở đích mới, thay đổi schema không tương thích, hoặc việc nguồn cũ không còn được cập nhật. Không phải mọi lỗi sau điểm đó đều có thể giải quyết bằng “đổi DNS lại”.

### 9.4. Fencing để chỉ có một writer có thẩm quyền

Khi bàn giao ghi, cần cơ chế ngăn writer cũ tiếp tục ghi, không chỉ yêu cầu nó tự nguyện dừng. Có thể dùng quyền, lease, phiên bản quyền sở hữu hoặc cơ chế fencing phù hợp nền tảng.

Thiết kế phải xử lý cả trường hợp tiến trình cũ sống lại sau mạng chập chờn. Một tiến trình không biết mình đã mất quyền không được phép tiếp tục commit ghi có thẩm quyền.

Việc cấp quyền cho writer mới chỉ diễn ra sau khi chứng minh writer cũ đã bị chặn và delta tại ranh giới đã được xử lý. Chính xác cơ chế nào dùng được cần được thử trên hệ thống cụ thể.

## 10. Diễn tập và quan sát những gì?

### 10.1. Diễn tập đường thành công chưa đủ

Cần thử cả:

- Một bước đối soát thất bại.
- CDC chậm hoặc ngừng rồi chạy lại.
- Retry sau trạng thái commit không rõ.
- Consumer vẫn giữ connection hoặc cache cũ.
- Thiếu quyền ở một tài khoản dịch vụ.
- Rollback sau khi đã chuyển toàn bộ consumer.
- Với migration có ghi, phát sinh delta tại đích mới rồi thử phương án bảo toàn delta.

Dùng dữ liệu giả lập hoặc môi trường được phê duyệt; không tạo sự cố trực tiếp trên sản xuất chỉ để thử runbook.

Kết quả diễn tập phải chỉ ra thời gian từng bước, công suất thực tế và phần nào chưa được kiểm chứng. Thử với một phần trăm dữ liệu không tự chứng minh hoàn thành cùng thời gian trên toàn bộ dữ liệu.

### 10.2. Dashboard cutover tối thiểu

| Nhóm | Tín hiệu |
|---|---|
| Nguồn | Tốc độ phát sinh, vị trí commit, khả năng lưu log |
| Capture | Lỗi lấy thay đổi, vị trí đã ghi bền vững |
| Apply | Vị trí đã áp dụng, backlog, tốc độ giảm backlog |
| Dữ liệu | Khóa trùng, thiếu khóa, null bất thường, sai lệch tổng hợp |
| Phục vụ | Lỗi truy vấn, độ trễ theo workload, consumer đang dùng đích nào |
| Tài nguyên | CPU, bộ nhớ, hàng đợi, giới hạn kết nối, lưu trữ |
| Rollback | Trạng thái nhánh cũ, lag và biên retention còn lại |

Đừng chỉ theo dõi trung bình. Một workload tài chính chạy chậm nghiêm trọng có thể bị che bởi nhiều truy vấn nhỏ. Cảnh báo phải gắn với người trực và hành động, không chỉ xuất hiện trên biểu đồ.

### 10.3. Bằng chứng sau cutover

Lưu trong phạm vi bảo mật phù hợp:

- Run ID, người quyết định và các thời điểm.
- Manifest H và phiên bản mã/schema.
- Kết quả đối soát, kiểm thử consumer và quyền truy cập.
- Trạng thái routing trước/sau.
- Checkpoint trước/sau và bằng chứng replay nếu có.
- Các ngoại lệ, sự cố và quyết định.
- Thời điểm hết cửa sổ rollback và điều kiện ngừng hệ thống cũ.

Không đưa dữ liệu nhạy cảm, khóa bí mật hay toàn bộ bản ghi khách hàng vào log chỉ để tiện chụp bằng chứng.

## 11. Những lỗi thiết kế thường gặp

| Cách làm sai | Vì sao nguy hiểm | Cách sửa |
|---|---|---|
| Freeze mọi thứ nhưng không liệt kê writer | Writer ẩn vẫn chạy | Kiểm kê quyền ghi, lịch, consumer và tác vụ thủ công |
| So hai hệ thống theo thời gian hiện tại | Dữ liệu biến động khiến kết quả khó diễn giải | Chốt cùng H và snapshot |
| Chỉ kiểm tra số dòng | Không phát hiện sai bản ghi hoặc sai ngữ nghĩa | So khóa, nội dung, tổng hợp và consumer |
| Coi CDC lag bằng 0 là đủ | Có thể checkpoint sai hoặc thiếu delete | Đối soát dữ liệu và kiểm thử vòng đời thay đổi |
| Để nhánh cũ hết log | Không thể bắt kịp khi rollback | Theo dõi retention, lag và khả năng replay |
| Xóa cũ ngay sau go | Mất đường quay lại trước chu kỳ nghiệp vụ tiếp theo | Giữ cửa sổ rollback có chủ sở hữu |
| Sửa offset để bỏ qua sự cố | Có thể đánh dấu dữ liệu chưa xử lý là đã xong | Phục hồi theo cơ chế đã thử, replay và khử trùng |
| Chuyển về cũ sau khi mới đã nhận ghi | Mất các thay đổi chỉ tồn tại ở mới | Hòa giải delta hoặc roll-forward theo kế hoạch |
| Không kiểm tra cache và pool | Consumer thực tế không theo routing mong muốn | Kiểm thử từ consumer và xác nhận đích thực |
| Không dành thời gian rollback | Phát hiện lỗi đúng nhưng không còn thời gian khôi phục | Đặt hạn go/no-go từ ngân sách quay lại |

## 12. Bài tập tự thực hành

### Đề bài

Dùng tình huống chuyển tầng phân tích ở mục 8, với các bổ sung độc lập dưới đây:

1. Ở H, bảng cũ có 600.000 đơn VND, tổng amount_minor là 15.000.000.000. Bảng mới có cùng số dòng và cùng tổng tiền. Có thể quyết định go chỉ từ hai con số này không? Nêu ba kiểm tra bổ sung.
2. Trong một lần diễn tập khác, apply dừng 10 phút, nguồn vẫn tạo 1.000 sự kiện/giây, apply sau khi mở lại xử lý 3.000 sự kiện/giây. Tính backlog và thời gian bắt kịp theo mô hình tốc độ không đổi.
3. Tại T+11, consumer mới lỗi quyền. Nhánh cũ đã bắt kịp, không consumer nào ghi trực tiếp vào tầng phân tích. Đề xuất thứ tự rollback và bằng chứng kết thúc.
4. Thay đổi giả định: ứng dụng đã ghi 50 giao dịch có thẩm quyền chỉ vào đích mới. Vì sao không thể dùng nguyên rollback ở câu 3?
5. Một bản sửa nóng thay đổi cách làm tròn tiền sau khi đối soát đã đạt. Cần làm gì trước khi tiếp tục?

### Tự đối chiếu

1. **Chưa đủ để go.** Kiểm tra tập khóa và tính duy nhất; so nội dung/giá trị theo khóa; so quan hệ và truy vấn nghiệp vụ. Các bảng phải thật sự ở cùng H. Hai sai lệch có thể triệt tiêu trong tổng.
2. Backlog là 10 × 60 × 1.000 = **600.000 sự kiện**. Tốc độ giảm thuần là 3.000 − 1.000 = **2.000 sự kiện/giây**. Bắt kịp cần **300 giây, tức 5 phút**. Không cộng trường hợp này vào backlog của ví dụ chính.
3. Công bố rollback; khóa thay đổi routing tự động; xác minh nhánh cũ; đưa consumer về cũ; xử lý cache/pool; thử quyền, truy vấn và độ mới; cô lập đích lỗi. Kết thúc khi hai consumer thực tế phục vụ đúng từ cũ và đạt ngưỡng độ mới đã thỏa thuận.
4. Nguồn cũ thiếu 50 giao dịch đó. Cần bảo toàn và hòa giải delta, dùng đồng bộ ngược đã được thử hoặc lựa chọn roll-forward phù hợp. Không đổi routing mù rồi gọi là khôi phục.
5. Ghi ngoại lệ; đánh giá lại hợp đồng ngữ nghĩa; triển khai phiên bản được duyệt một cách nhất quán; chạy lại đối soát và kiểm thử bị ảnh hưởng; chốt lại bằng chứng go/no-go.

## 13. Checklist trước quyết định chuyển chính thức

- [ ] Phạm vi đọc/ghi và nguồn có thẩm quyền được viết rõ.
- [ ] Mọi consumer, writer và tác vụ định kỳ thuộc phạm vi đã được kiểm kê.
- [ ] Freeze có thời hạn, người chịu trách nhiệm và kiểm soát thực thi.
- [ ] Phiên bản mã, schema và cấu hình được ghim.
- [ ] H được định nghĩa, lưu lại và phản ánh đúng trong các snapshot liên quan.
- [ ] Đối soát gồm khóa, nội dung, ngữ nghĩa và quan hệ, không chỉ đếm dòng.
- [ ] Backlog, công suất bắt kịp và retention có biên an toàn.
- [ ] Quyền, routing, cache và connection đã được thử từ consumer.
- [ ] RPO, RTO, độ mới và các điểm bắt đầu/kết thúc đo đã thống nhất.
- [ ] Có hạn go/no-go để còn đủ thời gian quay lại.
- [ ] Rollback đã diễn tập; hệ thống cũ còn đủ dữ liệu, quyền và công suất.
- [ ] Biết chính xác thời điểm sau đó ghi mới làm rollback phức tạp hơn.
- [ ] Có người quyết định cuối cùng, người trực và nơi lưu bằng chứng.
- [ ] Đóng hệ thống cũ là một quyết định riêng sau giai đoạn ổn định.

## Kết luận

Cutover an toàn dựa trên ba điều: biết chính xác thứ gì đang được chuyển, chứng minh dữ liệu đúng tại một ranh giới đã chốt và duy trì một đường khôi phục có thể thực hiện trong ngân sách thời gian.

Đóng băng giúp giảm bất định; đối soát và quan sát cung cấp bằng chứng; runbook xác định ai làm gì; rollback bảo vệ việc phục vụ khi bằng chứng không đạt. Khi hệ thống mới đã nhận ghi có thẩm quyền, phải bảo toàn các thay đổi mới trước khi nghĩ đến việc quay lại. Đó là khác biệt giữa một lần “đổi endpoint” và một quy trình migration dữ liệu có thể vận hành.
