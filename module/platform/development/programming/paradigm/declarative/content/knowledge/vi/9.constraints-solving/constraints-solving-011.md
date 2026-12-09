# Khi nào mô hình ràng buộc phù hợp hơn tự viết thuật toán thử mọi khả năng?

Khi một bài toán có nhiều lựa chọn kết hợp với nhau, cách đầu tiên thường nghĩ tới là viết vòng lặp để thử từng phương án rồi loại phương án không hợp lệ. Cách này dễ hiểu với không gian nhỏ. Nhưng khi số biến, miền giá trị và điều kiện tương tác tăng lên, số phương án có thể bùng nổ rất nhanh. Mã thử mọi khả năng cũng dễ trở thành một tập vòng lặp lồng nhau khó sửa mỗi khi nghiệp vụ thêm hoặc đổi một quy tắc.

Mô hình ràng buộc (constraint modeling) phù hợp khi ta có thể mô tả bài toán bằng **biến, miền giá trị, điều kiện bắt buộc và mục tiêu cần tối ưu**. Solver nhận mô hình rồi dùng các kỹ thuật như lan truyền ràng buộc, tìm kiếm có hướng dẫn, phân nhánh, quay lui và cắt tỉa để tìm lời giải. Người viết tập trung mô tả điều gì làm một phương án hợp lệ; solver đảm nhiệm phần lớn chiến lược tìm kiếm.

Điều đó không có nghĩa solver luôn nhanh hơn hoặc không phải thử nghiệm. Nhiều solver vẫn dùng tìm kiếm và quay lui ở bên trong, nhưng kết hợp chúng với lan truyền ràng buộc, heuristic, học từ xung đột và các thuật toán chuyên biệt. Quyết định nên dựa trên hình dạng bài toán, độ phức tạp quy tắc, yêu cầu tối ưu, khả năng giải thích và chi phí vận hành.

## 1. Vì sao thử mọi khả năng nhanh chóng trở nên khó?

### Không gian tìm kiếm tăng theo cấp số nhân

Giả sử có n công việc và mỗi công việc được giao cho một trong m nhân viên. Nếu chưa xét ràng buộc, số cách phân công là:

\[
m^n
\]

Với 8 công việc và 4 nhân viên, có \(4^8 = 65.536\) cách gán. Với 20 công việc và 8 nhân viên, số cách là \(8^{20}\), lớn đến mức không thể duyệt trực tiếp trong một ứng dụng thông thường.

Một bài toán lập lịch còn có thể chọn thời điểm bắt đầu, máy thực thi, ca làm, tuyến đường hoặc thứ tự công việc. Nếu mỗi công việc có nhiều lựa chọn độc lập, tích số lựa chọn tăng rất nhanh. Thêm một vài biến có vẻ nhỏ vào mô hình có thể làm không gian tìm kiếm lớn lên nhiều bậc.

### Vòng lặp lồng nhau trộn lẫn mô hình và thuật toán

Ví dụ phân công ba công việc cho ba nhân viên:

~~~java
for (int a = 0; a < employees.size(); a++) {
    for (int b = 0; b < employees.size(); b++) {
        for (int c = 0; c < employees.size(); c++) {
            if (a == b || b == c || a == c) {
                continue;
            }
            // Kiểm tra kỹ năng, lịch trùng, tải công việc và chi phí...
        }
    }
}
~~~

Đoạn mã gắn số lượng công việc vào số vòng lặp. Nếu đổi từ ba công việc thành hai mươi công việc, ta phải thay cấu trúc thuật toán. Khi thêm quy tắc như “nhân viên A chỉ làm ca sáng”, “mỗi người tối đa ba ca” hoặc “hai công việc này không được giao cùng người”, các điều kiện lại được thêm vào những vị trí khác nhau trong mã.

Đặc biệt, điều kiện phụ thuộc lẫn nhau khiến ta khó biết khi nào có thể loại một nhánh sớm. Một chương trình thử hết mọi tổ hợp chỉ kiểm tra tính hợp lệ sau khi tạo xong phương án có thể lãng phí phần lớn công việc.

### Tìm một lời giải khác với tìm lời giải tối ưu

Nếu chỉ cần một lịch hợp lệ, có thể dừng ngay khi tìm thấy. Nhưng nếu cần lịch có chi phí thấp nhất, ít giờ tăng ca nhất hoặc công bằng nhất, thuật toán phải so sánh nhiều phương án và chứng minh không có phương án tốt hơn (hoặc báo giới hạn nếu chưa chứng minh được).

Một vòng lặp brute force có thể tính điểm từng phương án, nhưng số phương án lớn làm cách này không khả thi. Constraint optimization cho phép mô tả cả điều kiện hợp lệ và hàm mục tiêu để solver tìm kiếm, dùng cận và cắt bỏ nhánh không thể cải thiện nghiệm tốt nhất hiện tại.

## 2. Bài toán có thể mô hình hóa bằng ràng buộc là gì?

Một bài toán thỏa mãn ràng buộc (Constraint Satisfaction Problem — CSP) thường được biểu diễn bằng bộ ba:

\[
CSP = (X, D, C)
\]

Trong đó:

- **Biến (variables) X:** các quyết định chưa biết, như công việc giao cho ai, thời điểm bắt đầu hoặc màu của một vùng.
- **Miền giá trị (domains) D:** các giá trị hợp lệ mà mỗi biến có thể nhận.
- **Ràng buộc (constraints) C:** điều kiện mà các giá trị được gán phải thỏa mãn.

Một lời giải là phép gán giá trị cho các biến sao cho mọi ràng buộc bắt buộc đều đúng. Nếu bài toán còn yêu cầu tối ưu, ta có thêm hàm mục tiêu và thường gọi là Constraint Optimization Problem (COP).

### Ví dụ: phân công ca trực

Giả sử cần phân công nhân viên cho bốn ca. Mỗi ca cần đúng một người. Có ba nhân viên, mỗi người có kỹ năng và giới hạn số ca khác nhau. Hai ca có thể trùng giờ, và một nhân viên không được nhận hai ca trùng nhau.

Ta có thể mô hình hóa:

- Biến **worker[s]**: nhân viên được giao cho ca **s**.
- Miền **worker[s]**: các nhân viên có thể nhận ca đó.
- Ràng buộc kỹ năng: người được giao phải có kỹ năng cần thiết.
- Ràng buộc tải: mỗi nhân viên không vượt quá số ca tối đa.
- Ràng buộc trùng giờ: một người không nhận hai ca giao nhau.
- Mục tiêu mềm: giảm chi phí, giờ tăng ca hoặc mức độ lệch giữa số ca của các nhân viên.

Ta không cần viết một vòng lặp riêng cho từng ca. Mô hình mô tả quan hệ giữa các quyết định; solver tìm một phép gán thỏa tất cả điều kiện.

### Ràng buộc cứng và mục tiêu mềm

Phân biệt rõ hai nhóm:

- **Ràng buộc cứng (hard constraints):** bắt buộc phải đúng. Ví dụ một nhân viên không thể có mặt ở hai địa điểm cùng thời điểm.
- **Ràng buộc mềm (soft constraints):** mong muốn được đáp ứng khi có thể, thường được biểu diễn thành điểm phạt hoặc mục tiêu tối ưu. Ví dụ ưu tiên ca gần nhà, hạn chế đổi ca hoặc cân bằng số giờ làm.

Không nên đưa một yêu cầu bắt buộc vào hàm mục tiêu với trọng số nhỏ rồi cho phép solver vi phạm nó. Nếu điều kiện là tuyệt đối, hãy mô hình hóa thành ràng buộc cứng. Chỉ những điều có thể đánh đổi mới nên trở thành mục tiêu mềm.

## 3. Solver làm gì thay cho việc tự duyệt mọi tổ hợp?

Solver không đọc suy nghĩ của người viết. Nó cần một mô hình đủ chính xác, rồi áp dụng các kỹ thuật tổng quát để thu hẹp và khám phá không gian nghiệm.

### Lan truyền ràng buộc (constraint propagation)

Khi một biến được gán hoặc miền của nó bị thu hẹp, solver có thể suy ra các giá trị không còn khả thi cho biến liên quan và loại chúng khỏi miền. Quá trình này lan truyền qua các ràng buộc.

Ví dụ, ba công việc A, B, C phải được giao cho ba nhân viên khác nhau. Nếu A đã được giao cho nhân viên 1, ràng buộc **all_different(A, B, C)** có thể loại nhân viên 1 khỏi miền của B và C. Nếu B chỉ còn nhân viên 2, solver tiếp tục loại nhân viên 2 khỏi miền của C. Những suy luận như vậy có thể phát hiện mâu thuẫn trước khi thử mọi tổ hợp.

### Forward checking và consistency

Trong tìm kiếm CSP, forward checking kiểm tra tác động của một phép gán lên các biến chưa được gán. Nếu một biến còn lại không có giá trị nào hợp lệ, nhánh hiện tại bị loại ngay.

Các kỹ thuật mạnh hơn như arc consistency kiểm tra xem mỗi giá trị trong miền của một biến có ít nhất một giá trị hỗ trợ trong miền của biến liên quan hay không. Nếu không, giá trị đó bị loại. Một số solver còn hỗ trợ các ràng buộc toàn cục (global constraints) có bộ lan truyền chuyên biệt.

Lan truyền không nhất thiết tìm ra lời giải ngay. Nó giúp giảm miền và phát hiện nhánh vô vọng trước hoặc trong khi tìm kiếm.

### Phân nhánh và quay lui (branching and backtracking)

Khi lan truyền không đủ để quyết định tất cả biến, solver chọn một biến, thử một giá trị hoặc một nhánh, rồi tiếp tục lan truyền. Nếu phát hiện mâu thuẫn, solver quay lui và thử lựa chọn khác.

Khác biệt quan trọng so với vòng lặp brute force đơn giản là solver có thể loại cả một phần không gian tìm kiếm dựa trên các ràng buộc, dùng heuristic để chọn biến/giá trị và ghi nhớ xung đột để tránh lặp lại các nhánh tương tự.

### Heuristic chọn biến và giá trị

Một số heuristic thường gặp:

- **Minimum Remaining Values (MRV):** chọn biến có miền còn ít giá trị hợp lệ nhất, thường giúp phát hiện mâu thuẫn sớm.
- **Degree heuristic:** ưu tiên biến có nhiều ràng buộc với các biến chưa gán.
- **Least Constraining Value (LCV):** thử giá trị làm hạn chế ít lựa chọn của các biến khác nhất.
- **Branching theo cận mục tiêu:** trong tối ưu, ưu tiên nhánh có tiềm năng cải thiện nghiệm tốt nhất.

Solver có thể tự chọn heuristic, cho phép cấu hình hoặc kết hợp nhiều cách. Lựa chọn tốt phụ thuộc cấu trúc bài toán và dữ liệu; không có heuristic luôn thắng trong mọi trường hợp.

### Học từ xung đột và cắt tỉa

Một số solver SAT/CP-SAT có thể phân tích nguyên nhân xung đột, sinh thêm ràng buộc học được và tránh khám phá lại các tổ hợp đã chứng minh là vô ích. Branch and bound dùng cận để dừng một nhánh khi không thể đạt mục tiêu tốt hơn nghiệm hiện có.

Những kỹ thuật này là lý do solver chuyên dụng thường vượt trội so với một chương trình thử mọi tổ hợp được viết đơn giản. Tuy nhiên, hiệu quả vẫn phụ thuộc cách mô hình hóa, cấu trúc dữ liệu, độ khó thực tế và cấu hình solver.

## 4. Ví dụ mô hình: xếp lịch ca trực bằng MiniZinc

Giả sử có ba nhân viên và bốn ca. Mỗi ca cần đúng một người. Một số nhân viên không có kỹ năng cho một số ca. Mỗi người có giới hạn số ca; hai ca có thể giao nhau. Ta muốn giảm tổng chi phí phân công.

Thay vì viết bốn vòng lặp lồng nhau để thử mọi tổ hợp nhân viên cho từng ca, ta khai báo biến quyết định và ràng buộc:

~~~minizinc
int: N_SHIFTS = 4;
int: N_WORKERS = 3;

set of int: SHIFTS = 1..N_SHIFTS;
set of int: WORKERS = 1..N_WORKERS;

array[WORKERS] of int: max_shifts;
array[SHIFTS, WORKERS] of bool: qualified;
array[SHIFTS, SHIFTS] of bool: overlaps;
array[SHIFTS, WORKERS] of int: cost;

array[SHIFTS] of var WORKERS: worker;

constraint forall(s in SHIFTS)(
    qualified[s, worker[s]]
);

constraint forall(w in WORKERS)(
    sum(s in SHIFTS)(bool2int(worker[s] = w)) <= max_shifts[w]
);

constraint forall(w in WORKERS, s1, s2 in SHIFTS where s1 < s2)(
    overlaps[s1, s2] ->
    not (worker[s1] = w /\ worker[s2] = w)
);

var int: total_cost =
    sum(s in SHIFTS)(cost[s, worker[s]]);

solve minimize total_cost;

output [
    "Shift " ++ show(s) ++ ": worker " ++ show(worker[s]) ++ "\n"
    | s in SHIFTS
] ++ ["Total cost: " ++ show(total_cost) ++ "\n"];
~~~

Một bộ dữ liệu minh họa có thể đặt trong tệp dữ liệu MiniZinc:

~~~minizinc
max_shifts = [2, 2, 2];

qualified = array2d(SHIFTS, WORKERS, [
    true,  true,  false,
    true,  true,  true,
    false, true,  true,
    true,  false, true
]);

overlaps = array2d(SHIFTS, SHIFTS, [
    false, true,  false, false,
    true,  false, false, true,
    false, false, false, false,
    false, true,  false, false
]);

cost = array2d(SHIFTS, WORKERS, [
    3, 2, 8,
    4, 3, 2,
    9, 4, 3,
    2, 8, 4
]);
~~~

Trong mô hình này:

- **worker[s]** là biến quyết định: người được giao cho ca **s**.
- Miền của biến là các nhân viên **WORKERS**.
- **qualified** giới hạn người có kỹ năng phù hợp.
- **max_shifts** giới hạn tải công việc.
- **overlaps** cấm cùng một người nhận hai ca trùng giờ.
- **total_cost** là mục tiêu cần tối thiểu hóa.

Mô hình minh họa giả định mỗi ca cần đúng một người. Trong một bài toán thực tế, cần thêm dữ liệu đầu vào hợp lệ, quy tắc nghỉ tối thiểu, thời gian làm liên tục, công bằng và các điều kiện nghiệp vụ khác. Ví dụ cho thấy phần quyết định và điều kiện có thể được khai báo tách biệt khỏi chiến lược tìm kiếm.

### Nếu tự viết brute force thì điều gì xảy ra?

Với bốn ca và ba nhân viên, số cách gán ban đầu là \(3^4 = 81\), đủ nhỏ để duyệt. Nhưng nếu tăng lên 20 ca và 12 nhân viên, số cách gán là \(12^{20}\). Một chương trình duyệt tất cả sẽ không còn thực tế.

Một solver có thể:

1. Loại nhân viên không đủ kỹ năng khỏi miền ca ngay từ đầu.
2. Khi một người đã nhận đủ số ca tối đa, loại người đó khỏi miền các ca còn lại.
3. Khi hai ca trùng giờ được giao cho cùng người, loại nhánh đó ngay.
4. Dùng chi phí hiện tại và cận dưới để bỏ nhánh không thể cải thiện nghiệm tốt nhất.
5. Tiếp tục đến khi tìm được nghiệm hoặc chứng minh không có nghiệm trong mô hình.

Solver vẫn có thể phải tìm kiếm rất nhiều nhánh. Lợi ích đến từ việc dùng ràng buộc để cắt bỏ nhánh sớm và áp dụng các thuật toán tìm kiếm đã được tối ưu.

## 5. Khi nào constraint modeling đáng dùng hơn thuật toán tự viết?

Mô hình ràng buộc thường có lợi khi nhiều dấu hiệu sau cùng xuất hiện:

### Nhiều quyết định liên kết chặt chẽ

Một lựa chọn ảnh hưởng đến nhiều lựa chọn khác. Ví dụ phân công nhân sự, lập lịch máy, định tuyến phương tiện, phân bổ tài nguyên hoặc bố trí phòng thi. Chọn một giá trị có thể làm miền của nhiều biến khác thay đổi.

Khi đó, lan truyền ràng buộc có thể khai thác quan hệ giữa các quyết định tốt hơn cách sinh tổ hợp rồi kiểm tra ở cuối.

### Nhiều quy tắc thay đổi theo nghiệp vụ

Nếu quy tắc thường xuyên thay đổi, mô hình khai báo giúp tách phần “điều gì là hợp lệ” khỏi phần “thử theo thứ tự nào”. Thêm điều kiện nghỉ tối thiểu hoặc giới hạn tải có thể là thêm một ràng buộc, thay vì sửa nhiều vòng lặp và nhánh kiểm tra.

Điều này đặc biệt hữu ích khi có nhiều biến thể chính sách theo khách hàng, khu vực hoặc thời điểm. Ta có thể bật/tắt, tham số hóa hoặc kết hợp các nhóm ràng buộc theo cấu hình.

### Cần chứng minh không có nghiệm hoặc tìm nghiệm tối ưu

Một hệ thống lập lịch không chỉ cần tạo một lịch; nó còn cần biết khi nào yêu cầu đầu vào không thể đáp ứng. Solver có thể trả trạng thái infeasible khi chứng minh mô hình không có nghiệm theo các điều kiện đã khai báo.

Nếu có nhiều nghiệm, solver tối ưu hàm mục tiêu hoặc trả nghiệm tốt nhất tìm được trong giới hạn thời gian. Điều này hữu ích khi phải cân bằng chi phí, công bằng, độ trễ và mức sử dụng tài nguyên.

### Có thể mô tả quy tắc bằng biến và quan hệ

Constraint modeling phù hợp nhất khi các quyết định có miền xác định và điều kiện có thể biểu diễn thành quan hệ toán học hoặc logic. Nếu quy trình chủ yếu là thao tác tuần tự với nhiều tương tác bên ngoài, API gọi dịch vụ và luồng nghiệp vụ phức tạp, mô hình ràng buộc có thể chỉ giải quyết một phần bài toán.

### Cần tách chính sách khỏi thuật toán

Khi mô hình quy tắc thay đổi thường xuyên còn solver được giữ ổn định, nhóm có thể kiểm thử và review từng nhóm ràng buộc độc lập. Cách tổ chức này giúp chuyên gia nghiệp vụ xác nhận chính sách mà không cần đọc toàn bộ thuật toán tìm kiếm.

## 6. Khi nào tự viết thuật toán vẫn là lựa chọn tốt?

Constraint solver không phải giải pháp mặc định cho mọi bài toán có điều kiện.

### Không gian tìm kiếm nhỏ và ổn định

Nếu chỉ có vài chục hoặc vài trăm phương án, duyệt hết có thể đơn giản, dễ kiểm chứng và đủ nhanh. Chi phí thêm solver, mô hình dữ liệu, đóng gói và vận hành có thể không đáng.

Ví dụ, chọn một trong 8 cấu hình cố định theo vài điều kiện đơn giản có thể chỉ cần một hàm Java rõ ràng.

### Có thuật toán chuyên biệt đơn giản và hiệu quả

Một bài toán có cấu trúc đặc biệt có thể có thuật toán trực tiếp tốt hơn mô hình tổng quát. Ví dụ, tìm đường đi ngắn nhất trên đồ thị có trọng số không âm thường dùng Dijkstra; bài toán lập lịch đơn giản có thể có thuật toán tham lam được chứng minh tối ưu; bài toán tối ưu tuyến tính có thể giải bằng linear programming.

Không nên biến mọi bài toán thành CSP nếu đã có thuật toán chuyên biệt phù hợp, dễ chứng minh và đáp ứng hiệu năng.

### Có công thức đóng hoặc phép biến đổi trực tiếp

Nếu nghiệm có thể tính trực tiếp từ công thức, dùng công thức thường rõ hơn gọi solver. Ví dụ tìm giá trị lớn nhất trong một dãy hoặc phân bổ tỷ lệ theo công thức đơn giản không cần mô hình ràng buộc tổng quát.

### Độ trễ cực thấp và kiểm soát thực thi nghiêm ngặt

Một solver tổng quát có thể có thời gian chạy biến động theo dữ liệu và cấu hình. Nếu hệ thống cần phản hồi trong một giới hạn rất chặt và bài toán có cấu trúc ổn định, một thuật toán chuyên biệt với độ phức tạp đã biết có thể dễ kiểm soát hơn.

### Mô hình hóa còn khó hơn thuật toán

Nếu điều kiện nghiệp vụ không thể diễn đạt thành các ràng buộc rõ ràng, hoặc cần nhiều quy tắc ngoại lệ có tác dụng phụ, việc đưa vào solver có thể tạo một mô hình khó hiểu hơn mã hiện tại. Khi đó, hãy tách phần con có tính tổ hợp rõ rệt để mô hình hóa, còn điều phối quy trình giữ ở tầng ứng dụng.

## 7. So sánh ba cách tiếp cận

| Tiêu chí | Brute force tự viết | Backtracking/heuristic tự viết | Constraint solver |
|---|---|---|---|
| Mô tả bài toán | Điều kiện thường trộn trong vòng lặp | Điều kiện và chiến lược tìm kiếm đan xen | Biến, miền, ràng buộc và mục tiêu được mô tả riêng |
| Cắt nhánh | Thường kiểm tra sau khi sinh phương án | Có thể cắt sớm theo điều kiện tự viết | Lan truyền, học xung đột, cận và heuristic |
| Thêm quy tắc | Dễ phải sửa nhiều nhánh | Cần cập nhật kiểm tra và logic quay lui | Thường thêm/sửa ràng buộc trong mô hình |
| Tối ưu | Tự so sánh tất cả hoặc dùng logic riêng | Có thể tự cài branch and bound | Nhiều solver hỗ trợ objective và tối ưu tích hợp |
| Chứng minh vô nghiệm | Phải duyệt hết không gian nếu không có cắt tỉa | Có thể chứng minh nếu tìm kiếm đầy đủ | Solver có thể báo infeasible khi đã chứng minh |
| Khả năng kiểm soát | Dễ kiểm soát với bài nhỏ | Kiểm soát cao nhưng chi phí phát triển lớn | Phụ thuộc solver, cấu hình và cách mô hình hóa |
| Chi phí ban đầu | Thấp | Vừa đến cao | Cần học mô hình, API và vận hành solver |

Backtracking tự viết có thể rất hiệu quả cho bài toán nhỏ hoặc cấu trúc đặc biệt. Constraint solver có lợi khi cần nhiều kỹ thuật tìm kiếm tổng quát, khả năng thay đổi mô hình và trạng thái kết quả có ý nghĩa rõ.

## 8. Chọn đúng họ solver

“Constraint solver” là tên gọi chung cho nhiều hướng tiếp cận. Nên chọn họ solver theo cấu trúc bài toán.

| Họ solver | Mạnh ở đâu | Ví dụ |
|---|---|---|
| CSP/Constraint Programming (CP) | Biến rời rạc, miền hữu hạn, ràng buộc tổ hợp và global constraints | Xếp lịch, phân công, tô màu bản đồ |
| SAT | Tính đúng/sai của mệnh đề Boolean và các điều kiện logic | Kiểm tra cấu hình, xác minh mạch, lập lịch được mã hóa Boolean |
| SMT | Logic kết hợp số nguyên, số thực, bit-vector, mảng và các theory khác | Kiểm tra chương trình, ràng buộc số học và cấu hình |
| Linear Programming (LP) | Hàm mục tiêu tuyến tính và ràng buộc tuyến tính trên biến liên tục | Phân bổ ngân sách, phối trộn, kế hoạch sản xuất |
| Mixed Integer Linear Programming (MILP) | Biến liên tục kết hợp biến nguyên/nhị phân với mô hình tuyến tính | Mở nhà máy, chọn tuyến, phân bổ tài nguyên |
| Nonlinear optimization | Hàm hoặc ràng buộc phi tuyến | Tối ưu kỹ thuật, tham số mô hình và một số bài toán khoa học |

Không phải mọi bài toán có số và điều kiện đều phù hợp với cùng một solver. Ví dụ, quan hệ “nếu chọn máy A thì phải chọn ca B” phù hợp với CP/SAT; phân bổ lượng nguyên liệu theo phương trình tuyến tính có thể phù hợp với LP/MILP.

### CP-SAT, SAT và SMT

SAT solver tìm phép gán Boolean thỏa công thức logic. CP-SAT kết hợp kỹ thuật SAT với mô hình ràng buộc và tối ưu, thường phù hợp biến nguyên và bài toán tổ hợp. SMT solver giải công thức logic có thêm các lý thuyết như số học, bit-vector hoặc mảng.

Việc mã hóa một bài toán thành SAT/SMT có thể mạnh nhưng đôi khi làm mô hình khó đọc hơn CP chuyên biệt. Hãy ưu tiên ngôn ngữ mô hình hóa phản ánh cấu trúc bài toán và cung cấp các ràng buộc toàn cục phù hợp.

## 9. Chất lượng mô hình quan trọng hơn số lượng ràng buộc

Solver chỉ giải đúng bài toán đã mô tả. Nếu mô hình thiếu một điều kiện, solver có thể tìm ra phương án hợp lệ theo mô hình nhưng sai với nghiệp vụ. Nếu mô hình thêm điều kiện quá chặt, solver có thể báo infeasible dù ngoài thực tế vẫn có phương án.

### Ràng buộc toàn cục

Một số quan hệ xuất hiện phổ biến và có cấu trúc đặc biệt:

- **all_different(x1, ..., xn):** mọi biến phải nhận giá trị khác nhau.
- **cumulative:** giới hạn tổng mức sử dụng tài nguyên theo thời gian.
- **element:** chọn giá trị trong mảng theo chỉ số.
- **table:** giới hạn tổ hợp giá trị được phép.
- **circuit/subcircuit:** mô tả cấu trúc chu trình trong một số bài toán định tuyến.

Khi solver hỗ trợ global constraint, dùng nó thường tốt hơn tự khai triển thành nhiều ràng buộc cặp đôi vì solver có thể áp dụng thuật toán lan truyền chuyên biệt. Tuy nhiên, cần kiểm tra ngữ nghĩa và hiệu năng của API cụ thể.

### Giảm đối xứng (symmetry breaking)

Nếu nhiều biến hoặc tài nguyên tương đương nhau, mô hình có thể có nhiều nghiệm chỉ khác cách đổi tên các tài nguyên. Ví dụ hai máy giống hệt nhau tạo ra các lịch tương đương khi hoán đổi nhãn máy.

Symmetry breaking thêm điều kiện để chỉ giữ một đại diện trong mỗi nhóm nghiệm tương đương. Điều này có thể giảm đáng kể không gian tìm kiếm, nhưng phải chứng minh điều kiện mới không loại mất mọi đại diện của một nghiệm hợp lệ.

### Chọn miền và biến phù hợp

Miền quá rộng làm tăng tìm kiếm. Nếu biến chỉ có thể là một trong 12 nhân viên, đừng mô hình hóa nó thành số nguyên từ 1 đến 1.000.000. Nếu thời gian bắt đầu chỉ được chọn theo từng khoảng 15 phút, dùng miền rời rạc phù hợp thay vì một số thực liên tục khi nghiệp vụ cho phép.

Đồng thời, không thu hẹp miền bằng giả định chưa được nghiệp vụ xác nhận. Một miền nhỏ hơn giúp solver nhanh nhưng có thể loại mất lời giải thực tế.

## 10. Mô hình tối ưu và đánh đổi giữa các mục tiêu

Khi có nhiều phương án hợp lệ, hàm mục tiêu thể hiện tiêu chí lựa chọn. Ví dụ:

\[
\min \quad 5 \times \text{overtime} + 2 \times \text{preferenceViolations}
\]

Hệ số trọng số biểu thị mức đánh đổi. Nếu trọng số không được giải thích, kết quả tối ưu có thể khó chấp nhận với người dùng nghiệp vụ.

### Ưu tiên theo thứ bậc

Một số yêu cầu không nên gộp thành tổng trọng số. Ví dụ:

1. Trước hết phải bảo đảm đủ người cho mọi ca.
2. Sau đó giảm số giờ tăng ca.
3. Cuối cùng cân bằng số ca giữa các nhân viên.

Đây là tối ưu theo thứ bậc (lexicographic optimization). Solver hoặc mô hình có thể giải từng mục tiêu theo thứ tự, cố định giá trị tốt nhất của mục tiêu trước rồi tối ưu mục tiêu kế tiếp. Cách này tránh một trọng số nhỏ vô tình cho phép vi phạm mục tiêu quan trọng hơn.

### Không biến mọi mong muốn thành hard constraint

Nếu bắt buộc lịch phải đáp ứng mọi sở thích cá nhân, một số ngày có thể không có lời giải. Thường nên xác định rõ đâu là quy tắc pháp lý/an toàn bắt buộc, đâu là ưu tiên có thể đánh đổi. Mô hình cần trả về mức vi phạm mục tiêu mềm để người quản lý hiểu vì sao lịch được chọn.

## 11. Trạng thái solver và cách diễn giải kết quả

Không chỉ có “có lời giải” hoặc “không có lời giải”. Một solver tối ưu có thể trả các trạng thái khác nhau:

| Trạng thái | Ý nghĩa | Cách ứng dụng nên xử lý |
|---|---|---|
| SAT / Feasible | Đã tìm được một phép gán thỏa ràng buộc | Có thể kiểm tra và dùng nếu chỉ cần nghiệm hợp lệ |
| Optimal | Đã tìm được nghiệm và chứng minh không có nghiệm tốt hơn theo objective | Có thể báo là tối ưu theo mô hình |
| Infeasible / UNSAT | Đã chứng minh không có nghiệm thỏa các điều kiện | Phân tích xung đột, kiểm tra dữ liệu và chính sách |
| Unknown / Timeout | Chưa kết luận trong giới hạn thời gian/tài nguyên | Không được diễn giải thành vô nghiệm; có thể tăng giới hạn hoặc thay mô hình |
| Feasible, chưa optimal | Có nghiệm tốt nhất hiện tại nhưng chưa chứng minh tối ưu | Báo rõ chất lượng hiện tại và giới hạn tối ưu |

Một số API dùng tên trạng thái khác nhau. Cần đọc tài liệu solver đang sử dụng và phân biệt “đã tìm thấy nghiệm” với “đã chứng minh tối ưu”.

### Kiểm tra độc lập lời giải

Sau khi solver trả lời, nên có bộ kiểm tra độc lập xác minh các bất biến quan trọng: không trùng ca, đủ kỹ năng, không vượt tải, tổng chi phí tính đúng. Điều này bảo vệ hệ thống trước lỗi mô hình, lỗi tích hợp, chuyển đổi dữ liệu hoặc lỗi sử dụng API.

Nếu solver trả infeasible, có thể cần tìm tập con ràng buộc xung đột (unsatisfiable core) nếu công cụ hỗ trợ. Nếu không, có thể kiểm tra từng nhóm ràng buộc trong môi trường chẩn đoán để xác định điều kiện gây xung đột. Không nên tự động bỏ ràng buộc cứng để ép solver trả lời.

## 12. Quy trình áp dụng constraint solver trong ứng dụng

### Bước 1: Viết đặc tả trước khi chọn solver

Liệt kê biến quyết định, miền, ràng buộc cứng, mục tiêu mềm, dữ liệu đầu vào và điều kiện dừng. Làm rõ đơn vị, múi giờ, thời điểm hiệu lực và những trường hợp ngoại lệ.

### Bước 2: Xây mô hình nhỏ có thể kiểm tra bằng tay

Chọn một ví dụ nhỏ với vài biến và miền hẹp. Tính các nghiệm bằng tay hoặc một chương trình tham chiếu đơn giản. Dùng ví dụ đó để kiểm tra mô hình solver có biểu đạt đúng yêu cầu không.

### Bước 3: Chọn solver theo cấu trúc bài toán

Biến rời rạc và nhiều ràng buộc tổ hợp thường phù hợp CP/CP-SAT. Logic Boolean có thể dùng SAT; logic kèm số học hoặc bit-vector có thể dùng SMT. Mô hình tuyến tính phù hợp LP/MILP. Nếu chỉ có vài phương án, thuật toán tự viết có thể đủ.

### Bước 4: Tạo mô hình theo dữ liệu thực tế

Giữ dữ liệu nghiệp vụ tách khỏi định nghĩa ràng buộc. Chuyển dữ liệu thành tham số mô hình có kiểm tra kiểu, miền và đơn vị. Tránh đưa dữ liệu không hợp lệ vào solver rồi cố diễn giải lỗi thành “không có nghiệm”.

### Bước 5: Đặt giới hạn và chính sách tìm kiếm

Xác định timeout, giới hạn bộ nhớ, số worker, random seed nếu cần tái lập, tiêu chí dừng và cách báo trạng thái. Với tối ưu, quy định có chấp nhận nghiệm feasible chưa optimal hay không.

### Bước 6: Kiểm tra lời giải và giải thích

Chạy validator độc lập. Lưu lại các quyết định, mục tiêu, trạng thái solver, phiên bản mô hình và thông tin cần thiết để tái lập. Nếu người dùng cần giải thích, cung cấp lý do chính như ràng buộc nào quyết định phân công hoặc mục tiêu nào tạo ra đánh đổi.

### Bước 7: Chỉ thực hiện tác dụng phụ sau khi xác nhận

Solver nên tạo một phương án đề xuất. Việc ghi lịch vào database, đặt tài nguyên, gửi thông báo hoặc trừ tiền nên nằm ở bước riêng sau khi kiểm tra và được chấp nhận. Nếu solver chạy lại, không nên tự động thực hiện lại side effect. Dùng transaction, version check và idempotency key khi cần.

## 13. Kiểm thử và vận hành

### Kiểm thử tính đúng

Tạo các bộ dữ liệu:

- Có một nghiệm duy nhất.
- Có nhiều nghiệm tương đương.
- Không có nghiệm vì hai ràng buộc xung đột.
- Có nghiệm chỉ khi một điều kiện biên được áp dụng đúng.
- Dữ liệu thiếu, trùng hoặc ngoài miền.
- Bài toán lớn để kiểm tra timeout và mức sử dụng tài nguyên.

Với mỗi nghiệm, kiểm tra độc lập tất cả ràng buộc cứng và tính lại objective. Không chỉ kiểm tra rằng solver trả trạng thái thành công.

### Kiểm thử chất lượng mô hình

Thay đổi một tham số đầu vào có kiểm soát và quan sát kết quả. Nếu tăng số nhân viên có kỹ năng, miền nghiệm không nên bị thu hẹp ngoài dự kiến. Nếu tăng chi phí của một lựa chọn, nghiệm tối ưu không nên chọn nó nhiều hơn trong những điều kiện còn lại tương đương. Các tính chất như vậy có thể kiểm tra bằng property-based hoặc metamorphic testing.

### Đo hiệu năng

Ghi nhận thời gian mô hình hóa, thời gian presolve, thời gian tìm nghiệm, số nhánh, số xung đột, bộ nhớ và trạng thái cuối. Benchmark với dữ liệu có kích thước và phân bố gần thực tế. Một mô hình chạy nhanh với dữ liệu ngẫu nhiên nhỏ có thể chậm bất thường trên dữ liệu có nhiều cấu trúc đối xứng hoặc nhiều ràng buộc tương tác.

### Tái lập kết quả

Một số solver có randomization hoặc đa luồng, nên thứ tự khám phá nghiệm và nghiệm đầu tiên có thể thay đổi giữa các lần chạy. Nếu cần tái lập, lưu phiên bản solver, mô hình, tham số, seed và dữ liệu đầu vào. Dù vậy, cùng seed không phải lúc nào cũng bảo đảm kết quả giống hệt giữa phiên bản hoặc phần cứng khác nhau.

### Theo dõi khi nghiệp vụ thay đổi

Khi thêm ràng buộc mới, đo tác động lên tỷ lệ infeasible, thời gian giải và chất lượng objective. Một quy tắc mới có thể làm mô hình khó hơn đáng kể hoặc tạo xung đột chỉ với một nhóm dữ liệu. Hãy version hóa mô hình và giữ bộ dữ liệu hồi quy cho các tình huống quan trọng.

## 14. Những hiểu lầm thường gặp

**“Constraint solver không thử các khả năng.”** Không đúng. Nhiều solver vẫn dùng phân nhánh và quay lui, nhưng kết hợp lan truyền, heuristic, học xung đột và cắt tỉa để tránh thử mọi tổ hợp một cách mù quáng.

**“Có solver thì luôn tìm được lời giải nhanh.”** Không đúng. CSP và tối ưu tổ hợp có nhiều trường hợp khó; solver có thể timeout hoặc chỉ tìm được nghiệm chưa tối ưu.

**“Mô hình càng nhiều ràng buộc càng tốt.”** Không đúng. Ràng buộc thừa hoặc biểu diễn kém có thể làm mô hình khó hiểu và chậm. Ràng buộc thiếu có thể tạo nghiệm sai nghiệp vụ.

**“Solver báo feasible nghĩa là đã tối ưu.”** Không đúng. Feasible chỉ nói rằng đã tìm được một nghiệm hợp lệ. Muốn kết luận tối ưu cần trạng thái và bằng chứng tối ưu tương ứng.

**“Không tìm thấy nghiệm nghĩa là bài toán vô nghiệm.”** Không đúng nếu solver dừng do timeout hoặc giới hạn tài nguyên. Cần phân biệt infeasible với unknown.

**“Có thể dùng objective để thay thế mọi ràng buộc.”** Không đúng. Điều kiện bắt buộc phải là hard constraint. Objective chỉ biểu đạt những đánh đổi được phép.

**“Một mô hình chạy được là mô hình đúng.”** Không đúng. Solver giải chính xác mô hình được cung cấp, kể cả khi mô hình thiếu quy tắc hoặc hiểu sai dữ liệu. Cần validator và kiểm thử độc lập.

## 15. Tự kiểm tra mức độ hiểu

1. Vì sao số cách phân công n công việc cho m nhân viên tăng theo \(m^n\)?
2. Một CSP gồm những thành phần nào? Lời giải hợp lệ được định nghĩa ra sao?
3. Constraint propagation giúp giảm số nhánh tìm kiếm bằng cách nào?
4. MRV và least constraining value khác nhau ở quyết định nào?
5. Khi nào brute force hoặc backtracking tự viết vẫn hợp lý hơn đưa solver vào hệ thống?
6. Phân biệt hard constraint và soft constraint bằng ví dụ lập lịch.
7. Solver trả UNKNOWN sau timeout. Vì sao không được báo với người dùng là “không có lịch hợp lệ”?
8. Khi nào nên chọn CP-SAT, SAT, SMT hoặc MILP?
9. Vì sao cần kiểm tra độc lập lời giải trước khi ghi lịch hoặc gửi thông báo?

Hãy cân nhắc constraint modeling khi bài toán có nhiều quyết định rời rạc liên kết với nhau, nhiều quy tắc cần thay đổi và yêu cầu tìm hoặc tối ưu lời giải dưới các điều kiện rõ ràng. Với không gian nhỏ, công thức trực tiếp hoặc thuật toán chuyên biệt, cách tự viết có thể đơn giản và hiệu quả hơn. Dù chọn hướng nào, hãy đo trên dữ liệu thực tế và xác minh rằng mô hình thể hiện đúng nghiệp vụ.
