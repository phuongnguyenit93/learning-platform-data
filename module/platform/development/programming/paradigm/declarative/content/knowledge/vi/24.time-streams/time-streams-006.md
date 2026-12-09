# Dữ liệu đến muộn hoặc sai thứ tự và chính sách cập nhật kết quả

Hệ thống xử lý luồng nhận dữ liệu liên tục, thường từ nhiều thiết bị, dịch vụ hoặc partition. Sự kiện có thể đến trễ hoặc không theo thứ tự thời gian xảy ra: một giao dịch phát sinh lúc 10:02 có thể đến sau giao dịch phát sinh lúc 10:04. Nếu engine đóng cửa sổ quá sớm hoặc sink chỉ biết ghi nối tiếp, kết quả tổng hợp có thể thiếu dữ liệu hoặc xuất hiện nhiều phiên bản khó phân biệt.

Để xử lý đúng, pipeline cần phân biệt **event time** (thời điểm sự kiện xảy ra), **ingestion time** (thời điểm hệ thống tiếp nhận) và **processing time** (thời điểm operator xử lý). Engine dùng watermark để ước lượng tiến độ event time, giữ state trong một khoảng phù hợp và quyết định khi nào phát hoặc cập nhật kết quả. Sink cần một hợp đồng rõ: chỉ phát kết quả cuối, upsert kết quả mới, hay phát cả thông tin retract để thay thế kết quả cũ.

Bài học tập trung vào dữ liệu đến muộn/sai thứ tự và chính sách cập nhật kết quả. Event time và processing time là nền tảng để hiểu vì sao một sự kiện bị xem là late; watermark, window, trigger và allowed lateness quyết định sự kiện còn được nhận hay không; output mode, replay và idempotency quyết định kết quả được sửa và lưu như thế nào.

## 1. Ba mốc thời gian thường gặp

Một sự kiện có thể đi qua nhiều mốc thời gian:

1. **Event time:** thời điểm sự kiện thực sự xảy ra theo đồng hồ hoặc nguồn nghiệp vụ.
2. **Ingestion time:** thời điểm hệ thống tiếp nhận sự kiện vào pipeline hoặc broker/connector.
3. **Processing time:** thời điểm operator thực sự xử lý sự kiện.

Ví dụ cảm biến đo nhiệt độ lúc 10:00:03, gửi dữ liệu qua mạng và broker nhận lúc 10:00:08. Consumer bận nên operator xử lý lúc 10:00:15.

| Miền thời gian | Giá trị ví dụ | Ý nghĩa |
| --- | --- | --- |
| Event time | 10:00:03 | Cảm biến ghi nhận nhiệt độ. |
| Ingestion time | 10:00:08 | Hệ thống nhận bản ghi. |
| Processing time | 10:00:15 | Operator bắt đầu xử lý bản ghi. |

Độ trễ mạng và hàng đợi tạo ra khoảng cách giữa ba mốc. Nếu hệ thống tổng hợp nhiệt độ theo thời điểm đo, event time thường là miền phù hợp. Nếu cần đo tải của consumer hoặc thời gian chờ trong pipeline, processing time hoặc ingestion time có thể phù hợp hơn.

### 1.1. Event time

Event time gắn với ý nghĩa của dữ liệu: thời điểm giao dịch được tạo, cảm biến lấy mẫu, người dùng nhấn nút hoặc đơn hàng được giao. Thời gian này thường được mang trong payload hoặc metadata của sự kiện.

Event time phù hợp khi câu hỏi nghiệp vụ là:

- Có bao nhiêu giao dịch xảy ra trong mỗi phút?
- Nhiệt độ trung bình trong từng khoảng đo là bao nhiêu?
- Người dùng hoạt động trong phiên nào?
- Sự kiện nào xảy ra trước một sự kiện khác theo thời gian nghiệp vụ?

Event time có thể đến muộn, sai lệch hoặc không hợp lệ nếu đồng hồ nguồn không chính xác. Engine không tự sửa được chất lượng timestamp nếu không có quy tắc hiệu chỉnh.

### 1.2. Ingestion time

Ingestion time là thời điểm sự kiện được hệ thống tiếp nhận. Nó hữu ích khi cần biết dữ liệu đã đi vào nền tảng lúc nào, đo độ trễ từ nguồn đến broker hoặc tạo báo cáo theo thời điểm nhận.

Ingestion time không nhất thiết phản ánh lúc sự kiện xảy ra. Một sự kiện được gửi lại sau khi mất kết nối có thể có ingestion time mới dù event time cũ.

### 1.3. Processing time

Processing time là thời gian tại nơi operator thực thi. Nó phụ thuộc tốc độ xử lý, hàng đợi, tài nguyên, backpressure và lịch chạy.

Processing time hữu ích cho:

- Giám sát hệ thống và độ trễ xử lý.
- Timeout, lịch chạy định kỳ và tác vụ vận hành.
- Cửa sổ gần thời gian thực khi không cần khôi phục chính xác thời điểm nghiệp vụ.
- Đo thời gian một task chờ hoặc chiếm tài nguyên.

Nếu hệ thống bị dừng 20 phút rồi xử lý backlog, processing-time window có thể gom các sự kiện cũ vào khoảng thời gian hiện tại. Điều đó có thể đúng với mục tiêu đo tải consumer, nhưng sai nếu báo cáo doanh số theo thời điểm giao dịch.

## 2. Chọn miền thời gian theo câu hỏi cần trả lời

Không có một miền thời gian tốt nhất cho mọi bài toán. Hãy bắt đầu từ ý nghĩa của kết quả.

| Câu hỏi | Miền thời gian thường phù hợp | Lý do |
| --- | --- | --- |
| Doanh số xảy ra trong mỗi phút | Event time | Giao dịch được nhóm theo lúc phát sinh. |
| Consumer xử lý được bao nhiêu record mỗi giây | Processing time | Đo công suất thực thi của consumer. |
| Dữ liệu mất bao lâu từ lúc gửi đến lúc broker nhận | Event time và ingestion time | Hiệu hai mốc cho biết độ trễ truyền/tiếp nhận. |
| Có bao nhiêu người dùng đang hoạt động trong 5 phút gần nhất theo thao tác | Event time | Phản ánh hành vi thực tế của người dùng. |
| Một worker đã chờ task bao lâu | Processing time hoặc monotonic elapsed time | Đo thời gian vận hành của worker. |
| Báo cáo sự kiện theo thời điểm gateway nhận | Ingestion time | Nguồn sự thật là gateway. |

Ví dụ, một đơn hàng được tạo lúc 09:58 nhưng broker chỉ nhận lúc 10:04. Báo cáo doanh số theo event time tính đơn vào khoảng 09:55–10:00; báo cáo lưu lượng tiếp nhận tính đơn vào khoảng 10:00–10:05. Cả hai đều có thể đúng, nhưng trả lời hai câu hỏi khác nhau.

## 3. Timestamp là một phần của hợp đồng dữ liệu

Để dùng event time đáng tin cậy, hệ thống phải xác định timestamp nằm ở đâu và được diễn giải thế nào.

Một schema sự kiện có thể gồm:

```json
{
  "event_id": "evt-1042",
  "device_id": "sensor-17",
  "event_time": "2026-12-09T10:00:03.250Z",
  "temperature": 24.8
}
```

Hợp đồng timestamp cần xác định:

- Trường nào là event time.
- Đơn vị khi truyền số: giây, mili giây, micro giây hay nano giây.
- Múi giờ và định dạng biểu diễn.
- Độ chính xác và cách làm tròn.
- Giá trị thiếu hoặc sai định dạng được xử lý thế nào.
- Nguồn đồng hồ và mức sai lệch có thể chấp nhận.
- Có cho phép timestamp trong tương lai hoặc quá xa quá khứ không.

### 3.1. Dùng Instant/UTC cho thời điểm tuyệt đối

Trong hệ thống phân tán, nên biểu diễn một thời điểm tuyệt đối bằng timestamp có offset hoặc chuẩn UTC. Ví dụ `2026-12-09T10:00:03.250Z` biểu diễn một instant rõ ràng.

`LocalDateTime` không tự chứa múi giờ hoặc offset. Chuỗi `2026-12-09 10:00` có thể chỉ nhiều thời điểm khác nhau nếu không biết vùng thời gian. Với nghiệp vụ theo địa phương, cần giữ cả `ZoneId` hoặc thông tin vùng liên quan.

### 3.2. Daylight Saving Time và giờ địa phương

Một số vùng thời gian có chuyển đổi giờ mùa hè. Một thời điểm địa phương có thể bị lặp hoặc không tồn tại trong ngày chuyển đổi. Nếu window theo ngày địa phương, cần xác định dùng múi giờ nào và xử lý ngày dài/ngắn ra sao.

Không nên cộng cố định 24 giờ để biểu diễn “ngày tiếp theo” trong mọi múi giờ. Một ngày lịch có thể dài 23 hoặc 25 giờ ở vùng có DST.

### 3.3. Đồng hồ nguồn và clock skew

Event time thường do thiết bị hoặc dịch vụ nguồn tạo. Nếu đồng hồ nguồn chạy nhanh/chậm, timestamp có thể nằm sai vị trí trong timeline.

Các biện pháp giảm rủi ro:

- Đồng bộ đồng hồ bằng NTP hoặc cơ chế phù hợp.
- Ghi nhận nguồn tạo timestamp và sai số ước lượng.
- Phát hiện timestamp quá xa tương lai/quá khứ.
- Không âm thầm thay event time bằng processing time khi parse lỗi.
- Lưu cả event time và ingestion time để điều tra độ lệch.

### 3.4. Event time không phải đồng hồ đo duration

Để đo thời lượng trong cùng tiến trình, nên dùng monotonic clock thay vì trừ hai wall-clock timestamp có thể bị chỉnh. Event time thường cần đối chiếu giữa hệ thống hoặc lưu trữ lâu dài; monotonic clock dùng để đo elapsed time trong một miền chạy cụ thể và không thay thế timestamp nghiệp vụ.

## 4. Sự kiện đến không theo thứ tự

Trong hệ thống phân tán, thứ tự gửi, thứ tự nhận và thứ tự xử lý có thể khác nhau.

Ví dụ event time:

```text
10:00:01  Event A
10:00:04  Event B
10:00:02  Event C
10:00:07  Event D
```

Thứ tự đến là A, B, C, D; event C đến sau B dù xảy ra trước B. Đây là **out-of-order event**.

Nguyên nhân thường gặp:

- Nhiều producer gửi song song.
- Network delay hoặc retry.
- Broker có nhiều partition.
- Consumer xử lý song song.
- Thiết bị offline rồi gửi bù dữ liệu.
- Sự kiện được replay từ log.

Nếu engine chỉ dùng processing time, event C được xử lý sau B và có thể bị tính vào cửa sổ thời gian khác. Event-time processing cần một cách ước lượng khi nào dữ liệu của một khoảng thời gian đã tương đối đầy đủ.

## 5. Watermark: ước lượng tiến độ của event time

Watermark là tín hiệu tiến độ theo event time. Có thể hiểu watermark `W` là engine đang giả định rằng phần lớn hoặc theo contract, không còn sự kiện có event time nhỏ hơn hoặc bằng `W` sẽ đến nữa.

Watermark không phải bằng chứng tuyệt đối rằng không có sự kiện cũ hơn. Nó là một cơ chế tiến độ dựa trên giả định về độ trễ hoặc đặc tính nguồn. Sự kiện đến sau watermark vẫn có thể xuất hiện và cần chính sách xử lý.

### 5.1. Watermark từ độ lệch tối đa có giới hạn

Một chiến lược phổ biến là theo dõi timestamp lớn nhất đã thấy rồi trừ đi khoảng out-of-order cho phép:

\[
W = T_{max} - \Delta
\]

Trong đó:

- `T_max`: event time lớn nhất đã quan sát.
- `Δ`: độ lệch tối đa dự kiến hoặc ngưỡng trễ được cấu hình.
- `W`: watermark ước lượng.

Ví dụ, nếu đã thấy event time 10:10 và cho phép dữ liệu đến lệch 2 phút, watermark có thể tiến tới 10:08.

### 5.2. Watermark không đồng nghĩa với processing time

Watermark biểu diễn tiến độ event time, dù engine có thể phát watermark dựa trên đồng hồ xử lý hoặc dữ liệu nhận được. Khi không có sự kiện mới, watermark có thể ngừng tiến. Cách engine xử lý nguồn idle khác nhau tùy framework và cấu hình.

### 5.3. Nhiều partition và watermark tổng hợp

Nếu pipeline nhận từ nhiều partition, một partition có thể đi trước trong khi partition khác chậm. Một số engine lấy watermark tổng hợp theo partition chậm nhất đang hoạt động để tránh đóng window quá sớm.

Điều này có nghĩa một partition idle hoặc bị kẹt có thể giữ watermark toàn pipeline đứng yên. Một số engine có cơ chế đánh dấu source idle hoặc watermark alignment; semantics cụ thể phụ thuộc framework.

### 5.4. Watermark là thỏa hiệp giữa độ trễ và độ đầy đủ

Ngưỡng out-of-order nhỏ giúp kết quả được phát sớm nhưng tăng khả năng sự kiện đến muộn. Ngưỡng lớn chờ lâu hơn và giữ state lâu hơn, đổi lại có thể nhận được nhiều sự kiện đúng cửa sổ hơn trước khi kết quả được xem là hoàn tất.

| Ngưỡng cho phép | Ưu điểm | Chi phí/rủi ro |
| --- | --- | --- |
| Nhỏ | Kết quả sớm, state có thể được dọn sớm | Nhiều late event cần bỏ qua hoặc sửa kết quả. |
| Lớn | Bao phủ nhiều sự kiện đến trễ | Tăng latency, state và chi phí bộ nhớ. |
| Không giới hạn | Có thể chờ rất lâu để nhận dữ liệu cũ | Không thể dọn state hữu hạn nếu không có chính sách khác. |

Không có một ngưỡng đúng cho mọi nguồn. Hãy đo phân phối lateness thực tế và chọn theo yêu cầu nghiệp vụ.

## 6. Window: nhóm sự kiện theo khoảng thời gian

Window chia một luồng vô hạn thành các nhóm hữu hạn để tính tổng, đếm, trung bình hoặc phát hiện mẫu.

### 6.1. Tumbling window

Tumbling window có độ dài cố định và không chồng lấn.

Ví dụ window 5 phút:

```text
09:00 ├────────────┤ 09:05
09:05 ├────────────┤ 09:10
09:10 ├────────────┤ 09:15
```

Mỗi sự kiện thuộc tối đa một window theo event time (với một quy tắc biên cụ thể). Phù hợp cho tổng hợp doanh thu theo từng 5 phút hoặc số lượng event theo phút.

### 6.2. Sliding window

Sliding window có kích thước và bước trượt riêng. Các window có thể chồng lấn.

Ví dụ window dài 10 phút, trượt mỗi 5 phút:

```text
09:00 ├────────────────────┤ 09:10
09:05           ├────────────────────┤ 09:15
09:10                     ├────────────────────┤ 09:20
```

Một sự kiện có thể thuộc nhiều window. Phù hợp với chỉ số “10 phút gần nhất, cập nhật mỗi 5 phút”. Chi phí state và phép tính có thể cao hơn tumbling window.

### 6.3. Session window

Session window nhóm các sự kiện của một key khi khoảng cách giữa hai sự kiện liên tiếp không vượt quá một inactivity gap. Nếu người dùng hoạt động trở lại trong khoảng gap, phiên có thể được kéo dài hoặc gộp.

Ví dụ gap 30 phút:

```text
User A: 09:00 -- 09:12 -- 09:35       11:00
        <------ session 1 ------>      session 2
```

Session window có biên động. Một sự kiện đến muộn có thể nối hai session tưởng như đã tách, tùy watermark và allowed lateness.

### 6.4. Biên window

Tài liệu DSL/API phải nói rõ window dùng khoảng đóng hay nửa mở, ví dụ `[start, end)`. Nếu dùng `[09:00, 09:05)`, sự kiện đúng 09:05 thuộc window kế tiếp. Quy tắc biên cần thống nhất giữa engine, sink và báo cáo.

## 7. Trigger và thời điểm phát kết quả

Window xác định tập sự kiện thuộc một khoảng; trigger xác định khi nào engine phát kết quả của window.

Các loại trigger thường gặp:

- **Event-time trigger:** phát khi watermark vượt qua mốc kết thúc window.
- **Processing-time trigger:** phát theo lịch đồng hồ xử lý.
- **Count trigger:** phát khi đủ số lượng sự kiện.
- **Early trigger:** phát kết quả tạm thời trước khi window hoàn tất.
- **Late trigger:** phát cập nhật khi sự kiện đến muộn trong khoảng được phép.

Một engine có thể hỗ trợ tập trigger khác nhau; tên và semantics không hoàn toàn giống nhau giữa framework.

### 7.1. Kết quả tạm thời và kết quả cuối

Với event-time window, engine có thể phát một kết quả khi watermark đi qua cuối window. Nếu vẫn còn allowed lateness, một sự kiện muộn có thể làm thay đổi aggregate và kích hoạt lần phát tiếp theo. Ví dụ, window `[10:00, 10:05)` đã phát `count = 2`; sau đó một event có event time 10:03 đến muộn và được chấp nhận, kết quả đúng mới là `count = 3`.

Sink phải biết lần phát thứ hai thay thế hay bổ sung cho lần đầu. Nếu chỉ ghi append, hai dòng `count = 2` và `count = 3` có thể bị hiểu nhầm là hai kết quả độc lập.

Sink cần biết output là:

- **Append-only:** chỉ thêm kết quả. Thường phù hợp khi chỉ phát sau khi window được xem là hoàn tất và dữ liệu muộn hơn bị loại hoặc chuyển sang luồng khác.
- **Update/upsert:** phát phiên bản mới của cùng kết quả, được nhận diện bằng khóa như `(group_key, window_start, window_end)`. Sink thay giá trị cũ bằng giá trị mới.
- **Retract/changelog:** phát thông tin hủy hoặc đảo kết quả trước rồi phát giá trị thay thế. Downstream phải hiểu các loại change record.
- **Recompute/backfill:** tính lại một khoảng thời gian và ghi đè partition/bản ghi kết quả theo một quy trình sửa dữ liệu riêng.

Hợp đồng output cần nêu khóa định danh kết quả, cách xác định phiên bản mới hơn, khả năng nhận duplicate do retry và semantics khi một window không còn dữ liệu. Với upsert, sink nên xử lý idempotent theo khóa và version/sequence; với changelog, downstream phải áp dụng retract đúng thứ tự. Nếu không thể bảo đảm thứ tự giao nhận, cần cơ chế versioning hoặc transaction phù hợp.

Ví dụ changelog cho cùng một window:

```text
UPSERT key=(NORTH, 10:00, 10:05) value={count: 2} revision=1
UPSERT key=(NORTH, 10:00, 10:05) value={count: 3} revision=2
```

Hoặc với mô hình retract:

```text
RETRACT key=(NORTH, 10:00, 10:05) value={count: 2}
INSERT  key=(NORTH, 10:00, 10:05) value={count: 3}
```

Đây là dạng minh họa. Tên operation, khóa và thứ tự record thực tế phụ thuộc framework và sink.

### 7.2. Early result không phải kết quả hoàn tất

Early trigger hữu ích cho dashboard cần phản hồi nhanh, nhưng người dùng phải biết số liệu có thể thay đổi. UI và downstream consumer nên phân biệt provisional với final.

## 8. Late event và allowed lateness

Một sự kiện được xem là late khi đến sau mốc tiến độ liên quan của window hoặc sau khi engine đã phát kết quả. Định nghĩa chính xác phụ thuộc engine, watermark và lifecycle của window.

**Allowed lateness** là khoảng thời gian engine tiếp tục giữ state hoặc chấp nhận sự kiện muộn sau khi watermark vượt cuối window.

Ví dụ:

- Window kết thúc lúc 10:05.
- Watermark đã đi qua 10:05.
- Allowed lateness là 2 phút.
- Engine tiếp tục giữ state đến ngưỡng cleanup theo quy tắc của framework.

Một sự kiện event time 10:03 đến lúc processing time 10:06 có thể được chấp nhận để cập nhật window. Một sự kiện đến sau thời điểm cleanup có thể bị loại hoặc chuyển sang side output.

### 8.1. Các chính sách xử lý late event

| Chính sách | Hành vi | Khi phù hợp |
| --- | --- | --- |
| Drop | Bỏ sự kiện quá muộn | Dữ liệu cũ ít giá trị hoặc cần giới hạn state. |
| Update | Cập nhật aggregate đã phát | Dashboard hoặc báo cáo chấp nhận số liệu thay đổi. |
| Side output/quarantine | Đưa sự kiện muộn sang luồng riêng | Cần điều tra, sửa dữ liệu hoặc xử lý batch. |
| Recompute | Tính lại window/partition liên quan | Hệ thống có khả năng tái tính và sink hỗ trợ cập nhật. |
| Fail | Từ chối pipeline hoặc báo lỗi | Lateness vi phạm hợp đồng nghiêm ngặt. |

Không nên bỏ sự kiện muộn một cách im lặng nếu nó ảnh hưởng kết quả nghiệp vụ. Hãy đo late-event count và phát cảnh báo khi tỷ lệ vượt ngưỡng.

### 8.2. Chọn chính sách cập nhật theo yêu cầu người dùng

Chính sách event muộn và chính sách phát kết quả liên quan chặt chẽ nhưng là hai quyết định khác nhau. Pipeline có thể nhận late event nhưng không phát update; nó có thể chuyển event sang side output để backfill. Ngược lại, pipeline có thể phát early update trước watermark rồi phát bản final sau đó.

| Nhu cầu | Cách xử lý gợi ý | Điều downstream phải biết |
| --- | --- | --- |
| Báo cáo đóng sổ, không sửa số liệu đã chốt | Chờ watermark, sau đó append final; late event bị drop/quarantine | Kết quả final không tự thay đổi; dữ liệu quarantine cần quy trình đối soát. |
| Dashboard gần thời gian thực | Phát early update và tiếp tục cập nhật khi có late event | Giá trị là provisional cho đến mốc final; dùng upsert key ổn định. |
| Báo cáo cần chính xác sau một khoảng trễ hữu hạn | Giữ state theo allowed lateness, phát update/retract | Sink phải hỗ trợ changelog hoặc upsert và xử lý retry idempotent. |
| Sổ liệu lịch sử cần sửa cả dữ liệu rất cũ | Đưa late event vào backfill/recompute | Quy trình backfill phải có version, audit và cách thay partition cũ. |

Không nên chọn update mode chỉ vì framework hỗ trợ nó. Hãy xác định consumer có thể nhận thay đổi hay chỉ đọc kết quả bất biến.

### 8.3. Allowed lateness có chi phí state

Giữ window lâu hơn làm tăng state, checkpoint size và khả năng phải xử lý lại. Cần cân đối độ trễ dữ liệu, mức hoàn chỉnh và tài nguyên.

### 8.4. Late event không đồng nghĩa với duplicate

Một event đến muộn có thể là event hợp lệ chưa từng được xử lý. Duplicate là cùng một sự kiện được gửi hoặc xử lý nhiều lần. Hai vấn đề cần cơ chế khác nhau: watermark/lateness cho thời gian đến; event ID/deduplication cho trùng lặp.

## 9. State trong xử lý luồng

Để tính aggregate theo window hoặc key, engine cần lưu trạng thái giữa các sự kiện.

Ví dụ đếm số giao dịch theo cửa sổ và khách hàng:

```text
key = customer_id
window = [10:00, 10:05)
state = { count: 12, total: 850000 }
```

State có thể chứa:

- Aggregate accumulator.
- Các event cần giữ để tính kết quả.
- Timer theo event time hoặc processing time.
- Metadata để phát hiện duplicate.
- Phiên bản hoặc watermark cleanup.

### 9.1. Keyed state

Keyed state phân tách trạng thái theo key như `customer_id`, `device_id` hoặc `account_id`. Điều này giúp engine phân phối state và xử lý sự kiện cùng key theo một logic nhất quán.

### 9.2. Window state

Window state gắn với key và window cụ thể. Khi window hoàn tất và hết allowed lateness, engine có thể dọn state. Nếu không có quy tắc cleanup, state có thể tăng không giới hạn.

### 9.3. State backend và checkpoint

Engine có thể giữ state trong memory, embedded database hoặc remote state store. Checkpoint lưu snapshot để phục hồi sau lỗi. Kích thước state, tần suất checkpoint và thời gian restore ảnh hưởng hiệu năng vận hành.

Checkpoint/recovery không tự giải quyết mọi side effect ngoài hệ thống. Sink cần transaction, idempotency hoặc cơ chế commit phù hợp để tránh ghi lặp khi replay.

## 10. Processing-time window và event-time window khác nhau thế nào?

Giả sử một sự kiện có event time 09:58 nhưng đến hệ thống lúc 10:04.

- Event-time window 09:55–10:00 có thể nhận sự kiện nếu watermark/lateness policy còn cho phép.
- Processing-time window 10:00–10:05 có thể nhận sự kiện theo lúc operator xử lý.

Khi consumer bị chậm, processing-time window phản ánh thời điểm xử lý backlog chứ không phải lúc nghiệp vụ xảy ra.

| Đặc tính | Event-time window | Processing-time window |
| --- | --- | --- |
| Dựa trên | Timestamp sự kiện | Đồng hồ xử lý tại operator |
| Nhạy với network delay | Có, cần watermark/lateness | Ít hơn đối với việc gán window, nhưng latency xử lý vẫn ảnh hưởng |
| Replay | Có thể tái lập nếu timestamp và logic ổn định | Kết quả có thể đổi theo tốc độ replay |
| Kết quả đến muộn | Cần chính sách late event | Có thể bị gom vào window hiện tại |
| Phù hợp | Báo cáo nghiệp vụ theo thời điểm xảy ra | Monitoring, tác vụ vận hành hoặc nhu cầu theo thời gian xử lý |

## 11. Ví dụ Java với event-time window

Các framework stream có API khác nhau. Ví dụ sau minh họa cách tiếp cận trong Apache Flink DataStream API: trích timestamp từ event, khai báo watermark cho dữ liệu đến lệch trong một khoảng, rồi nhóm theo key và tumbling event-time window.

```java
DataStream<SensorEvent> events = env
    .fromSource(source, WatermarkStrategy.noWatermarks(), "sensor-source")
    .assignTimestampsAndWatermarks(
        WatermarkStrategy
            .<SensorEvent>forBoundedOutOfOrderness(Duration.ofSeconds(20))
            .withTimestampAssigner(
                (event, previousTimestamp) -> event.eventTime().toEpochMilli()
            )
    );

DataStream<TemperatureSummary> summaries = events
    .keyBy(SensorEvent::deviceId)
    .window(TumblingEventTimeWindows.of(Time.minutes(5)))
    .aggregate(new AverageTemperatureAggregate());
```

Ý nghĩa:

1. `eventTime()` cung cấp timestamp nghiệp vụ của mỗi sự kiện.
2. `forBoundedOutOfOrderness` cấu hình mức lệch đến cho watermark strategy.
3. `withTimestampAssigner` chỉ rõ trường timestamp được dùng.
4. `keyBy` tách state theo thiết bị.
5. Tumbling event-time window nhóm sự kiện theo từng 5 phút event time.
6. Aggregate tính kết quả cho từng thiết bị và window.

Đoạn code minh họa API phổ biến; import, source setup, kiểu accumulator, trigger và allowed-lateness cụ thể phụ thuộc phiên bản Flink. Cần kiểm tra tài liệu phiên bản đang dùng trước khi áp dụng trực tiếp.

### 11.1. Không dùng timestamp nhận thay cho timestamp sự kiện

Nếu `withTimestampAssigner` lấy thời điểm consumer nhận record, pipeline đang dùng ingestion/processing-related time thay vì event time trong payload. Điều đó làm thay đổi semantics dù code vẫn biên dịch.

### 11.2. Xử lý timestamp không hợp lệ

Nếu event thiếu timestamp hoặc timestamp ngoài giới hạn, cần chọn chính sách rõ: reject, side output, quarantine hoặc gán fallback có audit. Không nên thay bằng `System.currentTimeMillis()` mà không ghi nhận vì replay sẽ có kết quả khác.

## 12. Ví dụ SQL streaming theo event time

Một số SQL streaming engine hỗ trợ window theo event-time column. Cú pháp cụ thể phụ thuộc engine.

Ví dụ theo phong cách Spark Structured Streaming:

```java
Dataset<Row> windowedCounts = events
    .withWatermark("event_time", "10 minutes")
    .groupBy(
        functions.window(col("event_time"), "5 minutes"),
        col("device_id")
    )
    .count();
```

Ở đây:

- `event_time` là cột timestamp nghiệp vụ.
- `withWatermark` khai báo ngưỡng trễ để engine quản lý tiến độ và state.
- `window` nhóm record vào các khoảng 5 phút.
- `device_id` tạo nhóm riêng cho từng thiết bị.

Watermark 10 phút không có nghĩa mọi sự kiện trễ hơn đúng 10 phút đều bị xử lý giống nhau ở mọi output mode. Cách loại late data, dọn state và phát kết quả phụ thuộc Spark version, output mode và query plan. Hãy dùng semantics của engine cụ thể.

### 12.1. Tumbling và sliding window trong SQL

Một engine có thể cho phép khai báo:

```sql
SELECT
    window(event_time, '10 minutes', '5 minutes') AS w,
    device_id,
    AVG(temperature) AS avg_temperature
FROM sensor_events
GROUP BY window(event_time, '10 minutes', '5 minutes'), device_id;
```

Window dài 10 phút, bước trượt 5 phút. Một event có thể đóng góp vào nhiều window chồng lấn.

### 12.2. Output mode và sink

Với streaming aggregate, engine có thể phát append, update hoặc complete output tùy semantics và khả năng sink. Người dùng cần biết key nhận diện window, cách cập nhật bản ghi và cách sink xử lý kết quả lặp.

## 13. Replay, determinism và kết quả có thể tái lập

Replay là chạy lại các sự kiện đã lưu để khôi phục state, sửa lỗi hoặc tính lại kết quả. Event time hỗ trợ replay có ý nghĩa nghiệp vụ hơn processing time, nhưng không tự bảo đảm kết quả giống hệt.

Để replay tái lập, thường cần:

- Cùng tập sự kiện và cùng event timestamp.
- Cùng phiên bản schema và logic xử lý.
- Quy tắc window, timezone và watermark tương thích.
- Hàm aggregate xác định và không phụ thuộc môi trường không được ghi nhận.
- Quy tắc ordering/tie-breaker nếu phép tính phụ thuộc thứ tự.
- Sink có cơ chế commit hoặc idempotency phù hợp.

### 13.1. Cùng event time nhưng khác thứ tự đến

Nếu aggregate là phép cộng thuần có semantics phù hợp, thứ tự đến có thể không ảnh hưởng kết quả. Nếu logic là “lấy event cuối cùng” mà không có tie-breaker rõ, hai lần replay có thể chọn event khác khi timestamp trùng.

Hãy định nghĩa ordering bằng event time kết hợp sequence number hoặc event ID nếu nghiệp vụ cần một thứ tự toàn phần.

### 13.2. Processing time làm replay khó tái lập

Nếu window dựa trên processing time, replay nhanh có thể gom các sự kiện cũ vào những window hiện tại khác với lần chạy ban đầu. Kết quả phụ thuộc tốc độ replay và thời điểm chạy.

### 13.3. Event time và exactly-once là hai khái niệm riêng

Event time quyết định sự kiện thuộc khoảng thời gian nghiệp vụ nào. Exactly-once liên quan đến số lần hiệu ứng được cam kết khi xử lý và ghi output. Một pipeline có event-time window vẫn có thể ghi duplicate nếu sink hoặc commit protocol không bảo đảm semantics phù hợp.

## 14. Đồng bộ clock, độ trễ và đo lateness

Lateness có thể được đo bằng chênh lệch giữa processing/ingestion time và event time, nhưng cần thống nhất đơn vị và đồng hồ.

Ví dụ:

\[
Lateness = ProcessingTime - EventTime
\]

Đây là phép đo thực dụng khi hai timestamp cùng được chuẩn hóa về một timeline. Giá trị âm có thể cho thấy clock nguồn chạy nhanh hơn hoặc timestamp ở tương lai.

Các metric hữu ích:

- Event-time lag so với watermark.
- Processing latency từ ingestion đến xử lý.
- Số late event theo window/key/partition.
- Watermark lag và tốc độ watermark tiến.
- Số window còn state và tuổi state.
- Số record bị drop, quarantine hoặc cập nhật muộn.

Không nên dùng một metric “latency” duy nhất cho cả event lateness và thời gian xử lý nội bộ. Chúng cần tên và ranh giới đo riêng.

## 15. Chọn watermark và allowed lateness bằng dữ liệu

Để chọn ngưỡng phù hợp:

1. Thu thập phân phối chênh lệch event time và ingestion time.
2. Xem p50, p95, p99 và các trường hợp cực đoan.
3. Phân loại nguồn/partition có độ trễ khác nhau.
4. Xác định mức trễ nghiệp vụ có thể chấp nhận.
5. Ước lượng state và checkpoint tăng thêm khi chờ lâu hơn.
6. Thử nghiệm drop/update/quarantine trên late-event fixture.
7. Theo dõi late-event rate và watermark lag sau triển khai.

Ví dụ, nếu 99% sự kiện đến trong 90 giây nhưng một nhóm thiết bị offline nhiều giờ, đặt watermark 6 giờ cho toàn pipeline có thể giữ state quá lớn. Có thể tách nguồn, dùng side output hoặc xử lý dữ liệu offline bằng một luồng backfill riêng.

## 16. Những trường hợp biên cần quy định

Một thiết kế time-streams cần xác định hành vi với:

- Event không có timestamp.
- Timestamp sai định dạng hoặc sai đơn vị.
- Timestamp quá xa tương lai hoặc quá cũ.
- Hai event cùng timestamp.
- Event trùng ID.
- Partition không phát event trong thời gian dài.
- Watermark đứng yên.
- Event đến sau cleanup của window.
- Session bị nối lại bởi event muộn.
- DST hoặc timestamp địa phương không rõ timezone.
- Replay sau khi đổi logic hoặc schema.
- Sink nhận nhiều phiên bản kết quả của cùng window.

Mỗi trường hợp cần có contract rõ: reject, default, quarantine, update, deduplicate hoặc xử lý riêng. Không nên để behavior phụ thuộc ngẫu nhiên vào scheduling.

## 17. Kiểm thử event-time pipeline

Test streaming time cần điều khiển timestamp và watermark. Chỉ dùng `Thread.sleep()` rồi chờ clock thật thường tạo test chậm và không ổn định.

### 17.1. Dùng thời gian giả lập

Nếu framework hỗ trợ test harness hoặc controllable clock, hãy dùng nó để:

- Phát event theo event time xác định.
- Phát watermark theo mốc mong muốn.
- Điều khiển processing time.
- Kiểm tra timer và trigger.
- Kiểm tra state cleanup.

### 17.2. Bộ tình huống tối thiểu

| Tình huống | Điều cần xác nhận |
| --- | --- |
| Event đúng thứ tự | Kết quả window và aggregate đúng. |
| Event out-of-order trong ngưỡng | Event vẫn vào đúng event-time window. |
| Event đến sau watermark nhưng trong allowed lateness | Kết quả được cập nhật hoặc xử lý theo policy. |
| Event quá muộn | Drop, side output hoặc fail đúng hợp đồng. |
| Timestamp trùng | Ordering/tie-breaker và aggregate xác định. |
| Partition idle | Watermark không bị giữ vô hạn ngoài dự kiến. |
| Replay | Kết quả theo event time tái lập với cùng input/logic. |
| Checkpoint/restore | State và timer được khôi phục đúng. |
| Sink retry | Không tạo side effect trùng ngoài contract. |

### 17.3. Property-based testing

Với aggregate có tính kết hợp và không phụ thuộc thứ tự, có thể xáo trộn thứ tự đến của cùng tập event và kiểm tra kết quả cuối giống nhau. Với aggregate có ordering semantics, cần sinh cả trường hợp timestamp trùng và kiểm tra tie-breaker.

### 17.4. Kiểm thử timezone

Bao gồm thời điểm gần nửa đêm, chuyển DST, timestamp có offset khác nhau và ngày lịch dài/ngắn. Kiểm tra cả cách tạo window và cách hiển thị kết quả.

## 18. Những hiểu lầm thường gặp

| Hiểu lầm | Cách hiểu chính xác hơn |
| --- | --- |
| Event time là lúc consumer nhận event. | Đó thường là ingestion time; event time biểu diễn lúc sự kiện xảy ra. |
| Processing time luôn phản ánh thời gian nghiệp vụ. | Nó phản ánh lúc operator xử lý và chịu ảnh hưởng queue/backpressure. |
| Watermark chứng minh không còn event cũ. | Watermark là tiến độ/giả định theo contract; late event vẫn có thể đến. |
| Event time tự sắp xếp mọi event. | Engine vẫn cần watermark, state và chính sách out-of-order. |
| Allowed lateness là thời gian chờ trước khi xử lý event. | Nó thường quy định thời gian tiếp tục chấp nhận/cập nhật sau watermark; chi tiết tùy engine. |
| Late event là duplicate. | Late là đến muộn; duplicate là sự kiện bị gửi/xử lý lặp. |
| Window tự phát kết quả đúng một lần. | Trigger, update mode, replay và sink semantics quyết định output. |
| Event time bảo đảm exactly-once. | Exactly-once cần cơ chế state/commit/sink riêng. |
| Replay nhanh cho kết quả giống processing time ban đầu. | Processing-time windows có thể thay đổi theo tốc độ replay. |
| Tăng watermark delay luôn tốt hơn. | Nó giảm late event nhưng tăng latency và state. |

## 19. Quy trình thiết kế một pipeline theo event time

1. **Xác định câu hỏi nghiệp vụ:** cần nhóm theo lúc sự kiện xảy ra, lúc nhận hay lúc xử lý?
2. **Chốt timestamp contract:** trường, đơn vị, timezone, độ chính xác và nguồn clock.
3. **Đo lateness thực tế:** theo source và partition.
4. **Chọn window:** tumbling, sliding hay session; định nghĩa biên window.
5. **Chọn watermark strategy:** nêu giả định về out-of-order và nguồn idle.
6. **Chọn trigger:** event-time, processing-time, early hoặc late theo nhu cầu.
7. **Định nghĩa late-event policy:** drop, update, side output, recompute hoặc fail.
8. **Thiết kế state:** key, accumulator, TTL/cleanup, checkpoint và restore.
9. **Định nghĩa output semantics:** append, update, retract, key và idempotency.
10. **Kiểm thử replay và ordering:** cùng input phải cho kết quả theo contract.
11. **Đo vận hành:** watermark lag, event lateness, processing latency, state size và backpressure.
12. **Tài liệu hóa giới hạn:** clock skew, lateness tối đa, timezone và hành vi khi vượt ngưỡng.

## 20. Liên hệ với lập trình khai báo

Trong xử lý luồng khai báo, người viết mô tả cách nhóm sự kiện, điều kiện lọc và phép tổng hợp theo thời gian. Engine chịu trách nhiệm phân phối, giữ state, theo dõi watermark và phát kết quả.

Đặc tả chỉ rõ “tính tổng theo mỗi 5 phút event time” chưa đủ để xác định mọi hành vi vận hành. Hợp đồng còn cần nói:

- Event time lấy từ trường nào và được chuẩn hóa ra sao.
- Watermark biểu thị tiến độ nào.
- Sự kiện đến muộn được chấp nhận trong bao lâu.
- Window phát kết quả tạm thời hay kết quả cuối.
- Sink xử lý update/retract và replay như thế nào.
- State được giữ và dọn theo điều kiện nào.

Khi các quyết định này được mô tả rõ, engine có thể tối ưu cách thực thi mà vẫn giữ semantics thời gian mà ứng dụng mong muốn.

## Kết luận

Event time biểu diễn lúc sự kiện xảy ra; ingestion time biểu diễn lúc hệ thống tiếp nhận; processing time biểu diễn lúc operator xử lý. Chọn đúng miền thời gian phụ thuộc câu hỏi nghiệp vụ. Với event-time processing, watermark ước lượng tiến độ, window nhóm sự kiện, trigger quyết định thời điểm phát kết quả và allowed lateness quy định cách xử lý dữ liệu đến muộn.

Watermark không bảo đảm tuyệt đối rằng không còn event cũ. Timestamp cần hợp đồng về timezone, clock skew và đơn vị; state cần giới hạn và cleanup; sink cần semantics rõ cho update, replay và duplicate. Hãy kiểm thử thứ tự đến, watermark, late event, checkpoint và replay bằng thời gian giả lập. Khi các quy tắc này được công khai, pipeline có thể xử lý dữ liệu bất đồng bộ mà vẫn tạo kết quả phù hợp với thời gian nghiệp vụ.
