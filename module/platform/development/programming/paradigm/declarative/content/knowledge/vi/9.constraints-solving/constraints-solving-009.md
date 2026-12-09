# Không có nghiệm, hết thời gian và chưa biết kết quả

Một bộ giải ràng buộc nhận mô hình gồm biến, miền giá trị và các điều kiện phải thỏa mãn. Nhiệm vụ của nó là tìm một phép gán đáp ứng tất cả điều kiện, chứng minh rằng không có phép gán nào như vậy, hoặc báo rằng nó chưa thể kết luận. Ba kết quả này khác nhau về bản chất:

- **Không có nghiệm (UNSAT):** bộ giải đã xác định rằng không tồn tại phép gán nào thỏa mãn mô hình trong phạm vi ngữ nghĩa đang xét.
- **Có nghiệm (SAT/FEASIBLE):** bộ giải đã tìm được ít nhất một phép gán thỏa mãn các ràng buộc.
- **Chưa biết (UNKNOWN):** bộ giải chưa tìm được nghiệm hoặc chưa chứng minh được vô nghiệm; kết quả hiện tại không đủ để kết luận.

Hết thời gian, hết bộ nhớ hoặc bị dừng thường dẫn đến trạng thái chưa biết nếu chưa có kết luận chắc chắn. Một lần chạy không tìm thấy nghiệm trước khi bị dừng không chứng minh rằng bài toán vô nghiệm. Ngược lại, nếu bộ giải đã chứng minh UNSAT trước khi hết thời gian, kết luận vô nghiệm vẫn có giá trị.

Với bài toán tối ưu, còn phải phân biệt **đã tìm được nghiệm khả thi** với **đã chứng minh nghiệm tối ưu**. Một phương án đáp ứng mọi ràng buộc có thể đã được tìm thấy, trong khi bộ giải vẫn chưa chứng minh rằng không có phương án nào tốt hơn.

Đây là một phần quan trọng của lập trình khai báo. Mô hình mô tả điều kiện và mục tiêu; engine tìm kiếm, lan truyền ràng buộc và chứng minh kết quả. Ứng dụng cần đọc đúng trạng thái solver trả về để không biến “chưa biết” thành “không thể” hoặc coi một phương án chưa tối ưu là tối ưu.

## 1. Bắt đầu từ mô hình: biến, miền và ràng buộc

Một bài toán ràng buộc (Constraint Satisfaction Problem - CSP) thường được mô tả bằng ba thành phần:

1. **Biến:** các đại lượng cần xác định.
2. **Miền (domain):** tập giá trị mỗi biến được phép nhận.
3. **Ràng buộc (constraints):** điều kiện liên hệ các biến và giới hạn các phép gán hợp lệ.

Ví dụ, lập lịch hai công việc A và B:

- A bắt đầu tại thời điểm a, B bắt đầu tại thời điểm b.
- Mỗi công việc có thời lượng lần lượt là 3 và 2 đơn vị.
- B chỉ được bắt đầu sau khi A hoàn tất.
- Cả hai công việc phải hoàn thành trước thời điểm 8.

Có thể mô tả:

~~~text
Biến:
    a: thời điểm bắt đầu A
    b: thời điểm bắt đầu B

Miền:
    a thuộc 0..8
    b thuộc 0..8

Ràng buộc:
    a + 3 <= b
    b + 2 <= 8
~~~

Một phép gán hợp lệ là a = 0, b = 3. Solver có thể tìm ra phương án này mà không cần người viết chỉ định từng bước thử giá trị.

Nếu bổ sung điều kiện a >= 7, mô hình trở thành mâu thuẫn: A phải bắt đầu từ 7 trở đi, nhưng B phải bắt đầu sau A và vẫn hoàn thành trước 8. Không còn phép gán nào thỏa mãn tất cả điều kiện. Nếu bộ giải chứng minh được điều đó, kết quả là UNSAT.

Nếu bộ giải bị giới hạn thời gian trước khi hoàn tất tìm kiếm, nó có thể chỉ trả UNKNOWN. Khi ấy, mô hình vẫn có thể có nghiệm hoặc vô nghiệm; chưa có bằng chứng đủ để chọn một trong hai.

## 2. Ba loại kết quả cơ bản

| Trạng thái | Điều bộ giải biết | Có thể kết luận |
|---|---|---|
| SAT / FEASIBLE | Đã tìm được ít nhất một phép gán thỏa mãn | Bài toán khả thi; nghiệm được trả về cần được kiểm tra theo hợp đồng |
| UNSAT / INFEASIBLE | Đã chứng minh không tồn tại phép gán trong mô hình | Bài toán vô nghiệm trong miền và ngữ nghĩa đã khai báo |
| UNKNOWN / INDETERMINATE | Chưa có nghiệm hoặc chưa chứng minh được vô nghiệm | Chưa thể kết luận khả thi hay vô nghiệm |

Tên trạng thái cụ thể khác nhau giữa SMT solver, SAT solver, CP solver và công cụ tối ưu hóa. Cần đọc tài liệu API thay vì giả định mọi solver dùng cùng enum hoặc cùng quy ước.

### SAT: có ít nhất một nghiệm

Với bài toán thỏa mãn, một nghiệm là một phép gán cụ thể cho mọi biến cần thiết, sao cho tất cả ràng buộc đều đúng.

~~~text
Biến:
    x thuộc 0..10
    y thuộc 0..10

Ràng buộc:
    x + y = 10
    x >= 3
    y >= 2
~~~

Phép gán x = 3, y = 7 là một nghiệm. Một nghiệm khác có thể là x = 4, y = 6. Khi mục tiêu chỉ là xác định bài toán có khả thi hay không, tìm được một nghiệm đã đủ để kết luận SAT.

SAT không có nghĩa nghiệm duy nhất. Nếu nhiều phép gán thỏa mãn, solver có thể trả về một trong số đó theo chiến lược tìm kiếm, heuristic, thứ tự biến, seed hoặc cấu hình.

### UNSAT: đã chứng minh không có nghiệm

Xét mô hình:

~~~text
Biến:
    x là số nguyên

Ràng buộc:
    x >= 8
    x <= 5
~~~

Không có số nguyên nào thỏa mãn đồng thời hai điều kiện. Đây là mâu thuẫn trực tiếp, nên solver có thể chứng minh UNSAT rất nhanh.

Với mô hình lớn, mâu thuẫn có thể không hiển lộ ngay. Solver phải lan truyền ràng buộc, phân nhánh, suy luận hoặc xây dựng bằng chứng để loại trừ mọi khả năng. Chỉ khi quá trình chứng minh hoàn tất mới được kết luận UNSAT.

UNSAT luôn gắn với **mô hình cụ thể**: miền biến, ràng buộc, giả định, phiên bản dữ liệu và lý thuyết mà solver hỗ trợ. Nó không chứng minh rằng yêu cầu nghiệp vụ ngoài đời là bất khả thi nếu mô hình hóa sai hoặc bỏ sót một phương án hợp lệ.

### UNKNOWN: chưa đủ cơ sở để kết luận

UNKNOWN có thể xuất hiện khi:

- Hết thời gian trước khi tìm được nghiệm hoặc chứng minh vô nghiệm.
- Hết bộ nhớ hoặc đạt giới hạn tài nguyên.
- Solver bị hủy bởi ứng dụng hoặc người vận hành.
- Công cụ gặp một phần ngữ nghĩa chưa hỗ trợ hoặc không thể quyết định trong giới hạn hiện tại.
- Quy trình tìm kiếm không đầy đủ hoặc dùng heuristic không bảo đảm chứng minh.
- Một lời gọi solver bị giới hạn bởi số bước, số lần phân nhánh hoặc giới hạn riêng của API.

UNKNOWN không có nghĩa là “không có nghiệm”. Nó chỉ nói rằng lần chạy này chưa cung cấp kết luận. Ứng dụng cần giữ trạng thái đó riêng biệt thay vì ánh xạ nó thành false, UNSAT hoặc INFEASIBLE.

## 3. Vì sao solver có thể chưa tìm được câu trả lời?

Constraint solver thường kết hợp hai nhóm kỹ thuật: **constraint propagation** để thu hẹp miền giá trị và **search** để khám phá các phép gán còn lại.

### Constraint propagation

Propagation suy ra các giới hạn mới từ ràng buộc hiện có. Ví dụ:

~~~text
x thuộc 0..10
y thuộc 0..10
x + y = 10
x >= 7
~~~

Từ x >= 7 và x + y = 10, solver có thể suy ra y <= 3. Miền của y được thu hẹp từ 0..10 xuống 0..3 mà chưa cần thử mọi giá trị.

Nếu các miền trở nên rỗng, solver phát hiện mâu thuẫn. Với ví dụ trên, nếu thêm y >= 5, propagation có thể suy ra y vừa <= 3 vừa >= 5; miền hợp lệ rỗng và mô hình vô nghiệm.

### Search và phân nhánh

Nếu propagation chưa đủ để xác định nghiệm hoặc mâu thuẫn, solver có thể chọn biến, chia miền thành các trường hợp và tiếp tục tìm kiếm. Một chiến lược có thể thử:

~~~text
x = 0
hoặc
x != 0
~~~

Sau mỗi nhánh, solver tiếp tục propagation. Nếu nhánh mâu thuẫn, nó quay lui và thử nhánh khác. Một số solver dùng conflict learning để ghi nhớ tổ hợp điều kiện dẫn đến mâu thuẫn, giúp tránh lặp lại các nhánh tương tự.

Search có thể rất tốn kém. Số tổ hợp tăng nhanh khi có nhiều biến, miền lớn và các ràng buộc tương tác phức tạp. Một solver có thể tìm thấy nghiệm đầu tiên nhanh nhưng mất rất lâu để chứng minh rằng không còn nghiệm nào khác.

### Vì sao tìm nghiệm và chứng minh vô nghiệm có độ khó khác nhau?

Để chứng minh SAT, đôi khi chỉ cần một phép gán hợp lệ. Để chứng minh UNSAT, solver thường phải loại trừ toàn bộ không gian tìm kiếm hoặc đưa ra một chứng minh mâu thuẫn hợp lệ.

Do đó, cùng một mô hình có thể có hành vi:

- Tìm được một nghiệm sau vài giây.
- Nhưng cần nhiều phút hoặc lâu hơn để chứng minh nghiệm đó là duy nhất hoặc để liệt kê tất cả nghiệm.
- Hoặc cần thời gian đáng kể để chứng minh không có nghiệm nào.

Không nên đánh giá độ khó của bài toán chỉ dựa trên thời gian tìm được nghiệm đầu tiên.

## 4. Hết thời gian là một trạng thái vận hành, không phải kết luận toán học

Giới hạn thời gian (timeout) thường cần thiết để bảo vệ dịch vụ khỏi một bài toán quá khó hoặc đầu vào bất thường. Nhưng timeout chỉ giới hạn thời gian chạy; nó không thay đổi tính khả thi thực sự của mô hình.

Ví dụ, một solver chạy trong 5 giây và không tìm được nghiệm. Có ít nhất ba khả năng:

1. Mô hình vô nghiệm nhưng solver chưa hoàn thành chứng minh.
2. Mô hình có nghiệm nhưng solver chưa khám phá được.
3. Mô hình có nghiệm và solver đã gần tìm thấy, nhưng bị dừng trước khi hoàn tất bước xác nhận hoặc trả kết quả.

Trong cả ba trường hợp, nếu solver chưa chứng minh được điều gì, kết quả phải được xử lý như UNKNOWN hoặc trạng thái timeout tương ứng của API.

### Phân biệt nguyên nhân dừng

| Nguyên nhân | Ý nghĩa | Hành động phù hợp |
|---|---|---|
| Time limit | Đã chạm giới hạn thời gian | Ghi nhận UNKNOWN/TIMEOUT, xem xét tăng ngân sách hoặc cải thiện mô hình |
| Memory limit | Không còn đủ bộ nhớ | Giảm kích thước mô hình, thay chiến lược hoặc cấp tài nguyên phù hợp |
| User cancellation | Có yêu cầu dừng từ bên ngoài | Ghi trạng thái CANCELLED; không tự suy ra UNSAT |
| Node/branch limit | Đã đạt giới hạn tìm kiếm | Kết quả chưa kết luận nếu chưa có chứng minh |
| Solver error | Công cụ không hoàn thành theo hợp đồng | Phân loại lỗi riêng, lưu log và kiểm tra phiên bản/cấu hình |
| Proof completed | Đã có chứng minh SAT hoặc UNSAT | Có thể công bố kết luận tương ứng |

Một số API biểu diễn timeout bằng UNKNOWN kèm reason; một số API có trạng thái TIMEOUT hoặc INTERRUPTED riêng. Hãy giữ cả trạng thái chính và thông tin nguyên nhân nếu công cụ cung cấp.

### Timeout sau khi đã tìm được nghiệm

Với bài toán chỉ cần một nghiệm, nếu solver đã trả về một nghiệm hợp lệ trước khi timeout, ứng dụng có thể dùng nghiệm đó sau khi kiểm tra. Tuy nhiên, cần phân biệt thời điểm solver đã xác nhận nghiệm và thời điểm ứng dụng nhận được kết quả.

Với bài toán tối ưu, một nghiệm khả thi tìm được trước timeout chỉ là incumbent (nghiệm tốt nhất hiện biết). Solver có thể chưa chứng minh nó là tối ưu. Trạng thái cần thể hiện cả:

- Có nghiệm khả thi hay chưa.
- Giá trị mục tiêu của nghiệm tốt nhất hiện biết.
- Cận dưới hoặc cận trên chứng minh được, nếu solver cung cấp.
- Đã chứng minh tối ưu hay chưa.

Không nên bỏ nghiệm khả thi chỉ vì solver chưa chứng minh tối ưu, nhưng cũng không được trình bày nó như kết quả tối ưu đã được xác nhận.

## 5. Bài toán tối ưu: feasible khác optimal

Một bài toán tối ưu tìm nghiệm thỏa mãn các ràng buộc đồng thời tối thiểu hóa hoặc tối đa hóa hàm mục tiêu.

Ví dụ lập lịch:

~~~text
Biến:
    startA, startB là thời điểm bắt đầu hai công việc

Ràng buộc:
    startA >= 0
    startB >= 0
    startA + durationA <= startB
    startB + durationB <= deadline

Mục tiêu:
    minimize startB + durationB
~~~

Một lịch thỏa mãn các ràng buộc là feasible. Lịch có thời điểm hoàn thành sớm nhất trong tất cả lịch feasible là optimal.

Giả sử solver tìm được lịch hoàn thành ở thời điểm 12. Sau đó nó chứng minh rằng không thể hoàn thành trước thời điểm 10. Khi đó:

- Incumbent = 12.
- Best bound = 10.
- Optimality chưa được chứng minh vì còn khoảng cách giữa nghiệm hiện có và cận.

Nếu solver tiếp tục tìm được lịch ở thời điểm 10 và chứng minh cận tốt nhất cũng là 10, nó đã chứng minh tối ưu.

### Optimality gap

Trong tối ưu hóa số, solver thường duy trì nghiệm khả thi tốt nhất và một cận cho nghiệm tối ưu. Khoảng cách giữa hai giá trị là optimality gap. Cách tính và cách báo cáo gap phụ thuộc bài toán min/max và solver.

Với bài toán minimization:

- Incumbent là một giá trị mục tiêu khả thi, ví dụ 120.
- Lower bound là cận dưới đã chứng minh, ví dụ 100.
- Khoảng cách tuyệt đối là 20; solver chưa thể khẳng định giá trị 120 là tối ưu.

Nếu giới hạn thời gian kết thúc ở đây, kết quả có thể là feasible but not proven optimal. Đây không phải UNSAT và cũng không phải không có nghiệm.

### Vô nghiệm trong bài toán tối ưu

Nếu solver chứng minh không tồn tại phép gán thỏa mãn các ràng buộc, bài toán tối ưu cũng không có miền khả thi. Không có giá trị tối ưu để trả về.

Nếu solver không tìm được nghiệm trước timeout, chưa thể phân biệt:

- Mô hình thật sự vô nghiệm.
- Mô hình có nghiệm nhưng chưa tìm thấy.

Do đó, không được báo “không thể lập lịch” chỉ vì solver chưa tìm ra lịch trong ngân sách thời gian.

## 6. Ví dụ SMT: SAT, UNSAT và UNKNOWN

SMT solver kiểm tra tính thỏa mãn của các công thức trên một hoặc nhiều lý thuyết, chẳng hạn số nguyên, số thực, mảng, bit-vector hoặc uninterpreted functions.

Một ví dụ UNSAT đơn giản:

~~~lisp
(declare-const x Int)
(assert (>= x 8))
(assert (<= x 5))
(check-sat)
~~~

Không có số nguyên nào vừa lớn hơn hoặc bằng 8 vừa nhỏ hơn hoặc bằng 5. Solver có thể trả về unsat.

Một ví dụ SAT:

~~~lisp
(declare-const x Int)
(assert (>= x 3))
(assert (<= x 5))
(check-sat)
~~~

Solver có thể trả sat và cung cấp một model, chẳng hạn x = 3. Model là một phép diễn giải các hằng/biến sao cho các assertion đều đúng.

Với công thức phức tạp hơn, solver có thể trả unknown nếu lý thuyết hoặc cấu trúc bài toán nằm ngoài khả năng quyết định của cấu hình đang dùng, hoặc do giới hạn tài nguyên. UNKNOWN là câu trả lời có chủ đích của solver: công cụ không khẳng định SAT cũng không khẳng định UNSAT.

Trong SMT-LIB, có thể hỏi reason-unknown sau khi nhận unknown nếu solver hỗ trợ. Khi tích hợp, nên lưu cả reason và trạng thái thay vì chỉ ghi một thông báo chung “failed”.

## 7. Kiểm tra UNSAT: mâu thuẫn ở đâu?

Khi solver trả UNSAT, bước tiếp theo thường là tìm hiểu tập điều kiện nào khiến mô hình vô nghiệm. Điều này đặc biệt quan trọng với mô hình nghiệp vụ có hàng trăm hoặc hàng nghìn ràng buộc.

### Unsatisfiable core

Một số SMT/SAT solver có thể trả về unsatisfiable core: một tập con các assertion đủ để chứng minh mô hình vô nghiệm. Core giúp thu hẹp phạm vi điều tra.

Ví dụ:

~~~text
Ràng buộc A: tuổi >= 18
Ràng buộc B: tuổi <= 15
Ràng buộc C: quốc gia = "VN"
Ràng buộc D: trạng thái = "ACTIVE"
~~~

Nếu core chỉ gồm A và B, có thể thấy mâu thuẫn nằm ở điều kiện tuổi. C và D không cần thiết để chứng minh mâu thuẫn trong trường hợp này.

Unsat core không nhất thiết là tập nhỏ nhất (minimum unsatisfiable subset). Nó chỉ cần đủ để chứng minh mâu thuẫn theo hợp đồng của API. Một số công cụ có chức năng tìm core tối thiểu hoặc hỗ trợ giả định (assumptions), nhưng chi phí có thể cao hơn.

### Conflict explanation trong CSP

Trong constraint programming, solver có thể lưu nguyên nhân dẫn đến thất bại của một nhánh. Conflict learning sử dụng thông tin này để tránh lặp lại những tổ hợp lựa chọn đã biết là không thể.

Với ứng dụng, có thể ánh xạ ràng buộc kỹ thuật sang mã nghiệp vụ, ví dụ:

- RESOURCE_CAPACITY: tổng nhu cầu vượt tài nguyên.
- DEADLINE: thời lượng tối thiểu vượt hạn chót.
- MUTUAL_EXCLUSION: hai công việc không thể chạy đồng thời.
- ELIGIBILITY: đối tượng không thỏa điều kiện tham gia.

Nhờ vậy, thông báo cho người dùng có thể giải thích nhóm điều kiện mâu thuẫn mà không phơi bày chi tiết nội bộ của solver.

## 8. Kiểm tra SAT: nghiệm trả về có thực sự hợp lệ?

Khi solver trả SAT hoặc FEASIBLE, không nên chỉ tin vào một object kết quả mà không xác minh theo hợp đồng ứng dụng.

Một quy trình kiểm tra hữu ích:

1. Xác nhận trạng thái solver là SAT/FEASIBLE.
2. Đọc đầy đủ phép gán cho các biến cần thiết.
3. Kiểm tra miền của từng giá trị.
4. Đánh giá lại các ràng buộc quan trọng bằng validator độc lập nếu có thể.
5. Kiểm tra các bất biến nghiệp vụ không được mã hóa trong solver.
6. Lưu phiên bản mô hình, dữ liệu và cấu hình để có thể tái hiện.

Ví dụ, solver lập lịch có thể trả:

~~~text
startA = 2
startB = 5
durationA = 3
durationB = 2
deadline = 8
~~~

Validator độc lập kiểm tra:

- startA >= 0.
- startA + durationA <= startB.
- startB + durationB <= deadline.

Nếu tất cả điều kiện đều đúng, phương án là khả thi theo các ràng buộc đã kiểm tra. Validator cũng có thể phát hiện lỗi chuyển đổi đơn vị, làm tròn hoặc mapping giữa mô hình solver và mô hình nghiệp vụ.

## 9. Phân biệt vô nghiệm thật với mô hình hóa sai

UNSAT là kết luận chính xác về mô hình đã đưa cho solver. Nhưng mô hình có thể không phản ánh đúng yêu cầu thực tế.

Các nguyên nhân thường gặp:

- Miền biến quá hẹp, vô tình loại bỏ phương án hợp lệ.
- Dùng nhầm đơn vị, ví dụ phút và giờ.
- Ràng buộc biên dùng < thay vì <=.
- Bỏ sót một trạng thái hợp lệ hoặc một loại tài nguyên.
- Mã hóa quan hệ nghiệp vụ theo chiều ngược.
- Dữ liệu đầu vào chứa giá trị mặc định hoặc dữ liệu cũ.
- Hai quy tắc nghiệp vụ đang mâu thuẫn thực sự.

Ví dụ, nghiệp vụ cho phép công việc bắt đầu đúng hạn chót, nhưng mô hình viết:

~~~text
finishTime < deadline
~~~

thay vì:

~~~text
finishTime <= deadline
~~~

Một lịch kết thúc đúng thời điểm deadline bị loại khỏi mô hình. Nếu đây là phương án duy nhất, solver trả UNSAT là đúng theo mô hình, nhưng mô hình hóa đã sai so với nghiệp vụ.

Khi nhận UNSAT, cần xem lại dữ liệu và ràng buộc trước khi kết luận yêu cầu kinh doanh bất khả thi. Unsat core hoặc conflict explanation có thể giúp tìm lỗi nhanh hơn.

## 10. Xử lý UNKNOWN và timeout trong ứng dụng

Ứng dụng nên thiết kế kết quả có trạng thái rõ ràng thay vì chỉ trả một boolean.

Ví dụ kiểu kết quả:

~~~java
enum SolveStatus {
    SAT,
    UNSAT,
    UNKNOWN,
    TIMEOUT,
    CANCELLED,
    ERROR
}

record SolveResult<T>(
    SolveStatus status,
    T solution,
    String reason
) {}
~~~

Đây là mô hình minh họa; trạng thái thực tế cần khớp với solver và API được sử dụng. Với bài toán tối ưu, kết quả nên bổ sung thông tin như incumbent, objective value, best bound, optimality gap và cờ đã chứng minh tối ưu.

### Chính sách theo từng trạng thái

| Kết quả | Cách ứng dụng nên phản hồi |
|---|---|
| SAT | Kiểm tra và trả nghiệm khả thi |
| UNSAT | Báo không có phương án trong mô hình; cung cấp lý do hoặc nhóm ràng buộc nếu có |
| UNKNOWN | Nêu rõ chưa thể kết luận; có thể thử cấu hình khác hoặc yêu cầu thêm thông tin |
| TIMEOUT | Ghi nhận thời gian dừng, giữ nghiệm khả thi nếu có và báo chưa chứng minh được kết luận |
| CANCELLED | Ghi nhận yêu cầu hủy; không chuyển thành UNSAT |
| ERROR | Phân loại lỗi solver/hệ thống, lưu log và không diễn giải như kết quả toán học |

Không nên tự động retry vô hạn. Retry cần có ngân sách, giới hạn đồng thời và chính sách backoff. Một bài toán timeout lặp lại có thể cần mô hình hóa lại, thêm heuristic, chia bài toán hoặc thay đổi chiến lược tìm kiếm thay vì chỉ tăng thời gian.

### Nên lưu gì để chẩn đoán?

- Mã bài toán hoặc request ID.
- Hash hoặc phiên bản mô hình.
- Phiên bản dữ liệu đầu vào và thời điểm snapshot.
- Solver, phiên bản, cấu hình, seed và số worker.
- Time limit, memory limit và các giới hạn tìm kiếm.
- Trạng thái kết thúc và reason code.
- Thời gian chạy, số nút tìm kiếm, số conflict hoặc metric solver cung cấp.
- Nghiệm khả thi tốt nhất và bound nếu có.

Thông tin này giúp phân biệt bài toán khó, mô hình mâu thuẫn, dữ liệu sai và lỗi vận hành.

## 11. Cải thiện mô hình khi solver thường xuyên UNKNOWN

Nếu nhiều bài toán thường xuyên timeout hoặc UNKNOWN, cần xem xét cả mô hình lẫn cách chạy.

### Thu hẹp miền có căn cứ

Miền quá rộng làm không gian tìm kiếm lớn. Có thể thêm giới hạn dựa trên nghiệp vụ đã được xác nhận, nhưng không được cắt miền chỉ để solver chạy nhanh nếu việc đó loại bỏ nghiệm hợp lệ.

### Mã hóa ràng buộc mạnh hơn

Một biểu diễn tốt có thể giúp propagation phát hiện mâu thuẫn sớm. Ví dụ, thay vì mã hóa một điều kiện phức tạp bằng nhiều biểu thức rời rạc, dùng global constraint phù hợp như all-different, cumulative hoặc scheduling constraint nếu solver hỗ trợ.

### Chọn thứ tự biến và giá trị

Heuristic như chọn biến có miền nhỏ nhất (minimum remaining values), chọn biến tham gia nhiều ràng buộc hoặc thử giá trị có khả năng dẫn đến nghiệm sớm có thể cải thiện hiệu năng. Đây là hướng dẫn tìm kiếm, không thay đổi tập nghiệm nếu được áp dụng đúng.

### Dùng nghiệm khởi tạo hoặc warm start

Với bài toán tối ưu, một nghiệm khả thi ban đầu tốt giúp có incumbent sớm. Solver vẫn cần chứng minh optimality nếu ứng dụng yêu cầu tối ưu tuyệt đối.

### Chia bài toán

Nếu các phần có thể giải độc lập hoặc có cấu trúc phân cấp, có thể giải theo giai đoạn. Tuy nhiên, chia nhỏ phải bảo toàn tương tác giữa các ràng buộc; nếu tách mất ràng buộc liên kết, nghiệm từng phần có thể không ghép được thành nghiệm toàn cục.

### Điều chỉnh ngân sách theo mức độ quan trọng

Không phải mọi yêu cầu đều cần cùng time limit. Có thể dùng ngân sách ngắn cho kiểm tra nhanh, ngân sách dài hơn cho lập lịch quan trọng, hoặc chạy nền để cải thiện nghiệm. Hợp đồng API cần nêu rõ khi nào trả nghiệm khả thi, khi nào chờ chứng minh tối ưu và khi nào trả UNKNOWN.

## 12. Kiểm thử các trạng thái solver

Kiểm thử không nên chỉ có một trường hợp SAT. Cần xây dựng bộ ca đại diện:

| Ca kiểm thử | Mục tiêu |
|---|---|
| Mô hình có nghiệm rõ ràng | Xác nhận solver trả SAT/FEASIBLE và nghiệm hợp lệ |
| Mô hình mâu thuẫn trực tiếp | Xác nhận UNSAT |
| Mô hình khó có timeout thấp | Xác nhận timeout không bị ánh xạ thành UNSAT |
| Mô hình tối ưu có incumbent | Xác nhận phân biệt feasible và optimal |
| Bài toán có nhiều nghiệm | Không giả định nghiệm trả về là duy nhất |
| Miền rỗng hoặc dữ liệu biên | Phát hiện lỗi tạo miền và ràng buộc biên |
| Yêu cầu hủy | Xác nhận CANCELLED được xử lý riêng |
| Solver phát sinh lỗi | Xác nhận ERROR không bị diễn giải như kết quả toán học |

Ngoài ra:

- Kiểm thử validator độc lập với các nghiệm được trả về.
- Kiểm tra tính nhất quán khi thay đổi seed hoặc số worker.
- Chạy lại với phiên bản solver mới để phát hiện thay đổi hiệu năng hoặc trạng thái.
- Với UNSAT, kiểm tra unsat core hoặc proof artifact nếu công cụ hỗ trợ.
- Với tối ưu, xác nhận objective value, bound và gap được diễn giải đúng.

Một bài test timeout không nên phụ thuộc vào thời gian chính xác của máy CI. Thay vào đó, dùng giới hạn có kiểm soát hoặc mock lớp tích hợp để xác nhận ứng dụng xử lý trạng thái TIMEOUT/UNKNOWN đúng cách; vẫn cần một số integration test thực tế để đo hành vi solver.

## 13. Checklist trước khi công bố kết quả

Trước khi trả kết quả cho người dùng hoặc hệ thống gọi, hãy kiểm tra:

1. Solver đã trả SAT, UNSAT, UNKNOWN, TIMEOUT hay trạng thái riêng nào?
2. Có nghiệm khả thi được trả về không?
3. Nghiệm đã được xác minh theo miền và ràng buộc chưa?
4. Nếu UNSAT, kết luận áp dụng cho đúng phiên bản mô hình và dữ liệu nào?
5. Nếu UNKNOWN, nguyên nhân là timeout, giới hạn tài nguyên, hủy hay giới hạn lý thuyết?
6. Nếu tối ưu, đã chứng minh optimality hay chỉ có incumbent?
7. Có bound và optimality gap để báo cáo không?
8. Có thể cung cấp unsat core hoặc lý do nghiệp vụ dễ hiểu không?
9. Ứng dụng có giữ UNKNOWN tách biệt với false/UNSAT không?
10. Log có đủ thông tin để tái hiện và điều tra không?

## Kết luận

UNSAT là một kết luận đã được chứng minh về mô hình; TIMEOUT và UNKNOWN chỉ cho biết solver chưa kết luận trong lần chạy đó. SAT cho biết đã có ít nhất một phép gán hợp lệ, nhưng trong bài toán tối ưu, nghiệm khả thi chưa chắc đã là nghiệm tối ưu. Hãy tách trạng thái toán học khỏi nguyên nhân vận hành, xác minh nghiệm, lưu bằng chứng và thiết kế API để giữ riêng các trường hợp chưa biết. Khi đó, hệ thống khai báo có thể báo cáo trung thực điều đã chứng minh, điều đã tìm được và điều vẫn còn chưa rõ.
