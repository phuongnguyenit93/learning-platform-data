# Chuẩn hóa timestamp bằng Date Remapper

Một log có thể chứa nhiều thời điểm: lúc sự kiện xảy ra trong ứng dụng, lúc runtime ghi ra nguồn, lúc cloud tiếp nhận và lúc forwarder gửi đi. Datadog cần một thời gian chuẩn để đặt bản ghi vào cửa sổ truy vấn và liên hệ với metrics, traces hoặc deployment.

Date Remapper gán thời gian chính thức của log từ thuộc tính nguồn được chọn theo khả năng định dạng hỗ trợ. Nó không tự quyết định thời điểm nào có ý nghĩa nhất đối với hệ thống, cũng không thay cho việc parse một chuỗi ngày tùy ý.

Bài học hướng dẫn chọn nguồn thời gian, chuẩn hóa định dạng, đặt Date Remapper đúng vị trí và kiểm chứng bằng dữ liệu tổng hợp.

## 1. Ba mốc thời gian cần phân biệt

| Mốc | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Event time | Thời điểm sự kiện xảy ra tại nguồn | Request kết thúc trong ứng dụng |
| Thời điểm trung gian | Lúc collector/cloud/forwarder đọc hoặc xử lý | Log được đưa vào một batch |
| Ingestion/availability time | Lúc nền tảng tiếp nhận hoặc dữ liệu có thể truy vấn | Người vận hành bắt đầu tìm thấy bản ghi |

Các mốc có thể cách nhau do buffer, retry hoặc backlog. Một log xuất hiện lúc 10:05 có thể mô tả sự kiện lúc 10:00.

Nếu dùng giờ forwarder thay cho event time, log có thể trông cùng thời điểm với một sự cố khác dù sự kiện thực đã xảy ra trước đó. Nếu đồng hồ ứng dụng sai, event time cũng có thể dẫn tới liên hệ sai.

### 1.1. Chọn thời gian theo câu hỏi

Với log request, event time thường là mốc xảy ra sự kiện mà log mô tả. Với bản ghi tổng hợp theo khoảng, phải xác định mốc đầu/cuối hoặc quy ước tương ứng của nguồn.

Không chọn trường `scheduled_at` của một công việc tương lai làm thời gian log chỉ vì nó trông giống timestamp. Trường đó có thể mô tả kế hoạch, không phải thời điểm sự kiện hiện tại xảy ra.

### 1.2. Thời gian chính thức và thuộc tính nguồn khác vai trò

Một thuộc tính `app.event_time` có thể tồn tại trong log nhưng chưa được dùng làm thời gian chính thức. Người dùng vẫn có thể thấy log trong cửa sổ theo mốc khác nếu remapping chưa đúng.

Date Remapper thay cách bản ghi được đặt trên trục thời gian theo cấu hình. Nó không chỉ đổi tên một field hiển thị.

## 2. Parse trước, remap sau khi cần

```mermaid
flowchart LR
    S[Chuỗi thời gian hoặc trường nguồn] --> P[Parser/chuẩn hóa định dạng nếu cần]
    P --> A[Thuộc tính thời gian hợp lệ]
    A --> R[Date Remapper]
    R --> T[Thời gian chính thức của log]
    T --> Q[Cửa sổ truy vấn và tương quan]
```

Có hai trường hợp:

| Trường hợp | Cách xử lý |
| --- | --- |
| Nguồn đã có định dạng Date Remapper nhận được | Chọn đúng thuộc tính nguồn và kiểm chứng |
| Nguồn là chuỗi tùy chỉnh trong message | Parse theo format/múi giờ, rồi remap thuộc tính kết quả |

Không đặt một chuỗi bất kỳ vào Date Remapper rồi kỳ vọng processor đoán đúng format, locale và timezone.

## 3. Ví dụ ISO 8601 có múi giờ rõ ràng

Nguồn tổng hợp:

```json
{
  "service": "learning-checkout-api",
  "env": "lab",
  "app": {
    "event_time": "2026-11-29T10:00:00.123+07:00"
  },
  "event_name": "date_remap_test",
  "message": "Synthetic checkout completed"
}
```

Nếu JSON đã được parse thành thuộc tính tương ứng, Date Remapper có thể dùng `app.event_time` theo cấu hình hỗ trợ.

Hai chuỗi dưới đây biểu diễn cùng một thời điểm:

```text
2026-11-29T10:00:00.123+07:00
2026-11-29T03:00:00.123Z
```

`Z` biểu diễn UTC. Offset `+07:00` cho biết giờ nguồn đi trước UTC bảy giờ ở mốc này.

### 3.1. Không cộng bảy giờ thêm lần nữa

Nếu chuỗi đã có offset đúng, parser có đủ thông tin để quy về thời điểm. Cộng offset thủ công trước khi remap có thể làm lệch thêm bảy giờ.

Múi giờ hiển thị trong giao diện là một lớp khác. Cùng một thời điểm có thể hiện 03:00 ở UTC hoặc 10:00 ở UTC+07 mà không có thay đổi dữ liệu.

### 3.2. Dữ liệu ví dụ không phải timestamp để gửi mãi

Các ngày trong bài minh họa phép chuyển đổi. Khi thực hành, tạo dữ liệu mới ở khoảng thời gian được đường tiếp nhận cho phép và ghi thời điểm kỳ vọng.

Không dùng một fixture cũ rồi kết luận cấu hình lỗi chỉ vì không thấy trong “15 phút gần nhất”.

## 4. Cấu hình Date Remapper

Trong pipeline phù hợp, chọn thuộc tính chứa thời gian nguồn hợp lệ. Một mô tả processor theo hình dạng cấu hình được hỗ trợ có thể là:

```json
{
  "type": "date-remapper",
  "name": "Use application event time",
  "is_enabled": true,
  "sources": ["app.event_time"]
}
```

Đây là một processor minh họa, không phải toàn bộ request tạo pipeline. Pipeline còn cần phạm vi filter và vị trí đúng trong chuỗi xử lý.

### 4.1. Source là tên thuộc tính

`app.event_time` chỉ thuộc tính đã tồn tại trong log ở thời điểm processor chạy. Không dùng nguyên cú pháp tìm kiếm `@app.event_time:...` làm tên nguồn.

Nếu trường vẫn nằm trong một chuỗi JSON bên trong message, cần xử lý lớp parse tương ứng trước.

### 4.2. Chọn nhiều nguồn cần có quy tắc

Một hệ thống có thể có event timestamp ở nhiều field. Cần biết thứ tự và hành vi khi nguồn thiếu hoặc không hợp lệ theo processor thực tế.

Không giả định field đầu sai sẽ luôn tự động được bỏ để thử field tiếp theo theo ý muốn. Khi các schema khác nhau, tách phạm vi pipeline hoặc chuẩn hóa một field nguồn rõ ràng có thể dễ kiểm chứng hơn.

### 4.3. Tránh nhiều remapper cùng nhận trách nhiệm

Date Remapper có quy tắc ưu tiên trong thứ tự pipeline; không nên coi việc thêm một remapper phía sau là cách chắc chắn ghi đè thời gian đã được một remapper trước xử lý.

Thiết kế một nguồn thời gian chuẩn cho mỗi schema, đặt processor đúng nơi và kiểm tra toàn chuỗi pipeline. Các integration có sẵn có thể đã xử lý thời gian, nên cần xem tương tác trước khi thêm bước mới.

## 5. Chuỗi local không có offset cần hợp đồng timezone

Giả sử message:

```text
2026-11-29 10:00:00.123 INFO Synthetic checkout completed
```

Chuỗi không tự cho biết đó là UTC hay giờ địa phương. Nếu nguồn được định nghĩa dùng `Asia/Ho_Chi_Minh`, parser cần có ngữ cảnh đó.

Một quy tắc Grok minh họa theo khả năng date matcher tương ứng:

```text
checkout_line %{date("yyyy-MM-dd HH:mm:ss.SSS","Asia/Ho_Chi_Minh"):app.event_time} %{word:app.level} %{data:app.message}
```

Quy tắc có tên `checkout_line`, parse thời gian theo format được chỉ định và tạo thuộc tính thời gian cho bước remap. Cú pháp và kết quả cần được kiểm chứng trong parser thực tế đang dùng.

Sau đó Date Remapper lấy `app.event_time` làm nguồn thời gian chính thức.

### 5.1. Đừng dùng timezone của người đang mở giao diện

Timezone parser phải phản ánh nguồn, không phải vị trí người vận hành. Hai người mở Datadog ở hai múi giờ không nên làm cùng một log được diễn giải thành hai thời điểm khác nhau.

Với nguồn nhiều region hoặc có daylight saving theo khu vực, cần format chứa offset hoặc quy tắc timezone chính xác. Một offset cố định không luôn tương đương timezone theo khu vực ở mọi ngày.

### 5.2. Ưu tiên nguồn tự phát thời gian không mơ hồ

Nếu có thể sửa ứng dụng, một định dạng có timezone/offset rõ thường dễ duy trì hơn chuỗi local cần suy từ cấu hình ngoài.

Không dùng parser để đoán timezone từ tên host hoặc nội dung không được quản lý nếu có nguồn chuẩn tốt hơn.

## 6. Epoch seconds và milliseconds

Unix epoch biểu diễn thời gian kể từ mốc chuẩn, nhưng đơn vị phải rõ. Hai giá trị có thể biểu diễn cùng thời điểm:

```text
Epoch seconds:      1795921200.123
Epoch milliseconds: 1795921200123
```

Trong ví dụ, chúng tương ứng mốc UTC `2026-11-29T03:00:00.123Z` nếu được diễn giải đúng đơn vị.

Date Remapper và các parser có các dạng epoch được hỗ trợ cụ thể; không mặc định một số nguyên bất kỳ sẽ được tự đoán là giây, mili giây hay micro giây.

### 6.1. Chuẩn hóa trước khi remap

Nếu nguồn phát epoch seconds nhưng đường remap cần dạng khác, dùng parser/biến đổi được hỗ trợ để chuyển đúng đơn vị, rồi kiểm chứng bằng một thời điểm biết trước.

Công thức đơn vị cơ bản:

```text
milliseconds = seconds × 1000
```

Không áp dụng phép nhân này cho một giá trị đã là milliseconds. Chuyển sai sẽ làm thời điểm đi rất xa trong quá khứ hoặc tương lai và có thể vượt giới hạn tiếp nhận.

### 6.2. Số lớn và độ chính xác

Các ngôn ngữ, serializer và trường số có thể có giới hạn độ chính xác. Khi truyền timestamp có độ phân giải cao, cần giữ biểu diễn đúng theo schema và kiểu hỗ trợ.

Độ chính xác hiển thị hoặc parse có thể thấp hơn nguồn. Không suy thứ tự ở mức micro/nano giây chỉ từ một giao diện đang hiển thị ít chữ số hơn.

## 7. Những lỗi format thường gặp

### Tháng và phút

Trong nhiều mẫu date parser, `MM` biểu diễn tháng còn `mm` biểu diễn phút. Đổi hoa/thường có thể tạo kết quả sai hoặc parse thất bại.

### Giờ 12 và 24

Mẫu giờ 12 cần ngữ cảnh AM/PM phù hợp; mẫu 24 giờ có nghĩa khác. Không lấy một format từ nguồn khác rồi chỉ thay dấu phân cách.

### Ngày, năm và tuần

Các ký hiệu như ngày trong tháng, ngày trong năm, năm lịch hoặc năm theo tuần có thể khác. Sai format có thể chỉ lộ ra ở ranh giới tháng/năm.

### Phần thập phân của giây

Nguồn có số chữ số khác với pattern có thể cần một khả năng parser tương ứng. Kiểm tra dữ liệu thực tế, không chỉ một dòng ví dụ có đúng ba chữ số.

### Thiếu năm hoặc timezone

Một số format legacy/syslog có thể thiếu năm hoặc timezone. Nếu parser phải suy từ bối cảnh, cần hiểu quy tắc và kiểm tra ranh giới năm hoặc dữ liệu đến muộn.

Tên ký hiệu cụ thể cần theo date matcher đang sử dụng. Kiến thức từ một thư viện date không bảo đảm áp dụng nguyên vẹn cho parser khác.

## 8. Thứ tự pipeline và phạm vi chọn

Một thứ tự có chủ đích:

```text
Filter nguồn/schema có sẵn
  → parse thời gian
  → chuẩn hóa đơn vị/định dạng nếu cần
  → Date Remapper
  → các bước phụ thuộc vào dữ liệu đã chuẩn hóa
```

### 8.1. Filter phải dựa trên dữ liệu đã có

Nếu pipeline lọc theo `app.event_time` nhưng field chỉ được parser trong pipeline đó tạo sau filter, bản ghi có thể không vào được bước parse theo ý định.

Dùng source, service hoặc metadata có sẵn để chọn schema, rồi parse thuộc tính bên trong.

### 8.2. Không áp một parser cho mọi nguồn

Hai nguồn có thể cùng field `time` nhưng khác format/đơn vị/timezone. Một pipeline quá rộng có thể diễn giải được một phần nhưng sai những trường hợp khác.

Tách theo hợp đồng nguồn hoặc chuẩn hóa tại nơi phát để giảm suy đoán.

### 8.3. Giữ bằng chứng thời gian nguồn khi cần

Để điều tra lệch thời gian, có thể giữ field nguồn theo chính sách dữ liệu. Nếu cần đo độ trễ, phải có các mốc event/receive phù hợp được giữ bằng cơ chế hỗ trợ.

Không mặc định Date Remapper tự tạo và lưu mọi thời điểm trung gian để người dùng tính lại sau này.

## 9. Dữ liệu đến muộn và giới hạn tiếp nhận

### 9.1. Backlog không nên làm mất nghĩa event time

Một forwarder xả log sau vài phút có thể làm bản ghi xuất hiện muộn nhưng vẫn thuộc khoảng sự kiện cũ. Người dùng tìm theo giờ gửi có thể không thấy nếu thời gian chính thức đã remap đúng về event time.

Ghi mốc phát sinh và mốc tiếp nhận quan sát được trong phép thử, rồi chọn cửa sổ đủ để đối chiếu.

### 9.2. Remapper không phải cơ chế backfill vô hạn

Các đường tiếp nhận có giới hạn với dữ liệu quá cũ hoặc quá xa trong tương lai. Date Remapper không nên được dùng để vượt qua giả định đó bằng cách tùy tiện thay timestamp.

Nếu cần nhập lịch sử, xác định khả năng backfill và công cụ tương ứng theo sản phẩm/đường dữ liệu thực tế. Không giả định bật một processor sẽ làm mọi log cũ được chấp nhận.

### 9.3. Ảnh hưởng lên cảnh báo

Monitor theo cửa sổ có thể xử lý dữ liệu đến muộn khác với dữ liệu đến đúng nhịp, tùy loại và cấu hình. Cần thiết kế độ trễ/cửa sổ đánh giá theo dữ liệu thực tế.

Không đổi timestamp thành giờ hiện tại chỉ để một log cũ kích hoạt lại một điều kiện, nếu việc đó làm sai mối quan hệ thời gian. Hãy xử lý yêu cầu vận hành bằng cơ chế có ý nghĩa rõ.

## 10. Múi giờ hiển thị và dữ liệu sai thực sự

Hai tình huống cần phân biệt:

| Hiện tượng | Khả năng |
| --- | --- |
| 03:00 UTC và 10:00 UTC+07 cùng một sự kiện | Hai cách hiển thị của cùng thời điểm |
| Nguồn 10:00+07 bị ghi thành 10:00 UTC | Diễn giải lệch bảy giờ |
| Field nguồn đúng nhưng thời gian chính thức ở giờ nhận | Remap chưa hoạt động như hợp đồng hoặc có bước ưu tiên khác |
| Log nằm ở năm bất thường | Sai đơn vị epoch, pattern hoặc timestamp nguồn |
| Thời gian tương lai nhỏ liên tục | Có thể đồng hồ nguồn lệch; cần kiểm tra |

Kiểm tra một mốc UTC biết trước giúp phân biệt lỗi dữ liệu với đổi timezone giao diện. Tránh cộng/trừ giờ thử nhiều lần cho đến khi “trông đúng” mà không còn hiểu phép chuyển.

## 11. Kiểm chứng bằng ma trận thời gian

Tạo fixture tổng hợp theo hợp đồng nguồn:

| Mẫu | Kỳ vọng |
| --- | --- |
| ISO có `Z` | Diễn giải UTC rõ ràng |
| ISO có `+07:00` cùng thời điểm | Thời gian chuẩn tương đương mẫu UTC |
| Chuỗi local không offset | Parse đúng theo timezone đã định nghĩa |
| Epoch đúng đơn vị | Khớp một mốc ISO biết trước |
| Epoch sai đơn vị | Bị phát hiện, không âm thầm coi là thời gian đúng |
| Trường thiếu | Có hành vi được ghi rõ, không giả nguồn đã đo được |
| Chuỗi sai format | Parser/remap được kiểm tra theo khả năng thực tế |
| Dữ liệu đến muộn có kiểm soát | Thời gian sự kiện giữ đúng nghĩa, khả năng tiếp nhận được xác nhận |
| Ranh giới ngày/năm | Pattern không đổi nghĩa ở thời điểm biên |

Không cần gửi một ngày ngoài giới hạn thật để thử mọi lỗi. Có thể kiểm tra logic bằng công cụ thử mẫu của parser/pipeline nếu được hỗ trợ, rồi dùng bản ghi mới cho xác nhận đầu cuối.

### Quy trình readback thời gian

1. Ghi thời điểm kỳ vọng bằng UTC và timezone nguồn.
2. Kiểm tra field trước Date Remapper.
3. Kiểm tra cấu hình nguồn cùng thứ tự pipeline.
4. Xem thời gian chính thức trong kết quả xử lý.
5. Tìm log mới trong cửa sổ Datadog tương ứng.
6. Đổi timezone hiển thị nếu cần để xác nhận cùng một thời điểm.
7. Đối chiếu với metric/trace thử có mốc biết trước, ghi độ trễ còn lại.

Một field timestamp đẹp trong JSON chưa đủ; phải kiểm tra thời gian chính thức được dùng để tìm kiếm.

## 12. Chẩn đoán khi log nằm sai khoảng

### Không thấy trong cửa sổ vừa gửi

Kiểm tra nguồn timestamp, timezone, độ trễ, đồng hồ, tổ chức/site và giới hạn tiếp nhận. Mở rộng có kiểm soát để tìm theo sự kiện thử, không gửi lặp vô hạn.

### Trường parse đúng nhưng Date Remapper không đổi

Kiểm tra tên attribute, kiểu đầu vào, khả năng định dạng và việc remapper khác đã được áp dụng trước đó. Cũng cần bảo đảm đang xem bản ghi mới sau cấu hình, không phải dữ liệu lịch sử.

### Mọi log lệch đúng một số giờ

Xem nguồn đã có offset hay chưa và parser có bị gán timezone sai hoặc chuyển thủ công thêm lần nữa không. Phân biệt với cài đặt hiển thị của người dùng.

### Chỉ lỗi ở một số ngày

Xem pattern ngày/tháng, locale, phần thập phân hoặc ranh giới năm. Một fixture duy nhất không kiểm chứng được mọi format nguồn.

### Sau thay forwarder thì thời gian đổi

Kiểm tra field envelope nào được chọn, pipeline/source có đổi không và nội dung ứng dụng có bị bọc thêm một lớp chưa parse. Region của forwarder không nên tự quyết định timezone của sự kiện nguồn.

## 13. Tác động tới các khả năng khác

### Tương quan logs với traces

Ngay cả khi trace ID đúng, timestamp lệch có thể làm cuộc điều tra khó hiểu hoặc đường tìm theo cửa sổ không khớp. Giữ ngữ cảnh và thời gian cùng đúng.

### Metrics tạo từ logs

Một quy tắc suy metric có thể chịu ngữ nghĩa thời gian và giới hạn dữ liệu tương ứng. Thay timestamp có thể đổi cách người dùng đối chiếu metric với sự kiện.

### Dòng thời gian deploy và sự cố

Nếu log dùng giờ nhận còn deployment dùng giờ xảy ra, backlog có thể tạo tương quan sai. Ghi rõ chất lượng đồng hồ và độ trễ khi kết luận quan hệ nhân quả.

### Quản lý dữ liệu lịch sử

Sửa pipeline không nên được mặc định là viết lại thời gian của toàn bộ logs đã lưu. Khả năng xử lý lại hoặc nhập lịch sử nếu có cần được xác nhận riêng.

## 14. Quản lý cấu hình thời gian

Có thể duy trì một hợp đồng ngắn:

```text
Nguồn: checkout application logs
Field nguồn: app.event_time
Ý nghĩa: request đã kết thúc tại ứng dụng
Format: ISO 8601 có timezone, hoặc parser local theo schema được chỉ định
Đơn vị epoch nếu dùng: ghi rõ, không suy đoán
Pipeline phụ thuộc: parser trước Date Remapper
Chủ sở hữu: nhóm checkout/nền tảng quan sát
Kiểm chứng: hai biểu diễn timezone của cùng mốc và bản ghi mới đầu cuối
```

Khi đổi logging library, runtime, forwarder hoặc schema, chạy lại những fixture thời gian quan trọng. Một thay đổi nhỏ về field hoặc đơn vị có thể làm log xuất hiện sai toàn bộ cửa sổ.

## 15. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách cải thiện |
| --- | --- | --- |
| Chọn thời gian scheduled thay event | Dòng thời gian sai nghĩa | Viết hợp đồng mốc sự kiện |
| Có field nhưng chưa remap | Log vẫn theo thời gian khác | Kiểm tra thời gian chính thức |
| Remap trước parser | Nguồn chưa tồn tại/hợp lệ | Sắp đúng phụ thuộc |
| Chuỗi local bị coi là UTC | Lệch giờ | Gán timezone đúng với nguồn |
| Offset đã có nhưng còn cộng thủ công | Lệch hai lần | Dùng một cơ chế diễn giải rõ |
| Giây và mili giây bị nhầm | Thời điểm rất xa hoặc bị từ chối | Chuẩn hóa đúng đơn vị |
| Nhiều Date Remapper được coi là ghi đè cuối | Kết quả không như kỳ vọng | Kiểm tra ưu tiên, chọn một chủ thời gian |
| Chỉ xem một dòng mẫu | Bỏ sót format/biên ngày | Ma trận fixture đại diện |
| Dùng giờ nhận để che backlog | Mất tương quan sự kiện | Giữ nghĩa event time và theo dõi độ trễ riêng |

## 16. Bài thực hành Date Remapper

Trong môi trường được phép:

1. Chọn một schema log tổng hợp và thời điểm sự kiện có nghĩa.
2. Ghi format, timezone hoặc đơn vị epoch của nguồn.
3. Tạo parser nếu field chưa được trích xuất/chuẩn hóa.
4. Đặt Date Remapper sau bước cung cấp field hợp lệ.
5. Kiểm tra pipeline khác có nhận trách nhiệm thời gian không.
6. Thử hai biểu diễn cùng thời điểm với timezone khác nhau.
7. Xác nhận thời gian chính thức và cửa sổ tìm kiếm của log mới.
8. Giải thích một lỗi đơn vị và một lỗi timezone.
9. Mô tả cách quan sát dữ liệu đến muộn mà không đổi nghĩa sự kiện.
10. Ghi chủ sở hữu và fixture cần chạy khi schema thay đổi.

Bài học hoàn tất khi người học chứng minh được thời gian chính thức của log phản ánh đúng mốc nguồn đã chọn. Date Remapper có giá trị khi đi cùng parser, đơn vị, timezone và thứ tự rõ ràng, giúp logs trong Datadog nằm đúng dòng thời gian để phục vụ điều tra cùng các tín hiệu khác.