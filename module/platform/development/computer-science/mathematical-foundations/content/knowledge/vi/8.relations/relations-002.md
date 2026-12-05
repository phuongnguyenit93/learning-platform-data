# Quan hệ nhiều ngôi và mô hình dữ liệu

Trong chương **Quan hệ**, bài học này trình bày cách mô hình hóa mối liên hệ giữa nhiều đối tượng bằng quan hệ nhiều ngôi. Một quan hệ không chỉ nối hai tập hợp; nó có thể mô tả một bộ gồm ba, bốn hoặc nhiều thành phần, trong đó ý nghĩa của từng thành phần phụ thuộc vào các thành phần còn lại. Đây là nền tảng toán học để thiết kế lược đồ dữ liệu, biểu diễn sự kiện, xác định khóa và phân tích các ràng buộc toàn vẹn.

Bài học thuộc mô-đun `COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS`. Mô-đun xây nền tảng toán học cho khoa học máy tính qua logic, tập hợp, quan hệ, hàm, chứng minh, quy nạp và toán rời rạc; đồng thời rèn khả năng lập luận về tính đúng đắn, phân tích tăng trưởng thuật toán và mô hình hóa vấn đề bằng ký hiệu, cấu trúc toán học. Quan hệ nhiều ngôi giúp chuyển một tình huống thực tế thành tập các bộ dữ liệu có cấu trúc, từ đó có thể suy luận, kiểm tra tính nhất quán và triển khai trong hệ quản trị cơ sở dữ liệu.

Sau bài học, người học có thể:

- Định nghĩa quan hệ `n` ngôi trên các tập miền và phân biệt nó với quan hệ nhị nguyên.
- Đọc một bộ dữ liệu như một bộ có thứ tự gồm các giá trị thuộc những miền xác định.
- Mô hình hóa một sự kiện có từ ba loại đối tượng trở lên bằng một quan hệ duy nhất.
- Xác định lược đồ quan hệ, thể hiện quan hệ và các ràng buộc trên dữ liệu.
- Nhận diện khóa, khóa ứng viên và phụ thuộc hàm ở mức cơ bản.
- Hiểu phép chiếu, phép chọn và phép kết tự nhiên trong việc truy vấn hoặc phân rã quan hệ.
- Giải thích vì sao phân rã một quan hệ nhiều ngôi thành các quan hệ nhị nguyên có thể làm mất thông tin hoặc tạo ra bộ giả.
- Phân biệt mô hình quan hệ toán học với một số khác biệt thực tế của SQL.

## 1. Ôn lại quan hệ nhị nguyên

Cho hai tập hợp `A` và `B`. Một **quan hệ nhị nguyên** từ `A` đến `B` là một tập con của tích Descartes:

\[
R\subseteq A\times B.
\]

Mỗi phần tử của `R` là một cặp có thứ tự `(a,b)`, trong đó `a ∈ A` và `b ∈ B`. Nếu `(a,b) ∈ R`, ta nói `a` có quan hệ `R` với `b`, đôi khi viết `aRb`.

Ví dụ, nếu `Students` là tập sinh viên và `Courses` là tập học phần, quan hệ `EnrolledIn` có thể chứa cặp `(s,c)` khi sinh viên `s` đăng ký học phần `c`.

Quan hệ nhị nguyên phù hợp khi một sự kiện chỉ cần liên kết hai đối tượng. Nhưng có những sự kiện mà ý nghĩa chỉ đầy đủ khi xét đồng thời từ ba thành phần trở lên. Chẳng hạn, “nhà cung cấp S cung cấp linh kiện P cho dự án J” cần giữ cả nhà cung cấp, linh kiện và dự án trong cùng một sự kiện.

## 2. Quan hệ nhiều ngôi

Cho các tập miền `A₁, A₂, ..., Aₙ`. Một **quan hệ `n` ngôi** trên các miền đó là một tập con của tích Descartes:

\[
R\subseteq A_1\times A_2\times\cdots\times A_n.
\]

Mỗi phần tử của `R` là một bộ có thứ tự:

\[
(a_1,a_2,\ldots,a_n),\qquad a_i\in A_i.
\]

Số `n` được gọi là **bậc** hoặc **số ngôi** (*arity*) của quan hệ. Quan hệ nhị nguyên là trường hợp `n=2`; quan hệ tam nguyên là trường hợp `n=3`.

Ví dụ, quan hệ:

\[
Supplies\subseteq Supplier\times Part\times Project
\]

có thể chứa bộ `(S1, P2, J4)`, biểu thị nhà cung cấp `S1` cung cấp linh kiện `P2` cho dự án `J4`.

Mỗi vị trí trong bộ có vai trò riêng. `(S1,P2,J4)` và `(P2,S1,J4)` không phải cùng một bộ nếu các miền và vị trí được định nghĩa theo thứ tự `Supplier`, `Part`, `Project`. Vì vậy, khi đọc quan hệ nhiều ngôi, cần biết chính xác ý nghĩa và miền giá trị của từng vị trí.

Trong một lược đồ dữ liệu, ta thường đặt tên thuộc tính thay cho việc chỉ đánh số vị trí. Ví dụ:

```text
Supplies(SupplierID, PartID, ProjectID)
```

Một dòng dữ liệu tương ứng với một bộ `(SupplierID, PartID, ProjectID)` thuộc quan hệ.

## 3. Quan hệ, lược đồ và thể hiện dữ liệu

Khi mô hình hóa dữ liệu, cần phân biệt **lược đồ quan hệ** và **thể hiện quan hệ**:

- **Lược đồ quan hệ** mô tả cấu trúc: tên quan hệ, các thuộc tính và miền giá trị tương ứng.
- **Thể hiện quan hệ** là tập các bộ cụ thể đang có tại một thời điểm, tuân theo lược đồ và các ràng buộc.

Ví dụ:

```text
Enrollment(StudentID, CourseID, Term, Grade)
```

Trong đó:

| Thuộc tính | Miền giá trị minh họa | Ý nghĩa |
|---|---|---|
| `StudentID` | Mã sinh viên hợp lệ | Sinh viên tham gia đăng ký |
| `CourseID` | Mã học phần hợp lệ | Học phần được đăng ký |
| `Term` | Mã học kỳ | Kỳ học của lần đăng ký |
| `Grade` | Giá trị điểm theo quy chế | Kết quả của lần đăng ký |

Một thể hiện có thể gồm các bộ:

| StudentID | CourseID | Term | Grade |
|---|---|---|---:|
| `SV01` | `CS101` | `2026A` | 8.5 |
| `SV01` | `MA102` | `2026A` | 9.0 |
| `SV02` | `CS101` | `2026A` | 7.5 |

Mỗi bộ biểu diễn một lần đăng ký của một sinh viên vào một học phần trong một học kỳ cùng kết quả tương ứng. Đây là quan hệ bốn ngôi vì mỗi bộ có bốn thành phần.

Trong mô hình quan hệ toán học, một quan hệ là một **tập hợp các bộ**. Vì là tập hợp, thứ tự các bộ không có ý nghĩa và không có hai bộ trùng hệt nhau. Thứ tự hiển thị của các dòng trong một truy vấn cơ sở dữ liệu chỉ được bảo đảm khi có chỉ thị sắp xếp phù hợp; nó không phải thuộc tính toán học của quan hệ.

## 4. Vì sao cần quan hệ nhiều ngôi?

Một quan hệ nhiều ngôi biểu diễn một sự kiện hoặc ràng buộc có nhiều vai trò tham gia cùng lúc. Nếu tách sự kiện thành nhiều quan hệ nhị nguyên quá sớm, ta có thể làm mất thông tin về việc các thành phần nào thực sự đi cùng nhau.

Ví dụ, xét nghiệp vụ cung ứng:

> Nhà cung cấp nào cung cấp linh kiện nào cho dự án nào?

Một bộ `(S1, P1, J1)` trả lời đồng thời cả ba câu hỏi. Chỉ lưu rằng `S1` có cung cấp `P1`, `S1` có tham gia `J1`, và `P1` có xuất hiện ở `J1` chưa chắc chứng minh bộ ba đó là một sự kiện cung ứng thực tế. Mỗi cặp có thể đúng trong một giao dịch khác nhau.

Quan hệ nhiều ngôi đặc biệt phù hợp với:

- Đăng ký học phần theo sinh viên, học phần và học kỳ.
- Phân công nhân viên vào dự án với một vai trò cụ thể.
- Nhà cung cấp giao một mặt hàng cho một dự án hoặc địa điểm.
- Bác sĩ thực hiện một dịch vụ cho bệnh nhân tại một thời điểm.
- Một giao dịch gồm tài khoản, loại giao dịch, tài sản và thời điểm.

Khi thiết kế, hãy mô tả chính xác “một bộ dữ liệu đại diện cho một sự kiện nào?”. Nếu câu trả lời cần đồng thời nhiều đối tượng và thuộc tính của mối liên hệ, quan hệ nhiều ngôi thường là cách biểu diễn trực tiếp.

## 5. Mô hình hóa một mối liên hệ nhiều ngôi

Một quy trình thực tế để chuyển nghiệp vụ thành quan hệ:

1. **Xác định các loại đối tượng:** tìm các thực thể tham gia, chẳng hạn sinh viên, học phần và học kỳ.
2. **Xác định một sự kiện:** mô tả điều gì xảy ra khi các đối tượng kết hợp với nhau, chẳng hạn một lần đăng ký học.
3. **Xác định thuộc tính của sự kiện:** thêm các giá trị thuộc về chính mối liên hệ, như ngày đăng ký, điểm hoặc vai trò.
4. **Chọn miền cho từng thuộc tính:** xác định kiểu và tập giá trị hợp lệ.
5. **Viết lược đồ:** ghi tên quan hệ và các thuộc tính theo thứ tự thống nhất.
6. **Nêu ràng buộc:** xác định khóa, miền hợp lệ, điều kiện duy nhất, điều kiện bắt buộc và các quy tắc nghiệp vụ.
7. **Kiểm tra trường hợp biên:** xem một đối tượng có thể tham gia nhiều bộ hay không, sự kiện có thể chưa có kết quả hay không, và có thể có hai bộ giống nhau hay không.

### Ví dụ: phân công nhân sự

Giả sử một nhân viên có thể tham gia nhiều dự án, một dự án có thể có nhiều nhân viên và một nhân viên có thể đảm nhiệm vai trò khác nhau ở các dự án khác nhau. Ta mô hình hóa:

```text
Assignment(EmployeeID, ProjectID, Role)
```

Một bộ `(E07, PRJ12, Reviewer)` biểu thị nhân viên `E07` được phân công làm người đánh giá trong dự án `PRJ12`.

Thuộc tính `Role` thuộc về **lần phân công** giữa nhân viên và dự án. Nếu đặt `Role` chỉ trong quan hệ `Employee`, mô hình sẽ buộc mỗi nhân viên chỉ có một vai trò chung, không thể biểu diễn các vai trò khác nhau theo dự án.

Nếu nghiệp vụ cho phép một nhân viên giữ đồng thời nhiều vai trò trong cùng dự án, khóa có thể cần gồm cả ba thuộc tính `(EmployeeID, ProjectID, Role)`. Nếu nghiệp vụ quy định mỗi nhân viên chỉ có một vai trò trong một dự án, `(EmployeeID, ProjectID)` có thể là khóa. Lựa chọn khóa phụ thuộc vào quy tắc nghiệp vụ, không thể xác định chỉ từ tên thuộc tính.

## 6. Ràng buộc trên quan hệ nhiều ngôi

Một lược đồ quan hệ không chỉ quy định số lượng và kiểu thuộc tính. Nó còn có thể kèm các **ràng buộc toàn vẹn** để xác định thể hiện nào được xem là hợp lệ.

### 6.1. Ràng buộc miền

Mỗi thành phần của bộ phải thuộc miền đã quy định:

\[
R\subseteq A_1\times A_2\times\cdots\times A_n.
\]

Ví dụ, `Grade` phải thuộc miền điểm được quy chế cho phép; `Term` phải là mã học kỳ hợp lệ. Một bộ có `StudentID` đúng nhưng `Grade` ngoài miền vẫn không hợp lệ.

### 6.2. Ràng buộc khóa

Một tập thuộc tính `K` là **siêu khóa** nếu không có hai bộ khác nhau trong một thể hiện hợp lệ có cùng giá trị trên tất cả thuộc tính thuộc `K`. Nói cách khác, các giá trị của `K` xác định duy nhất một bộ.

Một **khóa ứng viên** là siêu khóa tối thiểu: không thể bỏ bớt thuộc tính nào mà vẫn giữ tính chất siêu khóa.

Với quan hệ `Enrollment(StudentID, CourseID, Term, Grade)`, nếu quy tắc nghiệp vụ nói rằng một sinh viên chỉ có tối đa một lần đăng ký cho một học phần trong một học kỳ, thì:

\[
(StudentID, CourseID, Term)
\]

là một siêu khóa. Nó là khóa ứng viên nếu không có tập con thực sự nào của bộ ba cũng xác định duy nhất một bộ. Nếu cho phép học lại nhiều lần trong cùng học kỳ hoặc lưu nhiều lần thử, phải thêm thuộc tính phân biệt lần thử hoặc mã đăng ký vào lược đồ/khóa.

### 6.3. Phụ thuộc hàm

Với các tập thuộc tính `X` và `Y`, phụ thuộc hàm:

\[
X\to Y
\]

nghĩa là trong mọi thể hiện hợp lệ, nếu hai bộ có cùng giá trị trên tất cả thuộc tính thuộc `X`, chúng cũng phải có cùng giá trị trên tất cả thuộc tính thuộc `Y`.

Nếu `X` là khóa, `X` xác định mọi thuộc tính của quan hệ. Tuy nhiên, một phụ thuộc hàm có thể chỉ xác định một phần thuộc tính và không nhất thiết làm `X` trở thành khóa.

Ví dụ, trong `Enrollment`, nếu quy tắc nghiệp vụ bảo đảm mỗi bộ ba `(StudentID, CourseID, Term)` xác định một `Grade`, ta có:

\[
StudentID,CourseID,Term\to Grade.
\]

Phụ thuộc này mô tả quy tắc của dữ liệu, không phải một phép tính được thực hiện trên từng dòng. Nó phải đúng với mọi thể hiện được phép theo nghiệp vụ.

### 6.4. Ràng buộc tham chiếu

Nếu `StudentID` tham chiếu đến tập sinh viên đã đăng ký trong hệ thống, mỗi giá trị không rỗng ở thuộc tính này phải tương ứng với một sinh viên tồn tại. Tương tự, `CourseID` phải tham chiếu đến học phần hợp lệ.

Trong cơ sở dữ liệu quan hệ, các ràng buộc này thường được triển khai bằng khóa ngoại. Về mặt mô hình, chúng bảo đảm một bộ trong quan hệ nhiều ngôi không tham chiếu đến đối tượng không tồn tại trong các quan hệ thực thể liên quan.

## 7. Khóa và thuộc tính của mối liên hệ

Một lỗi thiết kế thường gặp là đặt thuộc tính của một **mối liên hệ** vào một thực thể riêng lẻ. Cần hỏi thuộc tính đó phụ thuộc vào đối tượng nào.

Ví dụ, `Role` trong `Assignment(EmployeeID, ProjectID, Role)` phụ thuộc vào cặp nhân viên-dự án theo quy tắc nghiệp vụ. Một nhân viên có thể là `Developer` trong dự án này và `Reviewer` trong dự án khác. Nếu đặt `Role` trong `Employee`, mô hình sẽ không diễn tả được sự khác biệt theo từng lần phân công.

Một cách kiểm tra là đặt câu hỏi:

- Nếu giữ nhân viên cố định nhưng đổi dự án, giá trị thuộc tính có thể đổi không?
- Nếu giữ dự án cố định nhưng đổi nhân viên, giá trị có thể đổi không?
- Thuộc tính mô tả bản thân thực thể hay mô tả sự kiện giữa các thực thể?

Nếu thuộc tính chỉ có ý nghĩa khi biết đồng thời nhiều đối tượng tham gia, nó thường thuộc quan hệ liên kết nhiều ngôi.

## 8. Phép chọn, phép chiếu và phép kết

Đại số quan hệ cung cấp các phép toán để truy vấn và biến đổi quan hệ. Với quan hệ nhiều ngôi, các phép toán này hoạt động trên bộ và thuộc tính.

### 8.1. Phép chọn

Phép chọn `σ_condition(R)` giữ lại các bộ của `R` thỏa điều kiện:

\[
\sigma_{Term='2026A'}(Enrollment)
\]

trả về các lần đăng ký thuộc học kỳ `2026A`. Phép chọn giữ nguyên các thuộc tính và bậc của quan hệ, nhưng có thể làm số bộ giảm xuống.

### 8.2. Phép chiếu

Phép chiếu `π_attributes(R)` giữ lại các thuộc tính được chỉ định:

\[
\pi_{StudentID,CourseID}(Enrollment)
\]

trả về các cặp sinh viên-học phần. Theo mô hình quan hệ tập hợp, các bộ trùng nhau sau khi bỏ thuộc tính sẽ chỉ xuất hiện một lần.

Phép chiếu có thể làm mất thông tin. Sau khi bỏ `Term`, ta không còn biết một cặp sinh viên-học phần thuộc học kỳ nào. Vì vậy, phải kiểm tra xem thuộc tính bị bỏ có cần cho các câu hỏi hoặc ràng buộc sau này không.

### 8.3. Phép kết tự nhiên

Phép kết tự nhiên ghép các bộ từ hai quan hệ khi những thuộc tính cùng tên có giá trị bằng nhau, sau đó kết hợp các thuộc tính còn lại.

Ví dụ:

```text
Student(StudentID, StudentName)
Enrollment(StudentID, CourseID, Term, Grade)
```

Kết tự nhiên theo `StudentID` cho phép ghép thông tin sinh viên với các lần đăng ký của họ. Về mặt cấu trúc, phép kết tạo ra quan hệ mới có các thuộc tính của hai quan hệ, gộp thuộc tính nối chung.

Khi triển khai, nên nêu rõ điều kiện nối. Nếu hai thuộc tính cùng tên nhưng không cùng ý nghĩa, không nên để phép kết tự nhiên tự động ghép chúng; hãy đổi tên hoặc dùng điều kiện nối tường minh.

## 9. Phân rã quan hệ nhiều ngôi và nguy cơ tạo bộ giả

Đôi khi ta muốn tách một quan hệ nhiều ngôi thành các quan hệ nhỏ hơn để tổ chức dữ liệu. Việc tách này gọi là **phân rã quan hệ**. Phân rã tốt cần bảo đảm có thể khôi phục chính xác quan hệ ban đầu bằng phép kết, đồng thời giữ được các ràng buộc quan trọng.

Nếu chỉ lưu các quan hệ nhị nguyên được chiếu ra từ một quan hệ tam nguyên, ta có thể mất thông tin về bộ ba ban đầu.

### Ví dụ: không thể luôn thay quan hệ tam nguyên bằng ba quan hệ nhị nguyên

Xét quan hệ:

\[
R(Supplier,Part,Project)
\]

với thể hiện:

| Supplier | Part | Project |
|---|---|---|
| `S1` | `P1` | `J1` |
| `S1` | `P2` | `J2` |
| `S2` | `P1` | `J2` |
| `S2` | `P2` | `J1` |

Lấy các phép chiếu từng cặp:

\[
R_{SP}=\pi_{Supplier,Part}(R),
\]

\[
R_{SJ}=\pi_{Supplier,Project}(R),
\]

\[
R_{PJ}=\pi_{Part,Project}(R).
\]

Trong ví dụ này, mỗi phép chiếu chứa đủ bốn cặp kết hợp giữa hai giá trị của hai thuộc tính. Khi kết tự nhiên cả ba phép chiếu, bộ `(S1,P1,J2)` xuất hiện vì:

- `(S1,P1)` có trong `R_SP`.
- `(S1,J2)` có trong `R_SJ`.
- `(P1,J2)` có trong `R_PJ`.

Nhưng `(S1,P1,J2)` không có trong quan hệ ban đầu `R`. Đây là **bộ giả** (*spurious tuple*): bộ được tạo ra khi kết các quan hệ đã phân rã nhưng không tương ứng với sự kiện nào trong dữ liệu gốc.

Vì vậy, các phép chiếu nhị nguyên riêng lẻ không phải lúc nào cũng đủ để khôi phục một quan hệ tam nguyên. Phân rã phải được kiểm tra tính **không mất mát thông tin** (*lossless join*) theo lược đồ và các ràng buộc đã cho.

## 10. Phân rã không mất mát và bảo toàn phụ thuộc

Một phân rã `R` thành các lược đồ nhỏ hơn được gọi là **không mất mát** nếu với mọi thể hiện hợp lệ của `R`, kết tự nhiên các phép chiếu lên các lược đồ con khôi phục chính xác thể hiện ban đầu, không mất bộ và không sinh bộ giả.

Với phân rã thành hai lược đồ `R₁` và `R₂`, ta thường kiểm tra điều kiện dựa trên giao thuộc tính và phụ thuộc hàm. Một điều kiện đủ quen thuộc là giao `R₁ ∩ R₂` xác định toàn bộ thuộc tính của `R₁` hoặc toàn bộ thuộc tính của `R₂` theo bao đóng phụ thuộc hàm (tức giao là siêu khóa của ít nhất một lược đồ con). Khi điều kiện này thỏa, phép phân rã hai phần là không mất mát.

Một tiêu chí khác là **bảo toàn phụ thuộc**: các phụ thuộc hàm ban đầu có thể được kiểm tra bằng cách xét các quan hệ con mà không cần kết tất cả chúng lại. Một phân rã có thể không mất mát nhưng không bảo toàn mọi phụ thuộc một cách trực tiếp; ngược lại, chỉ bảo toàn phụ thuộc chưa bảo đảm không mất mát.

Khi thiết kế lược đồ, cần cân nhắc cả hai mục tiêu:

- Không mất mát: kết các quan hệ con phải khôi phục đúng dữ liệu gốc.
- Bảo toàn phụ thuộc: các ràng buộc cần thiết vẫn kiểm tra được trong những quan hệ con.

Không nên phân rã chỉ vì muốn mỗi bảng có ít cột hơn. Cần dựa trên khóa, phụ thuộc hàm, ý nghĩa nghiệp vụ và kiểm tra phép kết khôi phục.

## 11. Quan hệ toán học và bảng trong SQL

Mô hình quan hệ lý thuyết xem một quan hệ là tập hợp các bộ. Trong SQL thực tế, có một số khác biệt cần lưu ý:

| Mô hình quan hệ toán học | Hành vi thường gặp trong SQL |
|---|---|
| Quan hệ là tập hợp, không có bộ trùng | Truy vấn có thể trả về dòng trùng nếu không dùng `DISTINCT` |
| Bộ không có thứ tự | Kết quả không có thứ tự được bảo đảm nếu thiếu `ORDER BY` |
| Mỗi thuộc tính có một giá trị thuộc miền xác định | SQL có thể dùng `NULL` để biểu diễn giá trị thiếu hoặc chưa biết |
| So sánh chân trị theo logic cổ điển | Điều kiện có `NULL` có thể tạo ra giá trị `UNKNOWN` trong logic ba giá trị của SQL |

Khóa chính trong SQL thường vừa xác định tính duy nhất vừa không cho phép `NULL` ở các cột khóa. Khóa ngoại thể hiện ràng buộc tham chiếu giữa các quan hệ. Tuy nhiên, việc có khóa chính không tự mô tả hết các ràng buộc nghiệp vụ; cần bổ sung `CHECK`, `UNIQUE`, khóa ngoại hoặc cơ chế kiểm tra phù hợp.

Ví dụ lược đồ triển khai:

```sql
CREATE TABLE Enrollment (
    StudentID VARCHAR(20) NOT NULL,
    CourseID  VARCHAR(20) NOT NULL,
    Term      VARCHAR(12) NOT NULL,
    Grade     DECIMAL(4, 2),
    PRIMARY KEY (StudentID, CourseID, Term),
    FOREIGN KEY (StudentID) REFERENCES Student(StudentID),
    FOREIGN KEY (CourseID) REFERENCES Course(CourseID)
);
```

Khóa chính ghép ở đây phản ánh giả thiết nghiệp vụ rằng mỗi sinh viên có tối đa một bản ghi đăng ký cho một học phần trong một học kỳ. Nếu quy tắc thực tế khác, lược đồ và khóa phải được điều chỉnh tương ứng. `Grade` được phép `NULL` trong ví dụ vì điểm có thể chưa được ghi nhận; việc này là lựa chọn thiết kế, không phải đặc tính bắt buộc của quan hệ toán học.

## 12. Những lỗi thường gặp khi mô hình hóa quan hệ nhiều ngôi

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Chỉ lưu các cặp đối tượng dù sự kiện phụ thuộc vào ba đối tượng | Mất thông tin về tổ hợp thực sự | Biểu diễn sự kiện bằng quan hệ nhiều ngôi |
| Đưa thuộc tính của mối liên hệ vào một thực thể riêng | Không biểu diễn được giá trị thay đổi theo từng liên kết | Đặt thuộc tính vào quan hệ liên kết thích hợp |
| Chọn khóa chỉ dựa trên dữ liệu mẫu | Có thể không bảo đảm duy nhất khi dữ liệu mới xuất hiện | Suy ra khóa từ quy tắc nghiệp vụ và phụ thuộc hàm |
| Tách quan hệ mà không kiểm tra kết tự nhiên | Có thể mất bộ hoặc sinh bộ giả | Kiểm tra tính không mất mát của phân rã |
| Nhầm lược đồ với thể hiện | Coi các giá trị hiện tại là quy tắc cấu trúc cố định | Tách cấu trúc thuộc tính khỏi các bộ dữ liệu cụ thể |
| Giả định bảng SQL tự có ngữ nghĩa tập hợp | Có thể bỏ sót dòng trùng, thứ tự và `NULL` | Nêu rõ khóa, `DISTINCT`, `ORDER BY` và cách xử lý giá trị thiếu |
| Dùng phép kết tự nhiên trên thuộc tính trùng tên không cùng nghĩa | Tạo điều kiện nối sai | Đổi tên thuộc tính hoặc chỉ định điều kiện nối tường minh |

## 13. Quy trình thiết kế và kiểm tra quan hệ nhiều ngôi

Khi chuyển một yêu cầu nghiệp vụ thành mô hình dữ liệu, hãy thực hiện:

1. **Xác định sự kiện:** viết thành một câu mô tả một bộ đại diện cho điều gì.
2. **Liệt kê các vai trò tham gia:** xác định các loại đối tượng và miền giá trị của từng vị trí.
3. **Xác định thuộc tính của sự kiện:** phân biệt thuộc tính của thực thể với thuộc tính của mối liên hệ.
4. **Xác lập khóa:** viết rõ tổ hợp thuộc tính nào xác định duy nhất một sự kiện, dựa trên quy tắc nghiệp vụ.
5. **Nêu ràng buộc:** miền, tham chiếu, duy nhất, phụ thuộc hàm và điều kiện nghiệp vụ.
6. **Kiểm tra câu hỏi cần truy vấn:** xác định các phép chọn, chiếu, kết có giữ đủ thông tin cần thiết không.
7. **Đánh giá phân rã:** nếu tách quan hệ, kiểm tra tính không mất mát và bảo toàn phụ thuộc.
8. **Đối chiếu với hệ quản trị:** quyết định cách biểu diễn khóa, giá trị thiếu, dòng trùng và thứ tự kết quả trong SQL.

Trước khi hoàn tất, hãy tự hỏi:

- Một bộ có diễn tả trọn vẹn một sự kiện không?
- Mỗi vị trí có miền và ý nghĩa rõ ràng không?
- Thuộc tính nào mô tả mối liên hệ thay vì mô tả riêng một thực thể?
- Khóa có đúng theo quy tắc nghiệp vụ trong mọi trường hợp không?
- Phép phân rã có thể sinh ra tổ hợp không tồn tại trong dữ liệu ban đầu không?
- Mô hình SQL có xử lý rõ `NULL`, trùng lặp và tham chiếu không?

## 14. Ghi nhớ

- Quan hệ `n` ngôi là tập con của tích Descartes `A₁ × ... × Aₙ`; mỗi bộ có đúng `n` thành phần theo thứ tự đã xác định.
- Quan hệ nhiều ngôi biểu diễn một sự kiện mà ý nghĩa phụ thuộc đồng thời vào nhiều đối tượng và thuộc tính của mối liên hệ.
- Lược đồ mô tả cấu trúc, còn thể hiện là tập các bộ dữ liệu cụ thể tuân theo cấu trúc đó.
- Khóa, phụ thuộc hàm, ràng buộc miền và ràng buộc tham chiếu xác định những thể hiện nào hợp lệ.
- Phép chọn lọc bộ, phép chiếu chọn thuộc tính và phép kết kết hợp thông tin từ nhiều quan hệ.
- Phân rã quan hệ phải được kiểm tra tính không mất mát để tránh mất thông tin hoặc tạo bộ giả.
- Mô hình quan hệ toán học là mô hình tập hợp; SQL có thể khác về dòng trùng, thứ tự và giá trị `NULL`.
