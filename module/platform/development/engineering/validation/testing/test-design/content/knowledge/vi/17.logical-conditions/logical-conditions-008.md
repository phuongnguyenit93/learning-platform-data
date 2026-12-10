# Thiết kế test cho biểu thức lồng nhau và điều kiện phủ định

Trong **VALIDATION_TESTING_TEST_DESIGN**, quyết định nghiệp vụ thường được viết bằng các điều kiện Boolean kết hợp nhiều tầng. Một hành động có thể chỉ được phép khi tài khoản đang hoạt động, người dùng có quyền phù hợp, tài liệu thuộc đúng phạm vi và không có trạng thái chặn. Khi biểu thức có nhiều AND, OR và NOT lồng nhau, chỉ đọc câu chữ hoặc kiểm tra vài trường hợp đúng/sai có thể không đủ để phát hiện lỗi đặt ngoặc, phủ định sai nhóm hoặc bỏ sót một điều kiện.

Thiết kế test cho biểu thức lồng nhau cần làm rõ cấu trúc logic trước khi chọn dữ liệu. Người thiết kế tách điều kiện nguyên tử, nhóm chúng bằng ngoặc, xác định phạm vi của từng phủ định, lập bảng chân trị trung gian và chọn các tổ hợp có thể chứng minh từng điều kiện ảnh hưởng tới quyết định. Cách làm này đặc biệt quan trọng với quy tắc phân quyền, phê duyệt, điều kiện thanh toán, giới hạn nghiệp vụ và các quyết định có nhánh từ chối.

Sau bài học, người học có thể:

- Phân tích biểu thức có nhiều tầng AND, OR và NOT.
- Xác định phạm vi chính xác của một điều kiện phủ định.
- Dùng ngoặc và bảng chân trị trung gian để tránh hiểu sai biểu thức.
- Áp dụng luật De Morgan và phép biến đổi Boolean để kiểm tra tính tương đương.
- Chuyển câu chữ nghiệp vụ thành biểu thức lồng nhau có thể review.
- Thiết kế test cho từng điều kiện, nhóm điều kiện và quyết định cuối.
- Chọn condition/decision coverage hoặc MC/DC phù hợp với rủi ro.
- Xử lý các giá trị thiếu, null hoặc chưa xác định theo hợp đồng.

## 1. Vì sao biểu thức lồng nhau cần được kiểm thử riêng?

Một biểu thức đơn giản như A AND B có hai điều kiện. Khi thêm nhóm lồng nhau, chẳng hạn A AND (B OR (C AND NOT D)), người đọc phải theo dõi nhiều cấp:

- A phải đúng.
- Nhóm trong cùng C AND NOT D phải đúng để nhánh đó được chấp nhận.
- Nhóm B OR (...) chỉ cần một nhánh đúng.
- Toàn bộ kết quả vẫn phải thỏa A.

Lỗi thường gặp không nằm ở một phép so sánh riêng lẻ mà ở cách kết hợp:

- Thiếu ngoặc khiến toán tử được nhóm sai.
- NOT chỉ phủ định một điều kiện trong khi yêu cầu muốn phủ định cả nhóm.
- OR bị dùng thay AND hoặc ngược lại.
- Điều kiện bị lặp, bỏ sót hoặc áp dụng sai phạm vi.
- Giá trị null bị coi như false dù hợp đồng quy định xử lý riêng.

### Điều kiện nguyên tử, nhóm và quyết định

Hãy phân biệt ba cấp:

| Cấp | Ý nghĩa | Ví dụ |
|---|---|---|
| Điều kiện nguyên tử | Phép kiểm tra nhỏ nhất có kết quả logic | accountActive |
| Nhóm điều kiện | Một biểu thức con được gom bằng ngoặc | isOwner OR hasDelegatedPermission |
| Quyết định | Kết quả Boolean cuối cùng điều khiển hành động | CAN_VIEW_INVOICE |

Khi review test, cần biết test đang kiểm tra điều kiện nào, nhóm nào và kết quả cuối nào. Nếu chỉ ghi “quyền hợp lệ”, không thể biết nhánh OR hoặc điều kiện phủ định nào đã được kiểm tra.

## 2. Đọc cấu trúc biểu thức lồng nhau

Xét biểu thức:

~~~text
Z = A AND (B OR (C AND NOT D))
~~~

Biểu thức có ba tầng:

1. Tầng trong cùng: C AND NOT D.
2. Tầng giữa: B OR kết quả của tầng trong.
3. Tầng ngoài: A AND kết quả tầng giữa.

Không được đánh giá tầng ngoài trước khi hiểu rõ các nhóm bên trong.

### Vẽ cây biểu thức

Có thể phân rã biểu thức thành cây:

~~~text
                 AND
                /   \
               A     OR
                    /  \
                   B    AND
                       /   \
                      C    NOT
                             |
                             D
~~~

Cây cho thấy NOT chỉ áp dụng cho D, không áp dụng cho C AND D hoặc toàn bộ nhóm OR.

### Tính kết quả theo từng tầng

Tạo các cột trung gian:

~~~text
N = NOT D
G = C AND N
H = B OR G
Z = A AND H
~~~

Ví dụ A = Đúng, B = Sai, C = Đúng, D = Sai:

- N = NOT Sai = Đúng.
- G = Đúng AND Đúng = Đúng.
- H = Sai OR Đúng = Đúng.
- Z = Đúng AND Đúng = Đúng.

Việc ghi kết quả trung gian giúp xác định tầng gây sai nếu kết quả thực tế khác expected.

### Ngoặc là một phần của đặc tả

Hai biểu thức sau không tương đương:

~~~text
A AND (B OR C)
(A AND B) OR C
~~~

Với A = Sai, B = Sai, C = Đúng:

- A AND (B OR C) = Sai.
- (A AND B) OR C = Đúng.

Nếu người viết test bỏ qua ngoặc, test có thể kiểm tra một quy tắc khác với yêu cầu. Vì vậy, giữ nguyên cấu trúc nhóm trong tài liệu nguồn hoặc viết lại bằng ngoặc tường minh trước khi triển khai test.

## 3. Phủ định đơn và phủ định nhóm

NOT có thể áp dụng cho một điều kiện nguyên tử hoặc một biểu thức con. Phạm vi của NOT phải được xác định chính xác.

### Phủ định một điều kiện

~~~text
NOT accountLocked
~~~

Nghĩa là tài khoản không bị khóa. Đây là phủ định của một điều kiện duy nhất.

### Phủ định cả nhóm

~~~text
NOT (accountLocked OR userSuspended)
~~~

Nghĩa là đồng thời không bị khóa và không bị đình chỉ. Nếu chỉ viết:

~~~text
NOT accountLocked OR userSuspended
~~~

thì biểu thức có nghĩa “không bị khóa hoặc bị đình chỉ”, hoàn toàn khác với ý định ban đầu.

### Phân biệt “không A hoặc B” với “không (A hoặc B)”

| Biểu thức | Diễn giải |
|---|---|
| NOT A OR B | A sai hoặc B đúng |
| NOT (A OR B) | A sai và B sai |
| NOT A AND B | A sai và B đúng |
| NOT (A AND B) | Ít nhất một trong A hoặc B sai |

Trong yêu cầu nghiệp vụ, các cụm “không A hoặc B”, “không có A và B” hoặc “không được A hay B” có thể gây mơ hồ. Hãy chuyển thành biểu thức có ngoặc và xác nhận với chủ sở hữu yêu cầu trước khi tạo expected.

### Phủ định phép so sánh

Phủ định một phép so sánh có thể được chuyển thành phép so sánh đối ngược:

| Điều kiện | Phủ định tương đương |
|---|---|
| x > 10 | x <= 10 |
| x >= 10 | x < 10 |
| x < 10 | x >= 10 |
| x <= 10 | x > 10 |
| status = ACTIVE | status != ACTIVE, nếu miền giá trị đã xác định |
| value IN {A, B} | value NOT IN {A, B}, nếu giá trị null được xử lý riêng |

Với số và ngày, phải giữ chính xác dấu bằng tại biên. Ví dụ NOT(x >= 10) là x < 10, không phải x <= 10.

Không áp dụng phép biến đổi trên dữ liệu null mà không xét ngữ nghĩa của ngôn ngữ hoặc hệ quản trị. Trong SQL, so sánh với NULL có thể cho UNKNOWN thay vì TRUE/FALSE.

## 4. Dùng luật De Morgan để kiểm tra phủ định

Luật De Morgan giúp biến đổi phủ định của một nhóm điều kiện:

~~~text
NOT (A AND B) = NOT A OR NOT B
NOT (A OR B) = NOT A AND NOT B
~~~

Với ba điều kiện:

~~~text
NOT (A AND B AND C)
    = NOT A OR NOT B OR NOT C

NOT (A OR B OR C)
    = NOT A AND NOT B AND NOT C
~~~

### Ví dụ: phủ định nhóm quyền

Yêu cầu:

“Từ chối nếu người dùng vừa không phải chủ sở hữu vừa không có quyền được ủy quyền.”

Điều kiện cho phép:

~~~text
CAN_ACCESS = isOwner OR hasDelegatedPermission
~~~

Điều kiện từ chối tương đương:

~~~text
DENY = NOT (isOwner OR hasDelegatedPermission)
     = NOT isOwner AND NOT hasDelegatedPermission
~~~

Nếu dùng sai thành:

~~~text
NOT isOwner OR NOT hasDelegatedPermission
~~~

thì người dùng chỉ cần thiếu một trong hai quyền là bị từ chối, kể cả khi họ có quyền còn lại. Đây là lỗi logic thường gặp khi phủ định biểu thức OR.

### Kiểm tra tương đương bằng bảng chân trị

| A | B | NOT(A OR B) | NOT A AND NOT B |
|---|---|---|---|
| Sai | Sai | Đúng | Đúng |
| Sai | Đúng | Sai | Sai |
| Đúng | Sai | Sai | Sai |
| Đúng | Đúng | Sai | Sai |

Hai cột cuối giống nhau ở mọi tổ hợp, chứng minh hai biểu thức tương đương trong logic Boolean hai giá trị.

### Dùng biến đổi để review implementation

Nếu yêu cầu viết NOT(A OR B) nhưng code triển khai NOT A OR NOT B, bảng chân trị cho thấy implementation không tương đương. Test nên chọn tổ hợp A = Đúng, B = Sai hoặc A = Sai, B = Đúng để làm lộ sai khác.

Không cần tạo test cho mọi phép biến đổi đại số nếu không có rủi ro. Tập trung vào biểu thức có tác động tới quyền, tiền, trạng thái hoặc hành động không thể đảo ngược.

## 5. Chuyển câu chữ nghiệp vụ thành biểu thức lồng nhau

Xét yêu cầu:

“Người dùng được xem hóa đơn nếu tài khoản đang hoạt động, tài khoản không bị khóa, và người dùng là chủ đơn hoặc có quyền kế toán đối với đúng pháp nhân của hóa đơn.”

### Tách điều kiện nguyên tử

| ID | Điều kiện | Cách xác định |
|---|---|---|
| C1 | Tài khoản đang hoạt động | accountStatus = ACTIVE |
| C2 | Tài khoản bị khóa | accountLocked = true |
| C3 | Người dùng là chủ đơn | userId = order.ownerId |
| C4 | Có quyền kế toán | hasBillingPermission = true |
| C5 | Hóa đơn thuộc pháp nhân được cấp quyền | invoice.legalEntityId = user.authorizedLegalEntityId |

### Viết biểu thức

~~~text
CAN_VIEW_INVOICE =
    C1
    AND NOT C2
    AND (C3 OR (C4 AND C5))
~~~

Diễn giải:

- Tài khoản phải đang hoạt động.
- Tài khoản không bị khóa.
- Người dùng có thể xem nếu là chủ đơn; nếu không phải chủ đơn thì phải có quyền kế toán và hóa đơn thuộc pháp nhân được cấp quyền.

Ngoặc làm rõ quyền kế toán phải đi cùng điều kiện pháp nhân. Không thể bỏ C5 chỉ vì C4 đúng.

### Kiểm tra các nhánh

- Chủ đơn, tài khoản hoạt động và không bị khóa: cho phép.
- Không phải chủ đơn, có quyền kế toán và đúng pháp nhân: cho phép.
- Không phải chủ đơn, có quyền kế toán nhưng sai pháp nhân: từ chối.
- Không phải chủ đơn và không có quyền kế toán: từ chối.
- Tài khoản không hoạt động: từ chối bất kể quyền.
- Tài khoản bị khóa: từ chối bất kể quyền.

Các nhánh này giúp tạo bộ test ban đầu trước khi áp dụng mức bao phủ chi tiết hơn.

## 6. Bảng chân trị theo từng tầng

Với biểu thức lồng nhau, bảng chân trị nên có các cột trung gian cho nhóm con. Điều này giúp tránh tính nhầm và hỗ trợ giải thích expected result.

Xét:

~~~text
Z = A AND (B OR (C AND NOT D))
~~~

Đặt:

~~~text
N = NOT D
G = C AND N
H = B OR G
Z = A AND H
~~~

Bảng đầy đủ:

| A | B | C | D | N = NOT D | G = C AND N | H = B OR G | Z |
|---|---|---|---|---|---|---|---|
| Sai | Sai | Sai | Sai | Đúng | Sai | Sai | Sai |
| Sai | Sai | Sai | Đúng | Sai | Sai | Sai | Sai |
| Sai | Sai | Đúng | Sai | Đúng | Đúng | Đúng | Sai |
| Sai | Sai | Đúng | Đúng | Sai | Sai | Sai | Sai |
| Sai | Đúng | Sai | Sai | Đúng | Sai | Đúng | Sai |
| Sai | Đúng | Sai | Đúng | Sai | Sai | Đúng | Sai |
| Sai | Đúng | Đúng | Sai | Đúng | Đúng | Đúng | Sai |
| Sai | Đúng | Đúng | Đúng | Sai | Sai | Đúng | Sai |
| Đúng | Sai | Sai | Sai | Đúng | Sai | Sai | Sai |
| Đúng | Sai | Sai | Đúng | Sai | Sai | Sai | Sai |
| Đúng | Sai | Đúng | Sai | Đúng | Đúng | Đúng | Đúng |
| Đúng | Sai | Đúng | Đúng | Sai | Sai | Sai | Sai |
| Đúng | Đúng | Sai | Sai | Đúng | Sai | Đúng | Đúng |
| Đúng | Đúng | Sai | Đúng | Sai | Sai | Đúng | Đúng |
| Đúng | Đúng | Đúng | Sai | Đúng | Đúng | Đúng | Đúng |
| Đúng | Đúng | Đúng | Đúng | Sai | Sai | Đúng | Đúng |

Có bốn điều kiện Boolean nên bảng có \(2^4 = 16\) tổ hợp. Quyết định Z chỉ đúng khi A đúng và ít nhất một trong hai nhánh B hoặc (C AND NOT D) đúng.

### Cách dùng bảng khi review

1. Kiểm tra cột NOT D: giá trị phải đảo D.
2. Kiểm tra cột G: chỉ đúng khi C đúng và D sai.
3. Kiểm tra cột H: đúng nếu B đúng hoặc G đúng.
4. Kiểm tra Z: chỉ đúng nếu A và H đều đúng.

Nếu một cột trung gian sai, có thể xác định chính xác tầng biểu thức cần xem lại. Không chỉ so sánh kết quả cuối cùng vì hai lỗi trung gian đôi khi có thể bù trừ nhau trong một số tổ hợp.

## 7. Chọn test cho biểu thức lồng nhau

Không phải lúc nào cũng cần chạy toàn bộ bảng chân trị. Mức bao phủ phụ thuộc độ phức tạp và hậu quả nếu logic sai.

### Bao phủ điều kiện

Mỗi điều kiện nguyên tử cần nhận cả Đúng và Sai ít nhất một lần. Mức này giúp phát hiện điều kiện bị cố định hoặc không được kiểm tra.

### Bao phủ quyết định

Quyết định cuối cần có ít nhất một kết quả Đúng và một kết quả Sai. Mức này xác minh cả nhánh cho phép và từ chối.

### Bao phủ điều kiện/quyết định

Kết hợp hai yêu cầu: mỗi điều kiện nhận cả hai giá trị và quyết định cuối cũng nhận cả Đúng lẫn Sai. Tuy nhiên, mức này chưa nhất thiết chứng minh mỗi điều kiện độc lập làm thay đổi quyết định.

### MC/DC cho biểu thức lồng nhau

Modified Condition/Decision Coverage (MC/DC) yêu cầu chứng minh từng điều kiện nguyên tử có thể độc lập làm thay đổi quyết định, trong khi các điều kiện khác được giữ cố định phù hợp.

Xét biểu thức:

~~~text
Z = A AND NOT E AND (B OR (C AND D))
~~~

Trong đó:

- A: tài khoản đang hoạt động.
- E: tài khoản bị khóa.
- B: người dùng là chủ hóa đơn.
- C: người dùng có quyền kế toán.
- D: hóa đơn thuộc pháp nhân được cấp quyền.

Bộ test sau chứng minh ảnh hưởng độc lập của năm điều kiện:

| Test | A | E | B | C | D | Z |
|---|---|---|---|---|---|---|
| T1 | Đúng | Sai | Đúng | Sai | Sai | Đúng |
| T2 | Sai | Sai | Đúng | Sai | Sai | Sai |
| T3 | Đúng | Đúng | Đúng | Sai | Sai | Sai |
| T4 | Đúng | Sai | Sai | Sai | Sai | Sai |
| T5 | Đúng | Sai | Sai | Sai | Đúng | Sai |
| T6 | Đúng | Sai | Sai | Đúng | Đúng | Đúng |
| T7 | Đúng | Sai | Sai | Đúng | Sai | Sai |

Các cặp chứng minh:

- A: T1/T2; chỉ A thay đổi và Z thay đổi.
- E: T1/T3; chỉ E thay đổi và Z thay đổi.
- B: T1/T4; chỉ B thay đổi và Z thay đổi.
- C: T5/T6; chỉ C thay đổi và Z thay đổi.
- D: T6/T7; chỉ D thay đổi và Z thay đổi.

Bảy test này cũng làm Z có cả Đúng và Sai, đồng thời từng điều kiện nhận cả hai giá trị. Các cặp được chọn để cô lập ảnh hưởng của mỗi điều kiện trong biểu thức cụ thể; với biểu thức khác, số test và cặp chứng minh có thể khác.

### Khi nào cần bảng chân trị đầy đủ?

Dùng bảng đầy đủ khi số điều kiện ít, logic có rủi ro cao hoặc cần review độc lập toàn bộ tổ hợp. Với nhiều điều kiện, có thể dùng MC/DC, bảng quyết định hoặc phân tích rủi ro để chọn test. Không giảm tổ hợp chỉ dựa trên số lượng nếu một nhánh có hậu quả nghiêm trọng.

## 8. Thiết kế test cho phủ định và điều kiện biên

Điều kiện phủ định thường chứa phép so sánh hoặc trạng thái. Test phải kiểm tra cả giá trị làm điều kiện đúng và giá trị làm điều kiện sai, đặc biệt tại biên.

### Ví dụ phủ định giới hạn

Quy tắc:

~~~text
ALLOW = accountActive AND NOT (failedAttempts >= 5)
~~~

Phủ định tương đương:

~~~text
ALLOW = accountActive AND failedAttempts < 5
~~~

Nếu accountActive đúng:

| failedAttempts | failedAttempts >= 5 | NOT(...) | Expected |
|---:|---|---|---|
| 4 | Sai | Đúng | Cho phép |
| 5 | Đúng | Sai | Từ chối |
| 6 | Đúng | Sai | Từ chối |

Đúng tại biên 5 phải bị từ chối. Viết nhầm thành failedAttempts <= 5 sẽ làm sai kết quả tại 5.

### Phủ định một nhóm trạng thái

Giả sử một tài khoản không được phép giao dịch nếu đang bị khóa hoặc đang bị đình chỉ:

~~~text
CAN_TRADE = accountActive AND NOT (locked OR suspended)
~~~

Tương đương:

~~~text
CAN_TRADE = accountActive AND NOT locked AND NOT suspended
~~~

Các trường hợp cần có:

- Không khóa, không đình chỉ: nhánh trạng thái cho phép.
- Khóa, không đình chỉ: từ chối.
- Không khóa, đình chỉ: từ chối.
- Vừa khóa vừa đình chỉ: từ chối.

Test trường hợp cả hai cùng đúng giúp xác minh hệ thống không vô tình dùng XOR hoặc chỉ kiểm tra một cờ.

### Giá trị không thuộc miền và null

Nếu điều kiện là status NOT IN {LOCKED, SUSPENDED}, cần xác định cách xử lý khi status null hoặc không có. Không tự coi null là một trạng thái không thuộc danh sách nên được phép giao dịch. Với quyền và trạng thái nhạy cảm, yêu cầu thường cần quy định rõ hành vi khi không thể xác minh.

## 9. Kiểm tra biểu thức tương đương và tối giản

Một biểu thức có thể được viết theo nhiều cách tương đương. Việc biến đổi có ích khi review, nhưng chỉ được dùng nếu bảo toàn ý nghĩa trong miền dữ liệu và ngữ nghĩa Boolean đã xác định.

### Một số luật thường dùng

| Luật | Dạng tương đương |
|---|---|
| Đồng nhất | A AND TRUE = A; A OR FALSE = A |
| Thống trị | A AND FALSE = FALSE; A OR TRUE = TRUE |
| Lũy đẳng | A AND A = A; A OR A = A |
| Phủ định kép | NOT(NOT A) = A |
| Giao hoán | A AND B = B AND A; A OR B = B OR A |
| Kết hợp | (A AND B) AND C = A AND (B AND C) |
| Phân phối | A AND (B OR C) = (A AND B) OR (A AND C) |
| De Morgan | NOT(A AND B) = NOT A OR NOT B |

### Không tối giản nếu làm mất khả năng đọc hoặc truy vết

Một biểu thức ngắn hơn chưa chắc dễ review hơn. Ví dụ:

~~~text
NOT (locked OR suspended)
~~~

và:

~~~text
NOT locked AND NOT suspended
~~~

có thể tương đương trong logic Boolean hai giá trị. Dạng đầu thể hiện trực tiếp chính sách “không ở bất kỳ trạng thái chặn nào”; dạng sau có thể thuận tiện khi cần kiểm tra từng điều kiện. Có thể giữ cả biểu thức nguồn và biểu thức triển khai đã chuẩn hóa trong tài liệu kỹ thuật.

### Cẩn thận với null và giá trị chưa xác định

Một số môi trường dùng logic ba giá trị hoặc quy tắc null đặc biệt. Các luật Boolean không phải lúc nào cũng áp dụng nguyên trạng cho dữ liệu null, UNKNOWN hoặc giá trị lỗi. Trước khi tối giản:

- Xác định miền giá trị của từng điều kiện.
- Xác định cách null và missing được chuyển thành điều kiện.
- Kiểm tra phép biến đổi trong đúng ngữ nghĩa của hệ thống.
- Bổ sung test cho giá trị chưa xác định nếu có thể xuất hiện.

Không dùng phép tối giản đại số để che đi trường hợp dữ liệu chưa được xác minh.

## 10. Điều kiện ngắn mạch và tác động phụ

Một số ngôn ngữ đánh giá biểu thức theo kiểu ngắn mạch:

- A AND B có thể không đánh giá B nếu A đã sai.
- A OR B có thể không đánh giá B nếu A đã đúng.

Với biểu thức:

~~~text
accountExists AND account.hasPermission
~~~

nếu accountExists sai, phần truy cập account.hasPermission có thể không được thực hiện. Điều này có thể tránh lỗi truy cập dữ liệu không tồn tại.

### Khi nào cần kiểm tra thứ tự đánh giá?

- Điều kiện phía sau có thể gây lỗi nếu điều kiện trước chưa đúng.
- Điều kiện có gọi dịch vụ hoặc truy vấn dữ liệu.
- Thứ tự kiểm tra là một phần của hợp đồng hoặc yêu cầu hiệu năng.
- Hệ thống phải trả một lý do từ chối theo thứ tự ưu tiên.

### Tách quyết định khỏi tác động phụ

Không nên để một điều kiện Boolean tự thực hiện hành động nghiệp vụ như thu tiền, ghi dữ liệu hoặc gửi thông báo. Điều kiện nên xác định đúng/sai; hành động được thực hiện rõ ràng sau khi quyết định được đánh giá.

Nếu thứ tự đánh giá là chi tiết triển khai và không ảnh hưởng hợp đồng, không cần buộc test nghiệp vụ phải phụ thuộc vào thứ tự nội bộ. Hãy kiểm tra kết quả và tác động quan sát được.

## 11. Mẫu test case cho biểu thức lồng nhau

~~~text
Test ID:
Tên:
Decision ID:
Mục tiêu:
Requirement ID / Rule ID / Risk ID:

Biểu thức nguồn:

Điều kiện nguyên tử:
- C1:
- C2:
- C3:
- C4:

Nhóm biểu thức:
- G1:
- G2:

Tiền điều kiện:
Dữ liệu đầu vào:
Thao tác:
1.
2.

Giá trị từng điều kiện:
- C1:
- C2:
- C3:
- C4:

Kết quả trung gian:
- G1:
- G2:

Expected result:
- Quyết định cuối:
- Hành động hệ thống:
- Trạng thái/dữ liệu:
- Tác động không được xảy ra:

Mức bao phủ:
- Condition / Decision / Condition-Decision / MC/DC

Bằng chứng:
~~~

### Ma trận truy vết cho biểu thức

| Decision ID | Condition ID | Nhóm | Test ID | Mục tiêu bao phủ |
|---|---|---|---|---|
| DEC-INVOICE-01 | C1: accountActive | Điều kiện ngoài | T1, T2 | C1 độc lập làm thay đổi quyết định |
| DEC-INVOICE-01 | C2: accountLocked | Phủ định ngoài | T1, T3 | Phủ định khóa được kiểm tra |
| DEC-INVOICE-01 | C3: isOwner | Nhánh OR | T1, T4 | Nhánh chủ sở hữu |
| DEC-INVOICE-01 | C4: billingPermission | Nhánh AND lồng | T5, T6 | Quyền kế toán |
| DEC-INVOICE-01 | C5: legalEntityMatch | Nhánh AND lồng | T6, T7 | Phạm vi pháp nhân |

Tên test trong ma trận cần khớp với bộ test thực tế của quyết định đang kiểm tra. Khi thay đổi biểu thức, rà soát lại mọi cặp MC/DC và các test đang bao phủ nhóm điều kiện.

## 12. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách cải thiện |
|---|---|---|
| Bỏ ngoặc trong biểu thức nhiều tầng | Nhóm điều kiện bị hiểu sai | Viết ngoặc tường minh và cây biểu thức |
| NOT áp dụng sai phạm vi | Điều kiện cho phép/từ chối bị đảo | Xác định rõ NOT đơn hay NOT cả nhóm |
| Dùng De Morgan sai | AND/OR bị đổi không đúng | Lập bảng chân trị cho biểu thức gốc và biểu thức đổi |
| Phủ định dấu so sánh sai | Lỗi ngay tại giá trị biên | Dùng bảng đối chiếu toán tử và test sát biên |
| Chỉ kiểm tra kết quả cuối | Không biết nhóm con nào sai | Ghi các cột trung gian khi review |
| Coi OR là XOR | Từ chối trường hợp cả hai điều kiện đúng | Xác nhận OR bao hàm hay loại trừ |
| Coi null là false | Có thể cho phép hoặc từ chối sai | Mô hình hóa UNKNOWN riêng theo hợp đồng |
| Chỉ kiểm tra condition coverage | Chưa chứng minh điều kiện độc lập ảnh hưởng quyết định | Bổ sung decision coverage hoặc MC/DC theo rủi ro |
| Tuyên bố MC/DC khi không có cặp độc lập | Mức bao phủ bị báo cáo sai | Liệt kê cặp test chứng minh từng điều kiện |
| Tối giản biểu thức mà không xét null | Biểu thức triển khai khác ngữ nghĩa nguồn | Kiểm tra miền giá trị và ngữ nghĩa trước biến đổi |
| Để điều kiện chứa tác động phụ | Kết quả phụ thuộc thứ tự đánh giá | Tách predicate và action |

## 13. Quy trình thiết kế test cho biểu thức lồng nhau và phủ định

1. **Chốt câu chữ nghiệp vụ:** làm rõ “và”, “hoặc”, “không”, “chỉ khi”, “ít nhất một” và “chính xác một”.
2. **Tách điều kiện nguyên tử:** đặt ID và xác định nguồn dữ liệu cho từng điều kiện.
3. **Viết biểu thức có ngoặc:** thể hiện rõ phạm vi từng AND, OR và NOT.
4. **Vẽ cây biểu thức:** dùng khi có nhiều tầng lồng nhau hoặc nhiều phủ định.
5. **Tính cột trung gian:** đánh giá từng nhóm theo thứ tự từ trong ra ngoài.
6. **Lập bảng chân trị:** dùng đầy đủ khi số điều kiện nhỏ hoặc rủi ro cao.
7. **Biến đổi và review:** áp dụng De Morgan hoặc luật Boolean để kiểm tra tương đương, không thay đổi ý nghĩa.
8. **Chọn mức bao phủ:** condition, decision, condition/decision hoặc MC/DC theo rủi ro.
9. **Bổ sung biên và dữ liệu chưa xác định:** kiểm tra ngưỡng, missing, null và trạng thái không tải được.
10. **Viết expected và truy vết:** ghi kết quả từng điều kiện, nhóm, quyết định và hành động.

## 14. Checklist trước khi hoàn tất

- [ ] Quyết định cuối và hành động được kiểm tra đã rõ.
- [ ] Mỗi điều kiện nguyên tử có ID, định nghĩa và nguồn dữ liệu.
- [ ] Biểu thức được viết với ngoặc tường minh.
- [ ] Phạm vi của từng NOT được xác định chính xác.
- [ ] AND, OR, XOR và implication được dùng đúng ý nghĩa nghiệp vụ.
- [ ] Các nhóm con có thể được tính và kiểm tra độc lập.
- [ ] Luật De Morgan được áp dụng đúng nếu có biến đổi phủ định.
- [ ] Các phép so sánh phủ định giữ đúng dấu bằng tại biên.
- [ ] Bảng chân trị hoặc các cột trung gian đã được review.
- [ ] Mỗi điều kiện được kiểm tra cả Đúng và Sai theo mức bao phủ đã chọn.
- [ ] Quyết định cuối có cả kết quả Đúng và Sai.
- [ ] MC/DC có cặp test chứng minh ảnh hưởng độc lập cho từng điều kiện.
- [ ] Giá trị biên của điều kiện số/ngày được kiểm tra.
- [ ] Missing, null và UNKNOWN được xử lý theo hợp đồng.
- [ ] Expected result bao gồm hành động và tác động dữ liệu liên quan.
- [ ] Test liên kết với Decision ID, Condition ID, Requirement ID và Risk ID.

## Kết luận

Biểu thức lồng nhau cần được phân tích theo từng tầng để xác định chính xác phạm vi của AND, OR và NOT. Ngoặc, cây biểu thức, bảng chân trị trung gian và luật De Morgan giúp làm rõ ý nghĩa cũng như phát hiện lỗi phủ định hoặc nhóm điều kiện. Khi chọn test theo condition/decision coverage hoặc MC/DC, kết hợp giá trị biên và xử lý dữ liệu chưa xác định, nhóm có thể chứng minh từng điều kiện ảnh hưởng đúng tới quyết định cuối và duy trì khả năng truy vết về yêu cầu.
