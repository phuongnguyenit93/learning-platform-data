# Phân biệt mutant bị phát hiện, sống sót và không thể chạy

Kiểm thử đột biến (mutation testing) đánh giá khả năng phát hiện lỗi của bộ test bằng cách tạo các phiên bản mã nguồn đã bị thay đổi có chủ đích. Mỗi phiên bản thay đổi được gọi là một **mutant**. Nếu bộ test phát hiện sự khác biệt do mutant gây ra, mutant bị **kill**. Nếu test chạy nhưng không phát hiện khác biệt, mutant **survive**. Nếu mutant không được chạy, không biên dịch được hoặc không thể đánh giá vì một nguyên nhân kỹ thuật, cần phân loại riêng thay vì gộp tất cả vào một kết quả.

Việc phân biệt đúng các trạng thái này rất quan trọng. Một mutant sống sót có thể cho thấy test thiếu assertion hoặc thiếu dữ liệu biên. Một mutant không được chạy cho thấy test chưa đi tới đoạn mã bị thay đổi. Một mutant không biên dịch được không cung cấp bằng chứng về khả năng phát hiện lỗi nghiệp vụ. Một mutant tương đương có thể không thể bị phân biệt bằng bất kỳ test hợp lệ nào trong miền đầu vào đã xác định.

Bài học này tập trung vào cách đọc và phân loại kết quả mutation testing, hiểu ý nghĩa của từng trạng thái, tính mutation score đúng phạm vi và biến các mutant sống sót thành cải tiến có giá trị cho bộ test.

Sau bài học, người học có thể:

- Giải thích mutant, mutation operator, test suite và mutation score.
- Phân biệt mutant bị phát hiện (killed) với mutant sống sót (survived).
- Nhận diện mutant chưa được chạy hoặc không được bao phủ.
- Phân biệt mutant không hợp lệ/không thể biên dịch với mutant tương đương.
- Xử lý kết quả timeout, lỗi runtime và lỗi môi trường một cách thận trọng.
- Xác định khi nào mutant sống sót chỉ ra khoảng trống kiểm thử và khi nào cần đánh giá tính tương đương.
- Đọc mẫu số mutation score và các trường hợp bị loại trừ.
- Bổ sung test có assertion và dữ liệu phù hợp thay vì chỉ chạy theo mục tiêu tăng điểm.

## 1. Mutation testing hoạt động như thế nào?

Mutation testing tạo các thay đổi nhỏ, có chủ đích trong mã nguồn để mô phỏng những lỗi lập trình thường gặp. Sau đó, công cụ chạy bộ test hiện có trên từng phiên bản đã thay đổi và ghi nhận test có phát hiện được thay đổi hay không.

Quy trình khái quát:

1. Chọn mã nguồn và phạm vi cần đánh giá.
2. Chạy test gốc để xác nhận baseline ổn định.
3. Sinh mutant bằng các mutation operator.
4. Biên dịch hoặc chuẩn bị từng mutant.
5. Chạy bộ test trên mutant.
6. Thu thập kết quả và phân loại từng mutant.
7. Điều tra mutant sống sót, không được chạy, lỗi biên dịch hoặc timeout.
8. Bổ sung test có giá trị và chạy lại để xác minh.

### 1.1. Các thành phần chính

| Thành phần | Ý nghĩa | Ví dụ |
|---|---|---|
| Original program | Mã nguồn ban đầu | `if (amount >= limit)` |
| Mutant | Phiên bản mã đã bị thay đổi | `if (amount > limit)` |
| Mutation operator | Quy tắc tạo thay đổi | Thay `>=` bằng `>` |
| Test suite | Bộ test dùng để kiểm tra | Test dưới, tại và trên ngưỡng |
| Oracle/assertion | Cơ chế xác định kết quả đúng | Kỳ vọng tại đúng ngưỡng được miễn phí |
| Mutation result | Kết quả của mutant khi chạy test | Killed, survived, no coverage, compile error... |

Mutant mô phỏng một thay đổi có khả năng đại diện cho lỗi. Không phải mọi thay đổi do công cụ tạo ra đều là lỗi thực tế hoặc đều có thể phân biệt được bằng đầu vào hợp lệ.

### 1.2. Ví dụ mutation operator

Một số operator thường gặp:

- Thay toán tử số học: `+` thành `-`, `*` thành `/`.
- Thay toán tử so sánh: `>=` thành `>`, `==` thành `!=`.
- Thay toán tử logic: `&&` thành `||`.
- Đảo giá trị Boolean: `true` thành `false`.
- Thay hằng số: `100` thành `101` hoặc `0`.
- Xóa câu lệnh hoặc lời gọi hàm.
- Thay giá trị trả về hoặc bỏ qua kết quả tính toán.
- Thay điều kiện hoặc biên vòng lặp.

Ví dụ hàm tính phí giao hàng:

```javascript
function shippingFee(eligibleTotal) {
  if (eligibleTotal >= 500000) {
    return 0;
  }
  return 30000;
}
```

Mutant có thể thay `>=` bằng `>`. Thay đổi này chỉ làm kết quả khác tại đúng ngưỡng 500.000 đồng. Nếu test không có trường hợp biên đó, mutant có thể sống sót dù bộ test đã chạy qua hàm.

## 2. Phân biệt các trạng thái của mutant

Tên trạng thái có thể khác giữa các công cụ. Cần đọc định nghĩa của công cụ và cấu hình dự án. Các khái niệm dưới đây mô tả cách diễn giải phổ biến.

### 2.1. Killed – mutant bị phát hiện

Mutant bị kill khi test thực thi được thay đổi và một hoặc nhiều test thất bại vì hành vi khác với kỳ vọng. Sự thất bại có thể là assertion không đúng, kết quả trả về sai, trạng thái sai hoặc một ngoại lệ không được phép.

Ví dụ:

- Mã gốc dùng `eligibleTotal >= 500000`.
- Mutant đổi thành `eligibleTotal > 500000`.
- Test đầu vào 500.000 kỳ vọng phí bằng 0.
- Mutant trả về 30.000.
- Assertion thất bại, mutant bị kill.

Một mutant bị kill là bằng chứng rằng ít nhất một test có thể phân biệt thay đổi đó trong điều kiện đã chạy. Nó không chứng minh toàn bộ chức năng hoặc mọi lỗi tương tự đã được kiểm tra.

### 2.2. Survived – mutant sống sót

Mutant sống sót khi:

- Mutant hợp lệ và có thể thực thi.
- Bộ test được chạy hoàn tất theo cấu hình.
- Đường mã bị thay đổi đã được thực thi trong lần chạy liên quan.
- Không có test nào phát hiện khác biệt; toàn bộ test liên quan vẫn pass.

Survived thường là tín hiệu cần điều tra. Có thể test thiếu dữ liệu phân biệt, thiếu assertion, kiểm tra sai tầng hoặc expected result quá yếu.

Tuy nhiên, không phải mọi survived mutant đều là một khoảng trống kiểm thử có thể sửa bằng cách thêm test. Mutant có thể tương đương trên miền đầu vào hợp lệ, hoặc thay đổi không tạo khác biệt quan sát được theo hợp đồng.

### 2.3. No coverage / Not reached – vị trí mutant chưa được chạy

Một số công cụ phân loại riêng mutant không được test nào đi tới. Có công cụ gọi là `no coverage`, `not covered`, `not reached` hoặc biểu thị bằng một trạng thái tương tự.

Ví dụ:

```javascript
function calculateLateFee(daysLate) {
  if (daysLate > 0) {
    return daysLate * 10000;
  }
  return 0;
}
```

Nếu toàn bộ test chỉ kiểm tra một module khác và không gọi `calculateLateFee`, mutant trong hàm này không được chạy. Không thể kết luận mutant sống sót theo nghĩa test đã thực thi nhưng không phát hiện; test chưa tạo cơ hội quan sát thay đổi.

### 2.4. Not run – mutant chưa được thực thi trong lượt đánh giá

`Not run` có thể chỉ trạng thái rộng hơn: công cụ không chạy mutant trong lượt hiện tại vì giới hạn thời gian, cấu hình, phạm vi, lỗi điều phối hoặc tiến trình bị dừng. Tùy công cụ, `not run` có thể bao gồm trường hợp không có test bao phủ hoặc trường hợp chưa đến lượt chạy.

Hãy phân biệt:

- **Không có test đi tới vị trí:** khoảng trống về reachability/coverage.
- **Mutant chưa được đưa vào chạy:** khoảng trống của lượt thực thi hoặc cấu hình công cụ.
- **Mutant đã được chạy nhưng quá trình bị ngắt:** kết quả chưa đủ để kết luận survived.

Không tự động tính những trường hợp này là survived hoặc killed. Cần xác minh trạng thái chi tiết trong báo cáo.

### 2.5. Compile error / Invalid mutant – mutant không hợp lệ hoặc không thể biên dịch

Một mutation operator có thể tạo ra mã không hợp lệ về cú pháp, kiểu hoặc quy tắc biên dịch. Ví dụ, thay một biểu thức bằng token không hợp lệ khiến compiler từ chối trước khi test có thể chạy.

Đây không phải là mutant bị kill bởi test suite. Compiler đã từ chối chương trình trước khi test đánh giá hành vi. Mutant này thường được báo riêng và không nên xem là bằng chứng về chất lượng assertion.

Nếu công cụ có trạng thái `invalid`, `compile error`, `stillborn` hoặc tên tương tự, hãy đọc ý nghĩa cụ thể của công cụ. Một lỗi biên dịch do môi trường hoặc dependency thiếu cũng không giống mutant sai cú pháp; cần phân biệt nguyên nhân.

### 2.6. Timeout – mutant làm test vượt thời gian

Một mutant có thể khiến chương trình lặp vô hạn, chậm bất thường hoặc không hoàn tất trong giới hạn thời gian. Một số công cụ coi timeout là mutant bị kill; một số công cụ báo riêng để người dùng phân loại.

Chỉ coi timeout là bằng chứng kill khi:

- Test gốc hoàn tất ổn định trong giới hạn bình thường.
- Timeout xảy ra khi chạy mutant.
- Thay đổi của mutant có quan hệ hợp lý với việc không kết thúc hoặc chậm bất thường.
- Không có dấu hiệu timeout do máy chủ quá tải, môi trường hoặc test không ổn định.

Nếu không rõ nguyên nhân, giữ trạng thái `timeout/needs investigation`, không tự đổi thành killed.

### 2.7. Equivalent mutant – mutant tương đương

Mutant tương đương là mutant có hành vi quan sát được giống chương trình gốc trên toàn bộ miền đầu vào và điều kiện được xem là hợp lệ. Không tồn tại test hợp lệ nào có thể phân biệt hai phiên bản trong miền đó.

Ví dụ, nếu `x` chắc chắn là số nguyên:

```javascript
x >= 1
```

có thể tương đương với:

```javascript
x > 0
```

Nhưng nếu `x` có thể là số thập phân, hai điều kiện không tương đương. Vì vậy, việc chứng minh tương đương phụ thuộc miền dữ liệu và hợp đồng, không chỉ nhìn vào biểu thức.

Equivalent mutant thường cần phân tích thủ công hoặc bằng kỹ thuật hình thức. Không được gắn nhãn equivalent chỉ vì khó tạo test để kill hoặc vì nhóm chưa hiểu cách làm thay đổi hành vi.

## 3. Bảng phân biệt nhanh

| Trạng thái | Mutant có hợp lệ? | Đã thực thi vị trí thay đổi? | Test phát hiện khác biệt? | Cách diễn giải |
|---|---|---|---|---|
| Killed | Có | Có | Có | Test đã phát hiện thay đổi |
| Survived | Có | Có | Không | Ứng viên khoảng trống test hoặc mutant tương đương |
| No coverage / Not reached | Thường có | Không | Chưa có cơ hội | Test chưa đi tới vị trí mutant |
| Not run | Chưa xác định | Chưa xác định | Chưa đánh giá | Mutant chưa được chạy trong lượt |
| Compile error / Invalid | Không chạy được như chương trình hợp lệ | Không | Không | Lỗi tạo mutant hoặc lỗi biên dịch; phân loại riêng |
| Timeout | Có thể có | Thường đã bắt đầu chạy | Chưa chắc | Xác minh timeout do mutant hay do môi trường |
| Equivalent | Có thể biên dịch và chạy | Có thể có | Không thể phân biệt trong miền hợp lệ | Loại khỏi mẫu số nếu đã được xác minh và quy tắc score cho phép |

Điểm cần nhớ: `survived` và `not covered` không đồng nghĩa. Survived cho thấy test đã có cơ hội thực thi thay đổi nhưng không phát hiện; not covered cho thấy chưa có đường chạy tới vị trí đó.

## 4. Ví dụ đầy đủ: mutant bị kill và mutant sống sót

Giả sử yêu cầu:

- Đơn hàng có tổng đủ điều kiện từ 500.000 đồng trở lên được miễn phí giao hàng.
- Dưới ngưỡng phải trả 30.000 đồng.

Mã gốc:

```javascript
function shippingFee(eligibleTotal) {
  if (eligibleTotal >= 500000) {
    return 0;
  }
  return 30000;
}
```

### 4.1. Bộ test chỉ có giá trị thông thường

```javascript
test("đơn lớn được miễn phí", () => {
  expect(shippingFee(600000)).toBe(0);
});

test("đơn nhỏ phải trả phí", () => {
  expect(shippingFee(400000)).toBe(30000);
});
```

Mutant M1 thay `>=` bằng `>`:

```javascript
if (eligibleTotal > 500000) {
```

Hai test hiện tại vẫn pass vì 600.000 lớn hơn 500.000 và 400.000 nhỏ hơn 500.000. M1 sống sót. Nguyên nhân là chưa có test tại đúng biên.

### 4.2. Bổ sung test phân biệt mutant

```javascript
test("đơn đúng ngưỡng được miễn phí", () => {
  expect(shippingFee(500000)).toBe(0);
});
```

Với mã gốc, test pass. Với M1, hàm trả 30.000 và assertion thất bại. M1 bị kill.

### 4.3. Một mutant sống sót vì vị trí chưa được bao phủ

Giả sử thêm một nhánh xử lý khách VIP nhưng không có test nào tạo tài khoản VIP. Mutant trong nhánh đó không được thực thi. Báo cáo có thể phân loại là `no coverage`, không phải survived.

### 4.4. Một mutant không hợp lệ

Nếu operator tạo ra biểu thức không thể biên dịch, test suite không có cơ hội chạy trên phiên bản đó. Báo cáo cần giữ nó ở nhóm compile error/invalid. Không được tính nó như test đã phát hiện lỗi.

## 5. Phân biệt mutant sống sót với mutant tương đương

Đây là một trong những quyết định khó nhất khi phân tích báo cáo.

### 5.1. Survived không tự động có nghĩa equivalent

Mutant sống sót có thể do:

- Thiếu đầu vào làm thay đổi kết quả.
- Thiếu test cho nhánh hoặc điều kiện.
- Assertion chỉ kiểm tra trạng thái quá chung.
- Kết quả sai ở DB hoặc event nhưng test chỉ kiểm tra response.
- Test dùng dữ liệu khiến cả mã gốc và mutant tình cờ trả cùng kết quả.
- Mutant thực sự tương đương trong miền hợp lệ.

Chỉ trường hợp cuối mới là equivalent mutant. Các trường hợp khác có thể là cơ hội cải thiện test.

### 5.2. Cách điều tra mutant nghi tương đương

1. Xem chính xác thay đổi mà operator tạo ra.
2. Xác định biến, điều kiện và miền đầu vào liên quan.
3. Đọc yêu cầu hoặc hợp đồng để biết miền hợp lệ.
4. Tìm giá trị có thể làm chương trình gốc và mutant khác nhau.
5. Nếu tìm được đầu vào hợp lệ phân biệt, mutant không tương đương; cần test để kill.
6. Nếu không có đầu vào hợp lệ phân biệt, chứng minh bằng lập luận hoặc phân tích phù hợp.
7. Ghi căn cứ và người xác nhận trước khi loại mutant khỏi score.

Không nên dùng “không tìm được test” làm bằng chứng tương đương. Cũng không nên loại mutant chỉ vì việc tạo dữ liệu phân biệt khó.

### 5.3. Ví dụ phụ thuộc miền dữ liệu

Xét hai điều kiện:

```javascript
x >= 1
x > 0
```

| Miền của x | Có thể phân biệt? | Lý do |
|---|---|---|
| Số nguyên dương hoặc không âm | Có thể tương đương nếu miền chỉ gồm số nguyên | Không có số nằm giữa 0 và 1 |
| Số thực | Có | Với `x = 0.5`, điều kiện đầu sai và điều kiện sau đúng |
| Chuỗi được ép kiểu ngầm | Chưa thể kết luận | Cần hiểu quy tắc ép kiểu và giá trị đầu vào hợp lệ |

Một kết luận equivalent phải dựa trên miền được quy định, không dựa trên kiểu dữ liệu thường thấy trong test hiện có.

## 6. Phân biệt không được bao phủ với sống sót

Hai trạng thái này thường bị nhầm khi đọc báo cáo.

### 6.1. Không được bao phủ

Không test nào đi tới vị trí mutant. Việc thêm assertion ở các test đang chạy trên đường khác sẽ không giúp. Trước hết cần tạo tiền điều kiện và đầu vào để đi tới đoạn mã đó.

Ví dụ:

```javascript
function cancelOrder(order) {
  if (order.status === "PENDING") {
    order.status = "CANCELLED";
    return true;
  }
  return false;
}
```

Nếu không có test nào gọi `cancelOrder`, mutant thay `CANCELLED` bằng `PENDING` sẽ không được bao phủ. Cần tạo test đi qua hàm trước khi đánh giá khả năng assertion phát hiện thay đổi.

### 6.2. Được bao phủ nhưng vẫn sống sót

Nếu test đã gọi `cancelOrder` với trạng thái `PENDING`, nhưng chỉ kiểm tra `result === true` mà không kiểm tra trạng thái sau thao tác, mutant thay `CANCELLED` bằng `PENDING` có thể sống sót.

Để kill mutant, bổ sung assertion:

```javascript
expect(result).toBe(true);
expect(order.status).toBe("CANCELLED");
```

Sự khác nhau:

- No coverage: chưa đi tới hành vi.
- Survived: đã đi tới hành vi nhưng test chưa phân biệt được kết quả.

### 6.3. Hai bước cải thiện khác nhau

| Kết quả | Hành động ưu tiên |
|---|---|
| No coverage | Bổ sung test setup, dữ liệu và đường đi tới vị trí |
| Survived | Kiểm tra assertion, expected result, dữ liệu biên và tác động phụ |
| Equivalent đã xác minh | Ghi căn cứ và xử lý theo chính sách score |
| Invalid/compile error | Kiểm tra operator, cấu hình compiler hoặc loại mutant khỏi đánh giá theo quy tắc |
| Timeout chưa rõ | Replay, kiểm tra baseline và nguyên nhân timeout |

## 7. Mutation score và cách đọc mẫu số

Mutation score là chỉ số tóm tắt tỷ lệ mutant không tương đương bị test kill. Một cách tính thường dùng:

\[
\text{Mutation Score} =
\frac{K}{K + S} \times 100\%
\]

Trong đó:

- `K`: số mutant bị kill.
- `S`: số mutant sống sót và được tính vào đánh giá.

Trong cách tính này, mutant tương đương đã xác minh, mutant không hợp lệ, mutant không được chạy và các trường hợp chưa phân loại thường không nằm trong mẫu số. Tuy nhiên, công cụ và quy trình dự án có thể dùng quy tắc khác; phải ghi rõ mẫu số và các nhóm bị loại.

### 7.1. Ví dụ tính điểm

Giả sử báo cáo có:

| Trạng thái | Số lượng |
|---|---:|
| Killed | 72 |
| Survived | 18 |
| Equivalent đã xác minh | 5 |
| No coverage | 3 |
| Compile error/Invalid | 2 |
| Timeout cần điều tra | 1 |

Nếu quy trình score chỉ tính mutant hợp lệ đã được đánh giá và chưa loại trừ khác, mẫu số là `72 + 18 = 90`:

\[
\frac{72}{72 + 18} \times 100\% = 80\%
\]

Không nên lấy 72 chia cho tổng 101 mà không giải thích cách xử lý các nhóm tương đương, không chạy, invalid và timeout. Cũng không nên âm thầm loại các mutant sống sót khó xử lý để làm điểm cao hơn.

### 7.2. Báo cáo score phải minh bạch

Khi công bố mutation score, nên kèm:

- Tổng mutant được sinh.
- Killed.
- Survived.
- Equivalent đã xác minh và số đang chờ đánh giá.
- No coverage/not reached.
- Not run.
- Compile error/invalid.
- Timeout hoặc runtime error cần điều tra.
- Công thức và mẫu số thực tế.
- Phạm vi mã, test suite, công cụ và phiên bản.

Chỉ một phần trăm tổng hợp có thể che giấu việc nhiều mutant chưa được chạy hoặc có nhiều mutant tương đương chưa được xem xét.

### 7.3. Mutation score không phải phần trăm lỗi thực tế được phát hiện

Mutation score đo khả năng bộ test phát hiện một tập thay đổi do công cụ tạo ra. Nó không có nghĩa bộ test sẽ phát hiện đúng tỷ lệ đó của mọi lỗi thực tế. Kết quả phụ thuộc mutation operator, phạm vi mã, chất lượng mutant và miền đầu vào.

## 8. Cách điều tra mutant sống sót

Không nên thêm test ngay khi thấy một mutant survived mà chưa hiểu vì sao. Hãy điều tra theo thứ tự.

### Bước 1: xác nhận mutant hợp lệ

Đọc diff hoặc thay đổi cụ thể. Kiểm tra mutant có biên dịch, có đúng vị trí và có thực sự làm thay đổi biểu thức hay không.

### Bước 2: xác nhận vị trí được thực thi

Kiểm tra coverage hoặc log để biết test nào đi tới vị trí mutant. Nếu chưa có test đi tới, xử lý như khoảng trống reachability trước.

### Bước 3: tìm đầu vào phân biệt

Xác định giá trị làm biểu thức gốc và mutant cho kết quả khác. Với toán tử so sánh, thường cần giá trị biên; với toán tử logic, cần tổ hợp điều kiện; với hằng số, cần giá trị quanh ngưỡng.

### Bước 4: xem assertion có đủ mạnh không

Kiểm tra test có xác minh:

- Giá trị trả về.
- Trạng thái sau thao tác.
- Dữ liệu đã lưu.
- Event hoặc lời gọi phụ thuộc.
- Tác động không được xảy ra khi bị từ chối.

Một test có thể gọi đúng đường mã nhưng assertion quá yếu để nhận ra mutant.

### Bước 5: xác minh expected result độc lập

Expected result cần xuất phát từ yêu cầu hoặc quy tắc độc lập. Nếu expected được tính bằng cùng logic với code đang kiểm thử, test có thể lặp lại cùng lỗi.

### Bước 6: đánh giá tính tương đương

Nếu không tìm thấy dữ liệu phân biệt, kiểm tra miền đầu vào và chứng minh xem thay đổi có thực sự làm thay đổi hành vi hợp lệ hay không.

### Bước 7: tạo test hồi quy và chạy lại

Khi tìm được lỗ hổng, viết test cụ thể, có đầu vào và assertion rõ. Chạy test trên mã gốc để xác nhận pass và trên mutant để xác nhận fail. Sau đó chạy lại bộ test liên quan để kiểm tra không tạo lỗi phụ.

## 9. Ví dụ phân loại theo từng tình huống

| Tình huống | Kết quả phù hợp | Giải thích |
|---|---|---|
| Test biên làm assertion thất bại trên mutant `>=` → `>` | Killed | Test phân biệt được thay đổi tại ngưỡng |
| Test chạy qua hàm nhưng chỉ kiểm tra HTTP 200; mutant thay trạng thái lưu | Survived | Đường mã đã chạy nhưng assertion không kiểm tra trạng thái lưu |
| Không test nào gọi hàm có mutant | No coverage | Chưa có test đi tới vị trí thay đổi |
| Công cụ chưa chạy mutant vì hết thời gian toàn phiên | Not run | Chưa có kết quả thực thi |
| Mutant làm mã không biên dịch | Compile error/Invalid | Test không có cơ hội đánh giá hành vi |
| Mutant tạo vòng lặp không kết thúc, baseline ổn định và timeout do thay đổi | Timeout; có thể được tính killed theo quy tắc công cụ | Cần xác minh nguyên nhân và quy tắc phân loại |
| Thay biểu thức bằng dạng tương đương trên toàn miền hợp lệ | Equivalent | Không có test hợp lệ nào phân biệt được |

## 10. Các loại mutation operator và test có thể phát hiện

| Nhóm thay đổi | Ví dụ mutant | Dữ liệu/test thường cần |
|---|---|---|
| So sánh | `>=` thành `>` | Giá trị ngay dưới, đúng tại và ngay trên biên |
| Số học | `a + b` thành `a - b` | Giá trị làm hai phép tính cho kết quả khác rõ ràng |
| Logic | `A && B` thành `A || B` | Tổ hợp A/B đủ để phân biệt cả hai biểu thức |
| Boolean | `enabled` thành `!enabled` | Test cả bật và tắt, assertion trạng thái/tác động |
| Hằng số | `limit = 100` thành `limit = 99` | Giá trị quanh giới hạn và expected result độc lập |
| Return | Trả `true` thay vì kết quả tính toán | Kiểm tra kiểu, giá trị và hợp đồng đầu ra |
| Xóa lời gọi | Bỏ `save()` hoặc `publishEvent()` | Kiểm tra tác động phụ hoặc trạng thái bền vững |
| Cập nhật biến | Bỏ phép trừ số dư | Kiểm tra giá trị trước/sau và bản ghi lưu |
| Vòng lặp | `<` thành `<=` | 0, 1, số phần tử tại biên và vượt biên |

Mutation operator chỉ gợi ý kiểu sai lệch. Test phải dựa trên hành vi nghiệp vụ, không phụ thuộc việc biết trước chính xác operator nào đã được dùng.

## 11. Tạo test có khả năng kill mutant một cách có ý nghĩa

Mục tiêu không phải viết assertion chỉ để làm mutant fail. Mục tiêu là xác minh hành vi được yêu cầu.

### 11.1. Dùng giá trị phân biệt

Nếu mutant đổi một ngưỡng, hãy chọn đầu vào tại ngưỡng và hai phía. Nếu mutant đổi phép tính, chọn dữ liệu khiến kết quả của hai phép tính khác nhau. Tránh dữ liệu như `0`, `1` hoặc các giá trị đặc biệt khiến nhiều biểu thức tình cờ cho cùng kết quả, trừ khi đó là trường hợp cần kiểm tra.

### 11.2. Kiểm tra tác động, không chỉ response

Nếu mutant bỏ lời gọi lưu dữ liệu, assertion chỉ kiểm tra response có thể không phát hiện. Hãy đọc lại dữ liệu qua repository hoặc API được phép; xác minh event hoặc giao dịch được tạo đúng.

### 11.3. Kiểm tra cả trường hợp bị từ chối

Mutant có thể làm hệ thống cho phép thao tác không hợp lệ. Test cần xác minh:

- Kết quả từ chối.
- Trạng thái không đổi.
- Không phát sinh ghi dữ liệu, trừ tiền hoặc event thành công.
- Thông báo/mã lỗi phù hợp hợp đồng.

### 11.4. Tránh overfitting vào mutant

Không nên thêm test chỉ vì biết dòng nào bị thay đổi mà không xác định quy tắc cần bảo vệ. Test tốt phải có lý do nghiệp vụ và vẫn có giá trị nếu mutation operator thay đổi.

## 12. Kiểm soát flaky test và lỗi môi trường

Một test không ổn định có thể làm kết quả mutation sai lệch:

- Test đôi khi fail trên mã gốc.
- Timeout do máy hoặc môi trường quá tải.
- Dữ liệu dùng chung giữa các mutant.
- Test phụ thuộc thứ tự chạy.
- Dịch vụ ngoài hoặc thời gian thực thay đổi.
- Random seed không được lưu.

Trước khi phân loại mutant, baseline trên mã gốc phải ổn định. Nếu test gốc fail ngẫu nhiên, không thể tin chắc một lần fail trên mutant là do mutation. Nếu timeout xuất hiện trên cả bản gốc và mutant, cần xử lý môi trường hoặc test trước.

Nên cô lập dữ liệu, cố định clock và seed khi phù hợp, chạy test liên quan độc lập để xác nhận và lưu log của cả baseline lẫn mutant.

## 13. Quy trình đọc báo cáo mutation testing

1. **Kiểm tra baseline:** xác nhận test suite pass và ổn định trên mã gốc.
2. **Kiểm tra phạm vi:** xác định module, file, operator và mutation tool version.
3. **Đọc tổng quan:** xem số killed, survived, no coverage, not run, invalid, timeout và equivalent.
4. **Đọc từng mutant:** xem diff và vị trí thay đổi, không chỉ nhìn score.
5. **Phân biệt trạng thái:** xác minh mutant đã được chạy và vị trí có được bao phủ không.
6. **Ưu tiên survivor:** bắt đầu từ code rủi ro cao, thay đổi có thể ảnh hưởng quyền, tiền, dữ liệu hoặc trạng thái.
7. **Tìm nguyên nhân:** thiếu đường đi, thiếu assertion, oracle yếu, miền đầu vào hoặc mutant tương đương.
8. **Bổ sung test:** viết test theo yêu cầu và xác minh trên bản gốc/mutant.
9. **Xử lý ngoại lệ:** ghi lý do cho equivalent, invalid, timeout hoặc not run; không loại trừ tùy tiện.
10. **Chạy lại và báo cáo:** cập nhật kết quả, mẫu số và khoảng trống còn lại.

## 14. Mẫu bảng theo dõi mutant

| Mutant ID | File/vị trí | Thay đổi | Trạng thái | Test liên quan | Lý do/việc tiếp theo |
|---|---|---|---|---|---|
| MUT-001 | `ShippingService` | `>=` → `>` | Killed | `SHIP-BOUND-01` | Test tại ngưỡng đã phát hiện |
| MUT-002 | `OrderService` | Bỏ cập nhật trạng thái | Survived | `ORDER-01` | Assertion chưa đọc lại trạng thái lưu |
| MUT-003 | `AdminService` | Đổi điều kiện nhánh Admin | No coverage | Không có | Cần test tạo tài khoản Admin và đi tới nhánh |
| MUT-004 | `DateParser` | Thay biểu thức gây lỗi cú pháp | Invalid | Không chạy | Kiểm tra operator hoặc loại khỏi score |
| MUT-005 | `Normalizer` | `x >= 1` → `x > 0` | Needs equivalence review | Nhóm test đầu vào số nguyên | Xác nhận miền có cho số thập phân không |
| MUT-006 | `RetryService` | Thay điều kiện dừng | Timeout | `RETRY-02` | Replay và xác minh timeout do mutant |

Một bản ghi mutant nên giữ liên kết tới commit, test run, diff, log và quyết định phân loại. Nếu phân loại thay đổi sau điều tra, lưu lý do thay đổi.

## 15. Những sai lầm thường gặp

**Gộp no coverage vào survived.** No coverage chưa có cơ hội thực thi thay đổi; survived đã thực thi nhưng test không phát hiện. Hai trường hợp cần cách xử lý khác nhau.

**Coi compile error là killed.** Compiler từ chối mutant trước khi test kiểm tra hành vi. Ghi riêng invalid/compile error.

**Coi mọi timeout là killed.** Timeout có thể do môi trường hoặc test không ổn định. Cần so sánh baseline và xác minh nguyên nhân.

**Gắn equivalent vì không tìm được test.** Khó phân biệt không chứng minh tương đương. Cần xem miền hợp lệ và chứng minh bằng lập luận.

**Chỉ báo một mutation score.** Một tỷ lệ không cho biết bao nhiêu mutant chưa được chạy hoặc bị loại. Báo cáo trạng thái và mẫu số rõ ràng.

**Thêm assertion tùy tiện để kill mutant.** Assertion phải kiểm tra hợp đồng và hành vi có ý nghĩa, không chỉ phản ứng với thay đổi nội bộ.

**Bỏ qua baseline flaky.** Test gốc không ổn định khiến kết quả killed/survived thiếu tin cậy.

**Tối ưu điểm số bằng cách loại mutant khó.** Chỉ loại equivalent hoặc invalid theo chính sách và có căn cứ; giữ lại các survivor cần điều tra.

## 16. Checklist phân loại mutant

Với từng mutant, hãy kiểm tra:

- Mutant được tạo từ operator nào và thay đổi cụ thể là gì?
- Mutant có biên dịch hoặc được khởi chạy hợp lệ không?
- Test suite baseline có pass ổn định không?
- Có test nào đi tới vị trí mutant không?
- Nếu đã chạy, có assertion nào quan sát được sự khác biệt không?
- Mutant bị kill do khác biệt hành vi hay do lỗi môi trường không liên quan?
- Nếu survived, đã kiểm tra dữ liệu biên, nhánh và tác động phụ chưa?
- Có miền đầu vào hợp lệ nào phân biệt mutant với mã gốc không?
- Nếu equivalent, có bằng chứng và người xác nhận không?
- Nếu timeout, baseline có hoàn tất và nguyên nhân có liên quan mutation không?
- Trạng thái có theo đúng định nghĩa của công cụ không?
- Quyết định có được ghi cùng test ID, log và diff không?

## 17. Tự kiểm tra kiến thức

1. Điều kiện nào khiến một mutant được xem là killed?
2. Mutant survived khác mutant no coverage ở điểm nào?
3. Vì sao compile error không phải bằng chứng test đã phát hiện mutant?
4. Khi nào timeout có thể được xem là mutant bị phát hiện?
5. Vì sao không thể gắn nhãn equivalent chỉ vì không tìm được test để kill?
6. Với 72 killed và 18 survived, mutation score theo công thức `K / (K + S)` là bao nhiêu?
7. Nếu mutant bỏ cập nhật trạng thái nhưng test chỉ kiểm tra HTTP 200, nên bổ sung assertion nào?

**Gợi ý trả lời:**

1. Mutant hợp lệ được thực thi và ít nhất một test thất bại vì phát hiện được khác biệt do mutation gây ra.
2. Survived đã được thực thi nhưng test không phát hiện; no coverage nghĩa là không test nào đi tới vị trí thay đổi.
3. Vì compiler từ chối chương trình trước khi test có thể đánh giá hành vi; lỗi không đến từ assertion của test suite.
4. Khi baseline hoàn tất ổn định, timeout xảy ra do thay đổi của mutant và quy tắc công cụ/dự án cho phép phân loại timeout là kill; nếu chưa rõ thì giữ trạng thái cần điều tra.
5. Vì có thể chỉ thiếu dữ liệu biên hoặc assertion. Equivalent đòi hỏi chứng minh hai phiên bản không thể phân biệt trên miền đầu vào hợp lệ.
6. `72 / (72 + 18) = 80%`.
7. Đọc lại trạng thái từ API hoặc repository và xác minh đúng trạng thái sau thao tác; đồng thời kiểm tra không có tác động phụ sai.

## 18. Ghi nhớ khi phân biệt kết quả mutation

- Killed: test đã phát hiện khác biệt do mutant gây ra.
- Survived: mutant hợp lệ đã được thực thi nhưng test không phát hiện khác biệt.
- No coverage/not reached: test chưa đi tới vị trí thay đổi.
- Not run: mutant chưa được đánh giá trong lượt chạy; cần xác định nguyên nhân.
- Compile error/invalid: mutant không thể chạy như chương trình hợp lệ; phân loại riêng.
- Timeout: cần xác minh baseline và nguyên nhân trước khi kết luận.
- Equivalent: chỉ dùng khi có căn cứ cho thấy không có đầu vào hợp lệ phân biệt được hai phiên bản.
- Mutation score phải nêu rõ công thức, mẫu số và các nhóm bị loại.
- Điều tra survivor bằng cách kiểm tra đường đi, dữ liệu phân biệt, assertion và oracle.
- Chỉ bổ sung test khi test bảo vệ một quy tắc hoặc hành vi có ý nghĩa và có thể truy vết.
