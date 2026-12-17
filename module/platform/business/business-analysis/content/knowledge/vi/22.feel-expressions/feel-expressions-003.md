# Khai báo kiểu dữ liệu và tên biến nghiệp vụ dễ hiểu

Một biểu thức FEEL có thể đúng cú pháp nhưng sai nghĩa vì dữ liệu được cung cấp không như người viết tưởng. Biến `amount` chứa số tiền nhập hay số đã kiểm tra? Giá trị `"true"` là chuỗi hay Boolean? Trường `approver` nói về vai trò cần chọn, người đã nhận hay người thực tế quyết định?

BA cần làm rõ **kiểu dữ liệu**, **ràng buộc nghiệp vụ** và **tên gọi** trước khi đưa dữ liệu vào logic quyết định. Bài học sử dụng duyệt phiếu đề nghị chi để xây một hợp đồng dữ liệu dễ đọc. Các tên biến, kiểu nghiệp vụ và mã trạng thái là quy ước thực hành, không phải cấu hình đã có của một doanh nghiệp hoặc một engine DMN.

## 1. Kết quả cần đạt

Sau bài học, người học có thể:

- Phân biệt kiểu dữ liệu FEEL với ràng buộc nghiệp vụ.
- Xác định nơi khai báo kiểu trong mô hình DMN và nơi dùng tên trong biểu thức.
- Phân biệt mã định danh mô hình, tên biến, nhãn và mã giá trị.
- Đặt tên thể hiện đối tượng, đơn vị, trạng thái và thời điểm liên quan.
- Mô tả danh sách và context có cấu trúc.
- Xử lý thông tin chưa có mà không biến thành false, 0 hoặc chuỗi rỗng.
- Giữ đầu vào, kết quả kiểm tra và đầu ra quyết định nhất quán theo phiên bản.

## 2. Ba lớp không nên gộp thành một

| Lớp | Câu hỏi | Ví dụ |
|---|---|---|
| Kiểu dữ liệu | Giá trị có dạng gì và dùng được với loại phép toán nào? | number, string, boolean |
| Miền/ràng buộc nghiệp vụ | Những giá trị nào được phép trong nghiệp vụ? | Số tiền đã xác thực phải nguyên dương |
| Nghĩa và tên | Giá trị này mô tả điều gì? | Số tiền của lần gửi hiện tại, đơn vị VND |

Khai báo `number` không tự loại số 0, âm hoặc thập phân. Khai báo `string` không tự giới hạn vai trò chỉ còn trưởng bộ phận và giám đốc.

Ngược lại, tên `validatedAmountVnd` không chứng minh giá trị đã được kiểm tra. Cần hành vi tạo kết quả đúng cùng bằng chứng liên quan.

Một hợp đồng dữ liệu phải nối cả ba lớp. Nếu chỉ có kiểu hoặc chỉ có tên dễ đọc, người triển khai vẫn có thể hiểu khác.

## 3. Căn cứ và phạm vi thực hành

### 3.1. Quy tắc bắt buộc

1. Trước tiên kiểm tra số tiền là số nguyên dương. Số 0, âm và có phần thập phân không hợp lệ; không làm tròn hoặc thay giá trị để vượt kiểm tra.
2. Nếu số tiền hợp lệ nhưng phiếu thiếu chứng từ, trả bổ sung trước khi chọn cấp duyệt.
3. Phiếu có số tiền hợp lệ và đủ chứng từ:
   - Dưới 20.000.000 đồng: trưởng bộ phận duyệt.
   - Từ 20.000.000 đồng, gồm đúng ngưỡng: giám đốc duyệt.
4. Đo thời gian chờ và tỷ lệ sai cấp.

Phân công chưa phải chấp thuận khoản chi. Bài chưa có SLA, ủy quyền, chính sách tự duyệt hoặc danh mục chứng từ cụ thể.

### 3.2. Giả định để mô tả dữ liệu

- Mỗi phiếu có mã, mỗi lần gửi có phiên bản.
- Người đề nghị sửa/bổ sung; kế toán tiếp nhận xác nhận đầu vào.
- Hệ thống có thể hỗ trợ kiểm tra và xác định cấp.
- Sau gửi lại, kiểm tra dữ liệu hiện tại từ số tiền trước.
- Kết quả chứng từ trong bài là dữ kiện đã được cung cấp, không tự suy từ số tệp.
- Phạm vi kết thúc ở quyết định của cấp phù hợp, chưa gồm thanh toán.

Các giả định giúp đặt tên và liên kết dữ liệu, không bổ sung quyền mới cho các vai trò.

## 4. Các kiểu thường gặp trong logic FEEL

| Loại | Ví dụ FEEL | Nghĩa và lưu ý |
|---|---|---|
| number | `20000000`, `19500000.5` | Cả số nguyên và số có phần thập phân đều là số |
| string | `"PC-20"`, `"GIAM_DOC"` | Chuỗi cần dấu ngoặc kép khi viết như hằng |
| boolean | `true`, `false` | Khác chuỗi `"true"`, `"false"` |
| date | `date("2026-12-15")` | Ngày, chưa phải thời điểm đầy đủ |
| date and time | `date and time("2026-12-15T09:00:00+07:00")` | Thời điểm có thông tin giờ và độ lệch UTC trong ví dụ |
| list | `[10, 20, 30]` | Danh sách; cần biết kiểu phần tử và nghĩa |
| context | `{ voucherId: "PC-20", amountVnd: 20000000 }` | Các mục có tên, dùng để nhóm dữ liệu liên quan |

Bảng không liệt kê toàn bộ hệ thống kiểu của FEEL. Các kiểu thời gian, thời lượng và cấu trúc khác cần được đặc tả thêm khi sử dụng.

Trong DMN, một danh sách có thể được khai báo như tập hợp của một kiểu phần tử; một cấu trúc nghiệp vụ có thể được mô tả bằng các thành phần có kiểu. Không coi tên một kiểu nghiệp vụ là một kiểu cơ bản mới của FEEL.

### 4.1. Số trong biểu thức khác cách hiển thị tiền

Trong văn bản tiếng Việt có thể viết 20.000.000 đồng. Trong biểu thức dùng:

```feel
20000000
```

Số thập phân minh họa:

```feel
19500000.5
```

Chuỗi `"20.000.000"` không tự là giá trị số 20000000. Cần hợp đồng đọc dữ liệu từ giao diện hoặc API. Không tự đoán dấu phân nhóm, dấu thập phân hay đơn vị.

### 4.2. Không dùng ngày thay thời điểm cần đo phút

Trường ngày gửi có kiểu date chỉ biết ngày, không đủ để tính chờ từ 09:00 đến 09:10. Nếu cần sự kiện theo phút, hợp đồng phải giữ thời điểm phù hợp.

Bài chưa đặt yêu cầu lưu trữ thời gian cụ thể cho mọi hệ thống. Khi triển khai, phải thống nhất cách hiểu múi giờ, nguồn thời gian và lịch tính. Một chuỗi hiển thị giờ chưa tự chứng minh đã có dữ liệu thời điểm có kiểu.

## 5. Khai báo kiểu ở đâu, dùng biến ở đâu?

### 5.1. Mô hình DMN giữ thông tin kiểu

Trong mô hình DMN, kiểu có thể được mô tả hoặc tham chiếu ở các vị trí phù hợp như biến của input data, biến kết quả decision, khai báo đầu vào/đầu ra bảng và các định nghĩa kiểu dữ liệu.

Một kiểu nghiệp vụ có cấu trúc có thể dùng item definition cùng các thành phần. Kiểu của một biến được tham chiếu bằng type reference theo cấu trúc mô hình.

Cần dùng đúng cách khai báo của công cụ, namespace và định dạng trao đổi tương ứng. Một bảng từ điển dữ liệu trên tài liệu chưa tự tạo các khai báo thực thi đó.

### 5.2. FEEL dùng tên đã có trong ngữ cảnh

Biểu thức:

```feel
validatedAmountVnd >= 20000000
```

dùng giá trị của tên `validatedAmountVnd` đã được cung cấp trong ngữ cảnh đánh giá.

Không thêm cách khai báo theo JavaScript như `let`, `const` hoặc dấu `;` để biến nó thành một chương trình nhỏ. FEEL không phải tên gọi khác của JavaScript.

Tương tự, viết `validatedAmountVnd: number` trong một ghi chú hợp đồng là cách mô tả tên và kiểu, không tự là một lệnh khai báo biến FEEL thực thi.

### 5.3. Kiểu nghiệp vụ tự đặt cần có định nghĩa

Có thể đề xuất tên kiểu **PositiveIntegerAmountVnd** để mô tả số tiền đã xác thực. Hồ sơ cần nói:

| Thuộc tính | Nghĩa đề xuất |
|---|---|
| Kiểu nền | number |
| Đơn vị | Đồng Việt Nam |
| Miền | Số nguyên lớn hơn 0 |
| Khi có giá trị | Sau kiểm tra hợp lệ |
| Không được làm | Làm tròn hoặc thay đầu vào để thỏa miền |

Tên kiểu này là quy ước của bài. Nó không tự làm engine kiểm tra nguyên dương. Ràng buộc phải được khai báo/kiểm tra bằng cơ chế phù hợp và được kiểm chứng.

Không tự dùng `int` hoặc `integer` như thể đó luôn là một kiểu FEEL cơ bản được công cụ hiểu. Nếu sản phẩm hoặc mô hình có một kiểu tên như vậy, cần biết định nghĩa và cách tham chiếu của nó.

## 6. Phân biệt mã định danh, tên biến, nhãn và giá trị

| Thành phần | Ví dụ | Chức năng |
|---|---|---|
| Mã định danh phần tử mô hình | Một id do công cụ quản lý | Liên kết các phần tử trong mô hình |
| Tên biến dùng trong biểu thức | `validatedAmountVnd` | Tra giá trị khi đánh giá |
| Nhãn người đọc | “Số tiền đã xác thực, VND” | Giải thích cho người nghiệp vụ |
| Mã giá trị chuỗi | `"GIAM_DOC"` | Một kết quả thuộc miền đã định nghĩa |
| Mã quy tắc | BR-TIER-02 | Truy vết căn cứ hoặc rule |

Một decision có tên hiển thị không đồng nghĩa mọi nơi tự dùng tên đó làm biến. Một id kỹ thuật cũng không mặc nhiên là tên được viết trong FEEL. Cần kiểm tra mô hình và ánh xạ.

Nếu đổi nhãn mà tên biến không đổi, logic có thể không đổi. Nếu đổi tên biến, cần kiểm tra các biểu thức, input mapping và nơi sử dụng. Đừng coi hai thay đổi là giống nhau.

### 6.1. FEEL có thể dùng tên có khoảng trắng

Tên FEEL có thể có khoảng trắng, chẳng hạn một tên nghiệp vụ được cung cấp đúng là `so tien da xac thuc`. Tuy nhiên, nhóm cần chọn quy ước dễ đọc và nhất quán với công cụ, tích hợp và tài liệu.

Trong bài, tên biến dùng camelCase như `validatedAmountVnd`, còn nhãn tiếng Việt dùng cho người đọc. Đây là lựa chọn phong cách, không phải yêu cầu rằng FEEL chỉ cho tên camelCase hoặc tên tiếng Anh.

Không trộn `validatedAmountVnd`, `validated_amount_vnd` và `amountValidated` như thể tự là một biến. Tên và đường dẫn phải được ánh xạ rõ, giữ đúng chữ và cách viết.

### 6.2. Hằng chuỗi không phải tham chiếu tên

```feel
"GIAM_DOC"
```

trả mã chuỗi, còn:

```feel
approverRole
```

lấy giá trị của biến đã cung cấp.

Viết `"approverRole"` trả chuỗi chứa tên đó, không lấy nội dung biến. Thiếu hoặc thừa dấu ngoặc kép có thể làm nghĩa sai dù người đọc vẫn thấy các từ quen thuộc.

## 7. Đặt tên theo nghĩa cần phân biệt

### 7.1. Tránh một tên chứa nhiều giai đoạn

| Tên chung | Điều chưa rõ | Tên đề xuất theo từng nghĩa |
|---|---|---|
| `amount` | Nhập vào hay đã kiểm tra, đơn vị gì? | `inputAmountVnd`, `validatedAmountVnd` |
| `valid` | Hợp lệ về tiền hay toàn bộ đầu vào? | `amountCheckStatus`, `readinessStatus` |
| `documents` | Danh sách tệp hay kết quả kiểm tra? | `documentRefs`, `documentCheckStatus` |
| `approver` | Vai trò theo quy tắc hay người thực tế? | `requiredApproverRole`, `assignedApproverRole`, `decisionActorId` |
| `time` | Phân công, bắt đầu hay kết thúc? | `assignedAt`, `reviewStartedAt`, `decisionCompletedAt` |
| `version` | Phiên bản phiếu hay quy tắc? | `submissionVersion`, `decisionModelVersion` |

Không cần tên dài nhất có thể. Cần đủ thông tin để phân biệt những nghĩa quan trọng trong phạm vi.

### 7.2. Đơn vị là một phần hợp đồng

`validatedAmountVnd` nhắc rõ đơn vị VND. `waitingMinutes` nói thời lượng theo phút, khác một thời điểm.

Không lấy `waitingMinutes` làm số nguyên dương như số tiền: thời gian chờ hợp lệ có thể bằng 0 nếu thực tế bắt đầu ngay. Ràng buộc nghiệp vụ phải gắn với đúng trường.

Không dùng một tên chứa VND trong khi giá trị thực là nghìn đồng. Tên không sửa được dữ liệu sai đơn vị.

### 7.3. Boolean nên có một câu hỏi đúng/sai rõ

Một biến `amountValid` có thể dễ đọc khi nó thật sự là kết quả Boolean đã được xác nhận.

Nếu có các trạng thái chưa kiểm tra hoặc cần làm rõ, một Boolean đơn có thể không đủ. Không dùng false để gộp “đã kiểm tra và không hợp lệ” với “chưa thực hiện”.

Một lựa chọn là dùng trạng thái kiểm tra rõ ràng. Nếu vẫn dùng Boolean, cần mô tả thông tin bổ sung nào phân biệt các trạng thái chưa biết.

## 8. Định nghĩa trạng thái mà không nhầm với kiểu

Các trạng thái dưới đây là chuỗi thuộc tập giá trị được quy định, không phải các kiểu FEEL mới.

### 8.1. Kết quả kiểm tra số tiền

| Giá trị `amountCheckStatus` | Ý nghĩa |
|---|---|
| CHUA_KIEM_TRA | Chưa thực hiện kiểm tra số tiền |
| HOP_LE | Đã xác nhận nguyên dương |
| KHONG_HOP_LE | Đã xác nhận không đáp ứng điều kiện |
| CAN_LAM_RO | Chưa đủ căn cứ giải nghĩa hoặc xác nhận dữ liệu |

### 8.2. Kết quả chứng từ

| Giá trị `documentCheckStatus` | Ý nghĩa |
|---|---|
| CHUA_KIEM_TRA | Chưa kiểm tra chứng từ |
| THIEU | Đã xác nhận thiếu |
| DU | Đã xác nhận đủ |
| CAN_LAM_RO | Chưa kết luận được theo thông tin hiện có |

Các mã là đề xuất để học cách phân biệt nghĩa. Không tự biến chúng thành trạng thái sản phẩm bắt buộc nếu tổ chức dùng một cấu trúc phù hợp khác.

Nếu số tiền không hợp lệ, kiểm tra chứng từ chưa được thực hiện tiếp trong luồng của bài. Đừng ghi DU chỉ vì người dùng đã đính kèm tệp hoặc vì một bản trước từng đủ.

### 8.3. Trạng thái không làm thay bằng chứng

`amountCheckStatus = "HOP_LE"` chưa đáng tin nếu giá trị gốc là số thập phân và cơ chế đã làm tròn để đánh dấu hợp lệ.

Cần biết ai hoặc thành phần nào tạo kết quả, trên dữ liệu và phiên bản nào. Một mã trạng thái chỉ là thông tin được ghi; phải đối chiếu với hành vi cần có.

## 9. Danh sách và context giúp tổ chức dữ liệu

### 9.1. Danh sách cần có kiểu phần tử và đơn vị

```feel
[10, 20, 30]
```

có thể là các khoảng chờ theo phút nếu hợp đồng nói như vậy. Chỉ nhìn biểu thức chưa biết đó là số tiền, phút hay số lượng.

Hồ sơ cho `waitingMinutesSamples` có thể ghi:

- Danh sách giá trị số.
- Mỗi phần tử là một khoảng chờ đã có đủ hai mốc.
- Đơn vị phút theo lịch đã chọn.
- Không đưa tuổi hàng đợi chưa kết thúc hoặc dữ liệu thiếu vào bằng số 0.

Nếu cần giữ mã phiếu và trạng thái, danh sách các cấu trúc có thể phù hợp hơn danh sách số trần. Cách triển khai còn tùy nhu cầu và công cụ.

### 9.2. Context gom thông tin có quan hệ

Giả sử input có tên `voucher`, nhận context minh họa:

```feel
{
  voucherId: "PC-20",
  submissionVersion: 2,
  inputAmountVnd: 20000000,
  amountCheckStatus: "HOP_LE",
  validatedAmountVnd: 20000000,
  documentCheckStatus: "DU"
}
```

Biểu thức có thể tham chiếu:

```feel
voucher.validatedAmountVnd >= 20000000
```

Context trên là **giá trị của input voucher**, không phải một lệnh gán tên voucher bằng cú pháp lập trình khác.

Khi khai báo kiểu cấu trúc tương ứng trong mô hình, cần xác định kiểu và nghĩa của từng thành phần. Context có trường đặt tên không tự chứng minh mọi trường bắt buộc đã có hoặc đúng kiểu.

### 9.3. Nhóm theo đối tượng, không nhóm tùy tiện

Một cấu trúc phiếu nên giữ các giá trị cùng phiên bản. Không tạo một context trộn số tiền hiện tại với kết quả chứng từ quá khứ mà không có tham chiếu.

Đồng thời, không gộp mọi dữ liệu của toàn bộ hệ thống vào một context lớn chỉ để giảm số input. Cần biết decision thật sự cần phần nào và phần nào chỉ phục vụ truy vết.

## 10. Phân biệt null, false, số 0, chuỗi rỗng và danh sách rỗng

| Giá trị | Ý nghĩa dữ liệu | Không tự có nghĩa |
|---|---|---|
| `null` | Chưa có giá trị cụ thể ở vị trí đó | Đã thất bại, thiếu chứng từ hoặc không áp dụng |
| `false` | Boolean sai cho một câu hỏi đã định nghĩa | Chưa kiểm tra |
| `0` | Một giá trị số | Dữ liệu bị thiếu |
| `""` | Chuỗi không có ký tự | Boolean false hoặc kết quả chưa đánh giá |
| `[]` | Danh sách không có phần tử | Chưa thực hiện thu thập hoặc mọi dữ liệu đều đầy đủ |

Một hợp đồng có thể gán nghĩa nghiệp vụ cho null trong một trường cụ thể, nhưng phải ghi rõ và giữ nguyên nhân phù hợp. Không suy mọi null đều có cùng lý do.

Tên không tồn tại hoặc dữ liệu không đọc được cũng có thể tạo chẩn đoán/giá trị chưa xác định trong môi trường đánh giá. Cần kiểm tra theo công cụ và hợp đồng, không dùng chúng như một nhánh nghiệp vụ bình thường bằng suy đoán.

### 10.1. Ví dụ số tiền chưa hợp lệ

Với đầu vào 19.500.000,5 đồng:

- Giữ giá trị gốc hoặc biểu diễn nguồn theo hợp đồng.
- `amountCheckStatus` là KHONG_HOP_LE.
- Chưa có `validatedAmountVnd` hợp lệ.
- `documentCheckStatus` vẫn CHUA_KIEM_TRA nếu chưa thực hiện.
- Chưa có `requiredApproverRole`.

Không thay null của số tiền đã xác thực bằng 0, vì như vậy thêm một giá trị số khác và có thể làm rule dưới ngưỡng khớp sai.

### 10.2. Ví dụ chờ bằng 0 có thể là thật

Nếu phân công và bắt đầu thực tế đều lúc 09:00, chờ bằng 0 phút có căn cứ.

Nếu chưa có thời điểm bắt đầu, gán 0 là tạo dữ liệu giả. Cùng một con số nhưng khác nguồn và điều kiện, nên kết luận khác nhau.

## 11. Từ điển dữ liệu tối thiểu cho chọn cấp

| Tên đề xuất | Kiểu/miền | Khi có giá trị | Ý nghĩa |
|---|---|---|---|
| `voucherId` | string | Khi nhận biết phiếu | Khóa nghiệp vụ, không dùng số tiền làm khóa |
| `submissionVersion` | Số nguyên dương theo quy ước phiên bản | Mỗi lần gửi | Phân biệt dữ liệu được đánh giá |
| `inputAmountVnd` | number ở đầu vào số | Khi tiếp nhận được giá trị số | Có thể không hợp lệ về nghiệp vụ |
| `amountCheckStatus` | string theo tập mã | Theo tiến trình kiểm tra | Phân biệt chưa kiểm tra và kết quả |
| `validatedAmountVnd` | number, nguyên dương | Sau xác nhận hợp lệ | Giá trị được dùng cho ngưỡng |
| `documentCheckStatus` | string theo tập mã | Theo tiến trình kiểm tra | Đủ/thiếu/chưa kiểm tra/cần làm rõ |
| `requiredApproverRole` | string: TRUONG_BO_PHAN hoặc GIAM_DOC | Sau đủ điều kiện | Cấp phải nhận theo căn cứ |
| `assignedApproverRole` | string theo vai trò thực nhận | Khi phân công | Không đồng nhất với cấp đúng |
| `decisionModelVersion` | string hoặc định danh theo hợp đồng | Khi đánh giá | Phiên bản logic đã dùng |
| `assignedAt` | Thời điểm phù hợp | Khi vào hàng đợi | Mốc bắt đầu khoảng chờ |
| `reviewStartedAt` | Thời điểm phù hợp | Khi thực tế bắt đầu | Mốc kết thúc chờ |
| `decisionCompletedAt` | Thời điểm phù hợp | Khi hoàn tất quyết định | Không thay mốc bắt đầu |

Nếu nguồn giao tiếp gửi chuỗi số tiền, có thể cần thêm `inputAmountRaw` với kiểu chuỗi, cùng quy tắc đọc thành số. Không ghi mọi đầu vào luôn là number nếu thực tế còn phải kiểm tra định dạng.

Đây là cấu trúc logic để thảo luận, chưa quyết định bao nhiêu bảng cơ sở dữ liệu hoặc dịch vụ.

## 12. Dùng dữ liệu đã định nghĩa trong biểu thức

### 12.1. Kiểm tra miền số tiền

Với giá trị đã xác nhận là kiểu số, có thể kiểm tra nguyên dương bằng:

```feel
inputAmountVnd > 0 and floor(inputAmountVnd) = inputAmountVnd
```

Hàm floor ở đây dùng để **so sánh tính nguyên**, không dùng kết quả floor thay cho số tiền. Không làm tròn 19.500.000,5 đồng rồi chuyển vào `validatedAmountVnd`.

Biểu thức không tự xử lý mọi chuỗi hoặc null. Hợp đồng kiểu và đường làm rõ đầu vào phải có trước; không dựa vào một vế của and để mặc định mọi phép tính khác an toàn.

### 12.2. Chọn cấp sau đủ điều kiện

Nếu số tiền đã nguyên dương và chứng từ cùng bản đã đủ:

```feel
if validatedAmountVnd < 20000000
then "TRUONG_BO_PHAN"
else "GIAM_DOC"
```

Tên `validatedAmountVnd` làm rõ ý định hơn `a` hoặc `amount`. Tuy nhiên, điều kiện “chứng từ đã đủ” vẫn phải được tổ chức và kiểm chứng, không tự có chỉ nhờ tên biến.

Nếu chứng từ thiếu hoặc chưa rõ, chưa gọi phần chọn cấp để tạo vai trò. Không tính sẵn giám đốc cho phiếu đúng ngưỡng đang thiếu hồ sơ.

### 12.3. Quyết định không thay tác động quy trình

Đầu ra TRUONG_BO_PHAN/GIAM_DOC là vai trò được xác định. Phân công là một hành động sau đó. Người thực tế quyết định lại là thông tin khác.

Khi đặt tên tách các nghĩa này, có thể phát hiện:

- Quy tắc trả sai cấp.
- Kết quả đúng nhưng ánh xạ phân công sai.
- Phân công đúng nhưng người thực tế không đúng vai trò.
- Báo cáo dùng cấp cuối thay cho lần đầu.

Không đặt tất cả vào một trường `approvedBy` rồi mong người đọc tự biết giai đoạn.

## 13. Quy ước đo cũng cần kiểu và tên rõ

Bài dùng:

```text
Chờ tại hàng đợi duyệt
  = Thực tế bắt đầu xem xét
    − Thời điểm phân công/đưa vào hàng đợi

Tỷ lệ sai cấp
  = Phiếu đủ điều kiện sai ở lần phân công đầu
    / Phiếu đủ điều kiện đã có lần phân công đầu
    × 100%
```

Đủ điều kiện là số tiền nguyên dương và chứng từ đủ tại lúc liên quan. Sửa cấp không xóa sai đầu. Phiếu chưa đủ điều kiện bị phân công là lỗi đầu vào riêng, không đưa vào mẫu số sai cấp. Mẫu số bằng 0 thì chưa xác định.

Phiếu chưa bắt đầu báo tuổi hàng đợi tại chốt, không gán chờ bằng 0. Đã bắt đầu nhưng thiếu mốc báo thiếu dữ liệu. Hoàn tất quyết định không thay bắt đầu. Chuẩn bị/bổ sung ngoài hàng đợi cần phép đo riêng.

Ví dụ độc lập:

- 5 phiếu đủ điều kiện đã phân công, 1 sai lần đầu rồi sửa → sai cấp 20%.
- 3 phiếu có chờ 10, 20, 30 phút → trung bình 20 phút trên đúng 3.
- 1 chưa bắt đầu, tuổi hàng đợi 40 phút → báo riêng.
- 1 đã bắt đầu nhưng thiếu mốc → báo thiếu dữ liệu.

Tên `waitingMinutes` chỉ dành cho khoảng chờ tính được theo hai mốc. Một trường `queueAgeMinutesAtCutoff` có thể biểu diễn tuổi đang chờ; đây là đề xuất đặt tên để không trộn hai số đo.

Không dùng kiểu hoặc tên giống nhau để suy hai số có cùng nghĩa. Cả hai có thể là number theo phút nhưng mô tả hai trạng thái khác nhau.

## 14. Thực hành

Phần này chỉ chứa đề bài. Hãy hoàn thành trước khi đọc phần tự đối chiếu.

### Bài 1. Viết từ điển dữ liệu

Với các tên đang có:

- `amount`
- `valid`
- `docs`
- `approver`
- `time`
- `version`

Yêu cầu:

1. Nêu ít nhất hai cách hiểu có thể khác nhau.
2. Đề xuất tên cụ thể theo tình huống duyệt chi.
3. Ghi kiểu, đơn vị và miền nghiệp vụ.
4. Ghi khi nào có giá trị và nguồn tạo.
5. Phân biệt nhãn tiếng Việt với tên dùng trong biểu thức.

Không tự thêm quyền hoặc danh mục chứng từ.

### Bài 2. Kiểu đúng chưa chắc hợp lệ

Đánh giá:

| Ca | Giá trị | Kiểu/miền đang được người viết giả định |
|---|---|---|
| T01 | 0 | number nên số tiền hợp lệ |
| T02 | 19500000.5 | number nên làm tròn rồi coi hợp lệ |
| T03 | `"20000000"` | Chuỗi được coi như number không cần hợp đồng |
| T04 | `"false"` | Được dùng như Boolean false |
| T05 | `[]` | Được hiểu là chưa kiểm tra chứng từ |
| T06 | null | Được hiểu là thời gian chờ 0 phút |

Với mỗi ca, nêu vấn đề về kiểu, nghĩa hoặc trạng thái và cách làm rõ.

### Bài 3. Hoàn thiện hai lần gửi

Phiếu PC-20:

- Lần 1: số tiền 20.000.000 đồng hợp lệ, chứng từ thiếu.
- Lần 2: số tiền vẫn 20.000.000 đồng hợp lệ, chứng từ đủ sau kiểm tra lại.

Yêu cầu:

1. Viết dữ liệu tối thiểu của mỗi lần gửi với tên rõ.
2. Nêu giá trị hoặc trạng thái của cấp theo quy tắc.
3. Giải thích vì sao lần 1 chưa có giám đốc được chọn.
4. Nêu cách liên kết kết quả theo phiên bản.
5. Nêu vì sao không ghi đè bản 1 rồi coi hồ sơ đã luôn đủ.

### Bài 4. Phân biệt tên và khai báo

Giải thích:

1. `"GIAM_DOC"` khác `requiredApproverRole` thế nào?
2. Id mô hình khác tên biến FEEL thế nào?
3. Nhãn “Số tiền đã xác thực, VND” có tự khai báo kiểu không?
4. PositiveIntegerAmountVnd cần định nghĩa gì?
5. Có được viết `let amount = ...` theo JavaScript để khai báo biến FEEL không?
6. Khi đổi tên input, cần kiểm tra những nơi nào?

### Bài 5. Đọc phép đo

Dùng mẫu ở mục 13:

1. Tính tỷ lệ sai cấp và chờ trung bình.
2. Nêu tên/kiểu phù hợp cho tuổi hàng đợi và khoảng chờ kết thúc.
3. Phân biệt đã bắt đầu thiếu mốc với chưa bắt đầu.
4. Nếu có thêm phiếu thiếu chứng từ bị phân công, phân loại thế nào?
5. Nêu vì sao ràng buộc nguyên dương của số tiền không áp dụng máy móc cho thời gian chờ.

## 15. Tự đối chiếu

### Đối chiếu Bài 1

Các cặp tên ở mục 7 là một phương án. Quan trọng là giữ nghĩa:

- Giá trị nhập khác giá trị đã xác thực.
- Kết quả kiểm tra số tiền khác trạng thái sẵn sàng.
- Bộ tài liệu khác kết quả đánh giá đủ/thiếu.
- Vai trò cần nhận khác vai trò đã phân công và người quyết định.
- Mốc phân công khác bắt đầu và hoàn tất.
- Phiên bản phiếu khác phiên bản logic.

Mỗi tên cần kiểu, đơn vị, điều kiện có giá trị và nguồn. Không chỉ đổi tên dài hơn rồi giữ dữ liệu mơ hồ.

Nhãn dành cho người đọc và tên tham chiếu trong biểu thức có thể khác nhau nhưng cần ánh xạ rõ.

### Đối chiếu Bài 2

T01 là số nhưng không nguyên dương. T02 là số có phần thập phân, không được làm tròn để vượt kiểm tra.

T03 là chuỗi; cần hợp đồng đọc/chuyển và kiểm tra, không tự coi cùng kiểu number. T04 cũng là chuỗi, không phải Boolean.

T05 chỉ cho biết danh sách rỗng. Cần trạng thái hoặc bằng chứng để biết chưa kiểm tra hay đã kiểm tra không có mục. T06 chưa cho một khoảng chờ bằng 0; cần hai mốc hoặc kết luận dữ liệu còn thiếu/chưa kết thúc.

Không dùng kiểu hợp lệ về kỹ thuật để suy giá trị đúng nghiệp vụ. Cũng không thay trạng thái chưa biết bằng một giá trị tiện tính.

### Đối chiếu Bài 3

Lần 1 giữ mã PC-20, phiên bản 1, số tiền hợp lệ 20 triệu, chứng từ THIEU. Chưa có requiredApproverRole; theo hợp đồng có thể giữ giá trị chưa có và trạng thái cần bổ sung, không ghi sẵn GIAM_DOC.

Lần 2 có phiên bản 2, kết quả kiểm tra lại số tiền HOP_LE và chứng từ DU. Sau đủ điều kiện, requiredApproverRole là GIAM_DOC.

Các kết quả cần gắn phiên bản tương ứng. Không dùng chứng từ DU của bản 2 để giải thích việc chọn cấp ở bản 1. Ghi đè có thể che thứ tự và làm đánh giá sai quá khứ.

### Đối chiếu Bài 4

`"GIAM_DOC"` là một hằng chuỗi. `requiredApproverRole` là tên dùng để lấy giá trị đã được cung cấp trong ngữ cảnh.

Id nhận biết phần tử mô hình; tên biến được biểu thức tham chiếu. Không tự coi hai thứ giống nhau.

Nhãn chỉ hỗ trợ đọc. Kiểu cần được khai báo/ánh xạ trong mô hình và hợp đồng. PositiveIntegerAmountVnd cần nền number, đơn vị VND, miền nguyên dương và cách kiểm tra/đảm bảo phù hợp.

Không dùng cú pháp khai báo JavaScript như thể là FEEL. Khi đổi tên input, xem input mapping, biểu thức, đường dẫn context, bảng quyết định, đầu ra được tham chiếu và tài liệu/ca kiểm chứng liên quan.

### Đối chiếu Bài 5

Sai cấp là **1/5 = 20%**. Chờ trung bình là **20 phút** trên ba phiếu đủ hai mốc.

Cả tuổi hàng đợi và khoảng chờ có thể là number theo phút khi đã có quy ước, nhưng nên tách tên và nghĩa. Tuổi tại chốt chưa là khoảng chờ kết thúc.

Một phiếu đã bắt đầu thiếu mốc được báo thiếu dữ liệu, không coi là chưa bắt đầu. Một phiếu chưa bắt đầu có thể tính tuổi hàng đợi nếu biết mốc vào và mốc chốt.

Phiếu thiếu chứng từ bị phân công là lỗi kiểm soát đầu vào riêng, không vào mẫu số sai cấp. Cần giữ nó trong báo cáo phù hợp để không che lỗi.

Chờ bằng 0 có thể đúng khi bắt đầu ngay lúc phân công. Ràng buộc nguyên dương chỉ là quy tắc của số tiền trong tình huống, không phải quy tắc cho mọi trường number.

## 16. Chuyển hợp đồng dữ liệu thành nội dung có thể kiểm chứng

Trước khi đưa biểu thức vào mô hình, cần đối chiếu tên, kiểu, đơn vị, miền giá trị, nguồn và phiên bản. Sau đó kiểm tra ánh xạ thực tế: tên đúng có nhận đúng dữ liệu không, kiểu được khai báo có được áp dụng không và trạng thái được tạo dựa trên bằng chứng nào.

Một kiểu dữ liệu nghiệp vụ hữu ích không chỉ có tên. Một tên biến dễ hiểu không chỉ dài. Cả hai phải làm rõ giá trị đang mô tả điều gì và được phép dùng khi nào.

Hồ sơ BA nên giữ từ điển dữ liệu, định nghĩa kiểu, ví dụ hợp lệ/không hợp lệ, biểu thức sử dụng và các nơi cần cập nhật khi đổi tên hoặc cấu trúc. Nhờ đó, logic quyết định có nền dữ liệu rõ và kết quả có thể giải thích lại.
