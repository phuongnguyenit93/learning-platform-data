# Phối hợp nhiều cấu trúc và cộng chi phí cập nhật các chỉ mục

Một ứng dụng thường lưu cùng một tập dữ liệu theo nhiều cách để hỗ trợ các kiểu truy vấn khác nhau. Ví dụ, hồ sơ người dùng có thể được lưu trong bảng chính theo mã định danh, đồng thời có một bảng băm để tìm theo email, một cây tìm kiếm để duyệt theo thời gian tạo và một chỉ mục đảo để tìm theo nhãn. Mỗi cấu trúc giải quyết một nhu cầu truy vấn riêng, nhưng khi dữ liệu gốc thay đổi, các cấu trúc phụ có liên quan cũng phải được cập nhật.

Vì vậy, chi phí của một thao tác cập nhật không chỉ là chi phí sửa bản ghi chính. Ta phải cộng chi phí duy trì tất cả chỉ mục bị ảnh hưởng, cộng thêm chi phí phối hợp để bảo đảm chúng cùng phản ánh một phiên bản dữ liệu hợp lệ. Nếu một bản ghi được cập nhật trong \(k\) chỉ mục, thời gian của thao tác thường là tổng chi phí của các lần cập nhật đó, không phải chỉ là chi phí của cấu trúc chậm nhất.

Bài học thuộc chương **Chi phí cấu trúc dữ liệu** của module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. Module phân tích tính đúng đắn, thời gian và bộ nhớ bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời xem xét cận dưới, độ khó tính toán, thuật toán song song, chi phí I/O và đo thực nghiệm. Bài này tập trung vào cách phối hợp dữ liệu gốc với nhiều chỉ mục, cộng chi phí cập nhật, duy trì tính nhất quán và đánh đổi giữa tốc độ truy vấn với chi phí ghi.

## 1. Vì sao một tập dữ liệu cần nhiều cấu trúc?

Một cấu trúc dữ liệu thường tối ưu cho một nhóm thao tác nhất định:

- Bảng băm hỗ trợ tìm theo khóa với thời gian kỳ vọng \(O(1)\) khi các giả định về hash và hệ số tải phù hợp.
- Cây tìm kiếm cân bằng hỗ trợ tìm, chèn, xóa và duyệt theo thứ tự với \(O(\log n)\).
- Mảng hoặc vector hỗ trợ truy cập theo chỉ số nhanh, nhưng chèn/xóa giữa mảng có thể phải dịch chuyển nhiều phần tử.
- Heap hỗ trợ lấy phần tử ưu tiên cao nhất hoặc thấp nhất nhanh, nhưng không thay thế một chỉ mục tìm kiếm tổng quát.
- Chỉ mục đảo ánh xạ một từ hoặc nhãn sang danh sách tài liệu/bản ghi chứa nó.
- Cây không gian hỗ trợ truy vấn theo vùng hoặc vị trí.

Một hệ thống có thể cần nhiều cấu trúc đồng thời vì không có một cấu trúc duy nhất tối ưu cho mọi truy vấn.

### 1.1. Ví dụ: quản lý hồ sơ người dùng

Giả sử hệ thống lưu \(n\) hồ sơ:

\[
\text{User}=(id,email,createdAt,displayName,tags).
\]

Ta có thể duy trì:

1. **Bảng chính** ánh xạ \(id\) đến hồ sơ.
2. **Chỉ mục email** để tìm người dùng theo email.
3. **Chỉ mục thời gian** để liệt kê người dùng theo \(createdAt\).
4. **Chỉ mục đảo tag** để tìm người dùng có một nhãn.
5. **Chỉ mục tên chuẩn hóa** để hỗ trợ tìm kiếm theo tên.

Một truy vấn theo email có thể dùng bảng băm; truy vấn khoảng thời gian dùng cây có thứ tự; truy vấn theo tag dùng chỉ mục đảo. Các cấu trúc phụ giúp truy vấn nhanh hơn, nhưng chúng tạo thêm công việc khi bản ghi được chèn, sửa hoặc xóa.

### 1.2. Dữ liệu gốc và chỉ mục

Ta phân biệt:

- **Dữ liệu gốc (base data):** nội dung chính thức của bản ghi.
- **Chỉ mục (index):** cấu trúc phụ lưu thông tin đủ để định vị hoặc lọc bản ghi.
- **Dữ liệu dẫn xuất:** kết quả được tính từ một hay nhiều trường, ví dụ tên chuẩn hóa, khóa ghép hoặc tập từ khóa.

Chỉ mục thường không phải nguồn chân lý độc lập. Nó phải phản ánh dữ liệu gốc theo một quy tắc xác định. Nếu chỉ mục không được cập nhật khi dữ liệu thay đổi, truy vấn có thể trả kết quả cũ, thiếu bản ghi hoặc trỏ đến bản ghi không còn tồn tại.

## 2. Mô hình chi phí của một thao tác cập nhật

Giả sử có một cấu trúc dữ liệu gốc \(D\) và \(k\) chỉ mục:

\[
I_1,I_2,\ldots,I_k.
\]

Một thao tác cập nhật \(u\) có thể ảnh hưởng đến một tập con các chỉ mục. Gọi \(A(u)\) là tập các chỉ mục cần thay đổi.

Tổng chi phí có thể mô hình hóa:

\[
C_{\text{update}}(u)
=
C_D(u)
+\sum_{i\in A(u)}C_{I_i}(u)
+C_{\text{coord}}(u),
\]

trong đó:

- \(C_D(u)\): chi phí cập nhật dữ liệu gốc.
- \(C_{I_i}(u)\): chi phí cập nhật chỉ mục thứ \(i\).
- \(C_{\text{coord}}(u)\): chi phí phối hợp như kiểm tra ràng buộc, ghi log, khóa, commit hoặc phát sự kiện.

Nếu mọi cập nhật đều ảnh hưởng đến cả \(k\) chỉ mục, công thức trở thành:

\[
C_{\text{update}}
=
C_D+\sum_{i=1}^{k}C_{I_i}+C_{\text{coord}}.
\]

Đây là tổng công việc phải hoàn thành để trạng thái hệ thống nhất quán sau cập nhật.

### 2.1. Vì sao phải cộng thay vì lấy giá trị lớn nhất?

Nếu hệ thống lần lượt cập nhật dữ liệu gốc, chỉ mục email, chỉ mục thời gian và chỉ mục tag, nó phải thực hiện tất cả các công việc đó. Nếu chi phí lần lượt là:

\[
O(1),\quad O(1),\quad O(\log n),\quad O(t),
\]

thì tổng là:

\[
O(1+1+\log n+t)=O(\log n+t).
\]

Không thể chỉ ghi \(O(\log n)\) nếu thao tác còn phải duyệt hoặc sửa \(t\) mục trong chỉ mục tag.

Với số cấu trúc cố định và các chi phí có thứ tự tăng trưởng rõ ràng, tổng có thể rút gọn về hạng lớn nhất. Nhưng viết tổng trước giúp tránh bỏ sót thành phần, đặc biệt khi số chỉ mục \(k\) tăng theo quy mô hệ thống hoặc khi các chi phí phụ thuộc những tham số khác nhau.

### 2.2. Số chỉ mục là tham số của bài toán

Nếu mỗi chỉ mục có chi phí cập nhật \(O(\log n)\), và một bản ghi phải được cập nhật trong \(k\) chỉ mục, tổng chi phí là:

\[
O(k\log n).
\]

Nếu \(k\) là hằng số, có thể rút gọn thành \(O(\log n)\) theo \(n\). Nếu hệ thống cho phép số chỉ mục tăng theo \(n\), không được bỏ tham số \(k\).

Đây là điểm quan trọng khi so sánh một chương trình nhỏ với dịch vụ cho phép người quản trị tạo nhiều chỉ mục tùy biến.

## 3. Cập nhật một bản ghi có thể cần xóa khóa cũ và chèn khóa mới

Giả sử một hồ sơ có email cũ \(e_{\text{old}}\) và được sửa thành \(e_{\text{new}}\). Chỉ mục email lưu ánh xạ:

\[
email\longrightarrow id.
\]

Để duy trì chỉ mục, cần:

1. Xóa ánh xạ của email cũ.
2. Kiểm tra ràng buộc duy nhất đối với email mới.
3. Thêm ánh xạ email mới đến cùng \(id\).
4. Cập nhật bản ghi chính.

Nếu chỉ ghi email mới vào chỉ mục mà không xóa email cũ, cả hai email có thể cùng trỏ đến một người dùng. Truy vấn theo email cũ sẽ trả kết quả không còn đúng với dữ liệu gốc.

### 3.1. Mã giả cập nhật chỉ mục

~~~text
UPDATE_USER(id, new_record):
    old_record = primary_store[id]

    affected = DETERMINE_AFFECTED_INDEXES(old_record, new_record)

    VALIDATE(new_record, affected)

    BEGIN_TRANSACTION()

    primary_store[id] = new_record

    for each index in affected:
        REMOVE_OLD_ENTRY(index, old_record, id)
        ADD_NEW_ENTRY(index, new_record, id)

    COMMIT_TRANSACTION()
~~~

Mã giả cho thấy chi phí cập nhật phụ thuộc vào các chỉ mục thực sự bị ảnh hưởng. Nếu chỉ trường displayName thay đổi và chỉ mục thời gian chỉ dựa trên createdAt, chỉ mục thời gian có thể không cần thay đổi. Nếu chỉ mục tên dùng displayName, chỉ mục đó cần xóa khóa cũ và thêm khóa mới.

### 3.2. Chỉ mục ghép

Một chỉ mục có thể dùng nhiều trường làm khóa, chẳng hạn:

\[
(createdAt,email).
\]

Nếu bất kỳ thành phần nào của khóa ghép thay đổi, vị trí của bản ghi trong chỉ mục có thể thay đổi. Cần xóa khóa ghép cũ và chèn khóa ghép mới.

Nếu chỉ một trường không nằm trong khóa thay đổi, chỉ mục có thể không cần di chuyển phần tử, trừ khi trường đó được lưu kèm trong nút lá hoặc được dùng để lọc.

### 3.3. Chỉ mục có điều kiện

Một chỉ mục có thể chỉ lưu các bản ghi thỏa điều kiện, ví dụ:

\[
status=\text{ACTIVE}.
\]

Khi trạng thái đổi từ ACTIVE sang DISABLED, bản ghi phải bị xóa khỏi chỉ mục. Khi đổi từ DISABLED sang ACTIVE, bản ghi phải được thêm vào.

Do đó, tập chỉ mục bị ảnh hưởng không chỉ phụ thuộc vào trường nào thay đổi, mà còn phụ thuộc điều kiện thành viên của từng chỉ mục trước và sau cập nhật.

## 4. Ví dụ cộng chi phí với nhiều loại chỉ mục

Giả sử có \(n\) hồ sơ và ba chỉ mục:

- Bảng băm email: tìm và xóa theo email có thời gian kỳ vọng \(O(1)\).
- Cây cân bằng theo thời gian: tìm, xóa, chèn \(O(\log n)\).
- Chỉ mục đảo theo tag: một hồ sơ có \(t\) tag; thêm hoặc xóa liên kết tag–id có chi phí phụ thuộc cách lưu danh sách.

Khi cập nhật email, thời gian kỳ vọng có thể là:

\[
O(1)_{\text{base}}+O(1)_{\text{email}}=O(1)
\]

nếu trường thời gian và tag không đổi và các chỉ mục đó không bị ảnh hưởng.

Khi cập nhật thời gian tạo (giả sử hệ thống cho phép sửa trường này), phải xóa và chèn khóa trong cây:

\[
O(1)_{\text{base}}+O(\log n)_{\text{time}}
=O(\log n).
\]

Khi thay toàn bộ tập tag, có thể phải xóa \(t_{\text{old}}\) liên kết cũ và thêm \(t_{\text{new}}\) liên kết mới:

\[
O(t_{\text{old}}+t_{\text{new}})
\]

nếu mỗi liên kết được thêm/xóa trong thời gian hằng số kỳ vọng. Nếu danh sách posting cần tìm vị trí hoặc loại bỏ phần tử tuyến tính, phải cộng chi phí tìm kiếm tương ứng.

Điểm mấu chốt là không gán một độ phức tạp chung cho “cập nhật hồ sơ” nếu các loại thay đổi có tập chỉ mục bị ảnh hưởng khác nhau.

## 5. Cộng chi phí cho cả một chuỗi cập nhật

Giả sử hệ thống nhận \(q\) thao tác cập nhật. Gọi \(A(u_j)\) là tập chỉ mục bị ảnh hưởng bởi thao tác thứ \(j\). Tổng công việc:

\[
W(q)=
\sum_{j=1}^{q}
\left(
C_D(u_j)
+\sum_{i\in A(u_j)}C_{I_i}(u_j)
+C_{\text{coord}}(u_j)
\right).
\]

Nếu mỗi thao tác đều ảnh hưởng đến \(k\) chỉ mục và mỗi chỉ mục có cùng chi phí \(C_I(n)\), mô hình đơn giản là:

\[
W(q)=O(q(C_D+kC_I+C_{\text{coord}})).
\]

Nếu chi phí của từng chỉ mục khác nhau, giữ tổng:

\[
W(q)=O\left(
qC_D+q\sum_{i=1}^{k}C_{I_i}+qC_{\text{coord}}
\right)
\]

khi các cận trên không đổi theo từng thao tác.

Nếu chỉ một tỷ lệ thao tác ảnh hưởng đến mỗi chỉ mục, có thể dùng \(q_i\) là số lần chỉ mục \(i\) thực sự được cập nhật:

\[
W(q)=O\left(qC_D+\sum_{i=1}^{k}q_iC_{I_i}+qC_{\text{coord}}\right)
\]

cộng thêm chi phí điều phối tương ứng. Cách viết này tránh tính thừa chi phí cho chỉ mục không bị ảnh hưởng.

## 6. Ví dụ định lượng theo Big-O

Giả sử một bản ghi được cập nhật trong:

- Bảng chính: \(O(1)\).
- Một chỉ mục băm: \(O(1)\) kỳ vọng.
- Hai cây cân bằng: mỗi cây \(O(\log n)\).
- Một chỉ mục đảo cần sửa \(t\) liên kết: \(O(t)\) theo mô hình danh sách posting có thao tác thêm/xóa liên kết hằng số.

Tổng chi phí:

\[
\begin{aligned}
C_{\text{update}}(n,t)
&=O(1)+O(1)+O(\log n)\\
&\quad+O(\log n)+O(t)\\
&=O(\log n+t).
\end{aligned}
\]

Nếu \(t=O(1)\), kết quả là \(O(\log n)\). Nếu một bản ghi có thể gắn \(O(n)\) tag và tất cả liên kết phải cập nhật, chi phí có thể tăng lên \(O(n)\).

Một thao tác nhìn bề ngoài chỉ “sửa một hồ sơ” có thể có chi phí tăng theo số thuộc tính dẫn xuất hoặc số chỉ mục cần duy trì.

## 7. Tính nhất quán giữa dữ liệu gốc và các chỉ mục

Phối hợp nhiều cấu trúc không chỉ là vấn đề thời gian. Các cấu trúc phải thỏa một tập bất biến (invariants).

Ví dụ:

- Mỗi email duy nhất ánh xạ đến đúng một id.
- Mọi id trong chỉ mục thời gian đều tồn tại trong bảng chính.
- Khóa trong chỉ mục phải khớp với trường tương ứng của bản ghi.
- Mỗi tag của bản ghi phải có liên kết tương ứng trong chỉ mục đảo.
- Bản ghi đã xóa không được xuất hiện trong chỉ mục đang được dùng cho truy vấn chính xác.

Một thao tác cập nhật chỉ hoàn tất hợp lệ khi các bất biến cần thiết được khôi phục.

### 7.1. Cập nhật từng phần có thể tạo trạng thái sai

Giả sử một bản ghi được sửa trong bảng chính, nhưng tiến trình dừng trước khi cập nhật chỉ mục email. Khi đó:

- Bảng chính chứa email mới.
- Chỉ mục email vẫn chứa email cũ.
- Truy vấn qua bảng chính và truy vấn qua chỉ mục có thể cho kết quả khác nhau.

Đây là lỗi nhất quán. Chi phí phối hợp cần tính đến cơ chế bảo đảm cập nhật nhiều cấu trúc cùng thành công hoặc có thể phục hồi.

### 7.2. Giao dịch và log

Một hệ thống có thể dùng giao dịch để nhóm các thay đổi:

1. Bắt đầu giao dịch.
2. Kiểm tra điều kiện và ràng buộc.
3. Ghi thay đổi dữ liệu gốc.
4. Cập nhật tất cả chỉ mục bị ảnh hưởng.
5. Ghi log cần thiết.
6. Commit khi mọi bước thành công.
7. Rollback hoặc phục hồi nếu có lỗi.

Giao dịch tạo thêm chi phí ghi log, khóa, kiểm tra xung đột và commit. Vì vậy, mô hình tổng quát nên có thành phần \(C_{\text{coord}}\), thay vì giả định việc cập nhật chỉ mục là miễn phí.

### 7.3. Cập nhật đồng bộ và bất đồng bộ

**Đồng bộ:** chỉ trả lời thành công sau khi dữ liệu gốc và các chỉ mục bắt buộc đã được cập nhật. Truy vấn sau commit có thể dựa vào trạng thái nhất quán theo cam kết của hệ thống.

**Bất đồng bộ:** ghi dữ liệu gốc trước, sau đó phát sự kiện để worker cập nhật chỉ mục. Cách này giảm độ trễ ghi ở đường chính nhưng chỉ mục có thể tạm thời cũ.

Nếu dùng cập nhật bất đồng bộ, đặc tả phải nêu rõ truy vấn có chấp nhận kết quả trễ hay không, thời gian trễ mục tiêu và cách xử lý sự kiện bị lặp hoặc đến sai thứ tự.

## 8. Cập nhật nhiều chỉ mục tuần tự hay song song?

Nếu các chỉ mục độc lập và hệ thống có thể cập nhật song song, tổng công việc vẫn là tổng chi phí:

\[
W=\sum_{i=1}^{k}C_{I_i}.
\]

Nhưng thời gian hoàn tất (latency) có thể khác.

### 8.1. Cập nhật tuần tự

Nếu cập nhật từng chỉ mục theo thứ tự:

\[
T_{\text{serial}}
\approx
C_D+\sum_{i=1}^{k}C_{I_i}+C_{\text{coord}}.
\]

Độ trễ xấp xỉ tổng thời gian của các bước, bỏ qua chồng lấp.

### 8.2. Cập nhật song song

Nếu các chỉ mục có thể cập nhật độc lập và có đủ tài nguyên:

\[
T_{\text{parallel}}
\approx
C_D+\max_i C_{I_i}+C_{\text{coord}}.
\]

Đây là mô hình lý tưởng cho thời gian hoàn tất, không phải tổng công việc. Trong thực tế, tranh chấp khóa, băng thông bộ nhớ, I/O và giới hạn số luồng có thể làm thời gian lớn hơn.

Phân tích thuật toán song song cần phân biệt:

- **Work:** tổng số công việc của mọi tác vụ.
- **Span hoặc critical path:** độ dài đường thực thi phụ thuộc dài nhất.
- **Latency:** thời gian thực tế dưới số bộ xử lý và tài nguyên giới hạn.

Cập nhật song song có thể giảm latency nhưng không xóa chi phí duy trì các chỉ mục.

### 8.3. Thứ tự và xung đột

Hai cập nhật có thể cùng sửa một chỉ mục hoặc cùng một khóa. Khi đó, cần khóa, phân vùng dữ liệu hoặc cơ chế đồng bộ để tránh ghi đè lẫn nhau.

Nếu chỉ mục phụ thuộc vào kết quả của một chỉ mục khác, chúng không thể được cập nhật song song hoàn toàn. Đồ thị phụ thuộc xác định những bước nào có thể chạy đồng thời.

## 9. Write amplification: một thay đổi nhỏ tạo nhiều lần ghi

Khi một bản ghi thay đổi, hệ thống có thể ghi:

- Bản ghi trong kho dữ liệu chính.
- Entry trong một hoặc nhiều chỉ mục.
- Trang cây hoặc bucket liên quan.
- Log giao dịch.
- Bản sao hoặc dữ liệu dẫn xuất.

Số lần ghi vật lý có thể lớn hơn số lần cập nhật logic. Hiện tượng này thường được gọi là **write amplification**.

Nếu mỗi thao tác logic tạo trung bình \(w\) thao tác ghi vật lý và có \(q\) thao tác cập nhật:

\[
W_{\text{physical}}=O(qw).
\]

Giá trị \(w\) phụ thuộc cấu trúc, kích thước trang, cách ghi log, cơ chế copy-on-write và cách gom lô. Không nên giả định một bản ghi logic luôn tương ứng một lần ghi đĩa.

### 9.1. Chi phí I/O khác chi phí CPU

Một thao tác trên cây có thể có \(O(\log n)\) phép so sánh, nhưng nếu cây nằm trên đĩa, số lần đọc/ghi trang mới là yếu tố quan trọng. Cập nhật nhiều chỉ mục có thể tạo nhiều I/O ngẫu nhiên.

Khi dữ liệu lớn hơn RAM, cần mô hình hóa:

\[
T_{\text{total}}
=
T_{\text{CPU}}
+
T_{\text{I/O}}
+
T_{\text{coord}}.
\]

Một chỉ mục làm truy vấn nhanh hơn nhưng tăng số lần ghi đĩa có thể làm hệ thống tổng thể chậm đi nếu tải ghi chiếm ưu thế.

## 10. Cập nhật từng phần hay xây lại chỉ mục?

Có hai cách duy trì chỉ mục:

**Cập nhật tăng dần:** mỗi thay đổi dữ liệu lập tức sửa các entry liên quan. Phù hợp khi cần chỉ mục luôn mới và lượng thay đổi không quá lớn.

**Xây lại (rebuild):** thu thập dữ liệu gốc rồi tạo lại chỉ mục từ đầu. Phù hợp khi có nhiều thay đổi, chỉ mục bị phân mảnh hoặc chi phí sửa từng entry tích lũy quá cao.

### 10.1. So sánh chi phí

Giả sử có \(n\) bản ghi, một chỉ mục cây có chi phí cập nhật mỗi bản ghi \(O(\log n)\).

Cập nhật riêng lẻ \(q\) bản ghi có chi phí:

\[
O(q\log n).
\]

Xây lại bằng cách sắp xếp khóa rồi dựng chỉ mục có thể tốn:

\[
O(n\log n)
\]

theo cách xây dựng tổng quát; một số cây hỗ trợ dựng cân bằng từ dữ liệu đã sắp xếp trong \(O(n)\) sau bước sắp xếp hoặc khi đầu vào đã có thứ tự.

Nếu \(q\) gần \(n\), rebuild có thể cạnh tranh với cập nhật từng phần. Nếu \(q\) nhỏ, cập nhật tăng dần thường ít công việc hơn. Phải so sánh theo thuật toán xây chỉ mục thực tế, không mặc định rebuild luôn tuyến tính.

### 10.2. Batch update

Nếu có nhiều cập nhật, hệ thống có thể gom thành một lô:

1. Thu thập thay đổi.
2. Chuẩn hóa và loại bỏ thay đổi trùng.
3. Sắp xếp các khóa cần cập nhật nếu cấu trúc hưởng lợi từ thứ tự.
4. Áp dụng theo lô hoặc merge với chỉ mục hiện có.
5. Công bố phiên bản chỉ mục mới sau khi hoàn tất.

Batching có thể giảm chi phí điều phối, khóa và I/O, nhưng tăng độ trễ trước khi thay đổi xuất hiện trong chỉ mục.

## 11. Số chỉ mục và đánh đổi đọc–ghi

Mỗi chỉ mục bổ sung có thể giảm chi phí của một loại truy vấn, nhưng làm tăng:

- Bộ nhớ để lưu entry.
- Thời gian chèn và xóa.
- Chi phí cập nhật khi trường được lập chỉ mục thay đổi.
- Chi phí xây dựng và phục hồi.
- Khả năng tranh chấp khóa và I/O.
- Độ phức tạp kiểm tra tính nhất quán.

Một mô hình đơn giản cho tổng chi phí trong một giai đoạn:

\[
C_{\text{system}}
=
q_r C_{\text{read}}
+
q_w C_{\text{write}}
+
C_{\text{build}}
+
C_{\text{maintenance}},
\]

trong đó \(q_r\) là số truy vấn đọc và \(q_w\) là số cập nhật ghi.

Thêm chỉ mục có thể giảm \(C_{\text{read}}\), nhưng thường làm tăng \(C_{\text{write}}\), \(C_{\text{build}}\) và bộ nhớ. Quyết định nên dựa trên tỷ lệ đọc/ghi và loại truy vấn thực tế.

### 11.1. Ví dụ tải đọc nhiều và tải ghi nhiều

- Hệ thống phân tích dữ liệu chủ yếu đọc, cập nhật theo lô: nhiều chỉ mục có thể hợp lý vì chi phí ghi được trả ít thường xuyên.
- Hệ thống thu thập sự kiện liên tục: nhiều chỉ mục đồng bộ có thể làm đường ghi trở thành nút thắt.
- Hệ thống giao dịch cân bằng đọc và ghi: cần chọn chỉ mục theo các truy vấn quan trọng và chi phí duy trì có thể chấp nhận.

Không có số lượng chỉ mục tối ưu chung cho mọi hệ thống.

## 12. Bộ nhớ khi phối hợp nhiều cấu trúc

Nếu dữ liệu gốc cần \(S_D(n)\) bộ nhớ và các chỉ mục cần \(S_{I_i}(n)\), tổng bộ nhớ là:

\[
S_{\text{total}}(n)
=
S_D(n)+\sum_{i=1}^{k}S_{I_i}(n)+S_{\text{coord}}(n).
\]

Ví dụ:

- Bảng chính lưu \(n\) bản ghi: \(O(n)\).
- Hash index có \(n\) entry: \(O(n)\).
- Cây có thứ tự có \(n\) node: \(O(n)\).
- Inverted index có tổng \(p\) liên kết posting: \(O(p)\).

Tổng bộ nhớ:

\[
O(n+n+n+p)=O(n+p).
\]

Nếu mỗi bản ghi có trung bình \(t\) tag, số liên kết posting có thể là \(p=O(nt)\), nên bộ nhớ có thể là \(O(n+nt)\).

Không nên tính mỗi chỉ mục chỉ là một hằng số bộ nhớ. Một số chỉ mục lưu bản sao khóa, con trỏ, metadata hoặc danh sách posting có kích thước đáng kể.

## 13. Cập nhật an toàn khi có khóa duy nhất và ràng buộc

Giả sử một bản ghi đổi email. Trước khi thêm email mới, cần kiểm tra email đó chưa thuộc bản ghi khác.

Nếu kiểm tra bằng chỉ mục email, chi phí tra cứu có thể kỳ vọng \(O(1)\). Nhưng thao tác vẫn phải bảo đảm hai cập nhật không xảy ra đồng thời theo cách cả hai cùng nhận email giống nhau.

Một trình tự khái niệm:

~~~text
CHANGE_EMAIL(id, new_email):
    old_email = primary_store[id].email

    BEGIN_TRANSACTION()

    owner = email_index.find(new_email)

    if owner exists and owner != id:
        ROLLBACK()
        return DUPLICATE_EMAIL

    email_index.remove(old_email)
    primary_store[id].email = new_email
    email_index.insert(new_email, id)

    COMMIT()
~~~

Trong hệ thống đồng thời, kiểm tra rồi chèn phải được bảo vệ bởi ràng buộc duy nhất hoặc cơ chế đồng bộ tương đương. Chỉ kiểm tra trước mà không có bảo đảm nguyên tử có thể tạo race condition.

Phân tích chi phí phải tính cả truy vấn kiểm tra, xóa entry cũ, chèn entry mới và chi phí giao dịch.

## 14. Chi phí khi một chỉ mục lưu nhiều tham chiếu

Một bản ghi có thể xuất hiện trong nhiều nhóm hoặc nhiều posting list. Ví dụ, bài viết được gắn 20 tag. Khi xóa bài viết, hệ thống phải loại id bài viết khỏi tất cả 20 posting list.

Nếu mỗi thao tác xóa liên kết là \(O(1)\) kỳ vọng hoặc \(O(1)\) khi đã có con trỏ đến entry, tổng chi phí là \(O(t)\), với \(t\) là số tag. Nếu phải tìm id trong mỗi danh sách dài \(p_i\), chi phí có thể là:

\[
O\left(\sum_{i=1}^{t}p_i\right).
\]

Do đó, cần xem cấu trúc bên trong của chỉ mục đảo. Chỉ nói “cập nhật một chỉ mục đảo” chưa đủ để biết chi phí.

### 14.1. Duy trì số đếm phụ

Nếu chỉ mục lưu thêm số lượng bản ghi cho mỗi tag, khi thêm hoặc xóa liên kết cần cập nhật cả posting list lẫn bộ đếm. Chi phí bộ đếm thường \(O(1)\), nhưng nó là một thành phần riêng cần giữ đúng.

Nếu bộ đếm có thể được tái tính từ posting list, ta có thể giảm công việc cập nhật bằng cách tính lại theo lô, đổi lại truy vấn bộ đếm có thể chậm hoặc dữ liệu tạm thời không mới.

## 15. Cập nhật có thể phát sinh tái cân bằng hoặc resize

Một lần cập nhật chỉ mục cây có thể kích hoạt xoay cây hoặc tái cân bằng. Một lần chèn vào hash table có thể kích hoạt resize và rehash. Một lần cập nhật mảng động có thể kích hoạt cấp phát vùng mới và sao chép dữ liệu.

Vì vậy, cần phân biệt:

- **Chi phí thường gặp của một cập nhật:** ví dụ \(O(\log n)\) trên cây cân bằng.
- **Chi phí xấu nhất của một cập nhật riêng lẻ:** có thể lớn hơn do rebuild hoặc resize.
- **Chi phí khấu hao:** tổng chi phí của chuỗi cập nhật chia cho số thao tác.

Nếu một trong nhiều chỉ mục có resize, chi phí của thao tác cập nhật toàn hệ thống có thể tăng mạnh ở lần đó. Phân tích khấu hao của từng cấu trúc có thể được cộng lại nếu các giả định về chuỗi thao tác phù hợp.

Ví dụ, nếu \(k\) bảng băm đều tăng dung lượng theo cấp số nhân, mỗi bảng có chi phí chèn khấu hao \(O(1)\), tổng chi phí chèn vào tất cả bảng là \(O(k)\) khấu hao, cộng chi phí dữ liệu gốc và điều phối.

## 16. Đo thực nghiệm chi phí cập nhật đa chỉ mục

Phân tích tiệm cận cần được đối chiếu với đo đạc. Một benchmark hữu ích nên ghi riêng:

- Thời gian cập nhật dữ liệu gốc.
- Thời gian cập nhật từng chỉ mục.
- Số entry bị xóa và chèn.
- Số lần rehash, split hoặc tái cân bằng.
- Số byte hoặc trang được ghi.
- Thời gian chờ khóa và commit.
- Tổng latency của thao tác.
- Tổng throughput khi có nhiều cập nhật đồng thời.

Một bảng đo có thể dùng:

| Số bản ghi | Số chỉ mục bị ảnh hưởng | Số entry sửa | CPU time | I/O writes | Latency |
|---:|---:|---:|---:|---:|---:|
| \(n_1\) | \(k_1\) | \(r_1\) | ... | ... | ... |
| \(n_2\) | \(k_2\) | \(r_2\) | ... | ... | ... |
| \(n_3\) | \(k_3\) | \(r_3\) | ... | ... | ... |

Cần đo riêng thao tác bình thường và thao tác kích hoạt resize/rebuild. Nếu chỉ lấy trung bình mà không ghi các lần đột biến, hệ thống có thể có độ trễ đuôi cao dù thời gian trung bình thấp.

## 17. Quy trình phân tích một thiết kế nhiều chỉ mục

Khi đánh giá một thao tác cập nhật trong hệ thống có nhiều cấu trúc, hãy làm theo các bước:

1. **Xác định nguồn dữ liệu gốc.** Bản ghi chính nằm ở đâu và trường nào được cập nhật?
2. **Liệt kê các chỉ mục.** Mỗi chỉ mục phục vụ truy vấn nào và được xây từ trường nào?
3. **Xác định tập chỉ mục bị ảnh hưởng.** Trường thay đổi có nằm trong khóa, điều kiện hoặc payload của chỉ mục không?
4. **Xác định công việc trên mỗi chỉ mục.** Có phải xóa entry cũ, chèn entry mới, cập nhật posting hoặc tính lại khóa dẫn xuất không?
5. **Phân tích từng chi phí riêng.** Dùng expected, worst-case hoặc amortized phù hợp với cấu trúc.
6. **Cộng chi phí.** Dùng tổng \(C_D+\sum C_{I_i}+C_{\text{coord}}\).
7. **Kiểm tra bất biến.** Sau cập nhật, mọi chỉ mục phải phản ánh đúng dữ liệu gốc theo cam kết nhất quán.
8. **Xem xét đồng thời.** Xác định các bước có thể chạy song song và các điểm cần khóa hoặc commit.
9. **Tính bộ nhớ và I/O.** Cộng bộ nhớ từng cấu trúc, số lần ghi và chi phí truy cập trang.
10. **Đánh giá theo tải đọc/ghi.** Xem lợi ích truy vấn có bù chi phí cập nhật và lưu trữ hay không.
11. **Đo thực nghiệm.** Ghi riêng từng chỉ mục và các lần resize/rebuild.
12. **So sánh phương án.** Có thể bỏ chỉ mục ít dùng, cập nhật bất đồng bộ hoặc xây lại theo lô nếu đặc tả cho phép.

## 18. Những sai lầm thường gặp

- **Chỉ tính chi phí dữ liệu gốc.** Cập nhật chỉ mục có thể chiếm phần lớn công việc.
- **Lấy chi phí lớn nhất thay cho tổng.** Nếu mọi chỉ mục đều phải cập nhật tuần tự, cần cộng chi phí của chúng.
- **Bỏ tham số số chỉ mục \(k\).** Nếu \(k\) tăng theo quy mô hệ thống, nó ảnh hưởng trực tiếp đến tổng chi phí.
- **Cập nhật khóa mới mà quên xóa khóa cũ.** Chỉ mục có thể trả kết quả lỗi thời hoặc trùng.
- **Cập nhật mọi chỉ mục dù không bị ảnh hưởng.** Việc xác định chính xác tập chỉ mục bị ảnh hưởng giúp tránh công việc thừa.
- **Bỏ qua chỉ mục ghép và chỉ mục có điều kiện.** Một thay đổi trường có thể làm bản ghi chuyển vị trí hoặc vào/ra khỏi chỉ mục.
- **Nhầm tổng công việc với độ trễ.** Cập nhật song song có thể giảm latency nhưng tổng work vẫn là tổng các tác vụ.
- **Bỏ qua giao dịch và tính nhất quán.** Dữ liệu gốc và chỉ mục có thể lệch nhau nếu cập nhật một phần.
- **Không tính write amplification.** Một cập nhật logic có thể gây nhiều lần ghi vật lý.
- **Coi rebuild luôn rẻ hơn cập nhật từng phần.** Phải so sánh \(q\) cập nhật với chi phí xây lại toàn bộ.
- **Bỏ qua chi phí khóa và commit.** Phối hợp nhiều cấu trúc có thể tạo contention.
- **Chỉ benchmark đường đi trung bình.** Resize, split hoặc rebuild có thể tạo độ trễ đột biến.

## 19. Bài tập tự kiểm tra

1. Một bản ghi được cập nhật trong bảng chính \(O(1)\), một hash index \(O(1)\) kỳ vọng và hai cây cân bằng \(O(\log n)\) mỗi cây. Tổng chi phí cập nhật là bao nhiêu?
2. Vì sao không thể chỉ lấy chi phí của cây cân bằng khi thao tác còn phải sửa hash index?
3. Một bản ghi có \(t\) tag và mỗi liên kết tag–id được thêm/xóa trong \(O(1)\). Thay toàn bộ tập tag có chi phí bao nhiêu?
4. Khi email thay đổi, vì sao phải xóa entry email cũ trước hoặc trong cùng giao dịch với việc thêm entry mới?
5. Nếu một trường không tham gia khóa, điều kiện hay payload của chỉ mục, có nhất thiết phải cập nhật chỉ mục đó không?
6. Phân biệt tổng work và latency khi cập nhật \(k\) chỉ mục song song.
7. Nếu \(q\) bản ghi cần cập nhật trong một cây có chi phí \(O(\log n)\) mỗi entry, tổng cập nhật tăng dần có chi phí bao nhiêu?
8. Khi nào rebuild chỉ mục có thể cạnh tranh với cập nhật từng phần?
9. Vì sao tombstone, resize hoặc split có thể làm một cập nhật riêng lẻ chậm hơn cận khấu hao?
10. Nêu ba bất biến có thể cần duy trì giữa dữ liệu gốc và chỉ mục.

**Đáp án gợi ý**

1. \(O(1)+O(1)+O(\log n)+O(\log n)=O(\log n)\).
2. Vì cập nhật hash index cũng là công việc bắt buộc; tổng phải chứa cả hai chi phí.
3. \(O(t_{\text{old}}+t_{\text{new}})\), nếu phải xóa các liên kết cũ và thêm các liên kết mới.
4. Nếu không xóa khóa cũ, truy vấn theo email cũ có thể vẫn tìm thấy bản ghi sau khi email đã đổi; giao dịch giúp tránh trạng thái cập nhật một phần.
5. Không. Chỉ mục không phụ thuộc trường đó thường không cần thay đổi.
6. Tổng work vẫn là \(\sum_i C_i\); latency lý tưởng có thể gần \(\max_i C_i\) cộng chi phí phối hợp.
7. \(O(q\log n)\), nếu mỗi entry được cập nhật độc lập và kích thước cây xấp xỉ \(n\).
8. Khi số thay đổi lớn, gần kích thước dữ liệu, hoặc cấu trúc hiện tại bị phân mảnh; cần so sánh với chi phí xây lại thực tế.
9. Vì một thao tác có thể kích hoạt việc di chuyển nhiều entry, dù tổng chi phí của chuỗi thao tác vẫn được khấu hao.
10. Mỗi email duy nhất ánh xạ đến đúng id; mọi id trong chỉ mục đều tồn tại ở bảng chính; khóa trong chỉ mục khớp với trường tương ứng của bản ghi.

## 20. Ghi nhớ

Một hệ thống dùng nhiều cấu trúc dữ liệu để phục vụ nhiều loại truy vấn phải trả chi phí duy trì tất cả cấu trúc bị ảnh hưởng khi dữ liệu thay đổi. Mô hình cơ bản là:

\[
C_{\text{update}}
=
C_D+\sum_{i\in A(u)}C_{I_i}+C_{\text{coord}}.
\]

Hãy xác định đúng tập chỉ mục bị ảnh hưởng, tính cả thao tác xóa khóa cũ và chèn khóa mới, rồi cộng chi phí theo từng cấu trúc. Phân biệt tổng work với latency, expected với worst-case và amortized; đồng thời tính bộ nhớ, I/O, write amplification và chi phí giao dịch.

Thêm chỉ mục có thể làm truy vấn nhanh hơn, nhưng cũng tăng thời gian ghi, bộ nhớ và độ phức tạp nhất quán. Một thiết kế tốt chọn chỉ mục theo tải đọc/ghi thực tế và có quy trình cập nhật bảo đảm mọi cấu trúc cùng phản ánh dữ liệu gốc theo đúng cam kết của hệ thống.
