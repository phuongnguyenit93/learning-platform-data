# Sử dụng biểu thức lặp và kiểm tra lượng hóa

Khi một quyết định nhận một danh sách, biểu thức FEEL có thể cần trả lời các câu hỏi như:

- Có ít nhất một chứng từ nào thiếu thông tin không?
- Mọi sự kiện giao hàng đã có mã cần thiết chưa?
- Lọc ra những mục cần làm rõ để gửi lại cho người xử lý.
- Tạo một danh sách mã cảnh báo từ các phần tử thỏa điều kiện.
- Kết hợp hai danh sách theo từng cặp hoặc theo mọi tổ hợp.

Các biểu thức `for`, `some`, `every` và lọc danh sách giúp diễn đạt những câu hỏi đó. Chúng là biểu thức logic hoặc biến đổi dữ liệu; không tự tạo task, gửi thông báo, phân công người duyệt hay thay đổi dữ liệu gốc.

Bài học dùng hai tình huống độc lập:

- Phiếu đề nghị chi với danh sách chứng từ và quy tắc kiểm tra đầu vào.
- Sự kiện giao hàng theo mã vận đơn và mã sự kiện để minh họa danh sách, thứ tự và đối soát.

Các mã trường và kết quả là quy ước thực hành. Khi chuyển vào một engine FEEL cụ thể, cần kiểm tra cú pháp, kiểu dữ liệu, cách xử lý null và hợp đồng ánh xạ.

## 1. Kết quả cần đạt

Sau bài học, người học có thể:

- Phân biệt biểu thức tạo danh sách với biểu thức lượng hóa trả Boolean.
- Viết `for` để ánh xạ phần tử thành giá trị hoặc context mới.
- Dùng `some` để hỏi có ít nhất một phần tử thỏa điều kiện.
- Dùng `every` để hỏi mọi phần tử có thỏa điều kiện hay không.
- Hiểu kết quả trên danh sách rỗng và không dùng nó để suy diễn sai về chứng từ.
- Lọc danh sách theo điều kiện và giữ liên kết với phần tử gốc.
- Xử lý danh sách nhiều context, nhiều iterator và thứ tự dữ liệu.
- Tách dữ liệu nguyên bản, kết quả kiểm tra và hành động quy trình.
- Giữ đúng thứ tự kiểm tra số tiền → chứng từ → cấp duyệt trong tình huống duyệt chi.

## 2. Bốn dạng biểu thức cần tách

| Dạng | Câu hỏi hoặc tác vụ | Kết quả thường thấy |
|---|---|---|
| `for` | Với mỗi phần tử, tạo giá trị nào? | Một danh sách mới, có thể khác độ dài nếu có logic lồng |
| Lọc danh sách | Giữ những phần tử nào? | Danh sách con |
| `some` | Có ít nhất một phần tử thỏa không? | Boolean hoặc kết quả ba giá trị khi có null theo ngữ cảnh |
| `every` | Mọi phần tử đều thỏa không? | Boolean hoặc kết quả liên quan null theo ngữ cảnh |

Ví dụ:

```feel
for x in [1, 2, 3] return x * 2
```

trả danh sách `[2, 4, 6]`. Một `for` không tự tuần tự hóa công việc; nó chỉ đánh giá biểu thức cho từng phần tử và tạo danh sách kết quả. [Hướng dẫn FEEL về for expression](https://docs.camunda.io/docs/components/modeler/feel/language-guide/feel-control-flow/).

```feel
some x in [1, 2, 3] satisfies x > 2
```

hỏi có phần tử nào lớn hơn 2 không.

```feel
every x in [1, 2, 3] satisfies x > 0
```

hỏi mọi phần tử có lớn hơn 0 không. [Hướng dẫn FEEL về some/every](https://docs.camunda.io/docs/components/modeler/feel/language-guide/feel-list-expressions/).

## 3. Căn cứ tình huống duyệt chi

### 3.1. Quy tắc bắt buộc

1. Trước tiên kiểm tra số tiền phải là số nguyên dương. Số 0, số âm và số có phần thập phân không hợp lệ; không làm tròn hoặc thay giá trị để vượt kiểm tra.
2. Nếu số tiền hợp lệ nhưng phiếu thiếu chứng từ, trả bổ sung trước khi chọn cấp duyệt.
3. Với phiếu có số tiền hợp lệ và đủ chứng từ:
   - Dưới 20.000.000 đồng: trưởng bộ phận duyệt.
   - Từ 20.000.000 đồng, gồm đúng ngưỡng: giám đốc duyệt.
4. Đo thời gian chờ và tỷ lệ sai cấp.

Chọn cấp hoặc phân công chưa phải chấp thuận khoản chi. Bài chưa cung cấp danh mục chứng từ cụ thể, SLA, ủy quyền hoặc chính sách tự duyệt.

### 3.2. Dữ liệu danh sách chứng từ trong bài

Một phiếu có thể được biểu diễn trong context giả lập:

```feel
{
  voucherId: "PC-20",
  submissionVersion: 2,
  inputAmountVnd: 20000000,
  amountCheckStatus: "HOP_LE",
  documents: [
    {code: "HD", status: "DU"},
    {code: "HDVC", status: "DU"}
  ]
}
```

Danh mục mã và trạng thái chỉ là dữ liệu học tập. `DU` ở đây là kết quả đã được xác nhận theo tiêu chí được cung cấp; không tự suy rằng mọi danh sách có hai phần tử đều đủ.

Bản ghi khác có thể có:

```feel
{
  voucherId: "PC-20",
  submissionVersion: 2,
  inputAmountVnd: 20000000,
  amountCheckStatus: "HOP_LE",
  documents: [
    {code: "HD", status: "DU"},
    {code: "HDVC", status: "THIEU"}
  ]
}
```

Danh sách này có một mục thiếu. Số tiền đúng ngưỡng chưa đủ để chọn giám đốc; quy tắc bổ sung trước vẫn áp dụng.

### 3.3. Miền và thứ tự đánh giá

Các biểu thức trên danh sách chứng từ chỉ được dùng sau khi số tiền đã được kiểm tra hợp lệ. Nếu số tiền là 0 hoặc có phần thập phân, quy trình phải xử lý số tiền trước và chưa đi tiếp đến chọn cấp.

Một biểu thức `every` trên danh sách chứng từ không tự thay bước kiểm tra số tiền. Một danh sách `documents` không tự chứng minh đã được kiểm tra ở đúng thời điểm hoặc đúng phiên bản.

## 4. Biểu thức `for`: ánh xạ danh sách

### 4.1. Cú pháp cơ bản

```feel
for item in list return expression
```

FEEL gán từng phần tử của `list` cho tên `item`, đánh giá `expression`, rồi trả một danh sách các kết quả. Nếu danh sách đầu vào là `[]`, biểu thức không có phần tử để ánh xạ và kết quả thường là danh sách rỗng.

Ví dụ tạo danh sách mã:

```feel
for d in voucher.documents return d.code
```

Với danh sách hai context ở trên, kết quả là:

```feel
["HD", "HDVC"]
```

Tạo danh sách trạng thái:

```feel
for d in voucher.documents return d.status
```

kết quả có thể là:

```feel
["DU", "THIEU"]
```

### 4.2. Tạo context mới để giữ mã và lý do

```feel
for d in voucher.documents
return {
  code: d.code,
  isMissing: d.status = "THIEU"
}
```

Với danh sách có một mục thiếu, kết quả có dạng:

```feel
[
  {code: "HD", isMissing: false},
  {code: "HDVC", isMissing: true}
]
```

Kết quả này chỉ là dữ liệu dẫn xuất. Nó chưa gửi yêu cầu bổ sung. Một quy trình có thể dùng kết quả để tạo thông báo sau khi đã xác định vai trò, phạm vi và cách xử lý.

### 4.3. Lọc trong biểu thức tạo danh sách

Có thể tạo một danh sách chỉ gồm mã thiếu:

```feel
for d in voucher.documents
return if d.status = "THIEU" then d.code else null
```

Cách này giữ các phần tử `null` trong danh sách và thường không thuận tiện cho hợp đồng đầu ra. Một cách rõ hơn là lọc trước:

```feel
for d in voucher.documents[d.status = "THIEU"]
return d.code
```

Với dữ liệu có một mục thiếu, kết quả là `["HDVC"]`. Nếu không có mục thiếu, kết quả là `[]`.

Cần kiểm tra cú pháp lọc được engine hỗ trợ. Khi danh sách chứa context, tên trường trong điều kiện lọc được hiểu theo phần tử hiện tại trong ngữ cảnh phù hợp. Không giả định mọi công cụ xử lý tên trường thiếu hoặc kiểu sai giống nhau.

### 4.4. Lặp trên một khoảng

```feel
for i in 1..3 return i * 10
```

tạo `[10, 20, 30]`. Đây là cách tạo giá trị theo một miền số, không phải cách tạo ba công việc nghiệp vụ.

Nếu dùng khoảng cho số tiền, phải hiểu biên và miền. Khoảng số vẫn có thể chứa thập phân nếu đầu vào được xem như số thực; nó không tự áp dụng ràng buộc số nguyên dương.

### 4.5. Nhiều danh sách trong một `for`

```feel
for x in [1, 2], y in [10, 20] return x + y
```

có thể tạo các kết hợp theo tích Descartes:

```feel
[11, 21, 12, 22]
```

Thứ tự phần tử phụ thuộc cách ngôn ngữ và công cụ duyệt các iterator, nhưng về nghĩa nó xét các cặp kết hợp. Không dùng nhiều iterator nếu nghiệp vụ chỉ muốn ghép phần tử cùng vị trí.

Nếu cần ghép song song phần tử thứ nhất với phần tử thứ nhất, phải mô hình hóa chỉ số hoặc cấu trúc ghép phù hợp. Không nhận danh sách tích Descartes rồi coi nó là danh sách ghép theo chỉ mục.

## 5. Lọc danh sách và chỉ số

Một biểu thức lọc có dạng:

```feel
list[condition]
```

Ví dụ:

```feel
[1, 2, 3, 4][item > 2]
```

trả `[3, 4]`. Chỉ số phần tử trong FEEL thường bắt đầu từ 1 khi truy cập bằng `list[i]`, không phải 0 như trong nhiều ngôn ngữ. [Hướng dẫn FEEL về list expressions](https://docs.camunda.io/docs/components/modeler/feel/language-guide/feel-list-expressions/).

Với danh sách context:

```feel
[
  {code: "HD", status: "DU"},
  {code: "HDVC", status: "THIEU"}
][status = "THIEU"]
```

có thể lọc context có trạng thái thiếu theo cú pháp được công cụ hỗ trợ.

Đừng dùng chỉ số 0 rồi suy rằng phần tử đầu là `list[0]`. Cần kiểm tra hợp đồng và công cụ cụ thể. Nếu chỉ số ngoài phạm vi trả `null`, đó là dữ liệu chưa có phần tử, không phải giá trị nghiệp vụ “thiếu chứng từ”.

### 5.1. Lọc không thay đổi danh sách gốc

```feel
missingDocs = voucher.documents[status = "THIEU"]
```

chỉ tạo một kết quả dẫn xuất. Nó không tự cập nhật `voucher.documents` hoặc thay đổi trạng thái chứng từ.

Muốn ghi nhận kết quả, cần cấu trúc quyết định, activity hoặc cơ chế lưu được thiết kế. FEEL không có tác động phụ mặc định lên dữ liệu gốc.

### 5.2. Danh sách rỗng là kết quả có nghĩa riêng

Nếu không có chứng từ thiếu, `missingDocs` có thể là `[]`. Điều đó nói không có phần tử khớp điều kiện lọc trong danh sách đã xét.

Nó không tự nói:

- Đã kiểm tra mọi chứng từ bắt buộc.
- Phiếu đã đủ điều kiện chọn cấp.
- Không còn dữ liệu cần làm rõ.
- Người đề nghị không cần phản hồi.

Để suy ra “đủ”, cần phạm vi danh mục và trạng thái xác nhận đã được định nghĩa.

## 6. `some`: có ít nhất một phần tử thỏa

### 6.1. Cú pháp

```feel
some item in list satisfies condition
```

Ví dụ:

```feel
some d in voucher.documents satisfies d.status = "THIEU"
```

trả Boolean true nếu có ít nhất một context có trạng thái THIEU. Nếu không có phần tử thỏa, kết quả là false trong trường hợp danh sách và điều kiện được đánh giá bình thường. [Hướng dẫn FEEL về some](https://docs.camunda.io/docs/components/modeler/feel/language-guide/feel-list-expressions/).

Với:

```feel
[
  {code: "HD", status: "DU"},
  {code: "HDVC", status: "THIEU"}
]
```

kết quả là true.

### 6.2. Kiểm tra có ít nhất một chứng từ thiếu

```feel
some d in voucher.documents
satisfies d.status = "THIEU"
```

có thể làm điều kiện để tạo kết quả `CAN_BO_SUNG`. Nó chưa tự gửi yêu cầu bổ sung hoặc dừng quy trình.

Một context chưa có trường status có thể làm điều kiện trở thành null hoặc kết quả không xác định tùy ngữ cảnh/công cụ. Không tự coi trường thiếu là THIEU hoặc DU. Hợp đồng cần cách xử lý dữ liệu thiếu.

### 6.3. `some` trên danh sách rỗng

Với danh sách rỗng:

```feel
some d in [] satisfies d.status = "THIEU"
```

không có phần tử nào thỏa, nên kết quả là false theo nghĩa lượng hóa tồn tại.

Nếu một phiếu có `documents = []`, `some` false không chứng minh bộ chứng từ đủ. Nó chỉ nói danh sách hiện tại không có phần tử nào được đánh dấu thiếu. Có thể phiếu chưa được cung cấp dữ liệu hoặc danh mục bắt buộc chưa được nạp.

Đây là điểm dễ gây lỗi: dùng `not(some ... thiếu)` để kết luận đủ hồ sơ có thể biến danh sách rỗng thành “đủ” nếu không có kiểm tra phạm vi.

Cần một điều kiện khác, chẳng hạn danh mục bắt buộc không rỗng và mọi mục bắt buộc đã có trạng thái phù hợp, hoặc một kết quả xác nhận DU được tạo bởi quy trình.

## 7. `every`: mọi phần tử thỏa

### 7.1. Cú pháp

```feel
every item in list satisfies condition
```

Ví dụ:

```feel
every d in voucher.documents satisfies d.status = "DU"
```

trả true khi mọi phần tử trong danh sách đều có trạng thái DU. Với danh sách có một THIEU, kết quả là false.

### 7.2. `every` trên danh sách rỗng và rủi ro “đúng rỗng”

Theo ngữ nghĩa lượng hóa, `every x in [] satisfies condition` trả true: không có phần tử nào vi phạm điều kiện. Đây là “đúng rỗng” (vacuous truth), không phải bằng chứng danh sách đủ chứng từ. Đặc tính này cũng được mô tả trong tài liệu DMN/FEEL của OMG. [Đặc tả DMN 1.3 về some/every trên tích Descartes rỗng](https://www.omg.org/spec/DMN/1.3/PDF#page=135).

Vì vậy, biểu thức:

```feel
every d in voucher.documents satisfies d.status = "DU"
```

có thể trả true khi `documents = []`. Nếu dùng nó để cho phiếu đi chọn cấp, một phiếu không có chứng từ có thể bị coi là đủ.

Cách an toàn hơn cần điều kiện về phạm vi, ví dụ:

```feel
count(voucher.documents) > 0
and every d in voucher.documents satisfies d.status = "DU"
```

Nhưng ngay cả danh sách không rỗng vẫn chưa chứng minh mọi chứng từ bắt buộc đã có nếu danh mục yêu cầu không được biết. Cần mô hình hóa tập bắt buộc và cách đối chiếu.

### 7.3. Dùng `every` cho danh sách trạng thái đã xác nhận

Nếu hợp đồng đã xác nhận danh sách chỉ chứa đúng các phần tử bắt buộc và không rỗng, `every` có thể là một phần logic kiểm tra:

```feel
count(requiredDocuments) > 0
and every d in requiredDocuments
    satisfies d.status = "DU"
```

Câu này vẫn cần biết:

- `requiredDocuments` là danh sách nào.
- Có chắc danh sách chứa đủ các mã bắt buộc không.
- Trạng thái DU được tạo ở bước nào.
- Dữ liệu thuộc đúng phiếu/phiên bản không.

Không biến `every` thành một mẹo bỏ qua kiểm soát danh mục.

### 7.4. `every` với phần tử null hoặc điều kiện null

Nếu một phần tử thiếu trường status, điều kiện `d.status = "DU"` có thể tạo null hoặc kết quả không khớp tùy ngữ cảnh engine. Không coi null là true.

Hợp đồng có thể yêu cầu:

```feel
every d in documents
satisfies d.status != null and d.status = "DU"
```

Nhưng cần kiểm tra ngữ nghĩa ba giá trị và cách engine xử lý biểu thức kết hợp. Không dùng thêm điều kiện chỉ để giấu dữ liệu sai; phải báo dữ liệu chưa xác nhận nếu cần.

## 8. So sánh `some`, `every` và lọc

| Nhu cầu | Biểu thức | Kết quả |
|---|---|---|
| Có ít nhất một mục thiếu | `some d in docs satisfies d.status = "THIEU"` | Boolean |
| Mọi mục hiện có đều đủ | `every d in docs satisfies d.status = "DU"` | Boolean, true trên list rỗng nếu không có hàng rào |
| Lấy các mục thiếu | `docs[d.status = "THIEU"]` | Danh sách context |
| Lấy mã các mục thiếu | `for d in docs[d.status = "THIEU"] return d.code` | Danh sách chuỗi |
| Đếm mục thiếu | `count(docs[d.status = "THIEU"])` | Số lượng |

Không dùng Boolean `some`/ `every` khi nơi sử dụng cần danh sách chi tiết. Không dùng danh sách lọc để suy ra tất cả điều kiện nghiệp vụ đã đạt.

Một thiết kế có thể dùng:

```feel
if some d in docs satisfies d.status = "THIEU"
then "CAN_BO_SUNG"
else if count(docs) = 0
then "CAN_LAM_RO"
else if every d in docs satisfies d.status = "DU"
then "SAN_SANG"
else "CAN_LAM_RO"
```

Đây là logic minh họa và cần danh mục, trạng thái và kiểu đã chốt. Nó không tự định nghĩa các trường hợp có tệp không thuộc danh mục hoặc các trạng thái khác.

### 8.1. Câu hỏi nghiệp vụ quyết định biểu thức

- Cần biết **có lỗi nào** không? Dùng `some`.
- Cần kiểm tra **mọi phần tử đã đạt** không? Dùng `every`, nhưng phải xử lý list rỗng và phạm vi.
- Cần biết **mục nào** cần làm rõ? Lọc hoặc `for`.
- Cần biết **bao nhiêu mục**? Đếm sau khi lọc.
- Cần tạo **một kết quả trạng thái**? Dùng if hoặc decision table trên các kết quả trung gian.

Đừng chọn hàm vì nó ngắn hơn. Chọn theo kết quả nơi sử dụng cần và dữ liệu có đủ căn cứ không.

## 9. `for` nhiều iterator và tích Descartes

Một biểu thức:

```feel
for d in voucher.documents, s in ["THIEU", "CHUA_XAC_NHAN"]
return {code: d.code, targetStatus: s}
```

tạo một phần tử cho mỗi kết hợp giữa `d` và `s`. Nếu có hai chứng từ và hai trạng thái, kết quả có bốn context.

Điều này phù hợp khi cần tạo mọi cặp khả dĩ trong một bài toán tổ hợp. Nó không phù hợp nếu chỉ muốn đánh dấu mỗi chứng từ một lần theo trạng thái hiện tại.

Đừng dùng nhiều iterator rồi coi phần tử thứ nhất của danh sách này tự ghép với phần tử thứ nhất của danh sách kia. Nếu cần ghép theo chỉ mục, phải có logic chỉ mục và kiểm tra độ dài.

### 9.1. Kiểm soát kích thước

Một `for` trên danh sách lớn hoặc nhiều danh sách có thể tạo rất nhiều phần tử. Bài học không đặt giới hạn hiệu năng cụ thể. Khi triển khai, cần xem kích thước dữ liệu, thời gian đánh giá và giới hạn công cụ.

Một biểu thức quá lớn không nên thay cho việc tách quyết định hoặc xử lý trong quy trình/worker phù hợp. FEEL tạo giá trị; không nên biến nó thành một quy trình có tác động phụ.

## 10. Sự kiện giao hàng độc lập: lượng hóa và đối soát

Ca này độc lập với duyệt chi.

Dữ kiện:

- Vận đơn VD-01.
- Mã sự kiện E01, E02, E03, E04.
- Dữ liệu nội bộ nhận E01, E02, E04.
- Snapshot đối tác tại mốc đối soát có E01, E02, E03, E04.
- E04 được gửi trùng; cần nhận biết theo mã vận đơn và mã sự kiện.
- E02 đến nội bộ sau E04 do thứ tự truyền, không nhất thiết là thứ tự xảy ra.

Một context sự kiện:

```feel
{
  trackingId: "VD-01",
  eventId: "E03",
  eventType: "DANG_GIAO",
  occurredAt: date and time("2026-12-15T09:20:00+07:00"),
  receivedAt: date and time("2026-12-15T09:25:00+07:00")
}
```

### 10.1. Tìm sự kiện thiếu bằng lọc và `some`

Giả sử `partnerEvents` là danh sách snapshot và `internalEvents` là danh sách nội bộ. Một cách mô tả còn cần bổ sung định danh/so sánh:

```feel
for p in partnerEvents
return {
  eventId: p.eventId,
  missingInternally:
    not(some i in internalEvents
        satisfies i.trackingId = p.trackingId
        and i.eventId = p.eventId)
}
```

Đây là minh họa logic. Cần xác định kiểu, null, định danh duy nhất và cách xử lý duplicate trước khi dùng kết quả vận hành.

Kết quả E03 có thể có `missingInternally = true`. Điều đó nói không tìm thấy cặp khóa trong danh sách nội bộ tại mốc đối soát; không tự chứng minh sự kiện đã mất vĩnh viễn.

### 10.2. Lọc phần thiếu để tạo danh sách tra cứu

```feel
for x in
  (for p in partnerEvents
   return {
     trackingId: p.trackingId,
     eventId: p.eventId,
     missingInternally:
       not(some i in internalEvents
           satisfies i.trackingId = p.trackingId
           and i.eventId = p.eventId)
   })[missingInternally = true]
return {trackingId: x.trackingId, eventId: x.eventId}
```

Danh sách đầu ra là các cặp cần tra cứu/nhận bù theo thiết kế. FEEL không tự gửi yêu cầu đến đối tác.

### 10.3. `every` không chứng minh lịch sử đầy đủ nếu danh sách tham chiếu rỗng

```feel
every p in partnerEvents
satisfies some i in internalEvents
  satisfies i.trackingId = p.trackingId
  and i.eventId = p.eventId
```

Nếu `partnerEvents` rỗng, kết quả every có thể true mà không chứng minh nội bộ đồng bộ. Cần kiểm tra nguồn snapshot có dữ liệu và có phạm vi đối soát.

Nếu nội bộ có duplicate E04, `some` vẫn true vì tìm thấy ít nhất một cặp khóa. Muốn phát hiện gửi trùng, cần đếm hoặc nhóm theo khóa, không chỉ dùng some.

Một biểu thức có thể:

```feel
for key in keys
return {
  key: key,
  occurrenceCount:
    count(internalEvents[
      trackingId = key.trackingId and eventId = key.eventId
    ])
}
```

Sau đó lọc `occurrenceCount > 1` để tìm duplicate, với điều kiện tên trường và cách tham chiếu context phù hợp. Đây là mô hình logic, không tự xác định bản ghi nào là bản gốc.

## 11. Đếm và lượng hóa trong quyết định

Các hàm như `count`, `sum`, `min`, `max` có thể hỗ trợ lượng hóa danh sách khi kiểu dữ liệu và phạm vi đã rõ.

Ví dụ:

```feel
count(voucher.documents[d.status = "THIEU"])
```

trả số mục được đánh dấu thiếu. Nếu `documents = []`, kết quả là 0. Nó không chứng minh danh mục bắt buộc đã được kiểm tra.

Với yêu cầu hoàn tiền độc lập:

- Đơn hàng 900.000 đồng.
- R1 hoàn 300.000 đồng.
- R2 hoàn 200.000 đồng.
- R2 gửi trùng.

Nếu nguồn đối soát xác nhận mỗi yêu cầu thành công một lần, tổng thành công là:

```feel
sum([300000, 200000])
```

= 500000, phần còn lại 400000.

Không đưa hai lần truyền R2 vào danh sách giao dịch nghiệp vụ hai lần. Cần định danh yêu cầu trước khi tính danh sách và tổng. FEEL sum trên một danh sách sai đơn vị vẫn cho một con số có vẻ hợp lệ; điều đó không sửa mô hình nghiệp vụ.

### 11.1. Phân biệt số lần truyền và số yêu cầu

Một context yêu cầu có thể có:

```feel
{
  orderId: "ORD-01",
  requestId: "R2",
  amountVnd: 200000,
  transmissionIds: ["T-R2-1", "T-R2-2"],
  confirmedSuccessCount: 1
}
```

`transmissionIds` là danh sách lần truyền. `requestId` là đơn vị nghiệp vụ. Không đếm `transmissionIds` để tính tổng hoàn.

Các tên và trường chỉ là ví dụ. Hợp đồng dữ liệu thực tế cần xác định nguồn xác nhận thành công, chống trùng và trạng thái chưa rõ.

## 12. Kết hợp lượng hóa với quy tắc duyệt chi

Một quyết định trạng thái đầu vào có thể dùng các kết quả trung gian:

```feel
if amountCheckStatus != "HOP_LE"
then "SAI_SO_TIEN"
else if count(documents) = 0
then "CAN_LAM_RO"
else if some d in documents satisfies d.status = "THIEU"
then "CAN_BO_SUNG"
else if every d in documents satisfies d.status = "DU"
then "SAN_SANG"
else "CAN_LAM_RO"
```

Đây là biểu thức minh họa và còn phụ thuộc vào định nghĩa danh mục, trạng thái và null. Với danh sách có phần tử ngoài danh mục hoặc trạng thái không biết, nhánh cuối cần được giữ để không coi như sẵn sàng.

Sau khi `readiness = "SAN_SANG"`, có thể dùng:

```feel
if validatedAmountVnd < 20000000
then "TRUONG_BO_PHAN"
else "GIAM_DOC"
```

Không gộp cả hai vào một biểu thức duy nhất nếu điều đó làm mất khả năng giải thích số tiền sai, chứng từ thiếu và dữ liệu chưa xác nhận.

Một quyết định con có thể tạo danh sách lỗi; một quyết định khác tạo trạng thái. Phân rã giúp nơi sử dụng biết hành động phù hợp, không chỉ nhận một Boolean khó giải thích.

## 13. Lỗi thường gặp

| Lỗi | Hệ quả | Cách sửa |
|---|---|---|
| Dùng `every` trên list rỗng để cho phiếu đi tiếp | Rỗng bị coi là đủ | Kiểm tra phạm vi/danh mục không rỗng và trạng thái xác nhận |
| Dùng `some` để kết luận mọi chứng từ đủ | Có một mục đúng nhưng mục khác thiếu | Dùng every với hàng rào và danh mục phù hợp |
| Dùng `for` để giả lập task tuần tự | Không có người, mốc thời gian hoặc tác động | Đưa hành động vào quy trình |
| Nhiều iterator để ghép cùng vị trí | Tạo tích Descartes ngoài ý muốn | Dùng chỉ mục/cấu trúc ghép rõ |
| Đếm số phần tử truyền như số giao dịch | Hoàn tiền hoặc sự kiện bị đếm trùng | Nhóm theo định danh nghiệp vụ |
| Gán null thành false | Che dữ liệu chưa biết | Ghi trạng thái chưa xác nhận và xử lý riêng |
| Lọc danh sách rồi bỏ liên kết phần tử | Không truy được mã hoặc căn cứ | Trả context giữ định danh |
| Dùng every trên snapshot rỗng | Báo đồng bộ dù không có nguồn | Kiểm tra nguồn tham chiếu trước |
| Dùng số tiền để suy chứng từ | Chọn cấp sớm | Giữ điều kiện số tiền và chứng từ riêng |
| Tính tổng đúng số học nhưng sai đơn vị | Báo cáo có con số sai nghĩa | Ghi đơn vị và định danh trước khi tính |

Một biểu thức ngắn không đáng giá nếu nó làm mất lý do hoặc phạm vi của kết quả. Lượng hóa cần đi kèm định nghĩa đơn vị và nguồn.

## 14. Kiểm chứng biểu thức lặp và lượng hóa

### 14.1. Bộ ca cho danh sách chứng từ

| Ca | Danh sách | Kỳ vọng cần phân biệt |
|---|---|---|
| L01 | `[]` | some thiếu = false; every DU có thể true theo lượng hóa; không kết luận đủ hồ sơ |
| L02 | Một DU | some thiếu = false; every DU = true, với danh sách không rỗng |
| L03 | DU, THIEU | some thiếu = true; every DU = false |
| L04 | Một CHUA_XAC_NHAN | Không coi như DU; cần nhánh làm rõ |
| L05 | Hai DU nhưng danh mục bắt buộc chưa biết | Không tự kết luận đủ chỉ từ every |

L01 là ca quan trọng để phát hiện “đúng rỗng”. L05 cho thấy cấu trúc dữ liệu hiện có chưa chắc đại diện toàn bộ danh mục.

### 14.2. Bộ ca cho `for`

| Input | Biểu thức | Kỳ vọng |
|---|---|---|
| `[1,2,3]` | `for x in list return x * 2` | `[2,4,6]` |
| `[]` | Cùng biểu thức | `[]` |
| Hai list `[1,2]`, `[10,20]` | `for x in a, y in b return x+y` | Các kết hợp theo tích Descartes |
| Danh sách context | `for d in docs return d.code` | Danh sách mã, giữ thứ tự duyệt của dữ liệu theo hợp đồng |

Nếu output cần một phần tử duy nhất, không dùng `for` rồi lấy phần tử đầu mà không có quy tắc chọn. Nếu output cần mọi phần tử, giữ danh sách và hợp đồng nơi sử dụng.

### 14.3. Kiểm chứng null và kiểu

Thử phần tử thiếu trường, cờ null, danh sách rỗng và giá trị sai kiểu. FEEL có logic ba giá trị và nhiều biểu thức có thể trả null khi không đánh giá được; cần thiết kế nhánh/đối soát phù hợp. [Tài liệu xử lý lỗi và null trong FEEL](https://docs.camunda.io/docs/8.8/components/modeler/feel/language-guide/feel-error-handling/).

Không biến null thành false hoặc 0 chỉ để biểu thức tiếp tục. Ghi rõ dữ liệu chưa xác nhận, lỗi kiểu hoặc nguồn thiếu.

## 15. Thực hành

Phần này chỉ chứa đề bài. Hãy hoàn thành trước khi đọc phần tự đối chiếu.

### Bài 1. Viết biểu thức trên danh sách

Với:

```feel
docs = [
  {code: "HD", status: "DU"},
  {code: "HDVC", status: "THIEU"},
  {code: "BH", status: "CHUA_XAC_NHAN"}
]
```

Yêu cầu:

1. Dùng `for` lấy danh sách mã.
2. Dùng lọc lấy các context thiếu.
3. Dùng `some` kiểm tra có ít nhất một mục thiếu.
4. Dùng `every` kiểm tra mọi mục DU.
5. Tạo context chứa mã và cờ `isMissing`.
6. Nêu điều gì chưa thể kết luận chỉ từ các biểu thức đó.

### Bài 2. Phân tích list rỗng

Với `docs = []`:

1. Dự đoán some thiếu.
2. Dự đoán every DU.
3. Giải thích vì sao every true không được dùng để cho phiếu đi chọn cấp.
4. Nêu điều kiện/dữ liệu cần thêm để xác nhận đủ hồ sơ.
5. Viết một trạng thái kết quả phù hợp nếu danh sách chưa được nạp.

### Bài 3. Đối soát sự kiện giao hàng

Có:

```feel
internalEvents = [
  {trackingId: "VD-01", eventId: "E01"},
  {trackingId: "VD-01", eventId: "E02"},
  {trackingId: "VD-01", eventId: "E04"},
  {trackingId: "VD-01", eventId: "E04"}
]

partnerEvents = [
  {trackingId: "VD-01", eventId: "E01"},
  {trackingId: "VD-01", eventId: "E02"},
  {trackingId: "VD-01", eventId: "E03"},
  {trackingId: "VD-01", eventId: "E04"}
]
```

Yêu cầu:

1. Dùng `some` để tìm event đối tác có trong nội bộ.
2. Dùng `for`/lọc để tìm event thiếu cục bộ.
3. Đếm số lần xuất hiện của E04.
4. Giải thích vì sao E02 đến sau E04 không tự đổi thứ tự xảy ra.
5. Nêu dữ liệu cần để phân biệt gửi trùng với hai sự kiện nghiệp vụ khác nhau.

### Bài 4. Ca hoàn tiền độc lập

Đơn hàng 900.000 đồng có R1 = 300.000 và R2 = 200.000; R2 gửi trùng; nguồn đối soát xác nhận mỗi yêu cầu thành công một lần.

Yêu cầu:

1. Tạo danh sách các khoản hoàn theo yêu cầu nghiệp vụ, không theo lần truyền.
2. Tính tổng đã hoàn và phần còn lại.
3. Nêu trường hợp list rỗng có nghĩa gì nếu chưa có yêu cầu hoàn.
4. Nêu vì sao không sum hai lần truyền R2.
5. Liệt kê dữ liệu định danh và trạng thái cần giữ.

### Bài 5. Kiểm tra duyệt chi

Với các ca:

| Ca | Số tiền, đồng | Chứng từ |
|---|---:|---|
| C01 | 0 | Đủ |
| C02 | 19.999.999 | Đủ |
| C03 | 20.000.000 | Thiếu |
| C04 | 20.000.000 | Đủ |
| C05 | 21.000.000 | Chưa xác nhận |

Yêu cầu:

1. Xác định biểu thức/trạng thái cần tính trước.
2. Nêu ca nào được gọi logic chọn cấp.
3. Cấp nào được trả cho C02 và C04 nếu đủ điều kiện.
4. Nêu việc tiếp theo của C01, C03, C05.
5. Giải thích vì sao `every documents satisfies DU` không đủ một mình để cho C03 đi giám đốc.

## 16. Tự đối chiếu

### Đối chiếu Bài 1

1. `for d in docs return d.code` → `["HD","HDVC","BH"]`.
2. `docs[d.status = "THIEU"]` → context HDVC.
3. `some d in docs satisfies d.status = "THIEU"` → true.
4. `every d in docs satisfies d.status = "DU"` → false vì có THIEU và CHUA_XAC_NHAN.
5. `for d in docs return {code: d.code, isMissing: d.status = "THIEU"}` → ba context với cờ tương ứng.

Không thể từ các biểu thức đó kết luận danh mục bắt buộc đã đầy đủ, người dùng đã được thông báo hay phiếu được phép chọn cấp. Cần nguồn danh mục, bước kiểm tra và hợp đồng quy trình.

### Đối chiếu Bài 2

Với `[]`:

- `some` điều kiện thiếu → false.
- `every` điều kiện DU → true theo lượng hóa trên danh sách rỗng.

Every true chỉ nói không có phần tử vi phạm trong danh sách rỗng; không chứng minh có chứng từ hay danh mục đã nạp. Cần biết danh mục bắt buộc hoặc kết quả xác nhận DU được tạo bởi quy trình.

Trạng thái phù hợp có thể là CAN_LAM_RO/CHUA_NAP, theo hợp đồng được xác nhận. Không tự đổi thành SAN_SANG hay DU.

### Đối chiếu Bài 3

Với mỗi event đối tác, `some i in internalEvents satisfies i.trackingId = p.trackingId and i.eventId = p.eventId` cho true với E01, E02, E04; false với E03.

Danh sách thiếu cục bộ là E03. E04 xuất hiện hai lần trong nội bộ; đếm theo cặp khóa cho occurrenceCount = 2.

E02 xảy ra và nhận sau E04 trong dữ liệu, nhưng receivedAt không tự là occurredAt. Cần giữ hai thời điểm để hiểu thứ tự xảy ra và thứ tự truyền.

Để phân biệt duplicate với hai sự kiện nghiệp vụ, cần mã sự kiện ổn định, loại/nội dung, tham chiếu nguồn và quy tắc định danh. Không gộp chỉ theo số thứ tự hoặc thời điểm nhận.

### Đối chiếu Bài 4

Danh sách nghiệp vụ là `[300000, 200000]` hoặc tốt hơn là context chứa requestId R1/R2 và amountVnd. Tổng là 500.000 đồng, phần còn lại 400.000 đồng.

List rỗng có thể nghĩa chưa có yêu cầu hoàn trong phạm vi được xác nhận, nhưng không nói đơn hàng không có quyền hoàn hoặc mọi nguồn đã đồng bộ. Cần phạm vi danh sách.

Hai lần truyền R2 vẫn liên kết một requestId, nên không sum thêm 200.000. Giữ orderId, requestId, amountVnd, transmissionIds, trạng thái, nguồn xác nhận và số lần thành công được xác nhận.

### Đối chiếu Bài 5

C01 phải kiểm tra số tiền trước, không chọn cấp. C02 số tiền hợp lệ và đủ chứng từ nên logic chọn cấp trả trưởng bộ phận. C03 số tiền hợp lệ nhưng thiếu chứng từ, bổ sung trước và chưa có cấp. C04 đủ điều kiện đúng 20 triệu nên trả giám đốc. C05 cần làm rõ trạng thái chứng từ, chưa chọn cấp.

Every trên danh sách chứng từ không đủ một mình vì danh sách rỗng có thể làm every true, danh mục bắt buộc có thể chưa được nạp và trạng thái chưa xác nhận không phải DU. Cần điều kiện phạm vi, trạng thái và thứ tự số tiền trước/chứng từ sau.

## 17. Giữ biểu thức lặp trong ranh giới nghiệp vụ

`for`, `some`, `every` và lọc giúp biến đổi hoặc kiểm tra danh sách. Chúng không thay việc xác định đơn vị nghiệp vụ, định danh, phiên bản, người thực hiện và hành động sau kết quả.

Một biểu thức tốt nói rõ danh sách là gì, điều kiện áp dụng, kết quả trên danh sách rỗng, cách xử lý null và nơi sử dụng. Trong duyệt chi, nó phải giữ số tiền nguyên dương trước, chứng từ đủ trước và cấp duyệt sau cùng. Trong đối soát sự kiện, nó phải giữ mã vận đơn/mã sự kiện và phân biệt thời điểm xảy ra với thời điểm nhận.

Hồ sơ BA nên lưu các ví dụ danh sách rỗng, một phần tử, nhiều phần tử, null, duplicate và thay đổi phiên bản. Những ca này giúp phát hiện biểu thức có vẻ đúng trên danh sách thông thường nhưng sai ở tình huống thực tế.
