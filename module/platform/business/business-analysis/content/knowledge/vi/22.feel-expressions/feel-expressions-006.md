# Thao tác danh sách, context, lọc dữ liệu và truy cập thuộc tính

Một quyết định có thể nhận nhiều lượt phiếu, nhiều yêu cầu hoàn hoặc một tập sự kiện. FEEL cung cấp danh sách để chứa tập giá trị, context để nhóm các thuộc tính có tên và biểu thức lọc để giữ các phần tử đáp ứng điều kiện. Sử dụng đúng các cấu trúc này giúp BA tính chỉ số hoặc tạo dữ liệu cho quyết định mà vẫn truy được về trường hợp gốc.

Rủi ro thường nằm ở ý nghĩa dữ liệu: lấy phần tử đầu như thể đã duy nhất, cộng sau khi mất mã định danh, hoặc lọc hết dữ liệu thiếu rồi báo rằng không có vấn đề. Biểu thức có thể chạy nhưng tập kết quả không còn trả lời đúng câu hỏi nghiệp vụ.

Bài học dùng ví dụ phiếu, hoàn tiền và API giao hàng giả lập. Tên biến, trường và mã là hợp đồng minh họa, không phải API hoặc mô hình DMN thực thi của một hệ thống thực tế. Các ví dụ độc lập, không cộng chung đơn vị hoặc chỉ số.

## 1. Danh sách và context có vai trò khác nhau

| Cấu trúc | Ví dụ FEEL | Ý nghĩa |
|---|---|---|
| Danh sách số | `[10, 20, 30]` | Ba giá trị theo một thứ tự trong tập |
| Danh sách chuỗi | `["HEAD", "DIRECTOR"]` | Hai mã giá trị |
| Context | `{submissionId: "S01", amountVnd: 19000000}` | Một bản ghi có thuộc tính được đặt tên |
| Danh sách context | `[{id: "A"}, {id: "B"}]` | Nhiều bản ghi cùng có thuộc tính id |
| Context lồng nhau | `{form: {id: "P01"}}` | Một thuộc tính chứa bản ghi khác |

Một danh sách có thể có thứ tự nhưng vị trí không tự là mã nghiệp vụ hoặc thứ tự thời gian đáng tin cậy. Context giữ tên trường, còn định nghĩa phải cho biết trường đó nói về phiếu, lượt hay lần phân công.

FEEL dùng các biểu thức này để tạo giá trị. Viết một context mới không tự lưu hồ sơ hoặc cập nhật hệ thống nguồn; cần phân biệt tính kết quả với hành động quy trình.

## 2. Truy cập phần tử danh sách bằng vị trí

Danh sách FEEL bắt đầu từ vị trí 1. Chỉ số âm đếm từ cuối; chỉ số ngoài phạm vi trả `null`. [Biểu thức danh sách FEEL](https://docs.camunda.io/docs/next/components/modeler/feel/language-guide/feel-list-expressions/).

Với:

```feel
[10, 20, 30]
```

Các cách truy cập:

| Biểu thức | Kết quả |
|---|---:|
| `[10, 20, 30][1]` | 10 |
| `[10, 20, 30][2]` | 20 |
| `[10, 20, 30][-1]` | 30 |
| `[10, 20, 30][0]` | null |
| `[10, 20, 30][4]` | null |

`items[1]` lấy phần tử đầu của thứ tự hiện có, không chứng minh đó là yêu cầu mới nhất, người ưu tiên cao nhất hoặc bản ghi đúng duy nhất. Trước khi dùng `[1]` để chọn một kết quả nghiệp vụ, cần có căn cứ về tính duy nhất hoặc thứ tự.

Danh sách rỗng `[]` nghĩa là có một danh sách không có phần tử. Nó khác `null`, là không có giá trị theo ngữ cảnh. Nếu nguồn chưa cung cấp tập dữ liệu, không tự thay bằng `[]` rồi kết luận không có công việc hoặc không có lỗi.

## 3. Context và đường dẫn thuộc tính

Ví dụ một context:

```feel
{
  submissionId: "S01",
  amountVnd: 19000000,
  documentStatus: "COMPLETE",
  assignment: {
    assignmentId: "AS01",
    actualLevel: "HEAD"
  }
}
```

Giả định context này được cung cấp dưới tên `submission`:

| Biểu thức | Kết quả |
|---|---|
| `submission.submissionId` | `"S01"` |
| `submission.amountVnd` | 19000000 |
| `submission.assignment.actualLevel` | `"HEAD"` |

Dấu chấm đi qua thuộc tính, không phải dấu thập phân của một số tiền được định dạng theo hàng nghìn. Cần phân biệt tên biến `submission` với chuỗi `"submission"`.

Một context có thể chứa context khác; thuộc tính không tồn tại có thể cho `null`. Phép chiếu trên danh sách context trả danh sách các giá trị thuộc tính, gồm `null` nếu phần tử không có trường tương ứng. [Context và truy cập thuộc tính trong FEEL](https://docs.camunda.io/docs/next/components/modeler/feel/language-guide/feel-context-expressions/).

Không suy ra từ `null` rằng một hành vi nghiệp vụ đã không xảy ra. Có thể trường chưa áp dụng, chưa xảy ra, chưa được cung cấp hoặc bị thiếu khi trích dữ liệu. Hợp đồng và nguồn cần giúp phân biệt các nghĩa đó.

## 4. Lọc giữ những phần tử thỏa điều kiện

Ví dụ số:

```feel
[10, 20, 30][item >= 20]
```

Kết quả `[20, 30]`.

Trong điều kiện lọc, `item` đại diện phần tử đang được xét. Với danh sách context:

```feel
submissions[item.documentStatus = "COMPLETE"]
```

Kết quả vẫn là danh sách bản ghi, chỉ giữ những phần tử có mã COMPLETE theo hợp đồng ví dụ. Dù chỉ khớp một bản ghi, kết quả lọc vẫn cần được hiểu là danh sách, chưa tự là bản ghi duy nhất.

Bộ lọc giữ phần tử khi điều kiện đánh giá true; các kết quả khác không làm phần tử được chọn. Vì vậy mã thiếu/lạ hoặc trường chưa có có thể bị loại khỏi tập COMPLETE. Điều đó chưa chứng minh chúng là MISSING hay đã được xử lý đúng.

Cần giữ tập gốc và báo các nhóm chưa xác minh, không dùng việc chúng không còn trong tập lọc làm bằng chứng không có vấn đề.

### Chỉ số và điều kiện cùng dùng ngoặc vuông

```feel
submissions[2]
```

Lấy phần tử ở vị trí 2.

```feel
submissions[item.amountVnd >= 20000000]
```

Lọc các bản ghi theo điều kiện số. Cần có tiền đúng kiểu/đơn vị để điều kiện có nghĩa. Lọc hậu kiểm không chứng minh quy trình đã kiểm tra số nguyên dương trước các bước khác.

## 5. Lọc bản ghi trước khi chiếu thuộc tính

Với danh sách giả lập:

```feel
[
  {submissionId: "S01", amountVnd: 19000000, documentStatus: "COMPLETE"},
  {submissionId: "S02", amountVnd: 25000000, documentStatus: "MISSING"}
]
```

Giả định tên biến là `submissions`:

```feel
submissions.amountVnd
```

Cho `[19000000, 25000000]`. Đây là phép chiếu: lấy cùng thuộc tính từ các bản ghi.

Nếu chỉ cần tiền của bản ghi COMPLETE:

```feel
submissions[item.documentStatus = "COMPLETE"].amountVnd
```

Cho `[19000000]` trong ví dụ. Giữ bản ghi khi lọc giúp biết giá trị thuộc lượt nào, thay vì chỉ còn một danh sách số không có khóa.

Một ví dụ thiếu trường:

```feel
[
  {submissionId: "A", amountVnd: 100},
  {submissionId: "B"}
].amountVnd
```

Kết quả `[100, null]`. Không tự đổi thành `[100, 0]` hoặc xóa phần tử thứ hai rồi báo tập đầy đủ. Nếu mục đích chỉ tính nhóm có dữ liệu, phải công bố điều kiện chọn và số bản ghi chưa đủ dữ liệu.

Phép chiếu cũng làm mất các thuộc tính chưa được chọn. Nếu cần đối soát, có thể tạo danh sách context gọn giữ mã lượt cùng giá trị, thay vì chỉ trả số.

## 6. Tìm theo khóa và kiểm tra số lượng khớp

Một truy vấn giả lập:

```feel
submissions[item.submissionId = "S01"]
```

Có thể không khớp, khớp một hoặc nhiều bản ghi. Nếu hợp đồng kỳ vọng duy nhất, cần kiểm tra số lượng trước khi dùng bản đầu:

```feel
{
  matches: submissions[item.submissionId = "S01"],
  matchCount: count(matches),
  selected: if matchCount = 1 then matches[1] else null
}
```

Context kết quả giữ `matchCount` để người dùng không nhầm không tìm thấy với nhiều bản ghi. `selected = null` trong hai tình huống không có cùng nguyên nhân.

Nếu một phiếu có nhiều lượt hợp lệ, tìm bằng mã phiếu có thể trả nhiều bản ghi đúng. Khi câu hỏi cần một lượt, phải dùng khóa lượt hoặc cặp khóa đã được xác nhận. Không bỏ các lượt sau chỉ vì muốn truy vấn trả một phần tử.

Tương tự, cùng lượt có nhiều lần phân công do sửa sau. Chọn `[1]` theo thứ tự nhận dữ liệu không tự chứng minh đó là lần phân công đầu tiên theo nghĩa nghiệp vụ. Cần định danh, thời gian/thứ tự đáng tin và phạm vi dữ liệu.

## 7. Dùng for để tạo danh sách kết quả có cấu trúc

`for ... in ... return ...` tạo danh sách bằng cách tính biểu thức cho từng phần tử. Đây là tạo giá trị, không tự thực hiện lệnh gửi hay cập nhật hồ sơ. [Biểu thức lặp FEEL](https://docs.camunda.io/docs/components/modeler/feel/language-guide/feel-control-flow/).

Ví dụ rút gọn bản ghi:

```feel
for s in submissions
return {
  submissionId: s.submissionId,
  amountVnd: s.amountVnd
}
```

Kết quả là danh sách context giữ khóa và tiền. Có thể kết hợp lọc trước:

```feel
for s in submissions[item.documentStatus = "COMPLETE"]
return {
  submissionId: s.submissionId,
  amountVnd: s.amountVnd
}
```

Đừng dùng `for` trả `null` cho phần tử không đạt rồi tưởng đã lọc chúng. Cách đó tạo danh sách có phần tử null. Nếu mục tiêu là chọn một nhóm, dùng điều kiện lọc rõ trước khi chuyển đổi, đồng thời giữ thông tin về phần bị loại khi cần.

Không duyệt hai danh sách bằng hai biến rồi giả định chúng được ghép từng cặp theo vị trí. Nhiều biến lặp có thể tạo các tổ hợp; khi muốn ghép theo khóa phải thiết kế điều kiện nối và quan hệ một/nhiều đúng nghĩa. Bài không tạo một phép nối ngầm giữa phiếu và phân công chỉ vì chúng có cùng số dòng.

## 8. Dùng context để chia biểu thức thành bước dễ đọc

Trong context, có thể tham chiếu các mục đã được khai báo trước đó. Một ví dụ tính tổng có tên rõ:

```feel
{
  values: [10, 20, 30],
  itemCount: count(values),
  total: sum(values),
  average: if itemCount = 0 then null else total / itemCount
}
```

Kết quả gồm danh sách, số lượng 3, tổng 60 và trung bình 20. Context này là một kết quả duy nhất có nhiều thuộc tính, không phải bốn biến quy trình đã tự được lưu.

`count`, `sum` và `mean` có vai trò đếm, cộng và tính trung bình trên tập phù hợp. [Các hàm danh sách FEEL](https://docs.camunda.io/docs/components/modeler/feel/builtin-functions/feel-built-in-functions-list/).

Có thể dùng đường dẫn cuối để chọn phần kết quả cần:

```feel
{
  values: [10, 20, 30],
  itemCount: count(values),
  average: if itemCount = 0 then null else mean(values)
}.average
```

Tách bước giúp BA giải thích nhóm nguồn, điều kiện và phép tính. Không đặt tên `valid` cho một tập chỉ mới lọc có giá trị không null nếu chưa kiểm tra miền nghiệp vụ.

Nếu danh sách số có null hoặc sai kiểu, cần xác định lý do và phạm vi trước tổng hợp. Không dùng một hàm tổng như bằng chứng tự động rằng mọi dữ liệu nguồn đã đúng.

## 9. Chuẩn bị nhóm phiếu mà vẫn giữ thứ tự nghiệp vụ

Quy tắc giả lập của tình huống:

1. Kiểm tra số tiền là số nguyên dương trước tiên.
2. Tiền hợp lệ nhưng thiếu chứng từ: trả bổ sung trước chọn cấp.
3. Hợp lệ, đủ chứng từ dưới 20.000.000 đồng tới trưởng bộ phận; từ 20.000.000 đồng tới giám đốc.
4. Đo chờ và tỷ lệ sai cấp.

Chưa có danh mục chứng từ, SLA, quyền duyệt thay, người dùng cụ thể hoặc tiêu chí chấp thuận cuối cùng.

Danh sách dùng cho phân tích có thể chứa trường `amountValid`, nhưng giá trị đó cần là kết quả có căn cứ. Để xác định từ một biến tiền đã được cung cấp, có thể dùng kiểm tra kiểu rồi điều kiện nguyên dương:

```feel
if amountVnd instance of number
then amountVnd > 0 and floor(amountVnd) = amountVnd
else false
```

Cần giữ lý do không đạt khi khác kiểu/thiếu dữ liệu để đối soát. Không dùng `floor` sửa tiền có phần lẻ cho đi tiếp.

Giả định danh sách `rows` đã được chuẩn hóa, có `amountValid` đúng nghĩa, mã chứng từ rõ và `assignmentId` khi đã phân công. Nhóm cho chỉ số sai cấp có thể được lọc:

```feel
rows[
  item.amountValid = true
  and item.documentStatus = "COMPLETE"
  and item.assignmentId != null
]
```

Đây là lọc hậu kiểm trên dữ liệu đã có, không phải bằng chứng quy trình đã thực hiện đúng thứ tự. Phiếu thiếu đã chọn sớm cần được báo vi phạm riêng; không coi việc nó bị loại khỏi nhóm COMPLETE là đã xử lý vấn đề.

Không tính sẵn cấp cho mọi bản ghi trước lọc. Chỉ nhóm tiền hợp lệ, chứng từ đủ được dùng logic ngưỡng. Bản gửi lại có thể thay tiền/hồ sơ nên cần phiên bản và kiểm tra theo phạm vi đã xác nhận.

## 10. Đo chỉ số bằng danh sách mà không làm mất trạng thái

### Hợp đồng minh họa cho rows

Mỗi phần tử đại diện một lượt và dữ liệu lần phân công đầu tiên nếu có:

| Trường | Nghĩa trong ví dụ |
|---|---|
| `submissionId` | Mã lượt duy nhất trong tập |
| `amountVnd`, `amountValid` | Giá trị tiền và kết quả kiểm tra có căn cứ |
| `documentStatus` | COMPLETE/MISSING/UNVERIFIED hoặc chưa kiểm tra theo trạng thái |
| `assignmentId` | Định danh lần phân công đầu tiên; null khi chưa có |
| `requiredLevel` | Cấp theo ngưỡng, chỉ được xác định trong miền đủ điều kiện |
| `actualLevel` | Cấp thực tế, dữ liệu đã được đối soát trong ví dụ |
| `assignedAt`, `startedAt` | Giá trị ngày giờ đúng kiểu, cùng lần phân công |
| `startState` | STARTED, OPEN_CONFIRMED hoặc UNKNOWN |

OPEN_CONFIRMED nghĩa được nguồn xác nhận chưa bắt đầu tại mốc chốt; UNKNOWN nghĩa chưa đủ dữ liệu về mốc/trạng thái. `startedAt = null` không tự phân biệt hai nhóm.

### Context báo cáo giả lập

Với hợp đồng và dữ liệu đã kiểm tra như trên, có thể viết:

```feel
{
  eligible: rows[
    item.amountValid = true
    and item.documentStatus = "COMPLETE"
    and item.assignmentId != null
  ],
  wrong: eligible[item.actualLevel != item.requiredLevel],
  started: eligible[item.startState = "STARTED"],
  openRows: eligible[item.startState = "OPEN_CONFIRMED"],
  unknownRows: eligible[item.startState = "UNKNOWN"],
  waitMinutes: for r in started
    return (r.startedAt - r.assignedAt) / duration("PT1M"),
  openAges: for r in openRows
    return {
      submissionId: r.submissionId,
      ageMinutes: (cutoffAt - r.assignedAt) / duration("PT1M")
    },
  wrongLevelPercent: if count(eligible) = 0
    then null
    else count(wrong) / count(eligible) * 100,
  meanCompletedWaitMinutes: if count(waitMinutes) = 0
    then null
    else mean(waitMinutes),
  unknownWaitCount: count(unknownRows)
}
```

`cutoffAt` là ngày giờ được cung cấp, không tự là lúc thực thi hiện tại. Các mốc trong nhóm STARTED phải có kiểu/cơ sở thời gian đúng và liên kết chính xác; `actualLevel`/`requiredLevel` đã được xác minh cho nhóm eligible. Ngoài các giả định đó, phải kiểm tra dữ liệu trước khi dùng công thức, không để mã lạ/null làm kết luận sai.

Context giữ nhóm nguồn để giải thích mẫu số. Báo cáo gọn có thể chọn thuộc tính cần hiển thị, nhưng vẫn nên truy được tới mã lượt và các nhóm chưa đủ dữ liệu.

Các định nghĩa:

> Sai cấp lần đầu = lượt hợp lệ, đủ chứng từ có lần phân công đầu tiên sai cấp / tổng lượt hợp lệ, đủ chứng từ có lần phân công đầu tiên đã xác minh.

> Chờ hoàn tất = lúc người nhận cùng lần đầu bắt đầu − lúc phân công lần đầu.

Tuổi chờ mở dùng mốc chốt trừ lúc phân công khi đã xác nhận chưa bắt đầu. Không dùng tuổi chờ mở hoặc 0 để thay thời gian hoàn tất. Nếu mẫu số 0, trả null trong ví dụ là không tính được tỷ lệ trên tập này, chưa phải tỷ lệ 0%.

## 11. Ví dụ độc lập: lọc hoàn tiền không tự khử trùng

Đơn hàng giả lập 900.000 đồng có hai yêu cầu hoàn riêng 300.000 và 200.000 đồng, yêu cầu thứ hai gửi trùng. Đặt mã để minh họa:

```feel
[
  {receiptId: "N1", refundRequestId: "RF1", amountVnd: 300000},
  {receiptId: "N2", refundRequestId: "RF2", amountVnd: 200000},
  {receiptId: "N3", refundRequestId: "RF2", amountVnd: 200000}
]
```

Giả định biến `receipts` chứa ba lần nhận này. `count(receipts)` là 3 và `sum(receipts.amountVnd)` là 700000. Hai số mô tả tập bản nhận, không phải tổng các khoản hoàn duy nhất.

Giả định đã đối soát RF1/RF2 thực hiện thành công đúng một lần và không có giao dịch khác, tập nghiệp vụ duy nhất có hai yêu cầu. Tổng hoàn đúng là 500000 đồng, còn 400000 đồng.

Có thể lấy các mã phân biệt để hỗ trợ khảo sát:

```feel
distinct values(receipts.refundRequestId)
```

Tập mã là RF1/RF2. Hàm loại giá trị trùng không tự kiểm tra trạng thái thành công hoặc giải quyết hai bản cùng mã khác nội dung. Chọn `[1]` theo từng mã mà không kiểm tra bất nhất có thể bỏ qua vấn đề nguồn.

`distinct values(receipts.amountVnd)` tình cờ còn hai giá trị trong ví dụ, nhưng không phải cách khử trùng nghiệp vụ đúng. Hai yêu cầu riêng có thể cùng số tiền; khi đó cách này làm mất khoản hợp lệ. Hàm làm việc theo giá trị được đưa vào, còn khóa nghiệp vụ phải được định nghĩa. [Các hàm xử lý danh sách, gồm distinct values](https://docs.camunda.io/docs/8.8/components/modeler/feel/builtin-functions/feel-built-in-functions-list/).

Cũng không dùng mã đơn hàng đơn độc để coi mọi lần hoàn là trùng, không xóa mọi event cùng yêu cầu vì còn các mốc vòng đời hợp lệ. Bài chưa cung cấp chính sách cho phép hoàn mới hay quyền phê duyệt hoàn tiền.

## 12. Ví dụ độc lập: lọc sự kiện giao hàng theo khóa kép

Sự kiện API có thể đến sai thứ tự, gửi trùng hoặc thất lạc. Tình huống này đối soát theo mã vận đơn + mã sự kiện.

Với `events` là danh sách context có `trackingNumber` và `eventId`:

```feel
events[
  item.trackingNumber = "VD-A"
  and item.eventId = "EV-03"
]
```

Đây là các bản nhận thuộc đúng cặp khóa, chưa tự là một bản ghi đã hợp nhất. Nếu khớp nhiều dòng, cần so nội dung, nguồn và quy tắc nhận diện gửi lại. Cùng khóa khác nội dung phải đối soát thay vì âm thầm lấy bản đầu/cuối.

Không chỉ lọc `eventId = "EV-03"` rồi gộp các vận đơn khác nhau. Không dùng `events[-1]` như trạng thái hiện tại nếu thứ tự danh sách là thứ tự nhận và các bản tin có thể tới muộn. Số trong mã sự kiện cũng không tự là thứ tự thời gian.

Nếu không tìm thấy một sự kiện trong tập trích, cần xem độ đầy đủ nguồn/phạm vi; chưa chứng minh hoạt động không xảy ra. Một danh sách rỗng sau lọc chỉ trả lời câu hỏi về tập dữ liệu đã được cung cấp.

Ví dụ này độc lập với hoàn tiền và chỉ số phiếu. Không cộng event, lần nhận và lượt phiếu thành một số lượng nghiệp vụ chung.

## 13. Bài thực hành phần A: thao tác cấu trúc

### Đề bài

Với context/danh sách trong các phần đầu, hãy:

1. Phân biệt `submissions[1]`, `submissions[item.amountVnd >= 20000000]` và `submissions.amountVnd`.
2. Viết đường dẫn lấy cấp từ `submission.assignment.actualLevel` và nêu điều cần làm rõ khi kết quả null.
3. Lọc giữ bản ghi COMPLETE rồi tạo danh sách gồm mã lượt và tiền.
4. Viết truy vấn theo mã lượt, giữ số bản ghi khớp và chỉ chọn bản ghi khi duy nhất.
5. Giải thích vì sao `for` trả null cho phần tử không đạt chưa phải lọc bỏ phần tử đó.
6. Dùng context có bước trung gian để tính tổng/trung bình `[10,20,30]` và xử lý mẫu rỗng theo hợp đồng.
7. Với hoàn tiền, đếm bản nhận, mã yêu cầu duy nhất và tổng nghiệp vụ đã đối soát; chỉ ra hai cách khử trùng sai.
8. Với API, viết điều kiện khóa kép và nêu vì sao lấy phần tử cuối chưa cho trạng thái hiện tại.

### Gợi ý tự đối chiếu

Truy cập vị trí trả một phần tử hoặc null; lọc trả danh sách bản ghi thỏa điều kiện; chiếu trả danh sách giá trị trường. Context lồng dùng đường dẫn có dấu chấm. Null cần được diễn giải theo nguồn/trạng thái, không tự coi thiếu chứng từ hay chưa có hành vi.

Lọc trước rồi `for ... return {submissionId: ..., amountVnd: ...}` giúp giữ khóa. Khi cần duy nhất, kiểm `count(matches) = 1`; không che không tìm thấy/trùng khóa bằng `[1]`. `for` giữ một kết quả cho phần tử được duyệt, nên kết quả null vẫn là phần tử, không tự biến mất.

Tổng 60, số lượng 3, trung bình 20. Tập rỗng cần hợp đồng không có dữ liệu; ví dụ trả null cho trung bình, không tự coi thời gian bằng 0. Hoàn tiền có ba bản nhận nhưng hai yêu cầu duy nhất đã đối soát, tổng 500000, còn 400000. Khử theo số tiền hoặc mã đơn hàng đơn độc sai ý nghĩa. API dùng mã vận đơn + mã event, cùng khóa khác nội dung cần đối soát; thứ tự nhận không tự là thứ tự nghiệp vụ.

## 14. Bài thực hành phần B: lọc và tính chỉ số phiếu

### Đề bài

Có bảy lượt giả lập khác nhau. Số tiền là giá trị số, đơn vị đồng; các mốc đều ngày 2026-12-15, offset +07:00, mốc chốt 10:00. Khi lập `rows`, dùng giá trị ngày giờ FEEL đầy đủ. Tiền/chứng từ/cấp lần đầu đã đủ căn cứ đối chiếu; riêng trạng thái bắt đầu S07 chưa đủ nguồn xác minh. Dấu “—” không phải 0.

| Lượt | Tiền | Chứng từ/diễn biến | Cấp thực tế lần đầu | Phân công | Bắt đầu ở người nhận lần đầu |
|---|---:|---|---|---|---|
| S01 | 19.000.000 | Đủ | Trưởng bộ phận | 09:00 | 09:10 |
| S02 | 20.000.000 | Đủ; sau sai cấp có chuyển lại | Trưởng bộ phận | 09:05 | 09:25 |
| S03 | 0 | Dừng trước chứng từ/chọn cấp | Chưa chọn | — | — |
| S04 | 25.000.000 | Thiếu; trả trước chọn cấp | Chưa chọn | — | — |
| S05 | 25.000.000 | Đủ | Giám đốc | 09:10 | 09:40 |
| S06 | 18.000.000 | Đủ; xác nhận chưa bắt đầu tại 10:00 | Trưởng bộ phận | 09:20 | Chưa bắt đầu, đã xác nhận |
| S07 | 19.000.000 | Đủ; nguồn mốc bắt đầu còn thiếu | Trưởng bộ phận | 09:30 | Chưa rõ |

Mỗi lượt đã phân công có một định danh lần đầu riêng trong tập. Trường requiredLevel chỉ được xác định cho miền hợp lệ, đủ chứng từ. Không có thời điểm đúng cấp bắt đầu sau chuyển lại S02. Chưa có ai đã duyệt cuối cùng.

Hãy:

1. Chuẩn bị các mã COMPLETE/MISSING, HEAD/DIRECTOR và startState theo hợp đồng phần 10; không biến chưa kiểm tra S03 thành thiếu hồ sơ đã xác minh.
2. Liệt kê nhóm eligible, wrong, started, openRows và unknownRows.
3. Viết biểu thức lọc/chiếu lấy mã từng nhóm.
4. Tính sai cấp lần đầu, chờ hoàn tất trung bình và tuổi chờ mở đã xác nhận.
5. Nêu vì sao S07 có thể thuộc mẫu số cấp nhưng chưa được coi đang chờ 30 phút.
6. Giải thích điều kiện dữ liệu của context báo cáo và phần phải kiểm chứng trước khi dùng ngoài bài.
7. Nêu điều không thể kết luận về SLA, đúng cấp bắt đầu sau chuyển hoặc duyệt cuối.

### Gợi ý tự đối chiếu

**Nhóm.** Eligible gồm S01/S02/S05/S06/S07: tiền nguyên dương, chứng từ đủ và có phân công lần đầu. Wrong chỉ S02. Started gồm S01/S02/S05. OpenRows chỉ S06 với OPEN_CONFIRMED. UnknownRows chỉ S07 với UNKNOWN. S03 tiền sai không đi tới chứng từ/chọn cấp; S04 thiếu trả trước chọn cấp.

**Phép lọc/chiếu.** Có thể dùng `eligible.submissionId`, `wrong.submissionId` và tương tự sau khi tạo context/tên trung gian tương ứng. Lọc nhóm bằng mã trạng thái đã xác nhận, không chỉ dùng `startedAt = null` cho cả S06/S07. Chỉ các mốc đã chuyển đúng kiểu và liên kết cùng lần mới được trừ.

**Chỉ số.** Một sai trong năm lượt đủ điều kiện đã phân công, tỷ lệ 1/5 = 20%. S07 có đủ chứng cứ đối chiếu cấp nên nằm trong mẫu số này, dù thiếu nguồn cho thời gian bắt đầu. S03/S04 không thuộc mẫu số.

Ba chờ hoàn tất 10,20,30 phút, trung bình 20 phút. S06 có tuổi chờ mở 40 phút tại 10:00, báo riêng. S07 là một trường hợp chưa đủ dữ liệu chờ, không điền 0, không tự coi đang chờ 30 phút và không đưa vào trung bình hoàn tất.

**Điều kiện/giới hạn.** Context báo cáo giả định kiểu/miền, cấp đúng/thực tế, định danh và trạng thái đã được xác minh như hợp đồng. Nếu nguồn không bảo đảm, phải kiểm tra và báo phần chưa rõ, không chỉ lọc nó biến mất. Chưa có SLA để gọi 40 phút là vi phạm. Thiếu mốc đúng cấp bắt đầu sau chuyển S02 và dữ liệu duyệt cuối nên chưa kết luận các câu hỏi đó.

## 15. Giữ biểu thức dễ kiểm chứng và dữ liệu có nghĩa

Trước khi dùng trong bảng quyết định hoặc báo cáo, BA nên kiểm tra:

- Danh sách chứa đối tượng nào, khóa và đơn vị đếm là gì.
- Context giữ thuộc tính có nghĩa và đường dẫn đúng, kể cả phần lồng nhau.
- Vị trí không bị hiểu nhầm thành định danh hoặc ưu tiên thời gian.
- Lọc giữ đúng miền và không che nhóm dữ liệu chưa xác minh.
- Chiếu/tạo kết quả giữ đủ khóa để truy lại khi cần.
- Kết quả rỗng/null, một khớp/nhiều khớp được phân biệt.
- Tổng/trung bình/tỷ lệ dùng tập đúng và xử lý trường hợp mở/thiếu rõ.
- Khử trùng dựa vào định danh nghiệp vụ, không chỉ giá trị nhìn giống nhau.

Các biểu thức trong bài minh họa logic và hợp đồng dữ liệu; chưa được xác nhận chạy trên một engine cụ thể. Khi triển khai, cần kiểm chứng kiểu, ngữ cảnh, kết quả và phiên bản trong công cụ được chọn, với cùng căn cứ nghiệp vụ.

Thao tác danh sách và context có ích khi nó chọn đúng đối tượng, giữ đúng thuộc tính và tạo kết quả có thể giải thích. Điều BA cần bảo vệ là ý nghĩa tập dữ liệu qua từng bước, không chỉ cú pháp của một phép lọc hoặc một tổng cuối cùng.