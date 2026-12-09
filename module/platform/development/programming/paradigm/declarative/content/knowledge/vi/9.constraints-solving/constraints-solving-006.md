# Lan truyền ràng buộc để thu hẹp miền tìm kiếm

Trong bài toán thỏa mãn ràng buộc (Constraint Satisfaction Problem — CSP), người viết mô tả các biến, miền giá trị có thể nhận và những điều kiện mà một nghiệm phải thỏa mãn. Bộ giải (solver) tìm cách gán giá trị cho các biến sao cho tất cả ràng buộc đều đúng.

Nếu thử mọi tổ hợp giá trị ngay từ đầu, không gian tìm kiếm có thể tăng rất nhanh. **Lan truyền ràng buộc (constraint propagation)** giúp giảm không gian đó bằng cách loại khỏi miền những giá trị không còn khả năng tham gia vào một nghiệm hợp lệ. Khi một miền thay đổi, các ràng buộc liên quan được đánh giá lại để tiếp tục thu hẹp những miền khác.

Lan truyền không nhất thiết tự tìm ra nghiệm hoàn chỉnh. Nó thường làm việc cùng tìm kiếm có quay lui: solver lan truyền trước, chọn một quyết định khi vẫn còn nhiều khả năng, rồi lan truyền tiếp trên miền đã bị thu hẹp. Cách kết hợp này thể hiện rõ tinh thần khai báo: người viết mô tả điều kiện đúng, còn solver tổ chức việc suy luận, chọn nhánh và loại bỏ các khả năng không phù hợp.

## 1. Mô hình CSP gồm biến, miền và ràng buộc

Một CSP cơ bản có ba thành phần:

- **Biến (variables):** những đại lượng cần xác định.
- **Miền (domains):** tập giá trị mà mỗi biến có thể nhận.
- **Ràng buộc (constraints):** các quan hệ xác định tổ hợp giá trị nào được chấp nhận.

Ví dụ, cần xếp ba công việc A, B và C vào ba khung giờ khác nhau:

~~~text
Variables:
    A, B, C

Domains:
    D(A) = {1, 2, 3}
    D(B) = {1, 2, 3}
    D(C) = {1, 2, 3}

Constraints:
    A != B
    B != C
    A != C
~~~

Một nghiệm là một phép gán đầy đủ, chẳng hạn A = 1, B = 2, C = 3, thỏa cả ba điều kiện. Phép gán A = 1, B = 1, C = 3 không phải nghiệm vì vi phạm A khác B.

Với CSP tổng quát, mỗi ràng buộc có thể liên quan đến một hoặc nhiều biến. Ràng buộc A nhỏ hơn B liên quan đến hai biến; ràng buộc allDifferent(A, B, C) liên quan đến cả ba biến và yêu cầu mọi giá trị được gán đều khác nhau.

### 1.1. Miền là tập ứng viên, không phải trạng thái đã được chốt

Khi solver có:

~~~text
D(A) = {1, 2, 3}
~~~

điều đó có nghĩa A vẫn có ba giá trị ứng viên. Nó chưa có nghĩa A đã nhận giá trị 1, 2 hay 3. Khi lan truyền loại 3, miền trở thành {1, 2}; solver vẫn chưa cần quyết định A bằng bao nhiêu.

Cần phân biệt:

- **Miền ban đầu:** giá trị được phép xét theo mô hình và dữ liệu đầu vào.
- **Miền hiện tại:** các giá trị còn lại sau những bước lan truyền và quyết định của solver.
- **Phép gán:** quyết định một biến nhận một giá trị cụ thể.
- **Nghiệm:** phép gán đầy đủ thỏa mọi ràng buộc.

Miền rỗng cho biết không còn giá trị nào cho biến đó trong nhánh đang xét. Solver có thể kết luận nhánh này mâu thuẫn và quay lui.

### 1.2. Ràng buộc xác định những tổ hợp có hỗ trợ

Với ràng buộc A nhỏ hơn B, một giá trị của A chỉ còn hữu ích nếu có ít nhất một giá trị trong miền B làm cho quan hệ đúng.

Giả sử:

~~~text
D(A) = {1, 2, 3}
D(B) = {2, 3}
Constraint: A < B
~~~

Giá trị A = 3 không có giá trị B nào lớn hơn 3. Vì vậy, nó không thể thuộc bất kỳ nghiệm nào của ràng buộc này và có thể bị loại khỏi miền A.

Sau khi loại:

~~~text
D(A) = {1, 2}
D(B) = {2, 3}
~~~

Mỗi giá trị A còn lại đều có ít nhất một giá trị B hỗ trợ. Tuy nhiên, điều đó chưa chứng minh toàn bộ CSP có nghiệm; các ràng buộc khác vẫn có thể tạo mâu thuẫn.

## 2. Constraint propagation thu hẹp miền như thế nào?

Lan truyền ràng buộc kiểm tra quan hệ giữa các miền và loại những giá trị không thể tham gia vào một tổ hợp hợp lệ. Một propagator (bộ lan truyền) thường được gắn với một ràng buộc cụ thể. Khi miền của một biến liên quan thay đổi, propagator có thể được chạy lại.

Một propagator đúng phải giữ lại mọi giá trị còn có thể thuộc nghiệm của mô hình. Nó được phép loại một giá trị khi chứng minh rằng giá trị đó không có hỗ trợ theo ràng buộc đang xét. Việc loại bỏ quá nhiều có thể làm mất nghiệm thật; giữ lại một số giá trị không thể thuộc nghiệm toàn cục thì chỉ làm solver tốn thêm công tìm kiếm.

Ví dụ với A nhỏ hơn B:

~~~text
Ban đầu:
    D(A) = {1, 2, 3, 4}
    D(B) = {2, 3}

Lan truyền:
    A = 3 không có B > 3
    A = 4 không có B > 4

Sau khi thu hẹp:
    D(A) = {1, 2}
    D(B) = {2, 3}
~~~

Khi A bị thu hẹp, các ràng buộc khác có chứa A cũng cần được xem xét. Nếu có A nhỏ hơn C, miền C có thể tiếp tục bị thu hẹp. Một thay đổi cục bộ do đó có thể lan qua nhiều biến trong mô hình.

### 2.1. Những kết quả có thể xảy ra

Một lần lan truyền có thể dẫn đến một trong các trường hợp:

1. **Miền không đổi:** ràng buộc không loại được giá trị nào ở thời điểm hiện tại.
2. **Một hoặc nhiều miền bị thu hẹp:** solver có ít khả năng hơn để xem xét.
3. **Một biến có miền đơn:** biến chỉ còn một giá trị, thường được gọi là đã được xác định (fixed).
4. **Miền rỗng:** nhánh hiện tại mâu thuẫn và không thể tạo nghiệm.
5. **Tất cả biến đã được gán:** cần kiểm tra toàn bộ ràng buộc để xác nhận nghiệm hoàn chỉnh.

Một miền đơn không tự động có nghĩa bài toán đã giải xong. Những biến khác vẫn có thể chưa xác định, và các ràng buộc chưa được kiểm tra đầy đủ vẫn có thể bị vi phạm nếu mô hình hoặc propagator được cài đặt sai.

## 3. Các mức nhất quán cục bộ

Lan truyền ràng buộc thường được mô tả thông qua những mức nhất quán (consistency). Mỗi mức quy định một loại hỗ trợ mà giá trị trong miền phải có. Mức nhất quán càng mạnh thường loại được nhiều khả năng hơn, nhưng cũng có thể tốn nhiều chi phí tính toán hơn.

### 3.1. Node consistency

Một biến đạt node consistency đối với ràng buộc đơn biến nếu mọi giá trị trong miền đều thỏa ràng buộc chỉ liên quan đến biến đó.

Ví dụ:

~~~text
D(age) = {15, 16, 17, 18, 19}
Constraint: age >= 18
~~~

Lan truyền loại 15, 16 và 17:

~~~text
D(age) = {18, 19}
~~~

Đây là trường hợp đơn giản vì chỉ cần kiểm tra từng giá trị của một biến.

### 3.2. Arc consistency

Với ràng buộc nhị phân giữa X và Y, một giá trị x trong miền X có hỗ trợ nếu tồn tại ít nhất một giá trị y trong miền Y sao cho cặp (x, y) thỏa ràng buộc.

X đạt arc consistency đối với Y nếu mọi giá trị trong miền X đều có hỗ trợ như vậy. Cần kiểm tra cả hai hướng: giá trị của X có hỗ trợ trong Y và giá trị của Y có hỗ trợ trong X.

Ví dụ:

~~~text
D(X) = {1, 2, 3, 4}
D(Y) = {2, 3}
Constraint: X < Y
~~~

- X = 3 không có giá trị Y nào lớn hơn 3.
- X = 4 cũng không có giá trị Y nào lớn hơn 4.
- X = 1 có thể được hỗ trợ bởi Y = 2 hoặc Y = 3.
- X = 2 có thể được hỗ trợ bởi Y = 3.

Do đó, sau khi xét hướng X so với Y:

~~~text
D(X) = {1, 2}
D(Y) = {2, 3}
~~~

Ở hướng ngược lại, mỗi giá trị Y cũng cần có một giá trị X nhỏ hơn. Trong ví dụ này, Y = 2 có X = 1 hỗ trợ và Y = 3 có X = 1 hoặc 2 hỗ trợ, nên miền Y không đổi.

Arc consistency là một tính chất cục bộ của từng ràng buộc nhị phân. Nó không đảm bảo toàn bộ mạng ràng buộc có nghiệm.

### 3.3. Generalized arc consistency (GAC)

Với ràng buộc có từ ba biến trở lên, có thể dùng generalized arc consistency. Một giá trị của một biến có hỗ trợ nếu tồn tại một tổ hợp giá trị cho các biến còn lại trong ràng buộc sao cho toàn bộ ràng buộc được thỏa mãn.

Ví dụ, ràng buộc allDifferent(A, B, C) yêu cầu ba biến nhận ba giá trị khác nhau. Một giá trị chỉ được giữ nếu có thể mở rộng thành một bộ giá trị hợp lệ cho cả ba biến, xét theo miền hiện tại của chúng.

GAC khái quát ý tưởng hỗ trợ của arc consistency cho ràng buộc nhiều biến. Việc tìm hỗ trợ có thể tốn kém hơn, nhưng các propagator chuyên biệt có thể tận dụng cấu trúc của ràng buộc để suy luận hiệu quả.

### 3.4. Bounds consistency

Với miền số nguyên lớn hoặc miền liên tục được biểu diễn bằng khoảng, việc kiểm tra từng giá trị có thể quá tốn kém. Bounds consistency tập trung vào cận dưới và cận trên của miền.

Giả sử:

~~~text
X in [1, 9]
Y in [4, 8]
Constraint: X + Y = 10
~~~

Vì Y lớn nhất là 8, X phải ít nhất là 2. Vì Y nhỏ nhất là 4, X không thể lớn hơn 6. Solver có thể thu hẹp:

~~~text
X in [2, 6]
Y in [4, 8]
~~~

Miền X đã được thu hẹp mà không cần thử từng giá trị trong khoảng ban đầu. Với miền rời rạc có lỗ hổng hoặc các ràng buộc phi tuyến, chỉ kiểm tra cận có thể yếu hơn việc xét từng giá trị; mức nhất quán phù hợp tùy mô hình và solver.

### 3.5. So sánh các mức nhất quán

| Mức | Điều kiện chính | Ví dụ |
|---|---|---|
| Node consistency | Mỗi giá trị thỏa ràng buộc đơn biến | age >= 18 |
| Arc consistency | Mỗi giá trị có hỗ trợ trong miền của biến liên kết | X < Y |
| Generalized arc consistency | Mỗi giá trị có tổ hợp hỗ trợ trong ràng buộc nhiều biến | allDifferent(A, B, C) |
| Bounds consistency | Các cận của miền có thể được hỗ trợ bởi ràng buộc | X + Y = 10 trên các miền khoảng |

Các mức này không phải một thang đo đơn giản áp dụng giống nhau cho mọi mô hình. Hiệu quả phụ thuộc cấu trúc ràng buộc, biểu diễn miền và propagator mà solver cung cấp.

## 4. Ví dụ lan truyền theo chuỗi quan hệ

Xét ba biến A, B, C:

~~~text
D(A) = {1, 2, 3}
D(B) = {1, 2, 3}
D(C) = {1, 2, 3}

Constraints:
    A < B
    B < C
~~~

Ban đầu, mỗi biến có ba giá trị. Solver có thể lan truyền theo các bước:

**Bước 1 — Xét A < B**

- A = 3 không có giá trị B lớn hơn 3, nên loại A = 3.
- B = 1 không có giá trị A nhỏ hơn 1, nên loại B = 1.

Kết quả trung gian:

~~~text
D(A) = {1, 2}
D(B) = {2, 3}
D(C) = {1, 2, 3}
~~~

**Bước 2 — Xét B < C**

- B = 3 không có C lớn hơn 3, nên loại B = 3.
- C = 1 không có B nhỏ hơn 1, nên loại C = 1.

Kết quả:

~~~text
D(A) = {1, 2}
D(B) = {2}
D(C) = {2, 3}
~~~

**Bước 3 — Xét lại A < B**

B chỉ còn 2. A phải nhỏ hơn 2, nên loại A = 2:

~~~text
D(A) = {1}
D(B) = {2}
D(C) = {2, 3}
~~~

**Bước 4 — Xét lại B < C**

B = 2 nên C phải lớn hơn 2. Loại C = 2:

~~~text
D(A) = {1}
D(B) = {2}
D(C) = {3}
~~~

Cả ba biến đã được xác định. Nghiệm duy nhất trong mô hình này là A = 1, B = 2, C = 3.

Điểm đáng chú ý là không cần thử lần lượt mọi bộ (A, B, C). Mỗi lần một miền thay đổi, thông tin mới được truyền đến những ràng buộc liên quan và tiếp tục loại các giá trị không còn hỗ trợ.

## 5. Arc consistency và thuật toán AC-3

AC-3 là một thuật toán kinh điển để thiết lập arc consistency trong CSP có ràng buộc nhị phân. Ý tưởng là duy trì một hàng đợi các cung (arcs) cần kiểm tra. Một cung (Xi, Xj) yêu cầu kiểm tra từng giá trị của Xi có được hỗ trợ bởi ít nhất một giá trị trong Xj hay không.

### 5.1. Thao tác revise

Với ràng buộc giữa Xi và Xj, thao tác REVISE(Xi, Xj) thực hiện:

1. Duyệt từng giá trị x trong miền Xi.
2. Tìm ít nhất một y trong miền Xj sao cho ràng buộc giữa x và y đúng.
3. Nếu không có y nào hỗ trợ x, loại x khỏi miền Xi.
4. Báo lại miền Xi có thay đổi hay không.

Ví dụ với Xi < Xj:

~~~text
D(Xi) = {1, 2, 3, 4}
D(Xj) = {2, 3}

Giá trị Xi = 3, 4 không có hỗ trợ.
REVISE loại 3, 4 khỏi D(Xi).
~~~

### 5.2. Luồng AC-3

Giả mã rút gọn:

~~~text
AC3(csp):
    queue = tất cả các cung có hướng (Xi, Xj)

    while queue không rỗng:
        (Xi, Xj) = lấy một cung khỏi queue

        if REVISE(Xi, Xj):
            if domain(Xi) rỗng:
                return FAILURE

            for mỗi Xk là láng giềng của Xi, Xk != Xj:
                thêm (Xk, Xi) vào queue

    return ARC_CONSISTENT
~~~

Khi miền Xi thay đổi, các cung từ những biến láng giềng Xk về Xi cần được xem xét lại vì những giá trị của Xk có thể đã mất hỗ trợ. Cung (Xj, Xi) không cần được thêm lại ngay theo cách này vì Xi vừa được thu hẹp dựa trên Xj; các thuật toán có thể tổ chức hàng đợi khác nhau nhưng phải bảo đảm các cung cần thiết cuối cùng được xét.

Nếu miền của một biến trở thành rỗng, CSP không thể có nghiệm trong trạng thái miền hiện tại. Nếu hàng đợi hết mà không có miền rỗng, mạng ràng buộc đã đạt arc consistency theo các cung được xét.

### 5.3. Độ phức tạp và cách cải thiện

Với số cung E và kích thước miền tối đa d, phân tích kinh điển của AC-3 có cận thời gian xấu nhất thường được biểu diễn ở mức O(E d^3), tùy cách đếm cung và biểu diễn ràng buộc. Chi phí thực tế còn phụ thuộc số lần miền thay đổi, cách kiểm tra hỗ trợ và cấu trúc dữ liệu.

Một số cải thiện thường gặp:

- Chỉ đưa vào hàng đợi những cung bị ảnh hưởng bởi thay đổi miền.
- Ghi nhớ hỗ trợ đã tìm thấy để tránh quét lại từ đầu khi còn hợp lệ.
- Dùng bitset hoặc cấu trúc miền phù hợp để kiểm tra nhanh.
- Dùng propagator chuyên biệt cho các ràng buộc phổ biến.
- Chọn mức nhất quán cân bằng giữa sức mạnh suy luận và chi phí.

Không phải mọi CSP đều cần chạy AC-3 trên toàn bộ mạng trước khi tìm kiếm. Solver có thể duy trì hàng đợi lan truyền và chỉ kích hoạt các ràng buộc liên quan sau mỗi quyết định.

## 6. Global constraints có thể lan truyền mạnh hơn các ràng buộc rời rạc

Một global constraint mô tả quan hệ giữa nhiều biến dưới dạng một khái niệm có cấu trúc. Ví dụ thường gặp là allDifferent, cumulative, element, regular và các ràng buộc tổng.

Dùng một ràng buộc toàn cục giúp solver nhận ra cấu trúc của bài toán để áp dụng propagator mạnh hơn. Nếu tự tách ràng buộc thành nhiều điều kiện nhị phân, một số thông tin toàn cục có thể bị mất.

### 6.1. Ví dụ allDifferent và tập Hall

Xét:

~~~text
allDifferent(X1, X2, X3)

D(X1) = {1, 2}
D(X2) = {1, 2}
D(X3) = {1, 2, 3}
~~~

Hai biến X1 và X2 phải dùng hai giá trị khác nhau. Vì cả hai chỉ có thể nhận 1 hoặc 2, chúng sẽ chiếm hết hai giá trị đó. Do vậy, X3 bắt buộc nhận 3:

~~~text
D(X1) = {1, 2}
D(X2) = {1, 2}
D(X3) = {3}
~~~

Đây là một ví dụ của suy luận dựa trên tập Hall: một nhóm k biến chỉ có đúng k giá trị có thể dùng, nên các biến bên ngoài nhóm không thể dùng những giá trị đó.

Nếu chỉ biểu diễn thành ba ràng buộc nhị phân X1 khác X2, X1 khác X3, X2 khác X3, arc consistency trên từng cặp có thể không loại được 1 và 2 khỏi X3. Mỗi giá trị của X3 vẫn có thể tìm thấy một giá trị hỗ trợ trong từng miền còn lại khi xét từng cặp riêng lẻ. Propagator toàn cục nhìn được quan hệ của cả nhóm nên suy luận mạnh hơn.

### 6.2. Ví dụ trong Sudoku

Trong một hàng Sudoku, chín ô phải chứa các chữ số 1 đến 9, mỗi chữ số xuất hiện đúng một lần. Mô hình có thể dùng:

~~~text
allDifferent(cell1, cell2, ..., cell9)
~~~

Nếu một chữ số chỉ còn có thể xuất hiện trong một ô, solver có thể xác định ô đó. Nếu một nhóm ô chỉ có thể dùng một nhóm chữ số có cùng số lượng phần tử, các chữ số đó được dành cho nhóm và có thể bị loại khỏi miền của những ô khác.

Các chiến lược như naked pair, naked triple hoặc hidden single có thể được hiểu qua những dạng suy luận về miền và ràng buộc. Solver có thể áp dụng các propagator tương ứng mà không cần người viết mô tả thứ tự từng ô phải được kiểm tra.

### 6.3. Ràng buộc lịch biểu và cumulative

Trong bài toán lập lịch, mỗi công việc có thể có thời điểm bắt đầu, thời lượng và tài nguyên cần dùng. Ràng buộc cumulative mô tả tổng mức sử dụng tài nguyên tại bất kỳ thời điểm nào không vượt quá sức chứa.

Ví dụ:

~~~text
Task A: duration = 3, resource = 2
Task B: duration = 2, resource = 2
Task C: duration = 4, resource = 1

Resource capacity = 3
~~~

Nếu A và B cùng chạy, nhu cầu tài nguyên là 4, vượt sức chứa 3. Propagator có thể loại những thời điểm bắt đầu khiến hai công việc chồng lấn không hợp lệ hoặc buộc một công việc dịch chuyển. Một propagator lịch biểu chuyên biệt có thể suy luận trên nhiều công việc cùng lúc, mạnh hơn việc chỉ kiểm tra từng cặp thời gian độc lập.

## 7. Lan truyền đến điểm cố định

Một propagator có thể làm thu hẹp miền của biến, từ đó khiến các propagator khác có thêm thông tin. Quá trình này tiếp tục cho đến khi không còn propagator nào thay đổi miền hoặc một mâu thuẫn được phát hiện.

Trạng thái không còn thay đổi được gọi là điểm cố định (fixpoint) của quá trình lan truyền hiện tại.

~~~text
Miền ban đầu
     |
     v
Chạy các propagator liên quan
     |
     v
Có miền thay đổi?
   /       \
 Có         Không
 |            |
 v            v
Đưa các       Đạt điểm cố định
ràng buộc     |
liên quan     v
vào hàng đợi  Kiểm tra: đã đủ biến?
 |              /       \
 +---- lặp     Có       Chưa
                |         |
                v         v
             Nghiệm     Chọn nhánh
             ứng viên   và lan truyền tiếp
~~~

### 7.1. Hàng đợi sự kiện giúp tránh tính toán thừa

Một solver thực tế thường không chạy lại mọi ràng buộc sau mỗi thay đổi. Nó theo dõi biến nào đã đổi miền và ràng buộc nào phụ thuộc vào biến đó.

Ví dụ, nếu miền của startA thay đổi, solver chỉ cần đánh thức các propagator có dùng startA, chẳng hạn:

- Ràng buộc startA + durationA <= endA.
- Ràng buộc startA < startB.
- Ràng buộc giới hạn tài nguyên có chứa công việc A.

Nếu một propagator không bị ảnh hưởng bởi thay đổi đó, chưa cần chạy lại ngay. Cơ chế event queue hoặc propagation queue giúp tập trung công việc vào các ràng buộc có khả năng tạo thêm suy luận.

### 7.2. Tính chất của propagator

Một propagator hữu ích thường có các tính chất:

- **Đúng đắn (sound):** không loại giá trị thuộc một nghiệm hợp lệ.
- **Thu hẹp (contracting):** chỉ giữ nguyên hoặc giảm miền, không tự thêm giá trị ứng viên mới.
- **Đơn điệu (monotonic):** khi miền đầu vào nhỏ hơn, kết quả suy luận không đòi hỏi khôi phục các giá trị đã bị loại trong cùng nhánh.
- **Ổn định tại điểm cố định:** khi chạy lại mà không có thông tin mới, miền không tiếp tục thay đổi.

Các tính chất cụ thể phụ thuộc mô hình và API của solver. Khi nhiều propagator được lập lịch công bằng và mỗi lần chạy đều áp dụng suy luận hợp lệ, quá trình hữu hạn trên miền hữu hạn có thể kết thúc ở một điểm cố định hoặc phát hiện miền rỗng.

### 7.3. Điểm cố định không đồng nghĩa với nghiệm

Khi hàng đợi trống, solver chỉ biết không còn suy luận cục bộ nào theo các propagator hiện tại có thể thu hẹp thêm miền. Các miền vẫn có thể chứa nhiều giá trị và có thể vẫn tồn tại mâu thuẫn toàn cục chưa được phát hiện.

Vì vậy, sau điểm cố định, solver cần:

- Xác nhận tất cả biến đã được gán và mọi ràng buộc đều đúng; hoặc
- Chọn một biến chưa xác định để phân nhánh tìm kiếm.

Điểm cố định là kết quả của giai đoạn lan truyền, không phải bảo đảm rằng bài toán đã được giải.

## 8. Kết hợp propagation với backtracking search

Lan truyền giúp thu hẹp miền; tìm kiếm giúp lựa chọn giữa những khả năng còn lại. Hai cơ chế thường được kết hợp trong solver CSP.

Một chiến lược phổ biến là tìm kiếm theo chiều sâu có quay lui (depth-first backtracking):

1. Lan truyền các ràng buộc đến điểm cố định.
2. Nếu có miền rỗng, nhánh hiện tại thất bại.
3. Nếu tất cả biến đã được gán, kiểm tra và trả nghiệm.
4. Nếu còn biến chưa xác định, chọn một biến và một giá trị hoặc một cách chia miền.
5. Áp dụng quyết định, lan truyền lại.
6. Nếu nhánh thất bại, hoàn tác các thay đổi của nhánh và thử lựa chọn khác.

### 8.1. Chọn biến có miền nhỏ nhất (MRV)

Heuristic Minimum Remaining Values (MRV) chọn biến chưa gán có miền nhỏ nhất. Biến này có ít lựa chọn nhất nên thường sớm bộc lộ mâu thuẫn nếu nhánh đang xét không thể thành công.

Ví dụ:

~~~text
D(A) = {1, 2, 3, 4}
D(B) = {2, 3}
D(C) = {1, 3, 4}
~~~

MRV chọn B vì B chỉ còn hai giá trị. Quyết định trên B có thể giúp lan truyền nhanh sang các biến khác.

### 8.2. Heuristic degree

Nếu nhiều biến cùng có kích thước miền, heuristic degree ưu tiên biến có nhiều ràng buộc với các biến chưa gán khác. Một quyết định trên biến này có khả năng ảnh hưởng nhiều phần còn lại của mô hình.

MRV và degree có thể được kết hợp: chọn biến có miền nhỏ nhất, rồi dùng degree để phá hòa.

### 8.3. Chọn giá trị ít gây hạn chế (LCV)

Least Constraining Value (LCV) ưu tiên giá trị làm mất ít lựa chọn nhất ở các biến lân cận. Ví dụ, nếu gán A = 1 chỉ loại một giá trị khỏi các biến khác, còn A = 2 loại ba giá trị, LCV có thể thử 1 trước.

Đây là heuristic để tìm nghiệm sớm; nó không thay đổi định nghĩa nghiệm hợp lệ. Nếu solver cần liệt kê tất cả nghiệm, nó vẫn phải tiếp tục các nhánh khác sau khi tìm thấy nghiệm đầu tiên.

### 8.4. Hoàn tác miền khi quay lui

Khi thử nhánh A = 1, propagation có thể loại nhiều giá trị khỏi B, C và các biến khác. Nếu nhánh thất bại, solver cần khôi phục trạng thái miền trước khi thử A = 2.

Một cách triển khai phổ biến là dùng trail hoặc decision level:

- Ghi lại mỗi thay đổi miền cùng mức quyết định gây ra thay đổi.
- Khi quay lui, hoàn tác các thay đổi kể từ decision level cần trở về.
- Khôi phục hàng đợi và trạng thái propagator liên quan theo hợp đồng của solver.

Không nên khôi phục bằng cách tự đặt lại toàn bộ miền về giá trị ban đầu nếu đã có các quyết định ở mức trước đó. Solver phải giữ những suy luận vẫn hợp lệ trong nhánh cha và chỉ hoàn tác phần phụ thuộc vào quyết định bị bỏ.

## 9. Arc consistency chưa bảo đảm CSP có nghiệm

Lan truyền nhất quán cục bộ rất hữu ích nhưng không thể thay thế tìm kiếm trong mọi bài toán. Một mạng ràng buộc có thể đạt arc consistency mà vẫn không có nghiệm toàn cục.

Ví dụ, có ba biến A, B, C, mỗi biến có hai màu:

~~~text
D(A) = D(B) = D(C) = {red, blue}

Constraints:
    A != B
    B != C
    C != A
~~~

Mỗi cặp biến riêng lẻ đều có hỗ trợ:

- Nếu A = red, B có thể là blue.
- Nếu B = blue, C có thể là red.
- Nếu C = red, A có thể là blue.

Arc consistency trên từng ràng buộc nhị phân không loại được giá trị nào. Tuy nhiên, ba biến tạo thành một tam giác và chỉ có hai màu. Không thể gán ba màu khác nhau theo yêu cầu; CSP vô nghiệm.

Khi solver phân nhánh, ví dụ chọn A = red, propagation buộc B = blue và C = red. Ràng buộc C khác A lúc này bị vi phạm. Solver phát hiện miền rỗng hoặc mâu thuẫn, quay lui và thử A = blue; nhánh còn lại cũng thất bại.

Ví dụ này cho thấy:

- Arc consistency kiểm tra hỗ trợ trên từng ràng buộc cục bộ.
- Một tổ hợp có thể hợp lệ ở từng cặp nhưng không thể mở rộng thành nghiệm toàn cục.
- Search khám phá các lựa chọn còn lại và phát hiện mâu thuẫn mà mức lan truyền hiện tại chưa thấy.

Nếu dùng propagator toàn cục mạnh hơn, solver có thể phát hiện mâu thuẫn sớm hơn. Nhưng không có một mức lan truyền rẻ nào bảo đảm giải quyết hiệu quả mọi CSP tổng quát.

## 10. Lan truyền trong bài toán tối ưu

CSP cơ bản tìm một phép gán thỏa mọi ràng buộc. Bài toán tối ưu có thêm hàm mục tiêu, chẳng hạn giảm chi phí, thời gian hoặc số tài nguyên sử dụng.

Ví dụ:

~~~text
Variables:
    startA, startB, startC

Constraints:
    tasks do not overlap
    resource usage <= capacity
    start times within allowed horizon

Objective:
    minimize total completion time
~~~

Lan truyền vẫn loại các giá trị không thể thỏa ràng buộc. Trong bài toán tối ưu, solver còn có thể dùng cận của hàm mục tiêu để loại những nhánh chắc chắn không thể tốt hơn nghiệm tốt nhất hiện có.

Một quy trình branch-and-bound đơn giản:

1. Tìm một nghiệm khả thi và ghi nhận giá trị mục tiêu tốt nhất.
2. Phân nhánh trên miền còn lại.
3. Lan truyền các ràng buộc.
4. Ước lượng cận tốt nhất mà nhánh có thể đạt.
5. Nếu cận không thể cải thiện nghiệm hiện có, loại nhánh.
6. Tiếp tục đến khi không còn nhánh có khả năng cải thiện hoặc đạt giới hạn tìm kiếm.

Cần phân biệt hai lý do loại bỏ:

- **Không khả thi:** nhánh vi phạm ràng buộc, không thể tạo nghiệm.
- **Không cạnh tranh về mục tiêu:** nhánh có thể tạo nghiệm nhưng không thể tốt hơn nghiệm tốt nhất đã biết.

Một solver tối ưu có thể dừng khi đạt điều kiện tối ưu hoặc giới hạn thời gian. Nếu dừng sớm, cần phân biệt nghiệm khả thi tốt nhất đã tìm thấy với bằng chứng rằng nghiệm đó là tối ưu toàn cục.

## 11. Mô hình hóa tốt giúp propagation hiệu quả

Khả năng lan truyền phụ thuộc mạnh vào cách người viết biểu diễn bài toán. Cùng một yêu cầu nghiệp vụ có thể được mô hình hóa bằng các tập ràng buộc khác nhau, tạo ra sức mạnh suy luận và chi phí khác nhau.

### 11.1. Khai báo quan hệ trực tiếp

Nếu bài toán yêu cầu mỗi nhân viên được phân vào một ca và mỗi ca có giới hạn sức chứa, hãy mô tả:

- Biến đại diện cho ca của từng nhân viên.
- Miền gồm các ca có thể nhận.
- Ràng buộc về khả năng làm việc, kỹ năng và sức chứa.
- Mục tiêu cân bằng hoặc giảm chi phí nếu cần.

Tránh mô tả từng bước “thử ca sáng cho nhân viên đầu tiên, sau đó thử ca chiều...” nếu solver có thể tự tìm kiếm trên mô hình quan hệ. Các quyết định như ưu tiên nhân viên có ít ca phù hợp có thể để heuristic đảm nhiệm.

### 11.2. Dùng global constraint khi có thể

Thay vì viết nhiều ràng buộc nhị phân rời rạc cho một quan hệ toàn cục, hãy dùng global constraint nếu solver hỗ trợ. Ví dụ:

- allDifferent cho các giá trị phải duy nhất.
- cumulative cho giới hạn tài nguyên theo thời gian.
- element để ràng buộc một chỉ số với phần tử trong mảng.
- table để biểu diễn các tổ hợp được phép.
- Các ràng buộc tổng hoặc cardinality cho số lượng biến nhận một giá trị.

Propagator chuyên biệt có thể khai thác cấu trúc này để suy luận mạnh hơn cách phân rã đơn giản.

### 11.3. Tránh miền quá rộng khi có thể xác định giới hạn hợp lệ

Nếu thời điểm bắt đầu công việc chỉ có thể nằm trong ca làm việc từ 8 giờ đến 17 giờ, miền ban đầu không nên chứa mọi số nguyên tùy ý. Miền hợp lý giúp solver giảm số giá trị phải xét ngay từ đầu.

Tuy nhiên, không được thu hẹp miền dựa trên một giả định chưa được bảo đảm. Nếu có thể phát sinh ca đêm hoặc ngoại lệ, cần đưa chúng vào mô hình hoặc xử lý rõ ràng ở bước xác thực đầu vào.

### 11.4. Phân biệt hard constraints và soft constraints

Hard constraint là điều kiện bắt buộc. Một nghiệm vi phạm hard constraint không hợp lệ.

Soft constraint biểu diễn mong muốn có thể đánh đổi, chẳng hạn ưu tiên ca làm quen thuộc, giảm số lần đổi ca hoặc cân bằng tải giữa nhân viên. Soft constraint thường được đưa vào hàm mục tiêu hoặc mô hình tối ưu có trọng số.

Không nên biến một sở thích thành hard constraint nếu nghiệp vụ cho phép ngoại lệ. Làm như vậy có thể khiến bài toán bị báo vô nghiệm dù vẫn tồn tại phương án chấp nhận được.

## 12. Engine tổ chức propagation như thế nào?

Một solver CSP thường có nhiều thành phần phối hợp:

| Thành phần | Trách nhiệm |
|---|---|
| Model | Lưu biến, miền và các ràng buộc |
| Domain store | Quản lý miền hiện tại và các phép thu hẹp |
| Propagator | Suy luận giá trị nào không còn hỗ trợ |
| Propagation queue | Lập lịch các propagator cần chạy lại |
| Search strategy | Chọn biến, giá trị hoặc cách chia miền |
| Trail/undo manager | Khôi phục thay đổi khi quay lui |
| Solution checker | Kiểm tra phép gán hoàn chỉnh |
| Objective manager | Theo dõi cận và nghiệm tốt nhất trong bài toán tối ưu |

Một luồng thực thi thường có dạng:

1. Khởi tạo miền từ mô hình và dữ liệu đầu vào.
2. Đưa các propagator ban đầu vào hàng đợi.
3. Chạy lan truyền đến điểm cố định hoặc phát hiện mâu thuẫn.
4. Nếu chưa đủ biến, search strategy chọn một quyết định.
5. Ghi nhận trạng thái để có thể quay lui.
6. Thu hẹp miền theo quyết định và chạy propagation tiếp.
7. Khi nhánh thất bại, hoàn tác rồi thử nhánh khác.
8. Khi tìm được phép gán hoàn chỉnh, kiểm tra nghiệm và cập nhật kết quả.

Solver có thể tối ưu việc đánh thức propagator, lưu hỗ trợ, quản lý miền bằng bitset, khoảng hoặc cấu trúc rời rạc. Người viết thường không cần chỉ đạo những thao tác này; họ cần mô tả đúng quan hệ và hiểu mức bảo đảm của solver đang dùng.

## 13. Đánh giá chi phí và sức mạnh của propagation

Lan truyền mạnh hơn thường giúp giảm search tree, nhưng bản thân propagator cũng tốn thời gian và bộ nhớ. Vì vậy, “loại được nhiều giá trị nhất” không luôn đồng nghĩa với “giải nhanh nhất”.

Ví dụ:

- Một propagator đơn giản có thể chạy rất nhanh nhưng chỉ loại được một ít giá trị.
- Một propagator toàn cục có thể loại nhiều giá trị hơn nhưng cần tính toán phức tạp.
- Một mô hình tốt có thể giúp propagator mạnh phát hiện mâu thuẫn sớm.
- Một mô hình dư thừa hoặc thiếu ràng buộc có thể làm solver tốn nhiều lần đánh giá mà ít thu được thông tin.

Khi đánh giá solver, nên đo riêng:

- Thời gian lan truyền.
- Số lần gọi propagator.
- Số giá trị bị loại.
- Số nút tìm kiếm và số lần backtrack.
- Số nghiệm tìm được.
- Tỷ lệ nhánh bị loại do mâu thuẫn hoặc do cận mục tiêu.
- Bộ nhớ dùng cho miền, hàng đợi và trail.

Những số liệu này giúp xác định nút thắt nằm ở mô hình, propagator hay chiến lược tìm kiếm. Chỉ nhìn tổng thời gian chạy có thể không cho biết nguyên nhân.

## 14. Kiểm thử tính đúng của propagation và solver

Một solver trả về nghiệm không chứng minh rằng mô hình đã biểu diễn đúng yêu cầu nghiệp vụ. Cần kiểm thử cả mô hình, tính đúng của phép lan truyền và hành vi tìm kiếm.

### 14.1. Kiểm tra nghiệm hoàn chỉnh

Với mỗi nghiệm được trả về:

- Mọi biến bắt buộc đều có giá trị.
- Giá trị nằm trong miền được khai báo.
- Tất cả hard constraint đều được thỏa mãn.
- Hàm mục tiêu được tính đúng nếu có tối ưu.
- Các điều kiện phụ như uniqueness, capacity hoặc dependency đều đúng.

Nên có một bộ kiểm tra nghiệm độc lập với propagator để phát hiện lỗi mô hình hoặc lỗi triển khai.

### 14.2. Kiểm tra propagator không loại mất nghiệm

Với CSP nhỏ có miền hữu hạn, có thể liệt kê mọi phép gán trước khi lan truyền. Sau đó so sánh tập nghiệm với tập nghiệm còn lại sau khi áp dụng propagator.

Một propagator sound phải giữ nguyên tất cả nghiệm hợp lệ. Nó có thể để lại một số giá trị không thuộc nghiệm toàn cục vì suy luận chỉ cục bộ, nhưng không được xóa giá trị cần thiết cho một nghiệm hợp lệ.

### 14.3. Kiểm thử các trường hợp biên

| Trường hợp | Điều cần xác nhận |
|---|---|
| Miền ban đầu rỗng | Solver báo mâu thuẫn hoặc đầu vào không hợp lệ |
| Biến chỉ có một giá trị | Các ràng buộc liên quan được lan truyền |
| Ràng buộc mâu thuẫn | Miền rỗng hoặc thất bại được phát hiện |
| Nhiều nghiệm | Solver trả đúng số lượng theo chế độ tìm kiếm |
| Không có nghiệm | Solver kết luận vô nghiệm hoặc báo trạng thái chưa giải được theo giới hạn |
| Ràng buộc toàn cục | Propagator khai thác đúng quan hệ nhiều biến |
| Nhánh thất bại | Miền được khôi phục chính xác khi backtrack |
| Bài toán tối ưu | Nghiệm tốt nhất và trạng thái tối ưu được phân biệt rõ |

### 14.4. Kiểm tra hành vi khi có giới hạn tìm kiếm

Bài toán CSP tổng quát có thể có không gian tìm kiếm rất lớn. Nếu solver bị giới hạn thời gian hoặc số nút, kết quả có thể là:

- Đã tìm được một nghiệm khả thi.
- Đã chứng minh vô nghiệm.
- Đã chứng minh tối ưu.
- Chưa tìm được nghiệm nhưng chưa chứng minh vô nghiệm.
- Đã tìm được nghiệm tốt nhất hiện tại nhưng chưa chứng minh tối ưu.

API hoặc báo cáo kết quả cần phân biệt các trạng thái này. Không nên diễn giải timeout như bằng chứng bài toán vô nghiệm.

## 15. Những lỗi thường gặp khi dùng constraint propagation

- **Nhầm miền còn lại với nghiệm:** một miền có ít giá trị hơn chỉ cho biết đã thu hẹp khả năng, chưa phải phép gán hoàn chỉnh.
- **Cho rằng arc consistency chứng minh có nghiệm:** nhất quán cục bộ không đảm bảo tồn tại một phép gán thỏa toàn bộ mạng.
- **Dùng ràng buộc nhị phân thay cho global constraint khi cần suy luận toàn cục:** solver có thể bỏ lỡ những cơ hội thu hẹp miền mạnh.
- **Thu hẹp miền dựa trên giả định chưa được bảo đảm:** một giới hạn sai có thể loại mất nghiệm hợp lệ.
- **Chạy mọi propagator sau mọi thay đổi:** làm tăng chi phí dù chỉ một số ràng buộc bị ảnh hưởng.
- **Không khôi phục miền khi backtrack:** nhánh sau có thể bị ảnh hưởng bởi quyết định của nhánh trước.
- **Trộn tác dụng phụ vào propagator:** solver có thể gọi propagator nhiều lần hoặc theo thứ tự khác; I/O và cập nhật bên ngoài có thể bị lặp.
- **Không phân biệt hard constraint với soft constraint:** bài toán có thể bị báo vô nghiệm vì một sở thích bị mô hình hóa thành điều kiện bắt buộc.
- **Nhầm timeout với vô nghiệm:** giới hạn tìm kiếm chỉ cho biết solver chưa hoàn tất việc chứng minh.

## 16. Quy trình thiết kế một CSP có lan truyền

1. **Xác định biến và ý nghĩa của từng biến.** Một biến đại diện cho một quyết định cụ thể, chẳng hạn ca làm của nhân viên hoặc thời điểm bắt đầu công việc.
2. **Xác định miền ban đầu.** Liệt kê giá trị hợp lệ theo dữ liệu và quy tắc nghiệp vụ.
3. **Mô tả hard constraints.** Nêu rõ quan hệ bắt buộc giữa các biến, giới hạn tài nguyên, tính duy nhất và phụ thuộc.
4. **Chọn global constraints phù hợp.** Dùng allDifferent, cumulative, table hoặc ràng buộc chuyên biệt nếu solver hỗ trợ.
5. **Chọn mức lan truyền.** Xác định arc consistency, GAC, bounds consistency hoặc propagator nào phù hợp với cấu trúc và quy mô miền.
6. **Chọn chiến lược tìm kiếm.** Dùng MRV, degree, LCV hoặc chiến lược phân nhánh phù hợp với mục tiêu.
7. **Kiểm thử tính sound và kết quả.** So sánh với vét cạn trên mô hình nhỏ, kiểm tra nghiệm độc lập và các trường hợp biên.
8. **Đo hiệu năng.** Theo dõi số lần lan truyền, số giá trị bị loại, số nút tìm kiếm và chi phí bộ nhớ.
9. **Báo cáo trạng thái giải.** Phân biệt nghiệm khả thi, vô nghiệm, tối ưu và chưa kết luận do giới hạn.

## 17. Nguyên tắc ghi nhớ

Lan truyền ràng buộc dùng các quan hệ đã khai báo để loại những giá trị không còn hỗ trợ trong miền của biến. Khi một miền thay đổi, các propagator liên quan được chạy lại cho đến khi đạt điểm cố định hoặc phát hiện mâu thuẫn. Các mức như arc consistency, generalized arc consistency và bounds consistency cung cấp những sức mạnh suy luận khác nhau.

Lan truyền thường được kết hợp với backtracking search. Heuristic chọn biến và giá trị quyết định nhánh nào được thử trước; propagation thu hẹp các miền trong từng nhánh; trail cho phép khôi phục trạng thái khi quay lui. Global constraints có thể giúp solver nhìn thấy cấu trúc nhiều biến và loại bỏ các khả năng mà cách kiểm tra từng cặp không phát hiện được.

**Người viết mô tả điều kiện của nghiệm; solver dùng lan truyền để thu hẹp miền và dùng tìm kiếm để khám phá những lựa chọn còn lại.** Muốn hệ thống đáng tin cậy, cần mô hình hóa đúng, chọn propagator phù hợp, kiểm tra tính sound, quản lý trạng thái quay lui và phân biệt rõ kết quả đã chứng minh với kết quả còn dang dở.
