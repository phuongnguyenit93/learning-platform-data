# Giới hạn biểu đạt và nguy cơ chi phí quay lui lớn

Ngôn ngữ ràng buộc cho phép mô tả biến, miền giá trị và điều kiện mà một lời giải phải thỏa mãn. Một số ngôn ngữ còn cung cấp các mẫu có ý nghĩa cao như `allDifferent`, `cumulative`, `disjunctive`, bảng cho phép hoặc điều kiện có thể bật/tắt. Những cấu trúc này giúp mô hình gần với cách con người mô tả bài toán.

Tuy nhiên, không phải ngôn ngữ nào cũng biểu đạt được mọi mẫu nghiệp vụ một cách trực tiếp. Khi một mẫu không có sẵn, người viết có thể phải phân rã nó thành nhiều ràng buộc đơn giản. Hai cách viết có thể tương đương về mặt logic nhưng khác nhau đáng kể về khả năng suy luận của solver. Một mô hình biểu đạt yếu có thể để lại nhiều giá trị không cần thiết trong miền, khiến solver phải phân nhánh và quay lui trên một cây tìm kiếm rất lớn.

Vì vậy, cần phân biệt ba câu hỏi:

1. **Ngôn ngữ biểu đạt được gì?** Cú pháp và các cấu trúc của DSL cho phép mô tả những loại quan hệ nào?
2. **Mô hình truyền đạt được bao nhiêu cấu trúc cho solver?** Solver nhận ra được mẫu toàn cục hay chỉ thấy nhiều điều kiện rời rạc?
3. **Solver phải tìm kiếm bao nhiêu?** Lan truyền có loại được nhiều ứng viên trước khi phân nhánh không, hay phải thử nhiều tổ hợp rồi quay lui?

Một mô hình hợp lệ về cú pháp và đúng về logic vẫn có thể giải rất chậm. Bài học này tập trung vào mối liên hệ giữa khả năng biểu đạt, sức mạnh lan truyền ràng buộc và chi phí tìm kiếm.

## 1. Giới hạn biểu đạt của một ngôn ngữ ràng buộc

Mỗi DSL có một grammar và một tập cấu trúc được hỗ trợ. Một ngôn ngữ có thể biểu đạt trực tiếp miền số nguyên hữu hạn, nhưng không có cú pháp thuận tiện cho tập hợp động; ngôn ngữ khác có thể có ràng buộc toàn cục, mảng, tập hợp, hàm mục tiêu và điều kiện reification.

Một mô hình thường cần biểu đạt các nhóm cấu trúc sau:

- **Miền và kiểu:** số nguyên, Boolean, tập hữu hạn, khoảng giá trị, biến tùy chọn hoặc các kiểu dữ liệu chuyên biệt.
- **Quan hệ số học:** tổng, hiệu, bất đẳng thức, phép chia, modulo và giới hạn tài nguyên.
- **Logic:** AND, OR, NOT, điều kiện kéo theo và điều kiện có thể được biểu diễn thành biến Boolean.
- **Quan hệ giữa nhiều biến:** khác nhau, bằng nhau, thứ tự, phụ thuộc và tương thích.
- **Mẫu toàn cục:** tất cả khác nhau, tổng có giới hạn, phân bổ tài nguyên, không chồng lấn hoặc số lượng xuất hiện theo loại.
- **Mục tiêu:** tối thiểu hóa chi phí, tối đa hóa lợi ích hoặc tối ưu theo nhiều tiêu chí.

Nếu DSL không có cấu trúc phù hợp, người viết phải biểu diễn mẫu đó bằng các thành phần cơ bản. Việc phân rã có thể làm mô hình dài hơn và đôi khi làm mất thông tin mà solver cần để suy luận mạnh.

### 1.1. Cú pháp ngắn không đồng nghĩa với mô hình mạnh

Một biểu thức ngắn có thể diễn đạt một ràng buộc toàn cục. Ngược lại, một biểu thức dài có thể chỉ là tập hợp các điều kiện đôi một. Điều quyết định không chỉ là số dòng mã, mà còn là loại ràng buộc mà solver nhận được và propagator mà nó có thể áp dụng.

Ví dụ, `allDifferent(x)` nói trực tiếp rằng mọi phần tử của `x` phải khác nhau. Một nhóm điều kiện `x[i] != x[j]` cho mọi cặp chỉ thể hiện cùng yêu cầu qua nhiều ràng buộc nhị phân. Về logic, hai cách có thể tương đương; về lan truyền, chúng không nhất thiết tương đương.

### 1.2. Ngôn ngữ có thể giới hạn loại bài toán

Một solver CP có thể tập trung vào miền hữu hạn và số nguyên. Nếu bài toán cần số thực liên tục, chuỗi tùy ý, truy vấn dữ liệu hoặc suy luận trên cấu trúc đệ quy, cần kiểm tra xem DSL và solver có hỗ trợ đúng mô hình đó không.

Có thể cần chuyển một phần bài toán sang SAT, SMT, tối ưu tuyến tính, truy vấn SQL hoặc một engine khác. Việc ép một bài toán vào DSL không phù hợp thường tạo ra mô hình cồng kềnh, cần xấp xỉ hoặc phải dùng các biến phụ và giới hạn nhân tạo.

## 2. Vì sao chi phí quay lui có thể tăng rất lớn?

Solver thường kết hợp lan truyền ràng buộc với tìm kiếm. Lan truyền loại giá trị không thể tham gia vào lời giải theo mức suy luận mà solver hỗ trợ. Khi lan truyền không đủ để xác định các biến, solver chọn biến, thử giá trị hoặc nhánh, rồi tiếp tục suy luận.

Nếu một nhánh dẫn đến mâu thuẫn, solver quay lui (*backtracking*) và thử lựa chọn khác. Khi miền lớn và các ràng buộc ít loại được ứng viên, số nhánh có thể tăng rất nhanh.

Giả sử có `n` biến, mỗi biến có `d` giá trị. Nếu không có ràng buộc hữu ích để cắt tỉa, số phép gán đầy đủ có thể lên đến:

\[
d^n
\]

Với 20 biến, mỗi biến có 5 giá trị, số tổ hợp là \(5^{20}\), lớn hơn 95 nghìn tỷ. Solver thực tế không nhất thiết duyệt hết số tổ hợp đó, nhưng ví dụ cho thấy không gian tìm kiếm có thể bùng nổ.

### 2.1. Cây tìm kiếm

Mỗi nút trong cây biểu diễn một phần phép gán. Mỗi nhánh tương ứng một lựa chọn tiếp theo. Lan truyền tốt có thể loại nhiều nhánh ngay gần gốc. Lan truyền yếu khiến cây sâu và rộng hơn trước khi mâu thuẫn được phát hiện.

```text
                 Chưa gán biến
                      |
                Chọn biến X
                 /       \
              X = a      X = b
               |           |
          Lan truyền   Lan truyền
           /    \          |
        hợp lệ  mâu thuẫn  mâu thuẫn
          |        |          |
       tiếp tục  quay lui   quay lui
```

Sơ đồ chỉ minh họa một phần cây. Trong bài toán thực tế, mỗi nhánh có thể tiếp tục sinh nhiều nhánh con. Nếu mâu thuẫn chỉ xuất hiện sau khi gán gần hết biến, chi phí cho nhánh sai sẽ lớn.

### 2.2. Tính khó của bài toán không biến mất nhờ cú pháp khai báo

Nhiều bài toán CSP, SAT và tối ưu tổ hợp có trường hợp khó với độ phức tạp tăng theo hàm mũ. DSL giúp mô hình hóa và solver giúp tìm kiếm thông minh hơn, nhưng không có bảo đảm rằng mọi bài toán lớn đều giải nhanh.

Chi phí phụ thuộc vào cấu trúc ràng buộc, kích thước miền, mức lan truyền, chiến lược phân nhánh, dữ liệu đầu vào và mục tiêu cần chứng minh. Một mô hình tốt có thể giúp solver loại bỏ phần lớn không gian tìm kiếm, nhưng không thể thay đổi bản chất của một bài toán khó trong mọi trường hợp.

## 3. Ràng buộc toàn cục và cách phân rã thành ràng buộc cơ bản

Ràng buộc toàn cục (*global constraint*) mô tả một mẫu quan hệ trên nhiều biến cùng lúc. Solver có thể có propagator chuyên biệt để khai thác toàn bộ cấu trúc đó.

Nếu thay một ràng buộc toàn cục bằng nhiều ràng buộc đôi một, mô hình có thể vẫn đúng về logic nhưng khả năng lan truyền yếu hơn. Khi đó solver phải tìm kiếm để phát hiện những mâu thuẫn mà một propagator toàn cục có thể nhận ra sớm.

### 3.1. Ví dụ `allDifferent`

Giả sử có ba biến:

\[
X_1 \in \{1,2\},\quad X_2 \in \{1,2\},\quad X_3 \in \{1,2,3\}
\]

Yêu cầu cả ba biến phải nhận giá trị khác nhau.

Một mô hình có thể dùng ràng buộc toàn cục:

```minizinc
array[1..3] of var 1..3: x;
constraint all_different(x);
solve satisfy;
```

Hoặc viết thành các điều kiện đôi một:

```minizinc
constraint x[1] != x[2];
constraint x[1] != x[3];
constraint x[2] != x[3];
```

Vì `X1` và `X2` đều chỉ có thể nhận 1 hoặc 2, hai biến này phải chiếm cả hai giá trị 1 và 2. Do đó `X3` buộc phải nhận 3.

Một propagator `allDifferent` mạnh có thể phát hiện điều này bằng cách xét toàn bộ nhóm biến. Nếu chỉ áp dụng arc consistency trên từng ràng buộc đôi một, giá trị `X3 = 1` vẫn có hỗ trợ riêng lẻ từ `X1 = 2` và `X2 = 2`; tương tự với `X3 = 2`. Nhưng hai hỗ trợ đó không thể cùng tồn tại vì `X1` và `X2` phải khác nhau. Phải xét quan hệ toàn cục mới nhận ra miền của `X3` chỉ còn `{3}`.

Đây là ví dụ về khác biệt giữa tính tương đương logic và sức mạnh lan truyền. Một solver có thể áp dụng các kỹ thuật bổ sung hoặc tìm kiếm để cuối cùng suy ra cùng kết quả, nhưng propagator toàn cục thường có cơ hội phát hiện cấu trúc này sớm hơn.

### 3.2. Ràng buộc không chồng lấn trong lập lịch

Hai công việc A và B dùng chung một máy. Một cách mô tả là:

\[
start_A + duration_A \leq start_B
\quad \lor \quad
start_B + duration_B \leq start_A
\]

Với nhiều công việc, có thể viết một biểu thức OR cho từng cặp. Nếu có hàng trăm công việc, số cặp tăng theo bậc hai. Một ràng buộc toàn cục như `disjunctive` trong các ngôn ngữ CP có thể mô tả trực tiếp rằng các khoảng thời gian dùng chung tài nguyên không được chồng lấn.

Solver có thể dùng cấu trúc khoảng thời gian để suy luận thứ tự, thời điểm bắt đầu sớm nhất hoặc muộn nhất, và phát hiện xung đột giữa nhiều công việc. Khi chỉ thấy nhiều điều kiện rời rạc, khả năng khai thác cấu trúc có thể kém hơn.

### 3.3. Ràng buộc tổng công suất

Trong bài toán phân bổ tài nguyên, nhiều công việc cùng tiêu thụ một tài nguyên có giới hạn. Ràng buộc `cumulative` mô tả rằng tại mọi thời điểm, tổng mức sử dụng của các công việc đang chạy không vượt công suất.

Nếu chỉ viết các điều kiện đôi một, có thể ngăn một số cặp cùng chạy nhưng không diễn đạt đầy đủ giới hạn tổng. Ví dụ, ba công việc mỗi công việc dùng 2 đơn vị tài nguyên có thể không vi phạm từng cặp khi sức chứa là 5, nhưng cả ba cùng chạy cần 6 đơn vị và phải bị loại. Ràng buộc tổng thể diễn đạt đúng quy tắc và cho solver cơ hội suy luận trên cả nhóm.

## 4. Disjunction và điều kiện có thể bật/tắt

Nhiều bài toán có quy tắc dạng “nếu chọn phương án A thì điều kiện P phải đúng, nếu không thì điều kiện Q”. Đây là cấu trúc logic có điều kiện.

Ví dụ, nếu một công việc được giao cho máy M1 thì phải bắt đầu sau thời điểm máy sẵn sàng; nếu giao cho M2 thì phải dùng thời gian chuẩn bị khác. Mô hình cần liên kết quyết định lựa chọn với các ràng buộc tương ứng.

### 4.1. Reification

Reification biểu diễn một ràng buộc bằng biến Boolean, để chương trình có thể dùng giá trị đúng/sai của điều kiện trong các ràng buộc khác.

Ví dụ về ý tưởng:

```text
b = true  <=>  x >= 10
```

Khi `b` đúng, `x >= 10` phải đúng; khi `b` sai, điều kiện tương ứng phải không đúng nếu dùng quan hệ tương đương hai chiều. Một số DSL phân biệt reification đầy đủ với implication một chiều, nên phải đọc đúng toán tử và hợp đồng của ngôn ngữ.

### 4.2. Big-M khi DSL thiếu điều kiện trực tiếp

Trong mô hình số nguyên hỗn hợp, điều kiện có thể được mã hóa bằng một hằng số lớn `M`. Ví dụ, để biểu diễn `b = 1` kéo theo `x >= 10`, có thể dùng một bất đẳng thức dạng:

\[
x \geq 10 - M(1-b)
\]

Khi `b = 1`, điều kiện trở thành `x >= 10`; khi `b = 0`, điều kiện được nới lỏng bởi `M`.

Nếu `M` quá lớn, mô hình có thể yếu về mặt relaxation và làm solver khó tìm kiếm hoặc chứng minh tối ưu. Nếu `M` quá nhỏ, mô hình có thể loại nhầm lời giải hợp lệ. Cần suy ra cận chặt từ miền biến, hoặc dùng reified constraint/indicator constraint nếu solver hỗ trợ.

### 4.3. OR có thể làm tăng nhánh tìm kiếm

Ràng buộc dạng `A OR B` tạo ra nhiều khả năng cần xem xét. Nếu solver không thể suy luận đủ trước khi chọn nhánh, nó có thể phải thử A rồi B, hoặc phân nhánh trên biến điều khiển. Nhiều disjunction lồng nhau có thể tạo ra một cây tìm kiếm rất lớn.

Hãy kiểm tra xem các nhánh có thật sự cần thiết không, có thể loại bỏ bằng miền hoặc điều kiện khác không, và liệu DSL có cấu trúc chuyên biệt để biểu đạt mẫu đó không.

## 5. Bảng ràng buộc và mô hình hóa theo mẫu

Một số quan hệ có thể biểu đạt bằng bảng các tổ hợp hợp lệ (*table constraint*). Ví dụ, một máy chỉ chấp nhận một số cặp loại công việc và loại công cụ nhất định.

Nếu liệt kê bảng hợp lệ, mô hình có thể rất rõ khi số tổ hợp nhỏ. Nhưng bảng có thể phình to khi số biến và miền tăng. Khi đó, một công thức có cấu trúc hoặc ràng buộc toàn cục có thể gọn và dễ lan truyền hơn.

Ngược lại, nếu quan hệ nghiệp vụ thực sự là một tập hữu hạn các tổ hợp được phép, bảng có thể diễn đạt chính xác và dễ kiểm tra hơn một công thức logic dài. Không có một hình thức luôn tốt nhất; hãy chọn hình thức vừa giữ đúng ngữ nghĩa vừa giúp solver khai thác cấu trúc.

## 6. Đối xứng làm solver lặp lại những trường hợp tương đương

Một mô hình có thể có nhiều biến hoặc tài nguyên hoán đổi cho nhau mà không làm thay đổi chất lượng lời giải. Ví dụ, ba máy chủ giống hệt nhau nhận các công việc giống nhau; hoán đổi tên máy chủ có thể tạo ra một phép gán khác về hình thức nhưng tương đương về nghiệp vụ.

Nếu solver không nhận ra tính đối xứng, nó có thể khám phá nhiều nhánh chỉ khác nhau ở cách hoán đổi các đối tượng tương đương.

### 6.1. Ví dụ đối xứng giữa các máy giống nhau

Giả sử có ba máy giống nhau và các biến `load[1]`, `load[2]`, `load[3]` biểu diễn tổng tải. Nếu nhãn máy không có ý nghĩa nghiệp vụ và mục tiêu chỉ phụ thuộc vào các tải, các hoán vị của cùng bộ tải là tương đương.

Có thể phá đối xứng bằng cách áp đặt một thứ tự chuẩn, chẳng hạn:

\[
load_1 \geq load_2 \geq load_3
\]

Điều kiện này giữ lại một cách sắp xếp đại diện cho các hoán vị có cùng bộ tải. Nó có thể giảm số nhánh mà solver cần xét.

### 6.2. Chỉ phá đối xứng khi các đối tượng thực sự tương đương

Nếu máy 1 nhanh hơn máy 2, hoặc nhân viên có kỹ năng và chi phí khác nhau, việc hoán đổi nhãn không còn bảo toàn ý nghĩa. Thêm ràng buộc đối xứng không hợp lệ có thể loại mất lời giải tối ưu hoặc lời giải duy nhất cần tìm.

Trước khi thêm symmetry-breaking constraint, cần chứng minh rằng mọi phép hoán vị bị loại đều tương đương theo các ràng buộc và hàm mục tiêu của bài toán.

## 7. Chiến lược phân nhánh có thể làm chi phí khác biệt lớn

Khi lan truyền chưa giải quyết hết mô hình, solver cần quyết định biến nào và giá trị nào được thử tiếp theo. Cùng một mô hình có thể được giải nhanh hoặc chậm tùy heuristic và chiến lược tìm kiếm.

### 7.1. Fail-first và MRV

Chiến lược *fail-first* cố gắng chọn quyết định dễ bộc lộ mâu thuẫn sớm. MRV (*Minimum Remaining Values*) chọn biến chưa gán có ít giá trị hợp lệ nhất. Nếu biến đó không có giá trị, nhánh bị loại ngay; nếu chỉ có một vài giá trị, lựa chọn bị giới hạn sớm.

### 7.2. Degree heuristic

Ưu tiên biến liên quan đến nhiều ràng buộc chưa được giải quyết có thể giúp một phép gán lan truyền ảnh hưởng rộng hơn. Tuy nhiên, số ràng buộc liên quan không phải lúc nào cũng phản ánh chính xác mức độ hữu ích; cần xem thống kê của solver.

### 7.3. Least Constraining Value

Khi chọn giá trị, có thể ưu tiên giá trị loại bỏ ít lựa chọn nhất ở các biến khác. Cách này thường hữu ích khi mục tiêu là nhanh chóng tìm một nghiệm khả thi. Với bài toán tối ưu, thứ tự giá trị tốt còn phụ thuộc mục tiêu và khả năng tạo cận.

### 7.4. Học từ xung đột và restart

Một số solver SAT/CP-SAT có thể ghi nhớ thông tin từ xung đột để tránh lặp lại các nhánh tương tự. Restart khởi động lại quá trình tìm kiếm sau một giai đoạn, nhưng vẫn giữ thông tin học được. Những kỹ thuật này giúp giảm tìm kiếm lặp lại trong nhiều bài toán, song không bảo đảm cải thiện mọi mô hình.

Các heuristic và tham số tìm kiếm thường là chi tiết thực thi. Chúng có thể thay đổi thứ tự tìm thấy nghiệm và thời gian chạy; nếu solver hoàn chỉnh và chạy đến kết luận, chúng không được làm thay đổi tập nghiệm hợp lệ.

## 8. Mô hình đúng nhưng lan truyền yếu

Một mô hình có thể đúng về logic nhưng để lại quá nhiều giá trị trong miền sau khi lan truyền. Điều này thường xảy ra khi:

- Dùng các ràng buộc cục bộ trong khi bài toán có quan hệ toàn cục.
- Thiếu cận trên hoặc cận dưới có thể suy ra từ nghiệp vụ.
- Dùng OR hoặc implication lồng nhau mà solver khó lan truyền.
- Dùng Big-M quá lỏng.
- Biểu diễn cùng một khái niệm qua nhiều biến nhưng thiếu ràng buộc liên kết (*channeling constraints*).
- Đưa vào biến và tổ hợp không cần thiết.

### 8.1. Ràng buộc suy ra có thể giúp lan truyền

Một ràng buộc suy ra (*redundant constraint*) là điều kiện đã là hệ quả logic của các ràng buộc khác. Nó không thay đổi tập nghiệm, nhưng đôi khi cung cấp thêm thông tin để solver loại nhánh sớm.

Ví dụ, nếu mô hình đã quy định `x` và `y` đều không âm, cùng `x + y <= 10`, ta có thể suy ra `x <= 10` và `y <= 10`. Thêm các cận này có thể giúp solver hoặc bộ chuyển đổi mô hình xử lý miền hiệu quả hơn, tùy hệ thống.

Không nên thêm ràng buộc suy ra một cách tùy tiện. Chúng cần thật sự là hệ quả của mô hình, nếu không có thể làm thay đổi tập nghiệm và khiến bài toán sai.

### 8.2. Channeling giữa các cách biểu diễn

Một quyết định có thể được biểu diễn bằng biến số nguyên chỉ mã máy, đồng thời bằng các biến Boolean `assignedToMachine[i]`. Nếu dùng cả hai biểu diễn, cần ràng buộc liên kết chúng chặt chẽ.

Nếu thiếu channeling, solver có thể gán hai nhóm biến theo những cách không nhất quán hoặc phải tìm kiếm trên không gian lớn hơn. Nếu channeling đúng, thông tin từ một biểu diễn có thể lan truyền sang biểu diễn kia.

## 9. Không nên nhầm giới hạn biểu đạt với giới hạn của solver

Một mô hình khó giải có thể xuất phát từ nhiều nguyên nhân khác nhau:

| Nguyên nhân | Biểu hiện | Hướng xử lý |
| --- | --- | --- |
| DSL thiếu cấu trúc phù hợp | Phải viết nhiều điều kiện cơ bản để mô tả một mẫu toàn cục | Dùng global constraint, extension hoặc DSL khác nếu có. |
| Mô hình hóa yếu | Miền rộng, thiếu cận hoặc thiếu quan hệ liên kết | Cải thiện miền, thêm hệ quả logic đã chứng minh. |
| Đối xứng lớn | Nhiều lời giải chỉ khác hoán vị đối tượng tương đương | Thêm ràng buộc phá đối xứng hợp lệ. |
| Heuristic chưa phù hợp | Solver phân nhánh vào biến ít tác động hoặc giá trị bất lợi | Thử chiến lược biến/giá trị và xem thống kê. |
| Bài toán vốn khó | Nhiều ràng buộc tương tác, cần chứng minh tối ưu | Đánh giá solver khác, cận, decomposition hoặc giới hạn mục tiêu. |
| Mô hình sai hoặc thiếu | Solver tìm được phương án không đúng nghiệp vụ | Sửa đặc tả và kiểm tra nghiệm độc lập. |

Đổi solver có thể giúp, nhưng không nên dùng nó để che một mô hình sai hoặc một cách biểu diễn làm mất cấu trúc quan trọng.

## 10. Ví dụ so sánh hai cách biểu đạt trong MiniZinc

Giả sử cần gán bốn công việc vào bốn vị trí, mỗi vị trí chỉ được dùng một lần.

Cách dùng ràng buộc toàn cục:

```minizinc
array[1..4] of var 1..4: position;

constraint all_different(position);

solve satisfy;
```

Cách phân rã thành các điều kiện đôi một:

```minizinc
array[1..4] of var 1..4: position;

constraint forall(i, j in 1..4 where i < j)(
    position[i] != position[j]
);

solve satisfy;
```

Hai mô hình diễn đạt cùng điều kiện hoán vị. Mô hình thứ nhất cho solver biết đây là mẫu `allDifferent`. Mô hình thứ hai cung cấp một tập ràng buộc nhị phân. Solver MiniZinc có thể có cách biên dịch hoặc tối ưu khác nhau tùy backend; không nên giả định rằng hai mô hình luôn có hiệu năng khác nhau theo một tỷ lệ cố định.

Để so sánh, hãy chạy cùng dữ liệu, cùng solver và giới hạn tài nguyên; ghi nhận thời gian, số node/nhánh, số xung đột và trạng thái. Kết quả đo mới cho biết cách nào phù hợp hơn trong trường hợp cụ thể.

## 11. Cách giảm nguy cơ quay lui lớn

Một quy trình cải thiện mô hình nên bắt đầu từ cấu trúc bài toán, rồi mới đến tinh chỉnh tìm kiếm.

### 11.1. Chọn biến và miền sát với quyết định thực tế

Tránh tạo biến cho mọi tổ hợp có thể nếu một biến quyết định đơn giản hơn đã đủ. Thu hẹp miền bằng dữ liệu nghiệp vụ đã được xác nhận, không để solver thử những giá trị chắc chắn không hợp lệ.

### 11.2. Ưu tiên mẫu toàn cục khi solver hỗ trợ

Tìm hiểu thư viện ràng buộc có hỗ trợ `allDifferent`, `cumulative`, `disjunctive`, `element`, `table` hoặc cardinality không. Những cấu trúc này có thể giúp solver dùng propagator chuyên biệt.

### 11.3. Biểu đạt rõ logic và điều kiện kích hoạt

Nếu DSL có reification hoặc indicator constraint, cân nhắc dùng chúng thay cho mã hóa Big-M lỏng. Nếu phải dùng Big-M, suy ra hằng số nhỏ nhất vẫn hợp lệ từ cận biến.

### 11.4. Loại bỏ đối xứng có chứng minh

Xác định các biến hoặc tài nguyên thật sự hoán đổi được. Thêm một thứ tự chuẩn hoặc điều kiện đại diện để tránh duyệt mọi hoán vị tương đương. Kiểm tra rằng ràng buộc phá đối xứng không loại mất lời giải có ý nghĩa.

### 11.5. Bổ sung ràng buộc suy ra và channeling

Thêm cận hoặc quan hệ liên kết khi chúng là hệ quả logic và giúp lan truyền. Đo tác động vì ràng buộc bổ sung cũng có chi phí xử lý.

### 11.6. Chọn chiến lược tìm kiếm sau khi mô hình đã đúng

Thử MRV, degree, least-constraining value, search annotation hoặc chiến lược riêng của solver. Theo dõi thống kê thay vì chỉ nhìn thời gian tổng thể.

### 11.7. Tách bài toán nếu cấu trúc cho phép

Nếu các nhóm biến chỉ liên kết qua một số ít điều kiện, có thể xem xét decomposition, giải theo giai đoạn hoặc tối ưu một phần. Nhưng cần chứng minh cách tách không làm mất lời giải toàn cục hoặc làm sai mục tiêu.

## 12. Đo lường thay vì đoán

Hiệu năng solver phụ thuộc dữ liệu và phiên bản engine. Một thay đổi có vẻ hợp lý về lý thuyết có thể không cải thiện trong mô hình cụ thể.

Khi so sánh các cách biểu đạt, hãy ghi lại:

- Số biến và tổng kích thước miền.
- Số lượng và loại ràng buộc, đặc biệt global constraint và disjunction.
- Thời gian tạo mô hình và thời gian solver chạy.
- Số node hoặc quyết định phân nhánh, số lần quay lui và số xung đột nếu solver cung cấp.
- Trạng thái `FEASIBLE`, `OPTIMAL`, `INFEASIBLE`, `UNKNOWN` hoặc trạng thái tương đương.
- Chất lượng lời giải và optimality gap với bài toán tối ưu.
- Phiên bản solver, cấu hình, seed và giới hạn thời gian/bộ nhớ.

Nên dùng nhiều bộ dữ liệu đại diện: trường hợp nhỏ để kiểm tra tính đúng, trường hợp thường gặp để đánh giá hiệu năng và trường hợp khó để phát hiện sự bùng nổ tìm kiếm. Một lần chạy nhanh không chứng minh mô hình sẽ nhanh với mọi dữ liệu.

## 13. Kiểm thử tính đúng khi thay đổi cách biểu đạt

Tối ưu mô hình có thể vô tình làm thay đổi tập nghiệm. Mỗi thay đổi cần được kiểm chứng theo ngữ nghĩa.

1. Xác định tập nghiệm hoặc thuộc tính mà mô hình cũ cam kết.
2. Viết bộ kiểm tra độc lập để xác nhận miền và mọi ràng buộc nghiệp vụ.
3. Với mô hình nhỏ, liệt kê brute-force để so sánh tập nghiệm.
4. Khi dùng ràng buộc suy ra, chứng minh nó là hệ quả của các điều kiện hiện có.
5. Khi phá đối xứng, xác nhận mỗi lớp nghiệm tương đương vẫn có ít nhất một đại diện được giữ lại.
6. Với tối ưu, kiểm tra riêng tính khả thi và trạng thái chứng minh tối ưu.
7. Với timeout, không chuyển `UNKNOWN` thành kết luận vô nghiệm.

Đặc biệt, hãy kiểm tra các trường hợp miền rỗng, nhiều nghiệm, dữ liệu biên và dữ liệu tạo ra nhiều nhánh. Tối ưu hiệu năng không có giá trị nếu làm mất lời giải hợp lệ.

## 14. Những hiểu lầm thường gặp

| Hiểu lầm | Cách hiểu chính xác hơn |
| --- | --- |
| Hai mô hình tương đương logic thì có hiệu năng như nhau. | Propagator và mức lan truyền có thể khác nhau đáng kể. |
| Nhiều ràng buộc đôi một luôn thay thế tốt ràng buộc toàn cục. | Phân rã có thể làm mất sức mạnh suy luận trên toàn nhóm. |
| Cây tìm kiếm lớn chỉ do solver yếu. | Mô hình, miền, đối xứng, disjunction và độ khó vốn có đều ảnh hưởng. |
| Cứ thêm nhiều ràng buộc là solver nhanh hơn. | Chỉ ràng buộc đúng và hữu ích mới có thể giúp; ràng buộc dư thừa cũng có chi phí. |
| Big-M càng lớn càng an toàn. | M quá lớn có thể làm relaxation yếu; M quá nhỏ có thể loại nghiệm hợp lệ. |
| Phá đối xứng luôn an toàn. | Chỉ hợp lệ khi các đối tượng thực sự tương đương theo toàn bộ mô hình và mục tiêu. |
| Có nghiệm đầu tiên nghĩa là đã tối ưu. | Cần phân biệt nghiệm khả thi với chứng minh tối ưu. |
| Đổi heuristic có thể sửa mô hình sai. | Heuristic chỉ thay đổi tìm kiếm; phải sửa đặc tả nếu mô hình thiếu hoặc sai điều kiện. |

## 15. Quy trình đánh giá một mô hình có nguy cơ quay lui lớn

Khi solver chạy chậm hoặc thường xuyên timeout, hãy đi theo trình tự:

1. **Xác nhận ngữ nghĩa:** mô hình có đúng và đầy đủ so với yêu cầu nghiệp vụ không?
2. **Kiểm tra grammar và khả năng biểu đạt:** DSL có cấu trúc chuyên biệt cho mẫu đang mô tả không?
3. **Tìm điểm phân rã yếu:** global constraint có bị viết thành nhiều điều kiện cục bộ không?
4. **Xem miền và cận:** có giá trị nào chắc chắn không hợp lệ nhưng vẫn nằm trong miền không?
5. **Tìm đối xứng:** có nhiều phép gán chỉ khác hoán vị đối tượng tương đương không?
6. **Xem thống kê tìm kiếm:** solver phân nhánh ở đâu, quay lui vì ràng buộc nào, có nhiều xung đột lặp lại không?
7. **Thử cải thiện có kiểm soát:** thay một cách biểu đạt, thêm ràng buộc suy ra đã chứng minh hoặc đổi heuristic.
8. **So sánh trên cùng dữ liệu và giới hạn:** đo hiệu năng đồng thời xác nhận tập nghiệm và chất lượng kết quả.

## Kết luận

Giới hạn biểu đạt của DSL có thể buộc người viết phân rã một mẫu nghiệp vụ thành nhiều ràng buộc cơ bản. Dù cách phân rã có thể tương đương về logic, nó có thể làm solver mất thông tin toàn cục và lan truyền yếu hơn. Khi đó, nhiều giá trị chỉ bị loại sau khi đã phân nhánh, khiến chi phí quay lui tăng mạnh.

Để kiểm soát rủi ro này, hãy chọn cấu trúc ràng buộc sát với bài toán, ưu tiên global constraint khi phù hợp, thu hẹp miền bằng dữ liệu chắc chắn, xử lý đối xứng có chứng minh và theo dõi thống kê tìm kiếm. Mọi tối ưu hóa cần được kiểm tra lại về tập nghiệm và mục tiêu. Mô hình tốt vừa diễn đạt đúng nghiệp vụ vừa giúp solver suy luận hiệu quả, nhưng không loại bỏ giới hạn tính toán vốn có của bài toán.
