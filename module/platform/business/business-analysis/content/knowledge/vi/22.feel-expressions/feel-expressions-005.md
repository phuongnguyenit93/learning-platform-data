# Diễn đạt unary test, khoảng giá trị và điều kiện kết hợp

Một ô điều kiện như `< 20000000` không tự nói tên dữ liệu đang được so sánh. Nó nhận giá trị từ input clause của bảng quyết định. Một khoảng như `[20000000..30000000)` có biên trái và biên phải khác nhau. Một dấu phẩy giữa hai điều kiện lại mang nghĩa lựa chọn, không phải đồng thời.

BA cần đọc đúng những cấu trúc này để chuyển quy tắc thành logic FEEL có thể đối chiếu. Bài học dùng tình huống duyệt phiếu đề nghị chi, đồng thời có các khoảng số minh họa riêng để học cú pháp. Các mốc ngoài ngưỡng 20 triệu trong phần minh họa không tạo thêm chính sách duyệt chi.

## 1. Kết quả cần đạt

Sau bài học, người học có thể:

- Phân biệt unary test với biểu thức đầy đủ.
- Đọc phép so sánh, giá trị bằng, dấu gạch không hạn chế và phủ định.
- Viết khoảng mở, đóng và nửa mở đúng ý nghĩa biên.
- Phân biệt dấu phẩy trong unary tests với phép và giữa các input entry của một rule.
- Chuyển điều kiện kết hợp thành biểu thức rõ ràng.
- Kiểm tra miền dữ liệu, kiểu và trạng thái chưa xác nhận.
- Giữ đúng thứ tự kiểm tra đầu vào trước khi chọn cấp.

## 2. Căn cứ nghiệp vụ và phạm vi

### 2.1. Dữ kiện bắt buộc

1. Trước tiên kiểm tra số tiền là số nguyên dương. Số 0, âm và có phần thập phân không hợp lệ. Không làm tròn hoặc thay giá trị để vượt kiểm tra.
2. Nếu số tiền hợp lệ nhưng phiếu thiếu chứng từ, trả bổ sung trước khi chọn cấp duyệt.
3. Với phiếu có số tiền hợp lệ và đủ chứng từ:
   - Dưới 20.000.000 đồng: trưởng bộ phận duyệt.
   - Từ 20.000.000 đồng, gồm đúng ngưỡng: giám đốc duyệt.
4. Đo thời gian chờ và tỷ lệ sai cấp.

Chọn cấp không đồng nghĩa chấp thuận khoản chi. Bài chưa có danh mục chứng từ cụ thể, SLA, ủy quyền hoặc chính sách tự duyệt. Không tự thêm các nội dung đó vào điều kiện.

### 2.2. Giả định thực hành

- Mỗi phiếu có mã và lần gửi/phiên bản.
- Người đề nghị sửa hoặc bổ sung; kế toán tiếp nhận xác nhận đầu vào.
- Hệ thống có thể hỗ trợ kiểm tra và chọn cấp.
- Sau gửi lại, kiểm tra dữ liệu hiện tại từ số tiền trước.
- Kết quả chứng từ đủ/thiếu/chưa xác nhận được cung cấp như dữ liệu thực hành.
- Phạm vi kết thúc ở quyết định của cấp phù hợp, chưa gồm thanh toán.

Một bảng chọn cấp chỉ được dùng sau khi số tiền đã nguyên dương và chứng từ cùng lần gửi đã đủ. Các biểu thức dưới đây phải được đọc trong hợp đồng đó khi áp dụng cho duyệt chi.

## 3. Unary test nhận giá trị từ đâu?

Xét cấu trúc:

| Vị trí trong bảng | Nội dung | Vai trò |
|---|---|---|
| Input expression | `validatedAmountVnd` | Cung cấp số tiền cần đánh giá |
| Input entry R01 | `< 20000000` | Thử số tiền đó có dưới ngưỡng |
| Input entry R02 | `>= 20000000` | Thử số tiền đó có từ ngưỡng |
| Output entry R02 | `"GIAM_DOC"` | Trả mã vai trò khi rule được áp dụng |

Unary test là phép thử đối với giá trị được cung cấp. Input entry sử dụng giá trị của input expression tương ứng; không cần lặp tên biến trong mỗi phép so sánh đơn giản. Đây là cách dùng unary tests trong bảng quyết định. [Tài liệu unary tests của Camunda](https://docs.camunda.io/docs/8.9/components/modeler/feel/language-guide/feel-unary-tests/).

Biểu thức đầy đủ tương ứng có tên dữ liệu:

```feel
validatedAmountVnd < 20000000
```

Unary test trong ô:

```feel
< 20000000
```

Hai cách viết có ngữ cảnh khác nhau. Không chép một input entry sang vị trí đòi hỏi biểu thức đầy đủ rồi bỏ tên dữ liệu.

### 3.1. Không nhầm đầu vào với đầu ra

Trong input entry, `"DU"` kiểm tra giá trị đầu vào có bằng chuỗi DU không.

Trong output entry, `"GIAM_DOC"` tạo giá trị chuỗi GIAM_DOC.

Cùng hình thức hằng chuỗi nhưng vai trò khác theo vị trí. Đừng viết tên biến không có ngoặc kép khi muốn một mã chuỗi cố định, hoặc thêm ngoặc kép khi muốn lấy nội dung biến.

### 3.2. Các ví dụ không phải một triển khai đã chạy

Bảng Markdown và đoạn FEEL trong bài minh họa nghĩa và cách diễn đạt. Một mô hình thực thi còn cần khai báo kiểu, ánh xạ dữ liệu, cấu trúc DMN và khả năng hỗ trợ của công cụ.

Kết quả các ca số học được giải thích theo dữ liệu đã cho; bài không khẳng định một engine cụ thể đã được chạy.

## 4. Phép so sánh và giá trị bằng

| Input entry | Cách đọc với một đầu vào phù hợp kiểu |
|---|---|
| `< 20000000` | Nhỏ hơn 20 triệu |
| `<= 20000000` | Nhỏ hơn hoặc bằng 20 triệu |
| `> 20000000` | Lớn hơn 20 triệu |
| `>= 20000000` | Lớn hơn hoặc bằng 20 triệu |
| `20000000` | Bằng đúng giá trị số 20 triệu |
| `"DU"` | Bằng chuỗi DU |
| `true` | Bằng Boolean true |

Một giá trị số 20000000 khác chuỗi `"20000000"`. Boolean `true` khác chuỗi `"true"`. Phép so sánh cần dữ liệu được ánh xạ đúng kiểu; không tự diễn giải mọi chuỗi thành số hoặc Boolean.

Trong biểu thức, số tiền được viết không có dấu phân nhóm. Giá trị 20.000.000 đồng trong văn bản là `20000000` trong các ví dụ FEEL. Số thập phân minh họa được viết `19500000.5`.

### 4.1. Đúng ngưỡng là một ca riêng

Với giá trị 20000000:

- `< 20000000` không thỏa.
- `<= 20000000` thỏa.
- `> 20000000` không thỏa.
- `>= 20000000` thỏa.

Vì giám đốc duyệt từ 20 triệu, nhánh tương ứng phải bao gồm bằng. Chỉ thử 25 triệu sẽ không phân biệt được điều kiện đúng `>=` với điều kiện sai `>`.

## 5. Khoảng giá trị: hai biên cùng tạo một điều kiện

Khoảng FEEL dùng hai dấu chấm giữa các điểm đầu và cuối. Dấu ngoặc vuông ở một biên giữ giá trị biên; dấu ngoặc tròn loại giá trị biên. [Đặc tả DMN 1.5 của OMG, phần cú pháp khoảng](https://www.omg.org/spec/DMN/1.5/PDF#page=89).

Các khoảng 20–30 triệu dưới đây **chỉ là dữ liệu học cú pháp**, không tạo giới hạn tối đa hoặc một cấp duyệt mới.

| Khoảng | Điều kiện tương đương theo nghĩa số học |
|---|---|
| `[20000000..30000000]` | Từ 20 triệu đến 30 triệu, gồm cả hai biên |
| `(20000000..30000000)` | Lớn hơn 20 triệu và nhỏ hơn 30 triệu |
| `[20000000..30000000)` | Từ 20 triệu, chưa đến 30 triệu |
| `(20000000..30000000]` | Lớn hơn 20 triệu, đến và gồm 30 triệu |

Một khoảng là điều kiện trên cùng một giá trị. Hai giới hạn phải cùng thỏa, không phải chọn một trong hai.

### 5.1. Đọc từng biên trước khi thử dữ liệu

Với `[20000000..30000000)`:

- 20000000 được giữ vì biên trái đóng.
- 25000000 nằm bên trong.
- 30000000 bị loại vì biên phải mở.

Có thể diễn đạt bằng biểu thức đầy đủ:

```feel
validatedAmountVnd >= 20000000
and validatedAmountVnd < 30000000
```

Hoặc dùng quan hệ thuộc khoảng:

```feel
validatedAmountVnd in [20000000..30000000)
```

Trong biểu thức đầy đủ, `in` kiểm tra giá trị với miền được nêu. [Tài liệu biểu thức Boolean của Camunda](https://docs.camunda.io/docs/8.9/components/modeler/feel/language-guide/feel-boolean-expressions/).

### 5.2. Khoảng không tự kiểm tra tính nguyên

`(0..20000000)` bao gồm các số dương nhỏ hơn 20 triệu, kể cả số có phần thập phân.

Nếu miền đầu vào đã được xác nhận là số nguyên dương, nó mô tả nhánh dưới ngưỡng. Nếu chưa có kiểm tra miền, nó có thể khớp 19.500.000,5 đồng, trong khi số tiền đó không hợp lệ theo nghiệp vụ.

Tương tự, `[1..19999999]` không tự chỉ chứa số nguyên nếu đầu vào vẫn là một số bất kỳ. Một số như 1.5 vẫn nằm trong khoảng.

Không chọn cách viết khoảng để thay bước kiểm tra số nguyên dương.

### 5.3. Khoảng khác danh sách

| Cách viết | Nghĩa |
|---|---|
| `[10..20]` | Khoảng từ 10 đến 20 |
| `[10, 20]` | Danh sách hai giá trị 10 và 20 |
| `10, 20` trong input entry | Các lựa chọn unary test bằng 10 hoặc bằng 20 |

Dấu hai chấm liền `..` và dấu phẩy không thay thế cho nhau.

Với đầu vào 15, khoảng `[10..20]` chứa giá trị đó. Danh sách hai điểm đầu/cuối không có phần tử 15. Khi hợp đồng dùng danh sách, cần biết nơi đang kiểm tra thành viên hay xử lý giá trị danh sách, không suy từ hình thức gần giống.

### 5.4. Không tự thêm biên trên vào quy tắc mở

Quy tắc giám đốc là từ 20 triệu, chưa có mức tối đa. Cách viết `>= 20000000` giữ miền đó rõ ràng.

Nếu đổi thành `[20000000..30000000]`, bảng sẽ không còn xử lý các số tiền lớn hơn 30 triệu dù chúng vẫn thuộc phạm vi dữ kiện đã cho. Đó là thay đổi nghiệp vụ không có căn cứ, không phải chỉ thay cách viết.

## 6. Dấu phẩy kết hợp các lựa chọn bằng “hoặc”

Trong input entry, có thể viết nhiều unary test ngăn bằng dấu phẩy. Giá trị thỏa ít nhất một phép thử thì đạt điều kiện kết hợp. [Tài liệu unary tests của Camunda](https://docs.camunda.io/docs/8.9/components/modeler/feel/language-guide/feel-unary-tests/).

Ví dụ:

| Input entry | Nghĩa trong miền dữ liệu đã xác định |
|---|---|
| `10, 20` | Bằng 10 hoặc bằng 20 |
| `< 10, > 20` | Nhỏ hơn 10 hoặc lớn hơn 20 |
| `"THIEU", "CHUA_XAC_NHAN"` | Bằng một trong hai mã trạng thái |
| `[10..20], [30..40]` | Thuộc ít nhất một trong hai khoảng |

Không đọc dấu phẩy là “và”.

### 6.1. Lỗi phổ biến khi muốn viết một dải

Một người muốn số tiền từ 20 triệu đến dưới 30 triệu nhưng viết:

```feel
>= 20000000, < 30000000
```

Đây là **từ 20 triệu hoặc dưới 30 triệu**. Trong miền số hợp lệ, hai vùng này phủ toàn bộ giá trị số: số thấp thỏa vế thứ hai, số cao thỏa vế thứ nhất.

Các giá trị 10 triệu, 25 triệu và 40 triệu đều thỏa ít nhất một vế. Điều kiện này không mô tả dải mong muốn.

Cách viết đúng cho dải minh họa là:

```feel
[20000000..30000000)
```

Hoặc dùng biểu thức đầy đủ với `and` như mục 5.1.

### 6.2. Hai nhánh trong một ô không phải hai rule

`< 10, > 20` là một input entry có hai lựa chọn. Nó vẫn thuộc cùng một rule.

Nếu một rule có thêm cột trạng thái, điều kiện ở cột đó cũng phải đúng. Dấu phẩy trong một ô không làm rule bỏ qua các cột khác.

Mã rule, output entry và hit policy vẫn giữ vai trò riêng. Không đếm mỗi lựa chọn trong ô thành một rule mới.

## 7. Phủ định phải đọc đúng phạm vi

Unary test có thể phủ định một hoặc nhiều lựa chọn, chẳng hạn:

```feel
not(10, 20)
```

Với giá trị số đã xác định, nghĩa là không bằng 10 và không bằng 20. Nó không phải “khác 10 hoặc bằng 20”. Tương tự, `not([10..20])` phủ định phép thử thuộc khoảng đó. [Tài liệu unary tests của Camunda](https://docs.camunda.io/docs/8.9/components/modeler/feel/language-guide/feel-unary-tests/).

| Đầu vào số | `not(10, 20)` |
|---:|---|
| 10 | false |
| 15 | true |
| 20 | false |
| 25 | true |

Các kết quả trên áp dụng cho dữ liệu số đã xác định. Không mở rộng chúng thành giả định rằng dữ liệu sai kiểu hoặc chưa biết luôn trở thành true/false có thể dùng ngay.

### 7.1. “Không thiếu” chưa đồng nghĩa “đủ”

Với các trạng thái đã định nghĩa:

- DU: đã xác nhận đủ.
- THIEU: đã xác nhận thiếu.
- CHUA_XAC_NHAN: chưa có kết luận phù hợp.

Input entry:

```feel
not("THIEU")
```

sẽ không loại mã CHUA_XAC_NHAN, vì mã đó khác THIEU. Vì vậy, nó không tương đương với `"DU"` trên miền ba trạng thái này.

Muốn chọn cấp chỉ sau xác nhận đủ, hãy kiểm tra điều kiện dương DU theo căn cứ. Đừng dùng phủ định của một trạng thái lỗi như cách suy mọi trường hợp còn lại đều đạt.

### 7.2. Cẩn thận khi miền mở rộng

Nếu trước đây chỉ có DU/THIEU, “không THIEU” có thể trùng với DU trên miền đó. Khi thêm CHUA_XAC_NHAN, hai điều kiện không còn tương đương.

Thay đổi danh mục trạng thái có thể làm logic phủ định nhận thêm giá trị ngoài ý định, ngay cả khi biểu thức không đổi. BA cần xem miền và các nơi dùng điều kiện, không chỉ xem nội dung một ô.

## 8. Dấu gạch không hạn chế không phải dữ liệu bị thiếu

Input entry:

```feel
-
```

không đặt hạn chế lên giá trị đầu vào của cột để khớp rule. Nó không tự kiểm tra kiểu, miền nghiệp vụ hoặc sự đầy đủ.

Đặc biệt:

- `-` khác giá trị số âm `-1000`.
- `-` không có nghĩa phải chưa có dữ liệu.
- `-` không có nghĩa Boolean false.
- `-` không xác nhận số tiền nguyên dương.
- `-` không chứng minh chứng từ đã đủ.

Một rule có dấu gạch ở cột chứng từ có thể khớp nhiều trạng thái. Không dùng nó trong bảng chọn cấp nếu nó làm bỏ điều kiện đủ hồ sơ.

Nếu dòng không hạn chế đứng trước các dòng cụ thể dưới hit policy First, nó có thể che những dòng sau. Cú pháp đơn giản vẫn cần được đọc cùng policy và thứ tự rule.

## 9. Kết hợp điều kiện trong một rule

### 9.1. Giữa các input clause là “và”

Bảng minh họa sau chỉ mô tả một dòng đã có kết quả số tiền hợp lệ và chứng từ đủ:

| Input expression 1 | Input entry 1 | Input expression 2 | Input entry 2 |
|---|---|---|---|
| `amountCheckStatus` | `"HOP_LE"` | `documentStatus` | `"DU"` |

Rule khớp khi cả hai ô điều kiện cùng thỏa.

Nếu số tiền HOP_LE nhưng chứng từ THIEU, dòng không khớp. Nếu chứng từ DU nhưng số tiền chưa xác nhận hợp lệ, dòng cũng không khớp.

Các mã là dữ liệu của bài, cần định nghĩa và nguồn xác nhận. Không chỉ thay tên một cờ là có được bằng chứng đủ điều kiện.

### 9.2. Trong một ô có “hoặc”, toàn dòng vẫn có “và”

Ví dụ bảng làm rõ đầu vào, không chọn cấp:

| Rule | `amountCheckStatus` | `documentStatus` | Hướng xử lý đề xuất |
|---|---|---|---|
| X01 | `"HOP_LE"` | `"THIEU", "CHUA_XAC_NHAN"` | Chưa chọn cấp; xử lý theo trạng thái chi tiết |

Điều kiện của X01 là:

> Số tiền hợp lệ **và** chứng từ là thiếu **hoặc** chưa xác nhận.

Để tránh cách đọc sai, viết bằng biểu thức đầy đủ có ngoặc:

```feel
amountCheckStatus = "HOP_LE"
and
(documentStatus = "THIEU" or documentStatus = "CHUA_XAC_NHAN")
```

Trong vận hành, THIEU dẫn đến bổ sung còn CHUA_XAC_NHAN cần làm rõ. Nếu đầu ra phải chỉ rõ hành động, nên tách rule hoặc logic kết quả tương ứng thay vì dùng một nhãn chung khó thực hiện.

### 9.3. Dùng ngoặc để thể hiện ý định

Một điều kiện phức tạp có cả `and` và `or` nên có nhóm rõ. Không dựa vào việc người đọc nhớ thứ tự ưu tiên toán tử để truyền đạt ý nghĩa nghiệp vụ.

Ngoặc giải thích cấu trúc Boolean không tự tạo một khoảng. `(A or B)` là nhóm điều kiện; `(10..20)` là khoảng. Cần xem nội dung và ngữ cảnh của nó.

Không viết `>= 20000000 and < 30000000` như một biểu thức đầy đủ độc lập mà bỏ tên dữ liệu. Khi cần kết hợp phép so sánh đầy đủ, lặp rõ tên như:

```feel
amountVnd >= 20000000 and amountVnd < 30000000
```

Trong input entry đơn giản, một khoảng thường làm rõ điều kiện trên cùng giá trị hơn.

## 10. Điều kiện Boolean không chứng minh thứ tự kiểm tra

Một rule có cột số tiền trước cột chứng từ không có nghĩa công việc kiểm tra số tiền đã diễn ra trước.

Tương tự, biểu thức:

```feel
amountCheckStatus = "HOP_LE" and documentStatus = "DU"
```

dùng các kết quả đã có. Nó không tự tạo hoạt động kiểm tra, xác nhận người thực hiện hoặc gắn kết quả với đúng phiên bản.

Quy trình bắt buộc:

1. Kiểm tra số tiền.
2. Nếu hợp lệ mới kiểm tra chứng từ.
3. Nếu đủ mới chọn cấp.
4. Phân công và tổ chức xem xét.

Không dựa vào một vế của `and` như thể nó tự bảo đảm mọi thao tác ở vế khác sẽ không được thực hiện. Hợp đồng dữ liệu và cách tổ chức hoạt động cần rõ.

### 10.1. Miền số nguyên dương cần kiểm tra riêng

Với đầu vào đã được xác nhận là kiểu số, có thể minh họa kiểm tra tính nguyên dương:

```feel
amountVnd > 0 and floor(amountVnd) = amountVnd
```

Floor ở đây chỉ dùng để **so sánh xem đầu vào đã nguyên hay chưa**. Không dùng giá trị floor thay cho số tiền.

Số 19.500.000,5 đồng không được đổi thành một số nguyên để khớp khoảng dưới 20 triệu. Một phép thử khoảng không sửa được sai lệch đó.

Biểu thức trên cũng chưa phải cơ chế nhận mọi chuỗi hoặc null. Cần xác định kiểu và cách xử lý đầu vào không đọc được theo hợp đồng.

## 11. Áp dụng vào bảng cấp duyệt

### 11.1. Bảng đúng phạm vi

**Điều kiện trước:** Số tiền nguyên dương và chứng từ đủ của cùng lần gửi.

**Input expression:** `validatedAmountVnd`.

**Output clause:** `approverRole`, kiểu chuỗi.

**Hit policy:** Unique — U.

| Rule | Unary test | Output entry |
|---|---|---|
| R01 | `< 20000000` | `"TRUONG_BO_PHAN"` |
| R02 | `>= 20000000` | `"GIAM_DOC"` |

Hai miền không giao nhau và bao phủ số tiền đã xác thực trong phạm vi. Unique quy định không nhiều hơn một rule khớp; việc bao phủ vẫn cần được kiểm tra từ điều kiện.

Nếu muốn viết R01 bằng khoảng hữu hạn `[1..19999999]`, chỉ coi nó tương đương trên miền số nguyên dương đã chốt. Không quên bước xác thực và không thêm giới hạn trên vào R02 khi không có căn cứ.

### 11.2. Điều kiện ngoài miền không có rule cấp thay thế

| Dữ kiện | Xử lý |
|---|---|
| 0, âm, thập phân | Không hợp lệ về số tiền; chưa chọn cấp |
| Số tiền hợp lệ, chứng từ thiếu | Bổ sung trước chọn cấp |
| Số tiền hợp lệ, chứng từ chưa xác nhận | Làm rõ; chưa coi đủ điều kiện |
| Đúng 20 triệu và đủ chứng từ | Giám đốc |
| Ngay dưới 20 triệu và đủ chứng từ | Trưởng bộ phận |

Không thêm một rule không hạn chế trả giám đốc cho các ca chưa biết. Không trả đồng thời “bổ sung” và “giám đốc” để cho rằng quy trình đã xử lý đầy đủ.

Chọn cấp, phân công và quyết định chấp thuận là các kết quả/hành động khác nhau.

## 12. Kiểm chứng khoảng và điều kiện bằng dữ liệu

### 12.1. Ma trận cho một dải minh họa

Dải dưới đây chỉ dùng học cú pháp:

| Giá trị số | `[20000000..30000000]` | `(20000000..30000000)` | `[20000000..30000000)` | `(20000000..30000000]` |
|---:|---|---|---|---|
| 19999999 | false | false | false | false |
| 20000000 | true | false | true | false |
| 25000000 | true | true | true | true |
| 30000000 | true | false | false | true |
| 30000001 | false | false | false | false |

Các ca đúng biên làm lộ khác biệt ngoặc. Một ca 25 triệu nằm giữa không đủ để kiểm tra cách đóng/mở biên.

### 12.2. Ghi cả điều kiện và kết quả mong đợi

Một ca cho bảng chọn cấp cần:

- Phiếu và lần gửi.
- Giá trị số tiền, kiểu và đơn vị.
- Kết quả kiểm tra số tiền.
- Kết quả chứng từ cùng bản.
- Có được chọn cấp không.
- Rule và kết quả kỳ vọng nếu được chọn.
- Bằng chứng thực tế nếu đã thử trên phần thực thi.

Đáp án phải lấy từ căn cứ, không chép lại kết quả hệ thống. Nếu hệ thống dùng sai dấu bằng, lấy nó làm đáp án sẽ che lỗi.

### 12.3. Phân biệt minh họa và bằng chứng thực thi

Đọc bảng hoặc tính bằng tay giúp kiểm tra ý nghĩa của biểu thức. Một prototype có thể cho thấy nhánh mô phỏng. Muốn kết luận cơ chế đang chạy đúng, cần đầu vào thực nhận, logic/phiên bản, kết quả và hành vi sử dụng.

Ẩn trường cấp ở giao diện chưa chứng minh bên trong chưa chọn cấp. Một annotation nói đủ chứng từ không thay bằng chứng thời điểm xác nhận.

Bài không chạy engine FEEL; các biểu thức cần được đối chiếu trong công cụ khi chuyển thành triển khai cụ thể.

## 13. Những lỗi cần phát hiện sớm

| Lỗi | Vì sao sai | Cách diễn đạt đúng hướng |
|---|---|---|
| `> 20000000` cho giám đốc | Bỏ đúng ngưỡng | `>= 20000000` |
| `>= 20000000, < 30000000` để viết một dải | Dấu phẩy là hoặc, vùng quá rộng | `[20000000..30000000)` trong ví dụ dải |
| `not("THIEU")` để xác nhận đủ | Chưa xác nhận cũng khác THIEU | Kiểm tra rõ DU theo miền |
| Dùng `-` như thiếu dữ liệu | Nó không hạn chế điều kiện | Dùng trạng thái được định nghĩa |
| Dùng khoảng để kiểm tra nguyên | Khoảng số vẫn chứa thập phân | Kiểm tra miền riêng trước |
| Dùng chuỗi `"20000000"` như số | Khác kiểu | Ánh xạ/kiểm tra theo hợp đồng |
| Cột trái đứng trước nên coi đã kiểm tra trước | Bảng mô tả điều kiện, không tổ chức task | Thể hiện và ghi nhận thứ tự trong quy trình |
| Annotation đúng nhưng biểu thức sai | Chú thích không đổi logic | Sửa biểu thức theo căn cứ |
| Mặc định giám đốc khi chưa xác định | Tạo quyền/kết quả chưa có căn cứ | Giữ chưa chọn và làm rõ |
| Đặt rule rộng để hết khoảng trống | Có thể che rule hoặc tạo giao nhau | Phân tích miền và hit policy |

Không phải lỗi nào cũng sửa bằng một toán tử. Nếu dữ liệu bị trộn phiên bản hoặc điều kiện gọi sai, cần sửa cả hợp đồng và nơi sử dụng.

## 14. Gắn kết quả với chỉ số đúng phạm vi

Bài dùng các quy ước:

```text
Chờ tại hàng đợi duyệt
  = Thực tế bắt đầu xem xét
    − Thời điểm phân công/đưa vào hàng đợi

Tỷ lệ sai cấp
  = Phiếu đủ điều kiện sai ở lần phân công đầu
    / Phiếu đủ điều kiện đã có lần phân công đầu
    × 100%
```

Đủ điều kiện nghĩa là số tiền nguyên dương và chứng từ đủ tại lúc liên quan. Sửa cấp không xóa lỗi đầu. Phiếu chưa đủ điều kiện bị phân công là lỗi đầu vào riêng, không đưa vào mẫu số sai cấp. Mẫu số bằng 0 thì chưa xác định.

Phiếu chưa bắt đầu báo tuổi hàng đợi, không gán chờ bằng 0. Đã bắt đầu nhưng thiếu mốc báo thiếu dữ liệu. Hoàn tất quyết định không thay bắt đầu. Thời gian chuẩn bị/bổ sung ngoài hàng đợi cần phép đo riêng.

Ví dụ độc lập:

- 5 phiếu đủ điều kiện đã phân công, 1 sai lần đầu rồi sửa: sai cấp 20%.
- 3 phiếu có chờ 10, 20, 30 phút: trung bình 20 phút trên 3.
- 1 phiếu chưa bắt đầu có tuổi hàng đợi 40 phút: báo riêng.
- 1 phiếu đã bắt đầu nhưng thiếu mốc: báo thiếu dữ liệu.

Sửa dấu ngưỡng trong FEEL có thể xử lý một nguyên nhân sai cấp. Cần giữ đầu vào, phiên bản, rule khớp, kết quả trả và phân công đầu để biết lỗi thật sự ở đâu. Đầu ra đúng nhưng phân công sai là vấn đề khác.

## 15. Thực hành

Phần này chỉ chứa đề bài. Hãy tự hoàn thành trước khi đọc phần tự đối chiếu.

### Bài 1. Đọc khoảng

Với các giá trị 10, 15 và 20, xác định kết quả của:

1. `[10..20]`.
2. `(10..20)`.
3. `[10..20)`.
4. `(10..20]`.
5. `10, 20` trong input entry.
6. `not(10, 20)`.

Nêu vì sao chỉ thử giá trị 15 không đủ kiểm tra hai biên của một khoảng.

### Bài 2. Sửa điều kiện kết hợp

Đánh giá các ý định và cách viết:

| Ý định | Cách đang viết |
|---|---|
| Từ 20 triệu đến dưới 30 triệu | `>= 20000000, < 30000000` |
| Chứng từ đã đủ | `not("THIEU")` trên miền DU/THIEU/CHUA_XAC_NHAN |
| Giá trị chưa được cung cấp | `-` |
| Số tiền nguyên dương dưới 20 triệu | `(0..20000000)` nhưng chưa kiểm tra tính nguyên |
| Điều kiện từ 20 triệu dạng biểu thức đầy đủ | `>= 20000000` đặt ở ô yêu cầu biểu thức độc lập |

Với mỗi dòng, nêu lỗi và cách viết hoặc việc làm rõ phù hợp. Các mốc 20–30 triệu chỉ là dải học cú pháp, không phải quy tắc phân cấp mới.

### Bài 3. Đọc một rule nhiều cột

Rule có:

- Input expression 1: amountCheckStatus; entry: `"HOP_LE"`.
- Input expression 2: documentStatus; entry: `"THIEU", "CHUA_XAC_NHAN"`.

Yêu cầu:

1. Viết biểu thức đầy đủ tương đương có ngoặc.
2. Thử HOP_LE/THIEU, HOP_LE/DU, CHUA_KIEM_TRA/THIEU.
3. Phân biệt hoặc trong một ô với và giữa hai ô.
4. Nêu vì sao rule này không tự chứng minh thứ tự kiểm tra.
5. Nếu cần đầu ra hành động cụ thể cho từng trạng thái chứng từ, đề xuất cách tách rõ.

### Bài 4. Lần theo các phiếu

| Ca | Số tiền, đồng | Chứng từ được cung cấp |
|---|---:|---|
| C01 | 0 | Đủ |
| C02 | -1.000 | Thiếu |
| C03 | 19.500.000,5 | Đủ |
| C04 | 19.999.999 | Đủ |
| C05 | 20.000.000 | Đủ |
| C06 | 20.000.000 | Thiếu |
| C07 | 25.000.000 | Chưa xác nhận |

Với mỗi ca, nêu có được chọn cấp không, unary test khớp nếu được chọn và việc tiếp theo. Không làm tròn hoặc kiểm tra chứng từ trước để bỏ qua số tiền không hợp lệ.

### Bài 5. Kiểm tra phép đo

Dùng ví dụ mục 14:

1. Tính sai cấp và chờ trung bình.
2. Nêu cách báo phiếu chưa bắt đầu và phiếu đã bắt đầu thiếu mốc.
3. Nếu có thêm phiếu thiếu chứng từ bị phân công, đưa vào đâu?
4. Có được dùng khoảng thời gian từ phân công đến hoàn tất như chờ không?
5. Nếu dùng `< 20000000` đúng nhưng phiếu đúng 20 triệu vẫn đến trưởng bộ phận, cần tìm bằng chứng nào?

## 16. Tự đối chiếu

### Đối chiếu Bài 1

| Giá trị | [10..20] | (10..20) | [10..20) | (10..20] | 10, 20 | not(10, 20) |
|---:|---|---|---|---|---|---|
| 10 | true | false | true | false | true | false |
| 15 | true | true | true | true | false | true |
| 20 | true | false | false | true | true | false |

15 nằm giữa nên các khoảng đều chứa nó. Chỉ thử 15 không cho biết biên nào đóng hoặc mở. Dấu phẩy giữa 10 và 20 chỉ chọn hai điểm, không tạo khoảng.

### Đối chiếu Bài 2

Dòng 1 dùng hoặc, không phải và. Có thể viết `[20000000..30000000)` hoặc biểu thức đầy đủ lặp tên dữ liệu với and.

Dòng 2 nhận thêm CHUA_XAC_NHAN ngoài ý định. Muốn đủ thì kiểm tra rõ DU.

Dòng 3 không thể dùng dấu gạch để xác định thiếu dữ liệu; cần trạng thái/hợp đồng phù hợp.

Dòng 4 không kiểm tra tính nguyên, vẫn chứa số thập phân. Phải xác nhận nguyên dương trước; không làm tròn.

Dòng 5 thiếu tên dữ liệu trong vị trí biểu thức độc lập. Viết `amountVnd >= 20000000`. Cách `>= 20000000` phù hợp làm unary test khi input clause đã cung cấp giá trị.

### Đối chiếu Bài 3

Biểu thức đầy đủ:

```feel
amountCheckStatus = "HOP_LE"
and
(documentStatus = "THIEU" or documentStatus = "CHUA_XAC_NHAN")
```

HOP_LE/THIEU thỏa. HOP_LE/DU không thỏa. CHUA_KIEM_TRA/THIEU không thỏa.

Dấu phẩy tạo hoặc giữa hai mã chứng từ, nhưng điều kiện số tiền vẫn phải cùng đúng. Việc có dữ liệu ở hai cột không chứng minh thời điểm hoặc người tạo chúng.

Có thể tách hai rule: HOP_LE và THIEU trả hướng bổ sung; HOP_LE và CHUA_XAC_NHAN trả hướng làm rõ. Đây là tổ chức đầu ra để người sử dụng biết việc cụ thể, chưa chọn cấp.

### Đối chiếu Bài 4

| Ca | Được chọn cấp? | Kết quả hoặc việc tiếp |
|---|---|---|
| C01 | Không | Số tiền 0 không hợp lệ, phản hồi sửa theo giả định |
| C02 | Không | Số âm không hợp lệ; chưa đi trước sang chứng từ |
| C03 | Không | Có phần thập phân, không làm tròn |
| C04 | Có sau đủ điều kiện | `< 20000000`, trưởng bộ phận |
| C05 | Có sau đủ điều kiện | `>= 20000000`, giám đốc |
| C06 | Không | Bổ sung chứng từ trước; chưa có cấp |
| C07 | Chưa | Làm rõ kết quả chứng từ, chưa coi đủ |

Thông tin chứng từ có trong đề của C01–C03 không có nghĩa quy trình đã được phép kiểm tra nó trước. Số tiền vẫn là điều kiện đầu tiên.

C05 và C06 cùng số tiền nhưng khác phạm vi được đánh giá cấp. Không tính sẵn giám đốc cho C06.

### Đối chiếu Bài 5

Sai cấp **1/5 = 20%**; chờ trung bình **20 phút** trên ba phiếu đủ hai mốc.

Báo một phiếu đang chờ tuổi 40 phút và một phiếu đã bắt đầu thiếu mốc. Không thay cả hai bằng 0.

Phiếu thiếu chứng từ bị phân công là lỗi đầu vào riêng, không đưa vào mẫu số sai cấp của bài. Vẫn cần báo để tỷ lệ sai cấp không che lỗi khác.

Từ phân công đến hoàn tất có cả công đoạn xem xét, nên không thay khoảng chờ đến bắt đầu thực tế.

Cần đầu vào thực nhận, kiểu/đơn vị/phiên bản, điều kiện mọi rule, hit policy, rule khớp, đầu ra và phân công đầu. Một ô dưới ngưỡng đúng chưa chứng minh nhánh từ ngưỡng, nơi gọi hoặc ánh xạ đều đúng.

## 17. Hoàn thiện điều kiện để sử dụng

Một unary test dễ đọc cần giá trị đầu vào và miền rõ. Một khoảng cần biên được hiểu đúng. Một điều kiện kết hợp cần phân biệt hoặc trong ô, và giữa các ô và thứ tự công việc ngoài bảng.

Khi sửa, xem lại ca biên, dữ liệu chưa xác nhận, trạng thái mới và các nơi sử dụng. Chỉ đổi ký hiệu nhỏ vẫn có thể làm một vùng dữ liệu nhận kết quả khác.

Hồ sơ BA nên nối quy tắc nguồn, input clause, unary test, đầu ra, ví dụ và bằng chứng thực hiện. Nhờ đó, các biểu thức ngắn không che đi điều kiện nghiệp vụ quan trọng.
