# Tìm kiếm, quay lui và các lựa chọn chiến lược của bộ giải

## 1. Bộ giải tìm nghiệm trong một không gian lựa chọn

Một bài toán thỏa mãn ràng buộc (constraint satisfaction problem, CSP) thường được mô hình hóa bằng ba thành phần:

- Tập biến `X = {X1, X2, ..., Xn}`.
- Miền giá trị `D(Xi)` cho mỗi biến.
- Tập ràng buộc `C` quy định những tổ hợp giá trị nào được chấp nhận.

Một nghiệm là phép gán giá trị cho các biến sao cho mọi ràng buộc đều được thỏa mãn. Khi miền giá trị hữu hạn, có thể hình dung mọi cách gán như một không gian tìm kiếm. Nếu mỗi biến có trung bình `d` giá trị và có `n` biến, số tổ hợp thô có thể lên tới `d^n`.

Ví dụ, xếp ba cuộc họp vào bốn khung giờ có thể được mô hình hóa bằng các biến `M1`, `M2`, `M3`, mỗi biến nhận một trong bốn giá trị. Nếu chưa xét ràng buộc, có `4^3 = 64` cách gán. Điều kiện không trùng phòng, không chồng thời gian hoặc yêu cầu người tham gia chỉ dự họp trong giờ làm sẽ loại bỏ nhiều tổ hợp.

Solver (bộ giải) kết hợp tìm kiếm với suy luận để tránh thử mọi tổ hợp một cách mù quáng. Nó chọn biến, thử giá trị, lan truyền hệ quả của lựa chọn, phát hiện mâu thuẫn sớm và quay lui khi nhánh hiện tại không thể dẫn đến nghiệm.

## 2. Trạng thái tìm kiếm và cây tìm kiếm

Một trạng thái tìm kiếm thường gồm:

- Các phép gán đã thực hiện.
- Miền giá trị còn lại của các biến chưa gán.
- Các ràng buộc và thông tin lan truyền đang có.
- Thông tin phụ trợ như quyết định trước đó, lý do loại giá trị và xung đột đã phát hiện.

Ở mỗi bước, solver chọn một biến chưa gán và phân nhánh theo các giá trị hoặc một phép chia miền. Mỗi nhánh tạo ra một trạng thái con. Nếu trạng thái con không còn giá trị hợp lệ hoặc vi phạm ràng buộc, nhánh đó bị loại.

```text
                 Trạng thái ban đầu
                         |
                 Chọn biến X1
                  /      |      \
               X1=a    X1=b    X1=c
                |        |        |
            Lan truyền  Lan truyền Lan truyền
                |        |        |
             Hợp lệ?   Mâu thuẫn? Hợp lệ?
              /  \        |       /  \
           Chọn  ...    Quay lui Chọn  ...
           tiếp                   tiếp
```

Một đường từ gốc đến lá biểu diễn một chuỗi quyết định. Lá có thể là nghiệm hoàn chỉnh, trạng thái mâu thuẫn hoặc trạng thái chưa thể kết luận do giới hạn tài nguyên. Solver cần phân biệt các trường hợp này.

## 3. Backtracking: tìm kiếm sâu và quay lui

Backtracking (quay lui) là chiến lược cơ bản để giải CSP. Solver mở rộng một phép gán từng bước. Khi lựa chọn hiện tại làm cho ràng buộc không thể thỏa mãn, nó quay về quyết định trước đó và thử lựa chọn khác.

Pseudocode khái quát:

```text
SEARCH(state):
    if all variables are assigned:
        return solution(state)

    variable = choose_unassigned_variable(state)

    for value in order_values(variable, state):
        mark = save_domain_state(state)
        assign(variable, value)

        if propagate(state) and SEARCH(state) succeeds:
            return solution

        restore_domains(state, mark)
        undo_assignment(variable)

    return failure
```

Trong triển khai thực tế, solver thường dùng một trail (danh sách thay đổi) để ghi lại giá trị nào bị loại, biến nào được gán và thông tin nào cần phục hồi. Khi quay lui, nó khôi phục trạng thái về đúng điểm trước nhánh hiện tại thay vì sao chép toàn bộ mô hình ở mỗi bước.

### Vì sao backtracking vẫn có thể chậm?

Nếu solver chọn sai biến hoặc thử giá trị không thuận lợi, nó có thể đi sâu vào một nhánh rất lớn trước khi phát hiện mâu thuẫn. Sau khi quay lui, nó có thể lặp lại phần suy luận tương tự ở nhánh khác.

Trong trường hợp xấu nhất, tìm kiếm vẫn có độ phức tạp theo hàm mũ. Heuristic và propagation không loại bỏ mọi trường hợp khó; chúng giúp thu hẹp không gian tìm kiếm và phát hiện nhánh thất bại sớm hơn.

## 4. Constraint propagation: suy luận trước khi phân nhánh

Constraint propagation (lan truyền ràng buộc) dùng các ràng buộc để loại những giá trị mà propagator có thể chứng minh là không còn support theo mức nhất quán nó đang duy trì. Sức mạnh suy luận phụ thuộc vào loại ràng buộc và thuật toán propagation; không phải mọi propagator đều phát hiện được mọi giá trị không thể xuất hiện trong một nghiệm toàn cục. Khi miền của một biến thay đổi, solver đánh thức các ràng buộc liên quan và tiếp tục lan truyền.

Ví dụ, ba biến `A`, `B`, `C` có miền `{1, 2, 3}` và ràng buộc `A < B`, `B < C`. Nếu gán `A = 2`, ràng buộc đầu tiên loại `1` và `2` khỏi miền của `B`, nên `B = 3`. Nhưng khi `B = 3`, ràng buộc `B < C` không còn giá trị nào cho `C`; solver phát hiện mâu thuẫn ngay và quay lui.

Propagation có thể được áp dụng ở nhiều mức độ.

### Forward checking

Forward checking kiểm tra các ràng buộc nối biến vừa gán với những biến chưa gán. Nó loại khỏi miền của biến chưa gán các giá trị không còn tương thích với phép gán mới.

Ví dụ tô màu đồ thị: khi gán đỉnh `A` màu đỏ, solver loại màu đỏ khỏi miền của các đỉnh kề chưa gán. Nếu một đỉnh kề không còn màu nào, nhánh hiện tại thất bại.

Forward checking tương đối rẻ, nhưng thường không phát hiện được mọi mâu thuẫn giữa các biến chưa gán với nhau. Một miền có thể vẫn còn giá trị riêng lẻ nhưng không có tổ hợp nào thỏa tất cả ràng buộc giữa các biến đó.

### Arc consistency

Với một ràng buộc nhị phân giữa `X` và `Y`, một giá trị `x` trong miền của `X` có support nếu tồn tại ít nhất một `y` trong miền `Y` sao cho cặp `(x, y)` thỏa ràng buộc. Arc consistency yêu cầu mọi giá trị trong miền của mỗi biến đều có support ở biến còn lại.

Thuật toán AC-3 dùng hàng đợi các cung cần kiểm tra. Nếu loại một giá trị khỏi miền của `X`, các cung liên quan có thể cần được đưa lại vào hàng đợi vì miền `X` thu hẹp có thể làm mất support của biến khác.

Arc consistency mạnh hơn forward checking trong nhiều mô hình, nhưng tốn thêm công việc. Nó cũng không bảo đảm CSP đã có nghiệm: một mạng ràng buộc có thể arc-consistent nhưng vẫn vô nghiệm do mâu thuẫn chỉ xuất hiện khi xét đồng thời nhiều biến.

### Generalized arc consistency và global constraints

Với ràng buộc có hơn hai biến, solver có thể áp dụng generalized arc consistency hoặc propagator chuyên biệt. Ví dụ `all_different(X1, ..., Xn)` yêu cầu mọi biến nhận giá trị khác nhau. Một propagator toàn cục có thể suy luận mạnh hơn việc tách thành mọi cặp `Xi != Xj`.

Các ràng buộc toàn cục thường gặp:

- `all_different`: các biến phải có giá trị đôi một khác nhau.
- `cumulative`: các tác vụ có thời lượng và nhu cầu tài nguyên không được vượt năng lực theo thời gian.
- `element`: chọn phần tử trong mảng theo chỉ số biến.
- `table`: bộ giá trị của các biến phải nằm trong một tập tổ hợp cho phép.

Khi có thể, hãy dùng biểu diễn global constraint mà solver hỗ trợ thay vì tự khai triển thành nhiều điều kiện nhỏ. Solver có thể có propagator được tối ưu riêng cho cấu trúc đó.

## 5. Chọn biến: Variable ordering

Thứ tự gán biến có ảnh hưởng lớn đến số nhánh solver phải khám phá. Một heuristic tốt thường chọn biến giúp phát hiện mâu thuẫn sớm hoặc tạo ra tiến triển lớn.

### Minimum Remaining Values (MRV) / First Fail

MRV chọn biến chưa gán có miền còn lại nhỏ nhất. Ý tưởng là chọn biến “khó nhất” trước: nếu biến đó không thể nhận giá trị nào, solver phát hiện thất bại sớm thay vì tiếp tục xây dựng nhiều phần còn lại.

Ví dụ:

| Biến | Miền còn lại | Số giá trị |
| --- | --- | ---: |
| `A` | `{1, 2, 3}` | 3 |
| `B` | `{2}` | 1 |
| `C` | `{1, 3}` | 2 |

MRV chọn `B` vì chỉ còn một giá trị. Nếu giá trị duy nhất đó gây mâu thuẫn, solver biết ngay nhánh hiện tại thất bại.

MRV thường được gọi là `first_fail` trong một số ngôn ngữ mô hình hóa ràng buộc. Khi miền có kích thước bằng nhau, solver cần tie-breaker.

### Degree heuristic

Degree heuristic ưu tiên biến tham gia nhiều ràng buộc nhất với các biến chưa gán. Khi MRV có nhiều ứng viên cùng kích thước miền, chọn biến có degree cao có thể giúp một quyết định tác động đến nhiều biến khác và lan truyền nhiều hơn.

Trong tô màu đồ thị, đỉnh có nhiều hàng xóm chưa tô thường là lựa chọn có ảnh hưởng lớn. Nếu đỉnh đó không thể nhận màu, phát hiện sớm sẽ tiết kiệm công tìm kiếm ở phần còn lại.

### Domain over Weighted Degree (dom/wdeg)

Một heuristic động khác tính tỷ lệ giữa kích thước miền hiện tại và tổng trọng số các ràng buộc liên quan chưa được thỏa mãn, rồi thường ưu tiên biến có tỷ lệ `dom/wdeg` nhỏ. Ràng buộc gây xung đột nhiều lần có thể được tăng trọng số, khiến các biến liên quan được ưu tiên trong những lần chọn sau.

Ý tưởng là học từ lịch sử tìm kiếm: khu vực nào thường gây thất bại thì nên được kiểm tra sớm hơn. Cách tính và cách cập nhật trọng số phụ thuộc solver.

### Impact-based heuristic

Impact heuristic ước lượng một quyết định làm thu hẹp không gian miền của các biến khác đến mức nào. Một biến hoặc giá trị có impact lớn có thể giúp solver nhanh chóng phân biệt nhánh hứa hẹn với nhánh dễ thất bại.

Ước lượng impact cần chi phí tính toán. Heuristic phức tạp không phải lúc nào cũng tốt hơn MRV đơn giản; hiệu quả phụ thuộc cấu trúc bài toán và solver.

## 6. Chọn giá trị: Value ordering

Sau khi chọn biến, solver phải quyết định thử giá trị nào trước. Với bài toán chỉ cần một nghiệm, thứ tự giá trị tốt có thể tìm ra nghiệm sớm hơn.

### Least Constraining Value (LCV)

LCV ưu tiên giá trị loại bỏ ít lựa chọn nhất khỏi miền của các biến liên quan. Ý tưởng là giữ lại nhiều khả năng cho phần còn lại của bài toán.

Ví dụ, khi gán màu cho đỉnh `A`, màu đỏ có thể loại đỏ khỏi miền của năm hàng xóm, còn màu xanh chỉ loại xanh khỏi hai hàng xóm. Nếu các điều kiện khác tương đương, LCV sẽ thử màu xanh trước.

LCV hữu ích khi mục tiêu là tìm nghiệm khả thi nhanh và giữ không gian còn lại rộng. Nó không phải lúc nào cũng tối ưu: một giá trị có vẻ ít ràng buộc có thể dẫn vào nhánh khó, còn một giá trị ràng buộc mạnh có thể làm lộ cấu trúc nghiệm sớm.

### Thử giá trị nhỏ nhất hoặc lớn nhất

Một số solver hỗ trợ `indomain_min`, `indomain_max` hoặc chiến lược tương tự. Chọn giá trị nhỏ trước có thể phù hợp với bài toán mà giá trị nhỏ thường dẫn đến nghiệm tốt hoặc dễ lan truyền; chọn giá trị lớn trước có thể phù hợp trong trường hợp ngược lại.

Không có quy tắc chung rằng giá trị nhỏ luôn tốt hơn. Cần xem miền giá trị, hướng tối ưu và quan hệ giữa các ràng buộc.

### Value ordering theo mục tiêu tối ưu

Với bài toán tối ưu, solver có thể ưu tiên giá trị có khả năng tạo nghiệm tốt hơn theo hàm mục tiêu. Ví dụ, nếu muốn giảm thời điểm hoàn tất lịch, thử giờ bắt đầu sớm có thể nhanh tìm ra incumbent tốt. Nếu muốn tối đa hóa lợi nhuận, thử lựa chọn có lợi nhuận cao trước có thể hữu ích.

Tuy nhiên, thứ tự thử giá trị chỉ là heuristic. Solver vẫn cần chứng minh không còn nghiệm tốt hơn trước khi tuyên bố tối ưu nếu dùng thuật toán tìm kiếm hoàn chỉnh.

## 7. Phân nhánh: thử từng giá trị hay chia miền?

Với biến có miền rời rạc hữu hạn, solver có thể dùng phân nhánh n-ary: mỗi nhánh gán một giá trị cụ thể. Với biến số nguyên có miền lớn, chia miền thành hai phần có thể hiệu quả hơn.

Ví dụ biến `start` thuộc `[0, 1000]`:

- **Assign-and-remove:** thử `start = 0`; nhánh còn lại loại giá trị 0.
- **Domain split:** thử `start <= 500`; nhánh còn lại là `start >= 501`.

Domain splitting cân bằng không gian tìm kiếm và phù hợp với miền số nguyên lớn. Một số solver chọn điểm chia dựa trên midpoint, giá trị mục tiêu hoặc biên do propagation suy ra.

Với biến tập hợp, biến Boolean hoặc biến có cấu trúc, cách phân nhánh cũng có thể khác. Chẳng hạn solver có thể chọn một Boolean `takeItem` rồi thử true/false, hoặc phân nhánh trên một literal trong SAT.

## 8. Quay lui theo thời gian và quay lui theo nguyên nhân

### Chronological backtracking

Quay lui tuần tự (chronological backtracking) trở về quyết định gần nhất còn lựa chọn chưa thử. Đây là cách đơn giản và dễ cài đặt, nhưng đôi khi quay lại những quyết định không liên quan đến xung đột vừa phát hiện.

Ví dụ solver đã gán `A`, `B`, `C`, `D`; mâu thuẫn chỉ liên quan đến `A` và `B`, nhưng quay lui tuần tự có thể lần lượt bỏ `D`, `C` rồi mới đến `B`.

### Backjumping

Backjumping dùng thông tin xung đột để quay trực tiếp về một quyết định có liên quan. Nếu xung đột hiện tại chỉ phụ thuộc vào `A` và `B`, solver có thể bỏ qua các mức quyết định trung gian không tham gia nguyên nhân.

Conflict-directed backjumping duy trì tập biến hoặc quyết định liên quan đến xung đột. Khi mâu thuẫn xảy ra, solver tìm mức quyết định thích hợp để quay lui thay vì luôn quay về mức ngay trước đó.

### Nogood learning

Nogood là một tổ hợp quyết định không thể cùng xuất hiện trong nghiệm. Khi solver phát hiện một tổ hợp gây mâu thuẫn, nó có thể lưu lại để tránh khám phá lại cùng tình huống ở nhánh khác.

Ví dụ, nếu `A = red` cùng `B = red` và `C = blue` luôn vi phạm ràng buộc, solver có thể học rằng tổ hợp đó bị cấm. Ở lần sau, nếu một nhánh tạo lại đúng tổ hợp này, solver loại nhánh sớm.

Learning giúp tận dụng thông tin từ thất bại trước đó. Đổi lại, bộ nhớ lưu nogood hoặc clause có thể tăng, nên solver cần chiến lược quản lý và loại bỏ thông tin học được.

## 9. Conflict learning và CDCL trong SAT

SAT solver hiện đại thường dùng Conflict-Driven Clause Learning (CDCL). Khi một phép gán Boolean dẫn đến mâu thuẫn, solver phân tích đồ thị suy luận để tạo clause mới ngăn tổ hợp quyết định gây xung đột.

Một chu trình CDCL khái quát:

1. Chọn biến Boolean và quyết định một giá trị.
2. Unit propagation suy ra các literal bắt buộc.
3. Nếu một clause bị vi phạm, phân tích nguyên nhân xung đột.
4. Học một clause mới để ngăn lặp lại xung đột.
5. Backjump đến mức quyết định thích hợp.
6. Tiếp tục tìm kiếm.

Clause học được là hệ quả logic của mô hình ban đầu, nên thêm nó không làm thay đổi tập nghiệm. Nó chỉ giúp solver suy luận nhanh hơn.

Constraint Programming (CP) có thể dùng cơ chế học nogood hoặc giải thích xung đột tương tự, nhưng cách triển khai và mức độ hỗ trợ khác nhau giữa solver. Không nên mặc định mọi CP solver đều dùng CDCL giống SAT solver.

## 10. Restarts và tính ngẫu nhiên

Một nhánh tìm kiếm có thể trở nên rất dài mà không tìm được nghiệm. Restart cho phép solver dừng cây tìm kiếm hiện tại và bắt đầu một lượt mới với thứ tự quyết định khác hoặc trạng thái tìm kiếm được làm mới.

Restart thường hữu ích khi kết hợp với conflict learning: solver có thể giữ lại clause/nogood đã học qua nhiều lượt, nên mỗi lần khởi động lại vẫn tận dụng được tri thức từ các thất bại trước.

Một số chiến lược restart dùng ngưỡng số xung đột tăng dần; một số dùng lịch cố định hoặc điều chỉnh theo tiến độ. Randomization trong variable/value ordering giúp tránh lặp lại cùng một đường tìm kiếm.

Ngẫu nhiên có lợi cho việc khám phá nhiều vùng của không gian nghiệm, nhưng làm kết quả hiệu năng khó tái lập. Khi benchmark hoặc điều tra lỗi, hãy ghi lại seed, phiên bản solver, cấu hình và giới hạn chạy nếu solver hỗ trợ.

## 11. Symmetry breaking: loại bỏ các nghiệm tương đương

Nhiều bài toán có các nghiệm chỉ khác nhau do đổi tên tài nguyên hoặc hoán vị đối tượng nhưng tương đương về nghiệp vụ. Nếu solver khám phá tất cả, nó có thể lãng phí nhiều thời gian trên các nhánh đối xứng.

Ví dụ, nếu ba máy chủ hoàn toàn giống nhau, hoán đổi nhãn máy 1 và máy 2 có thể tạo ra một nghiệm khác về mặt biểu diễn nhưng không khác về ý nghĩa. Một ràng buộc symmetry-breaking có thể buộc tải trên máy 1 không nhỏ hơn tải trên máy 2 theo một thứ tự chuẩn.

Symmetry breaking giúp giảm số nghiệm tương đương, nhưng phải được thiết kế cẩn thận. Ràng buộc thêm phải giữ lại ít nhất một đại diện cho mỗi lớp nghiệm tương đương. Nếu áp đặt thứ tự không phù hợp, nó có thể loại cả nghiệm hợp lệ.

Không nên thêm symmetry-breaking constraint chỉ vì thấy hai biến giống nhau. Hãy chứng minh phép hoán vị thật sự bảo toàn mọi ràng buộc và hàm mục tiêu.

## 12. Decomposition: chia bài toán thành các phần liên kết yếu

Một CSP có thể biểu diễn bằng đồ thị ràng buộc: mỗi nút là biến, mỗi cạnh hoặc siêu cạnh biểu diễn ràng buộc giữa các biến. Nếu đồ thị tách thành các thành phần liên thông độc lập, có thể giải từng thành phần rồi ghép nghiệm.

Ví dụ, hai nhóm lịch họp không dùng chung nhân sự, phòng hoặc tài nguyên có thể được giải riêng nếu không có ràng buộc nối giữa chúng.

Với đồ thị không tách hoàn toàn, solver có thể dùng separator hoặc tree decomposition để chia thành các vùng có giao diện nhỏ. Độ phức tạp thường liên quan mạnh đến treewidth của đồ thị ràng buộc; cấu trúc có treewidth thấp có thể giải hiệu quả hơn nhiều so với mô hình dày đặc cùng số biến.

Decomposition chỉ hợp lệ nếu các phần thực sự độc lập hoặc phần giao diện được mô hình hóa đầy đủ. Bỏ sót một ràng buộc xuyên vùng có thể tạo nghiệm cục bộ hợp lệ nhưng toàn cục sai.

## 13. Tối ưu hóa: Branch and Bound

Nếu chỉ cần một nghiệm khả thi, solver dừng khi tìm thấy nghiệm đầu tiên. Nếu cần tối thiểu hóa hoặc tối đa hóa một hàm mục tiêu, nó còn phải tìm hiểu liệu có nghiệm nào tốt hơn nghiệm tốt nhất hiện tại hay không.

Branch and Bound (phân nhánh và cận) duy trì:

- **Incumbent:** nghiệm khả thi tốt nhất đã tìm thấy và giá trị mục tiêu của nó.
- **Bound:** cận tốt nhất mà một nhánh chưa hoàn tất có thể đạt được.
- **Pruning:** loại nhánh nếu cận của nó không thể tốt hơn incumbent.

Ví dụ tối thiểu hóa chi phí:

```text
Incumbent hiện tại: chi phí = 120

Nhánh A: lower bound = 95  -> cần tiếp tục tìm
Nhánh B: lower bound = 130 -> loại, không thể tốt hơn 120
Nhánh C: lower bound = 110 -> cần tiếp tục tìm
```

Khi mọi nhánh còn lại đều có cận không tốt hơn incumbent, solver có thể chứng minh nghiệm hiện tại là tối ưu. Nếu bị dừng do timeout trước khi chứng minh, nghiệm incumbent vẫn khả thi nhưng chưa được xác nhận tối ưu.

### Chất lượng cận ảnh hưởng mạnh đến hiệu năng

Cận càng chặt, solver càng loại được nhiều nhánh. Một relaxation đơn giản có thể rẻ nhưng cận yếu; relaxation mạnh hơn có thể tốn thời gian tính nhưng giúp giảm đáng kể phần tìm kiếm.

Với bài toán tối đa hóa, solver thường cần cận trên cho mỗi nhánh; với tối thiểu hóa, cần cận dưới. Phải giữ đúng chiều bất đẳng thức khi cắt tỉa. Cận sai có thể loại mất nghiệm tối ưu.

## 14. Local search và heuristic không đầy đủ

Không phải solver nào cũng dùng backtracking hoàn chỉnh. Local search bắt đầu từ một cấu hình ứng viên rồi liên tục thay đổi một phần để giảm số vi phạm hoặc cải thiện hàm mục tiêu.

Ví dụ min-conflicts:

1. Tạo một phép gán ban đầu cho tất cả biến.
2. Chọn một biến đang tham gia ràng buộc bị vi phạm.
3. Chọn giá trị làm giảm số ràng buộc vi phạm nhiều nhất.
4. Lặp lại cho đến khi tìm được nghiệm hoặc đạt giới hạn.

Local search có thể rất hiệu quả với bài toán lớn, nhiều cấu hình gần hợp lệ hoặc mục tiêu cần nghiệm tốt nhanh. Nhưng nó thường không chứng minh được rằng bài toán vô nghiệm. Nếu không tìm được nghiệm trong giới hạn, kết quả chỉ là chưa tìm thấy, không phải infeasible.

Một số hệ thống kết hợp local search để tìm incumbent tốt, sau đó dùng branch and bound hoặc solver hoàn chỉnh để chứng minh tối ưu. Đây là cách kết hợp tốc độ tìm nghiệm với khả năng chứng minh.

## 15. Ví dụ MiniZinc: chọn chiến lược cho bài toán N-Queens

Bài toán N-Queens yêu cầu đặt `N` quân hậu trên bàn cờ `N × N` sao cho không có hai quân nào cùng hàng, cột hoặc đường chéo. Ta có thể dùng một biến `q[i]` biểu diễn cột của quân hậu ở hàng `i`.

```minizinc
int: n = 8;
array[1..n] of var 1..n: q;

constraint all_different(q);
constraint forall(i, j in 1..n where i < j) (
    abs(q[i] - q[j]) != j - i
);

solve :: int_search(q, first_fail, indomain_min, complete)
    satisfy;

output [show(q[i]) ++ if i < n then " " else "\n" endif | i in 1..n];
```

Trong ví dụ:

- `all_different(q)` ngăn hai quân hậu nằm cùng cột.
- Ràng buộc đường chéo ngăn hai quân có chênh lệch cột bằng chênh lệch hàng.
- `first_fail` chọn biến có miền còn lại nhỏ nhất.
- `indomain_min` thử giá trị nhỏ trước.
- `complete` yêu cầu chiến lược tìm kiếm đầy đủ trong ngữ cảnh solver hỗ trợ annotation đó.

Các annotation tìm kiếm của MiniZinc có thể được solver diễn giải khác nhau hoặc hỗ trợ khác nhau. Mô hình và chiến lược cần được kiểm tra với solver đích. Thay đổi `first_fail` hoặc thứ tự giá trị có thể thay đổi thời gian tìm nghiệm và thứ tự nghiệm được phát hiện, nhưng với tìm kiếm đầy đủ và không có giới hạn dừng sớm, tập nghiệm hợp lệ của mô hình không thay đổi.

## 16. Chọn chiến lược theo mục tiêu

Chiến lược tốt phụ thuộc vào việc cần một nghiệm, cần chứng minh vô nghiệm hay cần tối ưu. Bảng sau là hướng dẫn ban đầu:

| Đặc điểm bài toán | Chiến lược nên thử | Lý do |
| --- | --- | --- |
| Miền nhỏ, ràng buộc chặt | MRV + propagation mạnh | Phát hiện miền rỗng sớm |
| Biến có ảnh hưởng tới nhiều biến khác | Degree tie-breaker | Quyết định tác động rộng hơn |
| Một số ràng buộc thường gây xung đột | dom/wdeg hoặc conflict learning | Tập trung vào phần khó |
| Chỉ cần tìm một nghiệm khả thi | LCV hoặc value heuristic theo nghiệp vụ | Tăng khả năng tìm nghiệm sớm |
| Cần chứng minh tối ưu | Branch and bound với bound tốt | Loại nhánh không thể cải thiện incumbent |
| Nhiều nghiệm đối xứng | Symmetry breaking | Tránh khám phá nghiệm tương đương |
| Mô hình tách thành các vùng độc lập | Decomposition | Giảm kích thước từng bài toán con |
| Bài toán lớn, cần nghiệm tốt nhanh | Local search hoặc heuristic | Tìm cấu hình tốt mà không duyệt toàn bộ cây |
| Dữ liệu có cấu trúc số nguyên lớn | Domain splitting | Chia miền thay vì thử từng giá trị |

Đây không phải công thức cố định. Hãy benchmark một số cấu hình trên các bộ dữ liệu đại diện, ghi lại seed và giới hạn, rồi so sánh cả chất lượng nghiệm lẫn thời gian chứng minh.

## 17. Trạng thái kết quả và ý nghĩa của giới hạn tìm kiếm

Solver có thể kết thúc với nhiều trạng thái khác nhau. Không nên gom tất cả thành “thành công” hoặc “thất bại”.

| Trạng thái | Ý nghĩa |
| --- | --- |
| `SAT` / `FEASIBLE` | Đã tìm thấy ít nhất một nghiệm thỏa ràng buộc |
| `UNSAT` / `INFEASIBLE` | Đã chứng minh không tồn tại nghiệm trong mô hình |
| `OPTIMAL` | Đã tìm được nghiệm và chứng minh giá trị mục tiêu tối ưu |
| `UNKNOWN` | Chưa xác định được có nghiệm hay không trong giới hạn đã chạy |
| `FEASIBLE, NOT PROVEN OPTIMAL` | Có nghiệm khả thi nhưng chưa chứng minh tối ưu |
| `TIMEOUT` / `INTERRUPTED` | Quá trình bị dừng bởi giới hạn hoặc yêu cầu bên ngoài; cần xem solver có incumbent hay không |

Nếu solver timeout sau khi tìm được nghiệm, có thể trả nghiệm đó cùng trạng thái chưa tối ưu. Nếu timeout trước khi tìm được nghiệm, không thể kết luận vô nghiệm. Với ứng dụng thực tế, nên lưu thời gian chạy, số node đã duyệt, số xung đột, incumbent, bound tốt nhất và gap tối ưu nếu solver cung cấp.

## 18. Tối ưu mô hình trước khi thay heuristic

Heuristic tìm kiếm quan trọng, nhưng mô hình hóa tốt thường tạo khác biệt lớn hơn việc tinh chỉnh một tham số nhỏ.

Một số hướng cải thiện:

1. Dùng miền biến chặt nhất có thể thay vì khai báo miền quá rộng.
2. Thêm các ràng buộc suy ra hợp lệ để propagation phát hiện mâu thuẫn sớm.
3. Dùng global constraint phù hợp thay cho nhiều biểu thức rời rạc nếu solver có propagator tốt.
4. Loại dữ liệu đầu vào không hợp lệ trước khi gọi solver.
5. Nhận diện cấu trúc đối xứng và thêm symmetry breaking có chứng minh.
6. Chia mô hình thành các phần độc lập hoặc dùng separator nếu có thể.
7. Cung cấp cận mục tiêu ban đầu hoặc nghiệm khả thi ban đầu khi API solver hỗ trợ.
8. Tránh tạo biến và ràng buộc dư thừa khiến mô hình lớn mà không tăng sức suy luận.

Không thêm ràng buộc chỉ vì nó có vẻ giúp solver nhanh hơn. Mỗi ràng buộc bổ sung phải là hệ quả của yêu cầu nghiệp vụ hoặc một điều kiện được phép áp dụng; nếu không, nó có thể loại bỏ nghiệm hợp lệ.

## 19. Đo lường và đọc dấu vết tìm kiếm

Khi solver chậm, hãy xem số liệu thay vì chỉ đổi heuristic ngẫu nhiên. Những chỉ số hữu ích gồm:

- Số biến và số ràng buộc sau khi tiền xử lý.
- Kích thước miền trung bình và số miền bị thu hẹp.
- Số lần phân nhánh, số node tìm kiếm và độ sâu lớn nhất.
- Số xung đột, số lần quay lui và số nogood/clause học được.
- Thời gian propagation so với thời gian branching.
- Thời điểm tìm thấy nghiệm đầu tiên và chất lượng incumbent.
- Bound tốt nhất, optimality gap và lý do dừng.
- Bộ nhớ, số lần restart và hiệu quả của từng chiến lược.

Ví dụ chẩn đoán:

- Nhiều node nhưng ít xung đột có thể cho thấy propagation yếu hoặc mô hình thiếu ràng buộc suy ra.
- Rất nhiều xung đột lặp lại ở cùng nhóm biến có thể gợi ý cần conflict learning hoặc heuristic dựa trên weighted degree.
- Tìm nghiệm đầu tiên nhanh nhưng chứng minh tối ưu lâu có thể cho thấy bound yếu.
- Thời gian propagation chiếm phần lớn có thể cho thấy propagator quá đắt hoặc một global constraint không phù hợp với cấu trúc dữ liệu.
- Số nghiệm đối xứng lớn có thể gợi ý symmetry breaking.

## 20. Kiểm thử độc lập nghiệm và chiến lược

Không nên chỉ tin rằng solver trả về một cấu hình là cấu hình đó đúng. Có thể xây dựng một validator độc lập để kiểm tra mọi ràng buộc trên nghiệm trả về.

Một quy trình kiểm thử tốt gồm:

1. Kiểm tra schema và miền giá trị đầu vào.
2. Chạy solver với cấu hình chiến lược đã ghi nhận.
3. Nếu có nghiệm, kiểm tra độc lập tất cả ràng buộc và hàm mục tiêu.
4. Với bài toán nhỏ, so sánh với brute force hoặc một solver khác để xác nhận tập nghiệm.
5. Kiểm thử trường hợp vô nghiệm đã biết và trường hợp có nhiều nghiệm.
6. Chạy với các seed hoặc heuristic khác nhau để phát hiện phụ thuộc không mong muốn.
7. Kiểm thử timeout, hủy tác vụ và trạng thái incumbent.
8. Đảm bảo việc gọi solver không tự ghi hoặc thay đổi tài nguyên nghiệp vụ trước khi nghiệm được chấp nhận.

Chiến lược tìm kiếm có thể làm thay đổi thứ tự nghiệm được tìm thấy và thời gian hoàn tất. Với solver hoàn chỉnh, nếu chạy đến kết thúc và không có giới hạn cắt cụt, thay đổi heuristic không được làm thay đổi tập nghiệm của mô hình. Nếu kết quả khác nhau, cần kiểm tra tính ngẫu nhiên, giới hạn dừng, lỗi mô hình hoặc lỗi solver.

## 21. Tách tìm nghiệm khỏi hành động nghiệp vụ

Solver nên trả về nghiệm hoặc trạng thái giải bài toán. Việc áp dụng nghiệm vào hệ thống thật cần có bước xác thực và thực thi riêng.

Ví dụ, solver tìm lịch phân ca:

1. Nhận danh sách nhân viên, ca làm, kỹ năng và giới hạn giờ.
2. Xây dựng biến cùng ràng buộc.
3. Tìm lịch khả thi hoặc tối ưu.
4. Validator kiểm tra lịch với dữ liệu nghiệp vụ hiện tại.
5. Ứng dụng hiển thị lịch để người có thẩm quyền xác nhận nếu quy trình yêu cầu.
6. Chỉ sau khi được chấp nhận mới ghi lịch vào hệ thống và gửi thông báo.

Không nên gửi email hoặc ghi lịch vào cơ sở dữ liệu ngay bên trong callback tìm kiếm hay mỗi khi solver phát hiện một nghiệm tạm. Solver có thể tìm nhiều nghiệm, quay lui hoặc thay incumbent trong lúc tối ưu. Tác dụng phụ cần được đặt sau ranh giới nghiệm đã được xác nhận, với transaction, idempotency và xử lý retry phù hợp.

## 22. Quy trình chọn và tinh chỉnh chiến lược

Có thể thực hiện theo trình tự:

1. **Xác định mục tiêu:** cần một nghiệm, mọi nghiệm, chứng minh vô nghiệm hay tối ưu?
2. **Xác định đặc trưng mô hình:** số biến, kích thước miền, mật độ ràng buộc, global constraint, đối xứng và cấu trúc đồ thị.
3. **Chọn baseline:** dùng backtracking hoàn chỉnh cùng propagation phù hợp.
4. **Thử variable ordering:** MRV/first-fail, degree, dom/wdeg hoặc impact.
5. **Thử value ordering:** LCV, min/max hoặc heuristic theo mục tiêu.
6. **Bật learning/restart nếu solver hỗ trợ:** so sánh số xung đột và thời gian tìm nghiệm.
7. **Xem xét symmetry/decomposition:** chỉ thêm khi chứng minh bảo toàn nghiệm.
8. **Với tối ưu hóa:** cải thiện incumbent và bound; theo dõi gap.
9. **Benchmark có kiểm soát:** cố định dữ liệu, seed, phiên bản, tài nguyên và giới hạn thời gian.
10. **Xác minh độc lập:** kiểm tra nghiệm và trạng thái kết thúc trước khi dùng kết quả.

## Kết luận

Solver tìm nghiệm bằng cách kết hợp phân nhánh, propagation và quay lui. Backtracking cung cấp nền tảng tìm kiếm hoàn chỉnh; MRV, degree, dom/wdeg và LCV quyết định thứ tự khám phá; forward checking và arc consistency loại giá trị không thể dùng; backjumping và nogood learning tận dụng thông tin xung đột; restart, symmetry breaking và decomposition giúp tránh những vùng tìm kiếm lãng phí.

Với bài toán tối ưu, branch and bound dùng incumbent và cận để loại nhánh không thể cải thiện kết quả. Local search có thể tìm nghiệm tốt nhanh nhưng thường không chứng minh được vô nghiệm hay tối ưu. Chiến lược phù hợp phụ thuộc cấu trúc mô hình và mục tiêu, vì vậy cần đo lường, ghi nhận trạng thái kết thúc và kiểm tra độc lập nghiệm trước khi áp dụng vào hệ thống thực tế.
