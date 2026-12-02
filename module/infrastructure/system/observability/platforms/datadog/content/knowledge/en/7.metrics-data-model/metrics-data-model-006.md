# Đơn vị, metadata và ý nghĩa của metric

Một biểu đồ có tên “độ trễ” và giá trị 250 vẫn chưa đủ để hành động. Bạn cần biết đó là 250 mili giây hay giây, một yêu cầu hay trung bình nhiều yêu cầu, đo từ phía ứng dụng hay phía client, và có bao gồm thời gian thử lại hay không.

Đơn vị và metadata giúp mô tả metric, còn hợp đồng đo lường giải thích ý nghĩa của số liệu. Ba yếu tố phải nhất quán với nguồn phát và truy vấn. Nếu chúng lệch nhau, một dashboard có thể hiển thị đẹp nhưng ngưỡng cảnh báo hoặc kết luận vận hành lại sai nhiều lần.

## 1. Đọc metric bằng một câu đầy đủ

Thay vì nói:

```text
Metric có giá trị 250.
```

hãy mô tả:

```text
Thời gian xử lý phía server của các yêu cầu đăng ký hoàn tất,
được ghi bằng mili giây, trong production, theo phạm vi truy vấn đã chọn.
```

Sau đó bổ sung phép tổng hợp: trung bình, lớn nhất, percentile hoặc một phép tính khác.

Một câu đầy đủ cần trả lời:

| Thành phần | Câu hỏi |
|---|---|
| Đại lượng | Đang đo gì? |
| Đơn vị | Con số dùng thang nào? |
| Đối tượng | Yêu cầu, host, hàng đợi hay dịch vụ nào? |
| Thời điểm hoặc khoảng | Đo lúc nào và bao quát bao lâu? |
| Phạm vi | Môi trường, phiên bản, nguồn nào? |
| Phép tổng hợp | Nhiều mẫu được kết hợp thế nào? |
| Giới hạn | Những gì không nằm trong phép đo? |

Tên metric chỉ là một đầu mối, không thay toàn bộ mô tả này.

## 2. Metadata trong Datadog

Metadata có thể gồm mô tả, type, đơn vị chính, đơn vị mẫu số, tên ngắn, integration liên quan và khoảng StatsD khi áp dụng. API metadata phân biệt unit với per_unit, chẳng hạn byte và second cho byte mỗi giây. [Get Metric Metadata](https://docs.datadoghq.com/api/latest/metrics/get-metric-metadata/)

| Trường | Vai trò |
|---|---|
| description | Mô tả đại lượng và ngữ cảnh cần thiết |
| type | Cách metric được biểu diễn, như gauge hoặc rate |
| unit | Đơn vị chính của giá trị |
| per_unit | Đơn vị mẫu số khi có |
| short_name | Tên đọc ngắn gọn |
| integration | Nguồn integration khi có thông tin tương ứng |
| statsd_interval | Khoảng flush StatsD khi áp dụng |

Không phải mọi trường đều có giá trị cho mọi metric. Một mô tả thiếu không chứng minh số liệu sai, nhưng làm người dùng phải tìm thêm bằng chứng về ý nghĩa.

### 2.1. Metadata khác tag

- Metadata mô tả loại đại lượng của metric.
- Tags phân loại nguồn hoặc phạm vi của các chuỗi dữ liệu.
- Timestamp xác định thời gian của điểm đo.
- Giá trị là con số được phát và xử lý.

Thêm tag unit:ms không tự chuyển một giá trị từ giây sang mili giây. Tương tự, env:production không giải thích metric đang đo count hay rate.

### 2.2. Metadata không thay instrumentation

Một description ghi “thời gian từ đầu đến cuối” không làm mã nguồn tự bắt đầu đo sớm hơn. Nếu ứng dụng chỉ đo thời gian một truy vấn, metadata phải mô tả đúng phạm vi đó.

Cần đối chiếu với nơi và cách phép đo được tạo.

## 3. Giá trị gốc, đơn vị gốc và đơn vị hiển thị

Giả sử nguồn gửi:

```text
Giá trị: 0,25
Đơn vị gốc: giây
```

Một giao diện có thể trình bày:

```text
250 ms
```

Hai cách mô tả cùng một đại lượng.

Datadog dùng metadata đơn vị để định dạng giá trị theo thang dễ đọc trên graph hoặc widget. Nếu không có unit, giao diện có thể dùng ký hiệu độ lớn chung. [Metrics Units](https://docs.datadoghq.com/metrics/units/)

### 3.1. Định dạng không phải sửa nguồn

Nếu giá trị gốc 0,25 thực sự là giây, nhưng bạn khai báo unit là millisecond, bạn đang mô tả 0,25 mili giây thay vì 250 mili giây.

Đổi nhãn đơn vị không chứng minh dữ liệu đã được nhân 1000 ở nguồn.

Cần tách rõ:

1. Giá trị được phát theo đơn vị nào?
2. Metadata khai báo đơn vị nào?
3. Query có phép nhân hoặc chia nào không?
4. Widget đang tự đổi thang hoặc dùng unit override nào?

### 3.2. Chuyển đổi có thể xảy ra hai lần

Ví dụ:

- Ứng dụng đã đổi giây thành mili giây.
- Query lại nhân 1000.
- Widget vẫn ghi mili giây.

Kết quả lớn hơn thực tế 1000 lần.

Trường hợp ngược lại cũng có thể xảy ra khi collector và query cùng chia. Hãy lần theo các bước chuyển đổi thay vì sửa nhãn đến khi con số trông hợp lý.

## 4. Những nhóm đơn vị dễ nhầm

### 4.1. Giây, mili giây, micro giây

```text
1 giây = 1000 mili giây
1 mili giây = 1000 micro giây
```

Ví dụ:

| Giá trị | Tương đương |
|---:|---:|
| 0,2 giây | 200 mili giây |
| 2 mili giây | 2000 micro giây |
| 500 micro giây | 0,5 mili giây |

Sai thang thời gian có thể làm một ngưỡng 300 ms bị hiểu thành 300 giây hoặc 0,3 ms.

Không chọn thang dựa trên số chữ số đẹp. Chọn đơn vị gốc nhất quán rồi để cách trình bày phục vụ người đọc.

### 4.2. Byte và bit

```text
1 byte = 8 bit
```

Một nguồn mạng có thể dùng bit/giây trong khi nguồn khác dùng byte/giây. Trước khi so sánh hai biểu đồ, chuẩn hóa về cùng đại lượng và đơn vị.

Khác biệt gấp 8 là đầu mối về đơn vị, không phải bằng chứng chắc chắn một nguồn đo sai.

### 4.3. Thang thập phân và thang nhị phân

```text
1 MB = 1.000.000 byte
1 MiB = 1.048.576 byte
```

Ví dụ, 100 MiB tương ứng 104.857.600 byte, cũng là 104,8576 MB theo thang thập phân.

Khi đối chiếu công cụ hệ điều hành và dashboard, xem đơn vị thực của cả hai. Đừng dùng riêng chữ “mega” để kết luận phải trùng tuyệt đối.

Các ví dụ trên là quan hệ đơn vị, không phải cam kết mọi widget dùng cùng cách chọn tiền tố hiển thị.

### 4.4. Fraction và percent

```text
0,025 dưới dạng fraction = 2,5%
```

Đây là một tỷ lệ, khác với số đếm 0,025 hoặc một rate.

Nếu query đang trả fraction chưa biến đổi, một ngưỡng 0,02 tương ứng 2%. Nếu query đã nhân 100, ngưỡng cần được hiểu theo thang mới.

Hãy kiểm tra phép tính và cách nhập ngưỡng của monitor, không suy ra chỉ từ nhãn phần trăm trên một widget.

## 5. Unit và type là hai chiều độc lập

| Đại lượng | Type có thể phù hợp về ý nghĩa | Đơn vị |
|---|---|---|
| Số việc đang chờ | Gauge | Job hoặc item |
| Số việc hoàn tất trong khoảng | Count | Job |
| Tốc độ hoàn tất | Rate hoặc giá trị rate đã được collector xử lý | Job/giây |
| Một trạng thái nhiệt độ | Gauge | Đơn vị nhiệt độ |
| Phân bố thời gian xử lý | Distribution hoặc loại đo phù hợp | Giây hoặc mili giây |

Đặt unit là request không làm một gauge trở thành count. Đặt per_unit là second không tự tính delta của bộ đếm tích lũy.

Cách gửi và type quyết định một phần hành vi tổng hợp. Các modifier như as_count hoặc as_rate có ý nghĩa theo type và metadata tương ứng. [Metric Type Modifiers](https://docs.datadoghq.com/metrics/custom_metrics/type_modifiers/)

### Một con số cùng đơn vị vẫn có thể khác ý nghĩa

“Số yêu cầu” có thể là:

- Yêu cầu đang xử lý.
- Yêu cầu mới nhận trong khoảng.
- Tổng yêu cầu từ lúc khởi động.
- Số yêu cầu đã hoàn tất.

Cùng đơn vị request không làm bốn đại lượng này tương đương.

## 6. Mô tả metric cần đủ ngữ nghĩa

Một description chỉ có “request latency” thường thiếu những điều người điều tra cần.

Mô tả tốt hơn nên làm rõ:

- Bắt đầu và kết thúc phép đo ở đâu.
- Có bao gồm thời gian chờ hàng đợi không.
- Có bao gồm retry không.
- Có ghi cả yêu cầu lỗi không.
- Phía nào đo: client, proxy hay ứng dụng.
- Đơn vị gốc.
- Những tag quan trọng và phạm vi áp dụng.
- Hành vi khi không có hoạt động.

Ví dụ mô tả do bài học đề xuất:

```text
Thời gian xử lý phía server từ khi handler nhận yêu cầu đăng ký
đến khi trả kết quả, bao gồm thời gian chờ phụ thuộc đồng bộ.
Ghi cả yêu cầu thành công và lỗi theo đơn vị giây.
Không bao gồm thời gian mạng từ trình duyệt đến server.
```

Mô tả này giúp tránh so sánh trực tiếp với một phép đo phía trình duyệt rồi kết luận hai nguồn sai.

### 6.1. Tên ngắn phải giữ ý nghĩa

Một short_name dễ đọc có ích, nhưng không nên làm mất đơn vị hoặc phạm vi cần thiết. “Latency” trên nhiều widget khác nhau dễ gây nhầm nếu một widget đo API còn widget khác đo truy vấn.

Tiêu đề dashboard nên bổ sung phạm vi, chẳng hạn dịch vụ, percentile và đơn vị trình bày.

## 7. Tìm và đọc metadata trong giao diện

Metrics Catalog cho phép tìm metrics, xem metadata, tags, nguồn và những tài nguyên có sử dụng metric theo khả năng của môi trường. Đây là điểm bắt đầu phù hợp để đối chiếu một metric chưa rõ nghĩa. [Metrics Catalog](https://docs.datadoghq.com/metrics/summary/)

Quy trình đề xuất:

1. Tìm đúng tên metric.
2. Xem type, mô tả và unit.
3. Xem các tag thực tế.
4. Xác định nguồn integration hoặc mã phát khi có.
5. Mở một query tối thiểu.
6. Kiểm tra số liệu, đơn vị và phạm vi.
7. Xem các dashboard hoặc monitor phụ thuộc trước khi sửa metadata.

Đối với metric integration, tài liệu Data Collected có thể nêu đơn vị qua phần “Shown as”. Hãy dùng thông tin đó làm đầu mối rồi đối chiếu với dữ liệu thực.

### 7.1. Một mẫu metadata để đọc hiểu

Ví dụ giả định cho một gauge thực hành đo thời lượng một phép kiểm tra bằng giây:

```json
{
  "description": "Thời lượng của phép kiểm tra thực hành gần nhất, đơn vị giây.",
  "short_name": "lab probe duration",
  "type": "gauge",
  "unit": "second"
}
```

Đây là đối tượng minh họa, không phải yêu cầu chỉnh một metric production. Mô tả “gần nhất” phù hợp gauge; nó không khẳng định đã lưu toàn bộ phân bố các yêu cầu.

## 8. Phạm vi query cũng làm thay đổi ý nghĩa

Ngay cả khi metadata đúng, một query vẫn có thể trả lời câu hỏi khác.

### 8.1. Tổng hợp theo nguồn

Trung bình CPU của nhiều host không phải CPU của một host cụ thể. Nếu các host có năng lực khác nhau, cần cân nhắc câu hỏi khi chọn cách gộp.

### 8.2. Tổng hợp theo thời gian

Một giá trị trung bình trong một giờ có thể che một đỉnh ngắn. Đơn vị vẫn là phần trăm hoặc giây, nhưng ý nghĩa đã trở thành giá trị tổng hợp trên khoảng.

### 8.3. Percentile

Một unit giây không biến trung bình thành p95. Muốn nói về percentile, cần có loại dữ liệu và phép tính phù hợp.

Không lấy trung bình p95 của nhiều nhóm rồi coi là p95 của toàn bộ yêu cầu. Đây là vấn đề thống kê, không thể sửa bằng nhãn unit.

### 8.4. Thiếu dữ liệu

N/A, một khoảng trống và giá trị 0 không cùng ý nghĩa. Metadata không tự giải thích vì sao một nguồn không có mẫu mới; cần biết hành vi của nguồn và query.

## 9. Tình huống: hai replica phát hai đơn vị

Giả sử cùng metric learning.registration.duration được phát như sau:

| Replica | Giá trị | Ý nghĩa nguồn |
|---|---:|---|
| A | 0,24 | Giây |
| B | 240 | Mili giây |

Hai giá trị mô tả cùng thời lượng nhưng không cùng thang số.

Nếu metadata chung khai báo second, dữ liệu B sẽ bị đọc như 240 giây. Nếu đổi sang millisecond, dữ liệu A lại bị đọc như 0,24 ms.

Một metadata của cùng tên metric không giải quyết được hai hợp đồng nguồn mâu thuẫn.

### Cách xử lý đề xuất

1. Xác nhận đơn vị thật tại từng nguồn.
2. Chọn một đơn vị gốc thống nhất.
3. Sửa cách phát hoặc collector theo nguồn sự thật.
4. Ghi mốc bắt đầu dùng hợp đồng mới.
5. Xem có cần tên metric mới để giữ rõ lịch sử không.
6. Cập nhật query và monitor liên quan.
7. Phát mẫu biết trước và kiểm chứng cả hai replica.

Không chỉ chia toàn bộ query cho 1000, vì nguồn A vốn đã đúng theo giây.

## 10. Thay đổi metadata là một thay đổi dùng chung

Datadog cho phép chỉnh metadata bằng giao diện hoặc API phù hợp quyền. API chỉnh metadata có các trường như description, unit, per_unit và type. [Edit Metric Metadata](https://docs.datadoghq.com/api/latest/metrics/edit-metric-metadata/)

Cần phân biệt hai trường hợp:

### 10.1. Dữ liệu đúng, mô tả sai

Ví dụ nguồn luôn phát byte nhưng metadata chưa khai báo unit. Có thể cần bổ sung metadata sau khi xác nhận hợp đồng.

Vẫn nên xem những biểu đồ đang dùng unit override hoặc công thức riêng để tránh chuyển đổi hai lần.

### 10.2. Dữ liệu sai hoặc không nhất quán

Nếu nguồn dùng sai thang hoặc hai nguồn khác đơn vị, phải xử lý nguồn và kế hoạch dữ liệu. Chỉnh mô tả không sửa được các số đã gửi.

Nếu thay type, tác động còn liên quan cách query và monitor đánh giá. Không coi đó là một chỉnh sửa văn bản đơn thuần.

### 10.3. Khoảng gửi không phải tùy chọn thẩm mỹ

Metadata về interval có thể liên quan cách hiểu dữ liệu rate theo cơ chế gửi. Không thay một khoảng chỉ để biểu đồ có hình dạng mong muốn.

Xác nhận khoảng thực từ nguồn hoặc collector và kiểm tra hành vi sau thay đổi.

## 11. Dùng kiểm chứng thứ nguyên

Kiểm chứng thứ nguyên là xem phép toán có tạo ra đơn vị đúng với câu hỏi không.

| Phép tính | Đơn vị kết quả |
|---|---|
| Số lỗi / tổng yêu cầu cùng phạm vi | Tỷ lệ không có đơn vị vật lý |
| Byte / giây | Lưu lượng dữ liệu |
| Tổng thời gian xử lý / số yêu cầu | Thời gian mỗi yêu cầu |
| Công việc / giây | Tốc độ xử lý |
| Công việc đang chờ / tốc độ xử lý ổn định | Thời gian ước tính, với các giả định cần nêu |

Ví dụ cuối không tự là dự báo chính xác: tốc độ có thể thay đổi, công việc mới tiếp tục đến và kích thước công việc khác nhau. Đơn vị đúng là điều kiện cần, chưa đủ để mô hình đúng.

### Những phép tính có vẻ hợp lệ nhưng sai mục tiêu

- Cộng hai metric cùng đơn vị giây nhưng đo hai tập yêu cầu khác nhau rồi gọi là độ trễ end-to-end.
- Chia lỗi production cho tổng request mọi môi trường.
- Cộng backlog được ba collector đo từ cùng một hàng đợi.
- Chia một giá trị đã là request/giây cho khoảng thời gian thêm lần nữa.

Hãy kiểm tra cả thứ nguyên và phạm vi nguồn.

## 12. Một hợp đồng metric có thể bàn giao

Mẫu đề xuất:

```text
Tên metric:
Đại lượng nghiệp vụ hoặc kỹ thuật:
Nguồn và vị trí phép đo:
Đơn vị gốc:
Type và đường gửi:
Khoảng gửi:
Điểm bắt đầu / kết thúc phép đo:
Đối tượng được bao gồm / loại trừ:
Tags và phạm vi:
Hành vi khi không có hoạt động:
Hành vi khi mất nguồn:
Phép tổng hợp có ý nghĩa:
Metadata và người quản lý:
Dashboard / monitor liên quan:
```

Một hợp đồng đầy đủ không cần dài, nhưng phải giúp người mới giải thích được một giá trị mà không đoán.

Có thể đặt tài liệu này gần nguồn phát hoặc nguồn cấu hình để cập nhật cùng thay đổi. Metadata trong Datadog nên nhất quán với hợp đồng đó.

## 13. Bài tập kiểm tra một metric

### Bước 1: Chọn metric được giao

Ưu tiên metric có nguồn và giá trị thử có thể xác định. Không thay metadata của metric production chỉ để làm bài.

### Bước 2: Ghi metadata hiện tại

Ghi description, type, unit và per_unit khi có, cùng nguồn liên quan.

### Bước 3: Đối chiếu nguồn

Tìm nơi metric được phát hoặc mô tả chính thức của integration. Xác định snapshot, delta, cumulative hay mẫu phân bố.

### Bước 4: Tính một ví dụ biết trước

Ví dụ, một thao tác thử mất 0,2 giây. Ghi giá trị nguồn mong đợi và cách hiển thị có thể tương ứng.

Nếu không kiểm soát được thời lượng chính xác, dùng dữ liệu thử được cung cấp thay vì giả định từ cảm giác của người thao tác.

### Bước 5: Kiểm tra query

Ghi bộ lọc, tổng hợp, công thức và unit override. Xác định có chuyển đổi hai lần hoặc trộn nguồn không.

### Bước 6: Đề xuất bản sửa

Phân loại sửa ở metadata, nguồn phát, collector hay query. Nêu tác động đến lịch sử và tài nguyên phụ thuộc.

### Bước 7: Kiểm chứng trong phạm vi được giao

Sau thay đổi, kiểm tra mẫu mới và ghi bằng chứng. Không báo đã sửa nguồn nếu chỉ đổi nhãn ở một widget.

## 14. Tự kiểm tra kiến thức

1. Giá trị 250 cần những thông tin nào để có thể diễn giải?
2. Unit, type và tag có ba trách nhiệm nào khác nhau?
3. 0,25 giây có thể hiển thị thành 250 ms như thế nào?
4. Vì sao đổi unit không tự sửa một nguồn phát sai thang?
5. Byte và bit khác nhau theo hệ số nào?
6. Fraction 0,025 tương ứng bao nhiêu phần trăm?
7. Vì sao hai replica phát khác đơn vị không thể được sửa chỉ bằng một metadata chung?
8. Một description tốt cần mô tả điểm bắt đầu và kết thúc phép đo ra sao?
9. Vì sao query có đơn vị đúng vẫn có thể sai về phạm vi?
10. Những gì cần xem trước khi chỉnh metadata của một metric được nhiều monitor sử dụng?

Metric có ý nghĩa khi giá trị, đơn vị, nguồn và phép tổng hợp cùng mô tả một đại lượng nhất quán. Metadata giúp truyền đạt hợp đồng đó; kiểm chứng nguồn và query giúp bảo đảm hợp đồng thực sự được thực hiện.