# Mô hình hóa một lời gọi bằng kích thước bài toán hiện tại

Trong mô-đun COMPUTER_SCIENCE_ALGORITHM_ANALYSIS, ta học cách đánh giá tính đúng đắn, thời gian và bộ nhớ của thuật toán bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất. Ta cũng dùng cận dưới, độ khó, thuật toán song song, chi phí I/O và đo thực nghiệm để hiểu một giải pháp thay đổi ra sao khi quy mô đầu vào tăng.

Bài này thuộc chương **Đệ quy và truy hồi**. Mục tiêu là chuyển cấu trúc của một lời gọi đệ quy thành mô hình kích thước rõ ràng: lời gọi đang xử lý bài toán lớn đến đâu, nó tạo ra những bài toán con nào, và bản thân lời gọi làm bao nhiêu công việc trước hoặc sau khi gọi tiếp. Khi mô hình hóa đúng, ta có thể lập hệ thức truy hồi để phân tích thời gian, đồng thời suy ra độ sâu đệ quy và bộ nhớ ngăn xếp.

## 1. Một lời gọi đệ quy đang giải bài toán kích thước bao nhiêu?

Một hàm đệ quy thường nhận một đầu vào hoặc một trạng thái đại diện cho bài toán hiện tại. Gọi trạng thái đó là *x*. Ta chọn một hàm đo kích thước:

~~~text
n = size(x)
~~~

Trong nhiều bài toán, *n* là số phần tử cần xử lý. Nhưng kích thước cũng có thể là số bit của một số nguyên, số đỉnh của đồ thị, số nút trong cây con, hoặc độ dài của một đoạn dữ liệu.

Khi hàm gọi lại chính nó với trạng thái *x'*, kích thước của lời gọi mới là:

~~~text
n' = size(x')
~~~

Điều quan trọng là *n'* mô tả **bài toán con thực sự được truyền vào lời gọi mới**. Nó không nhất thiết bằng số lần hàm đã gọi đệ quy, độ sâu hiện tại, hay giá trị của một biến bất kỳ trong chương trình.

Ví dụ, một hàm tìm kiếm trên đoạn chỉ số từ *l* đến *r* có kích thước bài toán:

~~~text
n = max(0, r - l + 1)
~~~

Nếu hàm chỉ tiếp tục trên nửa trái hoặc nửa phải, kích thước lời gọi tiếp theo xấp xỉ *n/2*. Còn với hàm xử lý lần lượt từng phần tử ở đầu danh sách, lời gọi tiếp theo có kích thước *n-1*.

### Chọn đúng đại lượng đo

Hãy chọn đại lượng phản ánh lượng dữ liệu mà lời gọi phải giải quyết:

| Dạng bài toán | Một cách đo kích thước phù hợp |
|---|---|
| Tìm kiếm, sắp xếp mảng | Số phần tử trong đoạn đang xét |
| Xử lý chuỗi | Số ký tự hoặc số byte còn lại |
| Số học trên số nguyên lớn | Số bit biểu diễn toán hạng |
| Duyệt cây | Số nút trong cây con, hoặc chiều cao cây nếu thuật toán phụ thuộc chiều cao |
| Thuật toán đồ thị | Số đỉnh và số cạnh, thường viết *T(V, E)* |
| Xử lý ma trận | Số hàng và số cột, hoặc tổng số ô |

Không phải lúc nào một số *n* cũng đủ. Nếu thời gian phụ thuộc đáng kể vào cả số đỉnh *V* và số cạnh *E*, hãy giữ hai tham số trong mô hình, chẳng hạn *T(V, E)*. Gộp chúng thành một biến mà không có lý do có thể che mất cấu trúc chi phí.

Cũng cần phân biệt **giá trị đầu vào** với **kích thước biểu diễn đầu vào**. Một số nguyên có giá trị rất lớn có thể cần nhiều bit để biểu diễn; với phép toán trên số nguyên lớn, số bit thường là đại lượng thích hợp để phân tích chi phí. Chỉ dùng chính giá trị số khi thuật toán và mô hình chi phí thực sự phụ thuộc vào giá trị đó.

Nếu nhiều đầu vào có cùng kích thước nhưng hành vi khác nhau, cần nêu rõ đang xét trường hợp tốt nhất, xấu nhất hay trung bình. Ký hiệu *T(n)* thường được dùng cho chi phí theo kích thước *n*; ý nghĩa cụ thể của nó phải được xác định trước khi lập truy hồi.

## 2. Tách chi phí của lời gọi hiện tại khỏi chi phí của lời gọi con

Một lời gọi đệ quy có hai phần chi phí:

1. **Chi phí tại lời gọi hiện tại**: kiểm tra điều kiện dừng, tính chỉ số, chia dữ liệu, thực hiện vòng lặp, cấp phát bộ nhớ hoặc kết hợp kết quả.
2. **Chi phí của các lời gọi con**: thời gian mà những lời gọi đệ quy được tạo ra tiêu tốn.

Gọi *c(n)* là chi phí tại một lời gọi có kích thước *n*, chưa tính thời gian của các lời gọi con. Giả sử lời gọi đó tạo ra *k* bài toán con có kích thước *n₁, n₂, ..., nₖ*. Nếu chương trình thực hiện tất cả các lời gọi con, tổng thời gian có dạng:

~~~text
T(n) = c(n) + Σ(i = 1..k) T(n_i)
~~~

Đây là khuôn mẫu cơ bản để lập hệ thức truy hồi. Mỗi *nᵢ* phải được suy ra từ đối số thực tế của lời gọi con.

Với bài toán cơ sở, hàm không gọi đệ quy nữa. Nếu kích thước nhỏ nhất là *n₀*, ta phải nêu điều kiện cơ sở, ví dụ:

~~~text
T(0) = Θ(1)
~~~

hoặc:

~~~text
T(1) = Θ(1)
~~~

Chi phí cơ sở có thể là hằng số, nhưng không nên mặc định như vậy nếu trường hợp cơ sở còn phải xử lý một lượng dữ liệu đáng kể.

### Khi nào cộng, khi nào lấy lớn nhất?

Nếu một lời gọi thực hiện lần lượt nhiều lời gọi con, thời gian của chúng được cộng lại. Ví dụ, thuật toán sắp xếp trộn phải sắp xếp cả nửa trái lẫn nửa phải, nên có hai khoản thời gian đệ quy.

Nếu chương trình chỉ chọn **một** nhánh đệ quy tùy theo dữ liệu, mỗi lần chạy chỉ đi theo một nhánh. Khi phân tích trường hợp xấu nhất, ta thường lấy nhánh có chi phí lớn nhất:

~~~text
T(n) = c(n) + max { T(n_i) : i thuộc B(n) }
~~~

Trong đó *B(n)* là tập các nhánh có thể được chọn ở kích thước *n*. Với phân tích trung bình, cần xét xác suất chọn từng nhánh và phân phối đầu vào; không thể tự động thay phép lấy lớn nhất bằng phép cộng.

Nếu một vòng lặp gọi cùng một hàm đệ quy nhiều lần, hãy đếm số lần gọi và kích thước từng đối số. Chẳng hạn, nếu có *n* lời gọi con, mỗi lời gọi xử lý kích thước *n-1*, phần đệ quy có thể tạo ra *nT(n-1)*. Không được nhầm số lời gọi với độ sâu của một nhánh đệ quy.

## 3. Chứng minh lời gọi con thực sự nhỏ hơn

Một mô hình truy hồi chỉ có ý nghĩa khi thuật toán tiến đến trường hợp cơ sở. Thông thường, ta chọn một **đại lượng giảm** là số nguyên không âm và chứng minh đại lượng đó giảm sau mỗi bước đệ quy.

Với kích thước *n*, các dạng giảm thường gặp là:

- Giảm một lượng cố định: *n' = n-1*.
- Giảm theo một tỷ lệ: *n' = floor(n/2)* hoặc *n' = ceil(n/2)*.
- Giảm theo cấu trúc dữ liệu: số nút của cây con nhỏ hơn số nút của cây hiện tại.
- Giảm theo một đại lượng khác: ví dụ số phần tử chưa xử lý, số cạnh còn lại, hoặc một cặp số nguyên theo thứ tự từ điển.

Nếu mọi lời gọi con đều có đại lượng giảm nhỏ hơn và đại lượng đó không thể giảm mãi dưới 0, quá trình đệ quy sẽ kết thúc. Đây là ý tưởng về một đại lượng được sắp thứ tự tốt, thường gọi là *variant* hoặc *termination measure*.

Chỉ nhìn thấy một tham số thay đổi chưa đủ để kết luận đệ quy kết thúc. Ví dụ, nếu hàm gọi lại với cùng kích thước *n* và không có trạng thái nào khác tiến triển, truy hồi có thể không có điểm dừng. Nếu tham số *n* không giảm nhưng một đại lượng khác giảm, hãy nêu rõ đại lượng đó và chứng minh nó giảm ở mọi nhánh.

Điều kiện dừng trong mã cũng phải khớp với mô hình. Nếu mã dừng khi *n ≤ 1*, hãy dùng điều kiện cơ sở tương ứng. Nếu mã có thể nhận đầu vào rỗng, cần xét *n = 0* riêng; tránh viết công thức *n-1* rồi áp dụng cho *n=0* khi lời gọi đó không hợp lệ.

## 4. Quy trình lập truy hồi từ mã đệ quy

Có thể lập mô hình theo trình tự sau:

1. **Xác định trạng thái đầu vào của một lời gọi.** Ghi rõ dữ liệu nào được truyền vào hàm và phần nào của dữ liệu còn phải xử lý.
2. **Chọn hàm đo kích thước.** Đặt *n = size(x)*, hoặc dùng nhiều tham số nếu cần.
3. **Đọc điều kiện cơ sở.** Ghi kích thước mà tại đó hàm không gọi tiếp và chi phí để xử lý trường hợp đó.
4. **Đếm các lời gọi con.** Phân biệt các lời gọi được thực hiện đồng thời theo cấu trúc thuật toán với các nhánh chỉ chọn một.
5. **Tính kích thước từng bài toán con.** Dựa vào đoạn dữ liệu hoặc đối số được truyền, không dựa vào tên hàm.
6. **Đếm công việc tại lời gọi hiện tại.** Xét vòng lặp, phép chia dữ liệu, sao chép, so sánh và kết hợp kết quả.
7. **Viết truy hồi và nêu loại phân tích.** Xác định đang xét thời gian xấu nhất, tốt nhất, trung bình hay kỳ vọng.

Một mẫu ghi chép hữu ích là:

| Thành phần | Câu hỏi cần trả lời |
|---|---|
| Kích thước hiện tại | *n* đo lượng dữ liệu nào? |
| Điều kiện cơ sở | Khi nào không gọi đệ quy nữa? |
| Số lời gọi con | Có bao nhiêu lời gọi được thực hiện trong một lần chạy? |
| Kích thước con | Mỗi đối số mới tạo ra bài toán cỡ bao nhiêu? |
| Công việc cục bộ | Trước và sau lời gọi con, hàm làm gì? |
| Đại lượng giảm | Vì sao mọi nhánh cuối cùng đến trường hợp cơ sở? |
| Loại chi phí | Đang mô hình hóa thời gian, bộ nhớ hay một tài nguyên khác? |

## 5. Ví dụ: giảm bài toán đi một phần tử

Xét hàm tính tổng các số trong một mảng bằng cách cộng phần tử cuối với tổng của phần còn lại:

~~~text
SUM(A, n):
    if n == 0:
        return 0
    return A[n - 1] + SUM(A, n - 1)
~~~

Một lời gọi với tham số *n* xử lý *n* phần tử. Nó tạo đúng một lời gọi con có kích thước *n-1*. Phần việc ngoài lời gọi con chỉ gồm kiểm tra điều kiện và một phép cộng, nên có chi phí Θ(1).

Ta có:

~~~text
T(0) = Θ(1)
T(n) = T(n-1) + Θ(1), với n > 0
~~~

Khai triển vài bước:

~~~text
T(n) = T(n-1) + c
     = T(n-2) + 2c
     = T(n-3) + 3c
     = ...
     = T(0) + nc
~~~

Do đó *T(n) = Θ(n)*. Có *n+1* lời gọi tính cả lời gọi cơ sở, và độ sâu ngăn xếp tăng tuyến tính theo *n*. Nếu mỗi khung gọi dùng bộ nhớ hằng số, bộ nhớ ngăn xếp là Θ(n).

Ví dụ này cho thấy số lời gọi và độ sâu có thể cùng tuyến tính, nhưng chúng là hai đại lượng khác nhau. Trong một thuật toán phân nhánh, tổng số lời gọi có thể lớn hơn nhiều so với độ sâu lớn nhất.

## 6. Ví dụ: chỉ tiếp tục trên một nửa bài toán

Tìm kiếm nhị phân trên một đoạn đã được sắp xếp so sánh phần tử giữa với giá trị cần tìm. Sau phép so sánh, thuật toán chỉ tiếp tục ở nửa trái hoặc nửa phải:

~~~text
BINARY-SEARCH(A, left, right, target):
    if left > right:
        return NOT_FOUND

    mid = floor((left + right) / 2)

    if A[mid] == target:
        return mid
    if target < A[mid]:
        return BINARY-SEARCH(A, left, mid - 1, target)
    return BINARY-SEARCH(A, mid + 1, right, target)
~~~

Kích thước hiện tại là số phần tử trong đoạn [left, right]. Mỗi lời gọi không thành công chỉ tạo một lời gọi con, với kích thước không vượt quá floor(*n/2*). Chi phí cục bộ là Θ(1), nên mô hình xấu nhất có thể viết:

~~~text
T(n) = T(floor(n/2)) + Θ(1), với n > 1
T(0) = Θ(1), T(1) = Θ(1)
~~~

Sau *j* lần chia, kích thước còn không quá *n/2ʲ*. Ta dừng khi kích thước còn tối đa một phần tử, vì vậy số lần chia tỷ lệ với log₂ *n*. Suy ra:

~~~text
T(n) = Θ(log n)
~~~

Độ sâu ngăn xếp cũng là Θ(log *n*), do mỗi lời gọi chỉ chờ một lời gọi con. Cần chú ý rằng nhánh tìm thấy phần tử có thể kết thúc sớm; kết quả trên mô tả cận xấu nhất theo kích thước đoạn.

## 7. Ví dụ: một lời gọi tạo hai bài toán con

Sắp xếp trộn chia mảng thành hai nửa, sắp xếp cả hai nửa rồi trộn hai kết quả. Với *n* phần tử, hai bài toán con có kích thước xấp xỉ *n/2*. Công việc trộn cần thời gian tuyến tính theo tổng số phần tử:

~~~text
T(n) = T(floor(n/2)) + T(ceil(n/2)) + Θ(n)
~~~

Khi bỏ qua sai khác làm tròn trong phân tích tiệm cận, ta thường viết:

~~~text
T(n) = 2T(n/2) + Θ(n)
~~~

với *T(1) = Θ(1)*. Ở mỗi mức của cây đệ quy, tổng công việc trộn là Θ(n). Có Θ(log n) mức, nên:

~~~text
T(n) = Θ(n log n)
~~~

Hai lời gọi con được thực hiện lần lượt trong chương trình thông thường, nhưng cả hai đều phải hoàn thành. Vì thế thời gian của chúng được cộng. Độ sâu ngăn xếp vẫn là Θ(log n): tại một thời điểm, một nhánh đệ quy đi sâu đến mức cơ sở rồi quay lui trước khi nhánh còn lại hoàn tất.

Nếu thao tác trộn tạo mảng phụ tổng kích thước *n*, bộ nhớ phụ có thể là Θ(n), ngoài phần ngăn xếp Θ(log n). Ví dụ này nhấn mạnh rằng truy hồi thời gian không tự động cho biết toàn bộ bộ nhớ cần dùng.

## 8. Ví dụ: nhiều lời gọi có thể lặp lại cùng một bài toán con

Định nghĩa Fibonacci đệ quy trực tiếp:

~~~text
FIB(n):
    if n <= 1:
        return n
    return FIB(n - 1) + FIB(n - 2)
~~~

Với *n > 1*, một lời gọi tạo hai lời gọi con có kích thước *n-1* và *n-2*. Mỗi lời gọi chỉ làm một lượng công việc hằng số ngoài các lời gọi con:

~~~text
T(n) = T(n-1) + T(n-2) + Θ(1)
~~~

Cây đệ quy có nhiều nhánh và một số trạng thái, chẳng hạn *FIB(n-2)*, được tính lại ở nhiều vị trí. Thời gian tăng theo hàm mũ; một cận thường dùng là O(2ⁿ). Điều cần rút ra ở đây là: **số trạng thái khác nhau** và **số lần gọi hàm** không nhất thiết bằng nhau.

Nếu lưu kết quả đã tính bằng memoization, mỗi giá trị *FIB(i)* chỉ cần tính một lần. Có *n+1* trạng thái từ 0 đến *n*, mỗi trạng thái làm công việc hằng số ngoài việc tra cứu và gọi các trạng thái nhỏ hơn. Thời gian giảm còn Θ(n), với bộ nhớ lưu kết quả Θ(n). Truy hồi thời gian lúc này cần mô hình hóa các trạng thái chưa được tính, thay vì đếm mọi lời gọi lặp lại như cách đệ quy ngây thơ.

## 9. Từ kích thước lời gọi đến cây đệ quy

Có thể hình dung mỗi lời gọi là một nút trong cây đệ quy. Gốc là bài toán kích thước *n*; các con của một nút là những bài toán mà lời gọi đó tạo ra. Mỗi nút mang chi phí cục bộ *c(s)*, trong đó *s* là kích thước bài toán tại nút đó.

Tổng thời gian thực hiện là tổng chi phí cục bộ của tất cả các nút được thăm:

~~~text
T(n) = tổng c(size(v)) trên mọi nút v được thăm
~~~

Cách nhìn này hữu ích khi:

- Mỗi lời gọi tạo nhiều bài toán con.
- Kích thước các bài toán con không bằng nhau.
- Công việc tại mỗi mức thay đổi theo độ sâu.
- Nhiều lời gọi cùng kích thước xuất hiện ở các nhánh khác nhau.

Một số hình dạng thường gặp:

| Hình dạng cây | Trực giác về số lời gọi hoặc độ sâu |
|---|---|
| Một con, kích thước giảm *n-1* | Một đường đi dài khoảng *n* |
| Một con, kích thước giảm còn *n/b*, *b > 1* | Độ sâu khoảng log_b *n* |
| *a* con, mỗi con cỡ *n/b* | Mỗi mức có thể có khoảng *aʲ* nút ở độ sâu *j* |
| Nhiều nhánh chồng lặp trạng thái | Có thể tính lại cùng một bài toán con nhiều lần |

Với truy hồi có dạng gần *T(n) = aT(n/b) + f(n)*, định lý Master có thể giúp tìm nghiệm trong những điều kiện phù hợp. Tuy nhiên, trước khi áp dụng một định lý giải truy hồi, phải lập đúng số nhánh, kích thước từng nhánh và chi phí cục bộ. Không nên ép một truy hồi có kích thước con không đều hoặc số nhánh thay đổi vào dạng chuẩn khi chưa chứng minh phép xấp xỉ là hợp lệ.

## 10. Phân tích bộ nhớ riêng với thời gian

Mỗi lời gọi thường cần một khung ngăn xếp để lưu tham số, biến cục bộ và vị trí quay lại sau khi lời gọi con kết thúc. Nếu một lời gọi có kích thước *n* tạo một lời gọi con có kích thước *n'*, và mỗi khung dùng Θ(1) bộ nhớ, có thể mô hình hóa phần ngăn xếp bằng:

~~~text
S(n) = S(n') + Θ(1)
~~~

Vì vậy, đệ quy giảm *n* đi một đơn vị thường cần Θ(n) bộ nhớ ngăn xếp; đệ quy chia đôi và chỉ đi sâu theo một nhánh thường cần Θ(log n).

Với nhiều lời gọi con, cần xem thời điểm sống của dữ liệu:

- Nếu các lời gọi con chạy lần lượt và kết quả của nhánh trước được giải phóng trước khi nhánh sau cần bộ nhớ, phần ngăn xếp thường phụ thuộc vào nhánh sâu nhất.
- Nếu kết quả hoặc vùng nhớ của nhiều nhánh cùng được giữ lại, bộ nhớ có thể phải cộng các phần đang còn sống.
- Nếu mỗi lời gọi tạo một mảng phụ, cấu trúc nút hoặc bản sao dữ liệu, phải cộng phần bộ nhớ đó vào mô hình.

Do đó, hãy lập mô hình thời gian và bộ nhớ riêng. Độ sâu đệ quy cho biết số khung gọi tối đa trên một đường đi; nó không cho biết tổng số lời gọi trong toàn bộ cây, cũng không tự động tính các mảng phụ được cấp phát.

## 11. Những lỗi mô hình hóa thường gặp

**Dùng sai kích thước.** Một hàm nhận mảng nhưng chỉ xử lý một đoạn con thì kích thước là độ dài đoạn, không phải độ dài toàn bộ mảng nếu hai đại lượng khác nhau.

**Chỉ ghi kích thước của lời gọi đầu tiên.** Phải xác định kích thước của từng đối số được truyền ở mọi nhánh. Với chia đôi, kích thước con có thể là floor(*n/2*) và ceil(*n/2*), không phải luôn đúng bằng *n/2*.

**Bỏ quên công việc cục bộ.** Một lời gọi có thể duyệt toàn bộ mảng trước khi gọi đệ quy hoặc sau khi nhận kết quả. Khi đó *c(n)* có thể là Θ(n), không phải Θ(1).

**Cộng những nhánh không cùng được thực hiện.** Nếu một điều kiện chỉ chọn một nhánh, không cộng thời gian của tất cả nhánh như thể chúng đều chạy. Với cận xấu nhất, xét nhánh tốn thời gian nhất có thể xảy ra.

**Nhầm số lời gọi với độ sâu.** Cây có thể rất rộng nhưng nông, hoặc hẹp nhưng sâu. Đếm tổng nút để phân tích thời gian; xét đường đi dài nhất để phân tích độ sâu ngăn xếp.

**Bỏ qua trạng thái lặp.** Hai lời gọi có thể giải cùng một bài toán con. Nếu thuật toán không lưu kết quả, chúng vẫn có thể được thực hiện nhiều lần; nếu có memoization, hãy đếm các trạng thái thực sự được tính.

**Không chứng minh điều kiện dừng.** Một công thức có vẻ giảm ở nhánh chính vẫn có thể có nhánh khác không tiến triển. Phải kiểm tra tất cả nhánh có thể chạy và đối chiếu với điều kiện cơ sở trong mã.

**Dùng truy hồi thời gian để kết luận bộ nhớ.** Hai tài nguyên có quy tắc cộng khác nhau. Hãy xác định khung gọi, dữ liệu còn sống và bộ nhớ phụ trước khi kết luận.

## 12. Tự kiểm tra mô hình

Với mỗi hàm đệ quy, hãy thử trả lời các câu hỏi sau trước khi giải truy hồi:

- Một lời gọi đang xử lý tập dữ liệu hoặc trạng thái nào?
- Đại lượng nào đo kích thước của trạng thái đó?
- Trường hợp cơ sở xảy ra ở kích thước nào?
- Có bao nhiêu lời gọi con thực sự được thực hiện trong một lần chạy?
- Kích thước từng bài toán con được suy ra từ đối số nào?
- Các lời gọi con được thực hiện tất cả hay chỉ chọn một nhánh?
- Chi phí cục bộ gồm những thao tác nào?
- Đại lượng nào giảm để bảo đảm thuật toán kết thúc?
- Mô hình đang mô tả thời gian xấu nhất, trung bình, kỳ vọng hay bộ nhớ?

### Bài tập ngắn

**Bài 1.** Một hàm xử lý *n* phần tử, bỏ phần tử cuối rồi gọi lại chính nó trên *n-1* phần tử. Mỗi lời gọi chỉ thực hiện một số phép toán hằng số. Hãy viết truy hồi và nêu độ sâu ngăn xếp.

**Bài 2.** Một hàm chia đoạn thành hai phần gần bằng nhau, gọi đệ quy trên cả hai phần, rồi duyệt toàn bộ đoạn đúng một lần để kết hợp kết quả. Hãy xác định kích thước hai lời gọi con và chi phí cục bộ.

**Bài 3.** Một hàm chỉ gọi đệ quy trên một nửa đoạn, nhưng trước đó duyệt toàn bộ đoạn để tìm vị trí chia. Hãy giải thích vì sao chi phí cục bộ là tuyến tính và viết dạng truy hồi.

**Bài 4.** Một hàm tạo hai lời gọi với kích thước *n-1* và *n-2*. Hãy giải thích vì sao không thể kết luận thời gian chỉ bằng cách nhìn độ sâu của một nhánh.

### Gợi ý đáp án

1. *T(0) = Θ(1)*, *T(n) = T(n-1) + Θ(1)*. Độ sâu ngăn xếp là Θ(n).
2. Hai kích thước con xấp xỉ floor(*n/2*) và ceil(*n/2*); công việc kết hợp là Θ(n). Truy hồi là tổng hai chi phí con cộng Θ(n).
3. Chỉ có một lời gọi con cỡ khoảng *n/2*, nhưng bước tìm vị trí chia duyệt *n* phần tử. Do đó *T(n) = T(floor(n/2)) + Θ(n)*.
4. Một đường đi sâu không thể hiện số nút ở các nhánh khác. Thời gian phụ thuộc tổng chi phí của toàn bộ cây đệ quy; hai nhánh có thể tiếp tục sinh thêm nhiều lời gọi và lặp lại trạng thái.

## Kết luận

Mô hình hóa một lời gọi bắt đầu bằng việc xác định chính xác trạng thái mà lời gọi đang giải và chọn một đại lượng đo kích thước trạng thái đó. Từ các đối số truyền vào lời gọi con, ta suy ra kích thước mới; từ các thao tác còn lại, ta tính chi phí cục bộ. Ghép các thành phần này với điều kiện cơ sở sẽ tạo ra hệ thức truy hồi phản ánh cấu trúc thực của thuật toán.

Một mô hình tốt phải giải thích được cả ba điều: vì sao đệ quy kết thúc, tổng thời gian đến từ những lời gọi nào, và độ sâu cùng dữ liệu còn sống ảnh hưởng ra sao đến bộ nhớ. Đây là nền tảng để tiếp tục giải truy hồi và so sánh thuật toán theo quy mô đầu vào.
