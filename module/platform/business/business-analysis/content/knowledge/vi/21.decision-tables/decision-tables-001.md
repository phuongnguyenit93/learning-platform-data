# Chuyển mô tả quy tắc thành input clause, output clause và rule

Một mô tả như “phiếu dưới 20 triệu thì trưởng bộ phận duyệt, từ 20 triệu thì giám đốc” chưa thể đưa ngay thành một bảng quyết định đáng tin cậy. BA cần biết đang trả lời câu hỏi gì, đầu vào nào đã được kiểm tra, mỗi điều kiện có nghĩa ra sao và đầu ra sẽ được dùng vào việc gì.

Bài học hướng dẫn chuyển mô tả nghiệp vụ thành **input clause**, **output clause** và **rule**. Tình huống xuyên suốt là xác định cấp duyệt của phiếu đề nghị chi. Các tên biến, mã bảng và mã vai trò là quy ước thực hành; bảng Markdown minh họa cấu trúc và logic, không phải một tệp DMN đã sẵn sàng triển khai.

## 1. Kết quả cần đạt

Sau bài học, người học có thể:

- Tách câu hỏi quyết định, điều kiện áp dụng và kết quả cần trả.
- Phân biệt input clause với input entry, output clause với output entry.
- Chuyển từng phát biểu nghiệp vụ thành dòng quy tắc.
- Đọc quan hệ giữa các điều kiện trong cùng dòng.
- Giữ đúng điều kiện số tiền và chứng từ trước khi chọn cấp.
- Nhận diện thiếu giá trị biên, chồng lấn và đầu ra sai ý nghĩa.
- Viết ví dụ để đối chiếu nội dung bảng và cách sử dụng kết quả.

## 2. Chốt câu hỏi trước khi tạo cột

Bảng quyết định cần trả lời một câu hỏi cụ thể. Với dữ kiện bài, câu hỏi là:

> Phiếu đã đủ điều kiện cần cấp nào xem xét?

Đầu ra là vai trò: **trưởng bộ phận** hoặc **giám đốc**. Nó chưa phải quyết định đồng ý khoản chi.

Nếu đặt câu hỏi “phiếu này có được chi không?”, dữ kiện hiện có chưa đủ. Ngưỡng chỉ xác định cấp có trách nhiệm, chưa cung cấp toàn bộ tiêu chí chấp thuận nội dung.

### 2.1. Dữ kiện bắt buộc

1. Trước tiên kiểm tra số tiền là số nguyên dương. Số 0, số âm và số có phần thập phân không hợp lệ; không làm tròn hoặc thay giá trị để vượt kiểm tra.
2. Nếu số tiền hợp lệ nhưng phiếu thiếu chứng từ, trả bổ sung trước khi chọn cấp duyệt.
3. Với phiếu có số tiền hợp lệ và đủ chứng từ:
   - Dưới 20.000.000 đồng: trưởng bộ phận duyệt.
   - Từ 20.000.000 đồng, gồm đúng ngưỡng: giám đốc duyệt.
4. Đo thời gian chờ và tỷ lệ sai cấp.

Bài chưa có danh mục chứng từ, SLA, ủy quyền hoặc chính sách tự duyệt. Không tự bổ sung chúng vào bảng.

### 2.2. Phạm vi bảng chọn cấp

Bảng **DT-TIER** chỉ được sử dụng khi:

- Số tiền của lần gửi đã được xác nhận nguyên dương.
- Chứng từ của lần gửi đã được xác nhận đủ.
- Các kết quả thuộc cùng mã phiếu và phiên bản dữ liệu.

Vì vậy, không đưa phiếu số tiền 0 hoặc thiếu chứng từ vào bảng rồi mong một dòng mặc định xử lý thay toàn bộ quy trình.

Trong bài, người đề nghị sửa/bổ sung và kế toán xác nhận đầu vào là giả định tổ chức thực hành. Sau gửi lại, dùng dữ liệu hiện tại và kiểm tra lại từ số tiền trước. Cách phân công vai trò không làm thay đổi các quy tắc bắt buộc.

## 3. Bốn thành phần hay bị gọi lẫn

| Thành phần | Ý nghĩa | Ví dụ trong DT-TIER |
|---|---|---|
| Input clause | Khai báo một khía cạnh đầu vào cần đánh giá; có biểu thức đầu vào và thông tin liên quan | Cột “Số tiền đã xác thực, VND”, biểu thức `amountVnd` |
| Input entry | Điều kiện của một rule đối với input clause tương ứng | `< 20000000` |
| Output clause | Khai báo một kết quả mà bảng trả; có tên và kiểu thích hợp | Cột `approverRole`, kiểu chuỗi |
| Output entry | Biểu thức tạo giá trị đầu ra của một rule | `"TRUONG_BO_PHAN"` |
| Rule | Một dòng gồm các input entry và output entry tương ứng | Số tiền dưới 20 triệu → trưởng bộ phận |

Một input clause không phải chỉ một ô điều kiện. Nó là khai báo ở cấp cột; mỗi rule đưa ra input entry riêng cho cột đó.

Tương tự, output clause nói **loại kết quả** cần trả. Output entry nói **giá trị cụ thể** khi một dòng được áp dụng.

### 3.1. Header không phải một rule

Tên bảng, tên cột, kiểu dữ liệu, miền giá trị và hit policy là thông tin cấu trúc. Chúng không được đếm như các dòng quy tắc.

Cột số thứ tự hoặc mã rule giúp quản lý và giải thích. Nó không tự là một input clause và không có nghĩa “dòng trên được ưu tiên” trong mọi loại bảng.

### 3.2. Mô tả dễ đọc và biểu thức cần giữ cùng nghĩa

Nhãn “Số tiền” giúp người đọc nghiệp vụ hiểu, nhưng biểu thức cần chỉ đúng dữ liệu. Trong ví dụ, dùng `amountVnd` với nghĩa số tiền đã xác thực, đơn vị đồng Việt Nam.

Nếu nhãn nói đồng nhưng dữ liệu thực nhận là nghìn đồng, phép so sánh vẫn có thể chạy mà kết quả sai. Tên đẹp chưa thay hợp đồng dữ liệu.

## 4. Bước 1 — Trích điều kiện, kết quả và điều kiện tiên quyết

Tách mô tả thành các nhóm:

| Nội dung được cung cấp | Loại thông tin | Cách đưa vào thiết kế |
|---|---|---|
| Số tiền phải nguyên dương | Kiểm tra hợp lệ | Thực hiện trước, không tự làm tròn |
| Thiếu chứng từ phải bổ sung trước chọn cấp | Điều kiện/thứ tự được phép đánh giá | Giữ ngoài bước chọn cấp và trong hợp đồng bảo vệ |
| Dưới 20 triệu thuộc trưởng bộ phận | Điều kiện–kết quả của bảng chọn cấp | Một rule |
| Từ 20 triệu thuộc giám đốc | Điều kiện–kết quả của bảng chọn cấp | Một rule |
| Đo chờ và sai cấp | Yêu cầu ghi nhận và định nghĩa chỉ số | Gắn với đánh giá, phân công và sự kiện xem xét |

Không phải mọi danh từ trong mô tả đều cần trở thành input clause. Mã phiếu và phiên bản cần để liên kết kết quả, nhưng chúng không làm thay đổi ngưỡng trong DT-TIER.

Chứng từ là điều kiện bắt buộc trước bảng. Nếu toàn bộ tập được đưa vào bảng đã được xác nhận đủ chứng từ, không cần lặp một cột “Đủ” trong mọi rule chỉ để có thêm cột.

Tuy vậy, điều kiện đó phải được ghi rõ và thực hiện thật. Bỏ cột không có nghĩa được bỏ kiểm tra.

## 5. Bước 2 — Khai báo input clause

### 5.1. Khai báo minh họa

| Thuộc tính | Giá trị thực hành |
|---|---|
| Nhãn dễ đọc | Số tiền đã xác thực, VND |
| Input expression | `amountVnd` |
| Kiểu dữ liệu logic | Số |
| Miền nghiệp vụ được phép đưa vào bảng | Số nguyên lớn hơn 0 |
| Đơn vị | Đồng Việt Nam |
| Nguồn | Kết quả kiểm tra số tiền của lần gửi liên quan |
| Điều kiện trước | Chứng từ cùng lần gửi đã được xác nhận đủ |

Kiểu số không tự bảo đảm giá trị là số nguyên dương. Một giá trị số như 0 hoặc 19.500.000,5 vẫn cần kiểm tra hợp lệ trước bảng.

Không khai báo `amountVnd` là chuỗi rồi dựa vào cách so sánh chữ để xác định ngưỡng. Hợp đồng chuyển dữ liệu từ biểu mẫu hoặc API sang số cần rõ; không tự diễn giải mọi định dạng đầu vào theo một cách đoán.

### 5.2. Input expression không nhất thiết luôn là tên một trường

Một input expression có thể tham chiếu hoặc tính ra giá trị cần đánh giá. Trong bài dùng trực tiếp `amountVnd` để giữ nghĩa rõ.

Nếu chọn một biểu thức có tính toán, BA cần biết công thức, đơn vị và căn cứ. Không đưa phép làm tròn vào input expression để biến số tiền không hợp lệ thành hợp lệ.

Việc chọn biểu thức cũng không được âm thầm đổi câu hỏi từ “số tiền của phiếu” sang một tổng hoặc giá trị điều chỉnh khác.

## 6. Bước 3 — Khai báo output clause

| Thuộc tính | Giá trị thực hành |
|---|---|
| Tên đầu ra | `approverRole` |
| Nhãn | Cấp duyệt theo quy tắc |
| Kiểu | Chuỗi |
| Các giá trị dùng trong bảng | `"TRUONG_BO_PHAN"`, `"GIAM_DOC"` |
| Ý nghĩa | Vai trò phải nhận phiếu đủ điều kiện để xem xét |
| Nơi sử dụng | Bước định tuyến và phân công tương ứng |

Tập mã là quy ước thực hành. Cần ánh xạ mỗi mã đến nghĩa nghiệp vụ; không để phía sử dụng đoán qua cách viết hoa hoặc tên hiển thị.

### 6.1. Chọn đúng ý nghĩa đầu ra

Những tên sau dễ gây nhầm:

- `approved`: có thể bị hiểu là đã chấp thuận.
- `approver`: chưa rõ vai trò hay người cụ thể.
- `result`: quá chung, khó biết bên nhận phải dùng ra sao.

`approverRole` trong bài là vai trò, chưa phải tài khoản cụ thể hoặc quyết định về khoản chi.

Nếu cần người nhận cụ thể, bước ánh xạ vai trò sang người phải có dữ liệu và quy tắc tổ chức được xác nhận. Không tự tạo tên hoặc quyền thay thế từ bảng ngưỡng.

### 6.2. Output entry là một biểu thức đầu ra

Trong phần bảng dùng biểu thức theo cách viết DMN/FEEL cơ bản:

- `"GIAM_DOC"` là giá trị chuỗi.
- `20000000` là giá trị số.
- Hai giá trị này không cùng kiểu và không thể thay tùy ý.

Nếu một mã chuỗi được viết không có dấu ngoặc kép trong ngữ cảnh biểu thức, nó có thể bị hiểu là tên để tham chiếu thay vì một hằng chuỗi. Cần phân biệt bảng diễn giải nghiệp vụ với biểu thức dùng để thực thi.

Các ví dụ trong bài dùng ngoặc kép để làm rõ output entry là mã chuỗi.

## 7. Bước 4 — Tạo rule từ từng phát biểu

Phát biểu thứ nhất:

> Với phiếu đủ điều kiện, dưới 20 triệu thuộc trưởng bộ phận.

Chuyển thành:

- Input clause: số tiền đã xác thực.
- Input entry: `< 20000000`.
- Output clause: cấp theo quy tắc.
- Output entry: `"TRUONG_BO_PHAN"`.

Phát biểu thứ hai:

> Với phiếu đủ điều kiện, từ 20 triệu thuộc giám đốc.

Chuyển thành:

- Cùng input clause.
- Input entry: `>= 20000000`.
- Cùng output clause.
- Output entry: `"GIAM_DOC"`.

### 7.1. Bảng hoàn chỉnh ở mức minh họa

**Câu hỏi:** Phiếu đã đủ điều kiện cần cấp nào xem xét?

**Điều kiện trước:** Số tiền nguyên dương và chứng từ đủ, cùng phiếu/lần gửi.

**Hit policy lựa chọn:** Unique — U.

| Mã rule | Input clause: Số tiền đã xác thực, VND — `amountVnd` | Output clause: Cấp theo quy tắc — `approverRole` |
|---|---|---|
| R01 | `< 20000000` | `"TRUONG_BO_PHAN"` |
| R02 | `>= 20000000` | `"GIAM_DOC"` |

Hai rule tách đúng giá trị bằng 20 triệu vào giám đốc.

Số 20000000 trong biểu thức được viết không có dấu phân nhóm để rõ cú pháp. Trong phần giải thích tiếng Việt, 20.000.000 đồng có cùng ý nghĩa số lượng.

### 7.2. Vì sao dùng Unique trong ví dụ?

Unique yêu cầu không có nhiều hơn một rule khớp cho một đầu vào. Nó phù hợp với câu hỏi chỉ có một cấp theo hai miền không chồng lấn.

Unique không tự bảo đảm mọi đầu vào đều có rule khớp. Độ bao phủ vẫn phải được kiểm tra. Trong DT-TIER, hai điều kiện bao phủ miền số tiền nguyên dương đã xác thực.

Nếu không có rule khớp hoặc có nhiều rule khớp trái hợp đồng, cần tìm dữ liệu hoặc logic sai. Không tự đưa về giám đốc, trưởng bộ phận hoặc kết thúc thành công.

Với Unique, hai rule cùng khớp vẫn không phù hợp dù chúng tình cờ trả cùng một giá trị. Không dùng kết quả giống nhau để che chồng lấn.

## 8. Cách đọc một dòng có nhiều input clause

Trong một rule, các điều kiện ở các input clause khác nhau cùng phải thỏa mãn. Đây là quan hệ **và** giữa các ô điều kiện trong dòng.

Để minh họa nhiều cột mà không chọn cấp trước chứng từ, xem một bảng khác có câu hỏi:

> Với phiếu đã qua kiểm tra số tiền, đầu vào cần bổ sung hay đã sẵn sàng?

Phạm vi bảng này là số tiền đã hợp lệ. Nó chỉ trả trạng thái sẵn sàng, không trả cấp duyệt.

| Mã | Input: `amountValid` | Input: `documentStatus` | Output: `readiness` |
|---|---|---|---|
| Q01 | `true` | `"THIEU"` | `"CAN_BO_SUNG"` |
| Q02 | `true` | `"DU"` | `"SAN_SANG"` |
| Q03 | `true` | `"CHUA_XAC_NHAN"` | `"CAN_LAM_RO"` |

Q02 chỉ khớp khi số tiền hợp lệ **và** chứng từ đủ. Chỉ một điều kiện đúng chưa đủ để áp dụng dòng.

Cột `amountValid` trong bảng minh họa được giữ để học cách đọc nhiều input clause; nếu hợp đồng đã bảo đảm mọi đầu vào đều hợp lệ, có thể cân nhắc bỏ cột lặp. Điều kiện nghiệp vụ vẫn phải được giữ ở nơi tạo dữ liệu.

### 8.1. Ký hiệu không quan tâm không có nghĩa dữ liệu rỗng

Trong một input entry DMN, dấu `-` thể hiện điều kiện không hạn chế giá trị ở ô đó. Nó không có nghĩa bắt buộc thiếu dữ liệu, chưa kiểm tra hoặc giá trị bằng 0.

Ví dụ một ô `-` ở cột số tiền không tự thực hiện kiểm tra nguyên dương. Nó cũng không cho phép bỏ qua hợp đồng kiểu hoặc điều kiện trước.

Trong bảng nghiệp vụ, nếu muốn nói “chưa xác nhận chứng từ”, hãy dùng một trạng thái được định nghĩa như `"CHUA_XAC_NHAN"`, không dùng dấu gạch rồi mong người đọc hiểu là thiếu dữ liệu.

### 8.2. Một dòng không phải một chuỗi thao tác

Các ô input entry nói điều kiện khớp, không nói chạy kiểm tra từ trái sang phải. Đưa cột số tiền trước cột chứng từ không tự chứng minh hệ thống đã kiểm tra số tiền trước.

Thứ tự nghiệp vụ phải được tổ chức trong quy trình và được hỗ trợ bởi dữ liệu sự kiện. Bảng sẵn sàng sử dụng kết quả kiểm tra; nó không tự tạo các hoạt động kiểm tra đó.

## 9. Đọc bảng từ một phiếu cụ thể

### Phiếu A: 19.999.999 đồng, đủ chứng từ

1. Số tiền đã được xác nhận nguyên dương.
2. Chứng từ đã được xác nhận đủ.
3. DT-TIER nhận `amountVnd = 19999999`.
4. R01 khớp; R02 không khớp.
5. Đầu ra là `"TRUONG_BO_PHAN"`.
6. Quy trình dùng vai trò đó để phân công; chưa có quyết định chấp thuận khoản chi.

### Phiếu B: 20.000.000 đồng, đủ chứng từ

R01 không khớp vì giá trị không dưới ngưỡng. R02 khớp vì có bao gồm bằng. Đầu ra là `"GIAM_DOC"`.

### Phiếu C: 20.000.000 đồng, thiếu chứng từ

Chưa đến DT-TIER. Hướng xử lý là bổ sung trước chọn cấp. Không tính sẵn `"GIAM_DOC"` rồi giữ lại để dùng sau.

### Phiếu D: 19.500.000,5 đồng

Không qua kiểm tra số nguyên dương, dù phép so sánh với 20 triệu có thể cho một kết quả số học. Không làm tròn và không gọi bảng chọn cấp.

Một bảng chỉ có điều kiện `< 20000000` vẫn khớp với số thập phân hoặc số 0 nếu bị gọi sai. Đó là lý do miền dữ liệu và điều kiện gọi không thể chỉ nằm trong suy nghĩ của người viết bảng.

## 10. Các lỗi khi chuyển mô tả sang bảng

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Chưa chốt câu hỏi | Đầu ra lẫn cấp duyệt với chấp thuận | Viết rõ câu hỏi và nghĩa kết quả |
| Dùng số tiền thô như đã xác thực | 0, âm hoặc thập phân có thể khớp nhánh | Kiểm tra trước, giữ giá trị gốc |
| Bỏ điều kiện chứng từ | Chọn cấp quá sớm | Ghi điều kiện gọi và kiểm chứng thực hiện |
| Viết `> 20000000` | Bỏ sót đúng ngưỡng trong nhánh giám đốc | Dùng `>= 20000000` theo dữ kiện |
| Hai dòng cùng chứa bằng ngưỡng | Có thể khớp nhiều rule | Tách miền, kiểm tra với Unique |
| Dùng “còn lại” không giới hạn phạm vi | Đầu vào chưa đạt cũng nhận cấp | Nêu miền và xử lý thiếu/sai trước |
| Đưa thao tác “gửi email” vào output cấp | Trộn kết quả với hoạt động | Trả vai trò; quy trình tổ chức hành động |
| Dùng `-` như thiếu dữ liệu | Đọc sai điều kiện khớp | Định nghĩa trạng thái chưa biết riêng |
| Chỉ kiểm tra giá trị cuối | Bỏ lỗi chọn cấp trước chứng từ | Ghi sự kiện và thời điểm liên quan |
| Mọi rule chạy đúng trong ví dụ nhưng phân công sai | Nơi sử dụng kết quả không khớp | Kiểm tra ánh xạ đầu ra sang công việc |

Không sửa dữ kiện để làm bảng đơn giản hơn. Nếu chưa đủ thông tin về một ngoại lệ, ghi câu hỏi thay vì thêm một rule có kết quả tự chọn.

## 11. Bảng quyết định phải nối được với bằng chứng

Một lần đánh giá nên liên kết:

- Mã phiếu và phiên bản đầu vào.
- Kết quả kiểm tra số tiền và chứng từ.
- Bảng/phiên bản logic đã dùng.
- Rule khớp và đầu ra nếu thiết kế ghi nhận.
- Thời điểm đánh giá.
- Phân công đầu thực tế và các lần sửa.

Mã rule giúp giải thích, nhưng “R02 khớp” chưa chứng minh logic R02 đúng. Vẫn phải đối chiếu với căn cứ nghiệp vụ và dữ liệu đã dùng.

### 11.1. Phân biệt ba thời điểm

| Thời điểm | Ý nghĩa |
|---|---|
| Đánh giá bảng | Có kết quả cấp theo logic của lần đó |
| Phân công | Công việc được đưa đến vai trò nhận |
| Bắt đầu xem xét | Người nhận thực tế bắt đầu xử lý |

Thời gian tính bảng không phải thời gian chờ duyệt. Đầu ra đúng cũng chưa chứng minh người đúng vai trò đã xem xét hoặc quyết định.

### 11.2. Quy ước đo thực hành

```text
Chờ tại hàng đợi duyệt
  = Thực tế bắt đầu xem xét
    − Thời điểm phân công/đưa vào hàng đợi

Tỷ lệ sai cấp
  = Phiếu đủ điều kiện sai ở lần phân công đầu
    / Phiếu đủ điều kiện đã có lần phân công đầu
    × 100%
```

Đủ điều kiện là số tiền nguyên dương và chứng từ đủ tại lúc liên quan. Sửa cấp không xóa lỗi đầu. Phiếu chưa đủ điều kiện bị phân công là lỗi đầu vào riêng, không đưa vào mẫu số sai cấp.

Mẫu số bằng 0 thì tỷ lệ chưa xác định. Phiếu chưa bắt đầu báo tuổi hàng đợi, không dùng 0 làm chờ kết thúc. Phiếu đã bắt đầu nhưng thiếu mốc báo thiếu dữ liệu; thời điểm hoàn tất không thay mốc bắt đầu.

Thời gian chuẩn bị hoặc bổ sung ngoài hàng đợi cần phép đo riêng. Không suy SLA hoặc quyền chuyển cấp từ các công thức này.

## 12. Thực hành

Phần này chỉ chứa đề bài. Hãy hoàn thành trước khi xem phần tự đối chiếu.

### Bài 1. Chuyển mô tả thành cấu trúc bảng

Dùng quy tắc ngưỡng đã cho:

1. Viết câu hỏi của DT-TIER.
2. Nêu điều kiện trước khi gọi.
3. Khai báo input clause: nhãn, input expression, kiểu, đơn vị và miền.
4. Khai báo output clause và nghĩa các mã.
5. Viết hai rule với input entry và output entry.
6. Giải thích ý nghĩa Unique và điều nó không tự bảo đảm.

Không thêm chính sách tự duyệt hoặc ủy quyền.

### Bài 2. Đọc và sửa bảng

Một bảng được ghi như sau:

| Rule | `amountVnd` | `approverRole` |
|---|---|---|
| R1 | `<= 20000000` | `"TRUONG_BO_PHAN"` |
| R2 | `>= 20000000` | `"GIAM_DOC"` |
| R3 | `-` | `"GIAM_DOC"` |

Người viết nói R3 dùng cho dữ liệu chưa rõ và dòng trên được chọn trước.

Yêu cầu:

1. Nêu các vấn đề nếu bảng dùng Unique.
2. Chỉ ra kết quả tại đúng 20 triệu.
3. Giải thích vì sao R3 không có nghĩa “chỉ thiếu dữ liệu”.
4. Viết lại bảng phù hợp căn cứ.
5. Nêu nơi xử lý số tiền không hợp lệ hoặc chứng từ thiếu.

### Bài 3. Lần theo ca kiểm chứng

Các trường hợp độc lập:

| Ca | Số tiền, đồng | Chứng từ được cung cấp |
|---|---:|---|
| C01 | 0 | Đủ |
| C02 | -1.000 | Thiếu |
| C03 | 19.500.000,5 | Đủ |
| C04 | 19.999.999 | Đủ |
| C05 | 20.000.000 | Đủ |
| C06 | 20.000.000 | Thiếu |
| C07 | 25.000.000 | Chưa xác nhận |

Với mỗi ca, nêu có được đưa vào DT-TIER không, rule khớp nếu được đưa vào, và việc tiếp theo. Phân biệt dữ kiện chứng từ được cung cấp trong đề với việc quy trình đã kiểm tra nó sau bước số tiền.

### Bài 4. Đối chiếu bảng với thực hiện

Dữ liệu giả lập cùng ngày, theo giờ lịch; chốt 10:00. Số tiền/chứng từ là dữ liệu tại phân công đầu.

| Phiếu | Số tiền, đồng | Chứng từ | Cấp đầu | Phân công | Bắt đầu xem xét |
|---|---:|---|---|---|---|
| H01 | 19.000.000 | Đủ | Trưởng bộ phận | 09:00 | 09:10 |
| H02 | 20.000.000 | Đủ | Trưởng bộ phận | 09:05 | 09:25 |
| H03 | 25.000.000 | Đủ | Giám đốc | 09:20 | Chưa bắt đầu |
| H04 | 21.000.000 | Đủ | Giám đốc | 09:30 | Đã bắt đầu, thiếu mốc |
| H05 | 20.000.000 | Thiếu | Giám đốc | 09:35 | Chưa bắt đầu |

H02 sửa sang giám đốc lúc 09:15; chưa ai thực tế xem xét trước 09:25.

Yêu cầu:

1. Xác định cấp đúng theo bảng cho nhóm đủ điều kiện.
2. Tính tỷ lệ sai cấp.
3. Tính chờ trung bình trên nhóm đủ hai mốc.
4. Báo riêng H03–H05.
5. Nêu bằng chứng cần để phân biệt H02 do bảng trả sai hay nơi phân công dùng sai đầu ra.

## 13. Tự đối chiếu

### Đối chiếu Bài 1

Câu hỏi là cấp nào xem xét phiếu đã đủ điều kiện. Input clause là số tiền đã xác thực `amountVnd`, kiểu số, đơn vị VND, miền số nguyên dương. Chứng từ cùng lần gửi phải đủ trước khi gọi.

Output clause `approverRole` trả mã vai trò, không trả quyết định chấp thuận. R01 dùng `< 20000000` trả `"TRUONG_BO_PHAN"`; R02 dùng `>= 20000000` trả `"GIAM_DOC"`.

Unique yêu cầu nhiều nhất một rule khớp. Nó không tự chứng minh tính bao phủ hoặc làm cho đầu vào không hợp lệ thành hợp lệ. Trong miền đã xác thực, hai điều kiện của bảng đúng vừa không giao nhau vừa bao phủ ngưỡng.

### Đối chiếu Bài 2

Tại đúng 20 triệu, R1 và R2 cùng khớp; R3 không hạn chế nên cũng khớp. Với Unique, điều đó không hợp lệ. Không dùng thứ tự dòng để chọn một rule rồi gọi là đã đáp ứng Unique.

Ngay cả khi số tiền dưới hoặc trên ngưỡng, R3 vẫn có thể khớp cùng một dòng khác. Dấu `-` không phải điều kiện chỉ dành cho dữ liệu thiếu.

Bảng đúng cho miền đủ điều kiện chỉ cần:

- `< 20000000` → `"TRUONG_BO_PHAN"`.
- `>= 20000000` → `"GIAM_DOC"`.

Đầu vào không hợp lệ được xử lý trước. Thiếu chứng từ được bổ sung trước chọn cấp. Dữ liệu chưa xác nhận cần làm rõ, không tự mặc định giám đốc.

### Đối chiếu Bài 3

| Ca | Được đánh giá DT-TIER? | Rule/kết quả hoặc việc tiếp |
|---|---|---|
| C01 | Không | Số tiền 0 không hợp lệ, phản hồi sửa theo giả định |
| C02 | Không | Số tiền âm không hợp lệ; chưa đi trước sang chứng từ |
| C03 | Không | Có phần thập phân; không làm tròn |
| C04 | Có, sau kiểm tra đủ điều kiện | R01, trưởng bộ phận |
| C05 | Có, sau kiểm tra đủ điều kiện | R02, giám đốc |
| C06 | Không | Bổ sung chứng từ trước chọn cấp |
| C07 | Chưa | Làm rõ kết quả chứng từ, chưa coi là đủ |

C01–C03 có thể được đề bài cung cấp thông tin chứng từ, nhưng quy trình vẫn phải xử lý số tiền trước. Không tạo bằng chứng rằng đã kiểm tra chứng từ nếu bước đó chưa được phép thực hiện.

C05 và C06 cùng số tiền nhưng khác điều kiện áp dụng. C06 chưa có kết quả cấp giám đốc được tạo trong lần gửi đó.

### Đối chiếu Bài 4

Nhóm đủ điều kiện đã phân công gồm H01, H02, H03, H04. Cấp đúng lần lượt là trưởng bộ phận, giám đốc, giám đốc, giám đốc. H02 sai cấp đầu:

```text
Tỷ lệ sai cấp = 1 / 4 × 100% = 25%
```

H05 thiếu chứng từ mà đã phân công là lỗi kiểm soát đầu vào riêng. Không đưa H05 vào mẫu số sai cấp theo định nghĩa; cũng không gọi là đúng chỉ vì số tiền đủ ngưỡng giám đốc sau khi hồ sơ đầy đủ.

H01 chờ 10 phút, H02 chờ 20 phút từ phân công đầu. Trung bình trên hai phiếu đủ mốc là **15 phút**. Sửa H02 không xóa phần chờ trước sửa.

H03 đang chờ 40 phút tại chốt. H04 đã bắt đầu nhưng thiếu mốc. H05 báo lỗi chọn/phân công trên đầu vào chưa đủ điều kiện. Không gán các trường hợp đó bằng 0 để đưa vào trung bình.

Để biết nguyên nhân H02, cần đầu vào thực nhận, bảng/phiên bản, rule khớp, đầu ra trả về và cấp thực tế được tạo. Nếu bảng trả trưởng bộ phận, kiểm tra logic/dữ liệu. Nếu bảng trả giám đốc mà công việc đến trưởng bộ phận, kiểm tra nơi sử dụng và ánh xạ.

## 14. Hoàn thiện bảng để chuyển giao

Một bảng có thể dùng được cần câu hỏi rõ, điều kiện áp dụng, input clause, output clause, các rule, hit policy và ví dụ đối chiếu. Cần nối nó với dữ liệu và nơi sử dụng kết quả, không chỉ chụp một bảng lên tài liệu.

Khi sửa, kiểm tra cả giá trị biên, dữ liệu không hợp lệ, chứng từ thiếu và phiên bản được dùng. Bảng ngưỡng đúng chưa bảo đảm nó được gọi đúng lúc hoặc kết quả được dùng đúng nơi.

Chuyển mô tả thành bảng là bước làm rõ nghĩa nghiệp vụ. Giá trị nằm ở việc người nghiệp vụ, triển khai và nghiệm thu cùng hiểu một điều kiện, một kết quả và một cách kiểm chứng.
