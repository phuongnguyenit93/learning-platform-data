# MC/DC và việc chứng minh ảnh hưởng độc lập của từng điều kiện

Một quyết định nghiệp vụ thường phụ thuộc vào nhiều điều kiện cùng lúc. Ví dụ, hệ thống chỉ cho phép thanh toán khi tài khoản đang hoạt động, người dùng đã xác thực và đơn hàng còn hiệu lực. Kiểm tra một trường hợp tất cả điều kiện đều đúng chỉ chứng minh đường thành công. Kiểm tra mỗi điều kiện một lần đúng và một lần sai cũng chưa chắc chứng minh được từng điều kiện thực sự làm thay đổi kết quả quyết định.

**Modified Condition/Decision Coverage (MC/DC)** là tiêu chí bao phủ logic yêu cầu chứng minh rằng mỗi điều kiện thành phần có thể độc lập làm thay đổi kết quả của quyết định tổng thể. Thay vì chỉ đếm số lần điều kiện nhận `true` hoặc `false`, MC/DC tìm các cặp test có thể chỉ ra ảnh hưởng riêng của từng điều kiện lên quyết định.

Trong phạm vi `VALIDATION_TESTING_TEST_DESIGN`, MC/DC giúp thiết kế test case từ biểu thức logic có nhiều điều kiện, làm rõ điều kiện nào quyết định kết quả và cung cấp bằng chứng có thể truy vết tới quy tắc nghiệp vụ. Bài học này tập trung vào cách phân rã biểu thức, tạo cặp kiểm thử độc lập, phân biệt các biến thể MC/DC và xử lý ràng buộc khiến một cặp kiểm thử khó hoặc không thể thực hiện.

## 1. MC/DC là gì?

MC/DC là viết tắt của *Modified Condition/Decision Coverage*, thường được dịch là bao phủ điều kiện/quyết định sửa đổi. Tiêu chí này yêu cầu:

1. Mỗi điểm vào và điểm ra liên quan của chương trình được thực thi theo tiêu chí bao phủ áp dụng.
2. Mỗi quyết định nhận cả kết quả `true` và `false`.
3. Mỗi điều kiện thành phần nhận cả `true` và `false` trong tập test.
4. Với mỗi điều kiện, có bằng chứng rằng thay đổi riêng điều kiện đó làm thay đổi kết quả quyết định, trong khi ảnh hưởng của các điều kiện còn lại được kiểm soát theo biến thể MC/DC đã chọn.

Một **quyết định (*decision*)** là biểu thức Boolean tổng thể điều khiển một nhánh hoặc kết quả. Một **điều kiện (*condition*)** là biểu thức Boolean thành phần có thể ảnh hưởng tới quyết định đó.

Ví dụ:

```text
decision = is_authenticated AND account_active AND order_valid
```

Trong biểu thức này:

- `is_authenticated` là điều kiện A.
- `account_active` là điều kiện B.
- `order_valid` là điều kiện C.
- Kết quả của `A AND B AND C` là quyết định D.

Để chứng minh A độc lập ảnh hưởng đến D, cần một cặp test mà A thay đổi, D thay đổi, còn B và C được giữ cố định theo tiêu chí đã chọn. Tương tự cho B và C.

MC/DC thường được sử dụng trong các hệ thống có yêu cầu an toàn hoặc độ tin cậy cao, nhưng kỹ thuật này cũng hữu ích khi một quyết định nghiệp vụ quan trọng có nhiều điều kiện và nhóm cần bằng chứng rõ về từng điều kiện.

## 2. Phân biệt statement, decision, condition và MC/DC coverage

Các tiêu chí bao phủ trả lời những câu hỏi khác nhau:

| Tiêu chí | Câu hỏi được trả lời | Điều chưa được bảo đảm |
|---|---|---|
| Statement coverage | Câu lệnh có được thực thi không? | Mọi kết quả của quyết định có được kiểm tra không? |
| Decision/branch coverage | Quyết định đã cho cả `true` và `false` chưa? | Mỗi điều kiện thành phần có ảnh hưởng độc lập chưa? |
| Condition coverage | Mỗi điều kiện thành phần đã nhận `true` và `false` chưa? | Thay đổi riêng từng điều kiện có làm đổi quyết định không? |
| MC/DC | Mỗi điều kiện có cặp bằng chứng ảnh hưởng độc lập tới quyết định không? | Không tự chứng minh mọi đường đi hoặc mọi tổ hợp đã được kiểm tra |

Ví dụ với `A AND B`:

| Test | A | B | D = A AND B |
|---|---|---|---|
| T1 | True | True | True |
| T2 | False | False | False |

Hai test này bao phủ cả hai kết quả của D và cả hai giá trị của A, B. Tuy nhiên, chúng không chứng minh riêng A hay B làm thay đổi D, vì cả hai điều kiện cùng thay đổi. Không thể xác định điều kiện nào tạo ra sự thay đổi quyết định.

Một tập test phù hợp MC/DC cho `A AND B` là:

| Test | A | B | D |
|---|---|---|---|
| T1 | True | True | True |
| T2 | False | True | False |
| T3 | True | False | False |

- A độc lập ảnh hưởng: so sánh T1 với T2; B giữ `True`, A đổi và D đổi.
- B độc lập ảnh hưởng: so sánh T1 với T3; A giữ `True`, B đổi và D đổi.

Ba test này đáp ứng MC/DC cho biểu thức đơn giản `A AND B`. Chúng cũng bao phủ cả hai kết quả quyết định và cả hai giá trị của từng điều kiện.

## 3. Phân rã quyết định thành điều kiện nguyên tử

Trước khi tạo test, cần xác định đúng quyết định và các điều kiện thành phần. Mỗi điều kiện phải là một biểu thức Boolean có thể được đánh giá riêng trong logic của quyết định.

Ví dụ:

```text
can_submit = user_authenticated
             AND account_active
             AND (is_owner OR is_admin)
             AND document_not_expired
```

Có thể đặt tên:

- A = `user_authenticated`.
- B = `account_active`.
- C = `is_owner`.
- D = `is_admin`.
- E = `document_not_expired`.
- Quyết định D0 = `A AND B AND (C OR D) AND E`.

Không nên coi `(C OR D)` là một điều kiện nguyên tử nếu mục tiêu là chứng minh ảnh hưởng độc lập của `is_owner` và `is_admin`. Cần phân rã đến các điều kiện thành phần mà yêu cầu muốn kiểm tra.

### Đặt tên và ghi định nghĩa điều kiện

Mỗi điều kiện nên có:

- ID ổn định, ví dụ `COND-AUTH-01`.
- Biểu thức hoặc thuộc tính nguồn.
- Ý nghĩa nghiệp vụ.
- Nguồn dữ liệu và kiểu giá trị.
- Quy tắc chuyển đổi giá trị sang `true`/`false`.
- Điều kiện tiền đề hoặc phụ thuộc.

Ví dụ:

| ID | Điều kiện | Ý nghĩa | Quy tắc đánh giá |
|---|---|---|---|
| A | `user_authenticated` | Người dùng đã xác thực | `true` khi phiên hoặc token hợp lệ |
| B | `account_active` | Tài khoản được phép hoạt động | `true` khi trạng thái tài khoản là `ACTIVE` |
| C | `is_owner` | Người dùng sở hữu tài liệu | `true` khi user ID khớp owner ID |
| D | `is_admin` | Người dùng có quyền quản trị phù hợp | `true` khi quyền quản trị được cấp và còn hiệu lực |
| E | `document_not_expired` | Tài liệu chưa hết hiệu lực | `true` khi thời điểm kiểm tra còn trong khoảng hiệu lực |

Điều kiện phải được định nghĩa theo quy tắc thực tế. Ví dụ, quyền quản trị có thể không bỏ qua trạng thái tài khoản bị khóa; nếu vậy, không được gộp điều kiện quyền với điều kiện tài khoản hoạt động.

### Phân biệt điều kiện Boolean với dữ liệu đầu vào

Một điều kiện Boolean có thể được tính từ nhiều giá trị dữ liệu. Ví dụ `account_active` có thể được suy ra từ trạng thái tài khoản, thời hạn và cờ khóa. MC/DC xét điều kiện Boolean trong quyết định, còn các test dữ liệu có thể cần kiểm tra cách tính điều kiện đó.

Nếu điều kiện `account_active` sai vì tài khoản bị khóa hoặc vì tài khoản đã đóng, đây có thể là hai lớp dữ liệu khác nhau cần test riêng. Không nhất thiết tạo thêm hai điều kiện MC/DC nếu biểu thức quyết định chỉ nhận một Boolean `account_active`; nhưng cần bảo đảm logic tạo Boolean đó được kiểm tra ở mức phù hợp.

## 4. Nguyên tắc tạo cặp độc lập

Với mỗi điều kiện Cᵢ, cần tìm hai test case sao cho:

1. Giá trị Cᵢ khác nhau giữa hai test.
2. Kết quả quyết định tổng thể khác nhau.
3. Ảnh hưởng của các điều kiện khác được giữ cố định hoặc được chứng minh là bị che theo biến thể MC/DC được sử dụng.
4. Cả hai test đều nằm trong miền dữ liệu và trạng thái được phép, trừ khi mục tiêu là kiểm tra riêng hành vi từ chối dữ liệu không hợp lệ.

Với biến thể *unique-cause MC/DC*, các điều kiện còn lại phải giữ nguyên. Với *masking MC/DC*, một số điều kiện khác có thể thay đổi nếu thay đổi đó bị che và không ảnh hưởng tới kết quả quyết định trong cặp đang xét.

### Ví dụ với phép AND

Xét:

\[
D = A \land B \land C
\]

Một tập test đơn giản:

| Test | A | B | C | D |
|---|---|---|---|---|
| T1 | T | T | T | T |
| T2 | F | T | T | F |
| T3 | T | F | T | F |
| T4 | T | T | F | F |

Cặp độc lập:

- A: T1/T2.
- B: T1/T3.
- C: T1/T4.

Mỗi điều kiện được đổi riêng từ `T` sang `F` trong khi hai điều kiện còn lại giữ `T`. Tập bốn test này đáp ứng unique-cause MC/DC cho biểu thức AND ba điều kiện.

### Ví dụ với phép OR

Xét:

\[
D = A \lor B \lor C
\]

Một tập test đơn giản:

| Test | A | B | C | D |
|---|---|---|---|---|
| T1 | F | F | F | F |
| T2 | T | F | F | T |
| T3 | F | T | F | T |
| T4 | F | F | T | T |

Cặp độc lập:

- A: T1/T2.
- B: T1/T3.
- C: T1/T4.

Mỗi điều kiện được đổi riêng từ `F` sang `T` trong khi hai điều kiện còn lại giữ `F`.

### Vì sao cần kết quả quyết định đổi?

Nếu A thay đổi nhưng quyết định vẫn giữ nguyên, chưa có bằng chứng A độc lập ảnh hưởng tới quyết định trong cặp đó. Ví dụ với `A OR B`, khi B luôn `True`, thay đổi A từ `False` sang `True` không đổi kết quả D. B đang che ảnh hưởng của A trong ngữ cảnh đó.

Muốn chứng minh A có ảnh hưởng, cần đặt B=`False` để D phản ánh giá trị A. Cặp `(A=False, B=False)` và `(A=True, B=False)` chứng minh được ảnh hưởng của A.

## 5. Ví dụ đầy đủ: biểu thức có AND và OR

Xét quyết định:

\[
D = (A \land B) \lor C
\]

Có ba điều kiện nguyên tử A, B và C. Bảng chân trị đầy đủ gồm tám tổ hợp:

| A | B | C | A AND B | D |
|---|---|---|---|---|
| T | T | T | T | T |
| T | T | F | T | T |
| T | F | T | F | T |
| T | F | F | F | F |
| F | T | T | F | T |
| F | T | F | F | F |
| F | F | T | F | T |
| F | F | F | F | F |

Một tập bốn test có thể chứng minh ảnh hưởng độc lập của cả ba điều kiện theo unique-cause MC/DC:

| Test | A | B | C | D |
|---|---|---|---|---|
| T1 | T | T | F | T |
| T2 | F | T | F | F |
| T3 | T | F | F | F |
| T4 | F | T | T | T |

Các cặp chứng minh:

- **A độc lập:** T1 và T2. B=`T`, C=`F` giữ nguyên; A đổi `T` thành `F`; D đổi `T` thành `F`.
- **B độc lập:** T1 và T3. A=`T`, C=`F` giữ nguyên; B đổi `T` thành `F`; D đổi `T` thành `F`.
- **C độc lập:** T2 và T4. A=`F`, B=`T` giữ nguyên; C đổi `F` thành `T`; D đổi `F` thành `T`.

Như vậy, bốn test bao phủ các giá trị của A, B, C, cả hai kết quả của D và có cặp độc lập cho từng điều kiện. Bảng chân trị đầy đủ vẫn hữu ích để kiểm tra tính đúng của biểu thức, nhưng không phải lúc nào cũng cần chạy đủ tám tổ hợp nếu mục tiêu là MC/DC và các điều kiện không có ràng buộc khác.

## 6. Unique-cause MC/DC và masking MC/DC

Có nhiều cách định nghĩa tính độc lập trong MC/DC. Nhóm cần thống nhất biến thể áp dụng theo tiêu chuẩn, hợp đồng hoặc quy trình dự án. Không nên ghi “đã đạt MC/DC” mà không nêu cách xử lý các điều kiện khác trong cặp.

### Unique-cause MC/DC

Với unique-cause MC/DC, khi so sánh hai test để chứng minh điều kiện Cᵢ:

- Cᵢ phải thay đổi.
- Quyết định phải thay đổi.
- Tất cả điều kiện còn lại phải giữ nguyên.

Ví dụ với `D = A AND B`, cặp `(A=T, B=T)` và `(A=F, B=T)` chứng minh A; cặp `(A=T, B=T)` và `(A=T, B=F)` chứng minh B.

Ưu điểm là lập luận rõ ràng và dễ rà soát. Hạn chế là có thể không tạo được cặp khi các điều kiện bị ràng buộc bởi dữ liệu hoặc khi biểu thức có điều kiện lặp và phụ thuộc.

### Masking MC/DC

Với masking MC/DC, điều kiện đang xét vẫn phải thay đổi và quyết định phải thay đổi. Các điều kiện khác có thể thay đổi giữa hai test nếu sự thay đổi của chúng bị che trong biểu thức và không làm sai kết luận về ảnh hưởng của điều kiện đang xét.

“Bị che” có nghĩa là thay đổi của điều kiện kia không ảnh hưởng tới kết quả quyết định trong ngữ cảnh cặp đang xét. Điều này phải được chứng minh từ cấu trúc Boolean, không thể chỉ nói rằng điều kiện kia không quan trọng.

Masking MC/DC hữu ích khi một số tổ hợp giữ cố định mọi điều kiện là không thể tạo hoặc không phù hợp với ràng buộc, nhưng việc áp dụng cần tuân thủ định nghĩa của tiêu chuẩn dự án. Không được dùng masking như lý do tùy tiện để cho phép nhiều điều kiện thay đổi mà không phân tích.

### Chọn biến thể nào?

Hãy xác định:

- Tiêu chuẩn hoặc quy định nào yêu cầu MC/DC.
- Tiêu chuẩn đó chấp nhận unique-cause, masking hay quy tắc cụ thể khác.
- Công cụ coverage sử dụng cách diễn giải nào.
- Các điều kiện có quan hệ dữ liệu khiến cặp unique-cause không thể thực hiện không.
- Bằng chứng nào cần lưu để người rà soát kiểm tra được cặp độc lập.

Nếu dự án không quy định, hãy thống nhất cách áp dụng trước khi thiết kế bộ test và ghi nó trong kế hoạch kiểm thử.

## 7. Điều kiện bị che và điều kiện quyết định kết quả

Trong biểu thức Boolean, một điều kiện có thể nhận cả `true` và `false` nhưng không có ảnh hưởng tới quyết định trong một số ngữ cảnh.

Ví dụ:

\[
D = A \lor B
\]

Khi B=`True`, D luôn `True` bất kể A. Vì vậy, B che ảnh hưởng của A trong hai test có B=`True`. Để chứng minh A, đặt B=`False`.

Tương tự, với:

\[
D = A \land B
\]

Khi B=`False`, D luôn `False` bất kể A. B che ảnh hưởng của A trong ngữ cảnh đó. Để chứng minh A, đặt B=`True`.

### Bảng hướng dẫn chọn ngữ cảnh

| Biểu thức | Điều kiện cần chứng minh | Giá trị nên giữ cho điều kiện còn lại | Lý do |
|---|---|---|---|
| `A AND B` | A | B=`True` | Khi B sai, D luôn sai |
| `A AND B` | B | A=`True` | Khi A sai, D luôn sai |
| `A OR B` | A | B=`False` | Khi B đúng, D luôn đúng |
| `A OR B` | B | A=`False` | Khi A đúng, D luôn đúng |

Việc chọn ngữ cảnh này là cách trực tiếp để tạo cặp unique-cause cho biểu thức hai điều kiện. Với biểu thức phức tạp, cần phân tích cấu trúc và có thể lập bảng chân trị hoặc dùng công cụ phân tích Boolean.

## 8. Ràng buộc dữ liệu có thể khiến cặp độc lập khó tạo

Trong hệ thống thực tế, các điều kiện không phải lúc nào cũng độc lập về dữ liệu. Ví dụ:

```text
D = is_minor OR has_guardian_consent
```

Nếu quy tắc dữ liệu quy định người chưa thành niên luôn phải có người giám hộ trong một số loại giao dịch, có thể không tạo được một tổ hợp dữ liệu nghiệp vụ hợp lệ cho một cặp độc lập cụ thể. Cần phân biệt ràng buộc của nghiệp vụ với giả định của người thiết kế test.

Các bước xử lý:

1. Ghi biểu thức Boolean và định nghĩa từng điều kiện.
2. Viết ràng buộc dữ liệu hoặc trạng thái có nguồn xác nhận.
3. Tìm cặp test làm thay đổi điều kiện đang xét và kết quả quyết định.
4. Kiểm tra cặp có nằm trong miền hợp lệ không.
5. Nếu unique-cause không khả thi, xác định masking MC/DC có được tiêu chuẩn chấp nhận và có thể chứng minh không.
6. Nếu không có cặp hợp lệ theo tiêu chí bắt buộc, ghi nhận khoảng trống hoặc ngoại lệ cần phê duyệt; không tự tuyên bố đã đạt MC/DC.

### Không tạo dữ liệu giả trái hợp đồng để đạt coverage

Có thể gọi trực tiếp một hàm nội bộ với tổ hợp không thể xuất hiện qua API để kiểm tra một nhánh kỹ thuật. Nhưng test đó không chứng minh hệ thống đạt MC/DC trên miền nghiệp vụ hợp lệ nếu tiêu chí yêu cầu đánh giá luồng thực tế.

Hãy phân biệt:

- Test theo miền đầu vào được hỗ trợ.
- Test thành phần với trạng thái hoặc dữ liệu giả lập có chủ đích.
- Test xác thực đầu vào sai tại ranh giới công khai.
- Test kiểm tra mã phòng vệ khi bất biến bị vi phạm.

Mỗi loại có mục tiêu và phạm vi bao phủ riêng. Ghi nhãn đúng để báo cáo không gây hiểu nhầm.

## 9. Điều kiện lặp và biểu thức có cấu trúc phức tạp

Một biến hoặc điều kiện có thể xuất hiện nhiều lần trong cùng quyết định:

```text
D = (A AND B) OR (A AND C)
```

Về đại số Boolean, biểu thức có thể rút gọn thành:

\[
D = A \land (B \lor C)
\]

Nếu cùng một biến A xuất hiện hai lần, cần xác định đang xem đó là một điều kiện logic hay hai lần xuất hiện (*condition occurrences*) theo định nghĩa của công cụ và tiêu chuẩn. Nếu hai lần xuất hiện thực tế được tính từ cùng một giá trị, chúng không thể được thay đổi độc lập trong dữ liệu đầu vào. Nếu mỗi lần gọi hàm hoặc đọc dữ liệu có thể trả kết quả khác nhau, đó là một vấn đề về tính ổn định của biểu thức và có thể cần tách giá trị ra trước khi đánh giá.

Ví dụ, tránh biểu thức có tác dụng phụ như:

```python
if read_flag() and read_flag():
    perform_action()
```

Hai lần đọc có thể trả kết quả khác nhau nếu nguồn thay đổi giữa chừng. Nếu nghiệp vụ muốn kiểm tra cùng một cờ, hãy đọc một lần vào biến và dùng giá trị đó. Biểu thức có điều kiện thuần, ổn định giúp phân tích MC/DC dễ hiểu và kết quả test có thể tái hiện.

### Rút gọn biểu thức có được không?

Rút gọn Boolean có thể làm rõ điều kiện thừa hoặc nhánh không ảnh hưởng, nhưng không nên thay biểu thức đang được đo bằng một biểu thức tương đương rồi tuyên bố coverage của mã gốc đã đạt. MC/DC được đo trên cấu trúc quyết định cụ thể theo quy tắc của công cụ. Nếu refactor biểu thức, cần chạy lại coverage trên mã sau thay đổi và cập nhật liên kết truy vết.

## 10. Đánh giá điều kiện trong biểu thức lồng nhau

Một quyết định nghiệp vụ có thể được viết thành nhiều `if` lồng nhau hoặc một biểu thức Boolean lớn. Ví dụ:

```python
def can_refund(order, user):
    if not user.authenticated:
        return False

    if not user.has_refund_permission:
        return False

    if order.status == "DELIVERED" and order.within_return_window:
        return True

    return False
```

Đoạn mã có nhiều quyết định riêng:

- Quyết định 1: `user.authenticated`.
- Quyết định 2: `user.has_refund_permission`.
- Quyết định 3: `order.status == DELIVERED AND order.within_return_window`.

Không nên gộp mọi điều kiện của hàm thành một quyết định duy nhất nếu cấu trúc mã và công cụ đo chúng như các decision riêng. MC/DC thường được đánh giá cho từng quyết định; mỗi quyết định cần có tập cặp độc lập cho các điều kiện thuộc nó.

Nếu muốn kiểm tra toàn bộ quy tắc nghiệp vụ như một biểu thức duy nhất, có thể mô hình hóa nó riêng trong thiết kế test, nhưng cần phân biệt coverage mô hình nghiệp vụ với MC/DC do công cụ đo trên mã thực thi.

## 11. Short-circuit evaluation và đo MC/DC

Nhiều ngôn ngữ đánh giá Boolean theo kiểu short-circuit:

- Với `A AND B`, nếu A=`False`, B có thể không được đánh giá.
- Với `A OR B`, nếu A=`True`, B có thể không được đánh giá.

Điều này có thể ảnh hưởng tới instrumentation và cách công cụ báo cáo condition coverage hoặc MC/DC. Cần phân biệt giá trị logic được xác định bởi dữ liệu với việc biểu thức con có thực sự được thực thi tại thời điểm đó.

Ví dụ:

```python
if is_authenticated(user) and account_active(user):
    allow_access()
```

Nếu `is_authenticated` trả `False`, `account_active` có thể không được gọi. Điều đó không tự có nghĩa test thiếu giá trị logic cho B; nhưng một số công cụ chỉ ghi nhận điều kiện đã được đánh giá và có thể yêu cầu thêm test hoặc cách instrumentation phù hợp.

Thực hành:

- Tránh điều kiện có tác dụng phụ.
- Dùng giá trị đầu vào xác định và có thể tái hiện.
- Xem cách công cụ đo điều kiện bị short-circuit.
- Đọc tài liệu của tiêu chuẩn và công cụ để biết cách tính cặp MC/DC.
- Không tự suy ra coverage đạt chỉ từ bảng giá trị Boolean nếu báo cáo instrumentation cho kết quả khác.

## 12. Thiết kế test case từ các cặp MC/DC

Một cặp MC/DC là bằng chứng cho một điều kiện trong một quyết định. Khi chuyển thành test case, cần gắn các giá trị Boolean với dữ liệu thực tế, tiền điều kiện và kết quả quan sát được.

Ví dụ quyết định cho phép hoàn tiền:

\[
D = authenticated \land permission \land (delivered \land withinWindow)
\]

Đặt:

- A = người dùng đã xác thực.
- B = người dùng có quyền hoàn tiền.
- C = đơn đã giao.
- D = vẫn trong thời hạn yêu cầu trả/hoàn.
- Quyết định tổng thể R = `A AND B AND C AND D`.

Một tập test đơn giản dùng baseline tất cả điều kiện đúng và lần lượt làm sai từng điều kiện:

| Test | A | B | C | D | R |
|---|---|---|---|---|---|
| REF-01 | T | T | T | T | T |
| REF-02 | F | T | T | T | F |
| REF-03 | T | F | T | T | F |
| REF-04 | T | T | F | T | F |
| REF-05 | T | T | T | F | F |

Cặp độc lập lần lượt là REF-01/REF-02 cho A, REF-01/REF-03 cho B, REF-01/REF-04 cho C và REF-01/REF-05 cho D.

### Ánh xạ sang dữ liệu thực thi

| Test | Dữ liệu/tiền điều kiện | Thao tác | Kết quả mong đợi |
|---|---|---|---|
| REF-01 | User đăng nhập, có quyền; đơn đã giao và còn trong hạn | Gửi yêu cầu hoàn tiền | Cho phép tiếp tục quy trình hoàn tiền |
| REF-02 | User chưa xác thực; các điều kiện còn lại đạt | Gửi cùng yêu cầu | Từ chối xác thực; không tạo hoàn tiền |
| REF-03 | User xác thực nhưng không có quyền; đơn đã giao và còn trong hạn | Gửi yêu cầu | Từ chối quyền; không tạo hoàn tiền |
| REF-04 | User hợp lệ; đơn chưa giao; các điều kiện còn lại đạt | Gửi yêu cầu | Từ chối theo trạng thái đơn |
| REF-05 | User hợp lệ; đơn đã giao nhưng quá hạn | Gửi yêu cầu | Từ chối theo thời hạn |

Các test giữ những yếu tố khác ổn định để chứng minh từng điều kiện có ảnh hưởng riêng. Nếu nghiệp vụ thực tế cho phép ngoại lệ, ví dụ quản trị viên được hoàn tiền ngoài thời hạn, cần cập nhật biểu thức và mô hình test theo quy tắc đã phê duyệt.

### Kết quả mong đợi không chỉ là Boolean

Đối với test nghiệp vụ, ngoài kết quả quyết định, có thể cần xác minh:

- Mã phản hồi hoặc thông báo phù hợp.
- Trạng thái đơn và giao dịch không đổi khi bị từ chối.
- Không tạo giao dịch hoàn tiền ngoài ý muốn.
- Audit log ghi nhận tác nhân và lý do nếu quy tắc yêu cầu.
- Khi được phép, quy trình hoàn tiền chỉ được khởi tạo đúng một lần.

MC/DC chứng minh ảnh hưởng logic của điều kiện. Nó không tự bảo đảm toàn bộ tác động nghiệp vụ sau quyết định đúng; cần oracle và assertion bổ sung.

## 13. Số lượng test và cách giảm tổ hợp

Với một quyết định gồm N điều kiện, số tổ hợp đầy đủ có thể lên tới (2^N). MC/DC thường cho phép dùng ít test hơn bao phủ toàn bộ bảng chân trị.

Với các biểu thức AND hoặc OR đơn giản có N điều kiện độc lập, có thể tạo một baseline và N test thay đổi từng điều kiện, tổng cộng N+1 test. Đây là cấu trúc dễ áp dụng, nhưng không phải công thức đảm bảo tối thiểu cho mọi biểu thức phức tạp hoặc có ràng buộc.

Đối với biểu thức có AND/OR lồng nhau, phủ định, điều kiện lặp hoặc ràng buộc dữ liệu, số test cần thiết phụ thuộc cấu trúc Boolean và biến thể MC/DC. Có thể cần nhiều hơn N+1 test.

### Không tối ưu số test trước khi chứng minh cặp

Một tập test nhỏ chỉ có giá trị khi mỗi điều kiện có cặp độc lập hợp lệ. Đừng loại test chỉ vì nó trông giống một test khác; một test có thể là thành viên của nhiều cặp chứng minh khác nhau.

Quy trình tối ưu:

1. Tạo các cặp độc lập cho từng điều kiện.
2. Hợp nhất các test trùng nhau giữa các cặp.
3. Kiểm tra lại từng cặp sau khi tối ưu.
4. Đối chiếu báo cáo coverage của công cụ.
5. Bổ sung test cho ràng buộc, biên hoặc rủi ro chưa được MC/DC bao phủ.

## 14. Điều kiện không thể chứng minh ảnh hưởng độc lập

Có trường hợp một điều kiện không thể làm thay đổi quyết định trong miền dữ liệu được phép. Có thể do:

- Điều kiện bị điều kiện khác che trong mọi tổ hợp hợp lệ.
- Hai điều kiện phụ thuộc logic hoặc luôn có cùng giá trị.
- Ràng buộc dữ liệu loại bỏ mọi tổ hợp cần thiết.
- Điều kiện thừa do biểu thức sai hoặc logic đã bị rút gọn.
- Mô hình nghiệp vụ hoặc cách phân rã điều kiện chưa đúng.

Không nên ngay lập tức đánh dấu điều kiện đó là “không áp dụng”. Hãy kiểm tra:

1. Điều kiện có thực sự là một điều kiện độc lập trong yêu cầu không?
2. Biểu thức có thể được viết sai hoặc có điều kiện dư không?
3. Ràng buộc có nguồn xác nhận hay chỉ là giả định của test?
4. Có đường gọi, cấu hình hoặc trạng thái khác cho phép cặp độc lập không?
5. Tiêu chuẩn có cho phép masking MC/DC trong trường hợp này không?
6. Có cần sửa mã, sửa mô hình hoặc xin phê duyệt ngoại lệ không?

Nếu một điều kiện không thể độc lập ảnh hưởng vì nó bị che hoàn toàn bởi logic khác, có thể nó không cần tồn tại trong biểu thức. Nhưng quyết định xóa hoặc gộp điều kiện phải dựa trên yêu cầu và phân tích tác động, không phải chỉ để đạt coverage.

## 15. Kiểm tra biểu thức logic bằng công cụ

Các công cụ có thể giúp tạo bảng chân trị, tìm cặp MC/DC và đo coverage trên mã.

### Bảng chân trị

Với số điều kiện nhỏ, bảng chân trị giúp nhìn thấy tất cả tổ hợp và xác định cặp ứng viên. Với N điều kiện Boolean, bảng đầy đủ có (2^N) dòng. Khi N lớn, có thể dùng công cụ phân tích Boolean hoặc solver.

### Công cụ MC/DC coverage

Một số công cụ đo MC/DC bằng instrumentation trên mã thực thi. Chúng có thể cung cấp:

- Decision và condition chưa được bao phủ.
- Các test đã đóng góp vào từng cặp độc lập.
- Điều kiện bị short-circuit hoặc bị masking.
- Nhánh hoặc cặp không thể chứng minh theo cấu hình.
- Báo cáo chi tiết theo file, hàm và dòng.

Hãy xác nhận cách công cụ diễn giải MC/DC, nhất là khi có điều kiện lặp, short-circuit hoặc masking. Hai công cụ có thể dùng thuật ngữ tương tự nhưng cách ghi nhận cặp khác nhau.

### SAT/SMT và bộ giải Boolean

Solver có thể tìm giá trị cho hai test sao cho điều kiện đang xét đổi, quyết định đổi và các điều kiện khác thỏa ràng buộc của biến thể. Nếu không tìm được cặp, kết quả cần được diễn giải trong mô hình và ràng buộc đã nhập.

Solver không xác nhận yêu cầu nghiệp vụ đúng. Người thiết kế vẫn phải kiểm tra biểu thức, miền dữ liệu và ràng buộc có phản ánh sản phẩm thật hay không.

### Kiểm tra thủ công độc lập

Với quyết định quan trọng, nên để người khác rà soát:

- Danh sách điều kiện nguyên tử.
- Bảng chân trị hoặc biểu thức tương đương.
- Cặp test chứng minh từng điều kiện.
- Dữ liệu thực tế tương ứng.
- Kết quả từ công cụ coverage.

Việc rà soát độc lập giúp phát hiện trường hợp cặp test làm thay đổi nhiều điều kiện hoặc dữ liệu thực thi không đúng với giá trị Boolean dự kiến.

## 16. Truy vết từ yêu cầu đến cặp MC/DC

Mỗi quyết định nên có liên kết tới yêu cầu hoặc quy tắc nghiệp vụ. Mỗi điều kiện cần có định nghĩa và các cặp test chứng minh ảnh hưởng. Điều này giúp nhóm hiểu vì sao điều kiện tồn tại và test nào cần cập nhật khi quy tắc thay đổi.

Ví dụ cấu trúc truy vết:

| Mức | Định danh | Nội dung |
|---|---|---|
| Requirement | `REFUND-RULE-01` | Chỉ user hợp lệ có quyền mới được yêu cầu hoàn tiền trong thời hạn |
| Decision | `DEC-REFUND-01` | Biểu thức quyết định cho phép hoàn tiền |
| Condition | `COND-AUTH`, `COND-PERM`, `COND-DELIVERED`, `COND-WINDOW` | Các điều kiện thành phần |
| MC/DC pair | `PAIR-AUTH-01`, `PAIR-PERM-01`, ... | Cặp chứng minh ảnh hưởng từng điều kiện |
| Test case | `REF-01` đến `REF-05` | Dữ liệu và thao tác thực thi |
| Evidence | Coverage report, response, trạng thái | Bằng chứng kết quả |

### Mẫu ghi nhận cặp MC/DC

| Trường | Nội dung cần ghi |
|---|---|
| Decision ID | Mã quyết định và biểu thức Boolean |
| Condition ID | Điều kiện đang chứng minh |
| MC/DC variant | Unique-cause hoặc masking theo tiêu chí áp dụng |
| Test A / Test B | Hai test case tạo thành cặp |
| Giá trị điều kiện | Giá trị Boolean của mọi điều kiện trong từng test |
| Decision result | Kết quả quyết định ở hai test |
| Điều kiện cố định/bị che | Giải thích điều kiện còn lại được kiểm soát thế nào |
| Data mapping | Dữ liệu thực tế tạo ra giá trị Boolean |
| Constraint check | Xác nhận hai test hợp lệ trong miền xét |
| Evidence | Báo cáo coverage hoặc instrumentation |

### Mẫu test case MC/DC

| Trường | Nội dung |
|---|---|
| Test ID | Mã test case duy nhất |
| Requirement/Decision ID | Yêu cầu và quyết định được kiểm tra |
| Condition values | Giá trị Boolean của từng điều kiện |
| Preconditions | Trạng thái và dữ liệu nền |
| Input/action | Dữ liệu cụ thể và thao tác |
| Expected decision | `true` hoặc `false` |
| Expected behavior | Phản hồi, trạng thái và tác động nghiệp vụ |
| Pair mapping | Cặp MC/DC mà test tham gia |
| Evidence | Kết quả, log và báo cáo coverage |

## 17. Sai lầm thường gặp

- **Nhầm condition coverage với MC/DC.** Mỗi điều kiện nhận cả true/false chưa chứng minh ảnh hưởng độc lập.
- **Chỉ bao phủ hai kết quả quyết định.** Decision coverage không đủ để chứng minh từng điều kiện.
- **Thay đổi nhiều điều kiện trong một cặp unique-cause.** Không thể xác định điều kiện nào làm quyết định đổi.
- **Chọn điều kiện còn lại làm quyết định bị che.** Cặp không chứng minh được ảnh hưởng của điều kiện đang xét.
- **Không phân rã biểu thức đến điều kiện nguyên tử.** Có thể bỏ sót một điều kiện bên trong AND/OR.
- **Không nêu biến thể MC/DC.** Người rà soát không biết điều kiện khác được giữ cố định hay được masking.
- **Dùng dữ liệu không hợp lệ để tạo cặp.** Có thể đạt một cặp Boolean giả tạo nhưng không đại diện cho miền được hỗ trợ.
- **Bỏ qua ràng buộc giữa điều kiện.** Cặp logic có thể không thể tạo từ dữ liệu nghiệp vụ hợp lệ.
- **Nhầm các quyết định lồng nhau thành một decision duy nhất.** Coverage được tính trên cấu trúc mã có thể khác mô hình tổng hợp.
- **Không xem xét short-circuit.** Báo cáo công cụ có thể không ghi nhận điều kiện chưa được đánh giá như người thiết kế dự kiến.
- **Dùng chung logic của SUT trong oracle.** Cả hai có thể cùng chứa một lỗi.
- **Tối ưu số test quá sớm.** Có thể xóa mất test cần cho một cặp độc lập.
- **Cho rằng MC/DC chứng minh mọi đường đi.** MC/DC không tương đương path coverage hoặc kiểm tra mọi tổ hợp.
- **Không lưu cặp và bằng chứng.** Khó chứng minh từng điều kiện đã có ảnh hưởng độc lập.

## 18. Quy trình thiết kế test MC/DC

1. **Xác định yêu cầu và quyết định.** Chọn biểu thức Boolean điều khiển hành vi cần kiểm tra.
2. **Phân rã điều kiện nguyên tử.** Đặt ID, định nghĩa và nguồn dữ liệu cho từng điều kiện.
3. **Xác định cấu trúc quyết định.** Phân biệt các decision riêng, điều kiện lồng nhau và điều kiện lặp.
4. **Chọn biến thể MC/DC.** Xác định unique-cause hoặc masking theo tiêu chuẩn và công cụ của dự án.
5. **Lập bảng chân trị hoặc mô hình Boolean.** Tính kết quả quyết định cho các tổ hợp cần thiết.
6. **Tìm cặp độc lập cho từng điều kiện.** Điều kiện mục tiêu đổi, quyết định đổi và các điều kiện khác được kiểm soát theo tiêu chí.
7. **Kiểm tra ràng buộc.** Xác minh cặp có thể tạo từ miền dữ liệu, trạng thái và cấu hình được hỗ trợ.
8. **Ánh xạ sang test data.** Chuyển giá trị Boolean thành tài khoản, quyền, trạng thái, thời điểm hoặc payload cụ thể.
9. **Viết expected result.** Ghi kết quả quyết định, phản hồi và tác động nghiệp vụ.
10. **Thực thi và đo coverage.** Dùng instrumentation hoặc công cụ được dự án chấp nhận.
11. **Rà soát các cặp và khoảng trống.** Xác minh từng điều kiện có cặp và không có cặp giả tạo.
12. **Lưu truy vết.** Liên kết yêu cầu, decision, condition, cặp test, kết quả và báo cáo.

### Checklist trước khi chấp nhận MC/DC

- Quyết định và biểu thức Boolean được xác định rõ.
- Mọi điều kiện nguyên tử có ID và ý nghĩa nghiệp vụ.
- Biến thể MC/DC được nêu rõ.
- Mỗi điều kiện có ít nhất một cặp test hợp lệ.
- Điều kiện mục tiêu thay đổi giữa hai test.
- Kết quả quyết định thay đổi giữa hai test.
- Các điều kiện còn lại được giữ cố định hoặc được chứng minh bị masking theo tiêu chí.
- Cặp test tuân thủ miền đầu vào và ràng buộc đã xác nhận.
- Short-circuit và cách instrumentation của công cụ đã được xem xét.
- Expected result kiểm tra cả quyết định và tác động nghiệp vụ cần thiết.
- Báo cáo coverage hỗ trợ kết luận và được lưu cùng phiên bản mã/cấu hình.
- Mọi cặp không khả thi hoặc ngoại lệ đều có bằng chứng và phê duyệt.

MC/DC không chỉ yêu cầu mỗi điều kiện xuất hiện ở cả hai giá trị. Nó yêu cầu bằng chứng cho thấy từng điều kiện có thể làm thay đổi quyết định một cách độc lập. Khi quyết định được phân rã đúng, cặp test được chọn theo tiêu chí nhất quán và dữ liệu thực thi phản ánh miền hợp lệ, nhóm có thể chứng minh rõ ảnh hưởng của từng điều kiện, kiểm soát độ bao phủ logic và truy vết kết quả về quy tắc nghiệp vụ.
