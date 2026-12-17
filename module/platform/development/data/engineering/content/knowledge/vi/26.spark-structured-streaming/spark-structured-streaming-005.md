# Thiết kế stream static join và stream stream join

## 1. Hai cách join giải quyết hai vấn đề khác nhau

Một stream có thể cần tra thông tin từ một bảng tham chiếu. Nó cũng có thể cần đối chiếu với một luồng sự kiện khác chưa tới đầy đủ.

| Bài toán | Ví dụ | Điểm phải thiết kế |
|---|---|---|
| Stream-static join | Lệnh in gắn vị trí máy từ một snapshot danh mục | Phiên bản tham chiếu, khóa và cách refresh |
| Stream-stream join | Lệnh in khớp thông báo hoàn tất từ một nguồn khác | Khóa, khoảng event time, watermark, state và dữ liệu đến muộn |

Stream-static không tự là temporal lookup “đúng phiên bản tại event time”. Stream-stream không tự là một bảng current-state cập nhật theo key.

Bài dùng hệ thống điều phối in tài liệu. Mỗi lệnh in có job_id, printer_id, command_time và pages; thông báo hoàn tất có completion_id, job_id và completed_time.

Fixture và số đo là dữ liệu học tập. Code lab dùng file local và snapshot nhỏ trong PySpark classic Spark 3.5.7; chưa được chạy trên cluster thật khi soạn bài. Phạm vi hỗ trợ của join, output mode và state phải được xác nhận lại nếu runtime/connector khác.

## 2. Chốt hợp đồng trước khi viết join

### 2.1. Grain của hai nhánh quyết định số dòng output

Đối với lệnh in:

```text
Một job_id = một lệnh in được hệ thống chấp nhận.
Một completion_id = một thông báo hoàn tất được ghi nhận.
```

Một job có thể có nhiều thông báo do retry hoặc nhiều giai đoạn nghiệp vụ. Cần xác định đó là duplicate, kết quả hợp lệ nhiều lần hay bản ghi sửa.

Một equi-join theo job_id tạo mọi cặp thỏa điều kiện. Nếu có hai lệnh cùng key và ba thông báo phù hợp, có thể tạo sáu cặp. Engine không tự chọn bản ghi mới nhất hoặc match đầu tiên theo nghiệp vụ.

Với bảng static, printer_id phải duy nhất nếu hợp đồng cần một dòng bổ sung cho mỗi lệnh. Với bảng lịch sử, tính duy nhất có thể là `(printer_id, khoảng hiệu lực)` và query cần điều kiện thời gian phù hợp.

### 2.2. Chọn inner, outer hay semi theo kết quả cần

| Nhu cầu | Ý nghĩa join |
|---|---|
| Chỉ lấy lệnh có kết quả khớp và cần cột kết quả | Inner |
| Giữ lệnh kể cả chưa tìm được kết quả trong phạm vi quy định | Left outer |
| Chỉ cần biết lệnh có ít nhất một match | Left semi nếu được hỗ trợ trong tổ hợp đó |
| Tìm mọi unmatched ngay lập tức | Cần xem nguồn đã đầy đủ chưa; stream-stream chưa thể kết luận chỉ từ batch hiện tại |

Inner phát các cặp khớp. Left outer bổ sung null nhánh phải cho dòng trái không khớp theo điều kiện; trong streaming, thời điểm có thể kết luận không khớp là phần quan trọng của thiết kế. [Ngữ nghĩa JOIN](https://spark.apache.org/docs/3.5.7/sql-ref-syntax-qry-select-join.html).

Không đổi outer thành inner để state nhỏ hơn nếu nghiệp vụ cần theo dõi lệnh chưa hoàn tất. Không dùng semi nếu consumer cần completion_id hoặc mọi cặp hoàn tất.

### 2.3. Khóa, null và timestamp

Theo phép `=`, null không khớp null. `<=>` có semantics null-safe khác và chỉ nên dùng khi hợp đồng thật sự muốn ghép các khóa null. [Null trong điều kiện so sánh](https://spark.apache.org/docs/3.5.7/sql-ref-null-semantics.html#comparison-operators).

Trong bài:

- job_id, printer_id của lệnh và job_id của completion hợp lệ đều không null.
- Thời gian được parse thành TimestampType, session timezone UTC.
- Null/malformed được xử lý theo policy chất lượng riêng trước join.
- Không dùng processing time hoặc thời gian file được phát thay event time.
- pages là số nguyên trang, không phải byte size của payload.

Đổi kiểu/cast hoặc đơn vị thời gian sai có thể làm query hợp lệ cú pháp nhưng sai match. Kiểm tra các biên chính xác trước khi tuning.

### 2.4. Output phải nêu cả row identity và trạng thái

Nếu cần mọi cặp match, một identity tự nhiên có thể là `(job_id, completion_id)`. Nếu cần một trạng thái trên mỗi job, query cần quy tắc giảm nhiều kết quả hoặc một mô hình state/upsert khác.

Một row outer có completion_id null có nghĩa “không có match hợp lệ trong phạm vi đã kết luận”, không nhất thiết “máy không bao giờ hoàn tất”. Có thể có completion ngoài khoảng thời gian hoặc tới sau chính sách late-data được chấp nhận.

Ghi những giới hạn này vào contract để consumer không biến null thành một kết luận mạnh hơn bằng chứng.

## 3. Stream-static join: enrich bằng relation đã xác định

### 3.1. Không cần state join giữa các batch như hai stream

Ví dụ:

```python
enriched = (
    commands.alias("c")
    .join(
        printers_snapshot.alias("p"),
        F.col("c.printer_id") == F.col("p.printer_id"),
        "left",
    )
)
```

Danh mục là một DataFrame static, đọc bằng `spark.read` hoặc được tạo từ dữ liệu hữu hạn. Lệnh dùng `readStream`.

Ở một tổ hợp được hỗ trợ, engine join rows của stream với relation static; nó không phải giữ hai input streams chưa hoàn tất để chờ nhau. Không có state store của **stream-stream join** chỉ để thực hiện lookup này.

Tuy vậy, phần đọc bảng static, broadcast/shuffle, cache và các toán tử stateful khác trong query vẫn có chi phí. “Không stateful theo join này” không đồng nghĩa “không dùng memory/disk”.

### 3.2. Quy tắc phiên bản static là trách nhiệm thiết kế

Một biến `printers_snapshot` không tự nói rõ:

- Snapshot nào được đọc.
- Có được pin theo version/as-of không.
- Restart có đọc cùng version không.
- Cache hoặc connector có refresh khi bảng đổi không.
- Retry có gặp một nội dung tham chiếu khác không.

Cách dễ đối soát là chọn snapshot bất biến, ghi dimension_version cùng metadata/output phù hợp. Lab của bài dùng snapshot v7 trong memory để không phụ thuộc thay đổi ngoài.

Không sửa file tham chiếu đang được query đọc rồi giả định mọi micro-batch chuyển sang dữ liệu mới một cách atomic. Hành vi refresh/re-read còn phụ thuộc connector, plan/cache và runtime.

### 3.3. “Hiện tại” và “tại event time” là hai yêu cầu

Giả sử máy P1 chuyển từ phòng A sang C lúc 10:10:

| printer_id | room | valid_from | valid_to |
|---|---|---|---|
| P1 | A | Trước 10:10 | 10:10, không gồm |
| P1 | C | 10:10, gồm | Về sau |

Yêu cầu event-time lookup dùng:

```text
printer_id bằng nhau
AND command_time >= valid_from
AND command_time < valid_to
```

hoặc xử lý valid_to null theo quy tắc đã định.

Một current snapshot chỉ giữ P1→C sẽ gắn C cho cả lệnh 10:00 và 10:12. Đó có thể đúng yêu cầu “phân loại theo tổ chức hiện tại”, nhưng sai yêu cầu “vị trí lúc lệnh được tạo”.

Khoảng hiệu lực phải không chồng và đủ coverage nếu cần một match. Hai bản SCD chồng thời gian có thể nhân dòng ngay cả khi query đã thêm predicate event-time.

### 3.4. Refresh theo batch cần version policy

Nếu nghiệp vụ cần dimension cập nhật, có thể đánh giá một thiết kế trong foreachBatch: nhận một batch hữu hạn, chọn một version static rõ ràng rồi batch join/write.

Đó là thiết kế khác với hai stream join. Nó cần:

```text
batch_id/generation
→ dimension version được chọn
→ logic join
→ sink commit/idempotency
```

Retry cùng batch không nên tùy ý lấy “latest” khác rồi ghi đè kết quả bằng một interpretation mới ngoài hợp đồng.

Không đơn giản mở database lookup cho mỗi row. Cần kiểm soát consistency, load, retry và khả năng snapshot của nguồn tham chiếu.

### 3.5. Chọn physical strategy riêng với ngữ nghĩa streaming

Với static relation nhỏ/hẹp, broadcast có thể phù hợp. Với static relation lớn, planner có thể cần chiến lược phân bố khác.

Không ép broadcast vì phía đó được gọi là static: static chỉ nói bounded/reference relation, không bảo đảm nhỏ.

Projection/filter đúng phạm vi, statistics, executor headroom và concurrency vẫn quan trọng. Một broadcast hint không biến stream-stream join thành stream-static join hoặc xóa state của hai luồng.

## 4. Stream-stream join: chờ dữ liệu tương lai bằng state

### 4.1. Vì sao phải giữ input cũ?

Một completion có thể tới trước command tương ứng theo processing order. Nếu chỉ join hai micro-batch hiện tại, cặp đó bị bỏ lỡ.

Engine cần giữ các rows đã nhận để đối chiếu với rows tương lai ở nhánh kia:

```text
commands mới ─→ state commands ─┐
                               ├→ các cặp thỏa key + time condition
completions mới → state results ┘
```

Đường thực thi symmetric hash join của Spark giữ các rows theo equi-key ở hai phía và phát các cặp đáp ứng điều kiện. [Triển khai stream-stream join Spark 3.5.7](https://github.com/apache/spark/blob/v3.5.7/sql/core/src/main/scala/org/apache/spark/sql/execution/streaming/StreamingSymmetricHashJoinExec.scala).

State này khác cache/persist của một DataFrame batch. Tắt cache không xóa nhu cầu state; thêm cache không cung cấp late-event matching.

### 4.2. Chỉ join key có thể giữ state không giới hạn

```python
commands.join(completions, "job_id")
```

Nếu job_id có thể xuất hiện ở tương lai bất kỳ và không có thông tin thời gian để loại trừ match, query phải giữ dữ liệu cũ rất lâu.

Một inner join có thể được chấp nhận nhưng vẫn có state tăng không giới hạn. “Query start thành công” không chứng minh vận hành lâu dài đủ tài nguyên.

Để có giới hạn khả dụng, cần business time horizon và late-data assumptions. Không tự thêm khoảng mười phút chỉ vì nó làm state vừa máy.

### 4.3. Điều kiện time range phải diễn đạt match nghiệp vụ

Hợp đồng fixture:

```text
completion.job_id = command.job_id
AND completed_time >= command_time
AND completed_time <= command_time + 10 phút
```

Biên trên **gồm** đúng mười phút. Completion trước command hoặc sau mười phút không match, dù job_id giống.

Khoảng mười phút là phạm vi nghiệp vụ “hoàn tất đúng hạn” của tình huống học tập. Nếu yêu cầu là nhận mọi completion dù trễ nhiều giờ, query trên đã đổi ý nghĩa và cần serving/reconciliation khác.

Không thay time range bằng “cùng cửa sổ mười phút” mà không kiểm tra semantics. Command 10:09 và completion 10:11 cách hai phút nhưng nằm ở hai tumbling windows khác nhau.

### 4.4. Watermark và time range làm hai việc khác nhau

- Time range xác định cặp nào được xem là match.
- Watermark cung cấp tiến độ event time và mức trễ chấp nhận để engine có thể bỏ dữ liệu/state cũ theo operator.

Có watermark trên hai input nhưng chỉ key equality không tự cho đủ điều kiện cleanup mọi state. Có khoảng thời gian mà không có watermark tiến triển cũng chưa bảo đảm state được dọn.

Đặt watermark trên timestamp được dùng trong condition, trước join, và giữ timestamp/metadata qua các projection phù hợp. Kiểm tra plan thực và state metrics.

### 4.5. Code shape có alias và output rõ

Schematic, giả định commands/completions đã được định nghĩa đúng schema:

```python
c = commands.withWatermark("command_time", "10 minutes").alias("c")
r = completions.withWatermark(
    "completed_time", "15 minutes"
).alias("r")

condition = F.expr("""
    c.job_id = r.job_id
    AND r.completed_time >= c.command_time
    AND r.completed_time <= c.command_time + INTERVAL 10 MINUTES
""")

pairs = (
    c.join(r, condition, "inner")
     .select(
         F.col("c.job_id").alias("job_id"),
         F.col("c.printer_id").alias("printer_id"),
         F.col("c.command_time").alias("command_time"),
         F.col("r.completion_id").alias("completion_id"),
         F.col("r.completed_time").alias("completed_time"),
     )
)
```

Đây chưa phải chương trình nguồn→sink hoàn chỉnh; lab phần 10 cung cấp toàn input, writer và lifecycle. Không đọc expression ID hoặc alias để suy business version mà chưa khai báo.


## 5. Watermark, cleanup và kết luận chưa có match

### 5.1. Watermark không phải đồng hồ tường trừ một khoảng

Một watermark theo input được hình thành từ tiến độ event time đã quan sát và delayThreshold. Timestamp mới nhất trừ delay là cách suy luận tiến độ, nhưng actual watermark dùng trong execution còn có phối hợp partition/batch/operator.

API không bảo đảm mọi record trễ hơn threshold sẽ bị loại; dữ liệu ngoài mức được bảo vệ có thể còn được xử lý. [API withWatermark](https://spark.apache.org/docs/3.5.7/api/python/reference/pyspark.sql/api/pyspark.sql.DataFrame.withWatermark.html).

Vì vậy:

- Đợi đủ 15 phút wall time không tự làm watermark tăng 15 phút.
- Một nguồn đứng yên có thể làm tiến độ event time đứng yên.
- Timestamp sai quá xa tương lai có thể làm tiến độ và late-data behavior thay đổi.
- Watermark không tự sửa event time bị lỗi.
- Tăng delay giữ cơ hội nhận muộn hơn nhưng có thể tăng state/độ trễ outer output.

Đo phân bố trễ nguồn, downtime, backlog và clock quality để chọn delay. Không chọn theo một con số “phổ biến”.

### 5.2. Nhiều input dùng một chính sách tiến độ chung

Ở Spark 3.5.7, policy nhiều watermark mặc định là min. Tiến độ chung đi theo phía chậm hơn; max là policy chủ động hơn, có thể khiến dữ liệu phía chậm mất cơ hội được xử lý.

Ví dụ tại một thời điểm quan sát, đơn vị đều là UTC:

| Input | Max event time đã quan sát | Delay | Candidate watermark |
|---|---|---|---|
| Commands | 11:00 | 10 phút | 10:50 |
| Completions | 10:50 | 15 phút | 10:35 |

Theo min, tiến độ chung candidate là 10:35, không phải 10:50. Trong execution thực, kiểm tra watermark đã được dùng ở batch/operator, không chỉ bảng tính candidate này. [Policy watermark trong mã Spark 3.5.7](https://github.com/apache/spark/blob/v3.5.7/sql/core/src/main/scala/org/apache/spark/sql/execution/streaming/WatermarkTracker.scala).

Không chuyển min sang max chỉ để state giảm mà không xem late-data completeness. Đây là đổi trade-off dữ liệu, cần kế hoạch query/checkpoint tương thích và kiểm chứng.

### 5.3. Suy luận state từ khoảng thời gian

Với điều kiện:

```text
tR >= tL
tR <= tL + 10 phút
```

một command tại tL chỉ cần tìm completion trong `[tL, tL+10 phút]`.

Nếu tiến độ effective cho cleanup đã vượt rõ tL+10 phút, engine có cơ sở loại command state theo predicate được suy ra. Nếu chưa match, left outer có thể phát null tại bước cleanup phù hợp.

Một completion tại tR chỉ có thể match command trong `[tR-10 phút, tR]`. Khi tiến độ effective đã vượt rõ tR, completion đó cũng không còn cần cho command mới được chấp nhận trong mô hình này.

Đây là suy luận khái niệm dùng khoảng cách an toàn khỏi biên. Predicate chính xác, tính bao hàm ở biên, batch sử dụng watermark và version cần đọc qua plan/runtime; đừng xóa state thủ công dựa trên công thức trong tài liệu.

Ví dụ effective watermark dùng cho cleanup là 10:35:

- Command 10:10 có upper match time 10:20: đã vượt xa, có thể đủ điều kiện cleanup nếu plan/operator tương ứng.
- Command 10:30 có upper match time 10:40: chưa thể kết luận hết cơ hội.
- Completion 10:25 có latest eligible command time 10:25: đã vượt xa trong mô hình.
- Command lúc 10:35 không được suy từ ví dụ này thành “chắc chắn bị loại đúng tại equality”.

Không tính một TTL đơn giản từ processing_time(command) rồi thay cơ chế event-time cleanup.

### 5.4. Left outer không phát null ngay khi batch chưa có match

Một command tới ở batch A, completion tới ở batch B sau đó. Nếu phát null ngay ở A rồi phát match ở B trong Append mode, consumer nhận một kết luận unmatched tạm và một kết quả match mà không có retraction protocol.

Vì vậy outer stream-stream cần watermark/time condition phù hợp để biết khi nào không còn chờ match hợp lệ theo contract.

Thời điểm phát null phụ thuộc:

```text
match upper bound
+ mức chấp nhận dữ liệu muộn
+ tiến độ cả hai input theo policy
+ batch sử dụng watermark cho cleanup/output
+ thời gian xử lý/commit
```

Không cộng các thành phần như timer cố định để hứa chính xác wall SLA. Nguồn idle hoặc watermark chưa tiến có thể làm null output bị trì hoãn.

Một no-data batch có thể áp dụng watermark đã tiến theo cơ chế engine, nhưng không tự tạo event time mới. AvailableNow kết thúc cũng không đẩy watermark tới vô cực để “flush” mọi unmatched còn lại.

### 5.5. Row không match do điều kiện khác row bị loại vì quá muộn

Ba trường hợp cần tách:

| Trường hợp | Ví dụ | Cách diễn giải |
|---|---|---|
| Match đúng key/time và được chấp nhận | Completion trong 10 phút | Có thể tạo pair |
| Key đúng nhưng ngoài time range | Completion sau 11 phút | Không match ngay cả khi đến rất đúng processing order |
| Event tới ngoài mức late-data được bảo vệ | Timestamp cũ, input mới tới sau tiến độ xa | Có thể không được xử lý theo policy/operator |

Một completion ngoài khoảng không phải tự động là late event theo watermark. Nó có thể vừa tới nguồn nhưng business interval không thỏa.

Một event trong time range nhưng tới quá muộn có thể mất cơ hội match sau cleanup. Outer null thể hiện hợp đồng có giới hạn đó, không phải chân lý “không có completion trong toàn lịch sử”.

Nếu cần sửa kết quả sau thời gian dài, thiết kế reconciliation/correction stream hoặc batch đối soát với sink hỗ trợ version/upsert. Không hứa Append join tự thu hồi null row đã phát.

## 6. Hỗ trợ join theo tổ hợp input

Bảng dưới ghim vào **Spark 3.5.7** cho các query có điều kiện hợp lệ. Output stream-stream join của bài dùng Append.

| Nhánh trái | Nhánh phải | Những lựa chọn chính |
|---|---|---|
| Stream | Static | Inner, left outer, left semi |
| Static | Stream | Inner, right outer |
| Stream | Stream | Inner; outer/semi có điều kiện watermark/time phù hợp |
| Stream-static full outer | — | Không được hỗ trợ trong phạm vi bảng này |

Với stream-stream left outer, watermark phía phải cùng time condition là phần tối thiểu quan trọng để kết luận unmatched bên trái; watermark hai phía giúp thiết kế cleanup cho cả hai state. Right outer đối xứng. Bài chủ động đặt watermark hai phía.

Không áp batch left anti/cross/range-only tùy ý vào query hai stream. Stream-stream cần equi-key được hỗ trợ; phần range là điều kiện bổ sung. Query không có equi-key hoặc stateful chain phức tạp cần kiểm tra analysis/support riêng.

Các giới hạn được kiểm tra tại analysis và operator của phiên bản. [Kiểm tra tổ hợp streaming operations](https://github.com/apache/spark/blob/v3.5.7/sql/catalyst/src/main/scala/org/apache/spark/sql/catalyst/analysis/UnsupportedOperationChecker.scala), [ma trận join streaming](https://spark.apache.org/docs/3.5.7/structured-streaming-programming-guide.html#support-matrix-for-joins-in-streaming-queries).

Query join có thể kéo theo toán tử khác với yêu cầu riêng. Thêm aggregate/dedup trước/sau không tự được hỗ trợ chỉ vì từng toán tử chạy riêng được. Không tắt kiểm tra correctness để làm plan start.

## 7. Fixture sáu lệnh in và bảy thông báo hoàn tất

### 7.1. Snapshot static v7

Danh mục bất biến, mỗi printer_id xuất hiện đúng một lần:

| printer_id | site |
|---|---|
| P1 | north |
| P2 | south |
| P3 | west |

Snapshot version là v7. P9 chưa có trong danh mục. Site không null ở các row hợp lệ; nhãn __unknown__ được dành riêng cho unmatched.

### 7.2. Commands

Cùng ngày `2026-05-12`, timezone UTC:

| job_id | printer_id | command_time | pages |
|---|---|---|---:|
| J101 | P1 | 10:00 | 4 |
| J102 | P2 | 10:04 | 7 |
| J103 | P9 | 10:08 | 3 |
| J104 | P1 | 10:12 | 2 |
| J105 | P3 | 10:15 | 5 |
| J106 | P2 | 10:18 | 6 |

Tổng sáu jobs và `4+7+3+2+5+6=27` trang.

### 7.3. Completions

| completion_id | job_id | completed_time | Ghi chú |
|---|---|---|---|
| R1 | J101 | 10:03 | Trong khoảng |
| R2 | J102 | 10:14 | Đúng biên +10 phút |
| R3 | J103 | 10:19 | +11 phút |
| R4 | J104 | 10:11 | Trước command một phút |
| R5 | J105 | 10:20 | Match thứ nhất |
| R6 | J105 | 10:24 | Match thứ hai |
| R7 | J999 | 10:25 | Không có command tương ứng |

Fixture coi R5/R6 là **hai thông báo hợp lệ khác nhau**, không tự deduplicate chúng. Nếu nghiệp vụ chỉ chấp nhận một completion, đó là yêu cầu khác cần quy tắc chọn/chuẩn hóa riêng.

Mọi row trong fixture được chấp nhận trong late-data budget khi phân tích. Thứ tự đến có thể khác event time; không row nào bị loại bởi watermark trong phép đối chiếu cặp bên dưới.

### 7.4. Stream-static left enrich

Commands LEFT JOIN snapshot v7 theo printer_id:

| job_id | site | pages | dimension_version |
|---|---|---:|---|
| J101 | north | 4 | v7 |
| J102 | south | 7 | v7 |
| J103 | __unknown__ | 3 | v7 |
| J104 | north | 2 | v7 |
| J105 | west | 5 | v7 |
| J106 | south | 6 | v7 |

Output vẫn sáu rows/27 trang. Theo site:

```text
north: 2 jobs, 6 trang
south: 2 jobs, 13 trang
west:  1 job, 5 trang
unknown: 1 job, 3 trang
```

Inner enrich sẽ bỏ J103, thành năm jobs/24 trang. Điều đó chỉ đúng nếu hợp đồng cho phép bỏ máy chưa có danh mục.

Một row static P2 trùng thêm sẽ nhân J102/J106 trong cả batch lẫn stream-static join. Không phải “stream replay” chỉ vì output count tăng.

### 7.5. Stream-stream inner theo key và khoảng mười phút

Các cặp match:

| job_id | completion_id | command_time | completed_time | pages |
|---|---|---|---|---:|
| J101 | R1 | 10:00 | 10:03 | 4 |
| J102 | R2 | 10:04 | 10:14 | 7 |
| J105 | R5 | 10:15 | 10:20 | 5 |
| J105 | R6 | 10:15 | 10:24 | 5 |

Có bốn pairs nhưng chỉ ba job_id phân biệt.

Tổng pages trên **pair rows** là `4+7+5+5=21`. Tổng pages của các **jobs có ít nhất một match**, mỗi job đếm một lần, là `4+7+5=16`.

Không đặt tên cả hai là “số trang hoàn tất” mà không nêu grain. Query join phát pair rows, không tự tính unique-job measure.

R3 không match vì +11 phút; R4 không match vì trước command; R7 không có job. Các trường hợp này không được sửa bằng tăng late watermark delay nếu time condition vẫn như cũ.

### 7.6. Stream-stream left outer sau khi đủ điều kiện kết luận

Sau khi watermark/cleanup thực sự đã đủ để finalize các lệnh không match, output logic gồm bốn pairs trên và:

```text
J103 → completion_id null
J104 → completion_id null
J106 → completion_id null
```

Tổng bảy output rows: ba jobs matched tạo bốn pairs, ba jobs unmatched tạo ba rows null.

Pages trên output rows là `21+3+2+6=32`, lớn hơn 27 trang commands vì J105 có hai pairs. Left outer giữ tất cả dòng trái **và mọi match**, không hứa số output bằng số dòng trái khi một key có nhiều match.

Tài liệu không gán null rows này vào một batch ID cụ thể chỉ từ bảng event-time. Thời điểm thật còn phụ thuộc arrival, watermark được dùng, state cleanup và batch execution.

### 7.7. Left semi nếu chỉ cần existence

Nếu yêu cầu chỉ lấy các command có ít nhất một completion trong khoảng, left semi theo tổ hợp được hỗ trợ phát J101,J102,J105, mỗi dòng command một lần.

Pages là 16, không cần lấy completion_id. Nếu command input đã có hai dòng trùng nghiệp vụ, semi không tự biến thành DISTINCT commands; xử lý uniqueness vẫn là việc riêng.

Semi không phục vụ output mọi completion hoặc chọn completion cuối. Chọn theo contract trước khi tối ưu.

## 8. Quy mô state và output cần được dự trù

### 8.1. Ước lượng state theo thời gian giữ, không chỉ số key

Mô hình dự trù độc lập:

```text
commands:    200 rows/giây, thời gian giữ giả định 30 phút
completions: 180 rows/giây, thời gian giữ giả định 20 phút
bytes dự trù mỗi row state: 256 bytes
phân bố đều, chưa tính overhead/index/versions
```

Số rows:

```text
commands    = 200 × 30 × 60 = 360.000
completions = 180 × 20 × 60 = 216.000
total       = 576.000
raw model bytes = 576.000 × 256 = 147.456.000 bytes
                = 140,625 MiB
```

Thời gian giữ 30/20 phút là giả định của mô hình, không phải công thức bắt buộc suy từ delay 10/15 và interval 10 trong fixture. Thời gian giữ thực phụ thuộc tiến độ, policy, key/time condition, input rate và cleanup.

State store có overhead/index/metadata/checkpoint/version và phân bố khác nhau. 140,625 MiB không phải đảm bảo heap/RSS hoặc checkpoint size.

### 8.2. Watermark dừng thì mô hình thời gian giữ có thể không còn đúng

Nếu một input idle/backlog và tiến độ chung min không tăng, rows của input nhanh hơn vẫn có thể được giữ lâu hơn.

Ví dụ commands vẫn đến 200/giây trong 15 phút trong khi chưa cleanup được theo giả định:

```text
200 × 15 × 60 = 180.000 rows thêm
```

Đây là cảnh báo mô hình, không đo chính xác state nếu engine có filter/cleanup khác. Quan sát numRowsTotal/updated/removed, watermark, bytes và input progress để xác nhận.

Trigger ngắn hơn không tự làm event-time watermark tăng khi nguồn không tiến. Chuyển policy max cần đánh giá mất dữ liệu phía chậm, không chỉ lợi ích memory.

### 8.3. Key nóng và nhiều match có thể đắt hơn state bytes

Nếu một key có 500 commands và 400 completions trong khoảng hợp lệ, số candidate/output pairs có thể tới:

```text
500 × 400 = 200.000
```

Một job_id quá thô hoặc thiếu tenant/session/attempt key có thể tạo explosion. Broadcast hint hoặc thêm executor không sửa khóa sai.

Giữ cột state/output hẹp, kiểm tra max per-key cardinality và task distribution. Nếu task bị lệch, average rate toàn query chưa mô tả tail.

### 8.4. Không cộng state metrics thành nghiệp vụ một cách máy móc

State rows có thể tính theo internal store/operator representation; nhiều stores hoặc phiên bản không nhất thiết là số job hiện đang chờ theo cách consumer hiểu.

Tương tự:

- Output pairs không phải distinct jobs.
- Rows dropped by watermark không phải mọi invalid business row.
- NumInputRows không chắc là số business events distinct sau dedup.
- State memory không phải toàn process/container memory.
- Checkpoint bytes còn phụ thuộc state store và cách snapshot/changelog.

Ghi định nghĩa và scope của metric đúng runtime. Dùng reconciliation theo job/completion IDs để kết luận dữ liệu, thay vì chỉ UI counters.


## 9. Lập kế hoạch query, sink và checkpoint cùng nhau

### 9.1. Append của join không có nghĩa upsert trạng thái job

Với stream-stream join trong phạm vi phiên bản của bài, output dùng Append: mỗi pair hoặc outer null row đủ điều kiện được phát như một kết quả mới.

Nếu consumer cần một bảng current status trên job_id, nó phải xác định:

```text
nhiều completions thì chọn/giữ thế nào?
pair nào là phiên bản được chấp nhận?
unmatched được sửa bởi reconciliation sau đó ra sao?
retry của sink có làm lặp row không?
```

Không ghi mọi pair vào bảng có khóa job_id rồi để “last write wins” tùy thứ tự task. Thứ tự output chưa có contract không chứng minh completion mới nhất thắng.

Với file sink append, một schema pair có job_id/completion_id rõ ràng giúp đối soát. Với database/custom sink, thiết kế unique key/idempotency/transaction theo giao thức được chọn.

### 9.2. Checkpoint giữ cả tiến độ và state của join

Query hai stream cần checkpoint riêng, durable storage phù hợp, source replay và sink commit semantics tương thích.

Checkpoint không chỉ là offset của commands. Nó liên quan tiến độ cả hai input và state operator. Nếu mất state nhưng giữ một phần offset thủ công, query có thể bỏ lỡ cặp cần dữ liệu cũ.

Không chia hai checkpoint cho hai nhánh của cùng một query rồi ghép thủ công. Không cho hai query instance đồng thời ghi cùng checkpoint.

Batch DataFrame.checkpoint dùng cắt lineage khác checkpointLocation của streaming query; gọi API batch không thay thế tiến độ/state streaming.

### 9.3. Thay query stateful cần kế hoạch migration

Các thay đổi như key, time condition, watermark policy, state schema, số partition state, loại join hoặc sink có thể ảnh hưởng khả năng resume và semantics.

Trước deploy:

- Kiểm tra compatibility của runtime/connector/state store.
- Chốt revision code, schema, input subscription/path và sink.
- Dự tính replay/backfill từ phạm vi nguồn còn tồn tại.
- Chọn generation/output mới khi cần.
- Đối soát pairs/jobs và thời gian cutover.
- Giữ dữ liệu gốc cần thiết cho correction.
- Có owner/retention cho checkpoint và output cũ.

Không xóa checkpoint để làm query start rồi tuyên bố continuity được bảo toàn. Query mới có thể đọc lại hoặc bỏ phạm vi tùy source start policy, và sink có thể nhận output trùng.

### 9.4. Tách pipeline nếu composition không đáp ứng được

Một pipeline có enrich, dedup, stream-stream join và aggregate cuối có nhiều semantics/state liên kết. Từng toán tử chạy riêng được không bảo đảm cả chain được hỗ trợ hoặc đúng với watermark.

Khi cần, có thể vật chất hóa output một giai đoạn vào durable log/table rồi query sau đọc tiếp, với checkpoint/sink contract riêng.

Điều này thêm latency, storage và vận hành; cũng giúp định danh stage, replay và đối soát. Hai query không tự tạo một transaction chung. Thiết kế publication và key/version vẫn cần rõ.

Không tắt kiểm tra unsupported/correctness để né lỗi chain. Lỗi analysis là tín hiệu phải xem lại cấu trúc và support matrix.

## 10. Lab local tự chứa cho cả hai loại join

### 10.1. Mục tiêu

Lab dùng đúng sáu commands, bảy completions và snapshot v7 đã khai báo ở phần 7.

Hai query độc lập:

1. Stream commands left join static printers, ghi sáu rows enrichment.
2. Stream commands inner join stream completions theo key/time range, ghi bốn pair rows.

Mỗi query có output/checkpoint riêng. Lab đặt watermark một giờ cho hai stream, lớn hơn độ trải event-time của input nhỏ, để không có row nào mất cơ hội vì quá muộn trong đối chiếu này.

Một giờ ở lab không phải thay đổi hợp đồng mười phút để match. Watermark delay và time range vẫn làm hai nhiệm vụ khác nhau.

Lab không kiểm tra outer finalization, failure/restart hay state cleanup thời gian dài. Phần 11 nêu cách đọc thêm bằng chứng mà không tự tạo timestamp giả để ép kết quả.

### 10.2. Môi trường

PySpark classic Spark 3.5.7 với Java/Python tương thích. Dùng local process riêng; code không cần Kafka hoặc database.

File được ghi hoàn tất trước khi start query, mỗi nguồn một directory. TemporaryDirectory chỉ thuộc lab và chỉ được dọn sau khi query kết thúc/stop.

Trong cluster thật, chọn storage URI nguồn/output/checkpoint phù hợp, không dùng local temporary directory như cơ chế durable.

### 10.3. Code hoàn chỉnh

```python
import json
import tempfile
from pathlib import Path

from pyspark.sql import SparkSession, functions as F
from pyspark.sql.types import (
    StructType, StructField, StringType, LongType,
)

spark = (
    SparkSession.builder
    .master("local[2]")
    .appName("lesson-stream-joins")
    .config("spark.sql.shuffle.partitions", "4")
    .config("spark.sql.session.timeZone", "UTC")
    .config("spark.sql.streaming.multipleWatermarkPolicy", "min")
    .getOrCreate()
)

commands_data = [
    ("J101", "P1", "2026-05-12T10:00:00Z", 4),
    ("J102", "P2", "2026-05-12T10:04:00Z", 7),
    ("J103", "P9", "2026-05-12T10:08:00Z", 3),
    ("J104", "P1", "2026-05-12T10:12:00Z", 2),
    ("J105", "P3", "2026-05-12T10:15:00Z", 5),
    ("J106", "P2", "2026-05-12T10:18:00Z", 6),
]
completions_data = [
    ("R1", "J101", "2026-05-12T10:03:00Z"),
    ("R2", "J102", "2026-05-12T10:14:00Z"),
    ("R3", "J103", "2026-05-12T10:19:00Z"),
    ("R4", "J104", "2026-05-12T10:11:00Z"),
    ("R5", "J105", "2026-05-12T10:20:00Z"),
    ("R6", "J105", "2026-05-12T10:24:00Z"),
    ("R7", "J999", "2026-05-12T10:25:00Z"),
]

commands_schema = StructType([
    StructField("job_id", StringType(), True),
    StructField("printer_id", StringType(), True),
    StructField("command_time", StringType(), True),
    StructField("pages", LongType(), True),
])
completions_schema = StructType([
    StructField("completion_id", StringType(), True),
    StructField("job_id", StringType(), True),
    StructField("completed_time", StringType(), True),
])
printers_schema = StructType([
    StructField("printer_id", StringType(), False),
    StructField("site", StringType(), False),
])

printers_v7 = spark.createDataFrame(
    [("P1", "north"), ("P2", "south"), ("P3", "west")],
    printers_schema,
)


def write_json_file(directory, name, records):
    # Directory input chưa được query theo dõi ở thời điểm gọi trong lab.
    path = directory / name
    path.write_text(
        "\n".join(json.dumps(record) for record in records) + "\n",
        encoding="utf-8",
    )


def wait_for_finish(query):
    try:
        if not query.awaitTermination(60):
            raise TimeoutError("Lab query did not finish within 60 seconds")
    finally:
        if query.isActive:
            query.stop()


with tempfile.TemporaryDirectory(prefix="stream-join-lab-") as root_dir:
    root = Path(root_dir)
    command_dir = root / "commands"
    completion_dir = root / "completions"
    command_dir.mkdir()
    completion_dir.mkdir()

    write_json_file(
        command_dir,
        "commands.json",
        [
            {
                "job_id": job_id,
                "printer_id": printer_id,
                "command_time": command_time,
                "pages": pages,
            }
            for job_id, printer_id, command_time, pages
            in commands_data
        ],
    )
    write_json_file(
        completion_dir,
        "completions.json",
        [
            {
                "completion_id": completion_id,
                "job_id": job_id,
                "completed_time": completed_time,
            }
            for completion_id, job_id, completed_time
            in completions_data
        ],
    )

    def read_commands():
        return (
            spark.readStream
            .schema(commands_schema)
            .json(command_dir.as_uri())
            .withColumn("command_time", F.to_timestamp("command_time"))
            .where(
                F.col("job_id").isNotNull()
                & F.col("printer_id").isNotNull()
                & F.col("command_time").isNotNull()
                & F.col("pages").isNotNull()
                & (F.col("pages") >= 0)
            )
        )

    def read_completions():
        return (
            spark.readStream
            .schema(completions_schema)
            .json(completion_dir.as_uri())
            .withColumn("completed_time", F.to_timestamp("completed_time"))
            .where(
                F.col("completion_id").isNotNull()
                & F.col("job_id").isNotNull()
                & F.col("completed_time").isNotNull()
            )
        )

    # Query 1: commands stream + static immutable v7.
    c_static = read_commands().alias("c")
    p = printers_v7.alias("p")

    enriched = (
        c_static.join(
            p,
            F.col("c.printer_id") == F.col("p.printer_id"),
            "left",
        )
        .select(
            F.col("c.job_id").alias("job_id"),
            F.col("c.pages").alias("pages"),
            F.coalesce(
                F.col("p.site"), F.lit("__unknown__")
            ).alias("site"),
            F.lit("v7").alias("dimension_version"),
        )
    )

    enrich_output = root / "enriched"
    enrich_cp = root / "checkpoint-enriched"

    enrich_query = (
        enriched.writeStream
        .format("parquet")
        .outputMode("append")
        .option("path", enrich_output.as_uri())
        .option("checkpointLocation", enrich_cp.as_uri())
        .trigger(availableNow=True)
        .start()
    )
    wait_for_finish(enrich_query)

    enriched_batch = spark.read.parquet(enrich_output.as_uri())
    actual_enriched = sorted(
        (r["job_id"], r["pages"], r["site"], r["dimension_version"])
        for r in enriched_batch.collect()
    )
    assert actual_enriched == [
        ("J101", 4, "north", "v7"),
        ("J102", 7, "south", "v7"),
        ("J103", 3, "__unknown__", "v7"),
        ("J104", 2, "north", "v7"),
        ("J105", 5, "west", "v7"),
        ("J106", 6, "south", "v7"),
    ]

    # Query 2: hai stream, watermarks trước join.
    c = (
        read_commands()
        .withWatermark("command_time", "1 hour")
        .alias("c")
    )
    r = (
        read_completions()
        .withWatermark("completed_time", "1 hour")
        .alias("r")
    )

    condition = F.expr("""
        c.job_id = r.job_id
        AND r.completed_time >= c.command_time
        AND r.completed_time <= c.command_time + INTERVAL 10 MINUTES
    """)

    pairs = (
        c.join(r, condition, "inner")
        .select(
            F.col("c.job_id").alias("job_id"),
            F.col("r.completion_id").alias("completion_id"),
            F.col("c.pages").alias("pages"),
            F.col("c.command_time").alias("command_time"),
            F.col("r.completed_time").alias("completed_time"),
        )
    )

    pair_output = root / "pairs"
    pair_cp = root / "checkpoint-pairs"

    pair_query = (
        pairs.writeStream
        .format("parquet")
        .outputMode("append")
        .option("path", pair_output.as_uri())
        .option("checkpointLocation", pair_cp.as_uri())
        .trigger(availableNow=True)
        .start()
    )
    wait_for_finish(pair_query)

    print("Join query progress:", pair_query.lastProgress)
    pair_query.explain()

    pairs_batch = spark.read.parquet(pair_output.as_uri())
    actual_pairs = sorted(
        (row["job_id"], row["completion_id"], row["pages"])
        for row in pairs_batch.collect()
    )
    assert actual_pairs == [
        ("J101", "R1", 4),
        ("J102", "R2", 7),
        ("J105", "R5", 5),
        ("J105", "R6", 5),
    ]
    assert sum(row[2] for row in actual_pairs) == 21

    matched_jobs = {row[0] for row in actual_pairs}
    assert matched_jobs == {"J101", "J102", "J105"}

    print("Enriched:", actual_enriched)
    print("Pairs:", actual_pairs)
    print("Distinct matched jobs:", len(matched_jobs))

    # Mọi query đã kết thúc/stop trước khi thư mục tạm được dọn.
    # Không dùng lại output DataFrame sau scope này.
```

Code được cung cấp cùng output kỳ vọng để người học tự chạy; bài chưa thực thi chương trình trên installation cụ thể. Nếu môi trường chậm hơn timeout, ghi đúng trạng thái hoặc điều chỉnh timeout trong lab, không gọi đó là lỗi semantics khi chưa có evidence.

### 10.4. Những gì lab xác minh

- Snapshot static v7 có khóa duy nhất và được ghi version ở output.
- Stream-static left giữ J103 dù không có P9.
- Timestamp được parse cùng UTC.
- Stream-stream có equi-key và hai biên time range rõ.
- R2 đúng +10 phút được giữ.
- R3/R4 không match do time condition.
- J105 có hai pairs, không tự chọn một completion.
- Hai query/output/checkpoint độc lập.
- Collect chỉ áp dụng dataset nhỏ sau khi streaming query kết thúc.

Code không gọi collect trực tiếp trên streaming DataFrame. Nó ghi bằng writeStream, chờ hoàn tất rồi đọc output bằng batch để đối chiếu.

### 10.5. Những gì lab chưa xác minh

Input file hữu hạn được publish trước start. Lab không chứng minh mọi thứ tự đến, tiến độ watermark, state eviction hoặc recovery sau lỗi.

Một giờ watermark làm mọi row nhỏ nằm trong budget; nó không tạo bằng chứng rằng delay 10/15 phút của schematic phù hợp dữ liệu production.

AvailableNow kết thúc không bảo đảm state store rỗng, không đóng mọi unmatched outer row. Query inner không cần null finalization để tạo bốn pairs kỳ vọng.

Không dùng output.filecount hoặc thứ tự collect làm business correctness. Task/partition/file có thể khác mà bộ cặp đúng vẫn giống.

### 10.6. Biến thể outer cần thêm tiến độ thật và evidence

Muốn thử left outer, tạo một thí nghiệm độc lập có checkpoint/output mới, query cùng key/time contract và input timeline kiểm soát được.

Cần quan sát:

```text
row unmatched đã tới
→ phía đối ứng có tiến độ event time đủ
→ watermark hiệu lực tiến qua phạm vi match
→ batch cleanup/output chạy
→ null row đã commit
```

Không thêm timestamp xa tương lai vào dữ liệu thật chỉ để ép watermark. Nếu dùng control records trong lab, chúng phải có nguồn gốc/phạm vi và semantics rõ; một control event sai có thể thay late-data behavior của mọi row khác.

Không assert null xuất hiện sau đúng một sleep processing-time. Thay vào đó, đọc progress/state/output theo timeline đã định và nêu giới hạn engine/version.

## 11. Observability cho join hai luồng

### 11.1. Theo dõi cả source, không chỉ output count

Một bản ghi progress nên nối:

```text
query id/generation + runId
batch_id
offset/file progress từng input
numInputRows từng nguồn nếu hệ đo công bố
max event time/watermark theo scope
effective watermark và state operator
state rows updated/total/removed/dropped theo định nghĩa
batch duration/state commit/sink commit
output pair/null rows và business IDs
checkpoint/runtime/logic revision
```

Nếu completion source mất kết nối trong khi commands vẫn chạy, output match có thể giảm và state tăng. Active query chưa đồng nghĩa nguồn đối ứng khỏe.

Một metric tổng toàn query có thể che một input đứng yên. Giữ source-specific progress hoặc instrumentation phù hợp.

### 11.2. Phân biệt pending và unmatched đã kết luận

Có ba trạng thái nghiệp vụ có thể cần theo dõi:

| Trạng thái | Bằng chứng |
|---|---|
| Đã có pair hợp lệ | Có matched output theo contract |
| Chưa thấy pair nhưng vẫn còn thời gian chờ | Row/state còn pending, watermark chưa đủ |
| Đã kết luận không có match trong phạm vi | Outer null output sau điều kiện cleanup phù hợp |

Không xây dashboard “thất bại” bằng anti join batch của commands mới với completions mới. Nó biến pending thành failed.

Nếu cần trạng thái pending tức thời và khả năng sửa sau đó, thiết kế serving/state/update protocol riêng. Append outer output thể hiện một kết luận có giới hạn, không phát mọi trạng thái tạm thời.

### 11.3. Khi state tăng

Một chuỗi điều tra hợp lý:

1. Kiểm tra có equi-key và range hai chiều đúng không.
2. Kiểm tra watermark có đặt lên đúng cột trước join không.
3. Xem event-time tiến độ từng input và policy min/max.
4. Kiểm tra input idle/backlog hoặc timestamp tương lai.
5. Xem cleanup/removed metric và state size theo thời gian.
6. Kiểm tra key skew, duplicates và row width.
7. Đánh giá source retention/checkpoint/state store resource.

Không lập tức giảm watermark delay để chữa memory. Giảm delay có thể giảm độ đầy đủ của matches và làm outer null sớm hơn theo contract.

RocksDB/state store khác có thể thay đổi resource/I/O behavior, nhưng không sửa một join không có business horizon hay khóa sai.

### 11.4. Khi output tăng bất thường

Kiểm tra:

- Key bị tái sử dụng cho nhiều job/tenant/attempt.
- Dimension static có duplicate/overlap SCD.
- Completion có duplicate business identity.
- Time range bị viết ngược hoặc quá rộng.
- Input được replay theo generation mới và sink không phân biệt.
- Metric đang đếm pairs còn người dùng muốn distinct jobs.

Đừng deduplicate output theo job_id một cách tùy ý sau join chỉ để count quay về. Có thể mất completion hợp lệ hoặc chọn sai bản.

Ghi canonical event/pair key và quy tắc correction. Số liệu fixture 21 pair-pages so 16 unique-job-pages minh họa vì sao naming grain quan trọng.

### 11.5. Dữ liệu muộn và đối soát dài hạn

Khi late policy cho phép bỏ sự kiện quá trễ, cần quan sát số lượng/phân bố và có policy xử lý nghiệp vụ.

Các lựa chọn có thể gồm:

- Lưu raw immutable để batch reconciliation.
- Ghi late-data/quality metrics hoặc vùng xử lý riêng theo thiết kế nguồn.
- Phát correction records có version và sink hiểu update.
- Chạy backfill sang generation/output riêng rồi đối soát.
- Điều chỉnh delay khi evidence cho thấy contract chưa phù hợp.

Không có nghĩa mọi query tự cung cấp một “late stream” riêng chứa toàn bộ row bị loại. Nếu cần giữ chúng, thiết kế thu thập từ raw/nguồn trước khi engine bỏ theo state policy.

Một batch join toàn bộ raw history có thể tạo thêm cặp so với streaming output có late cutoff; khác biệt đó phải được giải thích theo contract, không mặc định là Spark join tính sai.

## 12. Quy trình thiết kế có thể review

### 12.1. Bắt đầu bằng một câu mô tả chính xác

Ví dụ:

> Với mỗi command duy nhất, ghép mọi completion cùng job_id có completed_time trong đoạn từ command_time đến command_time+10 phút, gồm hai đầu. Giữ raw inputs cho đối soát và chỉ kết luận outer unmatched theo watermark contract đã chọn.

Câu này làm rõ mọi cặp, interval và giới hạn. Nó khác “lấy completion mới nhất cho mỗi job”.

Với stream-static:

> Gắn site từ snapshot printers v7, giữ command không có printer_id trong snapshot dưới nhãn __unknown__, không tự lookup theo thời điểm lịch sử.

Không dùng tên biến snapshot để thay toàn bộ contract này.

### 12.2. Chọn join type rồi mới chọn kế hoạch vận hành

Quyết định theo thứ tự:

```text
business grain + key + cardinality
→ static version hoặc hai stream
→ inner/outer/semi
→ event-time interval nếu có
→ watermark/late policy và support
→ output key/mode/sink
→ checkpoint/generation/replay
→ capacity/observability
```

Physical join strategy của static lookup được xem sau đó. Không ép broadcast để giải bài toán phải chờ một input tương lai.

### 12.3. Kiểm tra input hữu hạn trước khi chạy dài

Tạo dữ kiện nhỏ đủ gồm:

- Match trong khoảng.
- Đúng lower/upper boundary.
- Key đúng nhưng quá sớm/quá muộn theo range.
- Row thiếu đối ứng.
- Nhiều match hợp lệ cho một key.
- Null/malformed theo policy.
- Out-of-order arrival.
- Phiên bản static/history thay đổi nếu có.

Tách batch reference result khỏi streaming arrival/late contract. Batch result đầy đủ chỉ là baseline khi mọi input được chấp nhận; không áp nó như kỳ vọng bắt buộc cho row đã ngoài late policy.

### 12.4. Thử timeline, restart và đối soát trong môi trường phù hợp

Sau functional fixture, cần thiết kế các thử nghiệm có mục tiêu:

| Tình huống | Điều cần xác nhận |
|---|---|
| Completion đến trước command | State giữ được và match khi đối ứng tới trong budget |
| Một input idle | Tiến độ/outer latency/state không bị hiểu nhầm |
| Match đúng biên | Bao hàm thời gian đúng contract |
| Event quá muộn | Behavior và reconciliation theo policy |
| Driver/task failure | Source replay/state/sink không tạo mất/lặp ngoài contract |
| Dimension refresh | Version pin/mapping khi retry và restart |
| Key nóng | Task/state/output không vượt capacity |
| Query revision | Migration/replay/cutover có phạm vi rõ |

Không thử gây lỗi tùy tiện trên môi trường dùng chung. Chọn lab/staging có scope và lưu evidence đủ trả lời yêu cầu vận hành.

### 12.5. Theo dõi giả định sau khi triển khai

Các giả định dễ thay đổi:

- Số completion trên mỗi job.
- Delay/clock quality của nguồn.
- Lượng pending khi một phía mất kết nối.
- Độ rộng payload/state.
- Tốc độ key mới hoặc hot key.
- Kích thước static snapshot.
- Số partition/state store và tài nguyên.
- Retention còn đủ cho downtime/catch-up.

Một query đúng trên sáu jobs có thể chưa đủ capacity cho hàng triệu row pending. Một query đủ capacity vẫn có thể sai version static. Đánh giá cả tính đúng và khả năng vận hành.

## 13. Bài tập tự làm

Bài 1–6 dùng fixture hoặc mô hình trong bài; bài 7–8 có tình huống riêng. Các biến thể độc lập.

### Bài 1 — Stream hay static?

Chọn mô hình phù hợp và nêu một contract cần bổ sung:

1. Lệnh in gắn site từ snapshot v7 bất biến.
2. Lệnh in ghép thông báo hoàn tất độc lập có thể đến trước/sau.
3. Muốn gắn room đúng tại command_time từ bảng SCD.
4. Muốn “latest printer room” có thể đổi trong lúc query chạy.

Vì sao câu 3/4 không được giải quyết chỉ bằng việc gọi biến là staticDf?

### Bài 2 — Stream-static cardinality

Từ sáu commands và v7:

1. Left enrich có bao nhiêu rows/trang, unmatched job nào?
2. Inner enrich có bao nhiêu rows/trang?
3. Nếu v7 có thêm một row P2 trùng, left output tăng bao nhiêu rows/trang?
4. Có nên gọi phần tăng đó là replay của stream ngay khi chưa kiểm tra key không?

### Bài 3 — Time condition và nhiều match

Với `tR >= tL` và `tR <= tL+10 phút`:

1. Liệt kê các cặp inner.
2. Có bao nhiêu distinct matched jobs?
3. Pair-pages và unique matched-job pages là bao nhiêu?
4. R2/R3/R4 khác nhau thế nào về time condition?
5. Nếu đổi upper bound từ <= sang <, kết quả nào mất?

### Bài 4 — Outer và semi

Giả sử đủ điều kiện watermark/cleanup, không row fixture nào bị late-drop:

1. Left outer có bao nhiêu rows? Các job nào có null completion?
2. Tổng pages trên outer rows là bao nhiêu và vì sao khác 27?
3. Left semi trả jobs nào và tổng pages?
4. Có thể phát null ngay batch command tới chỉ vì batch đó chưa có completion không?

### Bài 5 — Watermark tiến độ

Dùng bảng max event time 11:00/10:50 và delays 10/15 phút:

1. Candidate watermark từng input là gì?
2. Min candidate chung là gì?
3. Với effective cleanup watermark đã là 10:35, command10:10 và command10:30 khác nhau thế nào theo khoảng match?
4. Chờ wall time thêm 15 phút khi cả hai nguồn không tiến có bảo đảm watermark tăng15 phút không?
5. Chuyển max policy có trade-off gì?

### Bài 6 — Dự trù state và explosion

Dùng mô hình 200 commands/giây giữ30 phút,180 completions/giây giữ20 phút,256 bytes/row:

1. Rows từng phía và tổng?
2. Raw model bytes/MiB?
3. Nếu commands tiếp tục15 phút chưa cleanup, thêm bao nhiêu rows theo mô hình?
4. Một key có500 commands và400 completions đều thỏa time có thể tạo bao nhiêu pairs?
5. Vì sao raw bytes không là memory/checkpoint capacity bảo đảm?

### Bài 7 — Static refresh và retry

Trong foreachBatch, một worker join batch_id17 với “latest” registry. Lần đầu đọc version v8, ghi một phần rồi lỗi. Retry đọc v9 đã đổi site và ghi tiếp.

Nêu vấn đề consistency và ba điều cần thiết kế để retry/replay đối soát được. Có thể chỉ thêm cache mà giải quyết mọi thay đổi phiên bản không?

### Bài 8 — Idle source, null output và checkpoint

Commands vẫn đến, completion stream đứng yên. State tăng và chưa có outer null output cho một số job. Người vận hành đề xuất:

1. Đổi min sang max ngay trên checkpoint hiện có.
2. Thêm event timestamp rất xa tương lai để ép cleanup.
3. Xóa checkpoint rồi start lại latest offsets.
4. Gọi mọi job chưa có pair là failed.

Nhận xét các đề xuất. Nêu hai bằng chứng cần lấy trước và một hướng giải quyết phù hợp nếu nghiệp vụ cần correction sau late cutoff.

## 14. Hướng dẫn tự đối chiếu

### Bài 1

1. Stream-static, cần pin snapshot v7 và uniqueness printer_id.
2. Stream-stream, cần key/time range/late budget/state/sink contract.
3. Stream-static temporal lookup trên relation lịch sử có version, với điều kiện hiệu lực không chồng.
4. Cần policy current-version/refresh rõ; có thể là per-batch version selection hoặc kiến trúc thay đổi khác được thiết kế.

StaticDf không tự quy định snapshot isolation, refresh hay event-time interpretation. Chọn dữ liệu/connector và ghi version cùng metadata phù hợp.

### Bài 2

Left enrich có sáu rows/27 trang; J103(P9) là unmatched.

Inner có năm rows/24 trang vì bỏ J103 và ba trang.

Thêm một row P2 trùng làm J102/J106 mỗi job có thêm một match: tăng hai rows và `7+6=13` trang. Left output thành tám rows/40 trang.

Đó là tác động cardinality dimension, chưa phải bằng chứng replay. Kiểm tra keys/multiplicity/input identity trước.

### Bài 3

Các pairs:

```text
J101–R1
J102–R2
J105–R5
J105–R6
```

Có ba distinct jobs. Pair-pages=21; unique matched-job pages=16.

R2 đúng +10 phút nên được giữ theo upper inclusive. R3 +11 phút không thỏa. R4 trước command không thỏa lower bound.

Đổi <= thành < loại J102–R2, còn ba pairs/14 pair-pages và hai distinct jobs với chín unique-job pages. Đây là đổi ngữ nghĩa biên, không chỉ tối ưu predicate.

### Bài 4

Left outer có bảy rows: bốn matched pairs và null cho J103,J104,J106.

Pages=32 vì J105 có hai pairs, nên năm trang của job đó xuất hiện hai lần. So với commands27, tăng năm.

Left semi trả J101,J102,J105, tổng16 trang.

Không phát null ngay chỉ từ batch hiện tại; completion có thể tới sau. Cần đủ event-time/watermark và operator cleanup để kết luận theo contract.

### Bài 5

```text
Commands candidate = 11:00 - 10 phút = 10:50
Results candidate  = 10:50 - 15 phút = 10:35
Min candidate      = 10:35
```

Command10:10 có upper10:20 đã ở sau phạm vi được chờ khi effective watermark vượt rõ tới10:35; command10:30 có upper10:40 vẫn còn cơ hội. Đây là suy luận khái niệm cần xác nhận actual predicate/batch.

Không có bảo đảm watermark tăng theo wall clock khi nguồn không tiến.

Max đi theo phía nhanh hơn, có thể cleanup/outer sớm hơn nhưng giảm cơ hội nhận dữ liệu phía chậm. Nó là thay trade-off completeness và checkpoint/query compatibility, không chỉ memory tuning.

### Bài 6

```text
Commands = 200 × 30 × 60 = 360.000
Results  = 180 × 20 × 60 = 216.000
Total    = 576.000 rows

Bytes = 576.000 × 256 = 147.456.000
MiB   = 147.456.000 / 1.048.576 = 140,625

Commands thêm = 200 × 15 × 60 = 180.000
Pairs key nóng = 500 × 400 = 200.000
```

Mô hình chưa gồm indexes/metadata/versions, row-width variability, state store representation, skew, buffers, task/process khác và checkpoint protocol. Dùng nó để dự trù và chọn phép đo, không bảo đảm tài nguyên.

### Bài 7

Cùng batch có thể được enrich bằng hai version, tạo output không nhất quán theo key/commit. Cache tạm không tự tạo version contract qua retry/driver restart.

Cần thiết kế version được pin/mapping theo batch/generation, source snapshot còn khả dụng, sink write idempotency/transaction/staging và reconciliation theo job/version. Logic determinism/schema và partial-failure handling cũng phải rõ.

Nếu yêu cầu retry có cùng output, đọc “latest” mỗi lần ngoài transaction contract không đáp ứng điều đó.

### Bài 8

Các đề xuất không được tự chấp nhận như sửa vận hành thông thường:

- Min→max đổi late-data behavior và có giới hạn resume/config; phải có quyết định completeness/migration.
- Timestamp giả tương lai có thể làm row thật mất cơ hội match, không là control tiến độ hợp lệ tự nhiên.
- Xóa checkpoint/start latest có thể mất state và bỏ source backlog; cần replay/cutover plan.
- Chưa có pair có thể đang pending, không đủ kết luận failed.

Lấy progress/watermark từng input và effective state cleanup; kiểm tra source lag/health, timestamp distribution, state rows/bytes/output null và checkpoint identity.

Nếu cần correction sau cutoff, giữ raw inputs để reconciliation và phát versioned corrections/upserts với sink protocol rõ. Không mong Append outer join tự thu hồi null row đã commit.

## 15. Ghi thiết kế để người khác tái kiểm tra được

Một hồ sơ ngắn nên gồm:

```text
Business grain và row/pair identity:
Input schema, key, null và uniqueness:
Static snapshot/version hoặc hai source streams:
Temporal semantics/SCD nếu có:
Join type và support của runtime:
Time range với biên bao hàm rõ:
Watermark delays/policy và evidence lateness:
Expected cardinality/many-match behavior:
Outer pending/finalization contract:
Output mode, sink key/idempotency/correction:
Checkpoint/generation/replay/migration:
State capacity, skew và observability:
Fixture đúng cùng kết quả:
Giới hạn đã đo và chưa đo:
```

Với hệ thống in, snapshot v7 làm enrichment có phiên bản rõ, còn join hai stream cần một khoảng match và chính sách chờ dữ liệu. Tách hai mục đích đó giúp giữ đúng số job, số pair và ý nghĩa unmatched khi đưa pipeline vào vận hành.
