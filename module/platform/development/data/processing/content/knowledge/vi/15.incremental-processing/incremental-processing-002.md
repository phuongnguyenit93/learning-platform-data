# Xác định mốc tiến độ theo phiên bản, vị trí hoặc thời gian

## 1. Xử lý tăng dần cần một mốc có ý nghĩa

Trong module **DATA_PROCESSING**, một pipeline đọc và chuẩn hóa dữ liệu, lọc, biến đổi, join, gom nhóm và tổng hợp bằng Java Collections, Stream API hoặc các nền tảng batch, streaming, phân tán. Khi dữ liệu liên tục bổ sung và cập nhật, không phải lúc nào cũng hợp lý để đọc lại toàn bộ nguồn. **Xử lý tăng dần (incremental processing)** tìm phần thay đổi kể từ lần xử lý đã được xác nhận, áp dụng chúng vào trạng thái/kết quả trước đó rồi lưu dấu tiến độ mới.

Ví dụ, hệ thống đơn hàng có 2 triệu bản ghi. Sau đợt tính báo cáo tối qua, hôm nay có 500 đơn mới, 30 đơn sửa số tiền và 5 đơn bị hủy. Pipeline cần xử lý **535 thay đổi** này, không nhất thiết đọc lại 2 triệu dòng. Tuy nhiên, muốn kết quả đúng, cần trả lời:

1. Thay đổi nào đã **được công bố an toàn** vào đầu ra?
2. Thay đổi nào xuất hiện **sau mốc đã lưu** và cần đọc tiếp?
3. Mốc là **phiên bản**, **vị trí** hay **thời gian**; ai cấp và bảo đảm thứ tự của nó?
4. Nếu job lỗi, nguồn thay đổi tiếp, hoặc sự kiện tới muộn, mốc có làm bỏ sót hoặc xử lý trùng không?
5. Nếu một đơn được sửa/hủy, pipeline **điều chỉnh kết quả cũ** hay chỉ cộng thêm một dòng?

**Mốc tiến độ (progress marker)** không chỉ là một con số để log. Nó là một phần của **hợp đồng xử lý** giữa nguồn, bộ xử lý, trạng thái trung gian, sink và cơ chế khôi phục.

Bài này phân tích ba kiểu mốc thường gặp — **phiên bản, vị trí và thời gian** — và cách quyết định loại nào đủ tin cậy cho từng bài toán.

## 2. Phân biệt mốc đọc, mốc xử lý và mốc đã cam kết

Một sự kiện có thể được reader lấy khỏi nguồn nhưng còn ở queue; worker có thể biến đổi xong nhưng chưa ghi sink; sink có thể đã ghi thành công trong khi checkpoint vẫn ở mốc cũ.

| Khái niệm | Ý nghĩa | Có nên dùng ngay để bỏ qua dữ liệu sau restart? |
| --- | --- | --- |
| **Read position** | Vị trí gần nhất reader đã đọc hoặc đệm | **Không**; dữ liệu có thể chưa xử lý/ghi |
| **Processed position** | Phần đã qua logic kiểm tra/biến đổi | **Chưa đủ** nếu output/state chưa bền vững |
| **Committed progress** | Mốc nguồn đã được xác nhận theo hợp đồng cùng kết quả/state tương ứng | **Có điều kiện**: phải khôi phục nhất quán |
| **Upper bound / high-water mark của đợt chạy** | Giới hạn trên của tập thay đổi sẽ xét trong một đợt | **Không đồng nghĩa** mốc đã xử lý xong |
| **Checkpoint** | Bản ghi bền vững gồm mốc nguồn và state/metadata cần khôi phục | Chỉ đáng tin khi liên kết đúng với phiên bản nguồn và sink |

Một quy ước đơn giản cho nguồn có sequence số nguyên tăng dần:

> `lastCommittedSequence = 103` nghĩa là **mọi thay đổi có sequence ≤ 103 trong phạm vi nguồn đã được giải quyết và cam kết**, lần tiếp theo chỉ xét sequence **> 103**.

Một API khác có thể dùng `nextOffset = 104`, nghĩa là bản ghi 104 là bản **kế tiếp chưa được cam kết**. Cả hai quy ước đều dùng được, nhưng không được trộn **last processed** với **next to read**. Hãy ghi rõ tên trường, cận mở/đóng, phạm vi partition và nguồn tạo mốc.

~~~mermaid
flowchart LR
    A["Checkpoint đã cam kết L"] --> B["Chốt giới hạn đọc H"]
    B --> C["Đọc thay đổi (L, H]"]
    C --> D["Validate / normalize / dedup"]
    D --> E["Áp thay đổi và ghi sink"]
    E --> F["Commit checkpoint đến mốc đã hoàn tất"]
    F --> G["Đọc batch kế tiếp"]
    D --> X["Lỗi trước commit"]
    E --> X
    X --> A
~~~

Khi một batch lỗi trước commit, có thể cần đọc lại. Để không tạo kết quả trùng hoặc làm lùi trạng thái, phải có **đầu ra idempotent**, **áp dụng phiên bản có điều kiện**, hoặc **transaction** giữa output và checkpoint theo phạm vi hệ thống thực sự hỗ trợ.

## 3. Chọn mốc theo phiên bản

**Version marker** thường là số thứ tự sửa đổi hoặc phiên bản được nguồn cấp. Nhưng cần phân biệt ít nhất ba loại:

| Loại phiên bản | Ví dụ | Phạm vi có thể dùng |
| --- | --- | --- |
| Phiên bản của **một thực thể** | `orderId=DH01, revision=7` | Chọn trạng thái mới nhất cho **chính DH01**; chưa chắc xác định tiến độ toàn nguồn |
| Phiên bản của **dòng thay đổi / giao dịch** | `commitSequence=10583` hoặc LSN | Có thể dùng làm mốc tiến độ nguồn nếu có thứ tự, retention và ngữ nghĩa nhất quán |
| Phiên bản **schema/quy tắc/snapshot** | `schema=v3`, `snapshot=2026-W47` | Định danh cách hiểu hoặc lát cắt dữ liệu, **không tự thay thế** mốc đọc từng thay đổi |

### 3.1. Phiên bản theo thực thể không phải mốc tiến độ chung

Giả sử nguồn có các thay đổi:

| Vị trí xuất hiện | Thực thể | Revision |
| ---: | --- | ---: |
| 101 | DH01 | 10 |
| 102 | DH02 | 1 |
| 103 | DH01 | 11 |

Nếu lưu `lastRevision = 10` cho **toàn hệ thống** và đợt sau truy vấn `revision > 10`, bản cập nhật `DH02 revision 1` có thể bị bỏ qua, dù nó mới hơn theo vị trí nguồn. Revision của các thực thể khác nhau thường **không so sánh như một đồng hồ toàn cục**.

Cách đúng có thể là:

- Lưu `maxRevision` **theo từng orderId** để giải quyết sự kiện mới/cũ khi cập nhật trạng thái; và
- Lưu **một cursor nguồn riêng** (ví dụ commit sequence, offset log) để biết đã đọc đến đâu.

Một số nguồn phát **global commit sequence** đơn điệu; khi có hợp đồng đảm bảo, nó có thể làm mốc toàn cục. Cần xác nhận số đó thực sự phản ánh **thứ tự công bố giao dịch**, không chỉ là số được phát trước khi transaction commit rồi có thể xuất hiện trễ.

### 3.2. Xử lý version cao, version bằng và version thấp

Khi đã có trạng thái hiện hành `version = 7` cho DH01:

- Nhận `version = 8`: áp dụng bản mới (bao gồm sửa đổi hoặc tombstone nếu có).
- Nhận lại `version = 7` cùng payload: có thể là **bản gửi lại**; giữ nguyên state.
- Nhận `version = 7` nhưng payload khác: **xung đột cùng phiên bản**; cảnh báo/cách ly theo hợp đồng.
- Nhận `version = 6`: sự kiện cũ đến trễ; không ghi đè version 7.

Điều này giúp **trạng thái không bị lùi** nếu dữ liệu đến đảo thứ tự, nhưng không đồng nghĩa reader đã đi qua hết các thay đổi ở nguồn. Để tiếp tục sau crash, vẫn cần mốc commit nguồn phù hợp.

**Tombstone/xóa:** version cao nhất có thể biểu thị xóa thực thể. Nếu lọc bỏ tombstone trước khi chọn phiên bản, trạng thái cũ sẽ bị “phục sinh”. Với báo cáo hiện hành, chọn version có thẩm quyền rồi mới quyết định thực thể có được hiển thị/tính tổng hay không.

## 4. Chọn mốc theo vị trí

**Position marker** đại diện cho chỗ đã xử lý trong một nguồn có thứ tự. Nó thường phù hợp nhất khi nguồn có **nhật ký thay đổi bền vững**.

| Nguồn | Dạng vị trí | Điều kiện cần kiểm tra |
| --- | --- | --- |
| Tệp bất biến | `fileVersion + byteOffset` hoặc record index | File không bị ghi đè, offset trỏ đúng ranh giới bản ghi/encoding |
| Các tệp trong manifest | `manifestVersion, fileId, offset` | Danh sách tệp và thứ tự ổn định; file cũ còn truy cập được |
| Kafka/log phân vùng | `topic, partition, nextOffset` | Mỗi partition có cursor riêng; offset chưa hết retention |
| CDC từ database | `LSN / binlog position / resume token` | Nguồn giữ lịch sử thay đổi và ngữ nghĩa transaction |
| API trả cursor | `nextPageToken` hoặc continuation token | Token còn hợp lệ; cùng filter, quyền và phiên bản lát cắt dữ liệu |
| Append-only change table | `commitSequence` tăng dần | Không sinh bản ghi quá khứ sau khi mốc đã được chốt |

**Vị trí không có nghĩa là thời điểm nghiệp vụ.** Một bản sửa dữ liệu lúc 09:00 có thể được ghi vào log lúc 09:30, nên vị trí trong log sau một sự kiện xảy ra lúc 09:20. Nếu mục tiêu là nhận **mọi thay đổi** kể từ lần trước, vị trí commit của log thường đáng tin hơn thời gian sự kiện — với điều kiện retention và cơ chế phát thay đổi phù hợp.

### 4.1. Không có một offset duy nhất cho nhiều partition

Kafka có offset **theo từng partition**. Ví dụ mốc đã cam kết:

~~~yaml
source: orders-events
topic_version: "orders-v2"
next_offsets:
  partition_0: 120
  partition_1: 87
  partition_2: 206
~~~

Điều đó nghĩa là partition 0 sẽ tiếp tục từ offset 120, partition 1 từ 87 và partition 2 từ 206 theo ngữ nghĩa Kafka. Không dùng `max(120,87,206)` làm offset cho tất cả partition. Việc rebalance, scale worker hoặc đổi số partition đòi quản lý quyền sở hữu và chuyển checkpoint tương ứng; không được áp cursor của partition này lên partition khác.

### 4.2. Những sự cố phá vỡ tính hợp lệ của vị trí

- **Offset hết retention:** log đã xóa đoạn chưa đọc; không được tự nhảy lên offset mới nhất rồi khẳng định xử lý đủ.
- **Tệp bị truncate hoặc ghi đè:** cùng đường dẫn nhưng nội dung khác; offset cũ có thể trỏ vào dữ liệu khác.
- **Nguồn được xây lại:** sequence có thể bắt đầu lại từ 1; cần định danh `sourceGeneration`/snapshot để không coi 1 là cũ hơn 500 của nguồn trước.
- **Token API hết hạn:** phải có phương án tái lấy snapshot hoặc đồng bộ lại; không suy đoán token mới.
- **Đọc batch bất đồng bộ:** nếu vị trí 105 chưa hoàn tất nhưng 106 đã xong, không được cam kết mốc bao phủ 105 trừ khi checkpoint chứa đủ trạng thái để xử lý phần thiếu theo hợp đồng.

Vị trí cho phép **tiếp tục đọc**, còn **tính đầy đủ nghiệp vụ** phụ thuộc cả chất lượng nguồn, cách áp thay đổi và sự nhất quán của checkpoint.

## 5. Chọn mốc theo thời gian

Thời gian là cách đánh dấu tiến độ quen thuộc khi không có change log hoặc API cursor đáng tin cậy, ví dụ truy vấn database theo `updated_at`. Nhưng một timestamp có thể mang nhiều ngữ nghĩa.

| Trường thời gian | Thể hiện điều gì? | Có thích hợp làm cursor đồng bộ? |
| --- | --- | --- |
| `event_time` | Thời điểm nghiệp vụ xảy ra | **Không tự đủ**: sự kiện có thể tới muộn |
| `created_at` | Thời điểm tạo thực thể | Chỉ có thể tìm bản tạo mới; thường không bắt được cập nhật/xóa |
| `updated_at` | Thời điểm hệ nguồn ghi nhận cập nhật | Có điều kiện: cần chính sách clock, commit, độ chính xác và cập nhật |
| `ingested_at` | Thời điểm một hệ ingest nhận dữ liệu | Phù hợp trong phạm vi hệ ingest nếu được gán nhất quán và có thứ tự |
| `processed_at` | Thời điểm job xử lý | Không xác định bản nào **đã thay đổi ở nguồn** |
| **Event-time watermark** | Ước lượng tiến độ theo thời gian sự kiện trong streaming | Dùng cho cửa sổ/late event, **không thay** checkpoint nguồn |

### 5.1. Chỉ lưu timestamp thường làm mất các bản ghi trùng mốc

Giả sử có ba bản ghi với `updated_at = 2026-11-29T09:00:00Z`:

| updated_at (UTC) | orderId | amount |
| --- | --- | ---: |
| 09:00:00 | DH01 | 100 |
| 09:00:00 | DH02 | 200 |
| 09:00:00 | DH03 | 300 |

Job chỉ kịp xử lý DH01 rồi lưu timestamp `09:00:00`, lần sau truy vấn `updated_at > '09:00:00'` sẽ **bỏ sót DH02 và DH03**. Đổi thành `>=` thì có thể đọc lại nhiều bản ghi, nhưng nếu không có dedup/idempotency sẽ tạo kết quả trùng; hơn nữa vẫn chưa giải quyết việc cùng timestamp có nhiều trang dữ liệu.

Khi nguồn phù hợp, một **cursor ghép có thứ tự** có thể dùng:

\[
K=(updatedAt,\ id)\quad\text{sắp tăng theo cả hai thành phần}
\]

Sau khi hoàn thành `(09:00:00, DH01)`, đợt tiếp theo đọc các khóa **lớn hơn** nó theo thứ tự từ điển. Nếu cùng timestamp, DH02 và DH03 vẫn được xét.

~~~sql
SELECT order_id, updated_at, amount_dong
FROM orders
WHERE (updated_at > :last_updated_at)
   OR (updated_at = :last_updated_at
       AND order_id > :last_order_id)
ORDER BY updated_at ASC, order_id ASC
LIMIT 100;
~~~

**Giới hạn thiết yếu:** cách này chỉ đúng nếu các lần thay đổi cần phát hiện **không được công bố muộn với một khóa sắp xếp nhỏ hơn hoặc bằng checkpoint**. Ví dụ transaction tạo DH00 với `updated_at = 09:00:00` nhưng commit **sau** khi job đã lưu `(09:00:00,DH01)`; lần sau truy vấn `K > checkpoint` sẽ không thấy DH00. Khóa ghép giải quyết **hòa timestamp trong thứ tự đã quan sát**, không tạo ra thứ tự commit toàn cục nếu nguồn không có bảo đảm đó.

Thêm nữa, `(updated_at, order_id)` trên một bảng **trạng thái hiện hành** thường không lưu mọi lần sửa. Nếu một đơn được cập nhật hai lần giữa hai đợt, job có thể chỉ thấy bản cuối. Điều đó có thể đủ cho **đồng bộ ảnh trạng thái cuối**, nhưng không đủ cho **đếm số lần đổi trạng thái** hay dựng lịch sử sự kiện.

### 5.2. Giải pháp cho timestamp không đủ tin cậy

- **Ưu tiên CDC/change log** khi cần mọi thay đổi, delete và thứ tự commit có thẩm quyền.
- **Dùng snapshot nhất quán** và giới hạn trên được chốt nếu hệ nguồn có khả năng tạo lát cắt không thay đổi trong lúc đọc.
- **Dùng vùng chồng lặp (lookback/overlap)**, ví dụ đọc lại 10 phút gần nhất, kết hợp upsert/dedup; đây là **giảm rủi ro** khi mức trễ có giới hạn, không bảo đảm tuyệt đối nếu dữ liệu có thể tới muộn hơn vùng chồng lặp.
- **Phát hiện gaps và đối soát định kỳ** với snapshot toàn phần để tìm dữ liệu bị bỏ sót hoặc sai lệch.
- **Không dùng đồng hồ máy worker** làm mốc “đã nhận mọi thay đổi đến đây”, trừ khi nguồn đưa ra bảo đảm đồng bộ và thời điểm commit tương ứng.

### 5.3. Event-time watermark không phải checkpoint

Trong streaming, watermark `W = 09:00` có thể dùng để đánh giá dữ liệu trước 09:00 là đã phần lớn tới, phục vụ chính sách **đóng cửa sổ** hoặc nhận sự kiện muộn. Watermark thường là **ước lượng tiến độ theo event time**, tùy engine và chính sách out-of-order, không khẳng định mọi sự kiện trước 09:00 đã được xử lý và ghi sink bền vững.

Một hệ thống có thể có:

~~~text
Kafka committed next offset: 1230
Event-time watermark: 2026-11-29T09:00:00Z
Processing time:       2026-11-29T09:07:15Z
~~~

Ba giá trị trả lời **ba câu hỏi khác nhau**: đọc lại từ đâu, cửa sổ thời gian nào được xem là tiến triển, và máy đang chạy lúc nào. Không được dùng watermark thay offset sau restart.

## 6. Chốt cận trên (high-water mark) cho một đợt tăng dần

Với nguồn thay đổi **append-only có commit sequence tăng và đã công bố**, một đợt batch có thể xử lý những thay đổi thỏa:

\[
L < sequence \le H
\]

Trong đó:

- **L** là mốc bền vững cuối cùng đã cam kết ở đầu đợt.
- **H** là **giới hạn trên đã chốt** tại thời điểm lấy một lát cắt nguồn nhất quán.
- Mốc checkpoint được **nâng dần theo từng batch hoàn tất**, không nhảy thẳng đến H chỉ vì đã xác định H.

Ví dụ `L=100`, `H=108` và job xử lý thành ba batch:

| Batch | Thay đổi xử lý | Checkpoint trước | Checkpoint sau khi commit |
| --- | --- | ---: | ---: |
| 1 | 101, 102, 103 | 100 | 103 |
| 2 | 104, 105, 106 | 103 | 106 |
| 3 | 107, 108 | 106 | 108 |

Nếu job chết sau batch 1, khởi động lại từ `sequence > 103` (hoặc sau checkpoint phù hợp), nên **không bỏ** các thay đổi 104–108. Nếu batch 2 đã ghi sink nhưng chưa lưu checkpoint, các thay đổi 104–106 có thể được gửi lại; cần sink idempotent hoặc giao dịch.

### 6.1. Vì sao phải chốt H?

Nếu job liên tục truy vấn phần “mới nhất” trên nguồn đang thay đổi, đợt batch có thể không bao giờ kết thúc, khó đối soát phạm vi và khó phát hành báo cáo có cùng snapshot. Chốt H giúp xác định **đợt này nhận trách nhiệm với tập thay đổi nào**; các thay đổi mới sau H thuộc đợt sau.

Một yêu cầu quan trọng: H cần đến từ **nguồn có tính nhất quán phù hợp**. Lấy `MAX(sequence)` tại một thời điểm rồi truy vấn bảng có thể cập nhật/xóa bản ghi hoặc transaction được công bố lệch thứ tự không tự bảo đảm toàn bộ thay đổi trong khoảng đã sẵn sàng. CDC commit position hoặc snapshot transaction với mức cô lập thích hợp thường đáng tin cậy hơn.

### 6.2. Khi nào được chuyển checkpoint?

Chỉ nâng mốc sau khi:

1. Mỗi sự kiện trong khoảng được **parse/validate**, xử lý hoặc đưa vào quarantine theo chính sách có dấu vết.
2. Các phép biến đổi, join, cập nhật state hoặc đóng góp tổng hợp đã hoàn thành theo hợp đồng.
3. Đầu ra tương ứng đã được ghi **an toàn**, hoặc cơ chế transaction/checkpoint của engine bảo đảm khôi phục nhất quán.
4. Mốc mới và thông tin state/sink được cam kết theo thiết kế.

**Không** nâng mốc chỉ vì reader đã đọc xong hoặc vì queue đã nhận đủ batch. Nếu một record không hợp lệ, hệ thống phải quyết định dừng ở đó hay ghi bền vững vào DLQ/quarantine rồi mới tiếp tục; không âm thầm bỏ qua và coi là đã xử lý.

## 7. Ví dụ Java 17: tiến độ theo commit sequence và phiên bản thực thể

Ví dụ này minh họa một **change log bất biến** mà mỗi dòng có `sourceSequence` duy nhất, tăng dần theo thứ tự commit. Mỗi đơn cũng có `revision` tăng **riêng cho đơn đó**. Như vậy:

- `sourceSequence` là **mốc đọc tăng dần**, dùng để lấy thay đổi tiếp theo.
- `revision` là **mốc lựa chọn trạng thái thực thể**, dùng để không bị bản cũ ghi đè.
- `Checkpoint.lastSequence` là **vị trí cuối đã cam kết**, lần sau đọc bản có sequence lớn hơn.
- `Store.commitBatch` phải gắn việc cập nhật trạng thái đơn và checkpoint trong **một giao dịch** theo hợp đồng. Phần cài đặt trong bộ nhớ bên dưới chỉ **mô phỏng** thao tác nguyên tử trong một JVM, chưa bền vững sau crash.

Dữ liệu minh họa:

| sourceSequence | orderId | revision | amountCents | deleted | Diễn giải |
| ---: | --- | ---: | ---: | --- | --- |
| 101 | DH01 | 1 | 10000 | false | Tạo đơn |
| 102 | DH02 | 1 | 20000 | false | Tạo đơn khác |
| 103 | DH01 | 3 | 13000 | false | Cập nhật mới |
| 104 | DH01 | 2 | 12000 | false | Cập nhật cũ đến muộn |
| 105 | DH02 | 2 | 20000 | true | Xóa DH02 |
| 106 | DH03 | 1 | 7000 | false | Tạo DH03 |

Đích sau khi áp đủ là **DH01 revision 3 = 13000**, **DH02 đã xóa**, **DH03 revision 1 = 7000**. Tổng trên các đơn còn hiệu lực là **20000 cents**, không phải tổng của sáu dòng change log.

~~~java
import java.util.*;
import java.util.stream.Collectors;

public final class IncrementalProgressExample {
    private IncrementalProgressExample() {}

    public record Change(
            long sourceSequence,
            String orderId,
            long revision,
            long amountCents,
            boolean deleted) {}

    public record Current(
            long revision,
            long amountCents,
            boolean deleted) {}

    // Quy ước: lastSequence là sequence cuối đã xử lý và commit.
    public record Checkpoint(String sourceId, long lastSequence) {}

    public interface Store {
        Checkpoint load();

        // Trong hệ thật: một transaction kiểm tra expected, áp batch
        // vào bảng trạng thái rồi ghi next checkpoint cùng lần commit.
        void commitBatch(
                Checkpoint expected,
                Checkpoint next,
                List<Change> changes);

        Map<String, Current> snapshot();
    }

    public static final class MemoryStore implements Store {
        private Checkpoint checkpoint;
        private Map<String, Current> state = Map.of();

        public MemoryStore(String sourceId, long initialSequence) {
            this.checkpoint = new Checkpoint(
                    Objects.requireNonNull(sourceId), initialSequence);
        }

        @Override
        public synchronized Checkpoint load() {
            return checkpoint;
        }

        @Override
        public synchronized void commitBatch(
                Checkpoint expected,
                Checkpoint next,
                List<Change> batch) {

            if (!checkpoint.equals(expected)
                    || !next.sourceId().equals(expected.sourceId())
                    || next.lastSequence() < expected.lastSequence()) {
                throw new IllegalStateException(
                        "Stale or invalid checkpoint");
            }

            Map<String, Current> staged = new HashMap<>(state);
            long prevSequence = expected.lastSequence();

            for (Change change : batch) {
                if (change.sourceSequence() <= prevSequence
                        || change.sourceSequence() > next.lastSequence()) {
                    throw new IllegalArgumentException(
                            "Unexpected source sequence");
                }
                prevSequence = change.sourceSequence();

                Current incoming = new Current(
                        change.revision(),
                        change.amountCents(),
                        change.deleted());
                staged.compute(change.orderId(), (key, old) -> {
                    if (old == null
                            || incoming.revision() > old.revision()) {
                        return incoming;
                    }
                    if (incoming.revision() == old.revision()
                            && !incoming.equals(old)) {
                        throw new IllegalStateException(
                                "Conflicting revision: " + key);
                    }
                    return old; // Bản cũ hoặc retry cùng phiên bản.
                });
            }

            if (batch.isEmpty()
                    || prevSequence != next.lastSequence()) {
                throw new IllegalArgumentException(
                        "Checkpoint does not cover batch end");
            }

            // Snapshot và checkpoint cùng đổi dưới khóa của một JVM;
            // vẫn KHÔNG là durable transaction sau mất điện.
            state = Map.copyOf(staged);
            checkpoint = next;
        }

        @Override
        public synchronized Map<String, Current> snapshot() {
            return state;
        }
    }

    private static void validateSource(List<Change> source) {
        long previous = 0L;
        for (Change c : source) {
            Objects.requireNonNull(c, "change");
            if (c.sourceSequence() <= previous
                    || c.revision() <= 0
                    || c.orderId() == null
                    || c.orderId().isBlank()
                    || c.amountCents() < 0) {
                throw new IllegalArgumentException(
                        "Invalid or unordered source: " + c);
            }
            previous = c.sourceSequence();
        }
    }

    public static void applyIncrementally(
            String sourceId,
            List<Change> immutableSource,
            int batchSize,
            Store store) {

        Objects.requireNonNull(sourceId);
        Objects.requireNonNull(immutableSource);
        Objects.requireNonNull(store);
        if (batchSize <= 0) {
            throw new IllegalArgumentException("batchSize must be > 0");
        }
        validateSource(immutableSource);

        Checkpoint current = store.load();
        if (!sourceId.equals(current.sourceId())) {
            throw new IllegalStateException("Source generation changed");
        }

        // Giới hạn H của lát cắt bất biến, chốt một lần cho đợt này.
        long highWater = immutableSource.isEmpty()
                ? current.lastSequence()
                : immutableSource.get(immutableSource.size() - 1)
                        .sourceSequence();

        while (true) {
            long lower = current.lastSequence();
            List<Change> batch = immutableSource.stream()
                    .filter(c -> c.sourceSequence() > lower
                            && c.sourceSequence() <= highWater)
                    .limit(batchSize)
                    .collect(Collectors.toList());

            if (batch.isEmpty()) return;

            long lastInBatch =
                    batch.get(batch.size() - 1).sourceSequence();
            Checkpoint next = new Checkpoint(sourceId, lastInBatch);

            store.commitBatch(current, next, batch);
            current = next;
        }
    }

    public static void main(String[] args) {
        List<Change> log = List.of(
                new Change(101, "DH01", 1, 10000, false),
                new Change(102, "DH02", 1, 20000, false),
                new Change(103, "DH01", 3, 13000, false),
                new Change(104, "DH01", 2, 12000, false),
                new Change(105, "DH02", 2, 20000, true),
                new Change(106, "DH03", 1, 7000, false));

        Store store = new MemoryStore("orders-log-generation-1", 100L);
        applyIncrementally(
                "orders-log-generation-1", log, 2, store);

        // Chạy lại cùng snapshot: không có thay đổi cần áp mới.
        applyIncrementally(
                "orders-log-generation-1", log, 2, store);

        Map<String, Current> result = store.snapshot();
        System.out.println(store.load()); // lastSequence=106
        System.out.println(result.get("DH01")); // revision=3
        System.out.println(result.get("DH02").deleted()); // true

        long activeTotal = result.values().stream()
                .filter(value -> !value.deleted())
                .mapToLong(Current::amountCents)
                .reduce(0L, Math::addExact);
        System.out.println(activeTotal); // 20000
    }
}
~~~

### 7.1. Điểm cần đọc đúng trong ví dụ

**Một là**, `sourceSequence` và `revision` **giải quyết hai vấn đề khác nhau**. Thay đổi có `sequence = 104` đến sau thay đổi `sequence = 103`, nhưng vì `revision = 2` thấp hơn revision 3 đang lưu, nó không thể ghi đè DH01.

**Hai là**, `batchSize = 2` chia nguồn thành ba lượt commit: sequence 101–102, 103–104, 105–106. Mốc chỉ tăng sau mỗi `commitBatch` thành công. Nếu một batch lỗi trước khi commit, checkpoint vẫn chỉ đến batch trước đó.

**Ba là**, `MemoryStore` dùng một khóa `synchronized` để staging và thay đồng thời map/checkpoint trong **bộ nhớ một tiến trình**. Điều này có ích để hiểu nguyên tử logic, **không** có bảo đảm khi hệ thống mất điện hoặc nhiều tiến trình sử dụng chung storage. Với production, cần transaction thực trên một kho bền vững, hoặc cơ chế sink idempotent + checkpoint/state của engine được hỗ trợ.

**Bốn là**, hàm ví dụ tìm batch bằng cách quét lại toàn bộ `List` trong mỗi vòng. Đó là lựa chọn để mã minh họa ngắn và rõ, **không** phải thuật toán truy xuất tối ưu cho nguồn lớn. Khi thực tế chạy trên change log hoặc database, nên truy cập bằng index/cursor và chỉ đọc trang tiếp theo.

**Năm là**, dữ liệu minh họa không có nhiều tenant. Nếu `orderId` chỉ duy nhất trong từng tenant, khóa trạng thái phải chuyển thành `(tenantId, orderId)`; không tự gộp mọi DH01 từ các tenant vào một bản.

**Sáu là**, code giả định `sourceSequence` đại diện cho các thay đổi **đã công bố theo thứ tự có thẩm quyền**. Nếu sequence chỉ được cấp trước commit mà transaction cũ có thể xuất hiện muộn sau khi checkpoint đã vượt qua nó, nguồn không đáp ứng giả định; cần dùng CDC commit position hoặc snapshot thích hợp.

## 8. SQL: đọc tăng dần từ change log hay bảng hiện hành?

### 8.1. Append-only change log đáng tin hơn khi cần lịch sử

Giả sử bảng `order_changes` chứa mọi thay đổi đã commit, với `commit_seq` tăng theo thứ tự công bố:

~~~sql
SELECT commit_seq, order_id, revision, amount_cents, deleted
FROM order_changes
WHERE commit_seq > :last_committed_seq
  AND commit_seq <= :high_water_seq
ORDER BY commit_seq ASC
LIMIT :batch_size;
~~~

Sau khi xử lý đủ số dòng trong batch, có thể lưu `last_committed_seq` bằng `commit_seq` của **dòng cuối đã hoàn thành**. Khi batch lọc bỏ bản ghi vì quy tắc nghiệp vụ, dòng đó vẫn phải được đánh dấu **đã giải quyết** trước khi mốc đi qua; không được để một bản ghi lỗi chưa xử lý bị che bởi mốc đã tăng.

Ở mức ý tưởng, nếu output/state và checkpoint cùng trong một database giao dịch:

~~~text
BEGIN TRANSACTION
  Kiểm tra checkpoint hiện hành == expected
  Áp INSERT/UPDATE/DELETE theo khóa và revision có thẩm quyền
  Ghi mốc last_committed_seq = last_sequence_in_batch
COMMIT TRANSACTION
~~~

Khi source/sink ở hai hệ thống khác nhau, không có transaction chung một cách mặc định. Cần thiết kế output idempotent, transaction được engine hỗ trợ, outbox hoặc giao thức commit riêng phù hợp.

### 8.2. Bảng hiện hành theo updated_at

Khi chỉ có bảng `orders` hiện hành, dùng `updated_at` có thể phù hợp để đồng bộ **trạng thái cuối cùng** với các giới hạn cụ thể:

~~~sql
SELECT order_id, updated_at, amount_cents, status
FROM orders
WHERE updated_at > :last_time
   OR (updated_at = :last_time AND order_id > :last_id)
ORDER BY updated_at ASC, order_id ASC
LIMIT :batch_size;
~~~

Hãy xác nhận:

- Mỗi cập nhật đều thay `updated_at` theo chính sách tin cậy, không cho sửa lùi thời gian mà vẫn kỳ vọng bắt được.
- Có cơ chế snapshot/cận trên hoặc bảo đảm thứ tự công bố, để không xuất hiện một dòng mới với khóa sort **nhỏ hơn checkpoint** đã lưu.
- **Xóa cứng** khỏi bảng sẽ không còn dòng để truy vấn; cần tombstone, soft delete hoặc change log.
- Nếu cùng đơn bị sửa nhiều lần giữa hai lượt đọc, đây là **đồng bộ ảnh trạng thái**, không thể phục dựng tất cả sự kiện.
- Khóa kết hợp `(updated_at, order_id)` chỉ có ý nghĩa trong cùng chuẩn timezone, precision và collation.
- Nếu cursor bị mất/không hợp lệ, phải có phương án snapshot lại và đối soát, không tự chọn timestamp hiện tại.

## 9. Batch, streaming và phân tán sử dụng mốc ra sao?

### 9.1. Batch định kỳ

Một job chạy mỗi giờ thường có:

1. Mốc cam kết cũ `L` và định danh nguồn/snapshot.
2. Cận trên `H` mới chốt từ nguồn.
3. Tập thay đổi trong khoảng `(L, H]`.
4. Trạng thái fact/dimension và kết quả đã tính từ các đợt trước.
5. Bộ kiểm tra số dòng/số version/số lỗi trong đợt.
6. Mốc cam kết mới sau khi sink hoàn tất.

Nếu nguồn đã có global change sequence, cách này cho từng đợt **khép kín và dễ đối soát**. Nếu truy vấn theo thời gian nhưng đồng hồ nguồn không ổn định, khoảng thời gian một giờ trên lịch **không tự** bảo đảm mọi cập nhật đều nằm trong đúng đợt. Cần dùng mốc nguồn có thẩm quyền hoặc cơ chế overlap/backfill.

**Tránh đánh đồng thời gian lịch chạy với tiến độ:** job chạy lúc 10:00 không có nghĩa nó đã xử lý mọi thay đổi xảy ra trước 10:00, nhất là khi dữ liệu được truyền qua nhiều dịch vụ và có độ trễ.

### 9.2. Streaming và cửa sổ thời gian

Trong streaming, offset/LSN thường tiến liên tục; checkpoint kết hợp vị trí nguồn với:

- Trạng thái khử trùng `eventId`.
- Revision/state hiện hành theo `orderId`.
- Tổng/số lượng theo `(region, window)`.
- Dữ liệu join hai nguồn đang chờ khớp.
- Watermark, phiên bản schema/quy tắc và kết quả đã phát.

Sự kiện đến muộn theo **event time** vẫn có thể có offset nguồn **mới**. Pipeline đọc nó theo offset, rồi dùng timestamp và chính sách window để cập nhật, bỏ theo hợp đồng hoặc phát bản điều chỉnh. Không dùng watermark để “skip offset cũ”, và không dùng offset để suy đoán rằng mọi cửa sổ trước một thời điểm đã hoàn tất.

Khi stream không có điểm kết thúc, thường không có **H cố định toàn đời**; mỗi checkpoint hoặc đợt micro-batch có giới hạn nguồn riêng, được engine quản lý.

### 9.3. Phân tán nhiều partition và nhiều nguồn

Một checkpoint trong hệ phân tán thường là **vector vị trí**:

\[
P=(p_0,p_1,\dots,p_{n-1})
\]

Mỗi `p_i` là tiến độ của partition `i`. Cần lưu đúng **generation/epoch** khi rebalance, không để worker mất quyền ghi checkpoint mới hơn. Nếu có state join giữa hai luồng, phải khôi phục những nguồn và state ở một **lát cắt nhất quán**; ghép một checkpoint nguồn mới với state cũ có thể làm mất hoặc nhân đôi đóng góp.

Khi một số partition có event đến chậm, tiến độ event-time của toàn phép tổng hợp có thể phụ thuộc watermark của những nguồn/partition liên quan. Nhưng đó là **quy tắc tiến độ thời gian sự kiện**, khác với các source offset cần khôi phục.

### 9.4. Backpressure và lịch sử nguồn

Nếu downstream chậm hơn nguồn, backlog và source lag sẽ tăng. Mốc chỉ được nâng khi phần tương ứng đã được xử lý và commit; **tăng checkpoint để giảm lag trên dashboard** có thể làm mất dữ liệu. Cần giới hạn buffer/queue, điều chỉnh lượng đọc và bảo đảm **source retention đủ dài** cho thời gian trễ và replay dự kiến.

Nếu log hết retention trước khi job bắt kịp, không thể khôi phục chính xác chỉ từ checkpoint. Cần quy trình nạp snapshot mới, đối soát với kết quả hiện tại hoặc nguồn dự phòng.

## 10. Mốc tiến độ và phép tính tăng dần không giống nhau

Có mốc đọc đúng chưa đủ để cập nhật kết quả. Ví dụ khi đơn DH01 được sửa số tiền từ 10000 lên 13000 cents:

- Nếu báo cáo là **doanh thu trạng thái hiện hành**, cần `sum = sum - 10000 + 13000`; số lượng đơn không đổi.
- Nếu báo cáo là **tổng giá trị của các sự kiện giao dịch bất biến**, có thể cộng từng event một lần theo eventId; không tự rút lại.
- Nếu DH01 bị xóa/hủy và không còn thuộc tập hợp lệ, phải **rút đóng góp** cũ khỏi nhóm.
- Nếu DH01 đổi khu vực HCM sang HN, cần trừ ở HCM và cộng sang HN, giữ đúng grain và khóa nhóm.
- Nếu một sự kiện được phát lại do lỗi trước checkpoint, cần tránh cộng thêm vào tổng một lần nữa.

**Cursor xác định phần nguồn sẽ đọc**, còn **hợp đồng áp thay đổi** quyết định cách kết quả nghiệp vụ biến đổi. Việc đồng bộ trạng thái hiện hành, cộng log sự kiện và tổng hợp theo cửa sổ là ba bài toán khác nhau dù dùng cùng source position.

Ngoài ra, một bước join với bảng tham chiếu có phiên bản có thể làm thay đổi kết quả khi chạy lại nếu dimension cập nhật. Cần chốt bảng tham chiếu theo thời điểm hiệu lực, source snapshot hoặc rule version phù hợp để bảo đảm điều kiện **kết quả tương đương**.

## 11. Quan sát, lưu metadata và cảnh báo

Một bản checkpoint hữu ích có thể gồm:

~~~yaml
source:
  id: orders-change-log
  generation: generation-1
  partition: 0
progress:
  marker_kind: committed_sequence
  convention: last_fully_committed
  last_sequence: 106
  batch_high_water: 108
  checkpoint_version: 5
processing:
  state_version: order-current-v2
  rule_version: incremental-orders-v3
  output_commit_id: commit-106
  processed_changes: 6
  quarantined_changes: 0
~~~

Đây là **ví dụ mô hình**, không phải định dạng bắt buộc của engine nào. `last_sequence = 106` có nghĩa **đã cam kết đến 106**; `batch_high_water = 108` chỉ là giới hạn kế hoạch của đợt đang làm, chưa có nghĩa 107–108 hoàn tất.

Những metric và dấu vết nên theo dõi:

| Metric | Câu hỏi trả lời |
| --- | --- |
| `committed_position` theo partition | Tiến độ an toàn thật sự đang ở đâu? |
| `read_position` | Reader đã lấy đến đâu, có khoảng cách với commit không? |
| `source_head_position` / `lag` | Còn bao nhiêu thay đổi chưa xử lý? |
| `checkpoint_age` / `checkpoint_duration` | Lần cuối state được lưu bền vững là khi nào? |
| `retry_count` / `replayed_count` | Có bao nhiêu lần xử lý lại? |
| `duplicate_event_count` | Bao nhiêu bản gửi lại đã được phát hiện? |
| `stale_version_count` / `version_conflict_count` | Có bản cũ hoặc xung đột revision không? |
| `quarantine_count` | Bao nhiêu bản ghi lỗi đã được giải quyết theo chính sách? |
| `source_generation_mismatch` | Checkpoint có thuộc phiên nguồn hiện tại không? |
| `timestamp_lag` / `late_update_count` | Dữ liệu đến muộn có vượt thời gian overlap/retention không? |
| `active_entity_count` / `aggregate_reconciliation` | Trạng thái đầu ra có khớp ảnh nguồn không? |

Cần phân biệt **lag cao vì sink chậm** với **lỗi logic khiến bản ghi không được commit**. Nếu mốc nguồn không tiến trong khi reader vẫn đọc, kiểm tra batch lỗi, dead-letter queue, giao dịch checkpoint hoặc một partition bị kẹt; không tự dịch checkpoint để làm biểu đồ đẹp.

## 12. Kiểm thử mốc tiến độ và điều kiện an toàn

### 12.1. Ma trận tình huống

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Đọc lại cùng source snapshot và checkpoint | Không có sự kiện mới; output không đổi |
| Job chết trước khi ghi sink | Bắt đầu lại sau checkpoint cũ; không bỏ sót |
| Sink ghi xong, checkpoint chưa lưu | Replay an toàn bằng upsert/idempotency hoặc transaction |
| Chốt H=108, mới xử lý đến 103 | Checkpoint là 103, **không** phải 108 |
| Nhiều event có cùng timestamp | Cursor ghép giải quyết tie khi nguồn bảo đảm thứ tự phù hợp |
| Một transaction xuất hiện muộn với timestamp nhỏ | Phát hiện hạn chế của timestamp cursor; dùng CDC/snapshot/overlap phù hợp |
| Revision theo từng đơn | Không dùng `maxRevision` làm checkpoint toàn nguồn |
| Sự kiện revision thấp đến sau | Không ghi đè trạng thái revision cao |
| Cùng revision nhưng payload khác | Báo xung đột thay vì chọn ngẫu nhiên |
| Revision mới là tombstone | Xóa/ẩn thực thể theo hợp đồng; không phục sinh phiên bản cũ |
| Offset mỗi partition khác nhau | Khôi phục từng offset, không gộp thành một giá trị |
| Nguồn quay lại sequence từ 1 | Phát hiện generation mismatch; không áp checkpoint cũ |
| Offset/token đã hết retention | Dừng và kích hoạt quy trình phục hồi/đối soát |
| Worker đổi số partition | Output tương đương theo khóa và trạng thái |
| Bản ghi không hợp lệ giữa batch | Không vượt mốc khi chưa xử lý lỗi theo hợp đồng |
| Cùng dữ liệu nhưng chia batch khác nhau | Kết quả trạng thái và tiến độ cuối tương đương |
| Source update tiền/hủy/đổi region | Tổng hợp cập nhật bằng rút đóng góp cũ + áp mới |
| Timestamp của sự kiện cùng mốc nhưng ID khác | Không làm mất phần còn lại do lưu timestamp quá sớm |

### 12.2. Các bất biến cần giữ

1. Mốc đã cam kết **không vượt** dữ liệu đã được xử lý và công bố an toàn; với source sequence duy nhất, mốc chỉ tăng trong cùng source generation.
2. Mỗi phần thay đổi thuộc phạm vi nguồn đã chốt hoặc **được áp dụng**, hoặc **được giải quyết qua nhánh lỗi đã cam kết**; không bỏ im lặng.
3. Khi có state theo khóa, sự kiện revision thấp **không** làm lùi revision hiện hành.
4. Cùng một event được replay không làm xuất thêm hiệu ứng phụ khi hợp đồng yêu cầu duy nhất.
5. Khi chạy lại cùng source cut, rule version và dimension version, kết quả theo khóa nghiệp vụ tương đương dù khác batch size hay worker count.
6. Với nhiều partition, không trộn lẫn offset giữa các partition; checkpoint và state được khôi phục từ cùng lát cắt.
7. Khi áp sửa đổi, tổng/số lượng của các nhóm sau cập nhật bằng giá trị trước **trừ đóng góp cũ và cộng đóng góp mới**.
8. Mốc thời gian được lưu cùng timezone/precision và tie-breaker; watermark của cửa sổ không bị nhầm với source checkpoint.
9. Tất cả metric tiến độ cần gắn với **định danh nguồn, generation, quy tắc và phiên bản checkpoint** để có thể kiểm toán.

### 12.3. Kiểm thử Java cho ví dụ

~~~java
// Đặt trong phương thức test, với class IncrementalProgressExample.
var source = java.util.List.of(
        new IncrementalProgressExample.Change(101, "DH01", 1, 10000, false),
        new IncrementalProgressExample.Change(102, "DH02", 1, 20000, false),
        new IncrementalProgressExample.Change(103, "DH01", 3, 13000, false),
        new IncrementalProgressExample.Change(104, "DH01", 2, 12000, false),
        new IncrementalProgressExample.Change(105, "DH02", 2, 20000, true),
        new IncrementalProgressExample.Change(106, "DH03", 1, 7000, false));

var store = new IncrementalProgressExample.MemoryStore("log-v1", 100);
IncrementalProgressExample.applyIncrementally(
        "log-v1", source, 2, store);

if (store.load().lastSequence() != 106
        || store.snapshot().get("DH01").revision() != 3
        || !store.snapshot().get("DH02").deleted()) {
    throw new AssertionError("Wrong incremental state");
}

var before = store.snapshot();
IncrementalProgressExample.applyIncrementally(
        "log-v1", source, 3, store);
if (!before.equals(store.snapshot())
        || store.load().lastSequence() != 106) {
    throw new AssertionError("Replay changed committed state");
}
~~~

Ví dụ test chỉ xác minh các thuộc tính ở **bộ mô phỏng trong RAM**. Trong dự án thật cần thêm test crash ở nhiều điểm, timeout sink, transaction rollback, đối soát log CDC, thay đổi source generation và phục hồi nhiều partition trên kho trạng thái bền vững. Không coi test đơn vị này là bằng chứng rằng một hệ phân tán đã có exactly-once từ đầu đến cuối.

## 13. Bài thực hành: chọn đúng loại mốc và điểm cam kết

Một dịch vụ đọc log cập nhật đơn theo `sourceSequence`. Nó có checkpoint `lastCommittedSequence = 200` và chốt `highWater = 205`. Dữ liệu mới:

| sourceSequence | orderId | revision | amount |
| ---: | --- | ---: | ---: |
| 201 | DH01 | 5 | 150 |
| 202 | DH02 | 1 | 300 |
| 203 | DH01 | 4 | 140 |
| 204 | DH03 | 1 | 80 |
| 205 | DH02 | 2 | 320 |

Batch đầu chứa 201–202. Sink đã áp thành công batch này và checkpoint được commit đến **202**. Batch tiếp theo 203–204 bị lỗi trước khi commit.

**Câu hỏi 1.** Restart đọc từ mốc nào? — **Sequence > 202**, không phải > 204 và cũng không phải > 205. Cận trên 205 chỉ xác định đợt đang xét.

**Câu hỏi 2.** Sự kiện 203 có `revision = 4` thấp hơn revision 5 đã lưu của DH01. Có được ghi đè DH01 về 140 không? — **Không** nếu hợp đồng giữ revision cao nhất; sự kiện vẫn được ghi nhận là đã giải quyết để có thể tiến checkpoint qua nó.

**Câu hỏi 3.** Nếu sink đã áp 203–204 nhưng checkpoint không commit vì lỗi, làm sao không tạo trùng khi replay? — Dùng trạng thái theo khóa/revision, sink idempotent hoặc transaction gắn output với checkpoint; không dựa vào việc “đã đọc rồi” trong RAM.

**Câu hỏi 4.** Một bảng khác chỉ có cột `updated_at`; nhiều bản ghi cùng giây. Có thể lưu duy nhất timestamp và dùng `>` để đọc tiếp không? — **Không an toàn** nếu có nhiều bản ghi cùng mốc. Cursor ghép với khóa phá hòa có thể giải quyết tie trong snapshot ổn định, nhưng vẫn cần bảo đảm không có cập nhật commit muộn với khóa nhỏ hơn cursor, hoặc dùng CDC/overlap/đối soát.

**Câu hỏi 5.** Version của DH01 đã là 5, DH02 mới có version 1. Có thể dùng `lastRevision = 5` cho toàn hệ thống không? — **Không**. Revision theo thực thể không phải thứ tự tiến độ toàn nguồn.

**Câu hỏi 6.** Trong streaming, watermark chỉ 09:00 nhưng offset nguồn đã commit đến 2000. Hai mốc có mâu thuẫn không? — **Không**; offset cho biết phần log đã cam kết, watermark phục vụ tiến độ thời gian sự kiện. Sự kiện đến muộn có offset mới nhưng event time cũ vẫn có thể tồn tại và phải xử lý theo chính sách.

Trước khi triển khai **xử lý tăng dần**, hãy chốt **nguồn cấp mốc, phạm vi so sánh, quy tắc cận trên và cận dưới, cách giải quyết phiên bản cũ/xóa, độ bền checkpoint, retention và kế hoạch phục hồi khi mốc không còn hợp lệ**. Mốc theo phiên bản, vị trí hay thời gian chỉ đáng tin cậy khi những điều kiện này được kiểm chứng; khi đó pipeline batch, streaming và phân tán mới có thể tiếp tục mà không bỏ sót hoặc nhân đôi kết quả nghiệp vụ.
