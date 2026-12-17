# Vai trò của FEEL trong biểu diễn logic quyết định

Một sơ đồ có thể cho biết quyết định cần dữ liệu nào, còn một bảng có thể chia điều kiện thành các dòng. Tuy nhiên, để xác định chính xác “số tiền dưới ngưỡng” hoặc “cấp nào được trả”, mô hình vẫn cần ngôn ngữ biểu thức. Trong DMN, FEEL giúp diễn đạt phần logic đó.

FEEL viết tắt của **Friendly Enough Expression Language**. Mục tiêu của nó là biểu diễn logic quyết định bằng một ngôn ngữ có nghĩa xác định, có thể đọc và đánh giá trên dữ liệu. FEEL không thay công việc khảo sát quy tắc, không tự tạo quy trình và không tự cấp quyền cho người ra quyết định.

Bài học sử dụng duyệt phiếu đề nghị chi để làm rõ vai trò của FEEL. Các tên biến, trạng thái và mã kết quả là quy ước thực hành. Những đoạn biểu thức minh họa chưa phải một tệp DMN hoàn chỉnh hoặc một triển khai đã được kiểm chứng trên engine cụ thể.

## 1. Kết quả cần đạt

Sau bài học, người học có thể:

- Giải thích FEEL nằm ở đâu trong mô hình quyết định.
- Phân biệt dữ liệu đầu vào, biểu thức và giá trị kết quả.
- Phân biệt biểu thức đầy đủ với unary test trong input entry.
- Đọc các biểu thức so sánh, điều kiện và giá trị đầu ra cơ bản.
- Nhận diện kiểu dữ liệu, đơn vị và trạng thái chưa biết ảnh hưởng kết quả.
- Giữ điều kiện kiểm tra số tiền và chứng từ trước chọn cấp.
- Truy kết quả FEEL đến quy tắc nguồn và hành vi sử dụng trong quy trình.

## 2. Từ quy tắc nghiệp vụ đến biểu thức

Có thể nhìn ba lớp:

| Lớp | Nội dung | Ví dụ |
|---|---|---|
| Quy tắc nghiệp vụ | Điều kiện và kết quả được xác nhận | Phiếu đủ điều kiện từ 20 triệu thuộc giám đốc |
| Logic biểu thức | Cách diễn đạt điều kiện hoặc kết quả để đánh giá | `amountVnd >= 20000000` |
| Dữ liệu một lần đánh giá | Giá trị được cung cấp cho biểu thức | `amountVnd = 20000000` trong mô tả dữ liệu |

Khi đánh giá biểu thức `amountVnd >= 20000000` với giá trị số 20000000, kết quả là Boolean `true`.

Kết quả true chỉ cho biết điều kiện so sánh đúng trên dữ liệu đó. Nó chưa chứng minh:

- Số tiền đã qua kiểm tra hợp lệ.
- Chứng từ đã đủ.
- Phiếu đã được phân công.
- Giám đốc đã xem xét hoặc đồng ý khoản chi.

Biểu thức chỉ làm đúng phần đã được diễn đạt. Những điều kiện bị bỏ khỏi mô hình không tự xuất hiện nhờ sử dụng FEEL.

### 2.1. Viết được biểu thức không đồng nghĩa quy tắc có căn cứ

Có thể viết một biểu thức trả giám đốc cho mọi phiếu, nhưng đó chưa phải logic đúng. BA phải biết nội dung nào được phép áp dụng trước khi diễn đạt nó.

FEEL giúp giảm mơ hồ khi điều kiện đã được làm rõ. Nó không quyết định thay tổ chức về ngưỡng, thẩm quyền, ngoại lệ hoặc tiêu chí hồ sơ.

## 3. FEEL trong DMN, DRD và bảng quyết định

| Thành phần | Vai trò | Quan hệ với FEEL |
|---|---|---|
| DRD | Thể hiện quyết định cần dữ liệu, kết quả hoặc tri thức nào | Không tự chứa đủ phép tính chỉ từ các mũi tên |
| Decision logic | Xác định cách suy ra câu trả lời | Có thể dùng biểu thức FEEL trong các cấu trúc logic phù hợp |
| Decision table | Tổ chức các điều kiện và đầu ra thành rule | Các ô dùng biểu thức hoặc unary test theo vị trí |
| Hit policy | Quy định xử lý các rule khớp | Không do một biểu thức so sánh tự quyết định |
| BPMN | Tổ chức task, vai trò, chờ, bàn giao và tác động | Sử dụng kết quả quyết định theo thiết kế |
| Yêu cầu | Ghi hành vi, dữ liệu và điều kiện phải đáp ứng | Làm rõ nghĩa và phạm vi của các biểu thức |

Một bảng có hai rule cùng khớp có thể có vấn đề với Unique. FEEL không tự chọn policy khác để giải quyết. Cần xem cả cấu trúc bảng và yêu cầu nghiệp vụ.

Một DRD có phụ thuộc kết quả cũng chưa chứng minh trình tự kiểm tra thực tế. Cần luồng và bằng chứng để biết công việc được làm đúng lúc.

### 3.1. Literal expression không có nghĩa chỉ chứa một hằng

Trong DMN, literal expression có thể chứa một biểu thức như phép so sánh, phép tính hoặc điều kiện, chứ không chỉ một con số hoặc chuỗi cố định.

Ví dụ:

```feel
if amountVnd < 20000000
then "TRUONG_BO_PHAN"
else "GIAM_DOC"
```

Biểu thức này có nghĩa trong **phạm vi đầu vào đã đủ điều kiện** của bài. Nếu chưa xác định phạm vi, nó sẽ trả vai trò cho cả những số tiền chưa được phép chọn cấp.

### 3.2. Không phải mọi ngôn ngữ trong mọi công cụ đều mặc nhiên là FEEL

Khi triển khai, cần biết ô hoặc cấu trúc đang dùng ngôn ngữ gì, biến được ánh xạ ra sao và engine hỗ trợ những phần nào. Không dán cú pháp JavaScript hoặc Excel vào một ô FEEL rồi kỳ vọng nó có cùng nghĩa.

Bài tập trung vào các biểu thức cơ bản và cách phân tích nghiệp vụ. Những mở rộng riêng của sản phẩm cần được xác minh theo công cụ khi sử dụng thực tế.

## 4. Căn cứ của ví dụ duyệt chi

### 4.1. Quy tắc bắt buộc

1. Trước tiên kiểm tra số tiền là số nguyên dương. Số 0, số âm và số có phần thập phân không hợp lệ. Không làm tròn hoặc thay giá trị để vượt kiểm tra.
2. Nếu số tiền hợp lệ nhưng phiếu thiếu chứng từ, trả bổ sung trước khi chọn cấp duyệt.
3. Với phiếu có số tiền hợp lệ và đủ chứng từ:
   - Dưới 20.000.000 đồng: trưởng bộ phận duyệt.
   - Từ 20.000.000 đồng, gồm đúng ngưỡng: giám đốc duyệt.
4. Đo thời gian chờ và tỷ lệ sai cấp.

Bài chưa có danh mục chứng từ, SLA, ủy quyền hoặc chính sách tự duyệt. Không đưa những nội dung đó vào biểu thức như quy tắc đã được xác nhận.

### 4.2. Hợp đồng dữ liệu thực hành

| Tên | Kiểu/nghĩa | Phạm vi |
|---|---|---|
| `amountVnd` | Giá trị số tiền, đơn vị đồng Việt Nam | Phải phân biệt giá trị đầu vào với giá trị đã xác thực |
| `amountValid` | Boolean: số tiền đã được kiểm tra hợp lệ hay chưa | Không chỉ là trường do người dùng tự đánh dấu |
| `documentStatus` | Chuỗi DU, THIEU hoặc CHUA_XAC_NHAN | Kết quả xác nhận của đúng lần gửi |
| `readiness` | Chuỗi trạng thái đầu vào đã được xác định | SAN_SANG chỉ khi số tiền hợp lệ và chứng từ đủ |
| `approverRole` | Vai trò được chọn | Chỉ có sau khi đủ điều kiện |

Các mã là lựa chọn mô hình hóa để thực hành. DU không có nghĩa chỉ có một tệp đính kèm; nó đại diện cho kết quả xác nhận đầy đủ theo tiêu chí nghiệp vụ. Tiêu chí đó chưa được cung cấp cụ thể trong bài.

Một hợp đồng thực tế còn cần mã phiếu, phiên bản/lần gửi, nguồn và cách ghi nhận. Không ghép kết quả chứng từ của bản cũ với số tiền của bản mới.

### 4.3. Giả định tổ chức

Người đề nghị sửa hoặc bổ sung; kế toán tiếp nhận xác nhận đầu vào; hệ thống có thể hỗ trợ đánh giá cấp và phân công. Sau gửi lại, kiểm tra dữ liệu hiện tại từ số tiền trước. Phạm vi kết thúc ở quyết định của cấp phù hợp, chưa gồm thanh toán.

Những giả định này giúp đọc ví dụ. Chúng không tạo thêm quyền cho kế toán hoặc cho phép hệ thống tự đồng ý khoản chi.

## 5. Biểu thức FEEL trả giá trị

Một biểu thức được đánh giá trong ngữ cảnh dữ liệu và tạo một giá trị. Giá trị có thể là số, chuỗi, Boolean hoặc cấu trúc như danh sách/context, tùy logic.

| Biểu thức minh họa | Giá trị kết quả | Nghĩa |
|---|---|---|
| `20000000` | Một số | Hằng số số học |
| `"GIAM_DOC"` | Một chuỗi | Mã vai trò cố định |
| `true` | Boolean true | Giá trị đúng |
| `amountVnd < 20000000` | Boolean theo dữ liệu | Điều kiện dưới ngưỡng |
| `amountVnd + 1000` | Một số nếu dữ liệu phù hợp | Phép tính, chưa có nghĩa nghiệp vụ nếu thiếu căn cứ |
| `null` | Giá trị null | Chưa mang một kết quả nghiệp vụ cụ thể nếu hợp đồng chưa định nghĩa |

FEEL còn có những kiểu và cấu trúc khác, như ngày giờ, thời lượng, danh sách và context. Không cần sử dụng tất cả để viết một quyết định rõ.

### 5.1. Số không dùng dấu phân nhóm trong biểu thức

Trong phần giải thích tiếng Việt, viết 20.000.000 đồng để dễ đọc. Trong biểu thức, dùng:

```feel
20000000
```

Ví dụ số có phần thập phân trong biểu thức dùng dạng:

```feel
19500000.5
```

Không chép cách viết số tiền có dấu phân nhóm vào cú pháp biểu thức. Dữ liệu từ người dùng cần được đọc theo hợp đồng định dạng đã thống nhất; không tự đoán đơn vị hoặc cách phân tích chuỗi.

### 5.2. Chuỗi khác tên biến

- `"GIAM_DOC"` là hằng chuỗi.
- `approverRole` là tên được tra trong ngữ cảnh dữ liệu.
- `"approverRole"` là một chuỗi có nội dung là tên đó, không tự lấy giá trị biến.

Nếu thiếu dấu ngoặc kép quanh mã đầu ra, biểu thức có thể được hiểu là tham chiếu tên thay vì mã vai trò. Cần kiểm tra kiểu và nghĩa của output entry.

### 5.3. Boolean khác chuỗi

`true` khác `"true"`. Một giá trị là Boolean, giá trị kia là chuỗi.

Cũng không dùng chuỗi `"false"` như thể nó chắc chắn được hiểu là Boolean false. Nếu một nguồn gửi chuỗi, cần hợp đồng ánh xạ rõ trước khi dùng vào điều kiện.

## 6. So sánh, logic và điều kiện cơ bản

| Nhu cầu | Cách viết FEEL minh họa |
|---|---|
| So bằng | `documentStatus = "DU"` |
| Khác | `documentStatus != "DU"` |
| Dưới ngưỡng | `amountVnd < 20000000` |
| Từ ngưỡng | `amountVnd >= 20000000` |
| Hai điều kiện cùng đúng | `amountValid and documentStatus = "DU"` |
| Một trong các điều kiện | Dùng `or` với điều kiện đã được định nghĩa |
| Phủ định | `not(amountValid)` |
| Chọn giá trị theo điều kiện | `if ... then ... else ...` |

Trong FEEL, dấu `=` ở biểu thức so sánh là kiểm tra bằng, không phải lệnh gán lại dữ liệu.

Không dùng `===`, `&&` hoặc toán tử ba ngôi `? :` theo thói quen JavaScript. Không dùng công thức Excel như thể mọi ô DMN là một ô bảng tính.

### 6.1. Điều kiện phải có dữ liệu đúng kiểu

Biểu thức:

```feel
amountValid and documentStatus = "DU"
```

được dùng khi `amountValid` là Boolean đã xác định và `documentStatus` là trạng thái đã được cung cấp đúng nghĩa.

Không tự kết luận mọi dữ liệu thiếu hoặc sai kiểu sẽ được đổi thành false an toàn. FEEL có giá trị null và ngữ nghĩa đối với dữ liệu chưa xác định; hợp đồng cần phân biệt các trạng thái đó.

Trong nghiệp vụ, chỉ cho chọn cấp khi có kết quả xác nhận đủ điều kiện. Chưa biết không được coi là đã đạt.

## 7. Biểu thức đầy đủ và unary test không cùng vị trí sử dụng

### 7.1. Biểu thức đầy đủ

```feel
amountVnd < 20000000
```

Biểu thức đã nói giá trị nào được so với ngưỡng. Nó có thể được đánh giá khi tên `amountVnd` được cung cấp đúng trong ngữ cảnh.

### 7.2. Input entry trong bảng quyết định

Một input clause có input expression `amountVnd`. Input entry của rule có thể là:

```feel
< 20000000
```

Đây là **unary test**: phép thử được áp vào giá trị của input expression tương ứng. Không phải một biểu thức đầy đủ đang tự xác định tên dữ liệu.

| Vị trí | Nội dung | Vai trò |
|---|---|---|
| Input expression | `amountVnd` | Lấy giá trị cần đánh giá |
| Input entry R01 | `< 20000000` | Thử giá trị đó có dưới ngưỡng |
| Output entry R01 | `"TRUONG_BO_PHAN"` | Tạo giá trị chuỗi khi rule được áp dụng |
| Literal expression độc lập | `amountVnd < 20000000` | Trả Boolean từ tên và phép so sánh đầy đủ |

Đặt đúng cú pháp vào đúng vị trí giúp tránh nhầm giữa “lấy dữ liệu”, “kiểm tra điều kiện” và “trả kết quả”.

### 7.3. Dấu gạch không mang nghĩa thiếu dữ liệu

Trong input entry của một rule, dấu `-` thể hiện phép thử không hạn chế giá trị. Nó không có nghĩa số tiền bằng 0, dữ liệu rỗng hoặc chưa kiểm tra.

Một ô `-` không kiểm tra nguyên dương và không chứng minh chứng từ đủ. Cần giữ hợp đồng dữ liệu và điều kiện nghiệp vụ riêng.

Không dùng dấu gạch của input entry như một giá trị đầu ra để ngầm nói “chưa chọn cấp”. Ý nghĩa của đầu ra chưa có cần được đặc tả rõ.

## 8. Dùng FEEL để biểu diễn điều kiện hợp lệ

Với **đầu vào đã được xác nhận là kiểu số**, có thể minh họa điều kiện số nguyên dương bằng:

```feel
amountVnd > 0 and floor(amountVnd) = amountVnd
```

Trong đó:

- `amountVnd > 0` kiểm tra lớn hơn 0.
- `floor(amountVnd) = amountVnd` kiểm tra giá trị số đã là số nguyên.
- Hai điều kiện phải cùng đúng.

Ví dụ:

| Đầu vào số | Kết quả điều kiện |
|---:|---|
| 0 | false |
| -1000 | false |
| 19500000.5 | false |
| 19999999 | true |
| 20000000 | true |

Dùng `floor` ở đây chỉ để **so sánh kiểm tra tính nguyên**, không lấy giá trị đã floor thay cho đầu vào. Không làm tròn 19.500.000,5 đồng thành một số nguyên để phiếu vượt kiểm tra.

### 8.1. Điều kiện kiểu cần được xác định trước

Biểu thức trên không phải toàn bộ cơ chế nhận dữ liệu tùy ý. Nếu đầu vào là chuỗi `"20000000"`, null hoặc dữ liệu không đọc được, cần xử lý theo hợp đồng tiếp nhận trước khi dùng phép tính số.

Không dựa vào giả định rằng một vế của `and` sẽ luôn bảo vệ mọi hàm ở vế còn lại trước lỗi kiểu. Hãy xác nhận kiểu và điều kiện dữ liệu rõ ràng, hoặc mô hình hóa các nhánh xử lý phù hợp.

BA cần viết được yêu cầu “giá trị nào bị coi không hợp lệ, giá trị nào chưa giải nghĩa được và phản hồi ra sao”, thay vì chỉ giao một biểu thức rồi bỏ phần nhận dữ liệu.

## 9. Dùng FEEL để biểu diễn kết quả chọn cấp

### 9.1. Trong phạm vi đã đủ điều kiện

Với số tiền đã nguyên dương và chứng từ đã đủ:

```feel
if amountVnd < 20000000
then "TRUONG_BO_PHAN"
else "GIAM_DOC"
```

Nhánh else có nghĩa là các số tiền hợp lệ còn lại trong phạm vi, tức từ 20 triệu. Nó không cho phép coi mọi đầu vào chưa rõ là giám đốc.

Với 19.999.999 đồng, kết quả là trưởng bộ phận. Với đúng 20.000.000 đồng, kết quả là giám đốc.

### 9.2. Bảo vệ kết quả khi trạng thái chưa sẵn sàng

Một biểu thức minh họa rộng hơn:

```feel
if readiness = "SAN_SANG"
then
  if amountVnd < 20000000
  then "TRUONG_BO_PHAN"
  else "GIAM_DOC"
else null
```

Điều kiện sử dụng:

- `readiness` là trạng thái đã được xác định, không do suy đoán từ việc chưa thấy lỗi.
- SAN_SANG gắn với số tiền nguyên dương và chứng từ đủ của cùng lần gửi.
- Khi SAN_SANG, `amountVnd` có giá trị đã xác thực đúng kiểu và đơn vị.

Trong hợp đồng minh họa này, null ở đầu ra nghĩa là **chưa có cấp được tạo**. Nó không tự nói lý do là sai số tiền, thiếu chứng từ hay chưa xác nhận. Lý do đó cần giữ trong dữ liệu trạng thái phù hợp.

Nếu hợp đồng không xác định nghĩa null, không tự coi mọi null là “phiếu chưa đủ điều kiện”. Null do dữ liệu thiếu, không có kết quả hoặc sự cố cần được phân biệt bằng bằng chứng và xử lý tương ứng.

### 9.3. Điều kiện bảo vệ không cho phép gọi sớm để chọn cấp

Quy trình đúng vẫn kiểm tra số tiền, rồi chứng từ, rồi mới chọn cấp.

Một cơ chế bảo vệ đầu vào giúp tránh phát ra vai trò khi nơi gọi không đáp ứng hợp đồng. Nó không phải lý do tính sẵn giám đốc khi chứng từ thiếu rồi giấu kết quả trên màn hình.

Nếu đã có vai trò được chọn trước, việc trì hoãn phân công đến sau bổ sung chưa xóa sai lệch về thứ tự.

## 10. Cùng logic được đặt trong bảng quyết định

Bảng minh họa:

**Điều kiện trước:** Phiếu đã đủ điều kiện.

**Input expression:** `amountVnd`.

**Output clause:** `approverRole`, kiểu chuỗi.

**Hit policy:** Unique — U.

| Rule | Input entry | Output entry |
|---|---|---|
| R01 | `< 20000000` | `"TRUONG_BO_PHAN"` |
| R02 | `>= 20000000` | `"GIAM_DOC"` |

FEEL diễn đạt điều kiện và giá trị đầu ra. Bảng tổ chức rule. Unique quy định không nhiều hơn một rule khớp.

### 10.1. FEEL không tự sửa khoảng trống hoặc giao nhau

- Dùng `> 20000000` ở R02 sẽ bỏ đúng ngưỡng khỏi nhánh giám đốc.
- Dùng `<= 20000000` ở R01 và `>= 20000000` ở R02 sẽ tạo giao nhau tại đúng ngưỡng.
- Đổi sang First để lấy một dòng hoặc Collect để lấy nhiều dòng không tự làm nội dung đúng.

Cần đối chiếu nguồn nghiệp vụ, miền đầu vào và hit policy. Cú pháp đọc được chỉ là một điều kiện, chưa phải toàn bộ tính đúng.

### 10.2. Annotation không phải biểu thức

Một chú thích “bao gồm đúng 20 triệu” không làm biểu thức `> 20000000` đổi thành `>= 20000000`.

Một chú thích “chỉ dùng sau đủ chứng từ” không tự chặn nơi gọi đang tạo cấp sớm. Phải có điều kiện, luồng và hành vi thực thi phù hợp.

Cần giữ nhất quán giữa lời giải thích và logic, đồng thời biết từng phần có vai trò gì.

## 11. Kết quả FEEL và tác động nghiệp vụ là hai phần

Giả sử biểu thức trả `"GIAM_DOC"`:

1. Đây là một giá trị của lần đánh giá.
2. Quy trình sử dụng giá trị để chọn nhánh.
3. Cơ chế phân công đưa việc đến vai trò tương ứng.
4. Người đúng vai trò thực tế bắt đầu xem xét.
5. Có quyết định về phiếu và dấu vết liên quan.

Bước 1 không tự thực hiện các bước còn lại. Cũng không chứng minh vai trò được trả đã đúng căn cứ nếu biểu thức hoặc dữ liệu đang sai.

Nên phân biệt:

| Thông tin | Ý nghĩa |
|---|---|
| Cấp đúng theo căn cứ | Kết quả phải có từ dữ liệu hợp lệ và quy tắc |
| Cấp biểu thức đã trả | Điều thành phần thực tế tính ra |
| Cấp phân công đầu | Nơi công việc đã đến lần đầu |
| Người/vai trò quyết định | Chủ thể thực tế tạo kết quả xem xét |

Nếu FEEL trả giám đốc nhưng công việc đến trưởng bộ phận, cần kiểm tra nơi sử dụng/ánh xạ. Nếu cả biểu thức và công việc đều trả trưởng bộ phận cho đúng 20 triệu đủ điều kiện, chúng có thể nhất quán với nhau nhưng vẫn sai nghiệp vụ.

## 12. Cách đọc và kiểm chứng một biểu thức

### Bước 1. Xác định câu hỏi

Nó trả Boolean, vai trò, trạng thái hay một con số? Đừng dùng một kết quả chọn cấp như quyết định chấp thuận.

### Bước 2. Liệt kê tên và nghĩa dữ liệu

Kiểu, đơn vị, nguồn, phiên bản và các giá trị chưa xác nhận là gì?

### Bước 3. Đọc điều kiện theo căn cứ

Có đúng < hoặc >= không? Có điều kiện được phép đánh giá không? Có mặc định không được xác nhận không?

### Bước 4. Thử ca điển hình và biên

Số tiền 0, âm, thập phân, ngay dưới và đúng ngưỡng; chứng từ đủ, thiếu và chưa xác nhận.

### Bước 5. Đối chiếu kết quả và giới hạn

Ví dụ tính trên giấy chứng minh sự nhất quán của mô tả trong phạm vi. Chưa chứng minh engine, nơi gọi và tích hợp thực tế hoạt động đúng.

### Bước 6. Giữ dấu vết

Nối biểu thức/mô hình và phiên bản với đầu vào, kết quả, rule nếu có và phân công thực tế. Không chỉ lưu tên vai trò cuối cùng.

Khi dùng công cụ, xem cả kết quả và thông tin lỗi theo hợp đồng. Không đổi lỗi đánh giá thành giá trị nghiệp vụ thuận tiện chỉ để quy trình tiếp tục.

## 13. Dữ liệu cho thời gian chờ và sai cấp

FEEL có thể tham gia biểu diễn logic tính toán khi dữ liệu đã đủ, nhưng phải định nghĩa phép đo trước.

Quy ước bài:

```text
Chờ tại hàng đợi duyệt
  = Thực tế bắt đầu xem xét
    − Thời điểm phân công/đưa vào hàng đợi

Tỷ lệ sai cấp
  = Phiếu đủ điều kiện sai ở lần phân công đầu
    / Phiếu đủ điều kiện đã có lần phân công đầu
    × 100%
```

Đủ điều kiện là số tiền nguyên dương và chứng từ đủ tại lúc liên quan. Sửa cấp không xóa sai đầu. Phiếu chưa đủ điều kiện bị phân công là lỗi đầu vào riêng, không đưa vào mẫu số sai cấp. Mẫu số 0 thì tỷ lệ chưa xác định.

Phiếu chưa bắt đầu tại chốt báo tuổi hàng đợi, không gán chờ bằng 0. Đã bắt đầu nhưng thiếu mốc báo thiếu dữ liệu. Mốc hoàn tất quyết định không thay bắt đầu. Chuẩn bị/bổ sung ngoài hàng đợi cần phép đo riêng.

Ví dụ giả lập độc lập với các ca thử biểu thức:

- 5 phiếu đủ điều kiện đã phân công, 1 sai lần đầu rồi sửa: sai cấp 20%.
- 3 phiếu có chờ 10, 20, 30 phút: trung bình 20 phút trên đúng 3.
- 1 phiếu chưa bắt đầu, tuổi hàng đợi 40 phút: báo riêng.
- 1 phiếu đã bắt đầu nhưng thiếu mốc: báo thiếu dữ liệu.

Một công thức tính đúng trên các số đã cung cấp không tự chứng minh số nguồn đầy đủ. Không biến dữ liệu thiếu thành 0 rồi coi kết quả thấp hơn là cải thiện.

Thời gian đánh giá FEEL không phải thời gian chờ người duyệt. Cần các sự kiện phân công và bắt đầu thực tế từ quy trình.

## 14. Thực hành

Phần này chỉ chứa đề bài. Hãy hoàn thành trước khi đọc phần tự đối chiếu.

### Bài 1. Xác định vai trò

Với các nội dung sau, nêu phần nào là dữ liệu, biểu thức, giá trị kết quả, cấu trúc bảng hoặc hành động quy trình:

1. `amountVnd` nhận giá trị số 20000000.
2. `amountVnd >= 20000000`.
3. `true`.
4. Output entry `"GIAM_DOC"`.
5. Hit policy Unique.
6. Activity tạo công việc cho giám đốc.
7. Người duyệt đồng ý hoặc không đồng ý khoản chi.

Giải thích vì sao một biểu thức so sánh đúng không chứng minh mọi hành động sau đã diễn ra.

### Bài 2. Biểu thức đầy đủ và input entry

Điền cấu trúc của bảng chọn cấp:

1. Input expression.
2. Input entry cho dòng trưởng bộ phận.
3. Input entry cho dòng giám đốc.
4. Output entry hai dòng.
5. Một biểu thức đầy đủ kiểm tra điều kiện từ 20 triệu.
6. Điều kiện trước khi được sử dụng bảng.

Nêu vì sao `< 20000000` cần ngữ cảnh input clause, còn `amountVnd < 20000000` đã nói tên dữ liệu.

### Bài 3. Lần theo dữ liệu

Các ca độc lập:

| Ca | Số tiền, đồng | Kết quả chứng từ được cung cấp |
|---|---:|---|
| C01 | 0 | Chưa kiểm tra |
| C02 | -1.000 | Chưa kiểm tra |
| C03 | 19.500.000,5 | Chưa kiểm tra |
| C04 | 19.999.999 | Đủ |
| C05 | 20.000.000 | Đủ |
| C06 | 20.000.000 | Thiếu |
| C07 | 25.000.000 | Chưa xác nhận |

Yêu cầu:

1. Với các giá trị số, nêu kết quả điều kiện nguyên dương ở mục 8.
2. Ca nào được chọn cấp?
3. Cấp trả về nếu có.
4. Việc tiếp theo của các ca chưa được chọn cấp.
5. Nêu vì sao gọi hàm floor để kiểm tra không được biến thành thao tác thay số tiền.

### Bài 4. Phản biện biểu thức và cách dùng

Đánh giá:

- A: Số tiền có phần thập phân thì floor trước, dùng kết quả đó để chọn cấp.
- B: Chứng từ chưa xác nhận được đổi thành DU để biểu thức luôn có kết quả.
- C: Dùng `>= 20000000` trong input entry của cột `amountVnd`.
- D: FEEL trả giám đốc nên khoản chi đã được đồng ý.
- E: Ghi annotation “từ 20 triệu” nhưng giữ biểu thức `> 20000000`.
- F: Dùng null như một kết quả chưa có cấp theo hợp đồng đã định nghĩa.
- G: Mọi null đều được coi là phiếu thiếu chứng từ.
- H: Một ô FEEL có thể dùng tùy ý `===` và `&&` theo JavaScript.

### Bài 5. Kiểm tra phép đo

Dùng mẫu ở mục 13:

1. Tính sai cấp và chờ trung bình.
2. Phân biệt hai phiếu chưa có khoảng chờ kết thúc tính được.
3. Nếu thêm một phiếu thiếu chứng từ bị phân công, phân loại thế nào?
4. Có thể dùng lúc FEEL trả vai trò làm mốc bắt đầu xem xét không?
5. Nêu thông tin cần để biết sai cấp do biểu thức, dữ liệu hay nơi phân công.

## 15. Tự đối chiếu

### Đối chiếu Bài 1

1 là dữ liệu được cấp cho tên. 2 là biểu thức so sánh. 3 là một giá trị Boolean. 4 là biểu thức trả chuỗi. 5 là cấu trúc/quy tắc xử lý các rule khớp của bảng. 6 là hoạt động tạo tác động trong quy trình. 7 là quyết định về nội dung khoản chi do cấp phù hợp thực hiện.

Biểu thức chỉ trả giá trị theo dữ liệu và logic. Nó không tự gửi việc, xác nhận ai đã nhận hoặc tạo quyết định chấp thuận.

### Đối chiếu Bài 2

Input expression là `amountVnd`. Input entry của hai dòng là `< 20000000` và `>= 20000000`. Output entry tương ứng là `"TRUONG_BO_PHAN"` và `"GIAM_DOC"`.

Biểu thức đầy đủ cho điều kiện từ ngưỡng là:

```feel
amountVnd >= 20000000
```

Chỉ được dùng bảng để chọn cấp sau khi số tiền nguyên dương và chứng từ đủ cùng lần gửi. Unary test dùng giá trị từ input clause; biểu thức đầy đủ chứa tên dữ liệu trong chính biểu thức.

### Đối chiếu Bài 3

| Ca | Điều kiện số nguyên dương | Được chọn cấp? | Kết quả/việc tiếp |
|---|---|---|---|
| C01 | false | Không | Phản hồi sửa theo giả định |
| C02 | false | Không | Phản hồi sửa |
| C03 | false | Không | Không làm tròn; phản hồi sửa |
| C04 | true | Có sau xác nhận đủ điều kiện | Trưởng bộ phận |
| C05 | true | Có sau xác nhận đủ điều kiện | Giám đốc |
| C06 | true | Không | Bổ sung chứng từ trước |
| C07 | true | Chưa | Làm rõ kết quả chứng từ |

C05 và C06 cùng số tiền nhưng khác điều kiện được phép chọn cấp. Không tạo trước giám đốc cho C06.

Trong biểu thức kiểm tra, floor chỉ giúp so giá trị đã là số nguyên hay chưa. Dùng giá trị floor để thay đầu vào C03 sẽ làm thay đổi số tiền và trái dữ kiện.

### Đối chiếu Bài 4

A và B không phù hợp: chúng sửa đầu vào hoặc kết quả để hợp lệ hóa thay vì kiểm tra đúng.

C phù hợp với vị trí unary test của input clause đó, khi toàn bộ hợp đồng và điều kiện trước được giữ.

D nhầm chọn cấp với chấp thuận.

E có mâu thuẫn nội dung. Annotation không đổi phép so sánh; phải sửa theo căn cứ và kiểm tra ca đúng ngưỡng.

F có thể phù hợp với hợp đồng rõ, nhưng lý do chưa có cấp cần giữ riêng. G suy diễn quá mức: null không tự mang nghĩa thiếu chứng từ.

H dùng cú pháp ngôn ngữ khác, không phải cách viết FEEL trong các ví dụ. Cần dùng phép so sánh và toán tử đúng ngôn ngữ.

### Đối chiếu Bài 5

Sai cấp **1/5 = 20%**; chờ trung bình **20 phút** trên ba phiếu có đủ hai mốc.

Một phiếu chưa bắt đầu được báo tuổi hàng đợi 40 phút. Một phiếu đã bắt đầu thiếu mốc được báo thiếu dữ liệu. Không gán cả hai bằng 0.

Phiếu thiếu chứng từ bị phân công là lỗi kiểm soát đầu vào riêng, không vào mẫu số sai cấp đã định nghĩa. Cần báo nó để chỉ số không che lỗi khác.

Lúc FEEL trả vai trò chỉ là mốc có kết quả chọn cấp. Mốc bắt đầu là sự kiện người duyệt thực tế xem xét.

Cần đầu vào đúng phiên bản, kết quả kiểm tra, biểu thức/bảng và phiên bản, đầu ra đã trả, phân công đầu cùng lịch sử. Nếu đầu ra đúng mà phân công sai, điều tra nơi sử dụng. Nếu đầu ra sai, kiểm tra dữ liệu và logic theo căn cứ.

## 16. Đưa FEEL vào hồ sơ BA

Một hồ sơ rõ nên có câu hỏi quyết định, quy tắc nguồn, hợp đồng dữ liệu, biểu thức hoặc bảng, các ca ví dụ và cách nơi sử dụng kết quả. Tên và mã cần đủ rõ để người nghiệp vụ đọc được và người triển khai không phải đoán.

Khi thay đổi, kiểm tra cả kiểu, đơn vị, giá trị biên, trạng thái chưa biết và điều kiện gọi. Một phép so sánh viết đúng không khép được lỗi dữ liệu hoặc việc chọn cấp quá sớm.

FEEL giúp diễn đạt logic có nghĩa xác định. Giá trị thực tế của nó phụ thuộc vào việc logic đúng căn cứ, dữ liệu đúng phạm vi và kết quả được quy trình sử dụng đúng.
