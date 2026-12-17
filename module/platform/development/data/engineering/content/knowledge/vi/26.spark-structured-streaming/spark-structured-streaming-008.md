# Đánh giá bảo đảm xử lý từ nguồn đến đích thay vì chỉ tại engine

## 1. Một nhãn exactly-once chưa mô tả toàn bộ hệ thống

Một query Spark có thể khôi phục state và tiến độ đúng, trong khi database đích đã nhận cùng phép cộng hai lần. Ngược lại, engine có thể thực hiện lại cùng batch nhưng sink chỉ áp dụng một tác động nghiệp vụ nhờ protocol idempotency.

Cần đánh giá toàn đường:

```text
Hành động nghiệp vụ
→ producer/outbox
→ nguồn có thể replay
→ Spark query + state + checkpoint
→ connector/custom writer
→ commit ở đích
→ consumer đọc và áp dụng
```

Câu hỏi không chỉ là “Spark bảo đảm gì?” mà là:

> Với những lỗi và điều kiện đã nêu, mỗi sự kiện hợp lệ có tạo đúng tác động cuối cùng mà consumer cần, không mất, không lặp và không sai phiên bản hay không?

Bài dùng các sự kiện điều chỉnh số lượng hàng trong kho. Fixture có sáu sự kiện nghiệp vụ nhưng bảy record vận chuyển, cộng thêm một lần retry sau sink commit. Đây là ví dụ để phân biệt các mức bảo đảm; không mô tả hệ thống kho thật.

Code lab dùng PySpark classic Spark 3.5.7 và SQLite local với dữ liệu hữu hạn. Code được cung cấp để tự chạy, chưa được thực thi trên một cluster trong quá trình soạn.

## 2. Định nghĩa phạm vi và đơn vị “một lần”

### 2.1. Record, event và effect là ba đơn vị khác nhau

| Đơn vị | Ví dụ | Định danh phù hợp |
|---|---|---|
| Record vận chuyển | Một message trong topic hoặc một row file | topic/partition/offset, hoặc file/row theo connector |
| Sự kiện nghiệp vụ | Điều chỉnh M02: SKU A giảm 3 đơn vị | producer_namespace + event_id |
| Tác động tại sink | Áp dụng delta -3 vào tồn của A | Transaction/event ledger theo contract |
| Phiên bản kết quả | Tổng hiện tại của A tại revision/version | Business key + version/generation phù hợp |
| Delivery tới consumer | Một request/API notification | Idempotency key/consumer transaction theo khả năng hệ đích |

Producer có thể phát lại cùng event_id vào một offset mới. Engine đọc đúng mỗi offset vẫn không có nghĩa một effect trên event_id.

Một batch có thể được thực hiện lại sau lỗi. Nhiều lần chạy logic không tự chứng minh effect bị lặp nếu sink deduplicate/commit đúng.

### 2.2. At-most-once, at-least-once và exactly-once cần kèm điều kiện

- **At-most-once:** một đơn vị có thể bị bỏ mất, nhưng không bị áp dụng lặp trong phạm vi được tuyên bố.
- **At-least-once:** khi các điều kiện tiến triển/retention/phục hồi đáp ứng, đơn vị được giao/xử lý ít nhất một lần; duplicate có thể xảy ra.
- **Exactly-once về effect:** kết quả quan sát được tương đương mỗi đơn vị nghiệp vụ hợp lệ được áp dụng một lần, dù nội bộ có retry/replay.

Định nghĩa không tự bảo đảm availability hoặc latency. Một query bị lỗi và dừng mãi không đáp ứng mục tiêu giao đầy đủ chỉ vì nó chưa tạo duplicate.

Cũng không dùng exactly-once để che trường hợp chủ động bỏ dữ liệu ngoài late policy. Nếu contract là “sự kiện hợp lệ trong phạm vi trễ X”, nói rõ phạm vi đó; đừng tuyên bố toàn bộ lịch sử đều đã được tính.

### 2.3. “Chỉ chạy code một lần” thường không phải mục tiêu phù hợp

Task có thể retry, batch có thể replay, worker có thể mất và driver có thể khởi động lại. Hàm xử lý không nên dựa vào giả định invocation duy nhất.

Một effect có thể đạt tương đương một lần bằng:

```text
at-least-once execution
+ stable identity
+ deterministic/controlled transformation
+ atomic/idempotent sink protocol
+ replay horizon phù hợp
```

Đó là tính chất cần chứng minh qua các ranh giới, không phải một option duy nhất.

### 2.4. Đúng số dòng chưa đủ

Hai lỗi có thể bù nhau:

```text
Mất một event +5 của SKU B
và lặp một event +5 khác
→ tổng toàn hệ không đổi nhưng dữ liệu sai
```

Kiểm tra cần gồm tập IDs, nội dung payload, business key, phiên bản và trạng thái commit, cùng các tổng phù hợp.

Một checksum hay count là bằng chứng hữu ích nhưng không thay thế toàn bộ contract. Số records engine đã đọc không trực tiếp là số events distinct hoặc số effects đã commit.

## 3. Producer và source: dữ liệu phải tồn tại trước khi engine có thể cứu

### 3.1. Khoảng lỗi trước nguồn

Một ứng dụng cập nhật database nghiệp vụ rồi gửi message có khoảng lỗi:

```text
cập nhật thành công
→ process chết trước publish
→ event không có trong nguồn
```

Đảo thứ tự lại có khoảng khác:

```text
publish thành công
→ cập nhật nghiệp vụ thất bại
→ nguồn có event không phản ánh transaction đã hoàn tất
```

Spark không sửa được sự kiện chưa từng tồn tại trong input đúng hợp đồng.

Một hướng thiết kế là transactional outbox: transaction nghiệp vụ ghi cả thay đổi và bản ghi cần publish trong cùng hệ lưu trữ; relay sau đó phát ra với identity ổn định, chịu được retry. Nó vẫn cần giải quyết relay duplicate, retention và schema.

Không coi từ “outbox” là bằng chứng đã atomic. Xác nhận thay đổi và outbox thật sự commit cùng transaction, không phải hai call tách rời.

### 3.2. Acknowledgement bị mất tạo tình huống không biết kết quả

Producer gửi một message, broker lưu được, nhưng acknowledgement không về. Producer có thể retry.

Với protocol/idempotence đúng của broker/producer, một số duplicate do retry transport có thể được xử lý. Nhưng hai lần nghiệp vụ gửi có chủ ý hoặc producer phát lại bằng identity mới vẫn cần contract riêng.

Không suy producer idempotent loại mọi duplicate event trong mọi session/generation và mọi hệ ngoài. Đọc semantics của client/broker/version cụ thể. [Delivery semantics của Kafka](https://kafka.apache.org/41/design/design/).

Trong bài, event_id được tạo ổn định ở nơi phát sinh nghiệp vụ, không tạo UUID mới ở mỗi lần Spark retry.

### 3.3. Source replay cần cả tọa độ và dữ liệu

Checkpoint có thể giữ offset range, nhưng source phải còn records tương ứng và cho phép đọc lại.

Kiểm tra:

- Retention dữ liệu và metadata nguồn.
- Thời gian downtime/catch-up tối đa.
- Thay đổi topology/subscription/schema.
- File có bất biến và còn tồn tại không.
- Source có thực sự replay được hay chỉ là socket demo.
- Policy khi offset/file cần thiết đã mất.

“Còn checkpoint” không đồng nghĩa “còn toàn bộ input để phục hồi”.

Nếu source giữ 24 giờ nhưng query dừng 20 giờ rồi cần 10 giờ mới bắt kịp, khoảng giữ có thể không đủ cho event cũ nhất. Tính theo thời điểm event được đọc xong, không chỉ thời gian process bị dừng.

### 3.4. Offset không là primary key nghiệp vụ

Kafka offset xác định vị trí trong một topic partition cụ thể. Nếu dữ liệu được copy sang topic khác, replay vào nguồn mới hoặc producer gửi duplicate vào offset mới, offset identity đổi.

Nếu sink deduplicate theo offset, nó có thể xử lý retry cùng record tốt nhưng vẫn áp dụng hai lần một event nghiệp vụ có hai record.

Nếu sink deduplicate chỉ theo event_id mà event_id không unique theo producer/tenant, nó có thể bỏ nhầm sự kiện khác. Namespace cần là phần identity khi contract yêu cầu.

Hai identity nên được giữ theo mục đích:

```text
transport coordinates → audit/replay/source coverage
business event identity → dedup/effect semantics
```

Không bỏ transport metadata nếu nó cần cho đối soát; cũng không dùng nó thay business identity ngoài phạm vi đã chứng minh.

### 3.5. Invalid, duplicate và correction cần policy riêng

- Invalid: payload không đáp ứng schema/domain.
- Duplicate: cùng identity, cùng nội dung theo contract.
- Conflict: cùng identity nhưng nội dung khác.
- Correction: một sự kiện mới hoặc version mới sửa dữ liệu theo protocol được định nghĩa.

Trong fixture, cùng M02 và cùng SKU/delta là duplicate. M02 lần sau đổi từ -3 sang -4 là conflict, không được âm thầm bỏ hoặc áp thêm.

Correction nên có identity/version/quan hệ rõ, ví dụ một event đảo và một event thay thế hoặc version được sink hiểu. Exactly-once không quyết định thay nghiệp vụ cách sửa dữ liệu.

## 4. Engine: tiến độ, state và replay có phạm vi

### 4.1. Checkpoint phối hợp thực thi, không bao trùm mọi hệ ngoài

Structured Streaming theo dõi tiến độ và state để có thể restart/reprocess. Kết hợp nguồn replayable với sink idempotent là phần thiết kế để có end-to-end effect phù hợp. [Fault-tolerance model của Structured Streaming](https://spark.apache.org/docs/3.5.7/structured-streaming-programming-guide.html#fault-tolerance-semantics).

Không đọc bảo đảm ở engine thành một distributed transaction tự động giữa Kafka, mọi JDBC connection và một HTTP service.

CheckpointLocation cần storage phù hợp, owner/generation rõ và không bị hai instance ghi đồng thời. Backup/retention cũng cần tính tới sink/source identity và state compatibility.

### 4.2. State được khôi phục đúng chưa đủ bảo vệ side effect

Một query tính đúng tổng trong state rồi callback tăng tồn database. Nếu callback đã ghi nhưng Spark chưa ghi nhận batch hoàn tất, batch có thể được gửi lại.

State/offset recovery không biết một request HTTP không có idempotency key đã tác động gì. Engine không thể thu hồi một email đã gửi hoặc một phép cộng database đã commit ngoài protocol.

Không đặt side effect trong UDF/map rồi giả định task retry không xảy ra. Nếu phải ghi ra hệ ngoài, dùng giao diện writer và semantics được thiết kế đúng.

### 4.3. Determinism cần gồm cả dữ liệu tham chiếu

Một batch retry có cùng input nhưng có thể cho output khác nếu:

- UDF đọc thời gian hiện tại/ngẫu nhiên ngoài contract.
- Lookup “latest” thay đổi giữa hai lần.
- Schema/config/timezone/logic revision đổi.
- External API trả kết quả mới.
- Một thao tác chọn row không có quy tắc tie-break ổn định.

Nếu muốn retry cùng identity có cùng output, pin phiên bản và tham số cần thiết. Nếu mục tiêu là tính lại theo logic mới, coi đó là generation/backfill mới với publication/correction plan.

### 4.4. Batch identity không phải event identity

`foreachBatch` cung cấp output DataFrame và batch_id cho micro-batch; output cùng batch_id được bảo đảm giống trong điều kiện query deterministic của API. Nó không dùng cho continuous processing. [API foreachBatch](https://spark.apache.org/docs/3.5.7/api/python/reference/pyspark.ss/api/pyspark.sql.streaming.DataStreamWriter.foreachBatch.html).

Batch_id hữu ích để nhận diện retry của batch trong query/checkpoint lifecycle. Nó không là khóa toàn cục cho mọi pipeline.

Vì vậy ledger có thể dùng:

```text
(pipeline_generation, batch_id)
```

với generation là định danh bền theo kế hoạch query, không phải runId thay mỗi lần restart.

Nếu dùng runId để namespace retry, restart tạo runId mới và ledger không nhận ra batch đã commit. Nếu dùng một generation cho hai checkpoint có batch range khác nhau, ledger có thể bỏ nhầm dữ liệu.

### 4.5. Một watermark dedup không là sổ sự kiện vĩnh viễn

Dedup trong engine có thể hữu ích trong một horizon có giới hạn và semantics version cụ thể. Khi state được dọn hoặc query được tạo mới, không coi nó là global event ledger cho mọi replay nhiều tháng sau.

Watermark/late policy còn có thể làm một số dữ liệu cũ không được xử lý. Nếu sink effect cần chống duplicate qua replay dài hạn, chọn retention/identity ở sink hoặc raw processing architecture phù hợp.

Không dùng một delay ngắn chỉ để state nhỏ rồi tuyên bố mọi duplicate lịch sử đã được ngăn. Công bố horizon và cơ chế reconciliation ngoài horizon.


## 5. Sink: xác định điểm commit và phép ghi khi retry

### 5.1. Ba tình huống tại ranh giới sink

Một callback có thể gặp:

```text
A. Chưa có effect bền vững, rồi lỗi.
B. Một phần effect đã bền vững, rồi lỗi.
C. Toàn effect đã commit, nhưng acknowledgement/completion bị mất.
```

C là tình huống khó: phía gọi không biết có nên thử lại. Bỏ qua có nguy cơ mất nếu thực ra chưa commit; thử lại có nguy cơ lặp nếu thực ra đã commit.

Protocol cần khiến việc thử lại an toàn hoặc có cách tra kết quả commit theo identity ổn định. Không giải bằng một cờ memory trên driver.

### 5.2. Append, replacement và delta có yêu cầu khác nhau

| Kiểu output | Ví dụ | Retry cần bảo vệ |
|---|---|---|
| Append event | Ghi M01 một row | Unique event/pair identity hoặc commit protocol ngăn row lặp |
| Replacement theo key | stock[A] = 5 ở version42 | Idempotent cùng version và chặn version cũ ghi đè mới |
| Delta | stock[A] += -3 từ M02 | Chỉ áp dụng delta nếu identity chưa được commit |
| Snapshot | Toàn bảng tồn tại revision42 | Atomic publication hoặc versioned snapshot mà reader chọn đúng |
| External action | Gửi một yêu cầu đặt hàng | Idempotency key/result lookup theo API và hiệu lực retention |

Một UPSERT không tự idempotent cho mọi câu SQL. `ON CONFLICT ... quantity=quantity+delta` vẫn tăng lại nếu cùng event bị retry.

Replacement cùng giá trị có thể idempotent khi lặp, nhưng không tự xử lý out-of-order: version41 tới sau42 có thể ghi đè trạng thái mới nếu không có điều kiện version.

### 5.3. Event ledger và effect phải commit cùng phạm vi

Mẫu cho delta:

```text
BEGIN TRANSACTION

nếu event identity đã có:
    xác minh payload tương ứng không mâu thuẫn
    không áp delta lần nữa
nếu chưa có:
    ghi event ledger
    áp delta vào stock

COMMIT
```

Nếu ledger được ghi trước bằng transaction riêng rồi process chết trước effect, retry có thể bỏ event và làm mất effect.

Nếu effect commit trước ledger bằng transaction riêng, retry có thể áp lại effect.

Cần một atomic unit thực sự bao trùm ledger và dữ liệu, hoặc một protocol khác đạt cùng tính chất đã được kiểm chứng. Chỉ vẽ hai thao tác trong một function không chứng minh chúng cùng transaction.

### 5.4. Batch ledger có phạm vi khác event ledger

Batch ledger giúp tránh làm lại toàn bộ một batch đã commit:

```text
(pipeline_generation, batch_id) → signature/status của batch đã commit
```

Event ledger giúp ngăn cùng event nghiệp vụ được phát lại ở:

- Record khác trong cùng batch.
- Batch sau.
- Replay bằng query/generation mới.
- Nguồn/topic khác theo contract identity được giữ.

Chỉ batch dedup không xử lý producer duplicate ở hai batch khác nhau. Chỉ event dedup có thể đủ cho một số effect, nhưng batch ledger vẫn hữu ích để audit retry/completion và kiểm tra cùng batch bị thay nghĩa ngoài ý định.

Hai ledger không bắt buộc cho mọi hệ thống. Chọn tối thiểu đủ contract và xác định retention/scale, thay vì giữ vô hạn theo thói quen.

### 5.5. Payload conflict phải hiện ra

Ví dụ:

```text
warehouse-A, M02, A, -3   đã commit
warehouse-A, M02, A, -4   xuất hiện sau
```

Nếu M02 là immutable event, đây là conflict. “Đã có key, bỏ qua” che lỗi dữ liệu. “Đã có key, update payload” làm effect cũ và ledger không còn nhất quán.

Trong bài, policy là báo lỗi/rollback batch khi phát hiện conflict; raw data vẫn giữ để điều tra. Một thiết kế correction hợp lệ dùng event/version mới theo nghiệp vụ.

Hash payload có thể hỗ trợ so sánh, nhưng cần canonicalization/schema version rõ và không coi hash collision là bằng chứng tuyệt đối. Với fixture nhỏ, lab so trực tiếp SKU/delta cho event identity.

### 5.6. Transaction trên driver không tự bao trùm executor JDBC writes

Một callback mở connection ở driver rồi gọi:

```python
batch_df.write.jdbc(...)
```

không mặc định đưa mọi connection/task của writer vào transaction đó. Partial task commits có thể tồn tại.

Đối với dữ liệu lớn, các hướng cần đánh giá gồm:

- Staging có identity run/batch và unique rows.
- Distributed writes idempotent theo partition/event keys.
- Một bước merge/commit transactional tại database/table.
- Connector có protocol transaction được hỗ trợ.
- Consumer side dedup/state nếu sink là log.
- Outbox trong cùng transaction với effect trước publish sang hệ khác.

Phải chứng minh identity, khả năng retry và publication ở từng bước. Không collect một batch lớn về driver để tạo một transaction chỉ vì lab nhỏ làm được.

### 5.7. Built-in sink vẫn có phạm vi bảo đảm riêng

File sink có protocol commit của streaming output; điều đó không loại duplicate nghiệp vụ vốn có ở input. Reader cũng cần dùng output/metadata theo giao diện được hỗ trợ, không trộn file tạm/ghi thủ công.

Kafka sink của Spark 3.5.7 có write semantics at-least-once; duplicate có thể xuất hiện khi retry. Đây là phạm vi connector, không phải tuyên bố mọi transaction Kafka ở mọi client đều giống nhau. [Spark Kafka sink](https://spark.apache.org/docs/3.5.7/structured-streaming-kafka-integration.html#writing-data-to-kafka).

Một key Kafka không tự là unique constraint ở log. Consumer đọc mọi message vẫn cần hiểu replay/version/dedup theo effect của mình.

Console/memory sink phục vụ debug nhỏ, không là đích durable để chứng minh dữ liệu đã được giao tới kho phục vụ.

## 6. Failure matrix: lỗi ở đâu, ai chịu trách nhiệm?

### 6.1. Ma trận cho pipeline điều chỉnh kho

| Điểm lỗi | Nguy cơ | Bằng chứng/cơ chế cần có |
|---|---|---|
| Nghiệp vụ commit, chưa publish | Event không vào nguồn | Atomic outbox hoặc protocol tương đương, reconciliation |
| Broker nhận, producer không nhận ack | Gửi lại record | Producer protocol + business event identity |
| Source xóa data trước replay | Mất khả năng đọc lại | Retention/catch-up và phát hiện missing range |
| Task lỗi trước sink commit | Tính lại công việc | Replayable input, deterministic transform |
| Sink ghi một phần batch | Partial effects | Transaction/staging/idempotent row writes |
| Sink commit, Spark chưa biết hoàn tất | Duplicate khi retry | Commit ledger/effect atomic hoặc idempotent effect |
| Spark đã tiến, downstream chưa đọc được | Visibility/consumer lag | Read contract, publication và serving metrics |
| Consumer tác động xong, chưa lưu tiến độ | Effect lặp ở consumer | Consumer transaction/idempotency |
| Checkpoint mới replay dữ liệu | Batch identity đổi | Generation plan + event identity/target rebuild |
| Schema/logic đổi giữa retry | Cùng identity khác nội dung | Version pin, migration và conflict detection |

Không một dòng được giải chỉ bằng “checkpoint bật”. Ma trận giúp xác định ranh giới nào đã được bao phủ và ranh giới nào chưa có protocol.

### 6.2. ACK không đồng nghĩa dữ liệu đúng nghiệp vụ

Một sink trả thành công có thể chỉ nói request được nhận, chưa chắc đã durable/visible theo contract consumer. Một database commit có thể durable nhưng reader đang xem replica lag hoặc cached view cũ.

Cần xác định:

```text
accepted
≠ durable commit
≠ atomic visibility
≠ downstream effect hoàn tất
```

Chọn điểm kết thúc của bảo đảm. Nếu scope kết thúc ở stock table committed, không gọi đó là đã giao tới báo cáo/notification bên ngoài nếu chưa kiểm tra.

### 6.3. Retry vô hạn không sửa lỗi vĩnh viễn

Conflict payload, schema không tương thích hoặc source range mất là lỗi cần policy, không phải transient lỗi có thể retry mãi để tự đúng.

Giữ raw input/diagnostic và phân loại retryable/non-retryable theo thiết kế. Nếu quarantine, việc đưa event vào quarantine phải có identity, status và reconciliation; không drop im lặng rồi tuyên bố xử lý đầy đủ.

Poison record có thể làm batch lặp thất bại. Chọn chính sách xử lý phải giữ đúng hợp đồng của sản phẩm dữ liệu và khả năng chạy lại.

### 6.4. Hai sink không tự một transaction

Giả sử callback ghi stock database và gửi notification:

```text
stock commit thành công
→ notification lỗi
→ callback retry
```

Idempotency stock không tự bảo đảm notification. Nếu stock table và outbox message cùng database transaction, relay notification có thể dùng outbox identity cho bước tiếp theo.

Nếu hai hệ không có transaction chung, xác định atomicity từng bên, reconciliation và semantics tạm thời. Không hứa “tất cả hoặc không gì” chỉ vì cùng batch_id.

Cache/persist batch_df có thể giảm computation lặp khi ghi hai sink. Nó không tạo atomic commit liên hệ.

## 7. Fixture: sáu events, bảy records, một retry

### 7.1. Hợp đồng nghiệp vụ

Kho bắt đầu bằng tồn bằng 0 cho SKU A/B/C trong phạm vi fixture. Events là các adjustment số nguyên đơn vị hàng:

- Một identity là `(producer_namespace, event_id)`.
- Namespace cố định `warehouse-A`.
- Event immutable: cùng identity phải có cùng SKU và delta.
- Delta âm/dương đều hợp lệ.
- Một event distinct được áp một lần vào stock.
- Không có constraint tồn không âm ở fixture để tập trung delivery/effect.
- Tất cả input hợp lệ; không watermark, không late-drop và không filter loại sự kiện.
- Output stock là tổng các unique events, không phải tổng raw records.

### 7.2. Dữ liệu và batch membership

Batch membership dưới đây được định nghĩa cho phân tích. Lab publish từng file ở hai lần chạy để kiểm soát nhóm dữ liệu.

| Batch | Source record | event_id | SKU | delta_units |
|---|---|---|---|---:|
| B0 | r01 | M01 | A | +10 |
| B0 | r02 | M02 | A | -3 |
| B0 | r03 | M03 | B | +5 |
| B0 | r04 | M02 | A | -3 |
| B1 | r05 | M04 | A | -2 |
| B1 | r06 | M05 | B | +4 |
| B1 | r07 | M06 | C | +7 |

r02/r04 là hai record của cùng event M02 và payload giống nhau. Không coi r04 là adjustment mới chỉ vì source coordinate khác.

Unique events cuối:

```text
A = +10 -3 -2 = 5
B = +5 +4     = 9
C = +7        = 7
Tổng          = 21 units
```

Có bảy records, sáu events distinct và sáu event effects mong muốn.

### 7.3. Nếu chỉ cộng mọi record một lần

B0 raw:

```text
A = 10 -3 -3 = 4
B = 5
tổng = 9
```

Sau B1:

```text
A = 4 -2 = 2
B = 5 +4 = 9
C = 7
tổng = 18
```

Mỗi source record có thể đã được engine xử lý “một lần” theo phạm vi transport, nhưng business stock vẫn sai vì producer duplicate M02.

Duplicate không luôn làm tổng tăng: ở đây lặp delta âm làm tồn thấp hơn đúng ba đơn vị.

### 7.4. Nếu callback B0 commit rồi bị retry không có bảo vệ

Lần đầu áp toàn B0 raw được A=4,B=5. Retry lại toàn B0 raw thêm A=4,B=5; sau B1:

```text
A = 4 +4 -2 = 6
B = 5 +5 +4 = 14
C = 7
tổng = 27
```

27 khác kết quả18 của “chỉ producer duplicate”, và cả hai đều khác business total21.

Không lấy một tổng gần đúng rồi suy loại lỗi. Cần IDs, batch attempts và sink ledger để biết effect nào lặp/mất.

### 7.5. Chỉ batch ledger vẫn chưa đủ

Nếu batch ledger atomic ngăn retry B0 nhưng không event ledger, B0 r02/r04 vẫn được cộng hai lần. Kết quả cuối vẫn A=2,B=9,C=7,total18.

Batch dedup xử lý failure C ở phần5.1, không tự xử lý identity duplication trong source.

### 7.6. Batch ledger kết hợp event ledger

B0 transaction lần đầu:

```text
M01 mới → A +=10
M02 mới → A -=3
M03 mới → B +=5
M02 đã có cùng payload → không áp lại

stock sau B0: A=7, B=5
event ledger: 3 rows
batch ledger: B0 committed
```

Sink đã commit, callback cố ý lỗi trước khi Spark ghi nhận completion. Retry B0 nhận ra batch đã committed, không thay stock.

B1 thêm M04/M05/M06:

```text
stock cuối: A=5, B=9, C=7
event ledger: 6 rows
batch ledger: 2 data batches committed trong fixture
```

Nếu không có batch shortcut nhưng event ledger/effect atomic đúng, retry B0 vẫn không áp lại ba events. Hai lớp có thể cùng hỗ trợ audit/performance, nhưng event identity mới là bảo vệ producer duplicate/replay theo nghiệp vụ ở ví dụ này.

### 7.7. Replay bằng generation mới

Một checkpoint mới có thể đánh số batch từ đầu và chia khác. Dùng lại event ledger với namespace/event_id ổn định khiến raw events đã áp không tăng stock lần nữa, nếu mục tiêu là tiếp tục cùng stock product.

Nhưng nếu mục tiêu là rebuild một stock table mới từ 0, nó cần ledger/target scope mới tương ứng. Dùng ledger cũ để bỏ mọi event rồi ghi vào stock rỗng tạo bảng sai bằng 0.

Thiết kế phải nêu rõ:

```text
resume cùng target
hay
rebuild target mới
hay
recompute theo logic mới và publish revision mới?
```

Không có một quy tắc “luôn giữ ledger” hoặc “luôn xóa ledger” đúng cho cả ba mục tiêu.


## 8. Lab local: sink commit xong rồi query thất bại

### 8.1. Phạm vi và những gì được kiểm tra

Lab sử dụng:

```text
File source replayable trong directory tạm
→ query stateless không lọc bỏ rows
→ foreachBatch
→ một SQLite database local
   [batch ledger + event ledger + stock trong cùng transaction]
```

Dữ liệu bị giới hạn tối đa bốn records/data batch của fixture. Callback thu dữ liệu nhỏ về driver để minh họa một transaction SQLite, không phải kiến trúc viết batch lớn.

SQLite cung cấp transaction atomic theo khả năng và giả định storage của nó; code dùng BEGIN/COMMIT/ROLLBACK explicit. [SQLite transactions](https://www.sqlite.org/lang_transaction.html), [tính chất atomic commit](https://www.sqlite.org/transactional.html).

Lab thử các tình huống:

1. M02 xuất hiện hai lần trong cùng file.
2. Sink commit B0 rồi callback cố ý ném lỗi.
3. Restart cùng checkpoint/generation retry B0.
4. Publish B1 rồi xử lý tiếp.
5. Replay raw events qua một generation khác bằng hàm sink.
6. Cùng event_id nhưng payload khác bị từ chối và không đổi stock.

Đây là failure simulation ở mức callback exception. Nó chưa thử power loss, database disk loss, distributed JDBC task commits hay Kafka retention.

### 8.2. Điều kiện môi trường và lifecycle

PySpark classic Spark 3.5.7, Java/Python tương thích và Python sqlite3 có SQLite từ 3.24 hỗ trợ UPSERT dùng trong code. [Cú pháp SQLite UPSERT](https://www.sqlite.org/lang_upsert.html).

Dùng process lab riêng. Không cần credential hoặc service ngoài. Code tạo các directory/database tạm do chính scope sở hữu và dọn sau khi query đã kết thúc/stop và connection đã đóng.

Không dùng một directory SQLite local ở driver làm sink bền vững của cluster production chỉ từ ví dụ này. Retention của dữ liệu/lifecycle ở đây cố ý hữu hạn.

### 8.3. Code đầy đủ

```python
import hashlib
import json
import sqlite3
import tempfile
from pathlib import Path

from pyspark.errors import StreamingQueryException
from pyspark.sql import SparkSession
from pyspark.sql.types import (
    StructType, StructField, StringType, LongType,
)

if sqlite3.sqlite_version_info < (3, 24, 0):
    raise RuntimeError("This lab needs SQLite UPSERT support")

spark = (
    SparkSession.builder
    .master("local[2]")
    .appName("lesson-end-to-end-effects")
    .config("spark.sql.shuffle.partitions", "4")
    .getOrCreate()
)

schema = StructType([
    StructField("producer_namespace", StringType(), True),
    StructField("event_id", StringType(), True),
    StructField("sku", StringType(), True),
    StructField("delta_units", LongType(), True),
])

first_records = [
    ("warehouse-A", "M01", "A", 10),
    ("warehouse-A", "M02", "A", -3),
    ("warehouse-A", "M03", "B", 5),
    ("warehouse-A", "M02", "A", -3),
]
second_records = [
    ("warehouse-A", "M04", "A", -2),
    ("warehouse-A", "M05", "B", 4),
    ("warehouse-A", "M06", "C", 7),
]


def initialize_database(database_path):
    connection = sqlite3.connect(database_path)
    try:
        connection.executescript("""
            CREATE TABLE event_ledger (
                producer_namespace TEXT NOT NULL,
                event_id TEXT NOT NULL,
                sku TEXT NOT NULL,
                delta_units INTEGER NOT NULL,
                PRIMARY KEY (producer_namespace, event_id)
            );

            CREATE TABLE stock (
                sku TEXT PRIMARY KEY,
                quantity INTEGER NOT NULL
            );

            CREATE TABLE batch_ledger (
                pipeline_generation TEXT NOT NULL,
                batch_id INTEGER NOT NULL,
                signature TEXT NOT NULL,
                PRIMARY KEY (pipeline_generation, batch_id)
            );
        """)
        connection.commit()
    finally:
        connection.close()


def canonical_records(records):
    checked = []
    for namespace, event_id, sku, delta in records:
        if (
            not namespace
            or not event_id
            or sku not in {"A", "B", "C"}
            or not isinstance(delta, int)
            or isinstance(delta, bool)
        ):
            raise ValueError("Invalid lab event")
        checked.append((namespace, event_id, sku, delta))
    return sorted(checked)


def apply_transaction(database_path, generation, batch_id, records):
    canonical = canonical_records(records)

    # Signature phục vụ nhận diện cùng batch trong fixture này.
    # Đây không phải chứng minh hash không collision cho mọi hệ thống.
    encoded = json.dumps(
        canonical, ensure_ascii=False, separators=(",", ":")
    ).encode("utf-8")
    signature = hashlib.sha256(encoded).hexdigest()

    connection = sqlite3.connect(
        database_path, isolation_level=None, timeout=10
    )
    inserted_events = 0
    try:
        connection.execute("BEGIN IMMEDIATE")

        previous_batch = connection.execute(
            """
            SELECT signature
            FROM batch_ledger
            WHERE pipeline_generation = ? AND batch_id = ?
            """,
            (generation, int(batch_id)),
        ).fetchone()

        if previous_batch is not None:
            if previous_batch[0] != signature:
                raise ValueError("Same batch identity has different content")
            connection.execute("COMMIT")
            return 0

        for namespace, event_id, sku, delta in canonical:
            previous_event = connection.execute(
                """
                SELECT sku, delta_units
                FROM event_ledger
                WHERE producer_namespace = ? AND event_id = ?
                """,
                (namespace, event_id),
            ).fetchone()

            if previous_event is not None:
                if previous_event != (sku, delta):
                    raise ValueError("Conflicting payload for event identity")
                continue

            connection.execute(
                """
                INSERT INTO event_ledger
                    (producer_namespace, event_id, sku, delta_units)
                VALUES (?, ?, ?, ?)
                """,
                (namespace, event_id, sku, delta),
            )

            connection.execute(
                """
                INSERT INTO stock (sku, quantity)
                VALUES (?, ?)
                ON CONFLICT(sku) DO UPDATE
                SET quantity = stock.quantity + excluded.quantity
                """,
                (sku, delta),
            )
            inserted_events += 1

        connection.execute(
            """
            INSERT INTO batch_ledger
                (pipeline_generation, batch_id, signature)
            VALUES (?, ?, ?)
            """,
            (generation, int(batch_id), signature),
        )

        # Event ledger, stock effects và batch ledger commit cùng nhau.
        connection.execute("COMMIT")
        return inserted_events

    except Exception:
        if connection.in_transaction:
            connection.execute("ROLLBACK")
        raise
    finally:
        connection.close()


def read_database(database_path):
    connection = sqlite3.connect(database_path)
    try:
        stock = dict(connection.execute(
            "SELECT sku, quantity FROM stock ORDER BY sku"
        ).fetchall())
        events = connection.execute(
            "SELECT COUNT(*) FROM event_ledger"
        ).fetchone()[0]
        batches = connection.execute(
            "SELECT COUNT(*) FROM batch_ledger"
        ).fetchone()[0]
        return stock, events, batches
    finally:
        connection.close()


def await_and_stop(query):
    try:
        if not query.awaitTermination(60):
            raise TimeoutError("Lab query did not finish within 60 seconds")
    finally:
        if query.isActive:
            query.stop()


with tempfile.TemporaryDirectory(prefix="delivery-effect-lab-") as root_dir:
    root = Path(root_dir)
    input_dir = root / "input"
    publish_dir = root / "publish"
    checkpoint_dir = root / "checkpoint"
    database_path = str(root / "sink.sqlite")
    input_dir.mkdir()
    publish_dir.mkdir()
    initialize_database(database_path)

    generation = "inventory-lab-g1"
    fault = {"armed": True}
    marker = "INJECTED_AFTER_SINK_COMMIT"

    def publish_file(filename, records):
        payload = [
            {
                "producer_namespace": namespace,
                "event_id": event_id,
                "sku": sku,
                "delta_units": delta,
            }
            for namespace, event_id, sku, delta in records
        ]
        temporary_file = publish_dir / (filename + ".tmp")
        final_file = input_dir / filename
        temporary_file.write_text(
            "\n".join(json.dumps(row) for row in payload) + "\n",
            encoding="utf-8",
        )
        # Local lab: publish nguyên file đã hoàn tất, tên mới.
        temporary_file.replace(final_file)

    def write_batch(batch_df, batch_id):
        # Guard chỉ dành query stateless và fixture nhỏ này.
        # Không collect batch lớn, không port mẫu đọc một phần
        # sang query stateful cần consume đầy đủ.
        selected = batch_df.select(
            "producer_namespace", "event_id", "sku", "delta_units"
        ).limit(101).collect()
        if len(selected) > 100:
            raise ValueError("Lab batch too large for driver transaction")

        records = [
            (
                row["producer_namespace"],
                row["event_id"],
                row["sku"],
                row["delta_units"],
            )
            for row in selected
        ]

        inserted = apply_transaction(
            database_path, generation, batch_id, records
        )

        # Lỗi xảy ra SAU database COMMIT, trước callback thành công.
        # Flag chỉ dùng để gây lỗi một lần trong process lab;
        # nó không phải ledger hay cơ chế bảo đảm dữ liệu.
        if inserted > 0 and fault["armed"]:
            fault["armed"] = False
            raise RuntimeError(marker)

    def start_query():
        events = (
            spark.readStream
            .schema(schema)
            .option("maxFilesPerTrigger", 1)
            .json(input_dir.as_uri())
        )
        return (
            events.writeStream
            .outputMode("append")
            .foreachBatch(write_batch)
            .option("checkpointLocation", checkpoint_dir.as_uri())
            .trigger(availableNow=True)
            .start()
        )

    # Lần đầu chỉ có file B0.
    publish_file("batch-0.json", first_records)

    saw_expected_failure = False
    first_query = start_query()
    try:
        await_and_stop(first_query)
    except StreamingQueryException as error:
        if marker not in str(error):
            raise
        saw_expected_failure = True

    assert saw_expected_failure
    stock, event_count, batch_count = read_database(database_path)
    assert stock == {"A": 7, "B": 5}
    assert event_count == 3
    assert batch_count == 1
    print("Sink committed even though query failed:", stock)

    # Restart: cùng input/logic/checkpoint/generation/sink.
    # B0 retry không áp delta lần nữa.
    resumed = start_query()
    await_and_stop(resumed)
    assert read_database(database_path) == (
        {"A": 7, "B": 5}, 3, 1
    )

    # Lúc này mới publish B1; processing bình thường.
    publish_file("batch-1.json", second_records)
    next_run = start_query()
    await_and_stop(next_run)

    expected_stock = {"A": 5, "B": 9, "C": 7}
    assert read_database(database_path) == (expected_stock, 6, 2)
    print("Final stock:", expected_stock)

    # Replay scope mới bằng sink function, không là streaming
    # checkpoint mới trong đoạn kiểm tra nhỏ này.
    inserted_on_replay = apply_transaction(
        database_path,
        "inventory-lab-replay-g2",
        0,
        first_records + second_records,
    )
    assert inserted_on_replay == 0
    assert read_database(database_path) == (expected_stock, 6, 3)

    # Cùng event identity nhưng payload khác phải rollback.
    before_conflict = read_database(database_path)
    try:
        apply_transaction(
            database_path,
            "inventory-lab-conflict-g3",
            0,
            [("warehouse-A", "M02", "A", -4)],
        )
    except ValueError as error:
        assert "Conflicting payload" in str(error)
    else:
        raise AssertionError("Expected conflicting event to fail")

    assert read_database(database_path) == before_conflict
    print("Replay and conflict checks passed")

    # Query/connection đã kết thúc trước cleanup directory tạm.
```

### 8.4. Đọc kết quả theo từng ranh giới

Sau lần đầu:

```text
Spark query: failed có chủ đích
SQLite: B0 transaction đã commit
stock: A7,B5
event ledger: 3
batch ledger: 1
```

Đây là bằng chứng trạng thái query failed không đồng nghĩa sink chưa có dữ liệu.

Sau restart:

```text
Spark xử lý lại batch chưa được ghi nhận hoàn tất
SQLite nhận ra cùng batch identity/signature đã commit
stock giữ A7,B5
```

Sau B1, stock là A5,B9,C7; event ledger sáu; batch ledger hai. Replay g2 tạo một batch ledger mới nhưng không thêm event effects, nên tổng batch ledger ba trong kiểm tra cuối.

Flag fault không nằm trong protocol tính đúng. Nếu một process thật chết và flag reset, protocol ledger vẫn là lớp chống effect lặp. Lab không tự chạy lại lỗi vô hạn khi restart process; nó chỉ tạo một exception có chủ đích trong cùng session để quan sát.

### 8.5. Code có gì khác một callback cộng trực tiếp?

Các điểm quyết định:

- Identity event không đổi khi có record duplicate.
- Namespace được giữ.
- Duplicate payload giống nhau không tạo effect mới.
- Conflict payload làm rollback.
- Ledger event, phép cộng và batch ledger cùng transaction SQLite.
- Batch ledger namespace dùng generation ổn định, không runId mỗi restart.
- Retry sau commit có cách nhận ra commit.
- Input/file/checkpoint và database sống đủ cho các lần restart của lab.
- Validation không lọc âm/null im lặng: input không hợp lệ gây lỗi trước commit.
- Replay và rebuild được phân biệt theo scope target/ledger.

Không có bước nào nói “Spark chắc chỉ gọi callback một lần”. Code chấp nhận việc callback có thể được gọi lại.

### 8.6. Giới hạn cần giữ trong kết luận

Code chưa kiểm tra:

- OS/power crash hoặc disk loss.
- Durability cấu hình storage thật.
- Database contention nhiều writers.
- Batch dữ liệu lớn và distributed JDBC partial commits.
- Retention nguồn hoặc checkpoint bị mất.
- Schema/logic upgrade và stateful query.
- Consumer đọc replica/serving cache.
- Ghi nhiều hệ ngoài.
- Ledger hết retention.
- Collision/identity contract của producer thật.

Timeout 60 giây chỉ là giới hạn chờ local lab, không phải SLA. Khi tự chạy, lỗi khác marker không được coi là failure simulation đã pass.

SQLite có một writer transaction tại một thời điểm theo cơ chế của nó. Một lab local thành công không chứng minh sink này phù hợp throughput production. Thiết kế lớn cần protocol/connector/resource tương ứng, không chỉ bỏ guard100 và collect nhiều hơn.

## 9. Kiểm tra bảo đảm bằng fault injection và đối soát

### 9.1. Viết mục tiêu có thể bác bỏ

Ví dụ cho fixture:

> Trong phạm vi source files còn bất biến, checkpoint và SQLite còn khả dụng, logic/identity không đổi và query được restart hoàn tất, mỗi event_id hợp lệ được áp delta một lần vào stock; retry sau sink commit không đổi stock, duplicate cùng nội dung không tạo effect mới và conflict làm lỗi rõ.

Phát biểu nêu điều kiện, đơn vị và kết quả. Nó không tuyên bố mọi dịch vụ đầu/cuối trên Internet đều exactly-once.

### 9.2. Chọn điểm lỗi trước khi chạy test

Một bộ thử có thể gồm:

| Điểm chèn lỗi | Bất biến cần kiểm tra |
|---|---|
| Trước transaction sink | Không có partial effect; restart áp đầy đủ |
| Giữa transaction trước commit | Ledger/effect cùng rollback |
| Ngay sau commit trước callback return | Retry không tăng/giảm lại stock |
| Sau callback return trước tiến độ bền được xác nhận | Recovery vẫn theo protocol, không lặp effect |
| Sau một task/partition sink đã commit ở thiết kế phân tán | Partial writes được hoàn tất/nhận diện đúng |
| Trong consumer sau effect trước progress | Consumer retry idempotent |
| Khi event duplicate ở batch sau | Event ledger/horizon policy đúng |
| Khi payload cùng ID khác nội dung | Conflict được phát hiện |
| Sau migration/checkpoint mới | Replay/rebuild đúng target/generation |
| Khi ledger/source retention vượt horizon | Behavior khớp policy, không hứa bảo đảm ngoài phạm vi |

Chọn lab/staging có phạm vi, không gây lỗi tùy ý lên dữ liệu/hệ thống dùng chung. Mục đích là tạo bằng chứng review được, không chỉ thấy query tự restart.

### 9.3. Assert dữ liệu, không chỉ trạng thái process

Các assert phù hợp fixture:

```text
7 raw records thuộc phạm vi
6 business event identities
payload mỗi identity đúng
stock A5,B9,C7
sum21
event ledger6
retry cùng batch không thêm effect/ledger batch
replay generation mới không thêm event effect vào cùng target
conflict không đổi dữ liệu
```

Trong hệ lớn, dùng reconciliation phân tán theo event/business key và phạm vi nguồn. Giữ thông tin excluded/quarantined/corrected để giải thích chênh lệch.

Một bài test chỉ assert query.isActive hoặc no exception không chứng minh dữ liệu đầy đủ/không lặp. Một bài chỉ assert SUM toàn hệ có thể bỏ qua sai SKU.

### 9.4. Coverage của thử nghiệm phải được công bố

Một lần exception sau SQLite commit chứng minh cơ chế cho đường lỗi đã tạo trong local lab. Nó chưa chứng minh mọi crash boundary trong một connector khác.

Ghi:

- Runtime/connector/database versions và cấu hình.
- Source range, schema, logic revision.
- Điểm lỗi đã tạo và cách xác nhận lỗi xảy ra.
- Checkpoint/ledger/target generation.
- Expected và actual effects.
- Các boundaries chưa test.
- Retention/failure assumptions.
- Reconciliation và cleanup.

Không biến “đã fault test” thành một nhãn vô điều kiện. Khi connector/query/resource model đổi, đánh giá evidence còn áp dụng tới đâu.

## 10. Consumer cuối vẫn có thể phá bảo đảm

### 10.1. Giao message không bằng áp dụng effect

Giả sử Spark phát stock update ra Kafka, consumer cập nhật một hệ khác rồi commit tiến độ.

Nếu consumer update thành công nhưng chết trước lưu progress, message được đọc lại. Consumer cần transaction/idempotency của chính nó.

Exactly-once ở một hop không tự truyền thành thuộc tính bắc cầu qua mọi hop. Xác định effect cuối cùng mà người dùng quan sát.

### 10.2. Upsert cần version và thứ tự

Một stream phát:

```text
A quantity5 version42
A quantity7 version41  đến sau
```

UPSERT chỉ theo sku không có version guard có thể đưa stock về7 cũ. Lặp cùng message có thể idempotent, nhưng out-of-order vẫn sai.

Một protocol có thể chỉ nhận version lớn hơn hiện có hoặc dùng log/snapshot semantics khác phù hợp. Version phải có ý nghĩa tổng thứ tự/so sánh theo key đúng contract; không tự dùng processing timestamp không ổn định để thay business revision.

Nếu nhiều partition/producer cập nhật cùng key, phải xác định thứ tự/commutativity hoặc concurrency rule. Stable event dedup không tự giải mọi race điều chỉnh state.

### 10.3. Visibility và publication

Một snapshot có thể được ghi qua nhiều files/partitions. Reader thấy một phần trước khi publish là vấn đề atomic visibility, dù từng row không duplicate.

Có thể cần transaction table format, versioned directory/manifest hoặc publication marker được consumer tuân thủ. Chọn khả năng storage/connector thật, không chỉ đặt tên thư mục “final”.

Một báo cáo cache/replica có thể còn số cũ sau commit. Đo source→sink durable và sink→consumer freshness riêng nếu sản phẩm yêu cầu cả hai.

### 10.4. Chỉnh sửa/rollback phải có protocol

Exactly-once không nghĩa dữ liệu không bao giờ sửa. Một event sai cần correction; một logic bug cần rebuild.

Điều cần tránh là cùng identity bị diễn giải hai cách mà không version/correction trail. Giữ quan hệ giữa raw, applied event, correction và output revision để đối soát.

Nếu xóa một ledger row mà không đảo effect, replay có thể áp event lần nữa. Nếu xóa stock mà giữ ledger, replay có thể không dựng lại được. Retention/cleanup phải tính quan hệ dữ liệu, không chỉ tiết kiệm storage.


## 11. Replay, retention và migration là một phần của bảo đảm

### 11.1. Horizon dedup phải bao phủ những lần xuất hiện lại được hứa hỗ trợ

Một hệ có:

```text
Kafka source giữ30 ngày
Raw archive cho phép replay90 ngày
Event ledger chỉ giữ7 ngày
Business contract: replay90 ngày không áp lại event vào stock hiện tại
```

Các điều kiện không khớp. Một event đã bị ledger xóa sau7 ngày có thể được replay từ raw ngày80 và bị áp lại.

Không chỉ nhìn Kafka retention để chọn ledger retention nếu còn đường replay khác. Cũng không cộng30+90+7 như một công thức horizon.

Xác định event có thể xuất hiện lại từ mọi đường nào, trong bao lâu, với target nào. Sau đó chọn:

- Giữ identity đủ horizon và tài nguyên đáp ứng.
- Giới hạn replay vào target hiện tại.
- Rebuild sang target/ledger generation mới.
- Dùng snapshot/cutoff/reconciliation protocol khác.
- Công bố rõ bảo đảm chỉ trong horizon hẹp hơn.

Exactly-once effect ngoài horizon cần evidence/cơ chế khác, không chỉ câu “đa số duplicate tới sớm”.

### 11.2. Retention ledger có chi phí thực

Một identity ledger mỗi event có thể rất lớn. Ngoài payload còn có index, version/audit, replication/backup và cleanup.

Các lựa chọn thiết kế có thể gồm key/payload fingerprint phù hợp, partition theo thời gian/namespace, archive ledger hoặc snapshot-based processing. Mỗi cách thay đổi khả năng kiểm tra conflict và replay.

Không xóa history để tăng throughput mà không xem event nào có thể trở lại. Không chỉ giữ hash payload nếu còn cần giải thích correction và business audit theo yêu cầu.

### 11.3. Resume cùng checkpoint

Resume giả định source/sink/query/state identity tương thích và các artifacts cần thiết còn sẵn.

Cần kiểm tra:

```text
checkpoint còn đúng
source range còn replay được
state schema/config tương thích
sink ledger/target chưa bị reset riêng
generation mapping còn ổn định
logic/reference data đáp ứng retry contract
```

Đổi startingOffsets không là cách tua lại query Kafka đang resume cùng checkpoint; điểm bắt đầu mới áp dụng theo source semantics của query mới. [Kafka source và điểm bắt đầu](https://spark.apache.org/docs/3.5.7/structured-streaming-kafka-integration.html#reading-data-from-kafka).

Nếu cần backfill, thiết kế riêng phạm vi/start/end/cutover và target identity; không sửa checkpoint nội bộ thủ công để nhảy offset.

### 11.4. Rebuild không giống tiếp tục ghi target hiện tại

Ba mục tiêu:

| Mục tiêu | Target/ledger policy cần rõ |
|---|---|
| Khôi phục query sau lỗi, tiếp tục cùng stock | Giữ checkpoint/generation/ledger tương thích |
| Replay dữ liệu vào cùng stock để bù event thiếu | Event identity ngăn áp lại, chỉ event chưa có tạo effect theo contract |
| Dựng stock revision mới từ0 | Target và ledger scope mới hoặc cơ chế rebuild từ event ledger rõ ràng |

Nếu rebuild thay đổi logic, output revision mới cần đối soát và publication. Không đánh dấu mọi event cũ đã xử lý trong target mới chỉ vì chúng có ledger ở target cũ.

Ngược lại, xóa ledger của target hiện tại để “cho replay chạy” có thể nhân effect. Luôn nối identity của product/target với ledger.

### 11.5. Schema và ý nghĩa event phải được version

Một schema thêm field không nhất thiết đổi effect. Một thay đổi ý nghĩa đơn vị từ gói sang chiếc có thể đổi effect dù field vẫn LongType.

Ghi schema/business version và đơn vị. Canonical payload/signature cần dùng cùng quy tắc giữa retry và replay.

Nếu sửa cách tính delta của event cũ, có thể cần migration/correction chứ không phải retry cùng batch. Không coi cùng event_id nhưng payload khác là duplicate vô hại.

Query stateful còn cần compatibility của state/checkpoint; lab stateless không chứng minh mọi migration aggregate/join đều an toàn.

### 11.6. Phân biệt safety và liveness trong vận hành

Hai câu hỏi khác nhau:

- **Safety:** Không có effect sai/lặp/mất ngoài contract khi protocol chạy qua các boundary đã nêu.
- **Liveness:** Với điều kiện tài nguyên/phục hồi đáp ứng, events cuối cùng được hoàn tất thay vì mắc kẹt mãi.

Một sink cứ từ chối conflict và không commit gì mới có thể giữ safety cho stock nhưng chưa đáp ứng xử lý event mới liên tục. Cần policy điều tra/quarantine/correction rõ để tiến triển.

Một query chạy rất nhanh nhưng drop missing offsets hoặc invalid events ngoài policy có thể có liveness bề ngoài và safety/completeness sai.

Đánh giá cả hai bằng freshness/backlog/error/reconciliation, không chỉ “không duplicate”.

## 12. Viết một tuyên bố bảo đảm có thể review

### 12.1. Mẫu tối thiểu

```text
Phạm vi:
  từ transaction/nguồn nào
  đến durable effect/consumer nào

Đơn vị:
  transport record / business event / version / batch

Điều kiện:
  source replay/retention
  checkpoint và state
  determinism/reference version
  sink transaction/idempotency
  identity namespace/generation
  retention và cleanup

Lỗi được bao phủ:
  task/driver/network/partial write/retry boundaries cụ thể

Kết quả:
  effect cuối và atomic visibility người dùng quan sát

Ngoài phạm vi:
  producer loss, storage loss, replay quá horizon,
  late-data drop, sink/consumer khác chưa có protocol

Bằng chứng:
  fixture, fault cases, reconciliation, versions
```

Điền được mẫu này hữu ích hơn câu “Spark exactly-once”. Nó cho reviewer biết cần hỏi đâu và thay đổi nào làm evidence hết áp dụng.

### 12.2. Tuyên bố phù hợp cho lab

Ví dụ:

> Với input files bất biến, cùng checkpoint/generation và SQLite còn khả dụng, khi query restart hoàn tất, transaction sink áp mỗi identity warehouse-A/event_id hợp lệ một lần vào stock. Duplicate cùng payload không tạo effect mới; retry sau commit không đổi tồn; conflict payload được rollback và báo lỗi. Lab xác minh exception sau commit trong local mode, chưa kiểm tra crash storage hoặc writer phân tán.

Tuyên bố này không nói producer outbox đã được xây, Kafka đã được thử hay notification cuối đã được giao. Các phần đó chưa nằm trong code.

### 12.3. Những câu thường vượt bằng chứng

| Tuyên bố | Điều còn thiếu |
|---|---|
| Có checkpoint nên mọi sink exactly-once | Sink commit/retry/idempotency và scope |
| NumInputRows đúng nên business events đầy đủ | Duplicate/invalid/late/correction và IDs |
| foreachBatch có batch_id nên không duplicate | Transaction data+ledger và generation |
| UPSERT là idempotent | Câu update, version/order và payload conflict |
| Kafka key bảo đảm một message/key | Log có nhiều versions/retry và consumer semantics |
| Query failed nên sink chưa có data | Điểm commit và lost acknowledgement |
| Query success nên dashboard đúng ngay | Serving visibility/lag và business validation |
| Ledger7 ngày là đủ vì query thường restart trong1 giờ | Manual replay/producer duplicate/retention khác |
| Rebuild target rỗng dùng ledger cũ sẽ nhanh và đúng | Effect/ledger scope tương ứng target mới |
| Test restart một lần chứng minh mọi lỗi | Fault coverage và assumptions |

Mục tiêu không phải né mọi tuyên bố mạnh. Mục tiêu là phát biểu mạnh đúng trong phạm vi đã có protocol và evidence.

### 12.4. Evidence vận hành nên liên kết được

Giữ các liên kết:

```text
source range/coordinates
↔ business event identities/payload versions
↔ query/checkpoint/generation/batch attempts
↔ sink transaction/ledger commits
↔ target revision/effects
↔ consumer application/progress nếu nằm trong scope
```

Đừng log toàn payload nhạy cảm chỉ để có evidence. Lưu metadata/hash/keys phù hợp với yêu cầu đối soát và chính sách dữ liệu; vẫn cần cách truy xuất raw được quản lý khi điều tra.

Metric nên phân biệt accepted records, unique events, skipped duplicate, conflicts, quarantined, applied effects, committed batches, retries và consumer lag. Không gộp mọi skip thành “đã xử lý thành công”.

### 12.5. Dừng ở kết luận chưa biết khi thiếu coverage

Nếu chỉ có engine progress mà không truy cập sink ledger/transaction logs, kết luận có thể là:

> Đã xác nhận input range và query completion; chưa xác minh duplicate/missing effects tại sink.

Nếu chỉ có sink totals mà không có event IDs, chưa đủ chứng minh từng event đúng. Nếu không có nguồn raw sau retention, một số phần completeness có thể không tái dựng được.

Ghi giới hạn cụ thể và bước bổ sung để giải quyết, thay vì điền số0 hoặc giả định không có lỗi.

## 13. Bài tập tự làm

Bài1–5 dùng fixture sáu events; bài6–8 có tình huống riêng. Các biến thể độc lập, không cộng dồn trừ khi đề yêu cầu.

### Bài1 — Xác định đơn vị bảo đảm

Fixture có bảy records r01–r07, M02 xuất hiện ở r02/r04.

1. Có bao nhiêu business events distinct?
2. Đọc mỗi record đúng một lần có đủ để stock đúng không?
3. Nếu B0 được chạy hai lần còn B1 một lần, có bao nhiêu lần xử lý record trong mô hình?
4. Nhiều lần execution có bắt buộc đồng nghĩa effect lặp không?

### Bài2 — Tính các kết quả sai và đúng

Tính A/B/C/tổng cho từng phương án:

1. Cộng mọi raw record, B0/B1 mỗi batch một lần.
2. Cộng mọi raw record, B0 bị áp hai lần rồi B1 một lần.
3. Batch ledger atomic ngăn retry nhưng không event dedup.
4. Event ledger/effect atomic theo hợp đồng, cùng batch ledger đúng.

Giải thích vì sao duplicate delta âm có thể làm tổng thấp hơn đúng.

### Bài3 — Hai transaction tách rời

Một implementation:

```text
Transaction1: ghi event ledger M02 rồi COMMIT
Transaction2: stock[A] += -3 rồi COMMIT
```

1. Lỗi giữa hai transaction gây điều gì khi retry bỏ event đã có ledger?
2. Nếu đảo thứ tự effect rồi ledger, lỗi giữa chúng gây điều gì?
3. Đưa cả hai vào cùng Python function đã đủ atomic chưa?
4. Nêu protocol tối thiểu của fixture để sửa.

### Bài4 — Batch identity và payload conflict

1. Vì sao không dùng runId thay generation ổn định trong batch ledger?
2. Hai query mới cùng batch_id0 có được coi cùng batch toàn cục không?
3. Cùng warehouse-A/M02 nhưng delta -4 thay -3 phải xử lý thế nào theo hợp đồng bài?
4. Chỉ batch ledger có chống được duplicate M02 ở một batch khác không?

### Bài5 — Đọc lab sau lỗi

Sau callback exception có marker:

```text
stock A7,B5
event ledger3
batch ledger1
Spark query failed
```

1. Có mâu thuẫn không?
2. Restart cùng checkpoint/generation/sink cần giữ stock thế nào sau retry B0?
3. Sau B1, event/batch ledger và stock là gì?
4. Replay g2 trong lab làm batch ledger tăng nhưng vì sao stock không đổi?
5. Code đã chứng minh power-failure durability của hạ tầng production chưa?

### Bài6 — Retention và rebuild

Source Kafka giữ30 ngày, raw archive cho replay90 ngày, event ledger giữ7 ngày. Business contract hứa replay90 ngày vào cùng target không áp lại events.

1. Thiết kế đã đủ chưa?
2. Một duplicate từ ngày80 được replay sau khi ledger đã xóa có rủi ro gì?
3. Nếu dựng target mới từ0 nhưng dùng ledger cũ để bỏ mọi event, kết quả có thể thế nào?
4. Nêu hai hướng điều chỉnh hợp đồng/thiết kế.

### Bài7 — Consumer và version

Spark phát hai replacement messages cho SKU A:

```text
quantity5 version42
quantity7 version41 tới sau
```

Consumer UPSERT chỉ theo SKU, ghi giá trị nhận sau cùng.

1. Retry cùng message có thể idempotent nhưng kết quả vẫn sai vì sao?
2. Cần thêm contract gì?
3. Nếu consumer gửi email rồi chết trước lưu tiến độ, engine exactly-once có tự ngăn email lặp không?
4. Outbox/idempotency cần đặt ở phạm vi nào?

### Bài8 — Đánh giá một tuyên bố

Một nhóm nói: “Spark đã có checkpoint, callback gọi JDBC writer và Kafka producer, nên cả database và topic đều exactly-once. Một transaction mở ở driver bao trùm tất cả tasks. Query success nghĩa dashboard nhìn thấy ngay. Đã thử kill driver một lần nên mọi lỗi đều được bao phủ.”

Chỉ ra ít nhất bốn chỗ vượt bằng chứng. Viết một tuyên bố hẹp hơn và nêu ba loại evidence cần bổ sung để mở rộng phạm vi.

## 14. Hướng dẫn tự đối chiếu

### Bài1

Có sáu business events distinct, vì M02 là một identity có hai record cùng payload.

Đọc bảy records một lần vẫn có thể áp M02 hai lần nếu không có business dedup; transport coverage không đủ.

B0 có bốn records, chạy hai lần; B1 có ba: `4×2+3=11` record-processing occurrences trong mô hình. Không coi con số này là metric bắt buộc mọi UI phải công bố theo cùng scope.

Execution11 không bắt buộc effect11. Protocol idempotent có thể chỉ áp sáu business effects đúng.

### Bài2

| Phương án | A | B | C | Tổng |
|---|---:|---:|---:|---:|
| Raw mỗi batch một lần | 2 | 9 | 7 | 18 |
| Raw B0 hai lần, B1 một lần | 6 | 14 | 7 | 27 |
| Chỉ batch dedup, không event dedup | 2 | 9 | 7 | 18 |
| Event identity + effect atomic đúng | 5 | 9 | 7 | 21 |

M02=-3 bị lặp làm tổng giảm thêm3, không tăng. Duplicate cần được đánh giá theo effect, không chỉ “rowcount phình”.

### Bài3

Ledger trước/effect sau: lỗi giữa hai transaction khiến retry thấy ledger rồi bỏ, effect -3 chưa được áp; tồn cao hơn đúng3 đơn vị trong phạm vi event đó.

Effect trước/ledger sau: lỗi giữa chúng khiến retry không thấy ledger và áp thêm -3; tồn thấp hơn đúng3.

Một function không tự gộp transaction/connection/storage systems. Fixture cần event insert và stock delta cùng atomic transaction, kiểm tra cùng identity/payload và commit ledger thích hợp. Nếu dùng writer phân tán, cần protocol tương ứng thay vì giả định driver transaction bao trùm tasks.

### Bài4

RunId thay mỗi start/restart, nên retry có namespace mới và không nhận ra batch cũ đã commit. Generation dùng cho ledger phải ổn định trong lifecycle đã định.

Batch_id0 ở hai query/checkpoint mới không là cùng batch toàn cục. Cần namespace mapping và target contract.

M02 delta -4 là conflict immutable identity; lab rollback/báo lỗi, không âm thầm bỏ/update. Correction cần identity/version được thiết kế riêng.

Batch ledger không ngăn cùng event xuất hiện ở batch_id khác. Event ledger/horizon hoặc cơ chế tương đương mới giải phần đó.

### Bài5

Không mâu thuẫn: sink commit có trước callback exception. Query failed không đảo transaction đã commit.

Retry B0 phải giữ A7,B5 và ledger counts3/1. Sau B1: stock A5,B9,C7; event ledger6; data-batch ledger2.

Replay g2 có batch identity mới nên thêm batch ledger, nhưng event identities đã có cùng payload nên không thêm delta; stock giữ nguyên. Sau kiểm tra replay, batch ledger tổng3 trong lab.

Code chưa chứng minh power loss, disk loss hay production durability. Nó kiểm tra exception sau sink commit trong local environment với transaction SQLite theo assumptions đã nêu.

### Bài6

Thiết kế không đủ cho hứa replay90 ngày vào cùng target: ledger7 ngày không bao phủ đường raw replay90 ngày.

Khi identity bị xóa, event cũ có thể trông như mới và tạo effect lần nữa. Target mới rỗng dùng ledger cũ để skip events có thể không được dựng dữ liệu, thậm chí giữ bằng0.

Có thể tăng/đổi cơ chế identity retention phù hợp replay horizon; giới hạn replay vào target hiện tại; hoặc rebuild sang target/ledger scope mới rồi đối soát/cutover. Mục tiêu và retention phải nhất quán, không chỉ chọn một số ngày thuận tiện.

### Bài7

Idempotent lặp cùng message không giải out-of-order: version41 tới sau42 có thể ghi đè stock5 mới bằng7 cũ.

Cần version/order contract theo key và quy tắc chỉ nhận revision hợp lệ hoặc cơ chế log/snapshot khác phù hợp. Không tự dùng processing time không ổn định thay version nghiệp vụ.

Email có thể lặp khi consumer đã gửi nhưng chưa lưu progress. Engine ở hop trước không tự chặn side effect đó.

Idempotency/result lookup phải được hỗ trợ ở API/effect receiver hoặc consumer transaction/outbox protocol trong scope có thể commit. Outbox không thể thu hồi một email đã gửi; relay/receiver vẫn cần semantics phù hợp.

### Bài8

Các chỗ vượt evidence gồm:

- Checkpoint không tự bao phủ JDBC/Kafka side effects.
- JDBC tasks có connection/commit riêng, không mặc định thuộc driver transaction.
- Kafka sink/producer semantics cần xét đúng connector/protocol, không suy global exactly-once.
- Database và topic không tự atomic với nhau.
- Query success không bảo đảm serving/dashboard visibility tức thì.
- Một kill-driver test không bao phủ mọi partial-write/commit/retention/consumer boundary.

Một phát biểu hẹp hơn:

> Đã quan sát query khôi phục tiến độ từ checkpoint sau một lần driver termination trong cấu hình đã ghi. Chưa xác minh effect dedup/atomicity của database, topic và dashboard trên mọi ranh giới lỗi.

Evidence bổ sung có thể gồm transaction/staging/idempotency protocol của sink; fault matrix cho partial commit/lost acknowledgement/multi-sink; event-level reconciliation với source ranges và consumer version/visibility checks.

## 15. Đánh giá theo effect mà người dùng nhận được

Một review end-to-end nên nối được:

```text
Sự kiện phát sinh có được ghi bền không?
Nguồn có giữ và replay được phạm vi cần không?
Engine có khôi phục cùng input/state/logic không?
Sink có commit effect an toàn khi thử lại không?
Identity và ledger còn sống trong horizon đã hứa không?
Consumer có áp đúng version/effect và nhìn thấy dữ liệu đã publish không?
Các lỗi và chênh lệch có đối soát được theo IDs không?
```

Trong fixture điều chỉnh kho, số lần callback chạy không phải kết luận cuối. Kết luận nằm ở sáu event identities đúng payload, stock A5/B9/C7 và protocol không áp lại effect sau retry. Cách đánh giá đó giúp bảo đảm xử lý có phạm vi rõ từ nguồn tới đích, thay vì dừng ở nhãn của engine.
