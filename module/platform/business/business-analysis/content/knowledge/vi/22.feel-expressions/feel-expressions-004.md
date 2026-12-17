# Viết phép so sánh, phép toán và biểu thức điều kiện

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- nhận diện kiểu dữ liệu và viết phép so sánh FEEL rõ nghĩa;
- dùng toán tử số học, ngoặc và điều kiện để tính ra một giá trị trung gian;
- viết biểu thức `if ... then ... else ...` cho một quyết định đơn giản;
- phân biệt dữ liệu không hợp lệ, dữ liệu thiếu và dữ liệu đã đủ điều kiện;
- kiểm tra ngưỡng, biên, `null`, đơn vị tiền và thứ tự ưu tiên của toán tử;
- đọc một biểu thức FEEL trong literal expression hoặc ô điều kiện của bảng quyết định;
- tự thiết kế ca kiểm thử cho quy tắc phê duyệt, hoàn tiền, Fit-Gap, lựa chọn nhà cung cấp và đối soát sự kiện API.

FEEL là ngôn ngữ biểu thức trong DMN. Mục tiêu của nó là diễn đạt logic quyết định bằng cú pháp có thể đọc được bởi cả BA và người triển khai. Bài này tập trung vào phần lõi: so sánh, tính toán và rẽ nhánh. Cú pháp cụ thể của một engine vẫn cần được kiểm tra trên phiên bản engine mà dự án sử dụng.

## 2. Biểu thức FEEL được đánh giá như thế nào?

Một biểu thức nhận đầu vào, tính toán theo kiểu dữ liệu của đầu vào rồi trả về một giá trị. Giá trị đó có thể là số, chuỗi, ngày giờ, Boolean, danh sách, ngữ cảnh hoặc `null`. Trong quyết định, biểu thức thường tham chiếu đến tên đầu vào, tên quyết định phụ thuộc hoặc một biến trong ngữ cảnh.

Ví dụ đơn giản:

```feel
amount >= 20000000
```

Biểu thức trên trả về `true` hoặc `false` khi `amount` là số. Nó không có nghĩa là “chọn giám đốc” cho đến khi đầu ra của quyết định được gán rõ ràng:

```feel
if amount < 20000000 then "TRUONG_BO_PHAN" else "GIAM_DOC"
```

Không nên nhét nhiều hành động nghiệp vụ vào một biểu thức. FEEL tính ra giá trị; việc gửi thông báo, ghi log, chuyển trạng thái hay gọi API thuộc trách nhiệm của ứng dụng hoặc quy trình bao quanh quyết định.

Trong DMN 1.5, FEEL được định nghĩa với ngữ pháp và ngữ nghĩa đầy đủ, gồm biểu thức số học, so sánh và biểu thức `if`. Xem đặc tả chính thức tại [OMG DMN 1.5](https://www.omg.org/spec/DMN/1.5/PDF), phần FEEL (mục 10). Tài liệu của Red Hat cũng mô tả FEEL là ngôn ngữ biểu thức dùng trong logic quyết định và nhắc rằng engine có thể có phần mở rộng riêng: [Red Hat DMN models](https://docs.redhat.com/en/documentation/red_hat_process_automation_manager/7.9/html/developing_decision_services_in_red_hat_process_automation_manager/dmn-con_dmn-models).

## 3. Tên, hằng và kiểu dữ liệu

### 3.1. Tên đầu vào

Đặt tên thể hiện đúng ý nghĩa và kiểu dự kiến:

```feel
amount
hasRequiredDocuments
docsStatus
channel
locale
queueEntryMinutes
processingStartMinutes
```

Trong ví dụ, tên dùng dạng chữ không dấu để tránh phụ thuộc vào bộ công cụ. Nếu mô hình có tên chứa khoảng trắng hoặc từ khóa FEEL, hãy dùng quy tắc escape được engine hỗ trợ và ghi lại quy tắc đó trong tài liệu mô hình. Không đổi tên ngầm giữa bảng quyết định, literal expression và mã tích hợp.

### 3.2. Hằng số

```feel
42
900000
20000000
"FULL"
"MISSING"
true
false
null
```

Chuỗi cần đặt trong dấu ngoặc kép. `"20"` là chuỗi, còn `20` là số; hai giá trị này không nên được so sánh như nhau. Boolean phải viết `true` hoặc `false`, không dùng chuỗi `"true"` nếu đầu vào được khai báo là Boolean.

Với VND trong bài thực hành, coi số tiền là số nguyên dương theo đơn vị đồng. Không tự làm tròn số thập phân để biến một đầu vào sai thành hợp lệ. Nếu hệ thống nhận số tiền theo đơn vị khác, phải đổi đơn vị ở biên tích hợp và ghi rõ trong hợp đồng dữ liệu.

### 3.3. `null`, giá trị vắng và giá trị chưa biết

`null` biểu thị không có giá trị. Một engine có thể phân biệt trường không gửi, trường gửi `null`, lỗi chuyển kiểu và giá trị chưa biết ở tầng tích hợp. Bảng quyết định không được mặc nhiên xem mọi trường hợp đó là “đã đủ”. Hãy chuẩn hóa chúng ở đầu vào hoặc tạo nhánh riêng.

Ví dụ an toàn hơn là kiểm tra từng điều kiện theo thứ tự:

```feel
if amount = null then "SAI_TIEN"
else if not(amount instance of number) then "SAI_TIEN"
else if amount <= 0 then "SAI_TIEN"
else if floor(amount) != amount then "SAI_TIEN"
else "SO_NGUYEN_DUONG"
```

Cách viết này tránh phụ thuộc vào việc engine có đánh giá vế sau của `and` theo kiểu short-circuit hay không. Hàm `floor` là hàm chuẩn FEEL cho việc lấy phần nguyên trong các engine tuân thủ; vẫn cần chạy một ca kiểm thử trên engine cụ thể.

## 4. Phép so sánh

### 4.1. Toán tử cơ bản

| Toán tử | Ý nghĩa | Ví dụ |
|---|---|---|
| `=` | bằng | `docsStatus = "FULL"` |
| `!=` | khác | `channel != "WEB"` |
| `<` | nhỏ hơn | `amount < 20000000` |
| `<=` | nhỏ hơn hoặc bằng | `score <= 100` |
| `>` | lớn hơn | `waitMinutes > 30` |
| `>=` | lớn hơn hoặc bằng | `amount >= 20000000` |

Ngưỡng “dưới 20 triệu” phải dùng `< 20000000`; ngưỡng “từ 20 triệu” phải dùng `>= 20000000`. Hai điều kiện này bao phủ đúng số `20000000` mà không chồng lấn.

```feel
if amount < 20000000 then "TRUONG_BO_PHAN" else "GIAM_DOC"
```

Kết quả với `19999999` là `"TRUONG_BO_PHAN"`; với `20000000` là `"GIAM_DOC"`. Không thay `>=` bằng `>` nếu nghiệp vụ nói “từ”.

### 4.2. So sánh chuỗi và Boolean

So sánh chuỗi cần thống nhất chữ hoa, chữ thường và mã hóa trước khi vào quyết định:

```feel
docsStatus = "MISSING"
locale = "VI"
```

`"FULL"` và `"full"` thường là hai chuỗi khác nhau. Nếu muốn không phân biệt hoa thường, hãy chuẩn hóa ở bước tích hợp hoặc dùng hàm chuẩn hóa được engine hỗ trợ; đừng sửa ngầm điều kiện ở từng dòng.

Không viết điều kiện Boolean thừa dấu so sánh:

```feel
hasRequiredDocuments
```

thường rõ hơn:

```feel
hasRequiredDocuments = true
```

Tuy vậy, nếu đầu vào có thể `null`, cần quy ước rõ `null` là lỗi, chưa biết hay `false` trước khi dùng như Boolean.

### 4.3. Khoảng và biên

FEEL có thể diễn đạt khoảng bằng cú pháp phạm vi trong các ngữ cảnh hỗ trợ phạm vi. Ví dụ minh họa:

```feel
amount in [0..20000000)
```

Ký hiệu `[` và `]` chỉ biên đóng; `(` và `)` chỉ biên mở. Biểu thức trên bao gồm `0`, loại `20000000`. Khi biểu diễn ngưỡng phê duyệt, hai điều kiện tường minh thường dễ rà soát hơn:

```feel
amount < 20000000
amount >= 20000000
```

Không dùng khoảng để che khuất trường hợp `null`, số âm hoặc số thập phân. Kiểm tra tính hợp lệ trước, sau đó mới phân loại khoảng.

## 5. Toán tử logic và thứ tự ưu tiên

Các toán tử thường gặp:

```feel
amount > 0 and docsStatus = "FULL"
channel = "API" or channel = "WEB"
not(hasRequiredDocuments)
```

Khi có nhiều toán tử, luôn dùng ngoặc nếu người đọc phải suy luận thứ tự:

```feel
(amount > 0 and floor(amount) = amount) and docsStatus = "FULL"
```

Một lỗi thường gặp là viết điều kiện có vẻ giống ngôn ngữ tự nhiên nhưng lại không phải FEEL:

```feel
amount >= 20000000 and < 50000000
```

Phải lặp lại tên biến:

```feel
amount >= 20000000 and amount < 50000000
```

Tách điều kiện thành các giá trị trung gian cũng giúp kiểm thử. Một FEEL context dùng cặp tên–giá trị với dấu `:`, không dùng phép gán `:=`:

```feel
{
  isPositiveInteger:
    if amount = null then false
    else if not(amount instance of number) then false
    else if amount <= 0 then false
    else floor(amount) = amount,
  isFullDocument: docsStatus = "FULL"
}
```

Context trả về một cấu trúc có hai trường. Nếu chỉ cần một Boolean, có thể lấy trường của context hoặc tạo một quyết định phụ có tên. Tham khảo cú pháp tại [Camunda FEEL context expressions](https://docs.camunda.io/docs/next/components/modeler/feel/language-guide/feel-context-expressions/).

FEEL có logic ba giá trị: `true`, `false`, `null`. Ví dụ `true and null` cho `null`, `false and null` cho `false`, `true or null` cho `true`, còn `false or null` cho `null`. `not` là hàm, viết `not(true)`, không viết `!true` hoặc `not true`. Không xem một kết quả `null` là bằng chứng điều kiện nghiệp vụ đã đạt. Xem [Camunda Boolean expressions](https://docs.camunda.io/docs/components/modeler/feel/language-guide/feel-boolean-expressions/) và [Boolean functions](https://docs.camunda.io/docs/components/modeler/feel/builtin-functions/feel-built-in-functions-boolean/).

Trong ô input entry của bảng quyết định, dùng unary test đúng ngữ cảnh. Không dán nhiều biểu thức hoặc cú pháp gán của ngôn ngữ khác vào một ô.

## 6. Phép toán số học

### 6.1. Toán tử và ngoặc

| Toán tử | Ý nghĩa | Ví dụ |
|---|---|---|
| `+` | cộng | `refundA + refundB` |
| `-` | trừ | `orderTotal - refundA` |
| `*` | nhân | `unitPrice * quantity` |
| `/` | chia | `total / count` |
| `-x` | đổi dấu | `-adjustment` |

Phép nhân và chia được thực hiện trước cộng và trừ; ngoặc làm rõ ý định:

```feel
(orderTotal - refundA - refundB) / orderTotal
```

Không chia cho `0`. Nếu `count` có thể bằng `0`, rẽ nhánh trước:

```feel
if count = 0 then null else total / count
```

Nếu đơn vị hoặc độ chính xác quan trọng, hãy ghi trong tên hoặc hợp đồng. `amountVnd` khác `amountMillionVnd`; không để FEEL đoán đơn vị.

### 6.2. Ví dụ hoàn tiền giả lập

Đơn hàng giả lập có tổng `900000` đồng, hoàn lần một `300000` đồng và hoàn lần hai `200000` đồng. Số tiền còn lại là:

```feel
900000 - 300000 - 200000
```

Kết quả là `400000` đồng. Nếu hệ thống nhận thêm yêu cầu thứ hai trùng với yêu cầu đã ghi nhận, cần tách kiểm tra trùng khỏi phép cộng:

```feel
if duplicateRequest = true then
  {result: "BO_QUA_YEU_CAU_TRUNG", balance: orderTotal - refundA - refundB}
else
  {result: "CAN_KIEM_TRA_YEU_CAU_MOI", balance: null}
```

Trong đoạn trên, hai lần hoàn gốc đã được ghi nhận với hai mã khác nhau; bản gửi lại dùng đúng mã của lần hoàn thứ hai. Cờ `duplicateRequest` phải được xác định từ mã yêu cầu đã lưu, không suy ra chỉ vì hai khoản tiền bằng nhau. Bản trùng giữ nguyên số dư `400000`; nhánh yêu cầu mới chưa có đủ dữ kiện để tính số dư nên trả một context cùng cấu trúc với `balance: null`. Đây là logic minh họa cho dữ liệu học tập, không phải chính sách hoàn tiền đã được phê duyệt. Cần xác định thêm khóa idempotency, thời điểm ghi nhận và cách xử lý hai yêu cầu đến đồng thời trước khi triển khai.

## 7. Biểu thức điều kiện `if ... then ... else ...`

### 7.1. Cấu trúc bắt buộc

Cấu trúc cơ bản:

```feel
if điều_kiện then giá_trị_khi_đúng else giá_trị_khi_sai
```

`else` là thành phần bắt buộc của cú pháp biểu thức này và xác định giá trị của nhánh còn lại. Chỉ điều kiện đánh giá thành `true` mới chọn nhánh `then`; vì dữ liệu thiếu có thể dẫn đến `null`, đừng mặc nhiên hiểu nhánh `else` là đã xác nhận điều kiện đối lập. Tham khảo [Camunda FEEL control flow](https://docs.camunda.io/docs/components/modeler/feel/language-guide/feel-control-flow/). Ví dụ:

```feel
if score >= 80 then "DAT" else "CHUA_DAT"
```

Hai nhánh nên trả về cùng một kiểu hoặc một hợp đồng kiểu đã được quyết định rõ. Đừng để nhánh đúng trả về chuỗi còn nhánh sai trả về số nếu hệ thống tiêu thụ đầu ra không có quy ước chuyển kiểu.

### 7.2. Nhiều nhánh và thứ tự kiểm tra

Có thể lồng `if` để kiểm tra từ điều kiện nền tảng đến điều kiện nghiệp vụ:

```feel
if amount = null then "SAI_TIEN"
else if not(amount instance of number) then "SAI_TIEN"
else if amount <= 0 then "SAI_TIEN"
else if floor(amount) != amount then "SAI_TIEN"
else if docsStatus = "MISSING" then "BO_SUNG_CHUNG_TU"
else if docsStatus = "FULL" then "DU_DIEU_KIEN"
else "CAN_XAC_MINH_CHUNG_TU"
```

Trong ví dụ này, phiếu sai số tiền không được đi tiếp đến bước chứng từ; phiếu hợp lệ nhưng thiếu chứng từ được trả lại trước khi chọn cấp duyệt; trạng thái khác `FULL` được coi là cần xác minh, không tự coi là đủ.

Nếu biểu thức lồng quá sâu, tách thành các quyết định phụ:

```text
D1 Kết quả tiếp nhận → D2 Cấp duyệt → D3 Mẫu thông báo
```

D2 chỉ được gọi khi D1 trả về `DU_DIEU_KIEN`. Tách quyết định làm rõ đầu ra trung gian và giúp kiểm thử biên, thay vì biến một biểu thức rất dài thành một “bảng đen”.

### 7.3. Chọn cấp duyệt theo ngưỡng

Sau khi đã có phiếu hợp lệ và đủ chứng từ:

```feel
if amount < 20000000 then "TRUONG_BO_PHAN" else "GIAM_DOC"
```

Không đưa kiểm tra chứng từ vào cùng biểu thức nếu quyết định phụ trách cấp duyệt được gọi sau D1. Nếu vẫn cần một biểu thức độc lập:

```feel
if intakeResult = "DU_DIEU_KIEN" then
  (if amount < 20000000 then "TRUONG_BO_PHAN" else "GIAM_DOC")
else null
```

`null` ở đây có nghĩa là “không chọn cấp duyệt vì chưa đủ điều kiện”, không có nghĩa là “đã được duyệt”. Ứng dụng phải phân biệt hai trạng thái đó.

## 8. Bài thực hành xuyên suốt: tiếp nhận phiếu và đo kết quả

### 8.1. Dữ liệu giả lập

Dùng các bản ghi sau để luyện tập. Đây là dữ liệu giả lập, không đại diện cho quy chế thật:

| Mã phiếu | `amount` | `docsStatus` | `queueEntryMinutes` | `processingStartMinutes` | Cấp đầu tiên |
|---|---:|---|---:|---:|---|
| P01 | `15000000` | `FULL` | 480 | 510 | trưởng bộ phận |
| P02 | `20000000` | `FULL` | 490 | 525 | trưởng bộ phận |
| P03 | `12000000` | `MISSING` | `null` | `null` | chưa chọn |
| P04 | `-100` | `FULL` | `null` | `null` | chưa chọn |
| P05 | `25000000` | `FULL` | 510 | 540 | giám đốc |
| P06 | `12500000.50` | `FULL` | `null` | `null` | chưa chọn |

Hai trường phút giả định cùng ngày, cùng múi giờ, đếm từ 00:00. Chúng ghi lúc vào hàng đợi cấp duyệt sau khi đủ điều kiện và lúc cấp duyệt bắt đầu xử lý; thời điểm phê duyệt xong là mốc khác. Phiếu chưa qua tiếp nhận có `null` ở hai trường này. Trong dữ liệu ví dụ, `FULL` là chứng từ đã được xác minh đầy đủ, không chỉ là có tệp tải lên.

Theo quy ước bài học, `P02` phải đến giám đốc vì đúng ngưỡng `20000000`. `P03` phải trả lại bổ sung chứng từ trước khi chọn cấp. `P04` và `P06` không hợp lệ vì lần lượt là số âm và số thập phân.

### 8.2. Biểu thức tiếp nhận

Một literal expression có thể viết như sau:

```feel
if amount = null then "SAI_TIEN"
else if not(amount instance of number) then "SAI_TIEN"
else if amount <= 0 then "SAI_TIEN"
else if floor(amount) != amount then "SAI_TIEN"
else if docsStatus = "MISSING" then "BO_SUNG_CHUNG_TU"
else if docsStatus = "FULL" then "DU_DIEU_KIEN"
else "CAN_XAC_MINH_CHUNG_TU"
```

Các nhánh kiểm thử tối thiểu:

| Đầu vào | Kết quả mong đợi |
|---|---|
| `amount = null`, `docsStatus = "FULL"` | `SAI_TIEN` |
| `amount = -100`, `docsStatus = "FULL"` | `SAI_TIEN` |
| `amount = 12500000.50`, `docsStatus = "FULL"` | `SAI_TIEN` |
| `amount = 12000000`, `docsStatus = "MISSING"` | `BO_SUNG_CHUNG_TU` |
| `amount = 12000000`, `docsStatus = "UNKNOWN"` | `CAN_XAC_MINH_CHUNG_TU` |
| `amount = 15000000`, `docsStatus = "FULL"` | `DU_DIEU_KIEN` |

### 8.3. Biểu thức chọn cấp và thời gian chờ

Với kết quả `DU_DIEU_KIEN`, chọn cấp:

```feel
if intakeResult = "DU_DIEU_KIEN" then
  (if amount < 20000000 then "TRUONG_BO_PHAN" else "GIAM_DOC")
else null
```

Thời gian xử lý đã bắt đầu, tính theo phút trong dữ liệu giả lập:

```feel
processingStartMinutes - queueEntryMinutes
```

`P01` chờ `30` phút; `P02` chờ `35` phút. Không tính phiếu còn bị trả lại như thể đã chờ ở cấp duyệt. Nếu cần đo tuổi hàng đợi chưa xử lý, dùng mốc báo cáo trừ thời điểm vào hàng đợi, không gán thời gian chờ bằng `0`.

### 8.4. Tỷ lệ sai cấp

Định nghĩa giả lập:

```text
Tỷ lệ sai cấp = số phiếu hợp lệ, đủ chứng từ bị định tuyến sai ngay lần đầu
              / số phiếu hợp lệ, đủ chứng từ được định tuyến lần đầu × 100%
```

Xét một tập đo giả lập riêng gồm bốn phiếu hợp lệ và đủ chứng từ, có một phiếu bị định tuyến sai lần đầu; không cộng các phiếu của tập này vào bảng P01–P06. Biểu thức số học là:

```feel
1 / 4 * 100
```

kết quả `25`. Phiếu thiếu chứng từ là lỗi tiếp nhận khác và không đưa vào mẫu số này. Việc sửa cấp sau đó không xóa lỗi “sai ngay lần đầu”. Không tuyên bố tỷ lệ cải thiện nếu chưa có đường cơ sở, khoảng thời gian và định nghĩa cùng nhau.

## 9. Các bài thực hành khác

### 9.1. Fit-Gap giữa hai phương án CRM

Bài này dùng hai phương án CRM giả lập, gọi là `CRM_A` và `CRM_B`. Không suy ra tính năng thực tế của bất kỳ nhà cung cấp nào.

Cho mỗi yêu cầu `r`, có các Boolean:

```feel
fitA
fitB
isMandatory
```

Quy tắc phân loại một yêu cầu:

```feel
if fitA = true and fitB = true then "CA_HAI_PHU_HOP"
else if fitA = true and fitB = false then "CHI_A_PHU_HOP"
else if fitA = false and fitB = true then "CHI_B_PHU_HOP"
else if isMandatory = true then "GAP_BAT_BUOC_CA_HAI"
else "GAP_KHONG_BAT_BUOC_CA_HAI"
```

Hãy kiểm tra cả bốn tổ hợp `fitA/fitB` và tách yêu cầu bắt buộc khỏi yêu cầu tùy chọn. Đoạn trên có hợp đồng đầu vào: cả ba trường là Boolean đã có bằng chứng, không chứa `null` hoặc mã lạ. Không gộp “không có bằng chứng” với `false`; nếu thiếu dữ liệu, trả `CAN_XAC_MINH` ở một quyết định kiểm tra đầu vào trước khi dùng biểu thức này.

### 9.2. Lựa chọn nhà cung cấp

Dùng ba hồ sơ độc lập với bài Fit-Gap: `NCC_1`, `NCC_2`, `NCC_3`. Mỗi hồ sơ có:

```feel
provenEligible
score
```

Dữ liệu giả lập riêng cho bài này:

| Hồ sơ | `provenEligible` | `score` sau khi qua điều kiện |
|---|---|---:|
| NCC_1 | `true` | `82` |
| NCC_2 | `null` — chưa có đủ bằng chứng | chưa chấm |
| NCC_3 | `true` | `74` |

`provenEligible` được chuẩn hóa thành Boolean hoặc `null` bởi bước kiểm tra bằng chứng. Chỉ trạng thái đúng `true` mới cho phép vào nhánh đánh giá điểm. Dùng kiểm tra dương thay vì coi mọi thứ “khác false” là đã đạt:

```feel
if provenEligible = true then
  (if score = null then "CHUA_CO_DIEM"
   else if not(score instance of number) then "SAI_DIEM"
   else if score < 0 or score > 100 then "SAI_DIEM"
   else if score >= 80 then "UU_TIEN_CAO"
   else if score >= 60 then "CAN_DANH_GIA_THEM"
   else "UU_TIEN_THAP")
else "LOAI_TRUOC_KHI_CHAM"
```

Với dữ liệu này: NCC_1 thuộc `UU_TIEN_CAO`; NCC_2 bị loại trước khi chấm nên không được điền `0` để tham gia xếp hạng; NCC_3 thuộc `CAN_DANH_GIA_THEM`. Biểu thức phân loại điểm đã được tính ở bước cho phép chấm, không tự tạo bằng chứng đủ điều kiện.

Nếu `provenEligible = null`, không tự đổi thành `true`. Điểm số chỉ có ý nghĩa sau bước kiểm tra điều kiện. Ngưỡng `80` và `60` là số liệu giả lập cho bài học, không phải tiêu chí đấu thầu.

### 9.3. Đối soát sự kiện API giao hàng

Đối soát theo mã vận đơn và mã sự kiện. Dữ liệu giả lập có thể có sự kiện đến sai thứ tự, gửi trùng hoặc thất lạc. Các trường tối thiểu:

```feel
waybillId
eventId
sequenceNo
lastSequenceNo
seenEventIds
```

Giả định bổ sung cho bài học: mỗi vận đơn có dãy số thứ tự nguyên liên tiếp; `lastSequenceNo` là số cuối của đoạn đã đối soát liên tục; `seenEventIds` chỉ chứa mã đã nhận cho đúng vận đơn đang xét. Không dùng số thứ tự ở thời điểm tiếp nhận làm thứ tự nghiệp vụ.

Một biểu thức phân loại minh họa cho bản ghi đã có:

```feel
if waybillId = null or eventId = null then "THIEU_MA_DOI_SOAT"
else if list contains(seenEventIds, eventId) then "GUI_TRUNG"
else if sequenceNo <= lastSequenceNo then "DEN_MUON_HOAC_SAI_THU_TU"
else if sequenceNo > lastSequenceNo + 1 then "CO_KHOANG_TRONG_CAN_DOI_SOAT"
else "TIEP_THEO_LIEN_TUC"
```

Hợp đồng đầu vào của đoạn này yêu cầu `sequenceNo`, `lastSequenceNo` là số nguyên hợp lệ và `seenEventIds` là danh sách; dữ liệu sai kiểu phải bị từ chối trước. Khóa kiểm tra trùng là cặp `(waybillId, eventId)`. `list contains` dùng trên danh sách mã của chính vận đơn đó.

Ví dụ giả lập: với vận đơn `WB001`, đã có `E1` số thứ tự `1`, nhận `E3` số `3` thì còn khoảng trống ở `2`; nhận lại `E3` là gửi trùng. Khi `E2` số `2` đến sau `E3`, bộ đối soát có thể khép khoảng trống rồi tính lại đoạn liên tục. Không đẩy `lastSequenceNo` lên `3` chỉ vì thấy `E3`. Muốn xác định một bản ghi cụ thể đã đến muộn so với thứ tự tiếp nhận, phải lưu thêm lịch sử nhận hoặc trạng thái bản ghi đang chờ.

Khoảng trống chưa chứng minh sự kiện thất lạc: `E2` có thể đến muộn. Muốn kết luận nghi thất lạc cần mốc đối chiếu hoặc thời hạn chờ đã được thống nhất. Một sự kiện mất hoàn toàn không có bản ghi để biểu thức đầu vào xử lý; phải đối chiếu danh sách kỳ vọng với danh sách nhận theo mã vận đơn và mã sự kiện. Nếu API không bảo đảm số thứ tự liên tiếp, dùng danh sách kỳ vọng hoặc nguồn phát có thẩm quyền thay cho suy luận bằng `+ 1`.

## 10. Viết điều kiện trong bảng quyết định

Trong ô điều kiện của bảng quyết định, thường dùng unary test thay vì một biểu thức `if` đầy đủ. Ví dụ bảng cấp duyệt dưới đây chỉ được đánh giá sau quyết định tiếp nhận trả `DU_DIEU_KIEN`; do đó miền đầu vào đã là số nguyên dương và đủ chứng từ:

| Input expression: `amount` | Output expression: cấp duyệt |
|---|---|
| `< 20000000` | `"TRUONG_BO_PHAN"` |
| `>= 20000000` | `"GIAM_DOC"` |

Ở cột input, `< 20000000` là phép thử trên giá trị input expression `amount`. Ở literal expression đầy đủ, phải viết `amount < 20000000`. Ở output, chuỗi cần có dấu ngoặc kép.

Hai dòng không chồng lấn và phủ toàn miền đầu vào đã được chấp nhận, phù hợp với hit policy `U` (Unique). Không thêm một dòng `-` trả `SAI_TIEN` vào chính bảng này: `-` khớp mọi giá trị và sẽ chồng lên cả hai dòng. Dấu `-` trong input entry của bảng có nghĩa “không quan tâm”; nó không phải một biểu thức độc lập dùng ở mọi nơi.

Khi chính sách thay đổi ngưỡng, hãy cập nhật một nơi có chủ sở hữu và kiểm thử lại các điểm `19999999`, `20000000`, `20000001`. Nếu dùng literal expression, ghi phiên bản quy tắc và đầu ra kỳ vọng trong ca kiểm thử.

## 11. Kiểm thử biểu thức

### 11.1. Ma trận ca kiểm thử

Một ca kiểm thử nên ghi đầu vào, biểu thức/phiên bản, đầu ra mong đợi và kết quả thực tế:

| Mã | Mục tiêu | Đầu vào | Kết quả mong đợi |
|---|---|---|---|
| T01 | số nguyên dương nhỏ ngưỡng | `15000000`, `FULL` | trưởng bộ phận |
| T02 | đúng ngưỡng | `20000000`, `FULL` | giám đốc |
| T03 | thiếu chứng từ | `12000000`, `MISSING` | trả bổ sung, chưa chọn cấp |
| T04 | số âm | `-100`, `FULL` | sai tiền |
| T05 | số thập phân | `12500000.50`, `FULL` | sai tiền |
| T06 | hoàn tiền | `900000, 300000, 200000` | còn `400000` |
| T07 | yêu cầu hoàn trùng | `duplicateRequest = true` | bỏ qua yêu cầu trùng |
| T08 | CRM cả hai phù hợp | `fitA=true, fitB=true` | cả hai phù hợp |
| T09 | hồ sơ chưa đủ điều kiện | `provenEligible=false` | loại trước khi chấm |
| T10 | sự kiện đã thấy | `eventId` nằm trong danh sách | gửi trùng |
| T11 | sự kiện chưa thấy nhưng số thứ tự lùi | `sequenceNo <= lastSequenceNo` | đến muộn hoặc sai thứ tự |

### 11.2. Kiểm tra lỗi kiểu và biên

Ít nhất phải thử:

- `null`, trường không gửi và chuỗi rỗng nếu đầu vào có thể xuất hiện;
- `0`, `-1`, số thập phân rất nhỏ và số rất lớn;
- đúng mọi ngưỡng: `19999999`, `20000000`, `20000001`;
- chuỗi khác chữ hoa/thường và mã không nằm trong danh mục;
- danh sách rỗng, phần tử trùng và `eventId` không tồn tại;
- chia cho `0` và số lượng đếm bằng `0`;
- hai điều kiện cùng đúng trong bảng có hit policy duy nhất.

Đừng chỉ kiểm tra một ví dụ trả về `true`. Một biểu thức đúng phải có kết quả ổn định ở cả miền hợp lệ và miền bị từ chối.

## 12. Bài tập

### Bài 1 — Kiểm tra đầu vào tiền và chứng từ

Viết một biểu thức hoặc hai quyết định phụ cho sáu bản ghi P01–P06. Yêu cầu:

1. loại số tiền không phải số nguyên dương;
2. với số tiền hợp lệ nhưng `docsStatus = "MISSING"`, trả `BO_SUNG_CHUNG_TU`;
3. với `docsStatus = "UNKNOWN"`, trả `CAN_XAC_MINH_CHUNG_TU`;
4. chỉ trả `DU_DIEU_KIEN` khi số tiền hợp lệ và chứng từ `FULL`.

### Bài 2 — Chọn cấp và kiểm tra biên

Dùng đầu ra Bài 1 để viết biểu thức cấp duyệt. Chứng minh bằng ba ca `19999999`, `20000000`, `20000001` rằng đúng ngưỡng được chuyển cho giám đốc. Nêu vì sao phiếu `BO_SUNG_CHUNG_TU` không được gọi biểu thức chọn cấp.

### Bài 3 — Thời gian chờ và tỷ lệ sai cấp

Tính thời gian chờ của P01 và P02 từ hai trường phút trong bảng. Giả sử có bốn phiếu hợp lệ, đủ chứng từ, trong đó một phiếu bị định tuyến sai lần đầu. Tính tỷ lệ sai cấp. Viết rõ mẫu số và giải thích vì sao P03 không được đưa vào mẫu số.

### Bài 4 — Hoàn tiền trùng

Tính số tiền còn lại của đơn hàng `900000` sau hai lần hoàn `300000` và `200000`. Viết điều kiện để yêu cầu thứ hai bị bỏ qua khi khóa idempotency đã tồn tại. Nêu thêm một dữ kiện cần có để xử lý hai yêu cầu đến đồng thời.

### Bài 5 — Fit-Gap, nhà cung cấp và API

1. Với hai CRM, phân loại bốn tổ hợp `fitA`, `fitB` và tách yêu cầu bắt buộc.
2. Với ba hồ sơ NCC_1, NCC_2, NCC_3, chỉ cho `provenEligible = true` đi vào nhánh điểm. Tính kết quả từng hồ sơ và giải thích vì sao NCC_2 không có điểm.
3. Viết điều kiện nhận diện thiếu mã đối soát, gửi trùng, sự kiện đến muộn và khoảng trống số thứ tự. Giải thích vì sao khoảng trống chưa đủ kết luận thất lạc; nêu cách đối chiếu khi sự kiện mất hoàn toàn không có bản ghi.

## 13. Tự đối chiếu đáp án

### Đáp án Bài 1

Có thể dùng biểu thức lồng sau:

```feel
if amount = null then "SAI_TIEN"
else if not(amount instance of number) then "SAI_TIEN"
else if amount <= 0 then "SAI_TIEN"
else if floor(amount) != amount then "SAI_TIEN"
else if docsStatus = "MISSING" then "BO_SUNG_CHUNG_TU"
else if docsStatus = "UNKNOWN" then "CAN_XAC_MINH_CHUNG_TU"
else if docsStatus = "FULL" then "DU_DIEU_KIEN"
else "CAN_XAC_MINH_CHUNG_TU"
```

Kết quả lần lượt: P01 `DU_DIEU_KIEN`, P02 `DU_DIEU_KIEN`, P03 `BO_SUNG_CHUNG_TU`, P04 `SAI_TIEN`, P05 `DU_DIEU_KIEN`, P06 `SAI_TIEN`.

### Đáp án Bài 2

```feel
if intakeResult = "DU_DIEU_KIEN" then
  (if amount < 20000000 then "TRUONG_BO_PHAN" else "GIAM_DOC")
else null
```

`19999999` vào trưởng bộ phận; `20000000` và `20000001` vào giám đốc. `BO_SUNG_CHUNG_TU` không được gọi quyết định cấp vì điều kiện gọi là `intakeResult = "DU_DIEU_KIEN"`.

### Đáp án Bài 3

P01: `510 - 480 = 30` phút. P02: `525 - 490 = 35` phút. Tỷ lệ sai cấp là `1 / 4 * 100 = 25%`. P03 bị loại ở bước chứng từ nên không phải phiếu hợp lệ, đủ chứng từ được định tuyến.

### Đáp án Bài 4

```feel
900000 - 300000 - 200000
```

cho `400000`. Điều kiện tối thiểu là:

```feel
if duplicateRequest = true then "BO_QUA_YEU_CAU_TRUNG"
else "TIEP_TUC_XU_LY"
```

Để xử lý đồng thời, cần một cơ chế khóa hoặc thao tác ghi có tính nguyên tử dựa trên khóa idempotency; FEEL tự nó không cung cấp cơ chế khóa giao dịch.

### Đáp án Bài 5

Với Fit-Gap, hai cờ `true` cho kết quả `CA_HAI_PHU_HOP`; chỉ một cờ `true` cho phương án tương ứng; cả hai `false` được tách theo `isMandatory`. Với nhà cung cấp, `provenEligible = false` hoặc `null` không được đi vào nhánh điểm số. NCC_1 cho `UU_TIEN_CAO`, NCC_2 cho `LOAI_TRUOC_KHI_CHAM`, NCC_3 cho `CAN_DANH_GIA_THEM`. Với API, kiểm tra mã thiếu, trùng theo cặp mã vận đơn–mã sự kiện, số thứ tự đã qua, khoảng trống rồi mới nhận diện bản ghi tiếp theo liên tục. Giữ bản ghi đến sớm và khép khoảng trống khi bản ghi trước đến muộn. Sự kiện mất hoàn toàn cần đối chiếu danh sách kỳ vọng và mốc chờ; khoảng trống đơn lẻ chưa chứng minh thất lạc.

## 14. Lỗi thường gặp và cách sửa

1. **Dùng `>` cho điều kiện “từ 20 triệu”.** Sửa thành `>= 20000000` và thử đúng điểm biên.
2. **Làm tròn số thập phân trước khi kiểm tra.** Kiểm tra số nguyên dương trước; không biến `12500000.50` thành số hợp lệ.
3. **Gộp thiếu chứng từ vào sai tiền.** Hai kết quả cần hành động khác nhau: sửa dữ liệu tiền hoặc bổ sung hồ sơ.
4. **Chọn cấp duyệt trước khi kiểm tra chứng từ.** Gọi quyết định cấp chỉ sau `DU_DIEU_KIEN`.
5. **Quên `else`.** Một biểu thức không có nhánh sai khiến đầu ra không xác định hoặc không hợp lệ.
6. **Trộn chuỗi và số.** `"20000000"` không thay thế cho `20000000` trong phép so sánh số.
7. **Dựa vào thứ tự ngầm của `and` và `or`.** Dùng ngoặc hoặc tách quyết định để tránh đọc sai.
8. **Chia cho số đếm bằng không.** Kiểm tra `count = 0` trước khi chia.
9. **Dùng `null` như một quyết định nghiệp vụ.** Ghi rõ `null` là chưa có kết quả, không phải tự động từ chối hay phê duyệt.
10. **Chấm điểm nhà cung cấp trước khi kiểm tra điều kiện.** Loại hồ sơ chưa chứng minh đủ điều kiện trước, rồi mới xếp hạng.
11. **Đánh đồng gửi trùng với sai thứ tự API.** Kiểm tra id sự kiện đã thấy và số thứ tự là hai điều kiện khác nhau.
12. **Cho rằng ít dòng bảng hơn là đúng hơn.** Phải chứng minh đầu ra tương đương trên miền hợp lệ, miền lỗi, ngưỡng và trường hợp thiếu dữ liệu.

Một biểu thức FEEL tốt làm lộ rõ kiểu dữ liệu, ngưỡng, đơn vị và đầu ra. Khi một điều kiện trở nên khó đọc hoặc khó kiểm thử, hãy tách nó thành quyết định phụ có tên, hợp đồng đầu vào và bộ ca kiểm thử riêng.