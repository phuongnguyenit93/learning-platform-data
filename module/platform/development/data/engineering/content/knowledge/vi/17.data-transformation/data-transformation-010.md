# Kiểm chứng tính xác định và khả năng tái lập của phép biến đổi

Một phép biến đổi có thể chạy hai lần đều thành công nhưng tạo ra hai kết quả khác nhau. Nguyên nhân có thể là đầu vào thay đổi, bảng tham chiếu được cập nhật, câu lệnh chọn một hàng không có thứ tự đầy đủ hoặc logic dùng thời gian hiện tại. Khi đó, chạy lại job chưa đủ để giải thích một báo cáo cũ hay kiểm tra một bản sửa.

Tính xác định giúp cùng đầu vào và các tham số đã chốt cho cùng kết quả theo hợp đồng. Khả năng tái lập còn đòi hỏi tìm lại được các đầu vào, artifact và điều kiện đó vào một lần chạy khác. Trong kỹ thuật dữ liệu, hai đặc tính này hỗ trợ backfill, kiểm tra chất lượng, điều tra sự cố và công bố kết quả có lineage.

Sau bài học, bạn có thể:

- Phân biệt xác định, tái lập, đúng nghiệp vụ và idempotency.
- Liệt kê các đầu vào ẩn như đồng hồ, reference hiện tại, thứ tự xử lý và môi trường.
- Thiết kế quy tắc chọn revision, tính toán và ghi kết quả có ranh giới rõ.
- So sánh kết quả logic mà không nhầm khác biệt file vật lý với sai dữ liệu.
- Lập bộ kiểm tra và manifest đủ để tái hiện một lần biến đổi.

## 1. Bốn câu hỏi không thể thay thế nhau

| Thuộc tính | Câu hỏi | Ví dụ phản chứng |
| --- | --- | --- |
| Tính xác định | Cùng mọi đầu vào liên quan có cho cùng kết quả không? | Chọn “hàng đầu tiên” theo thứ tự không được bảo đảm |
| Khả năng tái lập | Có tìm lại và thực thi được đúng điều kiện của lần chạy trước không? | Mã nguồn còn nhưng bảng mapping cũ đã bị ghi đè |
| Tính đúng | Kết quả có đáp ứng định nghĩa nghiệp vụ không? | Luôn nhân gram với 1000 thay vì chia 1000 |
| Idempotency của tác động ghi | Chạy/áp dụng lại có làm đổi đích ngoài ý muốn không? | Hàm tính ra cùng số 5 nhưng mỗi lần đều cộng thêm 5 vào bảng tổng |

Một phép tính sai có thể hoàn toàn xác định. Một hàm đúng và xác định cũng có thể được gọi bởi một sink không an toàn khi retry. Vì vậy, kiểm tra “hai lần giống nhau” cần đi cùng một oracle đúng và giao thức ghi phù hợp.

### 1.1 Mô hình hóa đầy đủ đầu vào

Có thể mô tả một phép biến đổi:

```text
Y = F(D, R, P, A, E)
```

Trong đó:

- D: dữ liệu đầu vào và phạm vi được chọn.
- R: dữ liệu tham chiếu, schema và lịch có phiên bản.
- P: tham số nghiệp vụ, như cutoff, timezone, đơn vị và quy tắc làm tròn.
- A: artifact của phép biến đổi, gồm mã, macro, UDF và dependency.
- E: các điều kiện môi trường có ảnh hưởng tới ngữ nghĩa, như kiểu số, collation và timezone rules.

Nếu F còn đọc đồng hồ hiện tại hoặc gọi một API mutable, chúng cũng là đầu vào dù không xuất hiện trong chữ ký hàm. Cần đưa chúng vào hợp đồng, đóng băng kết quả phụ thuộc hoặc công bố giới hạn tái lập.

Không cần ghim mọi chi tiết phần cứng nếu hợp đồng chỉ đòi cùng kết quả logic và kiểu tính không phụ thuộc chúng. Nhưng phải xác định những yếu tố nào thực sự có thể đổi kết quả.

### 1.2 “Giống nhau” ở mức nào?

| Mức so sánh | Điều cần bằng nhau | Khi phù hợp |
| --- | --- | --- |
| Kết quả nghiệp vụ | Key, giá trị và trạng thái chất lượng theo định nghĩa | Phần lớn model phân tích |
| Quan hệ có kiểu | Schema cùng multiset các hàng, kể cả số lần lặp | Kiểm tra model SQL/DataFrame |
| Chuỗi có thứ tự | Các phần tử và thứ tự quy định | Top-N, hành trình, danh sách hiển thị |
| Artifact byte | Từng byte và metadata được bao gồm trong hợp đồng | Xuất file có yêu cầu tái tạo chính xác |

Hai file Parquet khác cách chia file có thể chứa cùng quan hệ logic. Hai file CSV cùng tổng số dòng có thể khác dữ liệu nghiệp vụ.

Hãy chọn mức cần chứng minh trước. Đừng yêu cầu byte giống hệt nếu mục tiêu là bảng logic, rồi coi một thay đổi compression là lỗi tính toán. Cũng đừng bỏ qua thứ tự nếu chính thứ tự là một phần kết quả.

### 1.3 Metadata vận hành cần được phân loại

Các trường như run_id, attempted_at, worker_id và thời gian thực thi thường khác ở mỗi lần chạy. Chúng có thể nằm trong audit nhưng không thuộc nội dung nghiệp vụ cần bằng nhau.

Ngược lại, một trường as_of_time quyết định dữ liệu được chọn là tham số nghiệp vụ. Không loại nó khỏi so sánh như “metadata” nếu nó làm thay đổi kết quả.

Cần liệt kê rõ các cột được so, các cột audit được phép khác và lý do. Không bỏ mọi timestamp khỏi phép so sánh để làm test vượt qua.

## 2. Đóng băng phạm vi đầu vào trước khi nói về tái lập

### 2.1 Cùng query không có nghĩa cùng dữ liệu

```sql
SELECT *
FROM source_measurements
WHERE measured_at < CURRENT_TIMESTAMP;
```

Ngày mai, câu query vẫn giống nhưng tập được đọc có thể lớn hơn. Ngay cả khi thay current time bằng một cutoff cố định, bảng nguồn mutable vẫn có thể sửa hoặc xóa hàng có measured_at cũ.

Cần một snapshot/table version, manifest file bất biến hoặc phạm vi log còn đọc được với định danh nguồn rõ ràng. Một cutoff là điều kiện chọn; nó không tự là snapshot dữ liệu.

### 2.2 Snapshot phải bao phủ các nguồn liên quan

Nếu đọc fact lúc 08:00 và mapping lúc 08:05, một lần chạy lại có thể đọc các phiên bản khác. Ghi rõ version của từng nguồn.

Trong PostgreSQL, Read Committed có thể cho hai SELECT liên tiếp thấy các snapshot khác nhau nếu giao dịch khác commit ở giữa. Mức cô lập và cách thu dữ liệu cần phù hợp với yêu cầu nhất quán. Xem [PostgreSQL: transaction isolation](https://www.postgresql.org/docs/current/transaction-iso.html).

Một transaction trong một database không tự tạo snapshot toàn cục cho nhiều database hay object store. Với nhiều nguồn, cần một manifest liên kết các frontier/version và mô tả mức nhất quán đạt được.

### 2.3 Chốt artifact tham chiếu

Các phụ thuộc thường bị quên:

- Bảng ánh xạ mã nguồn sang mã chuẩn.
- Tỷ lệ/quy cách dùng để đổi đơn vị.
- Lịch ngày làm việc, ca, timezone rules.
- Schema và quy tắc giải mã của dữ liệu cũ.
- Danh sách trạng thái được chấp nhận.
- Mô hình hoặc kết quả từ dịch vụ làm giàu.
- Quy tắc phân bổ và trọng số.

Tên `current_mapping` hoặc `latest_schema` là một điểm truy cập mutable, không phải định danh artifact đủ để tái lập. Có thể dùng tên đó trong vận hành, nhưng manifest lần chạy cần chỉ ra nó đã resolve thành phiên bản nào.

### 2.4 Lưu giữ phải đáp ứng lời hứa tái lập

Một manifest hoàn hảo trỏ tới các file đã bị xóa không giúp chạy lại. Cần kiểm tra:

- Artifact còn tồn tại và đọc được.
- Quyền truy cập và khóa giải mã còn dùng được theo chính sách.
- Schema/reader tương thích với dữ liệu.
- Log chưa mất phần bắt buộc hoặc có archive thay thế.
- Reference version còn được giữ.
- Có quy trình dựng môi trường đủ tương thích.

Lời hứa “tái lập trong 90 ngày” cần gắn với chính sách lưu những thành phần này. Không chỉ giữ mã nguồn 90 ngày.

## 3. Những nguồn làm kết quả thay đổi ngoài ý muốn

### 3.1 Đồng hồ hiện tại

Ví dụ:

```text
age_days = current_date - event_date
eligible = received_at < now()
business_day = date của lúc job chạy
```

Nếu đó là kết quả cần tái hiện, truyền reporting_as_of hoặc input_cutoff như tham số cố định. Nếu đó là audit của lần thực thi, giữ ở vùng metadata vận hành.

Spark current_timestamp trả thời điểm bắt đầu đánh giá query, thống nhất giữa các lời gọi trong cùng query. Nó không hứa giá trị giống nhau qua hai query chạy ở hai lần khác nhau. Xem [Spark: current_timestamp](https://spark.apache.org/docs/latest/api/python/reference/pyspark.sql/api/pyspark.sql.functions.current_timestamp.html).

Một giá trị ổn định trong một câu query chưa đồng nghĩa một phép biến đổi tái lập qua nhiều lần chạy.

### 3.2 Chọn bản ghi với thứ tự chưa đủ

```sql
ROW_NUMBER() OVER (
    PARTITION BY measurement_id
    ORDER BY updated_at DESC
)
```

Nếu hai bản ghi cùng updated_at nhưng khác nội dung, thứ tự chưa phân xử hết. Kết quả có thể phụ thuộc kế hoạch hoặc thứ tự nguồn.

Có hai trường hợp:

- Nghiệp vụ có quy tắc chọn hợp lệ: bổ sung version/sequence/tie-breaker đúng nghĩa.
- Hai nội dung mâu thuẫn cùng identity/version: báo lỗi, không chọn bằng một ID tùy ý chỉ để kết quả ổn định.

Tính xác định không cho phép giải quyết mâu thuẫn nguồn bằng một lựa chọn vô căn cứ.

Tương tự, LIMIT không có thứ tự hoặc chỉ sort theo một giá trị nhiều tie không đủ cho một tập top-N ổn định.

### 3.3 Thứ tự hàng không được ngầm coi là dữ liệu

PostgreSQL không bảo đảm thứ tự output nếu không có ORDER BY; thứ tự có thể phụ thuộc scan, join và cách lưu. Các cột sắp tiếp theo dùng để phân xử tie của cột trước. Xem [PostgreSQL: ORDER BY](https://www.postgresql.org/docs/current/queries-order.html).

Điều đó không có nghĩa phải sort toàn bảng trước mọi phép tính. Với một quan hệ không có thứ tự, hãy so sánh theo key/multiset. Chỉ cần thứ tự đầy đủ khi lựa chọn hoặc đầu ra thật sự phụ thuộc nó.

Một số aggregate tạo danh sách giữ thứ tự quan sát. Spark ghi rõ collect_list có thể có thứ tự không xác định sau shuffle. Nếu danh sách là một phần nội dung đầu ra, cần sort theo quy tắc có ý nghĩa hoặc khai báo rõ nó là một multiset. Xem [Spark: collect_list](https://spark.apache.org/docs/latest/api/python/reference/pyspark.sql/api/pyspark.sql.functions.collect_list.html).

### 3.4 Random, UUID và ID phụ thuộc cách chạy

Một ID ngẫu nhiên mới ở mỗi replay làm cùng sự kiện trông như sự kiện mới. ID dựa vào số thứ tự task/partition cũng có thể đổi khi cách chia dữ liệu đổi.

Nếu cần danh tính ổn định:

- Dùng key nghiệp vụ đầy đủ có hợp đồng.
- Hoặc tạo ID từ một encoding ổn định của key kèm namespace/version.
- Phân biệt identity với fingerprint của nội dung.
- Không dùng hash như bằng chứng tuyệt đối không có collision.

Nếu cần lấy mẫu ổn định theo record, một quy tắc hash của key + salt/version có thể phù hợp hơn random theo thứ tự gọi. Cần cố định thuật toán, cách mã hóa, ngưỡng và xử lý key thiếu.

Một seed chỉ là một phần của cơ chế giả ngẫu nhiên. Muốn tái tạo phải biết thuật toán, phạm vi/sequence lời gọi và các điều kiện engine có thể ảnh hưởng. Đừng tuyên bố “có seed là đủ cho mọi thay đổi parallelism”.

### 3.5 Floating point và thứ tự cộng

Binary floating point biểu diễn gần đúng nhiều phân số thập phân; thứ tự cộng có thể ảnh hưởng sai số. Thay cách chia dữ liệu có thể làm cây aggregate đổi. Xem [Python: floating-point arithmetic](https://docs.python.org/3/tutorial/floatingpoint.html).

Chọn kiểu số và mức so sánh theo yêu cầu. Mục 8 trình bày chính sách precision, rounding và tolerance; không đợi kết quả khác rồi mới nới ngưỡng.

### 3.6 Môi trường và trạng thái bên ngoài

Các yếu tố còn có thể ảnh hưởng:

| Phụ thuộc | Rủi ro | Hướng kiểm soát |
| --- | --- | --- |
| Session timezone/locale | Parse và business date khác | Cấu hình tường minh, test chéo session |
| Collation/Unicode rules | So sánh/sort text khác | Chốt ngữ nghĩa và phiên bản cần thiết |
| Dependency/UDF | Logic hoặc kiểu trả về đổi | Artifact bất biến, lock/version phù hợp |
| API lookup hiện tại | Dữ liệu làm giàu đổi | Snapshot hoặc lưu response/version |
| Biến môi trường ẩn | Nhánh logic khác | Đưa tham số ngữ nghĩa vào manifest |
| Global mutable state trong UDF | Phụ thuộc thứ tự task | Thiết kế hàm thuần hoặc state có giao thức |
| Quyền row-level tại nguồn | Cùng query thấy scope khác | Ghi identity/policy và phạm vi được phép |

Một lời gọi API ngoài có tác động ghi còn đặt ra idempotency và quyền phát hành. Không dùng một “hàm biến đổi” chứa side effect không kiểm soát rồi kỳ vọng retry an toàn.

## 4. Fixture kiểm tra tính xác định và tái lập

Fixture này là dữ liệu học tập độc lập. Mục tiêu là tính tổng khối lượng hiện hành theo product sau khi chọn revision hợp lệ.

### 4.1 Hợp đồng biến đổi

- `measurement_id` ổn định trong source_system.
- Mỗi revision là ảnh đầy đủ của một phép đo.
- Cùng measurement_id/revision phải có cùng nội dung logic.
- Revision lớn hơn thay revision nhỏ hơn.
- Cùng revision khác nội dung là CONFLICT, không chọn bản đến sau.
- Chỉ bản revision cao nhất đã được kiểm tra của mỗi measurement_id góp vào tổng. Nếu một revision của measurement có conflict trong scope, tách toàn measurement khỏi tập valid của lần chạy; không tự lùi về revision thấp hơn.
- Input scope được chốt bằng manifest.
- Unit g đã được chuẩn hóa thành mass_kg trước phép tổng.
- Product mapping dùng release cố định `product-map-v3`.
- Kết quả logic là multiset các dòng `product_id, measurement_id, revision, mass_kg`; thứ tự file không thuộc hợp đồng.

### 4.2 Dữ liệu raw theo lần nhận

| Receive row | Source | Measurement | Revision | Product code | Mass | Unit | Received at |
| --- | --- | --- | --- | --- | ---: | --- | --- |
| R1 | scale_a | M1 | 1 | A-01 | 1000 | g | 2026-11-12T01:00:00Z |
| R2 | scale_a | M2 | 1 | A-01 | 500 | g | 2026-11-12T01:00:01Z |
| R3 | scale_a | M1 | 1 | A-01 | 1000 | g | 2026-11-12T01:00:02Z |
| R4 | scale_a | M1 | 2 | A-01 | 1200 | g | 2026-11-12T01:05:00Z |
| R5 | scale_b | M3 | 1 | B02 | 2.5 | kg | 2026-11-12T01:06:00Z |
| R6 | scale_a | M2 | 1 | A-01 | 500 | g | 2026-11-12T01:07:00Z |
| R7 | scale_b | M4 | 1 | B02 | 0.75 | kg | 2026-11-12T01:08:00Z |
| R8 | scale_b | M4 | 1 | B02 | 0.80 | kg | 2026-11-12T01:09:00Z |

R3 và R6 là bản lặp cùng nội dung logic của R1/R2. R4 là revision mới của M1. R8 xung đột với R7 vì cùng M4/revision 1 nhưng mass khác.

Giả sử mapping release v3:

```text
scale_a/A-01 → P100
scale_b/B02  → P200
```

Input scope [R1,R8] đã được đóng băng theo manifest. R8 không bị loại khỏi phạm vi chỉ vì nó lỗi; nó cần xuất hiện trong báo cáo conflict.

### 4.3 Oracle logic

Sau khi loại bản lặp và tách conflict:

```text
M1 → revision 2, P100, 1.2 kg
M2 → revision 1, P100, 0.5 kg
M3 → revision 1, P200, 2.5 kg
M4 → không đóng góp vì conflict chưa giải quyết
```

Tổng hợp theo product:

```text
P100 = 1.2 + 0.5 = 1.7 kg
P200 = 2.5 kg
Tổng VALID = 4.2 kg
Conflict count = 1 measurement (M4)
```

Nếu chính sách yêu cầu dừng toàn bộ khi có conflict, kết quả phục vụ có thể không được công bố; 4.2 kg chỉ là oracle của tập valid trước khi quyết định công bố. Không biến “có thể tính partial” thành “đã xuất bản đầy đủ”.

### 4.4 Hai lần chạy hợp lệ

**Chạy A:** đọc raw theo thứ tự R1…R8, phân vùng theo source.

**Chạy B:** đọc cùng manifest nhưng đổi thứ tự batch, ví dụ [R4,R7,R2,R8] rồi [R1,R6,R3,R5].

Một phép biến đổi xác định theo hợp đồng phải cho cùng tập logic:

```text
VALID rows:
(P100, M1, v2, 1.2)
(P100, M2, v1, 0.5)
(P200, M3, v1, 2.5)

CONFLICT:
(M4, v1, 0.75 vs 0.80)

Totals:
P100=1.7, P200=2.5, total=4.2
```

Thứ tự trace và timestamp audit của lần chạy có thể khác. Nếu muốn kiểm tra bằng text, sort theo `product_id, measurement_id, revision` trước; không so dòng theo thứ tự đọc ngẫu nhiên.

## 5. Chọn revision và bắt xung đột một cách xác định

### 5.1 Gộp bản lặp logic rồi chọn revision

Giả sử normalized_input chỉ chứa các record đã qua kiểm tra kiểu, unit và mapping; các trường nghiệp vụ dưới đây đều bắt buộc không null. Metadata nhận nằm ở audit riêng.

```sql
WITH logical_variants AS (
    SELECT DISTINCT
        source_system,
        measurement_id,
        revision,
        product_id,
        mass_kg
    FROM normalized_input
    WHERE input_manifest_id = 'raw-snapshot-2026-11-12-01'
),
conflicting_revisions AS (
    SELECT
        source_system,
        measurement_id,
        revision
    FROM logical_variants
    GROUP BY source_system, measurement_id, revision
    HAVING COUNT(*) > 1
),
eligible AS (
    SELECT v.*
    FROM logical_variants v
    WHERE NOT EXISTS (
        SELECT 1
        FROM conflicting_revisions c
        WHERE c.source_system = v.source_system
          AND c.measurement_id = v.measurement_id
    )
),
ranked AS (
    SELECT
        e.*,
        ROW_NUMBER() OVER (
            PARTITION BY source_system, measurement_id
            ORDER BY revision DESC
        ) AS rn
    FROM eligible e
)
SELECT source_system, measurement_id, revision, product_id, mass_kg
FROM ranked
WHERE rn = 1;
```

SELECT DISTINCT ở đây có phạm vi cố ý: nó gộp các lần giao nhận có cùng bộ trường logic đã định nghĩa. Nó không gộp các measurement_id khác nhau chỉ vì cùng mass. Nếu model có thêm thuộc tính nghiệp vụ, phải thêm chúng vào nội dung logic, không bỏ khỏi phép phát hiện conflict.

Sau logical_variants, một identity/revision có nhiều dòng là nhiều nội dung. Chính sách fixture tách toàn measurement có revision conflict khỏi kết quả valid trong scope, tránh âm thầm dùng bản cũ như thể đó là trạng thái mới nhất đã xác nhận.

Với các measurement còn lại, mỗi revision chỉ có một dòng logic. ORDER BY revision DESC vì vậy xác định duy nhất revision cao nhất. Không chọn receive row hay run_id làm đại diện trong kết quả nghiệp vụ. Nếu cần lineage của mọi lần nhận, lưu quan hệ audit riêng.

Không thêm received_at DESC để phân xử hai nội dung cùng revision. Arrival time không chứng minh nội dung nào đúng.

### 5.2 Canonical content và JSON

Nếu nội dung được lưu JSON, hai object có thứ tự field khác nhau có thể có cùng ý nghĩa. Cần quy tắc canonical hóa field order, number representation, null và Unicode trước hash/so sánh.

RFC 8785 mô tả một cách canonicalize JSON với property sorting cho mục tiêu biểu diễn invariant có thể hash; đây là tài liệu tham khảo, không tự là yêu cầu mọi pipeline phải dùng. Xem [RFC 8785: JSON Canonicalization Scheme](https://www.rfc-editor.org/rfc/rfc8785/).

Nếu schema đã chuẩn hóa thành cột typed, so cột canonical thường dễ kiểm soát hơn hash chuỗi JSON tự nối.

### 5.3 Null và conflict

Hai giá trị null không phải lúc nào cũng là cùng nội dung:

- Null “không đo được” theo contract.
- Null do parse lỗi.
- Trường vắng được default.
- Trường có object null.

Canonical content phải bao gồm trạng thái chất lượng/ý nghĩa cần phân biệt. Không biến mọi null thành chuỗi rỗng rồi tuyên bố hai record cùng nội dung.

## 6. Deterministic output không đồng nghĩa byte output

### 6.1 Quan hệ không có thứ tự

Một bảng relational không có thứ tự tự nhiên. PostgreSQL nêu rõ output không có ORDER BY là không được bảo đảm theo một thứ tự cố định. Nếu phép biến đổi trả bảng, kiểm tra theo tập dòng/khóa và giá trị, không đòi scan order.

Với fixture, sau sort khóa logic, output:

```text
P100 | M1 | v2 | 1.2
P100 | M2 | v1 | 0.5
P200 | M3 | v1 | 2.5
```

Nếu engine ghi Parquet thành nhiều file, thứ tự file và row group có thể khác mà bảng logic vẫn đúng.

### 6.2 Danh sách có thứ tự cần tie-breaker đầy đủ

Nếu output là lịch sử measurements theo thời gian, định nghĩa:

```text
ORDER BY measured_at ASC, source_system ASC, measurement_id ASC, revision ASC
```

Nếu hai dòng vẫn hòa sau tất cả cột, hoặc chúng tương đương về kết quả và có thể coi là multiset, hoặc hợp đồng còn thiếu một tie-breaker. Không dùng vị trí partition/số task làm tie-breaker nghiệp vụ khi nó thay đổi theo parallelism.

Spark collect_list giữ duplicate nhưng thứ tự có thể không xác định sau shuffle. Nếu cần danh sách ổn định, sort array theo khóa đã chốt sau khi collect hoặc xây cấu trúc có thứ tự; việc sort phải phù hợp kích thước dữ liệu. Xem [Spark: collect_list và thứ tự](https://spark.apache.org/docs/latest/api/python/reference/pyspark.sql/api/pyspark.sql.functions.collect_list.html).

### 6.3 Canonical serialization cho fingerprint/manifest

Một manifest hoặc row hash hữu ích khi:

- Xác định field và kiểu được bao gồm.
- Quy định timezone/time precision.
- Quy định decimal scale và encoding.
- Quy định null/missing.
- Quy định key sort trong object/list.
- Ghi thuật toán hash và version.

Không hash một chuỗi in debug có timestamp run hoặc thứ tự map không ổn định. Một canonical representation có thể làm việc tái lập dễ hơn, nhưng không sửa một identity/semantics sai.

## 7. Idempotent và stateful output

### 7.1 Hàm pure khác sink có tác động

Một model:

```text
summary = transform(input_manifest)
```

có thể cho cùng summary mỗi lần. Nhưng sink:

```text
INSERT INTO running_total SELECT summary_value
```

sẽ cộng thêm nếu chạy lại. Cần ghi theo result_key/generation, replace scope hoặc upsert idempotent. Cùng logic tính không tự làm tác động ghi idempotent.

Một bảng output có thể lưu:

```text
result_key
input_manifest_id
transform_version
result_revision
quality_status
value
published_at
```

Retry cùng generation có thể nhận diện đã publish; generation mới có chủ đích có thể thay con trỏ phục vụ.

### 7.2 Trạng thái lũy kế phải có checkpoint/ledger phù hợp

Nếu phép biến đổi đọc delta và cập nhật state, cần gắn state với frontier input. Không khôi phục một state cũ rồi đọc lại cùng delta mà không có dedup/version.

Một hàm “tổng hợp theo batch” có thể xác định với cùng batch input, nhưng stateful incremental thay đổi phụ thuộc checkpoint, retention và phạm vi replay. Manifest phải nói state bắt đầu từ đâu.

### 7.3 External lookup và current reference

Lookup bảng reference hiện tại làm kết quả phụ thuộc thời điểm chạy. Để tái lập:

- Dùng snapshot/reference release đã chốt.
- Hoặc lưu version/response của lookup cho từng input.
- Hoặc công bố rõ kết quả là “theo reference hiện tại lúc chạy” và không hứa tái hiện lịch sử.

Không đưa `current_mapping` vào manifest như một chuỗi tên duy nhất nếu nó có thể trỏ bản mới ngày mai.

## 8. Numeric reproducibility

### 8.1 Decimal ưu tiên khi cần exact

Binary floating point không biểu diễn chính xác hầu hết phân số thập phân; thứ tự cộng có thể tạo khác biệt. Với tiền hoặc đại lượng cần quy tắc exact, dùng decimal/fixed-point hoặc integer đơn vị nhỏ nhất với precision/scale phù hợp.

Nếu miền cho phép sai số:

```text
relative/absolute tolerance
rounding mode
aggregation order policy
```

phải là một phần của hợp đồng. Không dùng tolerance để che lỗi đơn vị hoặc duplicate.

### 8.2 Ví dụ thứ tự cộng

Với ba số gần triệt tiêu:

```text
a = 1e16
b = -1e16
c = 1

(a + b) + c = 1
a + (b + c) có thể mất phần c ở số thực gần đúng
```

Các engine có thể dùng cây aggregate khác nhau. Nếu cần kiểm tra total exact, hãy dùng kiểu số và thuật toán thích hợp, rồi so theo mức được cam kết.

Python ghi rõ decimal module phù hợp cho exact decimal và math.fsum giảm sai số cộng trong một số trường hợp. Xem [Python: floating-point limitations](https://docs.python.org/3/tutorial/floatingpoint.html).

### 8.3 Round ở đâu?

Quy định:

- Làm tròn từng record hay sau aggregate.
- Precision/scale output.
- Rounding mode.
- Cách xử lý phần dư trong phân bổ.
- Có giữ giá trị trước làm tròn không.

Hai lần chạy có thể khác nếu một engine làm tròn trong partial aggregate còn engine khác làm tròn cuối. Đưa phép làm tròn về một bước explicit và kiểm thử.

## 9. Manifest và biên bản tái lập

Một manifest khái niệm:

```yaml
run_id: measurement-normalization-2026-11-12-r17
input:
  source_ids:
    - scale_a.raw.measurements
    - scale_b.raw.measurements
  manifest_id: raw-snapshot-2026-11-12-01
  ranges:
    - source: scale_a
      received_at: "[2026-11-12T01:00:00Z,2026-11-12T01:10:00Z)"
    - source: scale_b
      received_at: "[2026-11-12T01:00:00Z,2026-11-12T01:10:00Z)"
  expected_record_count: 8
reference:
  product_map: product-map-v3
  unit_rules: unit-rules-v2
transform:
  code_artifact: measurement-transform-2026.11.12+abc123
  schema_bundle: measurement-schema-v4
  decimal_policy: decimal(18,6)-round-half-even-at-output
  conflict_policy: quarantine_same_identity_different_content
environment:
  engine: "<engine and version>"
  timezone: UTC
  locale: C
  timezone_rules: "<rules artifact/version if needed>"
output:
  result_key: measurement-summary-scope-2026-11-12-01
  comparison: logical-rows-by-key-and-values
```

Các giá trị tên artifact minh họa. Manifest thật phải trỏ artifact tồn tại, checksum/version phù hợp và thông tin quyền truy cập.

expected_record_count là kiểm tra bổ sung, không thay thế việc so nội dung. Nếu raw có 8 record nhưng một record bị thay bằng record khác, count vẫn đúng mà logic sai.

### 9.1 Fingerprint đầu vào và output

Có thể tính fingerprint theo canonical rows:

```text
sort key:
  source_system, measurement_id, revision
canonical row:
  typed fields, explicit null markers, normalized units
hash:
  algorithm + encoding + version
```

Ghi cả số row, key coverage, tổng, conflict count và hash. Hash chỉ là cảnh báo khác biệt; khi lệch cần drill-down để biết hàng nào khác.

Không đưa run_id, processed_at hoặc file path tạm vào fingerprint logic nếu muốn so hai lần chạy cùng nội dung.

### 9.2 Môi trường không phải một chuỗi “latest”

Ghi version thực của engine, connector, library, UDF artifact và schema. Một container tag mutable hoặc dependency range không đủ để tái lập.

Nếu có UDF gọi API, lưu phiên bản logic và response/fixture cần thiết. Nếu không thể đóng băng external state, mô tả giới hạn và dùng một oracle/reference snapshot trong kiểm thử.

### 9.3 Tái lập hay tái hiện hành vi cũ?

Hai mục tiêu:

- **Tái lập kết quả theo hợp đồng hiện tại:** chạy input/reference/logic đã chốt để đạt cùng output.
- **Tái hiện chính lần chạy cũ:** cần thêm cutoff, isolation, thứ tự/độ trễ, policy version và các quyết định lỗi lúc đó.

Nếu logic hiện tại sửa bug, output mới khác bản cũ có thể đúng. Manifest phải nói dùng mục tiêu nào và giải thích chênh lệch.

## 10. SQL và quy trình đối soát fixture

### 10.1 Bảng conflict

```sql
SELECT
    source_system,
    measurement_id,
    revision,
    COUNT(DISTINCT canonical_content_hash) AS variants
FROM normalized_measurements
WHERE input_manifest_id = 'raw-snapshot-2026-11-12-01'
GROUP BY source_system, measurement_id, revision
HAVING COUNT(DISTINCT canonical_content_hash) > 1;
```

Kỳ vọng có M4/v1 một conflict. Xác nhận chi tiết 0.75 và 0.80, không chỉ số lượng conflict.

### 10.2 Chọn current valid

Dùng chuỗi logical_variants → conflicting_revisions → eligible → ranked ở mục 5.1. Không xếp hạng trực tiếp các lần giao nhận rồi SELECT * vì metadata khác nhau giữa các bản lặp có thể trở thành một lựa chọn không xác định.

Đầu ra kiểm tra chỉ gồm các cột nghiệp vụ:
`source_system, measurement_id, revision, product_id, mass_kg`.

Với fixture, kỳ vọng ba dòng valid và một measurement conflict. Kết quả phải giống dù R4 đến trước R1 hoặc raw được chia thành các batch khác nhau. Quy tắc này kiểm tra quan hệ hữu hạn từ manifest, không giả định engine đã tự quản lý conflict qua các batch.

Nếu tính incremental, phải giữ state của nội dung/revision và conflict trong toàn scope cần xét. Một conflict chỉ xuất hiện ở batch sau có thể buộc rút lại một kết quả đã tạm công bố; không xử lý từng batch như tập độc lập rồi cộng các current rows.

### 10.3 Đối soát expected bằng full outer join

Tạo bảng expected từ fixture/hợp đồng, không từ output đang kiểm thử. Kiểm tra trước rằng key đầy đủ không null, mỗi phía có đúng grain duy nhất và mass bắt buộc không null; nếu không, phép so bên dưới chưa đủ bao phủ lỗi:

```sql
SELECT
    e.source_system AS expected_source,
    e.product_id AS expected_product,
    e.measurement_id AS expected_measurement,
    e.revision AS expected_revision,
    e.mass_kg AS expected_mass,
    a.source_system AS actual_source,
    a.product_id AS actual_product,
    a.measurement_id AS actual_measurement,
    a.revision AS actual_revision,
    a.mass_kg AS actual_mass
FROM expected_valid e
FULL OUTER JOIN actual_valid a
  ON e.source_system = a.source_system
 AND e.product_id = a.product_id
 AND e.measurement_id = a.measurement_id
 AND e.revision = a.revision
WHERE e.measurement_id IS NULL
   OR a.measurement_id IS NULL
   OR e.mass_kg <> a.mass_kg;
```

Nếu decimal/float có tolerance, dùng quy tắc so sánh explicit và đồng thời kiểm tra đơn vị. Không đổi mọi số thành text rồi so chuỗi.

### 10.4 Aggregate totals và chất lượng

```sql
SELECT product_id,
       SUM(mass_kg) AS total_mass_kg,
       COUNT(*) AS measurement_count
FROM actual_valid
GROUP BY product_id
ORDER BY product_id;
```

Kỳ vọng P100=1.7 kg/count 2; P200=2.5 kg/count 1; conflict M4 không góp. Ghi conflict count=1 và input row count=8 trong manifest/audit.

Một test chỉ so total 4.2 có thể bỏ sót M1/M2 bị đổi và M3 bù lại. So từng logical row trước rồi aggregate.

### 10.5 Chạy lại với thứ tự khác

Các bước kiểm tra:

1. Chạy A và B với cùng manifest/code/reference.
2. Chuẩn hóa output về logical rows.
3. Sort theo key canonical hoặc so multiset.
4. So conflict set, quality counts, totals và key coverage.
5. So metadata allowed-to-differ.
6. Nếu khác, phân loại: input snapshot, tie-breaker, reference, float, environment hoặc bug.

Không dùng checksum của file vật lý duy nhất làm oracle khi định dạng cho phép khác layout.

### 10.6 Ma trận kiểm tra cần thay điều kiện thực sự

| Lần thử | Giữ cố định | Thay đổi có chủ ý | Điều cần bằng nhau |
| --- | --- | --- | --- |
| Lặp cùng run specification | D/R/P/A/E của manifest | run_id, audit time | Logical rows và conflict set |
| Đổi thứ tự đọc fixture | Manifest và hợp đồng không phụ thuộc thứ tự | R4 trước R1, R8 trước R7 | M1 vẫn v2, M4 vẫn conflict |
| Đổi chia batch/partition | Input hữu hạn và trạng thái merge đủ | Số partition/batch boundaries | Tập output theo hợp đồng |
| Đổi session timezone | Parse/zone nghiệp vụ tường minh | Session zone | Instant và ngày nghiệp vụ đã định |
| Reference release mới | Input và code | v3 sang v4 | Khác biệt phải khớp oracle của release mới |
| Replay vào đích đã có | Cùng result key/generation | Lần thực thi mới | Không tạo tác động nghiệp vụ thêm |
| Dựng đích mới | Cùng manifest và quy tắc | Output namespace mới | Bảng logic mới khớp oracle |
| Khôi phục sau lỗi ghi | Giao thức sink và input | Điểm dừng/retry | Không mất hoặc nhân kết quả |

Các thử đổi partition/arrival order chỉ hợp lệ khi hợp đồng không phụ thuộc chúng. Với event-time streaming có watermark, thay timeline có thể thay quyết định nhận dữ liệu muộn. Khi đó phải giữ hoặc mô tả timeline/watermark như một phần phạm vi tái hiện; một batch đầy đủ không tự là oracle cho hành vi online.

Một ca kiểm tra cần chứng minh biến đổi điều kiện đã xảy ra. Nếu harness dự định shuffle input nhưng thực tế luôn đọc cùng thứ tự, kết quả hai lần giống nhau chưa kiểm tra được tính bất biến theo thứ tự.

### 10.7 Kiểm tra chất lượng của chính bộ kiểm tra

Có thể thử các biến thể cố ý sai trong môi trường fixture:

- Đổi M1/v2 thành 1.3 kg: so từng row phải phát hiện, không chỉ count.
- Chuyển 0.1 kg từ M1 sang M3: tổng toàn tập vẫn có thể giữ nguyên, kiểm tra theo key/product phải phát hiện.
- Cho M4 chọn bản đến sau: conflict set và valid row count phải phát hiện.
- Đổi reference release mà không đổi manifest: kiểm tra artifact/fingerprint phải phát hiện.
- Replay bằng INSERT thêm dòng: kiểm tra grain và idempotency phải phát hiện.
- Trộn run_id vào row fingerprint: kiểm tra phân loại metadata phải giải thích được false difference.

Đây là các negative control cho bộ kiểm tra, không phải sửa dữ liệu phục vụ. Giữ chúng trong ca riêng, có expected failure và không trộn với oracle chính.

### 10.8 Đọc kết luận đúng mức

Nếu hai lần chạy cho cùng output, có thể nói chúng khớp trong phạm vi manifest, cấu hình và các điều kiện đã thử. Không suy rằng mọi input hoặc mọi phiên bản engine đều đã được chứng minh xác định.

Nếu output khác, trước tiên kiểm tra manifest có thật sự giống không. Khác input/reference/cutoff là thay bài toán. Khi mọi đầu vào được chốt vẫn giống, phân tích phép chọn tie, state, precision, thứ tự và tác động bên ngoài.

Một kết quả ổn định nhưng sai oracle là lỗi logic xác định. Một kết quả khác byte nhưng cùng multiset typed rows có thể đạt hợp đồng quan hệ. Một kết quả khác run_id nhưng cùng nghiệp vụ có thể đạt hợp đồng có audit tách riêng. Các kết luận cần nêu đúng lớp đã so sánh.

## 11. Vận hành và thay đổi

### 11.1 Thay mã nhưng giữ output cũ

Một run mới dùng code version khác phải có run_id/generation khác. Không ghi đè manifest cũ. Nếu output mới được phục vụ, lưu quan hệ replaces/reason.

Một artifact “latest” không đủ để tra mã đã dùng cho output cũ. Kho artifact cần retention phù hợp với thời gian giải thích/replay.

### 11.2 Thay reference

Mapping v4 có thể đổi product của một code. Cần tính lại scope bị ảnh hưởng và ghi reference version. Không coi kết quả mới khác kết quả cũ là nondeterminism nếu input/reference đã cố ý đổi.

Nếu muốn chứng minh code vẫn deterministic trên reference v3, chạy lại v3; nếu muốn output nghiệp vụ mới, chạy v4 vào generation mới.

### 11.3 Thay engine/kiểu số

Nâng engine hoặc đổi decimal/floating-point có thể làm layout hoặc phần lẻ khác. Xác định mức bảo đảm:

- Cùng logical result trong tolerance.
- Cùng decimal exact.
- Cùng byte artifact.

Chạy regression fixture và đối soát trước khi chuyển output. Không gắn nhãn “nondeterministic” cho một thay đổi có chủ ý mà manifest chưa cập nhật.

### 11.4 Tách audit khỏi dữ liệu được tái lập

Audit run, processed_at, worker và retry có thể khác. Lưu chúng ở bảng metadata, không để chúng làm fingerprint logic khác nếu không thuộc kết quả.

Ngược lại, quality_status, conflict reason và input frontier là một phần giải thích kết quả. Không loại chúng khỏi đối soát chỉ vì chúng là “metadata”.

## 12. Bài tập

Làm bài trước khi xem hướng dẫn đáp án.

### Bài 1 — Phân loại thuộc tính

Phân loại từng đặc tính vào deterministic, reproducible, idempotent hoặc có thể thuộc nhiều nhóm:

a. Cùng input snapshot và code cho cùng set logical rows, thứ tự file khác.

b. Chạy sink lần hai không làm tăng tổng trong bảng đích.

c. Có thể tải lại mapping release mà run cũ đã dùng.

d. Hàm chọn bản ghi không có tie-breaker.

e. Query dùng current_timestamp nhưng cả lời gọi trong một query có cùng giá trị.

### Bài 2 — Tính oracle fixture

Dùng R1–R8.

a. Bản lặp nào không tạo logical row mới?

b. M1 chọn revision nào và mass bao nhiêu?

c. M4 được xử lý thế nào?

d. Tổng P100/P200 và conflict count là bao nhiêu?

e. Nếu chạy Batch B theo thứ tự khác, các trường nào phải giống và trường nào có thể khác?

### Bài 3 — Tìm nguồn nondeterminism

Một query minh họa ở engine hỗ trợ QUALIFY:

```sql
SELECT *
FROM events
QUALIFY ROW_NUMBER() OVER (
  PARTITION BY entity_id
  ORDER BY updated_at DESC
) = 1;
```

Hai hàng cùng updated_at có payload khác nhau.

a. Vì sao kết quả chưa xác định theo hợp đồng?

b. Thêm ORDER BY event_id có luôn làm kết quả đúng nghiệp vụ không?

c. Nếu hai payload cùng version là conflict, thiết kế nào phù hợp?

### Bài 4 — Tái lập với reference mutable

Run cũ dùng product-map-v3 nhưng manifest chỉ ghi `current_mapping`. Bây giờ bảng đã là v4.

a. Có thể khẳng định rerun sẽ tái lập không?

b. Cần artifact nào để khôi phục?

c. Nếu v4 cố ý sửa mapping, làm sao phân biệt thay đổi hợp lệ với nondeterminism?

### Bài 5 — Số thực và so sánh

a. Vì sao đổi thứ tự cộng có thể làm total float khác?

b. Khi nào dùng decimal/integer?

c. Nếu dùng tolerance, cần ghi những quy tắc nào?

d. Vì sao tolerance không che được sai đơn vị ×1000?

### Bài 6 — Output có danh sách

Một model dùng collect_list để tạo danh sách measurement_id theo product.

a. Vì sao hai lần chạy có thể tạo thứ tự list khác?

b. Khi nào khác thứ tự là lỗi?

c. Đề xuất cách tạo list xác định hoặc so sánh như multiset.

### Bài 7 — Đánh giá kế hoạch tái lập

Nhóm đề xuất:

```text
- Ghi run_id vào mọi row rồi hash toàn row để so hai run.
- Dùng current_timestamp cho eligible cutoff.
- Dùng current_mapping, không cần ghi version.
- So CSV theo thứ tự file.
- Nếu tổng bằng nhau thì coi là tái lập.
- Chạy lại sink bằng INSERT để kiểm tra idempotency.
```

Nêu lỗi và thay thế bằng manifest/oracle/quy tắc ghi phù hợp.

## 13. Hướng dẫn đáp án

### Bài 1

a. Deterministic ở mức logical rows nếu nội dung và tập dòng giống, dù thứ tự file khác. Có thể tái lập nếu input/code/reference còn được tìm lại.

b. Idempotent của tác động ghi nếu cùng result key/generation và giao thức sink bảo đảm. Không tự chứng minh hàm tính deterministic.

c. Reproducible: có artifact input/reference cần thiết cho run cũ.

d. Nondeterministic hoặc hợp đồng thiếu tie-breaker. Cần quy tắc đầy đủ hoặc conflict.

e. current_timestamp ổn định trong một query theo tài liệu Spark, nhưng các lần chạy khác nhau có giá trị khác; không tái lập nếu cutoff không được chốt. Một thuộc tính có thể là deterministic trong phạm vi query nhưng không reproducible giữa các run.

### Bài 2

a. R3 lặp M1/v1; R6 lặp M2/v1. Chúng không tạo logical row mới.

b. M1/v2, 1.2 kg.

c. M4/v1 có hai payload mass 0.75 và 0.80, nên conflict; không chọn bản đến sau.

d. P100=1.7 kg, P200=2.5 kg, tổng valid=4.2 kg, conflict count=1.

e. Logical valid rows, conflict set, quality counts và totals phải giống. Thứ tự trace, batch order, run_id, processed_at và file layout có thể khác.

### Bài 3

a. ORDER BY chỉ updated_at không phân xử hai hàng hòa; kế hoạch/scan/shuffle có thể chọn khác.

b. Event_id chỉ làm kết quả ổn định theo ID, chưa chắc là quy tắc chọn nghiệp vụ. Nếu event_id không có ý nghĩa thứ tự, chọn ID lớn hơn là quyết định tùy ý.

c. Phát hiện conflict cùng identity/version, ghi bằng chứng và không tự chọn; hoặc dùng version/sequence thật sự có hợp đồng để phân xử nếu nguồn cung cấp.

### Bài 4

a. Không. current_mapping có thể trỏ v4, khác reference run cũ.

b. Product-map-v3 immutable artifact hoặc snapshot/checksum và mapping scope; cùng code/schema/input manifest.

c. Chạy lại v3 phải giống logic cũ; chạy v4 vào generation mới có thể khác có chủ ý. Manifest/reference version và reason thay đổi giúp phân biệt.

### Bài 5

a. Binary float gần đúng và cây aggregate/thứ tự cộng khác nhau làm roundoff khác.

b. Dùng decimal/integer cho exact decimal/tiền/khối lượng cần quy tắc chính xác; float khi sai số chấp nhận được và được định nghĩa.

c. Absolute/relative tolerance, rounding mode/precision, quy tắc aggregate và cách báo khác biệt.

d. Sai đơn vị là sai nghĩa lớn, không phải sai số nhỏ quanh đáp án. Tolerance không nên biến 1000 thành 1.

### Bài 6

a. collect_list giữ duplicate nhưng thứ tự phụ thuộc thứ tự hàng và có thể không xác định sau shuffle.

b. Lỗi nếu danh sách là timeline/priority/order có ý nghĩa. Nếu chỉ là tập thành viên không thứ tự, khác thứ tự không phải lỗi.

c. Sort list theo khóa đầy đủ sau collect hoặc dùng aggregate có order; nếu không cần order, so multiset counts/values, không so chuỗi serialized tùy ý.

### Bài 7

- Hash run_id/processed_at làm hai kết quả logic khác dù nghiệp vụ giống; tách audit khỏi fingerprint.
- current_timestamp thay đổi cutoff qua run; truyền cutoff cố định vào manifest.
- current_mapping mutable; ghim release/snapshot version.
- CSV file order không được bảo đảm; sort canonical theo key hoặc so logical relation.
- Tổng bằng nhau có thể che hàng đổi/bù trừ/conflict.
- INSERT lần hai có thể cộng trùng; dùng upsert/replace scope/result key/generation và kiểm tra sink ledger.

Kế hoạch thay thế gồm input/reference/code/environment manifest, oracle độc lập, canonical logical comparison, tie-breaker/conflict policy, explicit numeric/time policy, và giao thức công bố idempotent.
