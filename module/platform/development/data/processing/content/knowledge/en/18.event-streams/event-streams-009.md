# Dữ liệu tham chiếu thay đổi trong lúc luồng đang chạy

Trong **DATA_PROCESSING**, một luồng sự kiện thường cần được **làm giàu** (*enrichment*) bằng dữ liệu tham chiếu: tra giá sản phẩm khi nhận đơn hàng, tìm hạng thành viên của khách hàng, ánh xạ thiết bị sang khu vực, đọc tỷ giá khi thanh toán hoặc lấy cấu hình áp dụng cho một loại sự kiện. Với batch hữu hạn, người thiết kế có thể chọn một snapshot tham chiếu đã chốt. Với **streaming chạy liên tục**, dữ liệu tham chiếu có thể thay đổi **ngay khi** các sự kiện đang được xử lý.

Đây không chỉ là bài toán làm mới cache. Cùng một sự kiện có thể nhận **hai kết quả khác nhau** tùy ta tra phiên bản tham chiếu mới nhất, phiên bản có hiệu lực tại thời điểm sự kiện, hay phiên bản mà hệ thống **đã biết tại thời điểm chốt báo cáo**. Khi tham chiếu tới muộn, bị sửa hồi tố hoặc bị xóa, pipeline còn phải quyết định **giữ nguyên, cập nhật, thu hồi hay tính lại** kết quả đã công bố.

Bài thuộc chương **Luồng sự kiện** này hướng dẫn quản lý tham chiếu động khi chuẩn hóa, lọc, biến đổi, join, gom nhóm và tổng hợp bằng **Java Collections và Stream API**; đồng thời giải quyết vấn đề thời gian, trạng thái, watermark, CDC, backpressure, checkpoint, replay và tính đúng của batch, micro-batch và hệ phân tán.

## 1. Ví dụ xuyên suốt: giá thay đổi giữa lúc xử lý đơn

Giả sử cần gắn **đơn giá có hiệu lực lúc đặt hàng** cho sự kiện đơn. Các mốc hiển thị theo giờ Việt Nam trong cùng ngày:

| Tham chiếu | Có hiệu lực từ | Giá P1 | Thời điểm hệ thống biết |
|---|---|---:|---|
| Giá ban đầu | 10:00 | 100 | 10:00 |
| Tăng giá | 10:05 | 120 | 10:05 |
| Sửa hồi tố | **10:02** | **110** | **10:08** |

Sự kiện đơn:

| Event | Event time | Thời điểm consumer nhận | Số lượng |
|---|---|---|---:|
| O1 | 10:03 | 10:06 | 2 |
| O2 | 10:06 | 10:06 | 1 |

Nếu worker tại 10:06 chỉ lấy **giá hiện tại = 120**, nó tính O1 thành 240. Nhưng theo lịch sử **có hiệu lực tại event time**, trước khi nhận bản sửa hồi tố, O1 dùng giá 100 và có tổng 200. O2 dùng giá 120 và có tổng 120.

Đến 10:08, nguồn công bố một bản sửa có hiệu lực **từ 10:02**. Nếu nghiệp vụ cho phép cập nhật lịch sử, O1 phải được **sửa từ 200 thành 220**, còn O2 vẫn 120. Nếu báo cáo đã được đóng theo “những gì biết được lúc 10:06”, kết quả 200 của phiên bản báo cáo cũ có thể phải được **giữ nguyên**, còn một phiên bản báo cáo **điều chỉnh** mới công bố 220.

Hai kết quả 200 và 220 không thể so đúng/sai chỉ bằng giá trị số; phải biết rõ **thời gian hiệu lực, thời gian ghi nhận, phiên bản dữ liệu và chính sách chốt báo cáo**.

### Bốn trục thời gian liên quan

~~~text
10:00       10:02      10:03      10:05    10:06       10:08
 |------------|----------|----------|--------|-----------|
 Giá 100                O1         Giá 120  Xử lý O1  Biết sửa
                                   O2      + O2      giá 110
       \_______________________________________/
           Bản sửa hồi tố áp dụng cho [10:02,10:05)

Event time    : lúc đơn thực sự phát sinh
Valid time    : lúc giá có hiệu lực trong nghiệp vụ
Knowledge time: lúc hệ nguồn/hệ thống biết phiên bản giá
Processing time: lúc consumer thực sự xử lý sự kiện
~~~

**Kết luận đầu tiên:** thay đổi tham chiếu là một sự kiện đầu vào riêng của pipeline, không phải chỉ là thao tác ghi đè một Map tại thời điểm bất kỳ.

## 2. Ba ngữ nghĩa enrichment phải phân biệt

| Ngữ nghĩa | Chọn tham chiếu theo | Trường hợp sử dụng | Rủi ro |
|---|---|---|---|
| **Latest-at-processing-time** | Giá trị worker đang thấy khi lookup | Hiển thị tên sản phẩm hiện hành | Replay cùng fact ở thời điểm khác có thể ra kết quả khác |
| **Valid-time as-of** | Phiên bản có hiệu lực tại `fact.occurredAt` | Giá khi đơn được tạo, cấu hình khi giao dịch xảy ra | Cần lịch sử, bản sửa hồi tố có thể yêu cầu correction |
| **As-known-at snapshot** | Lịch sử được ghi nhận trước một mốc/version cụ thể | Tái lập báo cáo đã chốt, kiểm toán “lúc đó biết gì?” | Cần lưu history theo thời gian ghi nhận |

**Latest-at-processing-time** không tự trở thành temporal join chỉ vì nguồn là một bảng cập nhật liên tục. Một `Map<ProductKey,Price>` chỉ giữ giá mới nhất không đủ để xác định giá hợp lệ ở thời điểm trong quá khứ.

**Valid-time as-of** trả lời: “Theo lịch sử hiện đã biết, tại thời điểm đơn tạo thì giá nào có hiệu lực?”. **As-known-at** trả lời thêm: “Tại lúc chốt báo cáo, hệ thống biết những phiên bản lịch sử nào?”. Một báo cáo tài chính có thể cần cả hai chiều.

### Hợp đồng tối thiểu trước khi chọn kiến trúc

- **Khóa tương quan:** `(tenantId,productId)` hay chỉ `productId`? ID có duy nhất toàn cục không?
- **Thời gian tra cứu:** `occurredAt`, `ingestedAt`, `processingTime` hay mốc snapshot?
- **Khả năng thay đổi hồi tố:** nguồn được sửa một thời điểm quá khứ trong bao lâu?
- **Cardinality:** một fact được phép khớp 0, 1 hay nhiều reference?
- **Tính cuối cùng:** lúc nào output là `PROVISIONAL` hoặc `FINAL`?
- **Khi thiếu ref:** chờ, quarantine, không ghép, dùng fallback có nhãn hay từ chối?
- **Khi tham chiếu đổi:** cập nhật output, phát correction, tạo báo cáo phiên bản mới hay giữ nguyên?
- **Checkpoint/replay:** cần lưu những position, version và kết quả nào để tái xử lý không trùng?

Không có một chính sách đúng cho mọi trường hợp. Đổi tên hiển thị của sản phẩm có thể cho phép latest; thay giá thanh toán thường cần chính sách lịch sử và kiểm toán chặt hơn.

## 3. Dữ liệu tham chiếu có nhiều mức độ động

| Loại | Ví dụ | Cách triển khai thường gặp |
|---|---|---|
| Hầu như bất biến | Danh mục đơn vị đo hoặc quốc gia | Snapshot có version, nâng cấp có kế hoạch |
| Thay đổi chậm (*SCD*) | Tên sản phẩm, hạng khách hàng | Cache/CDC, lịch sử valid-time |
| Thay đổi thường xuyên | Trạng thái thiết bị, hạn mức | Keyed state/CDC, freshness SLA |
| Nhạy về thời điểm | Tỷ giá, giá, luật gian lận | Event-time semantics, version, audit |
| Có thể bị xóa | Khách hàng/sản phẩm bị vô hiệu hóa | Tombstone, thời gian hiệu lực và chính sách retention |

Cần phân biệt **đổi thuộc tính chỉ để hiển thị** với **đổi dữ liệu tác động phép tính**. Nếu tên sản phẩm đổi, nhiều báo cáo có thể chỉ cập nhật nhãn. Nếu đơn giá đổi hồi tố, giá trị số đã được tính và tổng hợp có thể cần sửa.

Đừng dùng một cache TTL như nhau cho danh mục ít đổi, tồn kho và dữ liệu định giá giao dịch. Tính đúng phụ thuộc trực tiếp vào độ mới và ý nghĩa nghiệp vụ của reference.

## 4. Khóa join và ranh giới tenant phải đúng

Một fact và một bản giá có cấu trúc:

~~~text
Order:
  tenantId, productId, eventId, occurredAt, quantity

PriceReference:
  tenantId, productId, validFrom, validTo, price, revision
~~~

Điều kiện cùng thực thể tham chiếu:

~~~text
order.tenantId = price.tenantId
AND order.productId = price.productId
~~~

Điều kiện thời gian:

~~~text
price.validFrom <= order.occurredAt
AND (price.validTo is open OR order.occurredAt < price.validTo)
~~~

Nếu `productId=P1` chỉ duy nhất trong một tenant, bỏ `tenantId` khỏi khóa có thể ghép đơn của tenant A với bảng giá tenant B. Đây có thể là lỗi phân cách dữ liệu nghiêm trọng, không chỉ là lỗi số liệu.

Cần kiểm tra:

1. Key được normalize theo schema thống nhất chưa? Có thể có khác biệt chữ hoa/dấu cách/encoding không?
2. Giá trị `null` hoặc thiếu có được định tuyến riêng, thay vì bị ghép vào một nhóm `null`?
3. Bản ghi ref có thể tồn tại trong hai khoảng hiệu lực chồng nhau không?
4. Có thể tìm được **đúng một** phiên bản hợp lệ tại thời điểm cần tra không?
5. Nếu ID tham chiếu được tái sử dụng, có cần thêm namespace hoặc vòng đời thực thể không?

**Event ID** nhận diện một sự kiện để chống replay; khóa reference thường là **entity key**. Dùng event ID làm khóa làm giàu có thể không tìm thấy tham chiếu, còn dùng entity key làm khóa dedup có thể xóa các sự kiện cập nhật hợp lệ.

## 5. Lịch sử hiệu lực với khoảng nửa mở

Trước bản sửa hồi tố:

| SKU | validFrom | validTo | price |
|---|---|---|---:|
| P1 | 10:00 | 10:05 | 100 |
| P1 | 10:05 | ∞ | 120 |

Sau khi tiếp nhận bản sửa có hiệu lực lúc 10:02:

| SKU | validFrom | validTo | price |
|---|---|---|---:|
| P1 | 10:00 | 10:02 | 100 |
| P1 | 10:02 | 10:05 | 110 |
| P1 | 10:05 | ∞ | 120 |

Quy ước `[validFrom,validTo)` **bao gồm đầu trái, loại đầu phải**. Đơn ở đúng 10:02 dùng giá 110; đơn ở đúng 10:05 dùng giá 120. Không sử dụng “23:59:59.999” để mô tả cuối ngày/phiên bản, vì dữ liệu có thể có độ chính xác microsecond hoặc nanosecond.

### Những trường hợp phải có chính sách riêng

| Tình huống | Hệ quả | Cách xử lý |
|---|---|---|
| Hai phiên bản chồng lấn | Một fact ghép với hai giá | Reject conflict hoặc chọn theo policy được kiểm toán |
| Khoảng trống hiệu lực | Không có giá tại event time | PENDING/UNMATCHED, không ngầm kéo dài giá cũ |
| Hai bản cùng `validFrom` | Mơ hồ nếu không có revision | Version/tie-breaker đáng tin |
| `validTo <= validFrom` | Khoảng đảo/rỗng | Validate, không tự đảo hai mốc |
| Sửa hồi tố | Fact đã xử lý có thể đổi giá | Correction/replay theo horizon hoặc snapshot cố định |
| Reference bị xóa | State hiện hành thay đổi | Tombstone và chính sách lịch sử |
| Timestamp thiếu zone | So thời điểm sai | Dùng `Instant`/UTC hoặc zone theo contract |
| Schema thay đổi | Reader có thể hiểu sai payload | Schema version/migration |

**As-of không có nghĩa phải lưu lịch sử vô hạn.** Nếu nguồn chỉ cho phép sửa trong 7 ngày và fact đến trễ tối đa 2 ngày, lịch sử cần được giữ theo **horizon thực tế**; nếu còn yêu cầu audit/backfill nhiều tháng, phải có kho lưu trữ cũ hoặc cơ chế truy xuất lịch sử.

## 6. Valid time và knowledge time là hai trục riêng

Một bản sửa hồi tố xuất hiện lúc 10:08 nhưng áp dụng từ 10:02. Đó là lý do cần nghĩ theo **bitemporal**:

- **Valid time:** giá thực sự có hiệu lực từ 10:02 theo nghiệp vụ.
- **Knowledge/system time:** hệ nguồn đã ghi nhận phiên bản lịch sử này từ 10:08, theo một giao thức commit/version đáng tin.

Với O1 phát sinh 10:03:

| Câu hỏi | Kết quả |
|---|---:|
| Lúc 10:06, hệ thống biết giá nào có hiệu lực tại 10:03? | 100 |
| Theo lịch sử mới nhất sau bản sửa lúc 10:08, giá tại 10:03 là bao nhiêu? | 110 |
| Lúc phát lại báo cáo đã chốt theo snapshot 10:06, dùng giá nào? | 100, nếu hợp đồng yêu cầu tái lập snapshot cũ |
| Báo cáo điều chỉnh theo snapshot 10:09 dùng giá nào? | 110, nếu sửa hồi tố được chấp nhận |

Một cách mô tả dữ liệu bitemporal:

~~~text
Valid [10:00,10:05), known [10:00,10:08) -> 100
Valid [10:05,+inf),  known [10:05,+inf)  -> 120

Sau bản sửa:
Valid [10:00,10:02), known [10:08,+inf) -> 100
Valid [10:02,10:05), known [10:08,+inf) -> 110
~~~

Mốc `known` không nên được tạo từ thời gian nhận CDC ở worker nếu hợp đồng yêu cầu **transaction commit time** của nguồn: CDC có thể đến trễ vài giây/phút. Với hệ DB không cấp một commit timestamp có thứ tự đáng tin, cần dùng snapshot ID, transaction log position hoặc cơ chế phiên bản phù hợp.

## 7. Các phương án kiến trúc cho reference động

| Phương án | Cách vận hành | Điểm mạnh | Điểm yếu |
|---|---|---|---|
| **Synchronous lookup** | Fact gọi DB/API trực tiếp | Gần trạng thái nguồn tại thời điểm gọi | Latency/QPS, timeout, replay có thể khác |
| **Async lookup** | Gửi nhiều yêu cầu và chờ callback | Tăng throughput khi I/O cao | In-flight/timeout, out-of-order, checkpoint phức tạp |
| **Cache TTL/refresh** | Giữ Map tại worker, làm mới định kỳ | Nhanh, giảm tải nguồn | Stale, race, lệch phiên bản giữa worker |
| **Broadcast reference state** | Gửi thay đổi tới mọi worker | Lookup tại chỗ nhanh nếu ref nhỏ | RAM nhân theo worker, version synchronization |
| **CDC → keyed table** | Xây dựng state từ INSERT/UPDATE/DELETE | Cập nhật thay đổi theo log, có khả năng replay | Bootstrap, retention, tombstone, state |
| **Event-time temporal join** | Tra phiên bản hiệu lực tại event time | Phù hợp giao dịch lịch sử | Lưu version, xử lý late/correction |
| **Version-pinned micro-batch** | Cả đợt dùng một snapshot ref | Có thể tái lập từng batch | Giữa các đợt khác version; chưa đủ cho as-of |

Một **stream–table join** với latest state khác với **temporal table join** theo lịch sử hiệu lực. **Stream–stream interval join** lại là kiểu khác: phải giữ sự kiện của hai phía trong khoảng thời gian và quản lý state/window. Tên gọi “join” không mô tả đủ ngữ nghĩa.

### Khi nào nên broadcast?

Nếu reference là danh mục nhỏ và đổi ít, broadcast tới mọi worker có thể tiết kiệm nhiều lần truy vấn DB. Nhưng bảng 100 triệu khách hàng không phù hợp để giữ nguyên trong RAM mỗi worker. Với reference lớn, cân nhắc keyed state theo khóa tham chiếu, external indexed store, partition-aware lookup hoặc cache có giới hạn.

Ngay cả khi broadcast, không mặc nhiên mọi worker đều thấy revision mới **trong cùng một thời điểm xử lý**. Nếu báo cáo cần một snapshot nhất quán, phải có cơ chế version pin hoặc barrier/cutover được định nghĩa.

## 8. Cache TTL không phải một hợp đồng đúng dữ liệu

Giả sử:

~~~text
10:05:00  Nguồn ghi P1=120.
10:05:01  Worker A refresh -> P1=120.
10:05:10  Worker B chưa refresh -> P1=100.
10:05:12  Hai đơn tương tự được xử lý ở hai worker.
~~~

Nếu nghiệp vụ chấp nhận dữ liệu hơi cũ, có thể ghi `referenceAge` hoặc `stale=true`. Nếu tính tiền cần cùng giá theo snapshot/valid time, không được cho phép hai worker tính khác nhau rồi đều gọi là FINAL.

### Mức nhất quán cần mô tả

| Mức | Bảo đảm công bố |
|---|---|
| **Best effort** | Tra được gì dùng nấy; có thể stale nếu refresh lỗi |
| **Bounded staleness** | Reference không được cũ hơn một ngưỡng được đo và xác minh |
| **Version-pinned** | Một run/window/batch dùng đúng reference snapshot/version đã chốt |
| **Valid-time as-of** | Reference có hiệu lực tại event time, phải có history |
| **As-known-at** | Lịch sử được biết tại một source snapshot/commit cutoff |
| **Transactional consistency** | Cần protocol nguồn/lookup/sink đáp ứng ràng buộc nhất quán nghiêm ngặt |

**TTL chỉ điều khiển thời gian cache giữ entry**, không bảo đảm nguồn đã cập nhật kịp. Cache refresh có thể lấy dữ liệu từ replica trễ, hoặc timeout và giữ lại bản cũ. Nếu dùng stale-if-error, phải giới hạn độ cũ, đánh dấu trạng thái và công bố ngoại lệ.

### Trộn version giữa batch

Một micro-batch 10.000 đơn xử lý trong 30 giây có thể dùng giá v5 cho 4.000 đơn đầu và v6 cho 6.000 đơn sau khi cache refresh. Nếu yêu cầu một snapshot cho cả đợt, phải pin version hoặc đọc từ snapshot có transaction. Nếu chính sách cho phép current-at-lookup, phải ghi **version được dùng ở từng fact** để replay/kiểm toán.

## 9. Bootstrap snapshot và CDC: không được mất thay đổi ở biên

Một cách duy trì state reference là đọc snapshot bảng trước rồi nhận **Change Data Capture**.

~~~mermaid
flowchart TD
    A[Reference DB] --> B[Snapshot + vị trí log]
    A --> C[CDC INSERT / UPDATE / DELETE]
    B --> D[Reference state store]
    C --> E[Validate key, schema, version]
    E --> D
    F[Fact stream] --> G[Validate / dedup fact]
    G --> H[Lookup theo policy và thời gian]
    D --> H
    H --> I[Enriched + reference provenance]
    I --> J[Upsert / retraction / audit sink]
    D --> K[Checkpoint ref state + CDC position]
    J --> L[Coordinated commit / checkpoint]
    K --> L
~~~

Sơ đồ chỉ minh họa **các phần cần phối hợp**, không có nghĩa một framework tự tạo transaction atomic qua mọi thành phần.

### Vấn đề handoff

Nếu **snapshot xong rồi mới bắt đầu CDC**, có thể mất cập nhật xảy ra giữa hai mốc. Nếu CDC bắt đầu sớm hơn mà không có protocol đối chiếu, cùng một thay đổi có thể nằm trong snapshot và log rồi bị áp dụng hai lần.

Cần một cơ chế handoff:

1. Lấy snapshot nhất quán gắn với **log position** hoặc giao thức nguồn tương đương.
2. Xây dựng state nền và đánh dấu snapshot ID/version.
3. Bắt đầu/tiếp tục CDC từ vị trí được quy định để **không bỏ lỗ cập nhật**.
4. Xử lý replay và đồng nhất sự kiện đã xuất hiện cả trong snapshot và log theo protocol.
5. Lưu ref state và CDC position trong checkpoint có thể phục hồi.
6. Chỉ coi reference `READY` khi bootstrap và bắt kịp mốc yêu cầu hoàn tất.

Một bảng reference trông đã load đủ nhưng không có bằng chứng handoff đúng **chưa đủ để khẳng định không mất update**.

### INSERT, UPDATE, DELETE và tombstone

- **INSERT:** tạo khóa/phiên bản mới.
- **UPDATE:** thay thuộc tính, sửa khoảng hiệu lực hoặc tạo thêm version; cần xác định snapshot hay delta.
- **DELETE:** xóa state hiện hành hoặc ghi tombstone, nhưng có thể cần giữ lịch sử cho fact cũ.
- **Schema change:** consumer phải migrate/giải mã đúng kiểu mới hoặc dừng có báo lỗi.
- **Log compaction/retention:** có thể khiến bản lịch sử cũ không còn replay; cần snapshot/archival tương ứng.

CDC không tự giải quyết lỗi downstream: nếu consumer dùng sai khóa join, không lưu provenance, ghi trùng hoặc đặt checkpoint sai, kết quả vẫn không đúng.

## 10. Thứ tự reference updates phải có revision đáng tin

Hai change event có thể đến worker không đúng thứ tự:

~~~text
Nguồn tham chiếu:
  revision 7: P1.price=100
  revision 8: P1.price=120

Worker nhận:
  revision 8 rồi revision 7
~~~

Nếu code chỉ `map.put(key, value)`, revision 7 có thể ghi đè revision 8.

Khi source định nghĩa **revision tăng trong phạm vi key hoặc một slot version**:

~~~text
incomingRevision > storedRevision -> apply
incomingRevision = storedRevision:
    payload giống            -> replay no-op
    payload khác             -> conflict/quarantine
incomingRevision < storedRevision -> stale, không ghi đè
~~~

Nhưng quy tắc trên chỉ đúng nếu revision do nguồn cấp **phản ánh thứ tự cần bảo toàn**. Một số sequence được cấp trước commit có thể hoàn tất không theo thứ tự tăng. Timestamp từ nhiều máy cũng có thể đi lùi. Với change log theo partition, phải hiểu order/transaction/commit position theo đúng protocol nguồn.

### Snapshot update và delta update khác nhau

Nếu revision 8 là **full state** `{name,price,active}`, có thể thay state revision 7 khi revision 8 đáng tin và đủ trường. Nếu revision 8 là **delta** `price += 20`, bỏ qua revision 7 khi thấy revision 8 có thể làm sai tổng. Delta event thường cần thứ tự liên tục hoặc cách phục hồi từ snapshot đúng.

Một reference có nhiều writer cần nguồn chân lý và quy tắc conflict rõ; `updated_at` đơn độc không tạo consensus giữa các service.

## 11. Cập nhật hồi tố có thể làm thay đổi fact đã xử lý

Giả sử:

~~~text
Reference trước sửa:
  P1 [10:00,10:05) -> 100
  P1 [10:05,+inf)  -> 120

Reference sau sửa:
  P1 [10:00,10:02) -> 100
  P1 [10:02,10:05) -> 110
  P1 [10:05,+inf)  -> 120
~~~

Một fact thuộc `[10:02,10:05)` có thể cần cập nhật. Fact thuộc `[10:05,+∞)` không bị ảnh hưởng nếu các điều kiện khác không đổi.

Để tránh quét lại **toàn bộ** fact trên mỗi update, có thể dùng một index:

~~~text
Map<ProductKey, NavigableMap<Instant, List<FactReference>>>
            |                    |
            |                    +-- event-time range
            +-- (tenantId,productId)
~~~

Hoặc dùng state store/DB index theo `(tenantId,productId,occurredAt)`. Khi tham chiếu đổi, xác định **time range bị ảnh hưởng** rồi tìm các fact thuộc key và khoảng đó.

Một update của **reference hot key** như tỷ giá dùng chung hoặc sản phẩm bán chạy có thể gây hàng triệu correction. Cần ước lượng fanout, queue, storage và throughput của sink trước khi cho phép replay/correction không giới hạn.

**Mốc sửa hồi tố được phép** phải là một phần hợp đồng; nếu backdate vô hạn nhưng chỉ giữ fact 24 giờ, không thể cam kết luôn sửa được mọi output lịch sử.

## 12. Java 17: mô phỏng enrichment khi reference đổi trong lúc luồng chạy

Ví dụ sau có thể đặt vào tệp `DynamicReferenceEnrichmentDemo.java` và chạy bằng **Java 17** mà không cần thư viện streaming. Chương trình giữ lịch sử giá theo khóa `(tenantId,productId)`, chọn bản có `validFrom` mới nhất không muộn hơn `order.occurredAt` và **phát hiện những kết quả cần sửa** khi một phiên bản giá tới muộn.

**Các giả định của ví dụ:**

- Giá có hiệu lực từ `validFrom` cho tới trước `validFrom` của bản tiếp theo với cùng `ProductKey`. Ví dụ **không** xử lý lỗ hổng hiệu lực, explicit `validTo` và DELETE.
- `revision` tăng trong **cùng slot `(product,validFrom)`**. Đây không phải global CDC position.
- `eventId` của đơn là duy nhất trong bộ dữ liệu mẫu. Replay cùng ID phải mang nội dung bất biến.
- Một đơn chưa tìm thấy giá là **PENDING**, chưa phải unmatched cuối cùng.
- Chương trình giữ mọi fact trong RAM và in correction. Trong production cần state store, index, TTL và sink idempotent/transactional.

~~~java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.NavigableMap;
import java.util.Objects;
import java.util.Optional;
import java.util.TreeMap;

public final class DynamicReferenceEnrichmentDemo {

    record ProductKey(String tenantId, String productId) {
        ProductKey {
            Objects.requireNonNull(tenantId, "tenantId");
            Objects.requireNonNull(productId, "productId");
            if (tenantId.isBlank() || productId.isBlank()) {
                throw new IllegalArgumentException("Invalid product key");
            }
        }
    }

    record Order(
            String eventId, ProductKey product,
            Instant occurredAt, int quantity) {
        Order {
            Objects.requireNonNull(eventId, "eventId");
            Objects.requireNonNull(product, "product");
            Objects.requireNonNull(occurredAt, "occurredAt");
            if (eventId.isBlank() || quantity <= 0) {
                throw new IllegalArgumentException("Invalid order");
            }
        }
    }

    record PriceChange(
            ProductKey product, Instant validFrom,
            long revision, BigDecimal unitPrice) {
        PriceChange {
            Objects.requireNonNull(product, "product");
            Objects.requireNonNull(validFrom, "validFrom");
            Objects.requireNonNull(unitPrice, "unitPrice");
            if (revision < 1 || unitPrice.signum() < 0) {
                throw new IllegalArgumentException("Invalid price change");
            }
        }
    }

    record Enriched(
            String eventId,
            String state,
            Optional<BigDecimal> total,
            Optional<Instant> priceValidFrom,
            Optional<Long> priceRevision) {}

    static final class PriceHistory {
        private final Map<ProductKey,
                NavigableMap<Instant, PriceChange>> history =
                new HashMap<>();

        // true khi thay đổi; false khi cùng bản replay hoặc cũ hơn.
        boolean apply(PriceChange incoming) {
            NavigableMap<Instant, PriceChange> timeline =
                    history.computeIfAbsent(
                            incoming.product(), key -> new TreeMap<>());

            PriceChange previous = timeline.get(incoming.validFrom());
            if (previous != null) {
                if (incoming.revision() < previous.revision()) {
                    return false;
                }
                if (incoming.revision() == previous.revision()) {
                    if (!incoming.equals(previous)) {
                        throw new IllegalStateException(
                                "Reference conflict: "
                                + incoming.product());
                    }
                    return false; // Replay cùng phiên bản.
                }
            }

            timeline.put(incoming.validFrom(), incoming);
            return true;
        }

        Optional<PriceChange> asOf(
                ProductKey product, Instant eventTime) {
            NavigableMap<Instant, PriceChange> timeline =
                    history.get(product);
            if (timeline == null) {
                return Optional.empty();
            }
            Map.Entry<Instant, PriceChange> entry =
                    timeline.floorEntry(eventTime);

            return entry == null
                    ? Optional.empty()
                    : Optional.of(entry.getValue());
        }
    }

    static final class EnrichmentService {
        private final PriceHistory reference = new PriceHistory();
        private final Map<String, Order> facts = new LinkedHashMap<>();
        private final Map<String, Enriched> results =
                new LinkedHashMap<>();

        private Enriched calculate(Order order) {
            Optional<PriceChange> matched = reference.asOf(
                    order.product(), order.occurredAt());

            if (matched.isEmpty()) {
                return new Enriched(
                        order.eventId(), "PENDING",
                        Optional.empty(), Optional.empty(),
                        Optional.empty());
            }

            PriceChange price = matched.orElseThrow();
            BigDecimal total = price.unitPrice()
                    .multiply(BigDecimal.valueOf(order.quantity()));

            return new Enriched(
                    order.eventId(), "MATCHED",
                    Optional.of(total),
                    Optional.of(price.validFrom()),
                    Optional.of(price.revision()));
        }

        void onOrder(Order order) {
            Order old = facts.putIfAbsent(order.eventId(), order);
            if (old != null) {
                if (!old.equals(order)) {
                    throw new IllegalStateException(
                            "Conflicting fact event ID: " + order.eventId());
                }
                System.out.println("FACT REPLAY " + order.eventId());
                return;
            }

            Enriched result = calculate(order);
            results.put(order.eventId(), result);
            System.out.println(
                    "FACT " + order.eventId() + " -> " + result);
        }

        void onReferenceChange(PriceChange change) {
            if (!reference.apply(change)) {
                System.out.println(
                        "REFERENCE REPLAY/OLD " + change.validFrom());
                return;
            }

            // Minh họa O(số fact còn giữ). Hệ thật cần index
            // theo product và khoảng event time bị ảnh hưởng.
            for (Order order : facts.values()) {
                if (!order.product().equals(change.product())) {
                    continue;
                }

                Enriched previous = results.get(order.eventId());
                Enriched current = calculate(order);
                if (!current.equals(previous)) {
                    results.put(order.eventId(), current);
                    System.out.println(
                            "CORRECT " + order.eventId() + ": "
                            + display(previous.total())
                            + " -> " + display(current.total()));
                }
            }
        }

        static String display(Optional<BigDecimal> amount) {
            return amount.map(BigDecimal::toPlainString)
                    .orElse("N/A");
        }

        Enriched get(String eventId) {
            return results.get(eventId);
        }
    }

    private static Instant at(String isoUtc) {
        return Instant.parse(isoUtc);
    }

    public static void main(String[] args) {
        // 03:xx UTC tương ứng 10:xx Asia/Ho_Chi_Minh.
        ProductKey key = new ProductKey("tenant-a", "P1");
        EnrichmentService service = new EnrichmentService();

        service.onReferenceChange(new PriceChange(
                key, at("2026-11-29T03:00:00Z"),
                1, new BigDecimal("100")));

        Order o1 = new Order(
                "O1", key, at("2026-11-29T03:03:00Z"), 2);
        service.onOrder(o1); // O1 = 200.

        service.onReferenceChange(new PriceChange(
                key, at("2026-11-29T03:05:00Z"),
                1, new BigDecimal("120")));

        service.onOrder(new Order(
                "O2", key, at("2026-11-29T03:06:00Z"), 1));
        // O2 = 120.

        // 10:08 mới nhận bản giá có hiệu lực từ 10:02.
        service.onReferenceChange(new PriceChange(
                key, at("2026-11-29T03:02:00Z"),
                1, new BigDecimal("110")));
        // CORRECT O1: 200 -> 220.

        // Đính chính cùng validFrom bằng revision cao hơn.
        service.onReferenceChange(new PriceChange(
                key, at("2026-11-29T03:02:00Z"),
                2, new BigDecimal("115")));
        // CORRECT O1: 220 -> 230.

        // Cùng event được nhận lại, không nhân output.
        service.onOrder(o1);

        System.out.println("FINAL O1=" + service.get("O1"));
        System.out.println("FINAL O2=" + service.get("O2"));
    }
}
~~~

Các dòng quan trọng của output:

~~~text
CORRECT O1: 200 -> 220
CORRECT O1: 220 -> 230
FACT REPLAY O1
~~~

Kết quả cuối: O1 được gắn giá 115 với số lượng 2, tổng **230**; O2 dùng giá 120 với số lượng 1, tổng **120**.

### Đọc kỹ những giới hạn kỹ thuật

1. `floorEntry(eventTime)` chỉ đủ khi mỗi giá có hiệu lực **liên tục tới phiên bản bắt đầu tiếp theo**. Nếu schema có `validTo` và gaps, phải xác minh `eventTime < validTo`, không được tự kéo dài bản cũ.
2. `revision` chỉ giúp phân xử **các update cùng `validFrom`** trong ví dụ. Nó không thay thế thứ tự commit/CDC log và không tự bảo đảm bitemporal as-known-at.
3. Hai bản giá có cùng revision nhưng payload khác sẽ gây conflict thay vì chọn tùy tiện. Với `BigDecimal`, `equals` còn xét scale; cần chính sách canonicalization nếu nguồn xem `100.0` và `100.00` là cùng một giá.
4. Chương trình giữ tất cả order trong `LinkedHashMap` và tính lại tất cả fact cùng SKU; chỉ phù hợp mô phỏng nhỏ. Luồng vô hạn cần state có giới hạn, chỉ mục và chính sách giữ lịch sử.
5. Chương trình chạy **tuần tự**. `HashMap` không thread-safe cho nhiều worker cùng cập nhật; production dùng state store/transaction/upsert được kiểm soát.
6. Ví dụ không có DELETE, checkpoint, nguồn vật lý hay sink bền vững. Không thể tuyên bố exactly-once từ kết quả `println`.
7. Một bản ref mới có thể làm output phải sửa; nếu sink chỉ append những dòng `CORRECT` mà consumer downstream cộng tất cả, tổng vẫn sai. Cần **result key, revision và retraction/upsert**.
8. Bản ghi không có giá hiện tại được đánh dấu `PENDING`; phải có chính sách kết thúc, timeout hoặc quarantine thay vì giữ mãi.

## 13. SQL: validity join và as-known-at snapshot

Lịch sử có thể được lưu thành bảng `product_price_versions` không có khoảng hiệu lực chồng lấn cho cùng product.

~~~sql
SELECT
    o.order_id,
    o.tenant_id,
    o.product_id,
    o.occurred_at,
    o.quantity,
    p.unit_price,
    o.quantity * p.unit_price AS total_amount
FROM orders AS o
LEFT JOIN product_price_versions AS p
  ON p.tenant_id = o.tenant_id
 AND p.product_id = o.product_id
 AND p.valid_from <= o.occurred_at
 AND (
      p.valid_to IS NULL
      OR o.occurred_at < p.valid_to
 );
~~~

Đoạn SQL giả định `valid_to IS NULL` có nghĩa **hiệu lực không có mốc kết thúc** theo hợp đồng. Nếu reference có hai khoảng chồng lấn, một order có thể sinh ra **hai hàng** và làm tổng doanh thu bị nhân. Cần ràng buộc dữ liệu hoặc xử lý conflict; không dùng `DISTINCT` để che vấn đề.

Nếu cần truy vấn “giá tại event time **theo những gì nguồn đã biết ở cutoff**”, một bảng bitemporal có thể có `system_from/system_to`:

~~~sql
SELECT o.order_id, p.unit_price
FROM orders AS o
LEFT JOIN product_price_bitemporal AS p
  ON p.tenant_id = o.tenant_id
 AND p.product_id = o.product_id
 AND p.valid_from <= o.occurred_at
 AND (p.valid_to IS NULL
      OR o.occurred_at < p.valid_to)
 AND p.system_from <= :as_known_at
 AND (p.system_to IS NULL
      OR :as_known_at < p.system_to);
~~~

Đây là **mẫu SQL khái niệm với named parameter**. DB thật có thể có hỗ trợ system-versioning, transaction isolation và kiểu timestamp khác nhau. `system_from/system_to` cần phản ánh **lịch sử ghi nhận nhất quán**, không chỉ timestamp do ứng dụng tự gán trước commit.

### Khi nào cần truy vấn theo snapshot ID?

Nếu DB/CDC cung cấp snapshot token hoặc log position có thể khôi phục, có thể gắn output với một version thay vì quy đổi mọi thứ thành timestamp. Cách này đặc biệt hữu ích khi các transaction commit cùng thời điểm ở độ chính xác thấp hoặc khi replay cần đọc cùng một ảnh dữ liệu bất biến.

Dù dùng SQL hay Java, hãy kiểm chứng **độ hạt**: một fact hợp lệ nên ghép tối đa một bản giá trong chính sách one-best/versioned lookup. Nếu cardinality >1, phải fail/resolve conflict trước khi aggregate.

## 14. Retraction và correction: không cộng hai lần giá trị mới

Giả sử kết quả đã công bố:

~~~text
O1 -> VN, total=200
VN current total = 200
~~~

Reference mới khiến O1 thành 220. **Sai** nếu chỉ cộng thêm 220:

~~~text
VN = 200 + 220 = 420   // Đếm O1 hai lần.
~~~

**Đúng** đối với aggregate latest-state:

~~~text
VN = 200 - 200 + 220 = 220
~~~

Nếu update tham chiếu làm fact **chuyển nhóm**, ví dụ vùng của khách thay VN → SG, phải trừ đóng góp từ nhóm VN và thêm vào SG. Nếu tham chiếu bị DELETE khiến fact không còn hợp lệ, phải định nghĩa thu hồi đóng góp hay giữ theo lịch sử valid-time.

| Loại sink | Cách áp dụng correction | Điều kiện |
|---|---|---|
| **Upsert table** | `(eventId,policyVersion) → enriched value hiện hành` | Result revision không ghi lùi |
| **Changelog** | Phát `RETRACT old` và `ADD new` | Xử lý thứ tự/transaction, idempotent |
| **Recompute snapshot/partition** | Thay bảng theo kỳ hoặc nhóm | Atomic publish và snapshot nhất quán |
| **Append-only audit** | Thêm correction event tham chiếu bản cũ | Reader hiểu delta/revision, không cộng tất cả record |
| **Báo cáo versioned** | Chốt v1, công bố v2 điều chỉnh | Không trộn hai version trong một số tổng |

### Provenance trong đầu ra

~~~json
{
  "factEventId": "O1",
  "tenantId": "tenant-a",
  "productId": "P1",
  "factOccurredAt": "2026-11-29T03:03:00Z",
  "quantity": 2,
  "unitPrice": "110",
  "amount": "220",
  "referenceValidFrom": "2026-11-29T03:02:00Z",
  "referenceRevision": 1,
  "referenceSnapshotId": "pricing-checkpoint-088",
  "joinPolicyVersion": "price-as-of-v2",
  "resultRevision": 2,
  "status": "MATCHED_PROVISIONAL"
}
~~~

Đây là **ví dụ hợp đồng**, không phải định dạng chuẩn bắt buộc. Nên giữ `factEventId`, khóa tham chiếu, effective time, ref version/position, policy version và result revision để có thể giải thích một giá trị sau replay. `resultRevision` phải là phiên bản kết quả **theo khóa fact**, không tự suy trực tiếp từ `referenceRevision`.

Nếu một fact bị sửa liên tiếp v2 rồi v3, sink không được ghi correction v2 đến muộn **sau** v3 và làm kết quả lùi. Có thể dùng conditional upsert theo revision hoặc một cơ chế transaction/ordering thích hợp.

## 15. Khi reference chưa có: phân biệt PENDING, MISSING và FAILED

Một phép `Map.get(key)` trả null không nói được **vì sao**.

| Tình huống | Ý nghĩa | Hành động tùy hợp đồng |
|---|---|---|
| Reference snapshot chưa bootstrap | Chưa đủ dữ liệu để tra | PENDING/NOT_READY, chờ hoặc backpressure |
| Không có key trong snapshot đã chốt | Có thể không tồn tại thực sự | UNMATCHED hoặc quarantine |
| Không có version tại event time | Có thể gap hoặc update chưa tới | PENDING hoặc unmatched có điều kiện |
| API trả HTTP 503/timeout | Không xác minh được | Retry/fail, không coi là missing |
| Cache quá hạn | Có bản cũ nhưng không đủ freshness | STALE có nhãn, fail closed hoặc retry |
| Key có ref nhưng giá null | Lỗi dữ liệu/giá trị chưa biết | INVALID_REFERENCE, không ép thành 0 |
| Reference bị DELETE | Bản hiện hành không tồn tại | Tombstone, xử lý lịch sử theo policy |
| Hai phiên bản cùng hợp lệ | Ambiguous/conflict | Reject hoặc phân xử có chứng cứ |
| Correction vượt horizon | Không còn dữ liệu để tính lại | Side output, backfill/audit |

Một hệ thống thanh toán không nên chọn giá 0 chỉ vì chưa nhận CDC. Một ứng dụng hiển thị tên có thể cho phép fallback “Không rõ tên”, nhưng phải ghi chính sách và không đánh đồng với một tên thực sự bằng chuỗi rỗng.

**Không có reference** khác với **reference có thuộc tính null**; **lookup thất bại** khác với **lookup miss**; **không có giá trị** khác với **giá trị bằng 0**.

## 16. Watermark fact và tiến độ reference là hai việc độc lập

Một streaming join có thể nhận fact tới event time 10:10 trong khi consumer reference mới áp dụng CDC tới mốc 10:04.

~~~text
Fact stream       : watermark/event-time progress ≈ 10:10
Reference CDC     : mới áp dụng nguồn đến 10:04
Fact tại 10:08    : cần phiên bản giá bắt đầu 10:05
~~~

Nếu chưa biết update có hiệu lực từ 10:05, worker có thể chọn sai giá. **Watermark của fact không chứng minh reference đã đầy đủ.** Mặt khác, CDC lag=0 không chứng minh nguồn sẽ không còn một sửa hồi tố trong tương lai.

Cần phân biệt:

1. **Fact event-time watermark:** tiến độ thời gian phát sinh của fact theo chính sách out-of-order.
2. **Reference log position:** cập nhật tham chiếu đã áp dụng an toàn tới vị trí nào.
3. **Knowledge about valid time:** có đủ thông tin để tra lịch sử hiệu lực tới một mốc không?
4. **Result finality:** đến khi nào một output còn được sửa theo hợp đồng?

### Hai mô hình công bố cuối

**Snapshot-pinned:** kết quả là final **theo snapshot/version tham chiếu và chính sách cụ thể**. Update xuất hiện sau cutoff không sửa run cũ; muốn điều chỉnh tạo version báo cáo mới.

**Late-correction horizon:** cho phép sửa output trong một khoảng, ví dụ 7 ngày; sau đó đưa correction vào audit/backfill. Muốn gọi kết quả `FINAL` phải định nghĩa ngoại lệ đối với bản sửa vượt quá khoảng và cách công bố báo cáo đã chốt.

Nếu nguồn có thể backdate vô hạn nhưng sink không lưu fact cũ, **không có một watermark đơn giản nào** cho phép chứng minh không còn correction tương lai.

## 17. Checkpoint phải gắn fact, reference, state và sink

Một enrichment có ít nhất hai loại tiến độ:

~~~text
Fact source:
  orders/P0 nextOffset=4800
  orders/P1 nextOffset=5190

Reference source:
  pricing-CDC logPosition=LSN-8891

State:
  referenceStateCheckpoint=R-218
  factDedupCheckpoint=D-217
  resultStateCheckpoint=J-217

Sink:
  outputCommitCheckpoint=C-217
~~~

Các con số là minh họa; một framework có thể ghi tất cả vào một checkpoint nhất quán, hoặc cần giao thức phối hợp khi dùng nhiều storage.

### Hai tình huống crash

| Lỗi | Hậu quả nếu thiếu thiết kế | Giải pháp |
|---|---|---|
| Sink đã ghi correction, checkpoint thất bại | Replay và ghi lại correction → double count | Idempotent result key/revision hoặc transaction |
| Checkpoint đã tiến, sink chưa ghi correction | Restart bỏ qua thay đổi → thiếu output | Coordinated commit, durable staging/outbox |

Checkpoint **chỉ vị trí đọc fact** không đủ nếu reference state và CDC position được khôi phục từ hai phiên bản không tương thích. Cùng fact replay có thể nhận ref khác và xuất kết quả sai.

Một thiết kế có khả năng phục hồi cần:

- khôi phục chính xác state tham chiếu và lịch sử;
- khôi phục dedup fact và trạng thái kết quả/correction đã được công bố;
- giữ checkpoint của mỗi source theo đúng partition/cursor;
- phối hợp commit output hoặc áp dụng idempotency tại sink;
- quản lý ownership/fencing khi worker rebalance;
- xử lý trường hợp nguồn log đã hết retention không thể replay.

Không nói “exactly once” chung chung; phải xác định **ranh giới** end-to-end tới sink nào và trong những điều kiện nào.

## 18. Phân tán: keyed state, broadcast và rebalance

Fact có thể partition theo `orderId` để dựng trạng thái đơn, còn bảng giá partition theo `productId`. Muốn join, cần một trong các phương án:

1. **Repartition fact** theo `(tenantId,productId)` tại stage làm giàu, để gặp owner của state giá.
2. **Broadcast reference** tới các worker xử lý fact, phù hợp dữ liệu nhỏ.
3. **External lookup/state store** theo reference key, kèm giới hạn cache/freshness và transaction.

Nếu worker A giữ P1 revision 8, sau rebalance worker B nhận P1 nhưng chỉ khôi phục revision 7, B có thể enrich sai. Cần chuyển/restore **giá, lịch sử, pending facts, index để correction, watermark/timer, CDC position** theo đúng checkpoint.

### Zombie worker và fencing

Worker A có thể mất kết nối broker nhưng vẫn ghi sink. Worker B nhận partition và cũng ghi. Một assignment mới không tự ngăn A ghi vào database ngoài. Cần generation/epoch, lease, transaction hoặc conditional write để không có hai owner đồng thời commit sai state.

### Hot reference key

Một giá trị ref chung có thể được dùng bởi hàng triệu fact. Một update hồi tố gây ra:

~~~text
affectedFacts = count(facts of changed key within changed valid-time)
correctionWrites ≈ affectedFacts × outputFanoutPerFact
~~~

Đây chỉ là mô hình ước lượng. Có thể chunk correction, dùng index theo thời gian, rate limit, bounded queue, rebuild partition hoặc staging + atomic publish. Không bỏ correction khi quá tải rồi vẫn công bố aggregate đầy đủ.

## 19. State retention, TTL và tài nguyên

Một `Map<ProductKey,NavigableMap<Instant,PriceVersion>>` lưu mọi phiên bản từ trước tới nay sẽ tăng vô hạn nếu nguồn thay đổi liên tục. Ngoài history ref, pipeline còn có thể phải giữ fact gốc để tính lại output.

| Phương án | Lợi ích | Hạn chế |
|---|---|---|
| Chỉ giữ latest | State nhỏ | Không trả lời event-time as-of cho quá khứ |
| Giữ N ngày | Bộ nhớ có thể giới hạn | Event/backfill cũ hơn N ngày không tra được |
| Giữ theo watermark/horizon | Phù hợp event-time correction | Phải tính giới hạn lateness của **cả fact và ref** |
| Archive phiên bản cũ | Giảm hot state | Lookup lịch sử tăng latency |
| Snapshot bất biến định kỳ | Dễ replay/audit | Tốn storage, quản lý snapshot/CDC handoff |
| Index theo key/time | Truy vấn impacted facts nhanh | Có chi phí cập nhật/chỉ mục |
| Tính lại partition từ source | Giảm state realtime | Tăng I/O và độ trễ correction |

Không chọn TTL theo độ dài tumbling window 5 phút nếu nghiệp vụ cho phép reference được sửa sau một tuần. Ngược lại, giữ mọi fact trong Java heap trong nhiều năm sẽ gây chi phí lớn và có thể `OutOfMemoryError`.

### Backpressure ở hai luồng

- **Fact nhanh, ref chậm:** số fact PENDING tăng.
- **Ref nhanh, fact chậm:** history và state snapshot tăng.
- **Ref update có fanout:** correction backlog, CPU và sink write tăng.
- **Sink chậm:** checkpoint không tiến, offset lag tăng, nguy cơ log hết retention.

Cần đo state entries/bytes, pending queue, CDC lag, checkpoint duration và sink throughput. Dùng bounded queue, giới hạn in-flight, retry/backoff, disk spill hoặc store phù hợp. Không âm thầm drop fact hoặc ref update khi thiếu RAM.

## 20. Reference từ API bên ngoài

Không phải nguồn tham chiếu nào cũng có CDC. Một hệ thống có thể gọi API về hạng khách hàng, thông tin thiết bị hoặc tỷ giá.

| Phản hồi | Ý nghĩa | Hành động |
|---|---|---|
| HTTP 200, bản ghi có version | Lookup thành công | Enrich, ghi provenance |
| HTTP 404 theo hợp đồng | Key không tồn tại trong phạm vi được hỏi | UNMATCHED hoặc quarantine |
| HTTP 200 nhưng schema lỗi | Dữ liệu không hợp lệ | Reject/quarantine |
| HTTP 429/503 hoặc timeout | Không biết có key hay không | Retry/circuit breaker, PENDING/FAILED |
| Lỗi quyền truy cập | Không được phép tra dữ liệu | Fail/alert, không bypass |
| Cache hết hạn + refresh lỗi | Chỉ còn stale data | Stale-if-error **nếu policy cho phép** |
| Replay nhận response khác | Không có version/snapshot cố định | Kết quả không tái lập; cần version pin/audit |

Với async lookup phải giới hạn số request đang chờ, timeout và buffer; response tới lệch thứ tự không được tự làm bản kết quả cũ ghi đè bản mới. Một API **chỉ trả latest state** không thể tự cung cấp lịch sử valid-time cho fact từ tuần trước.

## 21. Batch, micro-batch và streaming khác nhau thế nào?

**Batch:** chốt fact snapshot và reference snapshot, join/tổng hợp theo cùng một version, ghi manifest và commit. Nếu reference đổi giữa run, batch vẫn phải nhất quán với snapshot đã chọn. Muốn sửa lịch sử cần chạy lại hoặc phát hành report version mới.

**Micro-batch:** có thể pin ref version cho mỗi đợt offset, nhưng hai đợt liên tiếp có thể dùng hai version. Một **event-time window** có thể nhận fact ở nhiều micro-batch, nên pin theo từng batch **không tự đủ** nếu nghiệp vụ yêu cầu cùng valid-time history.

**Streaming liên tục:** fact và reference có hai tiến độ độc lập; consumer phải quyết định pending bao lâu, lúc nào công bố provisional/final, khi nào sửa hồi tố và cách giữ state.

| Câu hỏi | Batch | Micro-batch | Streaming |
|---|---|---|---|
| Phạm vi input | Snapshot hữu hạn | Offset range từng đợt | Nguồn liên tục |
| Reference consistency | Pin theo run | Pin theo đợt nếu policy cho phép | State/version/correction |
| Late event | Backfill/re-run | Có thể xuất hiện đợt sau | Watermark/late handling |
| Ref đổi khi đang tính | Chốt snapshot | Đổi giữa đợt có kiểm soát | Áp update/correction |
| Phục hồi | Run manifest/checkpoint | Checkpoint mỗi đợt | Fact/ref/state/sink checkpoint |
| Nguy cơ chính | Hai snapshot không nhất quán | Trộn phiên bản trong window | Out-of-order, backlog và fanout |

**Chunk/micro-batch không đồng nghĩa event-time window.** Một offset range có thể chứa fact thuộc nhiều cửa sổ và một cửa sổ có thể nhận dữ liệu từ nhiều đợt.

## 22. Đối soát cả fact và reference

Chỉ đo số record đã join không đủ để chứng minh kết quả đúng. Nếu mỗi fact logic hợp lệ có đúng một trạng thái hiện hành:

~~~text
uniqueValidatedFacts
  = matchedCurrent
  + pendingCurrent
  + unmatchedFinalCurrent
  + failedOrQuarantinedCurrent
~~~

Bất biến đúng khi các trạng thái **loại trừ lẫn nhau tại cùng checkpoint**, và đã loại duplicate/invalid fact theo hợp đồng. Một fact có nhiều revision output vẫn chỉ được đếm **một lần** trong current-state.

Với tổng hợp latest-state:

~~~text
aggregate(group)
  = sum(currentContribution(eventId, group))
    for all unique eventId with valid current contribution
~~~

Không cộng tất cả các bản audit/correction được append. Nếu fact chuyển nhóm, phải retract nhóm cũ trước hoặc cùng transaction với việc thêm nhóm mới.

### Các chiều phải đối soát

1. **Fact:** input messages, unique event IDs, duplicate/conflict, invalid records.
2. **Reference:** snapshot version, CDC position, update applied, stale/replay, conflict, DELETE.
3. **Join:** matched, pending, unmatched, stale, lookup failed.
4. **Corrections:** số fact bị ảnh hưởng, giá trị trước/sau, kết quả đã commit hay còn backlog.
5. **Aggregate:** tổng các đóng góp hiện hành theo snapshot, không nhân đôi.
6. **Provenance:** tìm được source ID, ref version, validFrom, policy và result revision cho một output.

Consumer lag bằng 0 **không chứng minh** reference mới, join đúng hoặc correction đã ghi xong.

## 23. Metric và cảnh báo vận hành

| Metric | Mục đích |
|---|---|
| `reference_snapshot_ready` | Dữ liệu nền đã bootstrap chưa |
| `reference_cdc_lag_seconds` | Trễ cập nhật ref từ nguồn |
| `reference_changes_applied_total` | Update tham chiếu được chấp nhận |
| `reference_conflicts_total` | Cùng slot/revision nhưng payload khác |
| `reference_deletes_total` | DELETE/tombstone được xử lý |
| `reference_cache_age_seconds` | Độ cũ cache |
| `reference_cache_hit_ratio` | Mức dùng cache |
| `reference_lookup_latency_seconds` | Latency lookup |
| `reference_lookup_failures_total{reason}` | Timeout, schema, unavailable |
| `enrichment_pending_facts` | Fact đang chờ ref |
| `enrichment_unmatched_final_total` | Fact chốt không có ref |
| `enrichment_corrections_total` | Số lần cập nhật output |
| `enrichment_correction_backlog` | Correction chưa commit |
| `enrichment_reference_stale_updates_total` | Update ref cũ/replay |
| `enrichment_state_bytes` | Dung lượng state |
| `enrichment_checkpoint_age_seconds` | Tuổi checkpoint an toàn |
| `enrichment_watermark_lag_seconds` | Event-time progress |
| `enrichment_sink_commit_errors_total` | Lỗi ghi correction/output |

Không dùng `eventId`, `productId` hoặc ID khách hàng cụ thể làm **metric label** vì cardinality lớn. Dùng log/trace/audit có kiểm soát nếu cần truy vết một trường hợp.

Cảnh báo khi: CDC ngừng tiến nhưng fact tiếp tục đến; cache vượt freshness SLA; pending tăng không giảm; correction fanout vượt ngân sách; sink commit lỗi; checkpoint không tiến; reference bootstrap chưa xong nhưng output đã được gắn `FINAL`.

## 24. Bộ kiểm thử bắt buộc

| Tình huống | Dữ liệu/thao tác | Kỳ vọng |
|---|---|---|
| Fact trước khi tăng giá | O1 10:03, giá mới 10:05 | Dùng giá 10:00 trong as-of |
| Fact sau khi tăng giá | O2 10:06 | Dùng giá 10:05 |
| Event tới trễ | O1 phát sinh 10:03, nhận 10:06 | Không lấy latest giá 10:06 khi policy là valid-time |
| Đúng biên | Event đúng 10:05 | Dùng bản bắt đầu 10:05 |
| Reference hồi tố | 10:08 công bố ref validFrom 10:02 | Correction O1, O2 không đổi |
| Revision cao hơn | Cùng validFrom, revision 1 → 2 | Revision 2 thay revision 1 |
| Revision cũ tới sau | Revision 1 sau revision 2 | Không ghi đè bản mới |
| Cùng revision, payload khác | Hai giá khác nhau cùng slot/revision | Conflict/quarantine |
| Fact replay | Cùng eventId, payload giống | Không nhân result |
| Fact ID xung đột | Cùng ID, quantity khác | Conflict |
| Reference chưa bootstrap | Fact đến khi state chưa sẵn | PENDING/NOT_READY |
| Key không tồn tại | Snapshot đã chốt không có product | Unmatched theo hợp đồng |
| Lookup timeout | API trả 503 | Không coi là missing key |
| Cache stale | Worker A v2, worker B v1 | Phù hợp version/freshness policy, không cùng gọi FINAL nếu yêu cầu pin |
| Multi-tenant | T1/P1, T2/P1 | Không join chéo |
| Overlap validity | Hai giá cùng hiệu lực | Phát hiện ambiguous |
| Gap validity | Fact không có phiên bản hợp lệ | Không tự kéo dài giá |
| DELETE | Reference bị xóa | Tombstone/historical policy |
| CDC snapshot handoff | UPDATE ở giữa snapshot và log | Không mất/nhân update |
| Log hết retention | Consumer offline dài | Báo lỗi, resnapshot/backfill |
| Fact/reference tiến độ độc lập | Hai nguồn có offset khác nhau | Checkpoint riêng theo nguồn/partition |
| Watermark tiến nhanh | Fact tiến tới 10:10, ref vẫn 10:04 | Không chốt sai kết quả |
| Correction vượt horizon | Backdate nhiều tháng | Audit/backfill, không im lặng bỏ |
| Hot reference key | Một update ảnh hưởng triệu fact | Bounded queue/backpressure |
| Crash sau ghi sink | Correction replay | Không nhân tổng |
| Crash trước commit sink | Checkpoint có nguy cơ vượt | Không mất correction |
| Rebalance/fencing | P1 chuyển worker | Khôi phục ref/fact state đúng |
| Tập fact rỗng | Không có fact, có ref updates | Không sinh fact giả |
| Bitemporal replay | Chốt trước và sau 10:08 | As-known-at khác đúng như hợp đồng |
| Aggregate chuyển nhóm | Ref đổi region VN → SG | Retract VN, add SG |
| Schema thay đổi | Giá/đơn vị tiền đổi kiểu | Version validation/migration |

Một test tốt phải assert cả **kết quả, ref version, trạng thái pending/final, các correction và checkpoint**, không chỉ số lượng hàng cuối.

## 25. Những sai lầm thường gặp

1. **Dùng giá reference hiện tại cho event quá khứ** khi hợp đồng yêu cầu as-of.
2. **Đánh đồng latest stream–table join với temporal historical join.**
3. **Chỉ giữ Map key → latest value**, làm mất lịch sử cần cho fact muộn.
4. **Dùng cache TTL làm bảo đảm dữ liệu luôn mới**, bỏ qua refresh lỗi/replica lag.
5. **Dùng arrival order để phân xử revision** không có nguồn thứ tự đáng tin.
6. **Dùng `updated_at` như commit sequence tuyệt đối** dù transaction/clock có thể lệch.
7. **Trộn snapshot update với delta update** và bỏ mất sự kiện trung gian.
8. **Không có snapshot + CDC handoff** nên mất cập nhật ở biên bootstrap.
9. **Không xử lý DELETE/tombstone**; giữ dữ liệu đã xóa.
10. **Tự điền giá 0 khi lookup không có kết quả**.
11. **Coi API timeout là key không tồn tại**.
12. **Bỏ khóa tenant/namespace khi join**, gây ghép sai.
13. **Bỏ qua overlap/gap effective interval**, nhân/cắt sai số liệu.
14. **Đánh dấu final trước khi ref state đủ tiến độ**.
15. **Dùng watermark fact để suy ref CDC đã hoàn tất**.
16. **Giữ fact/ref history vô hạn trong heap JVM**.
17. **Đặt TTL ngắn hơn correction horizon**.
18. **Chỉ cộng giá mới vào aggregate**, không retract giá cũ.
19. **Không lưu ref version/provenance**, không thể tái lập.
20. **Checkpoint fact và ref không nhất quán với sink**.
21. **Không kiểm soát hot reference key** gây fanout correction.
22. **Cho rằng cùng một report và live dashboard phải ra cùng số**, dù khác snapshot/policy.
23. **Chỉ đo consumer lag mà bỏ qua cache freshness và correction backlog**.
24. **Dùng DISTINCT để che reference conflicts** thay vì sửa dữ liệu.

## 26. Checklist thiết kế reference động trong event stream

- [ ] Đã chọn **latest-at-processing-time**, **valid-time as-of** hoặc **as-known-at snapshot**.
- [ ] Khóa join gồm đủ tenant/source/entity, normalize theo schema rõ ràng.
- [ ] Tham chiếu có version/revision và validFrom/validTo; không để overlap không kiểm soát.
- [ ] Đã phân biệt event time, valid time, processing time, knowledge time và CDC/log position.
- [ ] Có source of truth, quy tắc INSERT/UPDATE/DELETE, conflict, replay và backdate.
- [ ] Bootstrap snapshot + CDC có handoff đáng tin và khả năng restore khi hết log retention.
- [ ] Cache có freshness SLA, version pin, invalidation và chính sách refresh/lookup lỗi.
- [ ] Fact tới trước ref được giữ PENDING/UNKNOWN theo chính sách; không ép null/missing thành 0.
- [ ] Có hợp đồng công bố PROVISIONAL/FINAL, late-correction horizon và backfill.
- [ ] Có state/index để tìm fact chịu tác động khi ref đổi hồi tố.
- [ ] Correction dùng result revision, upsert/retraction hoặc rebuild nhất quán; không cộng trùng.
- [ ] TTL/retention cho ref history, fact, dedup và result state phù hợp yêu cầu replay/audit.
- [ ] Nếu phân tán, đã chọn keyed/broadcast/external lookup, lập kế hoạch rebalance và fencing.
- [ ] Checkpoint phối hợp fact position, ref position, state và sink commit.
- [ ] Có giới hạn queue, in-flight, backpressure, QPS và correction fanout.
- [ ] Có test late fact, late reference, backdate, DELETE, CDC handoff, crash, timeout và cross-tenant.
- [ ] Có metric ref freshness/version, pending, correction, state bytes, lag và reconciliation mismatch.
- [ ] Mỗi output có thể truy vết fact event ID, ref version, policy, event time và commit/revision.

**Ghi nhớ:** Dữ liệu tham chiếu **không phải hằng số** trong một luồng sự kiện. Enrichment đúng phải trả lời *phiên bản tham chiếu nào, có hiệu lực khi nào, được hệ thống biết từ lúc nào và kết quả được phép sửa đến đâu*. Trong **DATA_PROCESSING**, lịch sử tham chiếu, snapshot/CDC, event time, checkpoint, idempotent upsert/retraction và đối soát đầu-cuối là những yếu tố kết hợp để pipeline tiếp tục đúng khi tham chiếu thay đổi trong lúc batch, micro-batch hoặc streaming phân tán đang chạy.
