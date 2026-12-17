# Xử lý null, dữ liệu thiếu và kết quả không xác định

## 1. Mục tiêu và phạm vi

Sau bài học, bạn có thể:

- phân biệt trường không được gửi, `null`, chuỗi rỗng, số không, `false`, sai kiểu và trạng thái nghiệp vụ chưa biết;
- dự đoán tác động của `null` lên so sánh, toán tử logic và nhánh `if ... then ... else ...`;
- thiết kế hợp đồng đầu vào và đầu ra để một giá trị thiếu không tự biến thành quyết định có lợi hoặc bất lợi;
- viết quyết định tiếp nhận phiếu theo thứ tự số tiền → chứng từ → cấp duyệt;
- giữ nguyên ý nghĩa “chưa biết” khi tính số dư, đo thời gian chờ, tính tỷ lệ sai cấp và đối soát sự kiện API;
- xây dựng bộ ca kiểm thử có cả dữ liệu hợp lệ, dữ liệu thiếu và dữ liệu lỗi.

Trong công việc BA, câu hỏi không chỉ là “biểu thức có chạy không?”. Cần biết kết quả có đủ căn cứ để sử dụng hay chưa. Một số tiền chưa nhận được, một chứng từ chưa xác minh và một sự kiện chưa đối soát đòi hỏi hành động khác nhau. Nếu tất cả cùng bị đổi thành `0`, `false` hoặc chuỗi rỗng, hệ thống sẽ mất thông tin cần thiết để chọn hành động.

Các tình huống và mã kết quả trong bài là giả lập hoặc đề xuất để học cách đặc tả, không phải quy chế doanh nghiệp đã phê duyệt. Ví dụ dùng FEEL thông thường; khi triển khai cần chốt engine, phiên bản và chế độ ngôn ngữ. Không suy các quy tắc về `null` của một phương ngữ khác, chẳng hạn B-FEEL, sang mô hình đang dùng.

## 2. Tách ý nghĩa nghiệp vụ khỏi cách biểu diễn kỹ thuật

### 2.1. Những trường hợp nhìn giống nhau nhưng không cùng nghĩa

| Tình trạng | Ví dụ đầu vào | Ý nghĩa cần xác minh | Hành động đề xuất |
|---|---|---|---|
| Trường không được gửi | không có khóa `amount` | bên gửi chưa cung cấp số tiền, hoặc lỗi ánh xạ | yêu cầu bổ sung hoặc kiểm tra tích hợp |
| Có khóa, giá trị `null` | `amount: null` | bên gửi có biểu thị trường nhưng chưa có giá trị | ghi nhận riêng nếu hợp đồng cần phân biệt |
| Chuỗi rỗng | `amount: ""` | có thể là ô chưa nhập hoặc dữ liệu sai kiểu | từ chối chuyển kiểu ngầm |
| Số không | `amount: 0` | đã có một số, nhưng không thỏa số nguyên dương | báo sai số tiền |
| Boolean sai | `documentsVerified: false` | đã kiểm tra và kết quả là không đạt, nếu hợp đồng quy định như vậy | dùng quy tắc xử lý kết quả không đạt |
| Chưa biết | `docsStatus: "UNKNOWN"` | chưa đủ căn cứ xác định đầy đủ hay thiếu | xác minh, chưa chọn cấp duyệt |
| Sai kiểu | `amount: "20000000"` | chuỗi chứa chữ số, chưa phải số FEEL | xử lý theo hợp đồng chuyển đổi đã thống nhất |
| Lỗi đánh giá | tham chiếu sai tên đầu vào | có thể là lỗi mô hình hoặc cấu hình | ghi chẩn đoán, không gán nhãn lỗi người nhập |

`0` không phải `null`. `false` không phải `null`. Chuỗi `"null"` cũng không phải giá trị `null` của FEEL. Dùng một chuỗi như `"UNKNOWN"` là lựa chọn của hợp đồng nghiệp vụ, không phải kiểu dữ liệu đặc biệt của FEEL.

Ví dụ, `docsStatus = "MISSING"` chỉ nên có nghĩa “đã xác định thiếu chứng từ”. Trường `docsStatus` vắng hoặc `null` có thể mang nghĩa “chưa có kết quả kiểm tra”. Nếu BA muốn hai trường hợp có cùng hành động, vẫn cần quyết định rõ có giữ nguyên mã lý do riêng để truy vết hay không.

### 2.2. Định nghĩa `null` chưa đủ để xác định nguyên nhân

Một giá trị FEEL bằng `null` có thể bắt nguồn từ dữ liệu không có giá trị, tham chiếu không tìm thấy, hoặc một phép tính không áp dụng được. Engine có thể đồng thời cung cấp thông báo chẩn đoán. Không thể chỉ nhìn giá trị trả về rồi kết luận nguyên nhân.

Ví dụ trong tài liệu Camunda, biến không tồn tại, truy cập trường không có và một số phép toán sai kiểu có thể trả `null`. Cần kiểm tra cả giá trị và thông tin đánh giá mà API của engine cung cấp. Xem [Camunda FEEL error handling](https://docs.camunda.io/docs/8.8/components/modeler/feel/language-guide/feel-error-handling/).

Hãy phân biệt hai câu:

- “Phiếu đang chờ bổ sung số tiền” là một kết quả nghiệp vụ có mã rõ ràng.
- “Quyết định trả `null` vì người triển khai viết sai tên biến” là một lỗi mô hình cần sửa.

Nếu hai câu cùng được biểu diễn bằng một trường đầu ra `null` không có mã trạng thái, hệ thống tiêu thụ không thể biết nên hỏi người dùng hay báo lỗi vận hành.

## 3. Kiểm tra `null`, kiểu dữ liệu và sự hiện diện

### 3.1. So sánh với `null`

Các ví dụ dưới đây minh họa hành vi FEEL được tài liệu Camunda mô tả:

```feel
null = null
```

Kết quả là `true`.

```feel
15000000 = null
```

Kết quả là `false`.

```feel
{amount: null}.amount = null
```

Kết quả là `true`. Truy cập một trường vắng cũng có thể cho cùng kết quả:

```feel
{}.amount = null
```

Vì vậy, `payload.amount = null` không phải bằng chứng rằng khóa `amount` đã được gửi với giá trị `null`. Tài liệu [Camunda Boolean expressions](https://docs.camunda.io/docs/components/modeler/feel/language-guide/feel-boolean-expressions/) mô tả cả phép kiểm tra `null`, kiểm tra kiểu và các phép kết hợp Boolean.

Đừng dùng quy tắc so sánh `NULL` của SQL để dự đoán mọi kết quả FEEL. Ví dụ `null = null` trong FEEL không có cùng cách sử dụng với `NULL = NULL` trong SQL.

### 3.2. Có giá trị chưa có nghĩa là đúng kiểu

```feel
amount != null
```

chỉ kiểm tra giá trị không phải `null`. Nó chưa chứng minh đầu vào là số, số dương hoặc số nguyên.

Một cách kiểm tra có thứ tự:

```feel
if amount = null then "THIEU_GIA_TRI"
else if not(amount instance of number) then "SAI_KIEU"
else if amount <= 0 then "KHONG_DUONG"
else if floor(amount) != amount then "KHONG_NGUYEN"
else "SO_NGUYEN_DUONG"
```

Đoạn này không làm tròn tiền. `floor(amount) = amount` chỉ được dùng sau khi biết đầu vào là số dương; nó kiểm tra giá trị không có phần lẻ. `12500000.50` bị từ chối, không được đổi thành `12500000` để tiếp tục.

Chuỗi `"20000000"` phải đi qua quy tắc chuyển đổi đầu vào được thống nhất trước. Nếu hợp đồng chỉ nhận số, kết quả là sai kiểu. Nếu hợp đồng cho phép chuỗi số, lớp chuyển đổi phải kiểm tra định dạng, đơn vị và lỗi chuyển đổi rồi mới gửi số hợp lệ vào mô hình. Không tự thêm cách hiểu dấu chấm, dấu phẩy hoặc đơn vị triệu đồng trong từng biểu thức.

### 3.3. Giữ thông tin trường đã được gửi hay chưa

Khi cần phân biệt khóa vắng với khóa có giá trị `null`, lớp tiếp nhận có thể chuyển thêm cờ hiện diện:

```feel
{
  amountProvided: true,
  amount: null
}
```

Hợp đồng đề xuất:

- `amountProvided` luôn là Boolean được lớp tiếp nhận tạo từ cấu trúc bản tin gốc;
- `false` nghĩa là bản tin không có khóa số tiền;
- `true` nghĩa là có khóa số tiền, kể cả khi giá trị là `null`;
- lớp tiếp nhận giữ riêng lỗi chuyển đổi, nguồn bản tin và mã tương quan;
- cờ hiện diện không được suy ra bằng công thức `amount != null`.

Đây là thiết kế tích hợp đề xuất, không phải biến tự có của FEEL. Cần kiểm thử cả trường hợp cờ hiện diện bị tạo sai hoặc bản tin không đúng cấu trúc. Nếu chính hợp đồng bao ngoài bị lỗi, chặn đánh giá và báo lỗi hợp đồng dữ liệu.

Một số engine có hàm mở rộng để kiểm tra giá trị. Không dùng tên hàm làm bảo đảm về ý nghĩa. Ví dụ tài liệu Camunda đánh dấu `is defined()` là phần mở rộng và ghi nhận đã thay đổi cách xử lý `null` giữa các phiên bản. Do đó không dựa vào hàm này để phân biệt khóa vắng với giá trị `null` nếu chưa xác nhận hành vi của đúng phiên bản. Xem [Camunda Boolean functions](https://docs.camunda.io/docs/components/modeler/feel/builtin-functions/feel-built-in-functions-boolean/).

## 4. `null` lan truyền qua phép tính và logic

### 4.1. So sánh thứ tự không tạo bằng chứng khi thiếu số

Với đầu vào số bình thường:

```feel
15000000 < 20000000
```

cho `true`. Với đầu vào `null`, phép so sánh thứ tự như `amount < 20000000` không có đủ giá trị để xác định một quan hệ số. Trong hành vi FEEL đang xét, kết quả là `null`.

Không đổi kết quả đó thành “số tiền từ 20 triệu” chỉ vì điều kiện “dưới 20 triệu” chưa cho `true`. Chưa chứng minh điều kiện A không đồng nghĩa đã chứng minh điều kiện đối lập.

### 4.2. Bảng logic ba giá trị

FEEL thông thường cho phép một biểu thức Boolean có kết quả `null`. Bảng sau giúp đọc điều kiện có `and` hoặc `or`:

| A | B | `A and B` | `A or B` |
|---|---|---|---|
| `true` | `true` | `true` | `true` |
| `true` | `false` | `false` | `true` |
| `true` | `null` | `null` | `true` |
| `false` | `true` | `false` | `true` |
| `false` | `false` | `false` | `false` |
| `false` | `null` | `false` | `null` |
| `null` | `true` | `null` | `true` |
| `null` | `false` | `false` | `null` |
| `null` | `null` | `null` | `null` |

Hàm phủ định:

| A | `not(A)` |
|---|---|
| `true` | `false` |
| `false` | `true` |
| `null` | `null` |

Ví dụ nghiệp vụ giả lập:

```feel
hasValidAmount and hasFullDocuments
```

Nếu `hasValidAmount = true` nhưng `hasFullDocuments = null`, kết quả là `null`, không phải `false` có căn cứ rằng chứng từ thiếu. Nếu `hasValidAmount = false`, kết quả có thể là `false` dù thông tin chứng từ chưa biết, vì điều kiện tổng đã không thể đạt.

Không dùng phép tính Boolean gộp này làm đầu ra duy nhất nếu cần giải thích vì sao phiếu bị dừng. Kết quả `false` không còn cho biết lỗi nằm ở số tiền, chứng từ hay cả hai. Hãy giữ mã lý do ở quyết định kiểm tra tương ứng.

### 4.3. Không dựa vào `and` để bảo vệ mọi phép tính

Biểu thức sau nhìn ngắn:

```feel
amount != null and amount > 0 and floor(amount) = amount
```

Nhưng người triển khai còn phải xét kiểu dữ liệu, cách engine báo lỗi và việc các toán hạng được đánh giá. Bài học không giả định engine sẽ bỏ qua mọi toán hạng sau khi gặp một vế sai.

Dùng chuỗi `if` kiểm tra `null` → kiểu → miền giá trị khi cần bảo đảm phép toán chỉ được dùng với đầu vào phù hợp. Điều này cũng tạo điểm kiểm thử và mã lỗi rõ ràng.

## 5. Bẫy của nhánh `else`

### 5.1. Một biểu thức ngắn có thể định tuyến sai

Biểu thức dưới đây chỉ hợp lệ khi người gọi đã bảo đảm số tiền là số nguyên dương và chứng từ đầy đủ:

```feel
if amount < 20000000 then "TRUONG_BO_PHAN" else "GIAM_DOC"
```

Nếu truyền `amount = null`, điều kiện không đánh giá thành `true`. Theo hành vi `if` được tài liệu Camunda mô tả, nhánh `else` được chọn. Kết quả có thể là `GIAM_DOC`, dù chưa có số tiền để chọn cấp. Xem [Camunda FEEL control flow](https://docs.camunda.io/docs/components/modeler/feel/language-guide/feel-control-flow/).

Lỗi nằm ở hợp đồng gọi quyết định và cách dùng `else`. Đổi thứ tự hai cấp duyệt vẫn không giải quyết việc dữ liệu chưa hợp lệ đã đi vào quyết định.

### 5.2. Tách “không đạt” khỏi “chưa xác định”

Với một Boolean đã chuẩn hóa nhưng có thể `null`:

```feel
if eligible = null then "CAN_XAC_MINH"
else if eligible = true then "DU_DIEU_KIEN"
else "KHONG_DU_DIEU_KIEN"
```

Đoạn này có hợp đồng `eligible` là Boolean hoặc `null`. Nếu hệ thống còn nhận chuỗi `"true"`, cần kiểm tra kiểu trước. Không mặc nhiên coi chuỗi ấy là `true`.

Với dữ liệu đầu vào chưa tin cậy, có thể viết:

```feel
if eligible = null then "CAN_XAC_MINH"
else if not(eligible instance of boolean) then "SAI_KIEU"
else if eligible = true then "DU_DIEU_KIEN"
else "KHONG_DU_DIEU_KIEN"
```

`else` chỉ là nhánh còn lại của biểu thức. Nó không tự mang nghĩa nghiệp vụ “đã chứng minh không đạt”. Người viết quy tắc phải kiểm tra các trường hợp thiếu và lỗi trước.

## 6. Tình huống chính: tiếp nhận phiếu trước khi chọn cấp

### 6.1. Quy tắc bắt buộc của dữ liệu giả lập

Thực hiện theo đúng thứ tự:

1. Số tiền phải là số nguyên dương, đơn vị đồng.
2. Nếu số tiền hợp lệ nhưng phiếu thiếu chứng từ, trả lại bổ sung trước khi chọn cấp duyệt.
3. Chỉ với phiếu hợp lệ và đủ chứng từ: dưới `20000000` đồng chọn trưởng bộ phận; từ `20000000` đồng chọn giám đốc.
4. Đo thời gian chờ và tỷ lệ sai cấp bằng các định nghĩa có mẫu số và mốc thời gian rõ ràng.

Trong bài này, `docsStatus` có các mã đề xuất:

| Mã | Ý nghĩa |
|---|---|
| `"FULL"` | đã xác minh đủ chứng từ |
| `"MISSING"` | đã xác định thiếu chứng từ |
| `"UNKNOWN"` | chưa đủ căn cứ kết luận |
| `null` hoặc mã lạ | chưa có dữ liệu đáng tin cậy để chọn cấp |

Có tệp được tải lên không tự có nghĩa `FULL`. Nếu trạng thái chứng từ không xác định, hành động đề xuất là xác minh, chưa chọn cấp. Hành động này bổ sung cách xử lý dữ liệu thiếu để bài thực hành tự chứa; không phải một quy định duyệt mới.

### 6.2. Hợp đồng đầu ra đề xuất

Thay vì chỉ trả cấp duyệt hoặc `null`, trả một context:

```feel
{
  code: "CAN_XAC_MINH_CHUNG_TU",
  nextAction: "XAC_MINH",
  level: null
}
```

Ba trường có vai trò khác nhau:

- `code`: lý do nghiệp vụ hoặc lỗi dữ liệu đã xác định;
- `nextAction`: hành động mà quy trình bao quanh cần thực hiện;
- `level`: cấp được chọn, chỉ có giá trị sau khi đủ điều kiện.

`level = null` là kết quả có chủ ý ở một phiếu chưa được phép định tuyến. Cả context bằng `null`, không có `code`, lại là kết quả không đầy đủ cần xử lý riêng ở lớp gọi quyết định.

Chọn cấp không đồng nghĩa đã phê duyệt, đã chỉ định một người cụ thể hoặc đã thanh toán. Những hành động đó cần quy tắc và sự kiện riêng.

### 6.3. Biểu thức tiếp nhận tự chứa

Đầu vào: `amountProvided` là Boolean đáng tin cậy được tạo theo hợp đồng mục 3.3; `amount` là giá trị nhận được; `docsStatus` là giá trị trạng thái chứng từ. Không chạy biểu thức nếu hợp đồng bao ngoài về cờ hiện diện đã lỗi.

```feel
if amountProvided = false then
  {code: "THIEU_SO_TIEN", nextAction: "BO_SUNG_DU_LIEU", level: null}
else if amount = null then
  {code: "SO_TIEN_NULL", nextAction: "SUA_DU_LIEU", level: null}
else if not(amount instance of number) then
  {code: "SAI_KIEU_SO_TIEN", nextAction: "SUA_DU_LIEU", level: null}
else if amount <= 0 then
  {code: "SO_TIEN_KHONG_DUONG", nextAction: "SUA_DU_LIEU", level: null}
else if floor(amount) != amount then
  {code: "SO_TIEN_KHONG_NGUYEN", nextAction: "SUA_DU_LIEU", level: null}
else if docsStatus = "MISSING" then
  {code: "BO_SUNG_CHUNG_TU", nextAction: "TRA_BO_SUNG", level: null}
else if docsStatus = "FULL" then
  (if amount < 20000000 then
     {code: "DU_DIEU_KIEN", nextAction: "DINH_TUYEN", level: "TRUONG_BO_PHAN"}
   else
     {code: "DU_DIEU_KIEN", nextAction: "DINH_TUYEN", level: "GIAM_DOC"})
else
  {code: "CAN_XAC_MINH_CHUNG_TU", nextAction: "XAC_MINH", level: null}
```

Kiểm tra `FULL` là kiểm tra dương: chỉ trạng thái đã xác minh đủ mới được đi vào nhánh chọn cấp. Những trường hợp chưa nhận diện được đều giữ trạng thái cần xác minh. Nếu engine báo chẩn đoán sai kiểu ở trường chứng từ, lớp gọi vẫn phải lưu chẩn đoán; mã đầu ra không thay thế cơ chế phát hiện lỗi tích hợp.

Có thể tách thành quyết định kiểm tra số tiền, quyết định kiểm tra chứng từ và quyết định chọn cấp. Khi tách, phải giữ cùng thứ tự và giữ mã lý do; không gọi quyết định cấp với một phiếu đã bị chặn ở bước trước.

### 6.4. Các ca minh họa

| Ca | `amountProvided` | `amount` | `docsStatus` | Kết quả cần có |
|---|---|---|---|---|
| A1 | `false` | `null` | `"FULL"` | thiếu số tiền, chưa chọn cấp |
| A2 | `true` | `null` | `"FULL"` | số tiền `null`, chưa chọn cấp |
| A3 | `true` | `"20000000"` | `"FULL"` | sai kiểu nếu hợp đồng chỉ nhận số |
| A4 | `true` | `0` | `"FULL"` | số tiền không dương |
| A5 | `true` | `12500000.50` | `"FULL"` | số tiền không nguyên |
| A6 | `true` | `12000000` | `"MISSING"` | trả bổ sung chứng từ, chưa chọn cấp |
| A7 | `true` | `12000000` | `null` | cần xác minh chứng từ, chưa chọn cấp |
| A8 | `true` | `19999999` | `"FULL"` | trưởng bộ phận |
| A9 | `true` | `20000000` | `"FULL"` | giám đốc |
| A10 | `true` | `20000001` | `"FULL"` | giám đốc |

A1 và A2 có thể cùng yêu cầu người dùng bổ sung, nhưng mã lý do khác giúp phát hiện lỗi ánh xạ hoặc mẫu biểu. Nếu dự án không cần phân biệt hai trường hợp, có thể gộp hành động; không gộp mà không có quyết định nghiệp vụ rõ ràng.

## 7. Chọn giá trị mặc định mà không làm sai sự thật

### 7.1. Khi nào có thể dùng mặc định?

Mặc định chỉ hợp lý khi đã có quy tắc cho phép và không tạo ra bằng chứng giả. Ví dụ đề xuất: ghi chú tùy chọn chưa nhập có thể hiển thị chuỗi rỗng, nếu người dùng hiểu đó là không có ghi chú. Nên giữ dữ liệu nguồn và ghi rõ trường nào đã được thay bằng mặc định nếu cần truy vết.

| Giá trị thiếu | Mặc định dễ gây sai | Hậu quả |
|---|---|---|
| Số tiền | `0` hoặc `1` | mất dấu dữ liệu thiếu; có thể đi vào nhánh hợp lệ nếu dùng `1` |
| Chứng từ | `"FULL"` | phiếu chưa xác minh được chọn cấp |
| Điểm nhà cung cấp | `0` | hồ sơ chưa đánh giá bị xem là đã chấm thấp |
| Lịch sử sự kiện | `[]` | lịch sử chưa tải bị xem như chắc chắn chưa nhận sự kiện nào |
| Thời điểm bắt đầu xử lý | thời điểm hiện tại | thời gian chờ bị thay đổi theo mỗi lần đọc |
| Cấp duyệt thực tế | cấp mong đợi | che giấu log thiếu và làm tỷ lệ sai cấp thấp giả |

Một hàm trả giá trị dự phòng không tự giải quyết các vấn đề này. Quy tắc thay thế phải trả lời: vì sao được phép thay, ở bước nào, có ghi nguồn thay thế hay không và người tiêu thụ có nhìn thấy trạng thái thiếu ban đầu không.

### 7.2. Không dùng mặc định để né nhánh chưa xác định

Biểu thức minh họa không nên dùng cho tiếp nhận phiếu:

```feel
if amount = null then 1 else amount
```

Kết quả `1` là một số nguyên dương mới do người viết biểu thức tạo ra. Nó không chứng minh người dùng đã khai số tiền đó. Quyết định tiếp theo có thể chọn trưởng bộ phận với dữ liệu giả.

Cách xử lý phù hợp là trả một mã như `SO_TIEN_NULL`, giữ `level: null` và yêu cầu sửa dữ liệu. Mặc định không phải biện pháp kiểm tra tính hợp lệ.

## 8. Phép toán và danh sách khi một phần dữ liệu chưa có

### 8.1. Số dư hoàn tiền

Dữ liệu giả lập: đơn hàng `900000` đồng có hai lần hoàn riêng biệt `300000` và `200000` đồng. Yêu cầu thứ hai được gửi lại với cùng mã yêu cầu. Giả định hai lần hoàn gốc đã được ghi nhận thành công, đúng đơn vị và không có khoản khác trong ảnh chụp dữ liệu đang đối soát.

| Mã yêu cầu | Số tiền | Trạng thái trong đối soát |
|---|---:|---|
| R1 | `300000` | lần hoàn gốc đã ghi nhận |
| R2 | `200000` | lần hoàn gốc đã ghi nhận |
| R2 | `200000` | bản gửi lại, không tạo thêm lần hoàn |

Sau khi loại bản gửi trùng theo mã yêu cầu, phép tính là:

```feel
900000 - 300000 - 200000
```

Số dư là `400000` đồng. Không trừ thêm `200000` cho bản gửi trùng.

Nếu ảnh chụp đòi hỏi đủ hai lần hoàn nhưng số tiền của R2 đang là `null`, không thay bằng `0` để công bố số dư cuối cùng `600000`. Có thể trả:

```feel
if refund1Amount = null or refund2Amount = null then
  {code: "CHUA_DU_DU_LIEU_DOI_SOAT", balance: null}
else
  {code: "DA_TINH", balance: orderTotal - refund1Amount - refund2Amount}
```

Hợp đồng của đoạn này: `orderTotal` đã hợp lệ; mỗi khoản hoàn hoặc là số nguyên dương đã được xác thực, hoặc là `null`; bản trùng đã được nhận diện; trạng thái ghi nhận của từng khoản đã xác định. Nếu còn sai kiểu, sai số tiền hoặc chưa rõ đã hạch toán, phải kiểm tra trước phép trừ. Đây là tính toán trên ảnh chụp đối soát, không phải lệnh thực hiện hoàn tiền.

Một phần dữ liệu đã biết vẫn có thể hữu ích, nhưng phải đặt tên rõ như “số dư tạm tính theo khoản đã đối soát”, không dùng cùng trường với số dư đã xác nhận.

### 8.2. `[]` và `null` không giống nhau

- `[]`: đã có một danh sách và biết danh sách đang rỗng theo phạm vi truy vấn đã xác định.
- `null`: chưa có danh sách đáng tin cậy, hoặc truy vấn/ánh xạ không tạo ra danh sách.

Với lịch sử hoàn tiền, danh sách rỗng đã được xác nhận có thể mang nghĩa chưa có lần hoàn nào trong phạm vi. Danh sách không tải được chưa đủ căn cứ để kết luận chưa hoàn tiền.

Trước khi dùng hàm tổng hợp, cần chốt chính sách đối với phần tử `null`, phần tử sai kiểu, danh sách rỗng và danh sách không có. Không suy luận rằng mọi engine hoặc mọi hàm đều xử lý chúng như nhau. Khi một thành phần bắt buộc đang thiếu, có thể phải chặn kết quả tổng hợp thay vì bỏ qua thành phần đó.

## 9. Kết quả `null` từ bảng quyết định

Một quyết định có thể không tạo ra kết quả sử dụng được vì:

- không có dòng khớp với đầu vào;
- dòng khớp nhưng biểu thức đầu ra chủ động trả `null`;
- biểu thức điều kiện hoặc đầu ra không đánh giá được;
- tham chiếu dữ liệu đầu vào sai hoặc thiếu;
- hợp đồng kiểu hay hit policy bị vi phạm.

Cách engine biểu diễn từng trường hợp cần được kiểm tra qua API và thông báo chẩn đoán. Không thiết kế tầng gọi theo giả định “mọi kết quả `null` đều là từ chối”.

Ví dụ, `level: null` đi cùng `code: "BO_SUNG_CHUNG_TU"` là một đầu ra nghiệp vụ có nghĩa. Một bảng cấp duyệt không có dòng khớp sau khi đầu vào đã được xác nhận là số nguyên dương lại có thể cho thấy mô hình thiếu trường hợp.

Không thêm dòng `-` tùy tiện để che mọi lỗ hổng. Trong input entry, `-` khớp mọi giá trị, nên có thể chồng lên các dòng khác và vi phạm hit policy `U`. Nếu cần một kết quả chưa xác định, thiết kế điều kiện và đầu ra của nó rõ ràng, đồng thời giữ riêng lỗi đánh giá của engine.

Hợp đồng gọi quyết định đề xuất gồm hai lớp:

1. Lớp kỹ thuật: có đánh giá thành công hay không, có lỗi hay cảnh báo nào, phiên bản mô hình nào đã chạy.
2. Lớp nghiệp vụ: `code`, `nextAction`, `level` và các dữ kiện làm căn cứ.

Không ghi nhãn `BO_SUNG_DU_LIEU` cho mọi lỗi kỹ thuật. Lỗi tên biến hoặc mô hình phải được chuyển đến người quản trị mô hình, không đẩy về người nộp phiếu.

## 10. Đo thời gian chờ và tỷ lệ sai cấp khi log thiếu

### 10.1. Một giá trị thiếu không phải một lần chờ bằng không

Định nghĩa đo đề xuất cho bài học:

```text
Thời gian chờ đã kết thúc = lúc bắt đầu xử lý − lúc vào hàng đợi
Tuổi hàng đợi đang mở = mốc báo cáo − lúc vào hàng đợi
```

Hàng đợi trong phần này là hàng đợi cấp duyệt của phiếu hợp lệ, đủ chứng từ. Lúc bắt đầu xử lý khác lúc phê duyệt xong. Phiếu còn đang chờ bổ sung chứng từ không được coi là đang chờ ở cấp duyệt.

Ví dụ giả lập dưới đây dùng số phút tính từ 00:00 cùng ngày, cùng múi giờ. Mốc báo cáo là `660`, tức 11:00. `queueStatus` là trạng thái đã được đối soát, không suy ra chỉ từ một timestamp thiếu.

| Phiếu | Số tiền, chứng từ | `queueEntry` | `processingStart` | `queueStatus` | Cấp lần đầu ghi nhận |
|---|---|---:|---:|---|---|
| Q1 | `15000000`, `FULL` | 480 | 510 | `STARTED` | trưởng bộ phận |
| Q2 | `20000000`, `FULL` | 490 | 525 | `STARTED` | trưởng bộ phận |
| Q3 | `25000000`, `FULL` | 490 | `null` | `OPEN` | giám đốc |
| Q4 | `19000000`, `FULL` | `null` | `null` | `UNKNOWN` | `null` |

Kết quả:

- Q1 có thời gian chờ đã kết thúc `510 - 480 = 30` phút.
- Q2 có thời gian chờ đã kết thúc `525 - 490 = 35` phút.
- Q3 đang mở theo trạng thái đã xác nhận, có tuổi hàng đợi `660 - 490 = 170` phút; thời gian chờ đã kết thúc vẫn chưa có.
- Q4 chưa đủ log để biết đã vào hàng đợi, đã xử lý hay đã định tuyến hay chưa; không gán `0` và không tự coi là đang mở.

Trung bình `32.5` phút chỉ mô tả hai phiếu đã có đủ mốc bắt đầu xử lý. Báo cáo cần ghi kèm số phiếu đã xử lý, còn mở và chưa xác định. Không lấy `(30 + 35 + 0 + 0) / 4` làm trung bình thời gian chờ của cả tập.

### 10.2. Giữ kiểu kết quả và tình trạng đo

Một biểu thức minh họa cho phần đo thời gian chờ đã kết thúc:

```feel
if queueStatus = "STARTED" then
  (if queueEntry = null or processingStart = null then
     {code: "THIEU_MOC", minutes: null}
   else if processingStart < queueEntry then
     {code: "SAI_THU_TU_THOI_GIAN", minutes: null}
   else
     {code: "DA_DO", minutes: processingStart - queueEntry})
else if queueStatus = "OPEN" then
  {code: "DANG_CHO", minutes: null}
else
  {code: "CHUA_XAC_DINH", minutes: null}
```

Hợp đồng đầu vào của ví dụ: timestamp đã được chuyển thành số phút hoặc `null`, đơn vị và mốc gốc thống nhất; các mã trạng thái đã được xác minh. Với dữ liệu thời gian thật, dùng kiểu ngày giờ phù hợp, kiểm tra múi giờ và khoảng qua ngày trước khi tính.

Tuổi hàng đợi cần một trường riêng như `openAgeMinutes`; không nhét nó vào `minutes` rồi trộn với thời gian chờ đã kết thúc. Nếu mốc báo cáo sớm hơn lúc vào hàng đợi, đó là dữ liệu không hợp lệ cần điều tra.

### 10.3. Cấp thực tế chưa biết không phải cấp đúng

Định nghĩa đề xuất:

```text
Tỷ lệ sai cấp quan sát được =
  số phiếu đủ điều kiện có cấp định tuyến lần đầu đã biết và sai
  / số phiếu đủ điều kiện có cấp định tuyến lần đầu đã biết × 100%
```

Trong bảng Q1–Q4:

- cả bốn phiếu đều hợp lệ và đủ chứng từ;
- biết cấp lần đầu của ba phiếu Q1, Q2, Q3;
- Q2 sai cấp vì đúng ngưỡng `20000000` phải đến giám đốc;
- Q4 chưa biết cấp thực tế, không được tự thay bằng cấp mong đợi.

Tỷ lệ sai cấp quan sát được là `1 / 3 × 100%`, xấp xỉ `33.33%`, với độ bao phủ log cấp lần đầu `3 / 4 = 75%`. Chưa đủ căn cứ công bố tỷ lệ sai cấp của toàn bộ bốn phiếu. Không báo `25%` bằng cách ngầm coi Q4 là đúng, cũng không báo `50%` bằng cách ngầm coi Q4 là sai.

Nếu mẫu số bằng không, trả trạng thái `CHUA_CO_DU_LIEU_DO` và giá trị tỷ lệ `null`; `0%` có nghĩa đã quan sát một tập có mẫu số dương và không thấy ca sai. Phiếu sai tiền hoặc thiếu chứng từ nằm ở nhóm lỗi tiếp nhận riêng, không đưa vào mẫu số sai cấp của phiếu đủ điều kiện.

Cấp được sửa sau đó không xóa cấp định tuyến lần đầu. Báo cáo cần cố định mốc lấy dữ liệu, cách đếm lại và quy tắc xử lý log gửi trùng.

## 11. Chưa biết không đồng nghĩa với không phù hợp hoặc đã đạt

### 11.1. Fit-Gap với hai phương án CRM

Xét riêng hai phương án giả lập `CRM_A`, `CRM_B`. Một yêu cầu có thể được đánh giá theo ba trạng thái đề xuất: `FIT`, `GAP`, `UNKNOWN`.

| Yêu cầu giả lập | CRM_A | CRM_B | Kết luận được phép |
|---|---|---|---|
| R-CRM-1 | `FIT` | `UNKNOWN` | A có bằng chứng phù hợp; B còn cần xác minh |
| R-CRM-2 | `GAP` | `FIT` | có bằng chứng A thiếu khả năng, B phù hợp với yêu cầu này |

Không đổi `UNKNOWN` thành `GAP` chỉ để có đủ một ma trận hai giá trị. Nếu doanh nghiệp quy định hết thời hạn không chứng minh được thì bị loại ở một vòng đánh giá, hãy ghi quy tắc thời hạn và lý do loại riêng. “Không chứng minh kịp” vẫn khác “đã chứng minh tính năng không đáp ứng”.

Khi so sánh tỷ lệ đáp ứng, mẫu số phải nói rõ gồm tất cả yêu cầu hay chỉ các yêu cầu đã có kết luận. Báo độ bao phủ đánh giá để tỷ lệ của một phương án thiếu nhiều bằng chứng không trông tốt hơn một cách giả tạo.

### 11.2. Ba hồ sơ nhà cung cấp độc lập

Dùng ba hồ sơ giả lập khác với hai CRM ở trên:

| Hồ sơ | Bằng chứng điều kiện tham gia | Điểm |
|---|---|---|
| NCC_1 | đã chứng minh đủ | chỉ chấm sau khi qua điều kiện |
| NCC_2 | chưa chứng minh đủ, kết quả còn `null` | chưa chấm |
| NCC_3 | đã xác định không đủ | không chấm |

Trong vòng lựa chọn hiện tại, chỉ NCC_1 đi vào bước chấm điểm. NCC_2 và NCC_3 bị loại khỏi tập được chấm trước khi áp dụng trọng số. Giữ lý do “chưa chứng minh đủ” khác “đã xác định không đủ” để có thể giải thích hoặc xem xét lại theo quy trình được cho phép.

Không đặt điểm `0` cho NCC_2 rồi đưa vào bảng xếp hạng. Một số điểm bằng không là một kết quả chấm; chưa chấm là một trạng thái khác. Cũng không lấy điểm từng dùng trong bài Fit-Gap CRM để điền cho ba hồ sơ này.

Đây là ví dụ về ý nghĩa của dữ liệu thiếu, không phải một mô hình tiêu chí mua sắm hay quy định lựa chọn nhà cung cấp hoàn chỉnh.

## 12. Đối soát API: trường thiếu và sự kiện thất lạc là hai vấn đề

### 12.1. Nhận được bản ghi nhưng thiếu mã

Trong bài thực hành giao hàng, khóa đối soát được giả định là cặp mã vận đơn và mã sự kiện. Một bản tin có thể đã đến nhưng:

- thiếu `waybillId` nên chưa biết thuộc vận đơn nào;
- thiếu `eventId` nên chưa có khóa kiểm tra trùng đáng tin cậy;
- thiếu thời điểm sự kiện hoặc số thứ tự nên chưa đủ dữ liệu để xét thứ tự;
- không tải được lịch sử đã nhận nên chưa thể xác nhận là mới hay trùng.

Nếu `eventId = null`, không tự sinh một mã mới rồi ghi nhận như sự kiện mới. Bản gửi lại cùng sự kiện có thể được sinh mã khác và gây xử lý lặp.

Các đầu ra đề xuất có thể là `THIEU_MA_DOI_SOAT`, `THIEU_DU_LIEU_THU_TU` hoặc `LICH_SU_CHUA_SAN_SANG`; mỗi mã cho phép một cách khôi phục khác nhau. Không đánh đồng tất cả với “giao hàng thất bại”.

### 12.2. Bản tin không đến thì không có trường để kiểm tra `null`

Giả định bổ sung cho ví dụ: nguồn phát có danh sách kỳ vọng đã xác minh cho vận đơn `WB001`: các sự kiện `E1`, `E2`, `E3`. Nguồn này cũng quy định thứ tự nghiệp vụ tương ứng `1`, `2`, `3`.

Hệ thống nhận theo thứ tự:

1. `(WB001, E1)`;
2. `(WB001, E3)`;
3. bản gửi lại `(WB001, E3)`;
4. sau đó mới nhận `(WB001, E2)`.

Khi mới có E1 và E3, E2 chưa nhận có thể là đến muộn hoặc thất lạc. Không có bản ghi E2 với `eventId = null`; E2 đang vắng khỏi tập nhận. Bản gửi lại E3 là ca trùng theo cặp mã, không phải một sự kiện mới để lấp chỗ E2.

Khi E2 đến sau, cần đối soát lại theo thứ tự nghiệp vụ và giữ lịch sử thời điểm tiếp nhận. Không chọn trạng thái mới nhất chỉ bằng dòng đến sau cùng. Cách áp dụng lại trạng thái nghiệp vụ phụ thuộc hợp đồng sự kiện, không tự được quyết định bởi `null`.

Nếu hết một thời hạn chờ đã được thống nhất mà E2 vẫn chưa đến, có thể ghi `NGHI_THAT_LAC_CAN_DOI_SOAT` rồi truy vấn nguồn phát hoặc cơ chế phát lại. Muốn kết luận thất lạc cần có nguồn kỳ vọng, mốc chờ và phạm vi đối chiếu rõ. Nếu chính danh sách kỳ vọng chưa có, trạng thái phải là “chưa đủ dữ liệu đối soát”, không phải “không có sự kiện thiếu”.

### 12.3. Danh sách lịch sử chưa tải được

Ví dụ phân biệt:

```feel
if seenEventIds = null then "LICH_SU_CHUA_SAN_SANG"
else if list contains(seenEventIds, eventId) then "DA_THAY_MA_SU_KIEN"
else "CHUA_THAY_TRONG_LICH_SU_HIEN_CO"
```

Hợp đồng: `eventId` đã có và đúng kiểu; `seenEventIds` là danh sách hợp lệ chỉ cho vận đơn đang xét hoặc `null`. Danh sách có phạm vi và thời điểm chốt rõ ràng. Không dùng nhánh cuối làm lệnh xử lý mới nếu lịch sử có thể chưa đầy đủ hoặc có hai bản gửi đến đồng thời.

Hàm kiểm tra thành viên chỉ nói mã có trong danh sách hay không. Cần kiểm tra thêm trường hợp cùng mã nhưng nội dung khác nhau: đó có thể là xung đột cần xác minh, không phải bản trùng an toàn để bỏ qua. Việc chống xử lý lặp cần cơ chế ghi nhận khóa và cập nhật trạng thái có tính nguyên tử ở hệ thống thực thi; FEEL chỉ tính ra kết quả quyết định.

## 13. Đặc tả để người khác triển khai được

Với mỗi đầu vào, BA nên ghi ít nhất:

| Nội dung đặc tả | Ví dụ đề xuất |
|---|---|
| Kiểu và đơn vị | `amount`: số, VND, phải nguyên dương |
| Bắt buộc có khóa hay không | bắt buộc; cờ hiện diện do lớp tiếp nhận tạo |
| Có cho `null` không | tiếp nhận để trả lỗi dữ liệu, không được chọn cấp |
| Chuỗi rỗng và sai kiểu | từ chối theo mã tương ứng, không tự chuyển kiểu |
| Ý nghĩa trạng thái chưa biết | `docsStatus = UNKNOWN`: cần xác minh |
| Giá trị mặc định | số tiền và cấp duyệt không có mặc định nghiệp vụ |
| Nguồn và thời điểm dữ liệu | phiên bản bản tin, thời điểm xác minh chứng từ |
| Hành động khi thiếu | bổ sung dữ liệu, bổ sung chứng từ, xác minh hoặc báo lỗi mô hình |
| Cách đo khi thiếu log | giữ `null`, ghi số bản ghi chưa đủ và độ bao phủ |
| Hợp đồng đầu ra | mã lý do luôn có khi đánh giá thành công; `level` có thể `null` có chủ ý |

Trước khi dùng một helper hoặc hàm mở rộng, ghi rõ nó xử lý khóa vắng, `null`, sai kiểu và lỗi đánh giá như thế nào. Khóa một phiên bản engine cho kiểm thử chấp nhận; thay đổi phiên bản có thể làm lộ khác biệt mà ví dụ cú pháp đơn giản không thể hiện.

Một lỗi đánh giá hoặc đầu ra sai cấu trúc phải được phát hiện ở lớp gọi. Đừng để một trường `level` bị vắng trong context cũng được hiểu giống `level: null` có mã lý do hợp lệ. Các hợp đồng trên là thiết kế đề xuất cần được BA, người sở hữu quy tắc và đội tích hợp thống nhất.

## 14. Bài tập

### Bài 1 — Phân loại dữ liệu thiếu

Phân biệt hành động và mã lý do cho các bản tin sau, giả định hợp đồng chỉ nhận số tiền dưới dạng số:

1. không có khóa số tiền;
2. có khóa `amount`, giá trị `null`;
3. `amount = "20000000"`;
4. `amount = 0`;
5. `amount = 12500000.50`;
6. `amount = 12000000`, `docsStatus = "MISSING"`;
7. `amount = 12000000`, `docsStatus = null`.

Nêu vì sao không thể thay tất cả bằng `amount = 1` và `docsStatus = "FULL"`.

### Bài 2 — Dự đoán kết quả và tìm lỗi nhánh

Dự đoán các biểu thức theo hành vi FEEL đã nêu:

```feel
true and null
false and null
false or null
true or null
not(null)
null = null
if null then "A" else "B"
```

Sau đó phân tích biểu thức:

```feel
if amount < 20000000 then "TRUONG_BO_PHAN" else "GIAM_DOC"
```

Điều gì xảy ra nếu `amount = null`? Nêu điều kiện gọi cần thiết và viết cách chặn phiếu chưa đủ điều kiện trước khi chọn cấp.

### Bài 3 — Hoàn tiền và trạng thái chưa đủ dữ liệu

Đơn hàng `900000` có hai lần hoàn R1 `300000`, R2 `200000`; R2 được gửi trùng. Tính số dư đã đối soát. Nếu số tiền R2 chưa tải được, giải thích vì sao không được gán `0` rồi công bố số dư cuối cùng. Đề xuất một context kết quả có mã và số dư.

### Bài 4 — Đo khi thiếu log

Dùng bảng Q1–Q4:

1. tính thời gian chờ đã kết thúc của Q1 và Q2;
2. tính tuổi hàng đợi Q3 ở mốc `660`;
3. xác định điều có thể kết luận về Q4;
4. tính tỷ lệ sai cấp quan sát được và độ bao phủ log;
5. nêu đầu ra khi không có phiếu nào có cấp thực tế đã biết.

Không xem Q4 là đúng hoặc sai cấp khi chưa có thêm dữ liệu.

### Bài 5 — Vắng sự kiện, chưa tải lịch sử và chưa có bằng chứng

1. Với WB001, đã nhận E1 và E3 nhưng chưa có E2: mô tả ba bước cần làm trước khi kết luận thất lạc.
2. Nếu `seenEventIds = null`, có thể kết luận bản tin đang đến là mới không? Nếu danh sách là `[]` thì cần xác minh thêm điều gì?
3. Với R-CRM-1, giải thích vì sao CRM_B `UNKNOWN` không được tự đổi thành `GAP`.
4. Với ba hồ sơ nhà cung cấp, xác định hồ sơ nào được chấm và mã lý do cần giữ cho hai hồ sơ còn lại.

## 15. Tự đối chiếu đáp án

### Đáp án Bài 1

Các kết quả lần lượt có thể là:

1. `THIEU_SO_TIEN`: yêu cầu bổ sung dữ liệu, giữ dấu trường vắng.
2. `SO_TIEN_NULL`: có trường nhưng chưa có giá trị, chưa chọn cấp.
3. `SAI_KIEU_SO_TIEN`: chuỗi không thỏa hợp đồng chỉ nhận số.
4. `SO_TIEN_KHONG_DUONG`.
5. `SO_TIEN_KHONG_NGUYEN`, không làm tròn để tiếp tục.
6. `BO_SUNG_CHUNG_TU`: trả lại bổ sung trước khi chọn cấp.
7. `CAN_XAC_MINH_CHUNG_TU`: không có căn cứ cho `FULL` hoặc `MISSING`, chưa chọn cấp.

Gán mặc định `1` và `FULL` tạo ra hai bằng chứng không có trong dữ liệu gốc. Phiếu có thể bị định tuyến dù chưa biết số tiền và chứng từ. Mã lý do có thể được điều chỉnh theo chuẩn dự án, nhưng ý nghĩa và thứ tự kiểm tra phải giữ nguyên.

### Đáp án Bài 2

Kết quả theo thứ tự là `null`, `false`, `null`, `true`, `null`, `true`, `"B"`.

Biểu thức chọn cấp ngắn có thể trả `GIAM_DOC` khi số tiền `null`, vì điều kiện không thành `true`. Chỉ được dùng nó sau khi đã xác nhận số tiền là số nguyên dương và chứng từ đầy đủ. Một lớp gọi đề xuất:

```feel
if intake.code = "DU_DIEU_KIEN" then intake.level
else null
```

Đoạn này có hợp đồng `intake` là context hợp lệ do quyết định tiếp nhận trả về; lớp gọi đã kiểm tra không có lỗi kỹ thuật. `null` ở nhánh sau là chưa được chọn cấp, phải đi kèm mã và hành động của `intake` khi trao đổi với quy trình. Không bỏ context chỉ để hiển thị một cấp duyệt rỗng mà không giải thích.

### Đáp án Bài 3

Sau khi loại bản trùng R2 theo mã yêu cầu, tổng hoàn là `500000`, số dư là `400000` đồng. Nếu R2 chưa có dữ liệu cần thiết trong ảnh chụp đối soát, đầu ra đề xuất:

```feel
{code: "CHUA_DU_DU_LIEU_DOI_SOAT", balance: null}
```

`600000` chỉ là kết quả đã trừ R1 trong khi chưa biết đủ dữ liệu R2; nó không phải số dư cuối cùng đã xác nhận. Cần khôi phục R2 và đối soát trạng thái ghi nhận trước khi công bố kết quả.

### Đáp án Bài 4

Q1 chờ `30` phút, Q2 chờ `35` phút. Q3 đang mở, tuổi hàng đợi là `170` phút; thời gian chờ đã kết thúc của Q3 vẫn chưa xác định. Q4 thiếu log và trạng thái là `UNKNOWN`, chưa được phép gọi là đang chờ, đã xử lý, đúng cấp hay sai cấp.

Ba phiếu có cấp thực tế đã biết, một phiếu sai: tỷ lệ quan sát được xấp xỉ `33.33%`, độ bao phủ `75%`. Chưa đủ căn cứ kết luận tỷ lệ của toàn bộ bốn phiếu. Khi mẫu số bằng không, trả `CHUA_CO_DU_LIEU_DO` và tỷ lệ `null`, không trả `0%`.

### Đáp án Bài 5

Với E2: kiểm tra nguồn kỳ vọng và khóa `(WB001, E2)`; đối chiếu các bản nhận, vùng đệm và bản gửi trùng trong đúng mốc dữ liệu; áp dụng thời hạn chờ đã được thống nhất rồi truy vấn nguồn phát hoặc phát lại. Khi E2 đến muộn, tính lại trạng thái theo thứ tự nghiệp vụ và giữ lịch sử nhận.

`seenEventIds = null` chưa đủ căn cứ để biết bản tin là mới. `[]` chỉ có nghĩa chưa thấy mã trong một lịch sử đã xác nhận rỗng; vẫn phải kiểm tra phạm vi vận đơn, độ đầy đủ, độ mới của dữ liệu và nguy cơ nhận đồng thời. Không dùng kiểm tra danh sách thay thế cơ chế idempotency ở hệ thống thực thi.

CRM_B chưa có bằng chứng, khác với đã có bằng chứng không đáp ứng. Trong ba hồ sơ nhà cung cấp, chỉ NCC_1 được chấm; NCC_2 giữ lý do chưa chứng minh đủ, NCC_3 giữ lý do đã xác định không đủ. Cả hai đều không tham gia chấm điểm ở vòng hiện tại.

## 16. Những lỗi cần tránh khi đặc tả

| Lỗi | Hệ quả | Cách sửa |
|---|---|---|
| Thấy `null` là quy lỗi người nhập | lỗi mô hình bị đẩy về người dùng | giữ chẩn đoán kỹ thuật và mã nghiệp vụ riêng |
| Dùng `amount != null` làm toàn bộ kiểm tra | chuỗi, số âm hoặc số lẻ có thể lọt | kiểm tra kiểu và miền số nguyên dương |
| Coi nhánh `else` là bằng chứng điều kiện đối lập | dữ liệu chưa biết bị chọn cấp | chặn thiếu và lỗi trước quyết định cấp |
| Đồng nhất chứng từ thiếu với chưa biết | sai hành động bổ sung hoặc xác minh | mã hóa trạng thái và lý do rõ ràng |
| Thay danh sách chưa tải bằng `[]` | sự kiện cũ bị xử lý như mới | giữ trạng thái lịch sử chưa sẵn sàng |
| Tính thêm bản hoàn tiền gửi trùng | số dư bị giảm sai | đối soát theo mã yêu cầu trước phép tính |
| Thay timestamp thiếu bằng số không | chỉ số thời gian sai | giữ `null`, phân loại đang mở hoặc thiếu log |
| Thay cấp thực tế thiếu bằng cấp mong đợi | tỷ lệ sai cấp thấp giả | báo độ bao phủ và kết quả quan sát được |
| Gọi mọi bản tin thiếu mã là sự kiện thất lạc | sai cách khôi phục dữ liệu | phân biệt bản đã nhận thiếu trường với sự kiện chưa nhận |
| Dựa vào helper không khóa phiên bản | hành vi `null` thay đổi ngoài dự kiến | xác minh hợp đồng và ca kiểm thử của engine cụ thể |

Trong hồ sơ yêu cầu, hãy diễn đạt đủ ba phần cho mỗi giá trị thiếu: biết điều gì, chưa biết điều gì và được phép làm gì tiếp theo. Một đầu ra `null` có mã lý do và hợp đồng rõ ràng có thể là kết quả đúng; một số hoặc một cấp duyệt được tạo bằng mặc định thiếu căn cứ có thể là kết quả sai.