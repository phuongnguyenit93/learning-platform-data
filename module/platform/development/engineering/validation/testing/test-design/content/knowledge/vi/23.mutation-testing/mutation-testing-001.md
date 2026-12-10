# Mutation testing đánh giá sức phát hiện lỗi của bộ test thế nào

Một bộ test có thể chạy qua gần như mọi dòng mã mà vẫn không phát hiện được một lỗi quan trọng. Ví dụ, test gọi hàm tính chiết khấu nhưng chỉ kiểm tra response không rỗng; nếu công thức bị đổi từ 10% thành 1%, test vẫn có thể pass. **Mutation testing (kiểm thử đột biến)** đánh giá khả năng phát hiện lỗi của bộ test bằng cách tạo các phiên bản mã nguồn đã bị thay đổi có chủ đích, sau đó chạy lại bộ test để xem những thay đổi đó có bị phát hiện hay không.

Mỗi thay đổi có chủ đích tạo ra một **mutant (bản đột biến)**. Nếu bộ test làm lộ ra hành vi khác và có assertion thất bại phù hợp, mutant được xem là đã bị tiêu diệt (killed). Nếu toàn bộ test vẫn pass dù mutant đã được thực thi, mutant sống sót (survived), cho thấy bộ test có thể thiếu dữ liệu phân biệt hoặc assertion đủ mạnh. Một mutant tương đương (equivalent mutant) có thể thay đổi mã nhưng không làm thay đổi hành vi quan sát được trong miền đầu vào hợp lệ; nó không thể bị tiêu diệt bằng một test hợp lệ.

Trong phạm vi **VALIDATION_TESTING_TEST_DESIGN**, mutation testing là kỹ thuật đánh giá chất lượng phát hiện lỗi của test suite. Nó giúp tìm ra những chỗ test có coverage nhưng assertion yếu, thiếu giá trị biên, bỏ qua nhánh hoặc không kiểm tra tác dụng phụ. Mutation score là một tín hiệu hữu ích, nhưng không phải chứng minh tuyệt đối rằng phần mềm không còn lỗi. Cần đọc từng mutant, hiểu quy tắc nghiệp vụ liên quan, phân biệt mutant sống sót với mutant tương đương và cải thiện test theo bằng chứng.

## 1. Mutation testing là gì?

Mutation testing là kỹ thuật đánh giá test suite bằng cách áp dụng các thay đổi nhỏ, có chủ đích vào chương trình, rồi kiểm tra xem test suite có phát hiện được những thay đổi đó không.

Ví dụ, mã ban đầu:

~~~javascript
function discount(amount) {
  if (amount >= 1000000) {
    return amount * 0.1;
  }
  return 0;
}
~~~

Một số mutant có thể được tạo:

~~~javascript
// Mutant 1: đổi >= thành >
if (amount > 1000000) {
  return amount * 0.1;
}

// Mutant 2: đổi 0.1 thành 0.01
return amount * 0.01;

// Mutant 3: bỏ điều kiện ngưỡng
return amount * 0.1;
~~~

Các thay đổi này đại diện cho những lỗi lập trình có thể xảy ra:

- Dùng sai toán tử so sánh.
- Gõ sai hằng số hoặc tỷ lệ.
- Bỏ sót điều kiện nghiệp vụ.

Nếu test suite có test với amount = 1.000.000 và expected discount là 100.000, mutant 1 sẽ trả về 0 thay vì 100.000 và có thể bị tiêu diệt. Nếu test chỉ dùng amount = 1.500.000, mutant 1 vẫn trả về cùng kết quả với mã gốc; mutant có thể sống sót.

### 1.1. Mutation testing trả lời câu hỏi nào?

Kỹ thuật này giúp trả lời:

- Test có phát hiện khi toán tử được thay đổi không?
- Test có phát hiện khi ngưỡng nghiệp vụ bị dịch chuyển không?
- Test có phát hiện khi điều kiện validation bị bỏ không?
- Test có phát hiện khi công thức tính toán bị thay đổi không?
- Test có kiểm tra cả kết quả trả về lẫn trạng thái và tác dụng phụ không?
- Những đoạn mã nào đã được chạy nhưng chưa được assertion đủ chặt?

Mutation testing đánh giá khả năng phân biệt mã đúng với một số biến thể sai có chủ đích. Nó không tạo ra danh sách đầy đủ mọi lỗi có thể xảy ra trong thực tế.

### 1.2. Mutant là gì?

Mutant là phiên bản của chương trình được tạo bằng cách áp dụng một mutation operator (toán tử đột biến) vào một vị trí mã cụ thể.

Một mutant thường thay đổi một chi tiết nhỏ như:

- >= thành >.
- && thành ||.
- + thành -.
- true thành false.
- Hằng số 100 thành 101.
- Xóa một câu lệnh hoặc thay đổi giá trị trả về.

Mỗi mutant cần có định danh, vị trí mã, toán tử đã áp dụng và trạng thái thực thi để có thể phân tích và truy vết.

### 1.3. Vì sao dùng lỗi giả lập thay vì chờ defect thật?

Lỗi thật thường không xuất hiện đủ thường xuyên để đánh giá toàn diện sức phát hiện của test suite. Mutation testing tạo ra các thay đổi có kiểm soát, cho phép kiểm tra có hệ thống liệu test có phát hiện những sai lệch điển hình hay không.

Các mutant không đại diện cho mọi lỗi thực tế. Chúng là mẫu lỗi giả lập dựa trên các toán tử được chọn. Giá trị của kết quả phụ thuộc vào chất lượng mutation operators, phạm vi mã và cách phân loại mutant.

## 2. Quy trình hoạt động của mutation testing

Một vòng mutation testing thường có các bước:

1. Chạy test suite trên mã gốc để xác nhận baseline.
2. Chọn phạm vi mã và tập mutation operators.
3. Tạo các mutant từ mã gốc.
4. Chạy test phù hợp trên từng mutant.
5. So sánh kết quả với baseline.
6. Phân loại mutant.
7. Điều tra mutant sống sót và mutant tương đương.
8. Cải thiện test suite hoặc ghi nhận lý do không xử lý.
9. Chạy lại để xác nhận thay đổi có tiêu diệt mutant mục tiêu.

~~~mermaid
flowchart TD
    A["Mã nguồn gốc và test suite"] --> B["Chạy baseline"]
    B --> C{"Baseline ổn định?"}
    C -->|Không| D["Điều tra lỗi test / môi trường"]
    D --> B
    C -->|Có| E["Sinh mutant"]
    E --> F["Chạy test trên từng mutant"]
    F --> G{"Test phát hiện sai lệch?"}
    G -->|Có| H["KILLED"]
    G -->|Không| I{"Mutant đã được thực thi?"}
    I -->|Không| J["NO COVERAGE / chưa chạm tới"]
    I -->|Có| K{"Hành vi có tương đương?"}
    K -->|Có| L["EQUIVALENT"]
    K -->|Chưa xác định| M["SURVIVED / cần điều tra"]
    K -->|Không| M
    H --> N["Tính score và phân tích"]
    J --> N
    L --> N
    M --> N
    N --> O["Bổ sung assertion / dữ liệu / phạm vi"]
    O --> E
~~~

### 2.1. Baseline phải đáng tin cậy

Trước khi tạo mutant, chạy test suite trên mã gốc. Nếu test đã fail, flaky hoặc phụ thuộc thứ tự chạy, kết quả mutation testing sẽ khó diễn giải.

Cần xác nhận:

- Build thành công.
- Test suite chạy được trên mã gốc.
- Các test có kết quả ổn định trong điều kiện đã định.
- Dữ liệu và dependency được chuẩn bị đúng.
- Không có lỗi môi trường đang bị nhầm với lỗi do mutant.
- Phạm vi test được xác định rõ.

Một test fail trên mã gốc không thể dùng làm bằng chứng rằng mutant đã bị tiêu diệt. Trước tiên phải hiểu nguyên nhân fail.

### 2.2. Tạo mutant và chạy test

Công cụ mutation testing thường tạo từng biến thể của mã nguồn hoặc áp dụng thay đổi tương đương trong môi trường thực thi. Tùy công cụ, các mutant có thể được chạy tuần tự, song song hoặc chỉ chạy nhóm test có liên quan.

Cần lưu:

- Mutant ID.
- File và vị trí mã.
- Toán tử đột biến.
- Mã gốc và mã sau biến đổi.
- Test được chạy.
- Kết quả và thời gian chạy.
- Trạng thái phân loại.
- Bằng chứng test nào đã tiêu diệt mutant.

### 2.3. Phân tích sau khi chạy

Một con số mutation score không cho biết test nào yếu hoặc vì sao mutant sống sót. Cần xem từng mutant:

- Nó có được test thực thi không?
- Test nào đã chạy qua vị trí bị biến đổi?
- Có assertion nào kiểm tra hành vi bị ảnh hưởng không?
- Expected result có độc lập với implementation không?
- Mutant có tương đương theo yêu cầu và miền dữ liệu không?
- Có lỗi test hoặc môi trường làm kết quả sai lệch không?

Phân tích này biến mutation testing thành hoạt động cải thiện test design, thay vì chỉ tạo một chỉ số.

## 3. Các loại mutation operator phổ biến

Mutation operator là quy tắc thay đổi mã nguồn. Tập operator được hỗ trợ phụ thuộc ngôn ngữ, công cụ và cấu hình.

### 3.1. Đột biến toán tử số học

Thay một phép toán bằng phép khác:

| Mã gốc | Mutant | Lỗi có thể mô phỏng |
|---|---|---|
| a + b | a - b | Cộng thành trừ |
| a * b | a / b | Nhân thành chia |
| a - b | a + b | Sai chiều phép tính |
| a / b | a * b | Sai phép toán |
| a % b | a / b | Sai phép lấy dư |

Những mutant này hữu ích với công thức giá, thuế, điểm, quota, tổng hợp dữ liệu và các phép biến đổi số.

### 3.2. Đột biến toán tử quan hệ

Thay đổi điều kiện so sánh:

| Mã gốc | Mutant |
|---|---|
| a < b | a <= b |
| a <= b | a < b |
| a > b | a >= b |
| a >= b | a > b |
| a === b | a !== b |

Các mutant này thường phát hiện thiếu test giá trị biên. Nếu test chỉ dùng giá trị cách xa ngưỡng, hai phiên bản có thể cho cùng kết quả.

### 3.3. Đột biến toán tử logic

Thay đổi cách kết hợp điều kiện:

| Mã gốc | Mutant |
|---|---|
| A && B | A || B |
| A || B | A && B |
| !A | A |
| A && !B | A && B |

Những thay đổi này có thể làm sai quy tắc quyền, validation, đủ điều kiện, trạng thái và điều kiện loại trừ.

### 3.4. Đột biến hằng số và giá trị

Thay đổi literal hoặc hằng số:

| Mã gốc | Mutant |
|---|---|
| 100 | 101 |
| 0.1 | 0.01 |
| true | false |
| ACTIVE | INACTIVE |
| MAX_RETRY = 3 | MAX_RETRY = 2 |

Mutant hằng số đặc biệt hữu ích với các quy tắc có ngưỡng, mức trần, tỷ lệ, số lần retry hoặc trạng thái.

### 3.5. Đột biến câu lệnh và luồng điều khiển

Một số operator có thể:

- Xóa lời gọi hàm.
- Xóa câu lệnh gán.
- Bỏ một nhánh điều kiện.
- Thay giá trị trả về.
- Thay return bằng giá trị mặc định.
- Bỏ kiểm tra null hoặc validation.
- Thay đổi điều kiện vòng lặp.
- Thay đổi cách xử lý exception.

Ví dụ:

~~~javascript
if (!user.isActive) {
  throw new Error("ACCOUNT_INACTIVE");
}
~~~

Mutant có thể xóa câu lệnh throw hoặc đảo điều kiện. Test cần kiểm tra cả mã lỗi, trạng thái và việc thao tác bị chặn.

### 3.6. Đột biến gọi hàm và tham số

Tùy ngôn ngữ và công cụ, có thể thay:

- Tham số truyền vào một hàm.
- Thứ tự đối số.
- Giá trị trả về của dependency.
- Hàm được gọi.
- Giá trị mặc định hoặc cấu hình truyền vào.

Các mutant này có ích khi hành vi phụ thuộc nhiều vào việc gọi đúng service, đúng tenant, đúng transaction hoặc đúng loại dữ liệu.

### 3.7. Operator phải phù hợp với miền nghiệp vụ

Không phải mọi thay đổi cú pháp đều đại diện cho lỗi có ý nghĩa. Ví dụ, thay x + 0 bằng x - 0 không tạo ra thay đổi hành vi trong số học thông thường; mutant đó có thể tương đương.

Nên ưu tiên các operator mô phỏng lỗi thực tế của ngôn ngữ và miền ứng dụng. Công cụ có thể tạo mutant quá rộng hoặc quá nhỏ; người review cần đánh giá chất lượng tập mutant.

## 4. Killed, survived và các trạng thái mutant

Kết quả mutation testing cần phân loại rõ. Không phải mutant nào không làm test fail cũng có cùng ý nghĩa.

### 4.1. Killed mutant

Mutant bị **killed** khi một hoặc nhiều test phát hiện hành vi khác với mã gốc và thất bại theo expected result.

Ví dụ, mã gốc trả 10% chiết khấu; mutant trả 1%. Test kiểm tra chính xác số tiền chiết khấu sẽ fail và tiêu diệt mutant.

Một test fail do lỗi không liên quan, môi trường hoặc flaky behavior không phải bằng chứng tốt về việc mutant đã bị tiêu diệt. Cần xác nhận test fail do sai lệch mà mutant tạo ra.

### 4.2. Survived mutant

Mutant **survived** khi test suite hoàn tất nhưng không phát hiện khác biệt. Đây là dấu hiệu cần điều tra.

Nguyên nhân có thể là:

- Test chưa thực thi đoạn mã bị biến đổi.
- Test có thực thi nhưng không kiểm tra kết quả bị ảnh hưởng.
- Dữ liệu test không phân biệt mã gốc và mutant.
- Assertion quá rộng hoặc chỉ kiểm tra response tồn tại.
- Oracle được viết theo cùng giả định sai với implementation.
- Mutant không tạo ra khác biệt trong miền dữ liệu test.

Survived không tự động có nghĩa test suite yếu ở mọi mặt. Cần xác định phạm vi và ý nghĩa của mutant.

### 4.3. Equivalent mutant

Mutant **equivalent (tương đương)** khi với mọi đầu vào thuộc miền hợp lệ và các điều kiện môi trường được xác định, hành vi quan sát được của mutant không khác mã gốc.

Ví dụ:

~~~javascript
const result = amount + 0;
~~~

Mutant:

~~~javascript
const result = amount - 0;
~~~

Với amount là số nguyên không âm và phép so sánh dựa trên giá trị số thông thường, hai biểu thức cho cùng kết quả. Trong miền này, không có test hợp lệ nào có thể phân biệt chúng.

Tuy nhiên, tương đương cần được xét trong ngữ cảnh ngôn ngữ, kiểu dữ liệu, overflow, operator overloading và side effects. Không nên kết luận tương đương chỉ vì vài test không phân biệt được.

### 4.4. No coverage hoặc not reached

Mutant có thể chưa được test nào thực thi. Đây là khoảng trống ở phạm vi thực thi hoặc lựa chọn test.

Ví dụ, một hàm chỉ được gọi khi feature flag bật. Nếu mọi test đều chạy với flag tắt, mutant bên trong hàm không được chạm tới.

Một số công cụ báo trạng thái no coverage riêng; một số gộp vào survived hoặc loại khỏi mẫu số. Báo cáo cần ghi rõ cách xử lý.

### 4.5. Compile error, timeout và lỗi môi trường

Các trạng thái khác cần phân biệt:

- **Compile error / invalid mutant:** thay đổi tạo ra mã không biên dịch được. Thông thường cần báo riêng và không mặc định xem là killed.
- **Timeout:** mutant khiến test vượt giới hạn thời gian. Có thể là tín hiệu lỗi hiệu năng hoặc vòng lặp; cách tính score phải theo chính sách công cụ.
- **Runtime error:** có thể là kết quả mutant thực sự làm lộ lỗi, nhưng cần test có expected behavior phù hợp để xác nhận.
- **Infrastructure error:** lỗi hạ tầng, runner hoặc dependency; cần rerun hoặc đánh dấu inconclusive.
- **Flaky result:** kết quả không ổn định; phải điều tra trước khi tính là killed.

Không gộp tất cả trạng thái thành killed hoặc survived nếu chưa biết định nghĩa của công cụ.

### 4.6. Bảng phân loại

| Trạng thái | Ý nghĩa | Hành động |
|---|---|---|
| Killed | Test phát hiện sai lệch do mutant | Lưu test và assertion đã tiêu diệt |
| Survived | Test không phát hiện sai lệch | Phân tích dữ liệu, oracle và assertion |
| Equivalent | Hành vi không khác trong miền hợp lệ | Ghi căn cứ và loại khỏi mẫu số theo chính sách |
| No coverage | Không có test chạm tới vị trí | Bổ sung test reachability hoặc ghi phạm vi |
| Compile error | Mutant không tạo được chương trình hợp lệ | Phân loại riêng, xem operator |
| Timeout | Test không hoàn tất trong giới hạn | Điều tra vòng lặp hoặc hiệu năng |
| Infrastructure error | Môi trường làm kết quả không đáng tin | Sửa môi trường và chạy lại |

## 5. Mutation score và cách diễn giải

**Mutation score** là tỷ lệ mutant bị tiêu diệt trong tập mutant được tính theo quy ước đã chọn.

Một công thức phổ biến:

\[
Mutation\ Score =
\frac{Killed}{Total\ Valid\ Mutants - Equivalent\ Mutants}
\times 100\%
\]

Trong đó:

- Killed: số mutant bị test suite tiêu diệt.
- Total mutants: tổng mutant hợp lệ được tạo.
- Equivalent mutants: mutant được xác nhận tương đương.

Ví dụ:
- 100 mutant hợp lệ.
- 65 killed.
- 10 equivalent.
- 25 survived hoặc chưa được tiêu diệt.

Khi dùng công thức trên:

\[
\frac{65}{100-10}\times 100\% \approx 72.2\%
\]

Tỷ lệ này cho biết 65 trong 90 mutant không tương đương đã bị tiêu diệt.

### 5.1. Mẫu số phải được công bố

Một số công cụ hoặc tổ chức có thể xử lý no coverage, timeout, compile error hoặc mutant chưa phân loại khác nhau. Vì vậy, báo cáo cần ghi rõ:

- Những trạng thái nào được tính vào tổng mutant.
- Equivalent mutant được loại khỏi mẫu số như thế nào.
- No coverage có được tính là chưa tiêu diệt không.
- Timeout có được tính là killed hay được báo riêng.
- Compile error và invalid mutant có bị loại không.
- Mutant chưa phân loại có được đưa vào score không.

Không so sánh hai mutation score nếu mẫu số, operator set và phạm vi mã khác nhau.

### 5.2. Mutation score không phải tỷ lệ lỗi thật đã phát hiện

Mutation score không có nghĩa là bộ test phát hiện được đúng tỷ lệ phần trăm mọi lỗi có thể xảy ra. Nó chỉ phản ánh kết quả trên tập mutant đã tạo và cách phân loại được áp dụng.

Hai dự án có score giống nhau vẫn có thể khác nhau đáng kể về:
- Loại operator.
- Độ quan trọng của mã được đo.
- Chất lượng oracle.
- Phạm vi test.
- Tỷ lệ mutant tương đương.
- Các khu vực mã chưa được đưa vào phân tích.

### 5.3. Không có ngưỡng score chung cho mọi dự án

Không nên mặc định một ngưỡng như 80% hoặc 90% phù hợp cho mọi module. Ngưỡng mục tiêu nên dựa trên:

- Mức độ quan trọng của chức năng.
- Hậu quả khi lỗi lọt qua.
- Độ ổn định của bộ test.
- Loại operator và công cụ.
- Lịch sử defect.
- Chi phí chạy mutation testing.
- Yêu cầu chất lượng hoặc tiêu chuẩn của dự án.

Có thể đặt ngưỡng khác nhau cho module thanh toán, phân quyền, tiện ích nội bộ hoặc mã ít rủi ro. Cần giải thích căn cứ và ngoại lệ.

## 6. Ví dụ: mutation testing cho quy tắc chiết khấu

Giả sử quy tắc:

- Đơn hàng từ 1.000.000 đồng trở lên được giảm 10%.
- Đơn dưới ngưỡng không được giảm.
- Đơn bị hủy không được áp dụng chiết khấu.

Mã gốc:

~~~javascript
function calculateDiscount(order) {
  if (order.status !== "CANCELLED" && order.total >= 1000000) {
    return order.total * 0.1;
  }
  return 0;
}
~~~

### 6.1. Các mutant được tạo

| Mutant ID | Thay đổi | Lỗi có thể mô phỏng |
|---|---|---|
| M-01 | >= thành > | Sai điều kiện tại ngưỡng |
| M-02 | 0.1 thành 0.01 | Sai tỷ lệ giảm |
| M-03 | && thành \|\| | Chấp nhận khi một điều kiện không thỏa |
| M-04 | !== CANCELLED thành === CANCELLED | Đảo điều kiện trạng thái |
| M-05 | return 0 thành return 100 | Trả chiết khấu sai cho trường hợp không đủ điều kiện |

### 6.2. Bộ test ban đầu yếu

Giả sử test suite ban đầu chỉ có:

| Test | Trạng thái | Tổng tiền | Expected |
|---|---|---:|---:|
| TC-01 | PAID | 1.500.000 | 150.000 |

Test này có thể tiêu diệt M-02 và M-04 nếu assertion kiểm tra số tiền chính xác, nhưng không phân biệt M-01 vì 1.500.000 lớn hơn ngưỡng trong cả hai phiên bản. Nó có thể không tiêu diệt M-03 nếu các điều kiện đều true ở TC-01. M-05 cũng có thể chưa được thực thi vì test không đi vào nhánh return 0.

Điều này cho thấy một test chạy qua hàm chưa đủ để kiểm tra mọi quy tắc.

### 6.3. Thiết kế test để phân biệt mutant

| Test ID | Trạng thái | Tổng tiền | Expected discount | Mục tiêu |
|---|---|---:|---:|---|
| TC-01 | PAID | 1.500.000 | 150.000 | Luồng đủ điều kiện |
| TC-02 | PAID | 1.000.000 | 100.000 | Phân biệt >= với > |
| TC-03 | PAID | 999.999 | 0 | Dưới ngưỡng |
| TC-04 | CANCELLED | 1.500.000 | 0 | Đơn bị hủy không được giảm |
| TC-05 | CANCELLED | 999.999 | 0 | Cả hai điều kiện không đủ |

Các test cần assertion chính xác trên số tiền và trạng thái. TC-02 giúp tiêu diệt M-01; TC-03 và TC-04 giúp phân biệt điều kiện logic; TC-03, TC-04 hoặc TC-05 có thể phát hiện M-05 tùy mutant và cách biểu diễn kết quả.

### 6.4. Phân tích kill matrix

| Mutant | TC-01 | TC-02 | TC-03 | TC-04 | TC-05 | Kết quả dự kiến |
|---|---|---|---|---|---|---|
| M-01 >= thành > | Pass | Fail | Pass | Pass | Pass | Killed bởi TC-02 |
| M-02 0.1 thành 0.01 | Fail | Fail | Pass | Pass | Pass | Killed |
| M-03 && thành \|\| | Pass | Pass | Fail | Fail | Fail | Killed |
| M-04 đảo điều kiện status | Fail | Fail | Pass | Fail | Pass | Killed |
| M-05 return 0 thành 100 | Pass | Pass | Fail | Fail | Fail | Killed |

Bảng trên minh họa kết quả khi mỗi test có assertion đúng theo expected discount. Trong dự án thực tế, kill matrix phải lấy từ lần chạy công cụ. Một mutant có thể bị nhiều test tiêu diệt; chỉ cần một test hợp lệ phát hiện sai lệch là mutant được tính killed.

### 6.5. Từ mutant đến cải thiện test design

Nếu M-01 sống sót, cần hỏi:
- Có test tại đúng 1.000.000 không?
- Expected result có xác định biên bao gồm không?
- Test có kiểm tra số tiền hay chỉ kiểm tra response?

Nếu M-03 sống sót:
- Có test trạng thái CANCELLED với tổng tiền cao không?
- Có test trạng thái hợp lệ với tổng tiền dưới ngưỡng không?
- Assertion có kiểm tra chiết khấu không?

Nếu M-05 sống sót:
- Có test nào đi vào nhánh không đủ điều kiện không?
- Có assertion kiểm tra chính xác giá trị 0 không?

Mutant giúp chỉ ra câu hỏi cần trả lời. Test mới cần được thiết kế dựa trên quy tắc nghiệp vụ, không chỉ dựa trên cú pháp của mutant.

## 7. Killed mutant không thay thế expected result

Mutation testing chỉ có ý nghĩa khi test có oracle đáng tin cậy. Nếu test so sánh kết quả với chính implementation hoặc chỉ kiểm tra điều kiện quá rộng, mutant có thể sống sót hoặc bị tiêu diệt vì lý do không đúng.

### 7.1. Assertion yếu

Ví dụ:

~~~javascript
expect(calculateDiscount(order)).toBeDefined();
~~~

Assertion này chỉ xác nhận có giá trị trả về. Nếu mã gốc trả 150.000 và mutant trả 15.000, test vẫn pass.

Assertion mạnh hơn:

~~~javascript
expect(calculateDiscount(order)).toBe(150000);
~~~

Expected value cần được tính độc lập từ quy tắc đã xác nhận.

### 7.2. Assertion về trạng thái và tác dụng phụ

Với thao tác có side effects, kiểm tra return value là chưa đủ.

Ví dụ phê duyệt đơn:
- Trạng thái đơn có chuyển đúng không?
- Ledger có ghi đúng số tiền không?
- Sự kiện có phát đúng một lần không?
- Không đủ điều kiện có tránh ghi dữ liệu không?
- Audit log có đúng người và thời điểm không?

Một mutant xóa lời gọi ghi ledger có thể không bị tiêu diệt nếu test chỉ kiểm tra response thành công.

### 7.3. Test oracle không được sao chép công thức implementation

Nếu test gọi cùng hàm helper để tính expected value, lỗi trong helper có thể xuất hiện ở cả actual và expected, làm test pass sai.

Nên dùng:
- Giá trị chuẩn được tính độc lập.
- Bảng quyết định hoặc công thức từ yêu cầu.
- Dữ liệu fixture với expected value đã xác minh.
- Bất biến hoặc quan hệ biến đổi có căn cứ.

## 8. Mutation testing và code coverage

Code coverage cho biết phần mã nào đã được thực thi. Mutation testing kiểm tra liệu test có phát hiện một số thay đổi hành vi trong phần mã đó hay không.

### 8.1. Coverage cao nhưng mutation score thấp

Một test có thể đi qua nhánh đúng và nhánh sai nhưng không assertion kết quả.

Ví dụ:

~~~javascript
if (amount >= threshold) {
  return amount * rate;
}
return 0;
~~~

Test gọi hàm với amount dưới và trên threshold nhưng chỉ xác nhận hàm không throw. Branch coverage có thể cao, nhưng mutant thay rate hoặc return value vẫn sống sót.

Mutation testing phát hiện khoảng trống về sức mạnh assertion mà coverage cấu trúc không thể hiện.

### 8.2. Mutation score cao không đồng nghĩa coverage đầy đủ

Một tập mutant có thể tập trung ở một vùng mã nhỏ. Test tiêu diệt hết mutant trong vùng đó nhưng các module khác chưa được đo. Score cao không chứng minh toàn bộ ứng dụng đã được bao phủ.

Cần đọc cùng:
- Statement/line coverage.
- Branch coverage.
- Condition coverage hoặc MC/DC khi cần.
- Mutation score theo module.
- Requirement coverage.
- Test result và defect history.

### 8.3. Dùng hai chỉ số để tìm khoảng trống

| Coverage | Mutation result | Diễn giải có thể có |
|---|---|---|
| Thấp | Thấp | Nhiều mã chưa được chạy; test scope cần mở rộng |
| Cao | Thấp | Có thể thiếu assertion, dữ liệu phân biệt hoặc oracle |
| Thấp | Cao | Mutant tập trung ở phần mã được test; scope tổng thể vẫn hẹp |
| Cao | Cao | Bằng chứng tốt hơn trong phạm vi đo, vẫn cần review rủi ro |

Không nên kết luận chỉ từ một ô trong bảng. Hãy xem phạm vi mã, operator và mutant cụ thể.

## 9. Survived mutant: cách điều tra có hệ thống

Mutant sống sót là nguồn thông tin quan trọng, nhưng không phải tất cả đều cần thêm test. Cần xác định lý do trước khi hành động.

### 9.1. Kiểm tra mutant có được thực thi không

- Vị trí mã có được test chạm tới không?
- Test có đi qua nhánh chứa mutant không?
- Feature flag có bật không?
- Tiền điều kiện và trạng thái có đúng không?
- Dependency có khiến luồng dừng trước vị trí đó không?

Nếu không được thực thi, vấn đề là reachability hoặc phạm vi test.

### 9.2. Kiểm tra có khác biệt quan sát được không

Mutant có thể được thực thi nhưng không tạo khác biệt với dữ liệu đã dùng.

Ví dụ:
- >= 100 đổi thành > 100.
- Test chỉ dùng amount = 50 và amount = 150.
- Cả hai phiên bản cho cùng kết quả ở hai đầu vào.

Cần thêm test tại 100 nếu miền hợp lệ và quy tắc xác định biên bao gồm.

### 9.3. Kiểm tra assertion

Nếu actual output khác nhưng test vẫn pass:
- Assertion có kiểm tra đúng field không?
- Có so sánh chính xác giá trị không?
- Có dùng matcher quá rộng không?
- Kết quả bất đồng bộ đã được await chưa?
- Test có bắt exception rồi bỏ qua không?
- Có mock khiến code bị biến đổi không được gọi không?

### 9.4. Xác định mutant tương đương

Nếu không thể tạo đầu vào hợp lệ làm hành vi khác, mutant có thể tương đương. Cần lập luận dựa trên miền dữ liệu và ngữ nghĩa, không chỉ dựa vào việc khó viết test.

### 9.5. Quyết định xử lý

| Nguyên nhân | Hành động |
|---|---|
| Không có test tới vị trí | Thêm test reachability hoặc mở rộng phạm vi |
| Thiếu dữ liệu phân biệt | Thêm test giá trị biên hoặc lớp tương đương |
| Assertion yếu | Thêm assertion vào kết quả hoặc tác dụng phụ |
| Oracle không rõ | Làm rõ yêu cầu trước khi sửa test |
| Mutant tương đương | Ghi căn cứ và loại theo chính sách |
| Flaky hoặc lỗi môi trường | Sửa độ ổn định rồi chạy lại |
| Mutant không đại diện lỗi có ý nghĩa | Ghi nhận operator hoặc mutant không phù hợp |

## 10. Equivalent mutant và vấn đề tương đương

Equivalent mutant là một trong những thách thức lớn nhất của mutation testing. Việc chứng minh hai chương trình tương đương về hành vi trong mọi đầu vào hợp lệ có thể rất khó, thậm chí không khả thi tổng quát.

### 10.1. Ví dụ mutant tương đương đơn giản

~~~javascript
const total = amount * 1;
~~~

Mutant:

~~~javascript
const total = amount / 1;
~~~

Trong miền số học thông thường và không có khác biệt về kiểu hoặc tác dụng phụ, hai biểu thức tương đương.

### 10.2. Tương đương phụ thuộc miền dữ liệu

Một mutant có thể tương đương trong miền hợp lệ nhưng khác ngoài miền đó.

Ví dụ, hệ thống quy định amount là số nguyên không âm. Nếu mutant thay đổi phép tính chỉ tạo khác biệt với amount âm, mutant có thể tương đương trong miền hợp lệ của chức năng. Nhưng nếu hệ thống phải từ chối amount âm và mã bị thay đổi làm validation khác đi, đó có thể là mutant không tương đương ở lớp validation.

Cần xác định miền đầu vào và hợp đồng của hàm trước khi loại mutant.

### 10.3. Không đánh dấu equivalent chỉ vì chưa tìm được test

Một mutant sống sót có thể khó phân biệt nhưng vẫn không tương đương. Để phân loại:
- Xem xét mã gốc và mutant.
- Xác định miền đầu vào hợp lệ.
- Xác định các đầu ra và tác dụng phụ quan sát được.
- Tìm giá trị có thể tạo khác biệt.
- Xem xét kiểu dữ liệu, exception, thứ tự và side effects.
- Ghi lập luận và người review.

### 10.4. Quản lý danh sách equivalent

Mỗi mutant tương đương nên có:
- Mutant ID.
- Vị trí và thay đổi.
- Phạm vi miền dữ liệu.
- Lập luận tương đương.
- Người xác nhận.
- Ngày hoặc phiên bản mã.
- Quyết định đưa vào hay loại khỏi mẫu số.

Nếu mã hoặc yêu cầu thay đổi, kết luận tương đương cần được xem xét lại.

## 11. Thiết kế test để tiêu diệt mutant

Không nên thêm test chỉ để làm score tăng. Mục tiêu là bổ sung test có giá trị nghiệp vụ và phát hiện được một sai lệch có ý nghĩa.

### 11.1. Từ mutant đến điều kiện phân biệt

Với mỗi mutant sống sót, xác định:
1. Chi tiết mã nào đã thay đổi?
2. Điều kiện nào làm mã gốc và mutant cho kết quả khác?
3. Đầu vào nào kích hoạt điều kiện đó?
4. Expected result đúng theo yêu cầu là gì?
5. Assertion nào quan sát được khác biệt?
6. Có tác dụng phụ nào cần kiểm tra không?

### 11.2. Ví dụ toán tử biên

Mã gốc:

~~~javascript
if (age >= 18) {
  return "ADULT";
}
return "MINOR";
~~~

Mutant:

~~~javascript
if (age > 18) {
  return "ADULT";
}
return "MINOR";
~~~

Dữ liệu phân biệt là age = 18. Các test age = 17 và age = 19 không phân biệt được hai phiên bản.

Test case:
- Input: age = 18.
- Expected: ADULT theo quy tắc đủ 18 tuổi.
- Assertion: kết quả đúng bằng ADULT.

Đây là test có giá trị vì kiểm tra một điểm biên nghiệp vụ, không chỉ phục vụ mutant.

### 11.3. Ví dụ toán tử logic

Mã gốc:

~~~javascript
if (isActive && hasPermission) {
  return "ALLOW";
}
return "DENY";
~~~

Mutant:

~~~javascript
if (isActive || hasPermission) {
  return "ALLOW";
}
return "DENY";
~~~

Các tổ hợp phân biệt:

| isActive | hasPermission | Mã gốc | Mutant |
|---|---|---|---|
| True | True | ALLOW | ALLOW |
| True | False | DENY | ALLOW |
| False | True | DENY | ALLOW |
| False | False | DENY | DENY |

Test cần có ít nhất một trong hai tổ hợp giữa để tiêu diệt mutant. Nếu cả hai điều kiện có ý nghĩa độc lập, nên kiểm tra cả hai theo quy tắc nghiệp vụ và C/DC hoặc MC/DC phù hợp.

### 11.4. Không tạo assertion phụ thuộc cú pháp mutant

Test nên kiểm tra hành vi hợp đồng, ví dụ “tài khoản không hoạt động bị từ chối”, thay vì kiểm tra implementation dùng toán tử AND. Nếu implementation được refactor mà hành vi vẫn đúng, test vẫn phải pass.

## 12. Mutation testing và các kỹ thuật test design

Mutation testing bổ sung cho các kỹ thuật thiết kế test. Mutant thường gợi ý dạng khoảng trống mà các kỹ thuật đó có thể xử lý.

| Kỹ thuật | Vai trò khi cải thiện test từ mutant |
|---|---|
| Phân lớp tương đương | Chọn đầu vào đại diện cho các miền có hành vi khác nhau |
| Boundary Value Analysis | Tiêu diệt mutant thay đổi <, <=, >, >= hoặc hằng số ngưỡng |
| Decision table | Kiểm tra các tổ hợp điều kiện và hành động |
| State transition | Phát hiện mutant làm sai điều kiện chuyển trạng thái hoặc trạng thái cuối |
| Pairwise / t-way | Tạo tổ hợp tham số để phân biệt các nhánh tương tác |
| Risk-based testing | Ưu tiên mutant ở logic có hậu quả lớn |
| Metamorphic testing | Kiểm tra quan hệ giữa các lần chạy khi expected value khó tính |
| Structural coverage | Xác định vùng mã chưa được test chạm tới |

### 12.1. Mutant toán tử so sánh thường dẫn đến BVA

Nếu mutant đổi >= thành >, cần kiểm tra đúng tại ngưỡng. Nếu đổi hằng số 100 thành 101, cần chọn các giá trị 100 và 101 để phân biệt.

### 12.2. Mutant điều kiện thường dẫn đến decision table

Nếu mutant đổi AND thành OR, hãy liệt kê tổ hợp điều kiện. Decision table cho biết tổ hợp nào được phép và hành động nào phải xảy ra.

### 12.3. Mutant trạng thái cần state transition testing

Nếu mutant thay điều kiện status = PENDING thành status khác CANCELLED, test cần kiểm tra nhiều trạng thái trước và sau, bao gồm chuyển tiếp hợp lệ và không hợp lệ.

Mutation testing có thể chỉ ra điều kiện bị thay đổi; state transition model giúp xác định bộ test có ý nghĩa.

## 13. Chọn phạm vi và độ sâu mutation testing

Mutation testing có thể tốn thời gian vì mỗi mutant cần build hoặc thực thi test. Cần chọn phạm vi phù hợp với mục tiêu.

### 13.1. Ưu tiên mã quan trọng

Có thể ưu tiên:
- Công thức tài chính và tính giá.
- Phân quyền và ranh giới tenant.
- Validation và kiểm tra điều kiện.
- Chuyển trạng thái.
- Xử lý retry, idempotency và transaction.
- Thuật toán phân bổ hoặc tính hạn mức.
- Các module có lịch sử defect cao.

Không nhất thiết chạy mutation testing toàn bộ repository ở mọi lần commit.

### 13.2. Phạm vi theo cấp độ

| Phạm vi | Mục tiêu | Lưu ý |
|---|---|---|
| Unit-level | Đánh giá test của hàm hoặc lớp nhỏ | Nhanh, dễ khoanh vùng |
| Component-level | Đánh giá tương tác trong một thành phần | Cần fixture và dependency phù hợp |
| Integration-level | Kiểm tra test phát hiện thay đổi qua ranh giới thành phần | Chậm hơn, dễ nhiễu môi trường |
| Critical-path | Tập trung logic có rủi ro cao | Phải xác định rõ phạm vi và operator |

Nên bắt đầu ở phạm vi nhỏ để dễ hiểu kết quả, sau đó mở rộng khi có mục tiêu và nguồn lực.

### 13.3. First-order và higher-order mutants

- **First-order mutant:** chỉ áp dụng một thay đổi tại một vị trí.
- **Higher-order mutant:** kết hợp nhiều thay đổi trong cùng một phiên bản.

First-order mutants thường dễ phân tích và được dùng phổ biến hơn. Higher-order mutants có thể mô phỏng lỗi kết hợp, nhưng các thay đổi có thể che khuất hoặc triệt tiêu tác động của nhau. Cần có lý do rõ ràng khi dùng.

### 13.4. Selective mutation

Có thể giới hạn operator hoặc phạm vi theo:
- Loại logic.
- File hoặc module.
- Mức rủi ro.
- Vùng mã vừa thay đổi.
- Lịch sử lỗi.
- Thời gian chạy cho phép.

Selective mutation làm giảm chi phí nhưng cũng giới hạn kết luận. Báo cáo phải nêu rõ phần mã và operator đã chọn.

## 14. Tối ưu chi phí chạy mutation testing

Một thay đổi nhỏ có thể tạo rất nhiều mutant. Nếu chạy toàn bộ test suite cho từng mutant, chi phí có thể rất lớn.

### 14.1. Chạy test liên quan trước

Nếu công cụ có khả năng xác định test chạm tới file hoặc dòng bị biến đổi, có thể chạy nhóm test liên quan trước. Khi mutant sống sót, có thể mở rộng sang test khác trong phạm vi.

Cần tránh bỏ sót test tích hợp hoặc test ở tầng khác có thể quan sát tác dụng phụ của mã bị biến đổi.

### 14.2. Incremental mutation testing

Trong pipeline thường xuyên, có thể ưu tiên:
- File thay đổi.
- Module bị ảnh hưởng.
- Mutant mới xuất hiện do diff.
- Các test liên quan.
- Vùng mã có rủi ro cao.

Định kỳ vẫn cần chạy phạm vi rộng hơn để phát hiện khoảng trống ngoài diff.

### 14.3. Parallel execution và isolation

Chạy mutant song song có thể giảm thời gian nhưng cần bảo đảm:
- Test data được cô lập.
- Không dùng chung tài khoản hoặc bản ghi gây xung đột.
- Dependency giả lập không bị ghi đè.
- Mỗi mutant có môi trường hoặc workspace phù hợp.
- Kết quả được gắn đúng Mutant ID.
- Test không phụ thuộc thứ tự chạy.

Nếu test có tác dụng phụ trên dữ liệu dùng chung, chạy song song có thể tạo kết quả giả.

### 14.4. Giới hạn thời gian và dừng sớm

Một test đã tiêu diệt mutant thì không cần chạy thêm mọi test còn lại cho mutant đó nếu mục tiêu chỉ là xác định killed. Tuy nhiên, cần lưu test đã tiêu diệt và bằng chứng.

Timeout cần được phân loại theo chính sách; không tự động xem mọi timeout là killed. Có thể đặt giới hạn riêng cho từng mutant để tránh một mutant làm treo toàn bộ pipeline.

## 15. Mutation testing trong CI/CD

Mutation testing thường phù hợp với các pipeline có thời gian chạy đủ lớn hoặc được chia thành job riêng.

### 15.1. Chiến lược theo pipeline

Một chiến lược tham khảo:

- Pull request: chạy mutation testing chọn lọc trên mã quan trọng vừa thay đổi.
- Main branch: chạy phạm vi module rộng hơn theo lịch hoặc sau thay đổi lớn.
- Release candidate: chạy bộ mutation testing được phê duyệt cho các thành phần trọng yếu.
- Định kỳ: rà soát operator, equivalent mutants và các vùng có score thấp.

Không nên đặt một job mutation testing quá nặng vào mọi lần build nếu làm giảm tốc độ phản hồi mà không tạo thêm giá trị tương xứng.

### 15.2. Điều kiện chặn pipeline

Có thể đặt điều kiện dựa trên:
- Mutation score tối thiểu theo module.
- Không tăng số survived mutant nghiêm trọng.
- Không có mutant chưa phân loại ở logic quan trọng.
- Không có test baseline flaky.
- Không có regression trong các mutant đã từng bị tiêu diệt.

Ngưỡng phải được thống nhất với nhóm và có cơ chế xử lý ngoại lệ. Không nên chặn release chỉ vì score giảm do một mutant tương đương hoặc operator mới chưa được review.

### 15.3. Theo dõi xu hướng

Theo dõi score theo thời gian có thể cho thấy:
- Test suite đang mạnh lên hay yếu đi.
- Một thay đổi mã làm xuất hiện nhiều mutant sống sót.
- Module nào liên tục có assertion yếu.
- Operator nào tạo nhiều equivalent mutant.
- Chi phí chạy tăng nhanh.

So sánh xu hướng chỉ có ý nghĩa khi giữ tương đối ổn định phạm vi, operator, công cụ và quy tắc phân loại.

## 16. Giới hạn của mutation testing

Mutation testing là kỹ thuật mạnh nhưng có những giới hạn cần hiểu trước khi diễn giải score.

### 16.1. Mutant không đại diện mọi lỗi thật

Các operator tạo ra một tập lỗi giả lập. Lỗi thiết kế, lỗi tích hợp, lỗi cấu hình, lỗi dữ liệu, lỗi concurrency hoặc lỗi yêu cầu có thể không được đại diện.

### 16.2. Equivalent mutant khó phân loại

Một số mutant cần phân tích sâu mới biết có tương đương không. Nếu loại quá nhiều mutant mà không có căn cứ, score có thể bị thổi phồng.

### 16.3. Chi phí thực thi cao

Số mutant có thể lớn; mỗi mutant có thể cần build và chạy test. Cần tối ưu phạm vi, chạy test liên quan và ưu tiên rủi ro.

### 16.4. Phụ thuộc chất lượng test oracle

Một test có thể tiêu diệt mutant nhưng assertion lại kiểm tra chi tiết không thuộc hợp đồng, hoặc test fail do tác dụng phụ không liên quan. Cần xác minh nguyên nhân kill.

### 16.5. Test có thể bị flaky

Nếu cùng một mutant cho kết quả khác nhau giữa các lần chạy, score không đáng tin. Phải xử lý tính không ổn định của test, thời gian, dữ liệu dùng chung và dependency.

### 16.6. Score cao không chứng minh sản phẩm không có lỗi

Score cao chỉ cho thấy test suite tiêu diệt phần lớn mutant thuộc tập đã chọn. Nó không chứng minh mọi yêu cầu, mọi đầu vào hoặc mọi tình huống vận hành đã được kiểm tra.

### 16.7. Operator có thể không phù hợp miền ứng dụng

Một số operator tạo mutant vô nghĩa hoặc tương đương thường xuyên. Cần cấu hình tập operator phù hợp với ngôn ngữ và loại lỗi có khả năng xảy ra.

## 17. Phân biệt mutation testing với fault injection và fuzzing

Ba kỹ thuật đều có thể làm lộ điểm yếu, nhưng đối tượng tác động khác nhau.

| Kỹ thuật | Tác động vào | Mục tiêu |
|---|---|---|
| Mutation testing | Mã nguồn hoặc logic chương trình bằng thay đổi có chủ đích | Đánh giá test suite có phát hiện sai lệch mã hay không |
| Fault injection | Dependency, mạng, phần cứng, dữ liệu hoặc runtime | Kiểm tra khả năng xử lý lỗi và phục hồi |
| Fuzzing | Đầu vào được sinh hoặc biến đổi tự động | Tìm lỗi với dữ liệu bất thường, cấu trúc lạ hoặc chuỗi đầu vào lớn |

Ví dụ:
- Mutation testing đổi >= thành > để xem test có bắt lỗi ngưỡng không.
- Fault injection làm payment provider timeout để xem hệ thống xử lý giao dịch chờ ra sao.
- Fuzzing sinh chuỗi JSON, giá trị số hoặc payload bất thường để tìm lỗi parser và validation.

Có thể kết hợp các kỹ thuật. Fuzzing tạo đầu vào, mutation testing đánh giá test có phát hiện các biến thể mã, còn fault injection kiểm tra phản ứng khi dependency gặp lỗi.

## 18. Mẫu quản lý mutant và kết quả

Một báo cáo có thể có các trường sau:

| Trường | Nội dung |
|---|---|
| Mutation Run ID | Mã lần chạy |
| Build / Commit | Phiên bản mã gốc |
| Scope | Module, package hoặc file |
| Mutant ID | Mã mutant |
| Source location | File, dòng và biểu thức |
| Operator | Loại thay đổi |
| Original code | Đoạn mã gốc |
| Mutated code | Đoạn mã sau biến đổi |
| Related requirement | Requirement ID / Rule ID |
| Tests executed | Test đã chạy trên mutant |
| Mutant status | Killed, survived, equivalent, no coverage, timeout... |
| Killing test | Test tiêu diệt mutant |
| Failure evidence | Assertion, response, log hoặc diff |
| Equivalent rationale | Lý do xác nhận tương đương |
| Follow-up | Test bổ sung hoặc hành động |
| Reviewer | Người xác nhận phân loại |

### 18.1. Mẫu summary report

~~~text
Mutation run: MUT-PR-245
Build: commit abc123
Scope: pricing-module
Operators: relational, arithmetic, conditional, return

Total generated: 120
Killed: 82
Survived: 25
Equivalent: 8
No coverage: 3
Compile error / invalid: 2

Score policy:
  Killed / (Total valid mutants - Equivalent)
  Invalid mutants excluded
  No-coverage mutants remain visible and are counted as not killed

Mutation score:
  82 / (118 - 8) = 74.5%

High-risk survivors:
  M-PRICE-017: threshold comparison
  M-PRICE-021: discount cap
Follow-up:
  Add boundary test and assertion for capped discount
~~~

Các số liệu chỉ minh họa định dạng. Trong ví dụ, chính sách tính score phải được áp dụng nhất quán: invalid mutants bị loại; no-coverage được giữ trong mẫu số như chưa bị tiêu diệt; equivalent bị loại khi đã có căn cứ. Nếu công cụ dùng quy ước khác, báo cáo phải ghi lại công thức thực tế.

### 18.2. Mutation score theo module

Không chỉ xem score toàn dự án. Có thể phân tích theo:
- Module hoặc package.
- Loại operator.
- Mức độ rủi ro.
- Nhóm yêu cầu.
- Nhánh nghiệp vụ.
- Loại test đã tiêu diệt mutant.

Một module có score thấp nhưng ít rủi ro có thể được ưu tiên sau module phân quyền hoặc thanh toán có score trung bình. Quyết định phải dựa trên rủi ro, không chỉ xếp hạng phần trăm.

## 19. Quy trình cải thiện test suite từ kết quả mutation testing

Có thể áp dụng quy trình sau để chuyển kết quả mutation testing thành hành động cụ thể.

### Bước 1: Xác nhận baseline

Chạy test suite trên mã gốc, xác nhận build và test ổn định. Sửa hoặc phân loại các lỗi baseline trước khi phân tích mutant.

### Bước 2: Chọn phạm vi và operator

Xác định module, file, loại operator, thời gian và chính sách phân loại mutant.

### Bước 3: Tạo và chạy mutant

Sinh mutant, chạy test liên quan và lưu kết quả theo Mutant ID.

### Bước 4: Phân loại trạng thái

Tách killed, survived, equivalent, no coverage, invalid, timeout và lỗi môi trường. Không gộp trạng thái không cùng ý nghĩa.

### Bước 5: Điều tra survived

Kiểm tra reachability, dữ liệu phân biệt, assertion, oracle, side effects và tính tương đương.

### Bước 6: Thiết kế test bổ sung

Dùng BVA, decision table, condition coverage, state transition hoặc kỹ thuật phù hợp để tạo test có giá trị nghiệp vụ.

### Bước 7: Xác minh test mới

Chạy test trên mã gốc để bảo đảm pass. Sau đó chạy lại trên mutant mục tiêu để xác nhận mutant bị tiêu diệt vì đúng lý do.

### Bước 8: Rà soát tác động

Kiểm tra test mới có quá phụ thuộc implementation không, có làm suite flaky hoặc chậm quá mức không, và có ảnh hưởng test khác không.

### Bước 9: Cập nhật báo cáo và truy vết

Ghi Mutant ID, Test Case ID, Requirement ID, bằng chứng kill và thay đổi score. Giữ lại lịch sử để so sánh.

## 20. Checklist review mutation testing

**Thiết lập**
- Baseline trên mã gốc đã pass và ổn định chưa?
- Phạm vi mã và phiên bản build đã rõ chưa?
- Mutation operators có phù hợp ngôn ngữ và miền ứng dụng không?
- Cấu hình timeout, runner và test isolation đã xác định chưa?

**Phân loại**
- Killed có bằng chứng test fail do mutant không?
- Survived có được điều tra reachability và assertion không?
- Equivalent có lập luận theo miền dữ liệu hợp lệ không?
- No coverage có được phân biệt với survived đã thực thi không?
- Compile error, timeout và lỗi môi trường có được báo riêng không?

**Chất lượng test**
- Expected result có độc lập với implementation không?
- Assertion có kiểm tra giá trị và tác dụng phụ quan trọng không?
- Có test giá trị biên cho mutant toán tử so sánh không?
- Có test tổ hợp cho mutant logic không?
- Có test trạng thái cho mutant điều kiện chuyển tiếp không?
- Test mới có pass trên mã gốc và kill mutant mục tiêu không?

**Score và báo cáo**
- Công thức và mẫu số đã được công bố chưa?
- Equivalent, no coverage và invalid được xử lý nhất quán chưa?
- Score có được phân tích theo module và rủi ro không?
- Có tránh đặt ngưỡng chung thiếu căn cứ không?
- Công cụ, phiên bản, operator và phạm vi có được lưu không?

**Truy vết và cải tiến**
- Mutant ID có liên kết với vị trí mã và Rule ID không?
- Killing test có được ghi lại không?
- Survived mutant có owner và follow-up không?
- Equivalent mutant có lý do và người review không?
- Kết quả có được dùng để cải thiện test suite thay vì chỉ báo phần trăm không?

## 21. Kết luận

Mutation testing đánh giá sức phát hiện lỗi của bộ test bằng cách tạo các biến thể mã nguồn có chủ đích và kiểm tra xem test suite có phát hiện được sai lệch hay không. Mutant bị tiêu diệt cho thấy có test phát hiện thay đổi; mutant sống sót gợi ý khoảng trống về dữ liệu, assertion, oracle hoặc phạm vi; mutant tương đương cần được phân tích và ghi căn cứ riêng.

Mutation score là tín hiệu định lượng hữu ích khi phạm vi, operator, mẫu số và quy tắc phân loại được công bố rõ. Nó không đại diện cho tỷ lệ mọi lỗi thực tế đã được phát hiện và không thay thế requirement coverage, code coverage, review hoặc kiểm thử theo rủi ro. Giá trị lớn nhất của mutation testing nằm ở việc xem từng mutant sống sót, tìm ra vì sao test không phân biệt được hành vi, rồi bổ sung test có expected result độc lập và có ý nghĩa nghiệp vụ. Khi mỗi mutant, test case, quy tắc và bằng chứng được liên kết, nhóm có thể đánh giá và cải thiện sức mạnh của bộ test một cách có kiểm chứng.
