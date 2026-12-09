# Đặc tả bài toán xếp lịch bằng biến, miền giá trị và ràng buộc

## Mục tiêu học tập

Sau bài thực hành này, bạn có thể:

- Chuyển yêu cầu xếp lịch bằng ngôn ngữ tự nhiên thành một mô hình khai báo.
- Xác định biến quyết định, miền giá trị của từng biến và các ràng buộc giữa chúng.
- Phân biệt ràng buộc cứng với sở thích cần tối ưu.
- Đọc một mô hình constraint đơn giản, hiểu vai trò của solver và kiểm tra nghiệm do solver trả về.
- Nhận ra khi mô hình thiếu điều kiện, bị ràng buộc quá mức hoặc chưa mô tả đúng nghiệp vụ.

## 1. Bài toán cần giải quyết

Một đơn vị đào tạo cần xếp lịch cho ba buổi học:

| Buổi học | Số người tham dự | Điều kiện riêng |
|---|---:|---|
| Intro | 18 | Giảng viên không thể dạy vào sáng thứ Ba |
| SQL | 24 | Giảng viên không thể dạy vào sáng thứ Hai |
| ConstraintLab | 32 | Dùng chung thiết bị với buổi SQL |

Có hai phòng:

| Phòng | Sức chứa |
|---|---:|
| Small | 20 người |
| Large | 40 người |

Các khung giờ có thể sử dụng là sáng thứ Hai (`MonAM`), chiều thứ Hai (`MonPM`) và sáng thứ Ba (`TueAM`). Giảng viên của Intro và SQL là cùng một người. SQL và ConstraintLab cần dùng chung một bộ thiết bị nên không thể diễn ra đồng thời. Mỗi phòng chỉ tổ chức được một buổi trong cùng một khung giờ.

Yêu cầu là tìm một cách gán khung giờ và phòng cho từng buổi sao cho tất cả điều kiện đều đúng. Ta chưa cần chỉ dẫn máy phải xếp Intro trước hay chọn phòng Small trước. Ta mô tả một lịch hợp lệ trông như thế nào, sau đó để bộ giải tìm cách gán phù hợp.

Đây là cách tiếp cận của lập trình khai báo (*declarative programming*): mô tả kết quả, quy tắc hoặc trạng thái mong muốn thay vì tuần tự hóa mọi bước xử lý. Với bài toán xếp lịch, một ngôn ngữ đặc tả ràng buộc (constraint DSL) cho phép diễn đạt trực tiếp các quan hệ giữa những lựa chọn chưa biết.

## 2. Ba thành phần của mô hình

### Biến quyết định

Biến biểu diễn một lựa chọn mà solver cần tìm. Với mỗi buổi học `s`, ta cần hai biến:

- `slot[s]`: khung giờ của buổi học `s`.
- `room[s]`: phòng được gán cho buổi học `s`.

Ví dụ, `slot[Intro] = MonAM` và `room[Intro] = Small` có nghĩa là Intro được tổ chức vào sáng thứ Hai tại phòng Small. Đây là giá trị của một nghiệm, chưa phải dữ liệu đầu vào cố định.

### Miền giá trị

Miền giá trị (*domain*) liệt kê những giá trị một biến được phép nhận. Ban đầu:

- `slot[s]` có thể thuộc `{MonAM, MonPM, TueAM}`.
- `room[s]` có thể thuộc `{Small, Large}`.

Các điều kiện riêng có thể thu hẹp miền. Intro không thể nhận `TueAM`; SQL không thể nhận `MonAM`. Xét sức chứa, SQL và ConstraintLab không thể dùng Small vì lần lượt cần 24 và 32 chỗ. Vì vậy, miền phòng thực tế của hai buổi này chỉ còn `{Large}`.

Miền càng sát nghiệp vụ thì solver càng ít phải xem xét những lựa chọn vô nghĩa. Tuy nhiên, không nên loại bỏ một giá trị hợp lệ chỉ vì nó ít được ưa thích; sở thích thường nên được biểu diễn bằng chi phí tối ưu ở bước sau.

### Ràng buộc

Ràng buộc (*constraint*) mô tả điều kiện mà các biến phải đồng thời thỏa mãn. Trong bài toán này có các nhóm sau:

1. **Sức chứa:** phòng được chọn phải đủ chỗ cho số người tham dự.
2. **Khả dụng:** Intro không ở `TueAM`, SQL không ở `MonAM`.
3. **Xung đột giảng viên:** Intro và SQL phải ở hai khung giờ khác nhau.
4. **Xung đột thiết bị:** SQL và ConstraintLab phải ở hai khung giờ khác nhau.
5. **Xung đột phòng:** hai buổi bất kỳ không được dùng cùng một phòng trong cùng một khung giờ.

Điều kiện cuối không yêu cầu mọi buổi phải có khung giờ khác nhau. Hai buổi vẫn có thể diễn ra đồng thời nếu dùng hai phòng khác nhau và không chia sẻ giảng viên hoặc thiết bị. Đây là điểm quan trọng khi xác định đúng mức độ ràng buộc.

## 3. Viết mô hình dưới dạng quan hệ

Gọi `S` là tập buổi học, `T` là tập khung giờ và `R` là tập phòng. Với mỗi buổi `s`, ta tìm:

\[
t_s \in T, \qquad r_s \in R
\]

Điều kiện sức chứa:

\[
capacity(r_s) \ge attendees(s) \quad \forall s \in S
\]

Điều kiện khả dụng:

\[
t_{Intro} \ne TueAM, \qquad t_{SQL} \ne MonAM
\]

Điều kiện giảng viên và thiết bị:

\[
t_{Intro} \ne t_{SQL}, \qquad
t_{SQL} \ne t_{ConstraintLab}
\]

Với mọi cặp buổi học khác nhau `a` và `b`, điều kiện không trùng phòng được viết:

\[
(t_a \ne t_b) \lor (r_a \ne r_b)
\]

Phép tuyển `\lor` có nghĩa là ít nhất một trong hai điều phải đúng: hai buổi khác giờ hoặc hai buổi khác phòng. Do đó, cặp buổi cùng giờ nhưng khác phòng vẫn hợp lệ.

Các biểu thức trên xác định tập nghiệm có thể chấp nhận. Chúng chưa chỉ định solver phải gán biến theo thứ tự nào, dùng thuật toán tìm kiếm nào hoặc thử giá trị nào trước.

## 4. Mô hình hoàn chỉnh bằng MiniZinc

MiniZinc là một DSL thường dùng để mô tả bài toán constraint. Ta khai báo tập giá trị, biến và ràng buộc; solver được cấu hình cho mô hình sẽ tìm nghiệm.

```minizinc
enum SESSION = { Intro, SQL, ConstraintLab };
enum SLOT = { MonAM, MonPM, TueAM };
enum ROOM = { Small, Large };

array[SESSION] of int: attendees = [18, 24, 32];
array[ROOM] of int: capacity = [20, 40];

array[SESSION] of var SLOT: slot;
array[SESSION] of var ROOM: room;

% Phòng được chọn phải đủ sức chứa.
constraint forall(s in SESSION) (
    capacity[room[s]] >= attendees[s]
);

% Khả dụng của giảng viên.
constraint slot[Intro] != TueAM;
constraint slot[SQL] != MonAM;

% Intro và SQL có cùng giảng viên.
constraint slot[Intro] != slot[SQL];

% SQL và ConstraintLab dùng chung thiết bị.
constraint slot[SQL] != slot[ConstraintLab];

% Không có hai buổi trong cùng một phòng và cùng một khung giờ.
constraint forall(a in SESSION, b in SESSION where a != b) (
    slot[a] != slot[b] \/ room[a] != room[b]
);

solve satisfy;

output [
    show(s) ++ ": " ++ show(slot[s]) ++ " / " ++ show(room[s]) ++ "\n"
    | s in SESSION
];
```

Một số điểm cần chú ý:

- `enum` tạo các tập giá trị có tên, giúp tránh nhầm lẫn giữa những số nguyên đại diện cho khung giờ hoặc phòng.
- `var SLOT` và `var ROOM` khai báo biến mà giá trị sẽ do solver tìm.
- `forall` áp dụng một điều kiện cho mọi phần tử hoặc mọi cặp phần tử trong tập chỉ định.
- `solve satisfy` yêu cầu tìm một nghiệm thỏa tất cả ràng buộc. Nó không yêu cầu nghiệm tốt nhất theo một tiêu chí phụ.
- Trong điều kiện xung đột phòng, biểu thức `a != b` loại cặp một buổi so với chính nó. Việc xét cả hai thứ tự của một cặp chỉ lặp lại cùng một điều kiện, không làm thay đổi tập nghiệm.

Một nghiệm hợp lệ có thể là:

| Buổi học | Khung giờ | Phòng | Kiểm tra |
|---|---|---|---|
| Intro | MonAM | Small | 18 ≤ 20; giảng viên khả dụng |
| SQL | MonPM | Large | 24 ≤ 40; giảng viên khả dụng |
| ConstraintLab | TueAM | Large | 32 ≤ 40; không trùng giờ với SQL |

Solver có thể trả về một nghiệm khác. Điều quan trọng là mọi nghiệm được chấp nhận đều phải thỏa cùng một tập ràng buộc, chứ không nhất thiết giống bảng minh họa.

## 5. Solver thực thi mô hình như thế nào?

Mô hình khai báo không tự chạy theo thứ tự các dòng `constraint`. Solver thường thực hiện các công việc chính sau:

1. **Phân tích mô hình:** kiểm tra cú pháp, kiểu dữ liệu, tập chỉ số và biểu thức ràng buộc.
2. **Lan truyền ràng buộc:** dùng các điều kiện đã biết để thu hẹp miền biến. Chẳng hạn, sức chứa khiến `room[SQL]` và `room[ConstraintLab]` chỉ còn `Large`.
3. **Tìm kiếm:** nếu chưa suy ra được tất cả giá trị, solver chọn một biến, thử một giá trị trong miền rồi lan truyền tiếp.
4. **Quay lui:** nếu một lựa chọn dẫn đến mâu thuẫn, solver loại nhánh đó và thử lựa chọn khác.
5. **Trả kết quả:** solver có thể tìm được nghiệm, chứng minh không tồn tại nghiệm hoặc dừng mà chưa kết luận được, tùy loại solver và giới hạn chạy.

Thứ tự khai báo ràng buộc trong mã không phải là lịch thực thi bắt buộc. Solver có thể sắp xếp lại phép suy luận, chọn biến theo heuristic và tận dụng cấu trúc của mô hình. Vì vậy, hai mô hình tương đương về logic có thể có thời gian giải khác nhau, dù chúng mô tả cùng một tập nghiệm.

Với bài toán chỉ cần một lịch hợp lệ, `solve satisfy` là đủ. Khi có nhiều lịch hợp lệ và ta muốn chọn lịch tốt hơn, cần thêm hàm mục tiêu.

## 6. Ràng buộc cứng và sở thích cần tối ưu

**Ràng buộc cứng** phải luôn đúng, ví dụ sức chứa phòng, giờ làm việc của giảng viên và việc không thể dùng cùng một thiết bị cho hai buổi đồng thời. Nếu vi phạm một điều kiện cứng, lịch không hợp lệ.

**Sở thích** mô tả điều nên ưu tiên, ví dụ một giảng viên thích dạy buổi sáng hoặc đơn vị muốn hạn chế số buổi vào thứ Ba. Không nên biến một sở thích thành ràng buộc cứng nếu nghiệp vụ vẫn cho phép ngoại lệ.

Có thể gán chi phí cho từng lựa chọn. Ví dụ, bảng dưới đây minh họa mức phạt khi xếp mỗi buổi vào từng khung giờ; số nhỏ hơn biểu thị lựa chọn được ưa thích hơn:

| Buổi học | MonAM | MonPM | TueAM |
|---|---:|---:|---:|
| Intro | 0 | 1 | 3 |
| SQL | 3 | 0 | 1 |
| ConstraintLab | 1 | 2 | 0 |

Trong MiniZinc, có thể thêm khai báo sau và thay `solve satisfy;` bằng `solve minimize total_cost;`:

```minizinc
array[SESSION, SLOT] of int: preference_cost =
    array2d(SESSION, SLOT, [0, 1, 3, 3, 0, 1, 1, 2, 0]);

var int: total_cost =
    sum(s in SESSION)(preference_cost[s, slot[s]]);
```

Solver vẫn phải thỏa mọi ràng buộc cứng, sau đó tìm nghiệm có tổng chi phí sở thích nhỏ nhất. Nếu không tồn tại nghiệm thỏa điều kiện cứng, tối ưu hóa không thể làm cho lịch trở nên hợp lệ. Khi đó cần xem lại dữ liệu hoặc chính sách nghiệp vụ, thay vì âm thầm bỏ qua điều kiện.

## 7. Liên hệ với các cách lập trình khai báo khác

| Cách tiếp cận | Ta mô tả điều gì? | Cơ chế thực thi thường gặp |
|---|---|---|
| SQL | Các hàng cần lấy hoặc điều kiện mà dữ liệu phải thỏa | Database optimizer chọn kế hoạch truy vấn |
| Java Stream | Các phép lọc, ánh xạ và kết hợp trên một luồng phần tử | Pipeline được kích hoạt bởi thao tác kết thúc |
| Logic/constraint | Biến chưa biết, miền giá trị và quan hệ cần thỏa | Logic engine hoặc constraint solver suy luận và tìm nghiệm |
| DSL | Quy tắc trong một ngôn ngữ chuyên biệt cho miền bài toán | Engine của DSL diễn giải hoặc biên dịch đặc tả |
| Desired-state configuration | Trạng thái hệ thống mong muốn | Controller so sánh trạng thái thực tế và liên tục điều chỉnh |

Các cách tiếp cận này cùng có tính khai báo ở mức độ khác nhau, nhưng không thay thế lẫn nhau. SQL thường truy vấn dữ liệu đã tồn tại; Java Stream mô tả phép biến đổi trên các phần tử đầu vào; constraint solver tìm giá trị cho những biến chưa biết sao cho các điều kiện toàn cục cùng đúng. Một cấu hình desired state lại thường được controller áp dụng dần lên hệ thống thực tế.

Trong bài này, MiniZinc là DSL cho bài toán constraint. Nó mô tả lịch hợp lệ, còn solver đảm nhận tìm kiếm. Sau khi nhận nghiệm, ứng dụng vẫn phải kiểm tra dữ liệu mới nhất trước khi ghi lịch vào hệ thống đặt phòng hoặc lịch làm việc. Việc ghi dữ liệu là tác dụng phụ bên ngoài mô hình; một nghiệm đúng tại thời điểm tính toán không tự bảo đảm tài nguyên vẫn còn trống tại thời điểm đặt lịch.

## 8. Kiểm thử và đánh giá mô hình

Không nên chỉ kiểm tra rằng solver có trả về một bảng kết quả. Cần xác minh cả mô hình lẫn từng nghiệm.

### Kiểm tra từng nghiệm

Với mỗi nghiệm được trả về, hãy kiểm tra độc lập:

- Mỗi buổi có đúng một khung giờ và một phòng thuộc miền hợp lệ.
- Sức chứa của phòng không nhỏ hơn số người tham dự.
- Intro và SQL không trùng khung giờ.
- SQL và ConstraintLab không trùng khung giờ.
- Không có hai buổi dùng cùng phòng trong cùng khung giờ.

Một bộ kiểm tra độc lập giúp phát hiện lỗi khi mô hình bị sửa, dữ liệu đầu vào thay đổi hoặc kết quả được chuyển sang hệ thống khác.

### Các ca kiểm thử nên có

| Ca kiểm thử | Thay đổi hoặc tình huống | Kết quả mong đợi |
|---|---|---|
| Dữ liệu ban đầu | Dùng đúng sức chứa và điều kiện đã nêu | Có ít nhất một nghiệm |
| Xung đột giảng viên | Thử xếp Intro và SQL cùng giờ dù ở hai phòng khác nhau | Bị ràng buộc loại bỏ |
| Xung đột thiết bị | Thử xếp SQL và ConstraintLab cùng giờ ở hai phòng khác nhau | Bị ràng buộc loại bỏ |
| Dùng chung khung giờ hợp lệ | Xếp Intro và ConstraintLab cùng giờ nhưng ở hai phòng khác nhau | Được phép nếu các điều kiện khác đều đúng |
| Không đủ sức chứa | Giảm sức chứa Large xuống 30 trong khi ConstraintLab cần 32 chỗ | Không có nghiệm hợp lệ |

Ca kiểm thử cuối giúp xác nhận mô hình không vô tình cho phép buổi học vượt sức chứa. Ca dùng chung khung giờ giúp phát hiện lỗi ràng buộc quá mức, chẳng hạn thêm `all_different(slot)` cho mọi buổi dù nghiệp vụ cho phép hai phòng hoạt động song song.

Khi đọc trạng thái solver, cần phân biệt **không có nghiệm** với **chưa tìm được nghiệm trong giới hạn chạy**. Một trạng thái infeasible/unsatisfiable là kết luận rằng mô hình không có nghiệm; trạng thái unknown hoặc hết thời gian có thể chỉ có nghĩa là solver chưa chứng minh được kết quả. Tên trạng thái cụ thể phụ thuộc engine được sử dụng.

## 9. Lỗi mô hình hóa thường gặp

1. **Thiếu biến cần quyết định:** chỉ gán khung giờ mà quên phòng, trong khi sức chứa và xung đột phòng đều ảnh hưởng đến tính hợp lệ.
2. **Miền giá trị không phản ánh dữ liệu:** cho phép SQL dùng phòng Small dù phòng không đủ chỗ, hoặc loại bỏ một khung giờ thực tế vẫn dùng được.
3. **Ràng buộc quá rộng:** yêu cầu tất cả buổi phải khác giờ, khiến hệ thống bỏ lỡ khả năng tổ chức song song ở các phòng riêng.
4. **Ràng buộc quá yếu:** chỉ kiểm tra sức chứa mà quên giảng viên hoặc thiết bị dùng chung.
5. **Nhầm sở thích với điều kiện bắt buộc:** biến một ưu tiên mềm thành điều kiện cứng có thể khiến bài toán vô nghiệm khi dữ liệu thay đổi.
6. **Không mô hình hóa thời lượng:** nếu buổi học kéo dài nhiều khung liên tiếp, một biến `slot` đơn lẻ có thể không đủ. Khi đó cần biểu diễn thời điểm bắt đầu, thời lượng hoặc khoảng thời gian và ràng buộc không chồng lấn.
7. **Coi nghiệm là thao tác đặt lịch:** solver chỉ tính toán một phương án. Trước khi ghi lịch, ứng dụng cần xác nhận tài nguyên vẫn khả dụng và xử lý trường hợp dữ liệu đã thay đổi.

Khi solver báo không có nghiệm, hãy kiểm tra dữ liệu đầu vào, từng nhóm ràng buộc và các giả định về nghiệp vụ. Nếu engine hỗ trợ giải thích mâu thuẫn hoặc tìm tập ràng buộc gây xung đột, hãy dùng khả năng đó để khoanh vùng nguyên nhân.

## 10. Bài tập thực hành mở rộng

### Bài 1 — Thêm một buổi học

Thêm buổi `Python` với 28 người tham dự. Buổi này dùng chung máy chiếu với ConstraintLab nên hai buổi không thể diễn ra cùng lúc.

Hãy cập nhật mô hình:

1. Thêm `Python` vào tập `SESSION` và bổ sung số người tham dự tương ứng.
2. Đảm bảo biến `slot[Python]` và `room[Python]` được tạo từ các khai báo mảng theo tập `SESSION`.
3. Thêm ràng buộc `slot[Python] != slot[ConstraintLab]`.
4. Chạy solver và kiểm tra mọi điều kiện sức chứa, khả dụng và xung đột.

**Tự kiểm tra:** Python không thể dùng phòng Small vì cần 28 chỗ. Nếu Python và ConstraintLab được xếp cùng giờ ở hai phòng khác nhau, lịch vẫn không hợp lệ vì hai buổi dùng chung máy chiếu.

### Bài 2 — Thêm sở thích

Giả sử đơn vị muốn ưu tiên Intro vào sáng thứ Hai, SQL vào chiều thứ Hai và ConstraintLab vào sáng thứ Ba. Hãy tạo bảng chi phí cho các lựa chọn, tính tổng chi phí và chuyển mô hình từ `solve satisfy` sang `solve minimize`.

**Tự kiểm tra:** nghiệm tối ưu phải thỏa tất cả ràng buộc cứng trước khi xét chi phí. Nếu một lựa chọn được ưu tiên nhưng vi phạm điều kiện khả dụng, solver vẫn phải loại lựa chọn đó.

### Bài 3 — Tạo tình huống vô nghiệm

Giảm sức chứa phòng Large xuống 30 người. Giữ nguyên số người tham dự của ConstraintLab.

**Tự kiểm tra:** không phòng nào đủ chỗ cho ConstraintLab, vì vậy miền giá trị hợp lệ của `room[ConstraintLab]` rỗng và bài toán không có nghiệm. Hãy giải thích sự khác nhau giữa kết quả này và trường hợp solver hết thời gian trước khi kết luận.

### Câu hỏi suy ngẫm

- Vì sao không nên dùng một ràng buộc yêu cầu mọi buổi có khung giờ khác nhau trong bài toán ban đầu?
- Nếu một buổi kéo dài hai khung giờ liên tiếp, cần thay đổi biến và ràng buộc như thế nào?
- Những điều kiện nào phải được xác nhận lại ngay trước khi ghi lịch vào hệ thống thực tế?

## Kết luận

Một mô hình xếp lịch khai báo gồm các biến biểu diễn lựa chọn, miền giá trị giới hạn những lựa chọn hợp lệ và ràng buộc mô tả quan hệ phải đúng giữa chúng. Solver dùng các điều kiện đó để lan truyền, tìm kiếm và trả về nghiệm hoặc trạng thái của bài toán. Chất lượng kết quả phụ thuộc trước hết vào việc mô hình có phản ánh đầy đủ và chính xác nghiệp vụ hay không; vì vậy cần kiểm thử cả trường hợp hợp lệ, xung đột, song song hợp lệ và vô nghiệm trước khi áp dụng lịch vào hệ thống thật.
