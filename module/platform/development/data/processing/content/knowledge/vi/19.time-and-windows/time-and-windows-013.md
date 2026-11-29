# Kiểm thử biên cửa sổ, sai thứ tự và dữ liệu đến rất muộn

Một hệ thống bán hàng tổng hợp doanh thu theo cửa sổ năm phút. Sự kiện xảy ra lúc **10:04:59,999** phải thuộc cửa sổ nào? Sự kiện đúng **10:05:00,000** có bị tính hai lần ở hai cửa sổ liền kề không? Nếu người mua thanh toán lúc 10:03 nhưng bản ghi chỉ đến hệ thống lúc 10:08, báo cáo đã công bố có được cập nhật? Và nếu một giao dịch tháng trước bất ngờ xuất hiện hôm nay, có nên mở lại toàn bộ trạng thái cũ trong bộ nhớ?

Đây không chỉ là những câu hỏi về phép chia timestamp. Chúng liên quan đến **hợp đồng thời gian**, thứ tự sự kiện, watermark, chính sách dữ liệu đến muộn, khả năng cập nhật kết quả đã phát, giới hạn trạng thái và kiểm chứng sau khi khôi phục. Một pipeline có thể chạy nhanh, không ném exception, nhưng vẫn cộng sai tiền vì phân loại nhầm đúng một mili-giây ở ranh giới.

Bài học thuộc chương **Thời gian và cửa sổ** của module **DATA_PROCESSING**. Chúng ta sẽ thiết kế và kiểm thử các phép xử lý dữ liệu từ chuẩn hóa, lọc, biến đổi, gom nhóm, join đến tổng hợp bằng Java Collections và Stream API; phân biệt batch, streaming, xử lý phân tán, và kiểm soát state, backpressure, lỗi cùng kết quả cuối.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Xác định chính xác cửa sổ **nửa mở** `[start, end)`, kiểm thử sự kiện nằm ngay đầu và cuối cửa sổ.
2. Phân biệt **event time**, **ingestion time**, **processing time** và ảnh hưởng của sai thứ tự dữ liệu đến kết quả.
3. Thiết kế ca kiểm thử cho **tumbling**, **sliding/hopping** và **session window**, kể cả ranh giới sát nhau và phiên tăng/giảm khoảng nghỉ.
4. Giải thích watermark, trigger phát kết quả, allowed lateness và khi nào state được giải phóng.
5. Phân biệt sự kiện **đến muộn còn chấp nhận**, **đến rất muộn phải xử lý ngoài luồng chính** và sự kiện bị gửi lại do retry.
6. Viết bộ xử lý Java 17 có **watermark thủ công**, thực hiện upsert khi cửa sổ thay đổi và kiểm thử với kết quả kỳ vọng tường minh.
7. Xây dựng kiểm thử hoán vị thứ tự, kiểm thử tính chất (*property-based/metamorphic*), checkpoint/replay, đa partition và mốc giờ có DST.
8. Đối soát số bản ghi, tổng tiền, các lần cập nhật/retraction, state và các metric liên quan đến watermark/late data.

## 2. Hợp đồng kiểm thử phải được chốt trước

Không thể nói “sự kiện đến muộn được xử lý đúng” nếu chưa định nghĩa *đúng* nghĩa là gì. Một hợp đồng mẫu:

| Thành phần | Lựa chọn minh họa trong bài | Câu hỏi cần làm rõ khi triển khai |
|---|---|---|
| Trục thời gian | `eventTime` từ sự kiện, kiểu `Instant` | Timestamp do hệ nào phát, có đáng tin không? |
| Phép tổng hợp | `SUM(amountCents)` và `COUNT(*)` | Có điều chỉnh/hoàn tiền hay đếm distinct không? |
| Kiểu cửa sổ | Tumbling 5 phút theo mốc UTC epoch | Căn theo UTC hay giờ địa phương nghiệp vụ? |
| Miền cửa sổ | Nửa mở `[start, end)` | Mốc cuối có được tính vào cửa sổ trước không? |
| Watermark | Giá trị đơn điệu do nguồn/framework truyền | Nó phản ánh partition nào, có idle partition không? |
| Phát kết quả ban đầu | Khi `watermark >= windowEnd` | Trigger có phát sớm theo count/processing time không? |
| Cho phép sửa kết quả | Tối đa 2 phút sau `windowEnd` theo watermark | Sink có upsert/retraction và version không? |
| Kết thúc cửa sổ | Khi `watermark >= windowEnd + 2 phút` | Ở đúng ngưỡng có còn nhận late event không? |
| Quá muộn | Ghi nhận `TOO_LATE` và gửi đường xử lý riêng | Bỏ có thống kê, quarantine hay backfill? |
| Bản ghi trùng | Demo yêu cầu nguồn đã dedup | ID nào là khóa dedup và giữ bao lâu? |
| Bản ghi sai | Báo lỗi/quarantine theo quy tắc | Có được tự dùng thời gian máy thay cho `eventTime`? |

**Quan trọng:** Các ngưỡng ở bảng trên là **quy ước của mô hình kiểm thử trong bài**, không phải hành vi mặc định của mọi hệ streaming. Ví dụ, một số framework định nghĩa allowed lateness với timer, trigger và ranh giới nghiêm ngặt khác nhau. Khi dùng công cụ thật, phải viết test theo chính xác API và cấu hình của nó.

### Chốt đơn vị thời gian và số tiền

- Dùng `Instant` cho mốc tuyệt đối; đừng nhầm `LocalDateTime` với một thời điểm duy nhất nếu thiếu `ZoneId`/offset.
- Dùng `Duration` cho khoảng năm phút, hai phút; tránh cộng số mili-giây rải rác trong code.
- Dùng `long amountCents` hoặc kiểu tiền chính xác, không dùng `double` cho tổng doanh thu.
- Mỗi event phải có ID và hợp đồng dedup rõ; một phép `SUM` không tự chống ghi trùng.
- Nếu có nhiều currency, phải nhóm riêng theo currency hoặc quy đổi theo hợp đồng tỷ giá trước khi cộng.

## 3. Biên cửa sổ tumbling: chính xác tại `start` và `end`

**Tumbling window** chia trục thời gian thành các khoảng không chồng lấn có kích thước cố định. Với kích thước năm phút, các cửa sổ:

```text
W0 = [10:00:00.000, 10:05:00.000)
W1 = [10:05:00.000, 10:10:00.000)
W2 = [10:10:00.000, 10:15:00.000)
```

Ký hiệu `[` nghĩa là **gồm mốc đầu**, `)` nghĩa là **không gồm mốc cuối**. Do đó:

| `eventTime` | Cửa sổ được gán | Lý do |
|---|---|---|
| `09:59:59.999` | `[09:55, 10:00)` | Trước mốc 10:00 |
| `10:00:00.000` | `[10:00, 10:05)` | Bằng mốc đầu: được nhận |
| `10:04:59.999` | `[10:00, 10:05)` | Vẫn nhỏ hơn 10:05 |
| `10:05:00.000` | `[10:05, 10:10)` | Bằng mốc cuối W0, không thuộc W0 |
| `10:09:59.999` | `[10:05, 10:10)` | Trước mốc 10:10 |
| `10:10:00.000` | `[10:10, 10:15)` | Bắt đầu W2 |

Một sự kiện **không được tính đồng thời ở W0 và W1** trong tumbling window có phân hoạch đúng. Ranh giới nửa mở giúp hai cửa sổ liền kề phủ thời gian liên tục mà không chồng nhau tại điểm tiếp giáp.

### 3.1. Tính điểm bắt đầu cửa sổ

Khi các cửa sổ được căn theo mốc epoch:

```text
startEpochMillis =
    floorDiv(eventEpochMillis, windowSizeMillis) * windowSizeMillis

end = start + windowSize
```

**Phải dùng phép chia lấy sàn** `floorDiv` chứ không mặc định lấy phép chia nguyên cắt về 0 khi timestamp có thể âm (trước epoch 1970-01-01T00:00:00Z). Ví dụ epoch `-1 ms` thuộc cửa sổ kết thúc tại epoch, không phải cửa sổ bắt đầu tại epoch.

Nếu đầu vào cần chính xác đến nano-giây, hãy xác định độ phân giải ngay từ đầu. Dùng `toEpochMilli()` nghĩa là đang làm việc ở độ chính xác mili-giây; khi hệ thống ghi sự kiện ở nano-giây, cần bảo đảm không vô tình làm mất thông tin quan trọng ở ranh giới. Với cửa sổ căn theo giây/phút nguyên, việc đổi đơn vị phải được kiểm chứng trên miền thời gian cho phép.

### 3.2. Kiểm thử ranh giới ±ε

Với mỗi cửa sổ và độ phân giải timestamp đã chọn, tối thiểu kiểm tra:

```text
start - ε    -> cửa sổ trước
start        -> cửa sổ hiện tại
start + ε    -> cửa sổ hiện tại
end - ε      -> cửa sổ hiện tại
end          -> cửa sổ sau
end + ε      -> cửa sổ sau
```

`ε` có thể là 1 ms hoặc 1 ns **theo độ chính xác thực tế** của dữ liệu. Không viết bài test dùng 1 ns rồi lặng lẽ truncate xuống mili-giây khiến test vô nghĩa.

## 4. Sliding/hopping window: một sự kiện có thể thuộc nhiều cửa sổ

Khác tumbling, **sliding/hopping window** thường có kích thước `size` lớn hơn bước trượt `slide`. Ví dụ size 10 phút, slide 5 phút:

```text
W0: [10:00, 10:10)
W1:       [10:05, 10:15)
W2:              [10:10, 10:20)
```

Một event ở 10:07 có thể nằm trong **W0 và W1**, đây là **đúng hợp đồng**, không phải dữ liệu trùng. Một event đúng 10:10 thuộc W1 và W2, không còn thuộc W0.

| `eventTime` | Cửa sổ chứa event |
|---|---|
| 10:04:59.999 | W0 |
| 10:05:00.000 | W0, W1 |
| 10:09:59.999 | W0, W1 |
| 10:10:00.000 | W1, W2 |
| 10:14:59.999 | W1, W2 |

**Bất biến:** mỗi kết quả cửa sổ là phép tổng hợp các event nằm trong **cửa sổ đó**. Không được so tổng mọi cửa sổ sliding với tổng input như thể mỗi event chỉ được đếm một lần; các cửa sổ chồng lấn cố ý tạo nhiều đóng góp.

Kiểm thử cần xác nhận **tập cửa sổ** mà mỗi event thuộc về, không chỉ một `windowStart`. Khi size không chia hết cho slide hoặc có offset căn chỉnh, phải dùng thuật toán gán cửa sổ đúng hợp đồng và thử cả các mốc âm/trước epoch.

## 5. Session window: biên có thể thay đổi khi event đến muộn

**Session window** thường nhóm các sự kiện cùng khóa có khoảng nghỉ không vượt quá một ngưỡng `gap`; cửa sổ có thể được mở rộng hoặc **ghép hai phiên** khi xuất hiện event nằm giữa.

Ví dụ với `gap = 10 phút` cho một khách hàng, nếu quy tắc là hai event liền kề có khoảng cách **nhỏ hơn 10 phút** thì thuộc cùng session:

```text
10:00, 10:08                   -> cùng session
10:00, 10:10                   -> hai session theo quy tắc < 10 phút
10:00, 10:08, 10:16            -> một session
10:00, 10:16, rồi đến 10:08    -> có thể phải merge hai session trước đó
```

Với một engine dùng điều kiện `<= gap`, trường hợp **đúng 10 phút** có thể được xử lý khác. Vì vậy **biên gap** là yêu cầu kiểm thử bắt buộc, không được dựa trên trực giác về từ “trong vòng 10 phút”.

### Tình huống cần kiểm thử

- Event đúng `gap - ε`, đúng `gap` và `gap + ε`.
- Event đến muộn nối hai session trước đó; tổng, start/end và số lần phát kết quả phải được cập nhật.
- Một user có nhiều session sát nhau hoặc trùng timestamp.
- Một session đã có kết quả tạm nhưng sau đó được merge; sink có hỗ trợ **retraction/xóa khóa cũ** rồi upsert session mới không?
- Late event chỉ xuất hiện sau khi state session đã dọn; kết quả phải theo chính sách rất muộn, không tự tạo một session sai lịch sử.

Session không luôn có `windowEnd` cố định từ đầu. Khi đến event mới hoặc event muộn, **ranh giới có thể thay đổi**, nên các bài test chỉ kiểm tra một công thức chia timestamp là chưa đủ.

## 6. Sai thứ tự: đừng biến arrival order thành event order

Xét bốn sự kiện:

| `eventId` | `eventTime` | Số tiền (cent) |
|---|---|---:|
| E-01 | 10:01 | 100 |
| E-02 | 10:04 | 200 |
| E-03 | 10:06 | 300 |
| E-04 | 10:03 | 50 |

Thứ tự worker nhận có thể là `E-03 → E-01 → E-02 → E-04`. Nếu cả bốn đều được chấp nhận:

```text
W0 [10:00, 10:05): E-01 + E-02 + E-04 = 350 cent
W1 [10:05, 10:10): E-03                 = 300 cent
```

Với `SUM` và `COUNT`, **thứ tự nhận không được làm thay đổi tổng cuối**, miễn là:

1. Cùng tập sự kiện hợp lệ, cùng phiên bản chuẩn hóa/dedup;
2. Chưa loại sự kiện nào theo watermark/late policy;
3. Dùng phép tổng hợp phù hợp, không overflow hay làm tròn khác nhau;
4. Không có hành vi phụ thuộc thứ tự ngoài hợp đồng.

Ngược lại, nếu watermark đã chốt W0 trước khi E-04 đến, event có thể bị loại là **quá muộn**, và tổng W0 trong đường chính sẽ khác 350. Sự khác biệt này là **hệ quả của chính sách chốt dữ liệu**, không phải bằng chứng phép cộng bị lỗi. Bài test phải đưa **thứ tự event và lịch tiến watermark** làm đầu vào, không chỉ danh sách event.

### Thứ tự có thể ảnh hưởng những phép toán nào?

| Phép toán | Khi nào cần kiểm tra thứ tự |
|---|---|
| `SUM` / `COUNT` | Thường bất biến với hoán vị của cùng tập dữ liệu được chấp nhận |
| `MIN` / `MAX` | Bất biến với hoán vị khi quy tắc tie/null rõ |
| `FIRST` / `LAST` | Phải chốt theo event time, processing time hay sequence |
| Top-k với tie | Cần comparator/tie-break để kết quả ổn định |
| Session | Event muộn có thể mở rộng/merge session |
| CEP liên tiếp | Thứ tự và các event xen giữa là bản chất của mẫu |
| Stream–stream join | Match phụ thuộc cả hai luồng, interval và thời điểm dọn state |
| Median/percentile xấp xỉ | Một số sketch có thể nhạy với thứ tự cập nhật/merge |
| Tiền tính bằng `double` | Sai số dấu phẩy động có thể phụ thuộc thứ tự cộng |

Đặc biệt, `Stream.sorted()` trên một `List` hữu hạn **không thay thế** xử lý out-of-order trong một stream vô hạn. Streaming thật cần buffer có giới hạn, watermark/timer và chính sách late event.

## 7. Watermark, kết quả tạm và ngưỡng quá muộn

Với W0 = `[10:00, 10:05)` và allowed lateness **hai phút tính theo watermark sau khi kết thúc cửa sổ**, mô hình bài học chọn:

```text
Watermark < 10:05:
  W0 còn đang thu sự kiện; chưa phát kết quả ON_TIME.

Watermark = 10:05:
  Phát kết quả ON_TIME hiện có cho W0.

10:05 <= watermark < 10:07:
  W0 đã phát, nhưng vẫn nhận sự kiện W0 đến muộn;
  phát UPSERT/CORRECTION khi tổng thay đổi.

Watermark = 10:07:
  Phát trạng thái FINAL, dọn state W0.
  Event thuộc W0 đến sau đó -> TOO_LATE.
```

Ở đây, **allowed lateness không có nghĩa mỗi event được đến trễ tối đa hai phút so với `eventTime` của chính nó**. Đó là khoảng mở rộng vòng đời **của cửa sổ** sau `windowEnd` theo tiến độ watermark trong mô hình này.

Ví dụ W0 có event lúc 10:00:00 và được nhận khi watermark là 10:06:30: nó vẫn được nhận vào W0 dù chênh lệch giữa timestamp và watermark hơn sáu phút, vì **cửa sổ chưa final**. Khi watermark đạt 10:07:00, một event có timestamp 10:04:59 bị xem là quá muộn theo hợp đồng.

### 7.1. Ranh giới trigger cũng cần kiểm thử

| Watermark | Trạng thái W0 | Event mới của W0 được phép xử lý? |
|---|---|---|
| 10:04:59.999 | Chưa phát ON_TIME | Có |
| 10:05:00.000 | Đã đủ điều kiện ON_TIME | Có, dưới dạng cập nhật muộn |
| 10:06:59.999 | ON_TIME đã phát, chưa final | Có, dưới dạng cập nhật |
| 10:07:00.000 | FINAL, state được dọn | **Không** |
| 10:07:00.001 | Đã final | **Không** |

Nếu framework quy định timer bằng bất đẳng thức khác hoặc watermark là **lower bound trên timestamp của event tương lai**, hãy điều chỉnh bài test theo chính sách của framework. Đừng trộn ranh giới `>` và `>=` giữa code, test và tài liệu.

### 7.2. Kết quả “đã phát” có thể chưa phải “cuối cùng”

Giả sử báo cáo đã gửi:

```text
10:05:00  W0 ON_TIME  total=300, count=2
10:06:00  W0 UPSERT   total=350, count=3
10:07:00  W0 FINAL    total=350, count=3
```

Nếu downstream **append cả ba dòng rồi SUM** thì sẽ tính sai thành 1.000 cent. Chúng là **ba phiên bản của cùng một kết quả cửa sổ**, không phải ba giao dịch mới. Sink nên nhận dạng kết quả theo `(windowStart, groupKey, logicVersion)`, sử dụng **version/upsert** hoặc retraction phù hợp.

Trong hệ thống chỉ phát kết quả sau khi final, không có chuỗi ON_TIME/UPSERT như ví dụ, nhưng độ trễ báo cáo sẽ lớn hơn. Chọn ngữ nghĩa công bố theo SLA và yêu cầu nghiệp vụ.

## 8. Dữ liệu đến rất muộn: không thể xử lý giống event vừa đến chậm

**Late** và **very late** không chỉ phân biệt bằng bao nhiêu phút trôi qua trên đồng hồ máy. Định nghĩa phải gắn với trạng thái cửa sổ và chính sách chấp nhận:

- **Out-of-order nhưng còn hợp lệ:** event đến không theo thứ tự, cửa sổ chưa bị final.
- **Late được chấp nhận:** kết quả ban đầu đã phát, state còn mở, có thể phát cập nhật.
- **Very late/too late:** event thuộc cửa sổ đã final hoặc vượt ngưỡng không còn được xử lý trong đường chính.
- **Replay/trùng:** một event đã tính bị gửi lại; dù nằm trong cửa sổ mở, không được tự cộng lần hai nếu nghiệp vụ yêu cầu duy nhất.
- **Correction lịch sử:** bản ghi cũ thay đổi, có thể cần trừ đóng góp cũ/cộng mới hoặc dựng lại partition; không đơn giản là một late insert.

### 8.1. Những lựa chọn khi quá muộn

| Chính sách | Tác dụng | Cần ghi rõ |
|---|---|---|
| Drop có kiểm soát | Không đổi kết quả đã final | Metric số lượng, lý do, dấu vết kiểm toán nếu cần |
| Side output / dead-letter | Lưu event riêng để phân tích | Retention, quyền truy cập, xử lý lặp |
| Quarantine | Chờ con người hoặc quy trình tự động phân loại | SLA và điều kiện phát lại |
| Backfill/recompute | Tính lại partition/cửa sổ quá khứ | Dữ liệu nguồn, version logic, mapping/FX, publish mới |
| Correction/upsert có phiên bản | Sửa kết quả cũ | Sink và downstream phải hỗ trợ revision/retraction |

Không nên **mở lại state đã bị dọn** chỉ bằng cách tạo một `HashMap` mới cho timestamp quá khứ rồi phát bản “final” khác: điều đó có thể làm mất các bản ghi cũ từng được tính. Nếu cần sửa lịch sử, hãy dùng nguồn sự thật đầy đủ hoặc cơ chế correction có giữ đóng góp trước.

### 8.2. Một số nguồn tạo dữ liệu rất muộn

- Thiết bị offline nhiều ngày rồi gửi backlog.
- Message broker/connector bị ngắt và phát lại dữ liệu cũ.
- Timestamp sai múi giờ hoặc format khiến thời điểm bị dịch nhiều giờ.
- Clock drift, đồng hồ máy phát sai hoặc trường timestamp được parse nhầm đơn vị giây–mili-giây.
- Bản ghi từ nguồn phụ chỉ được đồng bộ theo batch hàng ngày.
- CDC backfill bổ sung event time của các tháng trước.

Một event quá muộn có thể là **dữ liệu hợp lệ về nghiệp vụ**. Đưa nó sang side output không có nghĩa tự động loại khỏi mọi báo cáo tài chính; quyết định cuối phải theo hợp đồng công bố và đối soát.

## 9. Ma trận kiểm thử biên và sai thứ tự

Tối thiểu, một bộ test nên bao phủ các chiều độc lập:

| Nhóm test | Input/điều kiện | Điều cần khẳng định |
|---|---|---|
| Đúng `start` | 10:00:00.000 | Thuộc W0 |
| Trước `start` một tick | 09:59:59.999 | Thuộc cửa sổ trước |
| Đúng `end` | 10:05:00.000 | Thuộc W1, không thuộc W0 |
| Trước `end` một tick | 10:04:59.999 | Thuộc W0 |
| Watermark đúng end | 10:05:00.000 | Phát ON_TIME của W0 |
| Watermark trước final một tick | 10:06:59.999 | W0 còn nhận late |
| Watermark đúng final | 10:07:00.000 | W0 final và dọn state |
| Event sau khi final | eventTime thuộc W0, nhận sau wm 10:07 | TOO_LATE |
| Hoán vị arrival | Cùng tập event, cùng policy nhận | Final aggregate bất biến nếu tất cả được nhận |
| Watermark đi lùi | wm mới nhỏ hơn wm cũ | Báo lỗi, không áp |
| Watermark nhảy qua hai ngưỡng | Từ 10:00 tới 10:08 | Theo quy ước, ON_TIME/FINAL phải nhất quán |
| Cửa sổ trống | Không có event trong W1 | Không tự tạo dòng 0 nếu policy không yêu cầu |
| Duplicate input | Cùng `eventId` được đọc lại | Dedup/idempotency theo hợp đồng |
| Sự kiện sửa/xóa | Event đã tính có phiên bản mới | Trừ bản cũ/cộng mới hoặc rebuild |
| Sai thời gian | Null, parse lỗi, timestamp tương lai bất thường | Reject/quarantine, không lấy giờ máy thay |
| Sai đơn vị | Epoch giây bị đọc như millis | Test phát hiện sai lệch cửa sổ lớn |
| Tràn số | `SUM(long)` vượt giới hạn | Báo lỗi, không silent wrap |
| Nhiều currency | USD và VND cùng cửa sổ | Không cộng nếu chưa đồng nhất tiền |

Đừng chỉ viết kiểm thử “có một kết quả”. Hãy kiểm tra **khóa cửa sổ**, số tiền, số bản ghi, thứ tự version, loại phát (ON_TIME/UPSERT/FINAL), số late event bị chuyển riêng và trạng thái được dọn.

## 10. Java 17: bộ xử lý tumbling window với watermark điều khiển được

Để kiểm thử có tính lặp lại, ví dụ sau **không gọi `Instant.now()`**. Một đối tượng nhận các `Sale` và nhận watermark do test truyền vào. Kích thước cửa sổ là 5 phút, allowed lateness 2 phút. Khi một cửa sổ đã ON_TIME, event mới được chấp nhận sẽ phát **UPSERT**. Khi watermark đạt `end + 2 phút`, phát **FINAL** rồi xóa state.

Đây là mô hình minh họa theo đúng hợp đồng mục 2, **không phải engine streaming production**. Nó giữ state trong `TreeMap` để thứ tự output ổn định khi test; yêu cầu dữ liệu nguồn đã được validate và dedup trước.

```java
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;

public class WindowBoundaryDemo {
    static final Duration SIZE = Duration.ofMinutes(5);
    static final Duration ALLOWED_LATENESS = Duration.ofMinutes(2);

    record Sale(String eventId, Instant eventTime, long amountCents) {}

    enum Decision {
        ACCEPTED,
        ACCEPTED_LATE,
        TOO_LATE
    }

    enum Kind {
        ON_TIME,
        UPSERT,
        FINAL
    }

    record Update(
            Instant start,
            Instant end,
            long count,
            long totalCents,
            long version,
            Kind kind
    ) {}

    static final class Accumulator {
        long count;
        long totalCents;
        long version;
        boolean published;
    }

    static final class Processor {
        private final Map<Instant, Accumulator> windows =
                new TreeMap<>();
        private final List<Update> updates = new ArrayList<>();
        private final List<Sale> veryLate = new ArrayList<>();
        private Instant watermark = Instant.MIN;

        static Instant startFor(Instant time) {
            // Demo giới hạn ở Instant biểu diễn được theo epoch ms.
            long sizeMs = SIZE.toMillis();
            long startMs = Math.floorDiv(
                    time.toEpochMilli(), sizeMs) * sizeMs;
            return Instant.ofEpochMilli(startMs);
        }

        static Instant endFor(Instant start) {
            return start.plus(SIZE);
        }

        private void emit(
                Instant start, Accumulator state, Kind kind
        ) {
            state.version = Math.addExact(state.version, 1L);
            updates.add(new Update(
                    start,
                    endFor(start),
                    state.count,
                    state.totalCents,
                    state.version,
                    kind
            ));
        }

        Decision onEvent(Sale sale) {
            if (sale == null || sale.eventId() == null
                    || sale.eventId().isBlank()
                    || sale.eventTime() == null) {
                throw new IllegalArgumentException(
                        "Event thiếu ID hoặc eventTime");
            }

            Instant start = startFor(sale.eventTime());
            Instant end = endFor(start);
            Instant finalThreshold = end.plus(ALLOWED_LATENESS);

            // Ở đúng watermark final, cửa sổ đã đóng.
            if (!watermark.isBefore(finalThreshold)) {
                veryLate.add(sale);
                return Decision.TOO_LATE;
            }

            Accumulator state = windows.computeIfAbsent(
                    start, k -> new Accumulator());
            // Tính trước để tràn số không làm cập nhật nửa chừng.
            long nextCount = Math.addExact(state.count, 1L);
            long nextSum = Math.addExact(
                    state.totalCents, sale.amountCents());
            state.count = nextCount;
            state.totalCents = nextSum;

            if (state.published) {
                emit(start, state, Kind.UPSERT);
                return Decision.ACCEPTED_LATE;
            }
            return Decision.ACCEPTED;
        }

        void advanceWatermark(Instant next) {
            if (next == null || next.isBefore(watermark)) {
                throw new IllegalArgumentException(
                        "Watermark không được đi lùi");
            }
            watermark = next;

            var iterator = windows.entrySet().iterator();
            while (iterator.hasNext()) {
                var entry = iterator.next();
                Instant start = entry.getKey();
                Instant end = endFor(start);
                Accumulator state = entry.getValue();

                if (!state.published && !watermark.isBefore(end)) {
                    state.published = true;
                    emit(start, state, Kind.ON_TIME);
                }

                Instant finalThreshold = end.plus(ALLOWED_LATENESS);
                if (!watermark.isBefore(finalThreshold)) {
                    // Ngay cả khi watermark nhảy qua cả hai
                    // ngưỡng, demo vẫn phát ON_TIME rồi FINAL.
                    emit(start, state, Kind.FINAL);
                    iterator.remove();
                }
            }
        }

        List<Update> updates() {
            return List.copyOf(updates);
        }

        List<Sale> veryLateEvents() {
            return List.copyOf(veryLate);
        }

        int openWindowCount() {
            return windows.size();
        }
    }

    static Sale sale(String id, String time, long cents) {
        return new Sale(id, Instant.parse(time), cents);
    }

    public static void main(String[] args) {
        Processor processor = new Processor();

        processor.onEvent(
                sale("E1", "2026-11-29T10:00:00Z", 100));
        processor.onEvent(
                sale("E2", "2026-11-29T10:04:59.999Z", 200));
        processor.onEvent(
                sale("E3", "2026-11-29T10:05:00Z", 300));

        // W0 đạt điều kiện phát ban đầu.
        processor.advanceWatermark(
                Instant.parse("2026-11-29T10:05:00Z"));

        // E4 xảy ra trong W0 nhưng chỉ nhận sau ON_TIME.
        Decision late = processor.onEvent(
                sale("E4", "2026-11-29T10:03:00Z", 50));

        // W0 đạt ngưỡng final; sau đó E5 bị loại.
        processor.advanceWatermark(
                Instant.parse("2026-11-29T10:07:00Z"));
        Decision tooLate = processor.onEvent(
                sale("E5", "2026-11-29T10:04:00Z", 999));

        for (Update update : processor.updates()) {
            System.out.println(update.kind()
                    + " start=" + update.start()
                    + " count=" + update.count()
                    + " cents=" + update.totalCents());
        }
        System.out.println("late=" + late);
        System.out.println("tooLate=" + tooLate);
        System.out.println(
                "veryLateCount=" + processor.veryLateEvents().size());
    }
}
```

Kết quả mong đợi (định dạng thời gian của `Instant.toString()`):

```text
ON_TIME start=2026-11-29T10:00:00Z count=2 cents=300
UPSERT start=2026-11-29T10:00:00Z count=3 cents=350
FINAL start=2026-11-29T10:00:00Z count=3 cents=350
late=ACCEPTED_LATE
tooLate=TOO_LATE
veryLateCount=1
```

E3 ở đúng 10:05 thuộc **W1**, nên không xuất hiện trong ba cập nhật trên của W0. Khi watermark mới đạt 10:07, W1 vẫn chưa đến `end = 10:10` nên còn ở trạng thái mở. Nếu tiếp tục đưa watermark đến 10:10, mô hình sẽ phát ON_TIME của W1 với tổng 300 cent.

### Giới hạn quan trọng của demo

- Không có **dedup**, correction/update/delete, đơn vị tiền tệ, join hay state ngoài JVM; những bước này phải có hợp đồng riêng trước khi đưa event vào `onEvent`.
- Bộ xử lý dùng `long` và `Math.addExact` để phát hiện overflow, nhưng giả định nguồn tiền đã đúng đơn vị và cùng currency.
- `startFor` dùng độ phân giải mili-giây và mốc epoch; không minh họa mọi `Instant` cực trị hoặc window theo local timezone/DST.
- `updates` và `veryLate` là `List` giữ toàn bộ kết quả trong RAM để tiện test. Trong stream vô hạn, chúng phải được thay bằng **sink/side output** có backpressure, idempotency, retention và checkpoint.
- `TreeMap` cho phép duyệt cửa sổ ổn định, nhưng tiến watermark quét mọi cửa sổ mở; engine thật thường dùng **event-time timers** và state backend.
- Mô hình phát **ON_TIME và FINAL** kể cả khi watermark nhảy một bước qua cả hai ngưỡng. Framework thật có thể có chính sách chỉ phát kết quả cuối hoặc nhiều trigger khác.
- Nếu event tới khi watermark đã qua `windowEnd` nhưng state chưa từng được tạo, mô hình vẫn có thể tạo window, nhận event và phát ON_TIME/FINAL khi watermark tiến lần nữa. Đây là đơn giản hóa; production cần xác định **trigger ngay lập tức** cho sự kiện thuộc cửa sổ đã qua end nhưng chưa final.
- Mỗi kết quả update có version trong phạm vi state còn mở; sink production cần khóa idempotency và quy tắc revision có thể phục hồi qua checkpoint. Không được dùng version cục bộ của demo làm cam kết exactly-once end-to-end.

## 11. Java 17: bộ kiểm thử không phụ thuộc đồng hồ máy

Ta có thể viết bộ assertion độc lập, gọi trực tiếp API của `WindowBoundaryDemo`. Ý tưởng: **time và watermark là đầu vào do test điều khiển**, không dùng `Thread.sleep()` để chờ thời gian trôi.

Ví dụ dưới đây đặt trong cùng package với `WindowBoundaryDemo`, hoặc hai lớp cùng thư mục khi dùng default package.

```java
import java.time.Instant;
import java.util.List;

public class WindowBoundaryChecks {
    static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    static Instant at(String iso) {
        return Instant.parse(iso);
    }

    static void testHalfOpenBoundary() {
        Instant w0Start = at("2026-11-29T10:00:00Z");
        Instant w1Start = at("2026-11-29T10:05:00Z");

        check(WindowBoundaryDemo.Processor.startFor(
                at("2026-11-29T10:00:00Z")).equals(w0Start),
                "Sai start");
        check(WindowBoundaryDemo.Processor.startFor(
                at("2026-11-29T10:04:59.999Z")).equals(w0Start),
                "Sai end-epsilon");
        check(WindowBoundaryDemo.Processor.startFor(
                at("2026-11-29T10:05:00Z")).equals(w1Start),
                "Đúng end phải sang cửa sổ mới");

        Instant epochBefore = Instant.ofEpochMilli(-1L);
        check(WindowBoundaryDemo.Processor.startFor(epochBefore)
                .equals(Instant.ofEpochMilli(-300000L)),
                "Chia lấy sàn với timestamp âm");
    }

    static void testOnTimeLateFinal() {
        var p = new WindowBoundaryDemo.Processor();
        p.onEvent(WindowBoundaryDemo.sale(
                "A", "2026-11-29T10:01:00Z", 100));
        p.advanceWatermark(at("2026-11-29T10:05:00Z"));

        check(p.updates().size() == 1, "Cần một ON_TIME");
        check(p.updates().get(0).kind()
                == WindowBoundaryDemo.Kind.ON_TIME,
                "Không phải ON_TIME");

        var late = p.onEvent(WindowBoundaryDemo.sale(
                "B", "2026-11-29T10:04:59.999Z", 200));
        check(late == WindowBoundaryDemo.Decision.ACCEPTED_LATE,
                "Late được chấp nhận trước ngưỡng final");
        check(p.updates().size() == 2, "Cần UPSERT");
        check(p.updates().get(1).totalCents() == 300,
                "Sai tổng sau UPSERT");

        p.advanceWatermark(at("2026-11-29T10:06:59.999Z"));
        check(p.openWindowCount() == 1,
                "Không được dọn trước ngưỡng final");
        p.advanceWatermark(at("2026-11-29T10:07:00Z"));
        check(p.openWindowCount() == 0,
                "Phải dọn tại ngưỡng final");

        var dropped = p.onEvent(WindowBoundaryDemo.sale(
                "C", "2026-11-29T10:03:00Z", 400));
        check(dropped == WindowBoundaryDemo.Decision.TOO_LATE,
                "Very late phải đi side output");
        check(p.veryLateEvents().size() == 1,
                "Sai số very late");
    }

    static void testReorderBeforeWatermark() {
        List<WindowBoundaryDemo.Sale> events = List.of(
                WindowBoundaryDemo.sale(
                        "A", "2026-11-29T10:01:00Z", 100),
                WindowBoundaryDemo.sale(
                        "B", "2026-11-29T10:03:00Z", 50),
                WindowBoundaryDemo.sale(
                        "C", "2026-11-29T10:04:00Z", 200)
        );

        var p1 = new WindowBoundaryDemo.Processor();
        var p2 = new WindowBoundaryDemo.Processor();
        for (var event : events) p1.onEvent(event);
        for (int i = events.size() - 1; i >= 0; i--) {
            p2.onEvent(events.get(i));
        }

        Instant finalWm = at("2026-11-29T10:07:00Z");
        p1.advanceWatermark(finalWm);
        p2.advanceWatermark(finalWm);

        var u1 = p1.updates().get(p1.updates().size() - 1);
        var u2 = p2.updates().get(p2.updates().size() - 1);
        check(u1.kind() == WindowBoundaryDemo.Kind.FINAL,
                "P1 cần FINAL");
        check(u2.kind() == WindowBoundaryDemo.Kind.FINAL,
                "P2 cần FINAL");
        check(u1.totalCents() == 350 && u2.totalCents() == 350,
                "Tổng phụ thuộc thứ tự arrival");
        check(u1.count() == 3 && u2.count() == 3,
                "Count phụ thuộc thứ tự arrival");
    }

    public static void main(String[] args) {
        testHalfOpenBoundary();
        testOnTimeLateFinal();
        testReorderBeforeWatermark();
        System.out.println("ALL WINDOW CHECKS PASSED");
    }
}
```

Kết quả kỳ vọng:

```text
ALL WINDOW CHECKS PASSED
```

Đoạn kiểm thử minh họa ý tưởng **assertion có kết quả mong đợi**, không phải tuyên bố rằng toàn bộ engine streaming đã được QA. Cần thêm các trường hợp watermark nhảy qua nhiều cửa sổ, thay đổi partition, restart, duplicate, late event ngay sát ngưỡng và session window.

## 12. Kiểm thử hoán vị và tính chất thay vì chỉ một timeline

### 12.1. Tính chất của tumbling window

Với một timestamp hợp lệ và cấu hình cố định:

```text
start(eventTime) <= eventTime < end(eventTime)
end(eventTime) = start(eventTime) + windowSize
start(eventTime + windowSize)
  = start(eventTime) + windowSize
```

Tính chất cuối áp dụng cho cửa sổ cố định, căn theo cùng epoch, trên miền timestamp không overflow. Tạo hàng nghìn timestamp ngẫu nhiên nằm trước/sau mỗi ranh giới để tìm lỗi chia lấy sàn, precision và phép cộng.

### 12.2. Tính bất biến với hoán vị

Với tập `S` có event ID duy nhất, cùng điều kiện lọc và **watermark chưa loại bất kỳ event nào**:

```text
Aggregate(S)
  = Aggregate(permutation(S))
```

Không nhất thiết yêu cầu **chuỗi update tạm** giống nhau giữa hai lần chạy nếu event được nhận xen với watermark khác nhau. Hãy so **trạng thái final theo từng khóa cửa sổ** hoặc so một canonical multiset của output theo hợp đồng.

### 12.3. Hoán vị cùng lịch watermark

Khi test cấp streaming, việc thay thứ tự event nhưng **giữ cùng lịch watermark** có thể khiến một số event từ được nhận trở thành TOO_LATE. Do đó, nếu test đòi kết quả bất biến, cần bảo đảm mọi hoán vị đều thuộc miền **được chấp nhận**. Với kịch bản cố tình vượt watermark, điều đúng phải là **sự khác biệt được giải thích bởi late policy** và các metric tương ứng, không phải ép hai kết quả luôn bằng nhau.

### 12.4. Thay đổi partition

Chia cùng tập dữ liệu thành hai hoặc nhiều partition rồi chạy lại với số worker khác nhau. Với tổng hợp `SUM/COUNT`:

- Tập event hợp lệ cuối phải giữ nguyên.
- Một event không được xuất hiện hai lần vì replay hoặc fan-out ngoài hợp đồng.
- Tổng theo cửa sổ và khóa nhóm phải tương đương.
- Watermark tổng hợp từ nhiều partition phải tuân theo cách engine kết hợp watermark, thường bị giới hạn bởi partition chậm; chính sách **idle partition** cần được kiểm thử.

## 13. Timezone, DST và precision: các biên dễ bị bỏ sót

### 13.1. `Instant` và ngày giờ địa phương

`Instant` biểu diễn một thời điểm tuyệt đối. `LocalDateTime` chỉ là ngày giờ hiển thị **không kèm múi giờ**, nên `2026-11-01 01:30` có thể là thời điểm **không duy nhất** ở vùng chuyển đổi daylight-saving time. Ngược lại, có những giờ địa phương không tồn tại khi đồng hồ nhảy tiến.

Nếu báo cáo yêu cầu **mỗi ngày theo giờ địa phương**, cửa sổ phải được xây theo `ZoneId` nghiệp vụ, không đơn giản lấy `Instant` cộng 24 giờ kể từ UTC midnight. Một ngày có đổi DST có thể dài 23 hoặc 25 giờ.

**Kiểm thử cần có:**

1. Hai thời điểm khác nhau có cùng giờ địa phương trong ngày “fall back”.
2. Giờ địa phương không tồn tại trong ngày “spring forward”.
3. Cửa sổ đúng giao điểm nửa đêm và ngày/tháng/năm.
4. Dữ liệu có nhiều timezone hoặc offset nhưng cùng một `Instant`.
5. Chuyển `ZonedDateTime` sang `Instant` và ngược lại, với cùng phiên bản quy tắc timezone của môi trường.

### 13.2. Giây, mili-giây và nano-giây

Một timestamp epoch có thể được lưu theo `seconds` hoặc `milliseconds`. Đọc `1_700_000_000` như milli-giây thay vì giây làm thời điểm lệch hàng chục năm; các bản ghi có thể đột ngột thành “rất muộn”.

Kiểm thử parse nên có trường:

| Input | Hợp đồng | Kiểm tra |
|---|---|---|
| ISO-8601 có `Z` | UTC instant | Parse thành `Instant` |
| ISO-8601 có offset `+07:00` | Cùng thời điểm tuyệt đối sau đổi offset | So epoch |
| Epoch seconds | Số giây từ epoch | Dùng `Instant.ofEpochSecond` |
| Epoch milliseconds | Số mili-giây từ epoch | Dùng `Instant.ofEpochMilli` |
| Local date/time thiếu zone | Chưa đủ để suy một instant | Từ chối hoặc bổ sung zone theo contract |
| Giá trị leap-second/định dạng bất thường | Phụ thuộc thư viện/nguồn | Không tự sửa timestamp không có quy tắc |

**Chọn độ phân giải dữ liệu và cửa sổ trước khi viết test ±ε.** Không trộn mili-giây của nguồn A với nano-giây của nguồn B mà không định nghĩa canonical precision.

## 14. Join, CEP và cửa sổ có state: test thêm các đường phụ thuộc thời gian

Một pipeline thường không chỉ có `groupBy(window)`. Join và CEP cũng phụ thuộc biên:

### Interval join

Nếu điều kiện thanh toán hợp lệ `orderTime <= paymentTime <= orderTime + 5 phút`:

```text
payment = orderTime - ε       -> KHÔNG ghép
payment = orderTime           -> GHÉP
payment = orderTime + 5m      -> GHÉP
payment = orderTime + 5m + ε  -> KHÔNG ghép
```

Ngoài ra, khi dọn state order, phải dựa trên **watermark của luồng payment**; khi dọn payment đang chờ, phải xét **watermark của luồng order**. Test payment đến trước order, watermark đứng yên và trùng khóa nhiều-nhiều để tránh bỏ sót hoặc nhân đôi cặp khớp.

### CEP liên tiếp

Với mẫu ba FAILED liên tiếp trong mười phút:

- FAILED–FAILED–FAILED trong giới hạn: phát cảnh báo.
- FAILED–SUCCESS–FAILED–FAILED: **không** có ba lần liên tiếp sau SUCCESS.
- Event đến muộn có SUCCESS nằm giữa ba FAILED đã cảnh báo: tùy hợp đồng, cần sửa/retract cảnh báo hoặc chuyển side output.
- Ba FAILED đúng biên mười phút: phải kiểm tra quy tắc `<` hay `<=`.
- Hai event cùng timestamp: có sequence/tie-break để phân biệt thứ tự logic.

Các mẫu CEP có thể có nhiều partial matches; không thể chỉ sửa tổng tiền một cửa sổ bằng `UPSERT` nếu cần thay đổi cả tập match và cảnh báo.

## 15. Checkpoint, retry và lỗi: những test cần chủ động gây sự cố

Sự kiện có thể được đọc và xử lý lại khi job chết trước khi commit/checkpoint. Một kết quả đã phát cũng có thể được gửi lại nếu sink không tham gia transaction hoặc không có khóa idempotency.

**Một bài test khôi phục chuẩn nên:**

1. Chạy bộ dữ liệu kiểm chứng không có lỗi, lưu output tham chiếu.
2. Chạy cùng dữ liệu, cố ý dừng sau khi đã nhận một số event nhưng trước checkpoint.
3. Khôi phục **state cửa sổ, source positions, watermark/timer và dedup state** từ mốc hợp lệ.
4. Replay những event thuộc đoạn chưa commit.
5. So trạng thái final, số bản ghi và kết quả upsert/retraction ở sink với chạy tham chiếu.
6. Lặp lại tại các điểm crash khác nhau: ngay trước ON_TIME, sau UPSERT nhưng trước checkpoint, và ngay khi FINAL/dọn state.

Nếu chỉ so `sum` trong RAM, vẫn chưa chứng minh đúng ở **sink**: một lần UPSERT đã gửi có thể bị gửi lại, một FINAL có thể bị mất, hoặc một record đã được đọc lại nhưng không còn trong dedup state.

### Khóa kết quả và revision

Một bản tổng hợp có thể được định danh:

```text
(logicVersion, windowStart, windowEnd, groupKey)
```

Mỗi cập nhật mang revision hoặc transaction ID theo cơ chế của hệ thống. Sink phải biết **cập nhật nào thắng** và tránh áp một revision cũ đè lên revision mới khi output được gửi không theo thứ tự. Không giả định mọi sink tự tạo exactly-once chỉ vì worker có checkpoint.

### Kiểm thử rất muộn sau khi đã dọn state

Kịch bản:

```text
10:05  W0 ON_TIME
10:07  W0 FINAL, state removed
10:20  E-old(eventTime=10:03) đến
```

Đường chính phải thực hiện **đúng chính sách TOO_LATE**, không tái tạo một W0 rỗng rồi phát một tổng mới đè lên 350 cent. Nếu nghiệp vụ yêu cầu sửa kết quả lịch sử, sự kiện này phải đi qua pipeline correction/backfill có dữ liệu và phiên bản đầy đủ.

## 16. Kiểm thử hệ phân tán và watermark nhiều nguồn

Trong hệ nhiều partition, watermark toàn job thường bị ảnh hưởng bởi tiến độ chậm nhất trong các input liên quan. Ví dụ:

```text
Partition A watermark = 10:15
Partition B watermark = 10:03
Window W0 end        = 10:05
```

Nếu engine sử dụng min watermark để bảo đảm không bỏ sự kiện hợp lệ từ B, thì W0 **chưa thể final theo tiến độ chung** chỉ vì A đã đạt 10:15. Một partition mất kết nối hoặc không có event có thể giữ watermark ở giá trị cũ, khiến state không dọn được.

Cơ chế **idleness** có thể cho phép một partition thật sự nhàn rỗi không chặn tiến độ, nhưng phải có quy tắc và kiểm thử:

- Nếu partition B được đánh dấu idle quá sớm, dữ liệu B đến sau có bị chuyển thành quá muộn không?
- Nếu B quay lại sau khoảng im lặng, watermark có thể đi lùi không, và engine sẽ xử lý thế nào?
- Khi scale từ 4 lên 8 worker, keyed state và timer có được khôi phục đúng owner mới?
- Khi một worker replay dữ liệu cũ, sink có nhận trùng bản tổng hợp hoặc phiên bản cũ không?
- Khi key skew khiến một worker tụt lag, watermark có phản ánh đúng tiến độ partition ấy không?

**Không lấy timestamp lớn nhất từng thấy toàn hệ thống làm watermark rồi mặc định mọi nguồn đã đến kịp.** Outlier timestamp tương lai hoặc một partition nhanh có thể khiến hệ thống chốt sai dữ liệu của partition chậm.

## 17. Đo và quan sát kết quả kiểm thử

| Metric | Ý nghĩa |
|---|---|
| `events_ingested` / `events_accepted` | Tổng đầu vào và số event thuộc đường chính |
| `events_too_late` | Số event bị phân loại rất muộn |
| `event_time_lag` | Khoảng cách giữa thời điểm nguồn và tiến độ xử lý |
| `watermark_lag_by_partition` | Partition nào giữ watermark |
| `on_time_emissions` | Số lần phát kết quả ban đầu |
| `upsert_emissions` / `retractions` | Số lần kết quả đã phát bị sửa |
| `final_emissions` | Số cửa sổ được chốt |
| `open_windows` / `state_bytes` | Áp lực state và khả năng dọn |
| `checkpoint_duration` / `restore_duration` | Chi phí phục hồi |
| `duplicate_rejections` | Bản gửi lại được xử lý theo dedup |
| `reconciliation_diff` | Chênh lệch với nguồn/snapshot kiểm chứng |
| `sink_conflict_revision` | Cập nhật cũ ghi sau cập nhật mới |

Nếu chỉ theo dõi số event bị drop, bạn có thể bỏ sót lỗi quan trọng hơn: **sự kiện vẫn được nhận nhưng vào sai cửa sổ**, hoặc một UPSERT bị downstream đọc như append tạo số tiền gấp nhiều lần.

Nên kiểm thử thêm khi có **backpressure**: downstream chậm, checkpoint kéo dài, watermark đứng yên và queue tăng. Khi đó xử lý event time đúng có thể vẫn cần nhiều state hơn dự kiến; không được “giải quyết” bằng cách tự động nâng watermark và bỏ dữ liệu hợp lệ.

### Bất biến đối soát

Với **tumbling window**, dữ liệu đầu vào đã chuẩn hóa và mỗi ID hợp lệ chỉ góp một lần:

```text
SUM(final totals của các cửa sổ không chồng lấn)
  = SUM(amountCents của các event được chấp nhận)
```

Điều kiện là phạm vi cửa sổ bao phủ đúng các event được xét và không có correction chưa áp; nếu quá muộn bị loại khỏi đường chính, chúng phải được **đối soát riêng**, không giả vờ tổng cuối bằng tổng mọi input bất kể late policy. Với sliding window, cùng event có thể thuộc nhiều cửa sổ nên bất biến dạng tổng đơn giản trên toàn bộ output không còn áp dụng.

## 18. Những sai lầm thường gặp

1. **Đặt `end` là inclusive trong cửa sổ liền kề.** Một event ở ranh giới bị tính hai lần.
2. **Dùng phép chia nguyên cắt về 0 cho timestamp âm.** Phân loại sai cửa sổ trước epoch.
3. **Nhầm event time với processing time.** Backlog hoặc replay làm kết quả đổi.
4. **Dùng `Instant.now()` trong test.** Test khó lặp lại và phụ thuộc tốc độ máy.
5. **Chỉ kiểm thử dữ liệu đến đúng thứ tự.** Bỏ các ca arrival order đảo lộn.
6. **Coi watermark là timestamp lớn nhất đã thấy.** Bỏ dữ liệu của partition chậm.
7. **Nhầm allowed lateness với độ trễ của từng event.** Sai chính sách đóng cửa sổ.
8. **Dọn state ngay khi phát ON_TIME.** Không còn khả năng áp late event được phép.
9. **Nhận event sau FINAL rồi tạo lại cửa sổ rỗng.** Có nguy cơ ghi đè báo cáo lịch sử.
10. **Append các bản ON_TIME/UPSERT/FINAL rồi cộng.** Đếm lại cùng một kết quả cửa sổ.
11. **Cộng tổng mọi sliding window rồi so với tổng input.** Quên overlap hợp lệ.
12. **Cho rằng session gap đúng ngưỡng luôn được merge.** Ngữ nghĩa `<`/`<=` tùy policy.
13. **Bỏ qua DST/timezone và precision.** Sự kiện lệch ngày hoặc cửa sổ.
14. **Gộp dữ liệu đa currency bằng cùng một `sum`.** Đúng timestamp nhưng sai đơn vị tiền.
15. **Không test checkpoint, replay và sink idempotency.** Kết quả trong RAM đúng nhưng kết quả công bố trùng hoặc thiếu.
16. **Chỉ so số dòng mà không so khóa, tổng và revision.** Hai kết quả sai có thể cùng count.
17. **Đẩy watermark thủ công khi state lớn để giảm RAM.** Làm sự kiện hợp lệ thành rất muộn.
18. **Không lưu vết very-late đủ để đối soát/backfill.** Sai số lịch sử bị che giấu.

## 19. Bài tập vận dụng

**Bài 1 — Biên tumbling.** Với cửa sổ năm phút `[10:00,10:05)`, phân loại các event 09:59:59.999, 10:00:00, 10:04:59.999 và 10:05:00. Giải thích vì sao dùng khoảng nửa mở.

**Bài 2 — Timestamp trước epoch.** Với cửa sổ năm phút theo epoch UTC, `eventTime = 1969-12-31T23:59:59.999Z` nằm trong cửa sổ nào? Vì sao dùng phép chia số nguyên thông thường có thể sai?

**Bài 3 — Sliding window.** Size 10 phút, slide 5 phút. Liệt kê các cửa sổ chứa event đúng 10:05 và 10:10. Có được cộng tổng của các cửa sổ rồi so với tổng input không?

**Bài 4 — Session gap.** Một user có event 10:00 và 10:16. Sau đó nhận event 10:08. Nếu gap 10 phút với quy tắc `< gap`, hai session có cần merge không? Nếu event giữa đến sau khi một session đã final, cần thêm chính sách nào?

**Bài 5 — Watermark ở đúng ngưỡng.** Với W0 end 10:05, allowed lateness 2 phút theo mô hình bài, lần lượt đưa watermark đến 10:04:59.999, 10:05:00, 10:06:59.999 và 10:07:00. Nêu trạng thái và khả năng nhận late event ở từng mốc.

**Bài 6 — Sai thứ tự.** Các event 10:01/100, 10:04/200 và 10:03/50 đến theo thứ tự 10:04, 10:01, 10:03 trước khi watermark tiến qua 10:05. Hãy tính tổng cuối và viết kiểm thử với ít nhất hai hoán vị đầu vào.

**Bài 7 — Very late.** W0 đã final tại watermark 10:07. Một event có event time 10:02 được ingest lúc 11:00. Nêu ba cách xử lý và cách đối soát nếu báo cáo tài chính yêu cầu tính lại lịch sử.

**Bài 8 — Upsert.** Một cửa sổ đã công bố `count=2,sum=300`. Late event làm kết quả thành `count=3,sum=350`. Thiết kế schema/khóa result và hành vi sink để tổng chỉ được tính là 350, không phải 650.

**Bài 9 — Recovery.** Kill job sau khi đã phát UPSERT nhưng trước checkpoint. Sau khôi phục event được replay. Hãy xác định cần lưu state, source position và thông tin sink/idempotency nào để kết quả final đúng một lần theo hiệu lực.

**Bài 10 — Partition chậm.** Partition A watermark 10:15, B watermark 10:03. Nếu min watermark được dùng, W0 end 10:05 đã chốt chưa? Khi nào có thể đánh dấu B idle, và cần test gì khi B quay lại?

**Bài 11 — Timezone.** Một bảng báo cáo “doanh thu theo ngày địa phương” chạy ở múi giờ có DST. Vì sao không thể luôn dùng cửa sổ 86.400 giây cho mỗi ngày? Thiết kế hai ca kiểm thử ở ngày chuyển DST.

**Bài 12 — Độ chính xác timestamp.** Một nguồn phát giây, nguồn khác phát nano-giây. Nêu canonical representation và các test tránh đưa event đúng biên sang cửa sổ khác do truncate/round.

**Bài 13 — Test tính chất.** Viết generator timestamp quanh ranh giới tumbling, kiểm tra `start <= t < end` và `start(t+size)=start(t)+size`. Thêm trường hợp thời gian âm trước epoch.

**Bài 14 — Sai đơn vị số học.** Trong cùng cửa sổ có `100 USD` và `200 VND`. Vì sao `SUM(amount)=300` là sai về nghiệp vụ dù window được gán đúng? Đề xuất khóa nhóm và quy tắc xử lý.

**Bài 15 — Window và join.** Một order ở 10:00 có payment ở 10:05 và 10:05:00.001, điều kiện join bao gồm mốc +5 phút. Nêu cặp nào hợp lệ và watermark của phía nào quyết định dọn order đang chờ.

### Gợi ý bài 5

```text
W0 = [10:00, 10:05), allowed lateness 2 phút

watermark 10:04:59.999 -> chưa ON_TIME, còn nhận W0
watermark 10:05:00.000 -> ON_TIME, vẫn nhận W0 và UPSERT
watermark 10:06:59.999 -> chưa FINAL, vẫn nhận late
watermark 10:07:00.000 -> FINAL, dọn state, sự kiện W0 mới là TOO_LATE
```

## 20. Ghi nhớ

**Kiểm thử cửa sổ không chỉ là thử một phép `groupBy`.** Cần kiểm tra ranh giới `[start,end)`, độ phân giải timestamp, múi giờ, hoán vị thứ tự đến, lịch watermark, ngưỡng allowed lateness và hành vi sau khi dữ liệu đã final. Với sliding window, một event có thể thuộc nhiều cửa sổ một cách hợp lệ; với session, event muộn có thể làm thay đổi ranh giới; với join/CEP, việc dọn state và thứ tự sự kiện ảnh hưởng trực tiếp đến kết quả.

Trong **DATA_PROCESSING**, hãy viết hợp đồng thời gian trước, dùng `Instant`/`Duration` và phép tổng hợp chính xác, xây test có **watermark điều khiển được**, so kết quả final theo khóa và version, gây crash/replay để kiểm tra idempotency, và đo luồng dữ liệu đến rất muộn riêng. Đừng giảm bộ nhớ bằng cách chốt cửa sổ sớm ngoài hợp đồng; thay vào đó dùng state backend, backpressure, retention và quy trình backfill/đối soát. Một pipeline xử lý thời gian đáng tin cậy phải **giữ đúng biên, đúng dữ liệu được chấp nhận và đúng kết quả cuối**, dù sự kiện đến sai thứ tự hoặc xuất hiện rất lâu sau thời điểm nghiệp vụ.
