# Quan hệ tối ưu con và lập luận cho quy hoạch động

Quy hoạch động là một phương pháp thiết kế thuật toán bằng cách mô tả bài toán lớn qua các bài toán con, lưu kết quả của những bài toán con đó và kết hợp chúng để tạo ra lời giải. Cơ sở để làm việc này là **cấu trúc con tối ưu**: lời giải tối ưu của bài toán phải có thể được xây dựng từ lời giải tối ưu của những bài toán con được xác định phù hợp. Tuy nhiên, chỉ nhận ra một vài bài toán con là chưa đủ. Ta còn phải định nghĩa trạng thái sao cho nó chứa đủ thông tin, xây dựng công thức chuyển đúng, xác định trường hợp cơ sở và chứng minh rằng công thức thực sự cho kết quả tối ưu.

Bài học này thuộc chương **Đặc tả và tính đúng** của module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. Module học cách phân tích tính đúng đắn, thời gian và bộ nhớ của thuật toán bằng ký pháp tiệm cận, phân tích vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất. Việc đánh giá còn kết hợp cận dưới, độ khó bài toán, thuật toán song song, chi phí vào/ra và đo thực nghiệm. Với quy hoạch động, lập luận về cấu trúc con tối ưu là cầu nối giữa đặc tả bài toán và chứng minh tính đúng đắn; sau đó ta mới phân tích số trạng thái, số chuyển tiếp, thời gian và bộ nhớ.

## 1. Cấu trúc con tối ưu là gì?

Một bài toán có **cấu trúc con tối ưu** nếu lời giải tối ưu của nó chứa hoặc được tạo thành từ lời giải tối ưu của những bài toán con thích hợp. Nói cách khác, sau khi cố định một quyết định trong lời giải, phần còn lại phải là lời giải tối ưu cho bài toán con tương ứng. Nếu phần còn lại chưa tối ưu, ta có thể thay nó bằng lời giải tốt hơn mà vẫn giữ quyết định đã cố định, từ đó cải thiện lời giải ban đầu. Điều này mâu thuẫn với giả định rằng lời giải ban đầu là tối ưu.

Ví dụ, xét bài toán tìm đường đi ngắn nhất từ đỉnh \(s\) đến đỉnh \(v\). Nếu một đường đi ngắn nhất kết thúc bằng cạnh \((u,v)\), thì đoạn đường từ \(s\) đến \(u\) trên đường đi đó cũng phải là đường đi ngắn nhất từ \(s\) đến \(u\), với điều kiện bài toán và mô hình đường đi được xác định phù hợp. Nếu tồn tại đoạn đường khác ngắn hơn từ \(s\) đến \(u\), ta có thể thay đoạn đầu bằng đường ngắn hơn đó rồi đi tiếp qua cạnh \((u,v)\), tạo ra đường đến \(v\) ngắn hơn. Mâu thuẫn này cho thấy lời giải tối ưu của bài toán lớn dựa trên lời giải tối ưu của bài toán con.

Ví dụ trên là một cách nhận diện cấu trúc con tối ưu: xem xét một phần của lời giải tối ưu, rồi chứng minh rằng phần đó cũng phải tối ưu cho một bài toán con được xác định rõ.

### 1.1. Không nhầm cấu trúc con tối ưu với việc chia nhỏ tùy ý

Không phải cứ chia đầu vào thành nhiều phần rồi giải từng phần là đã có cấu trúc con tối ưu. Các bài toán con phải phản ánh đúng những lựa chọn còn lại và phải giữ được quan hệ với mục tiêu ban đầu.

Chẳng hạn, khi tìm đường đi ngắn nhất, nếu chỉ lưu khoảng cách đến một đỉnh mà bỏ qua thông tin cần thiết về các ràng buộc đã dùng, trạng thái có thể không đủ để mô tả những lựa chọn hợp lệ tiếp theo. Trong một số bài toán tìm đường đi đơn (không lặp đỉnh), tập đỉnh đã đi qua có thể ảnh hưởng đến khả năng tiếp tục; trạng thái chỉ gồm đỉnh hiện tại có thể chưa đủ. Việc thiết kế trạng thái phải xét chính xác điều kiện của bài toán.

### 1.2. Cấu trúc con tối ưu và các bài toán con chồng lặp

Hai khái niệm thường đi cùng nhau nhưng có ý nghĩa khác nhau:

- **Cấu trúc con tối ưu** cho phép biểu diễn lời giải tối ưu bằng lời giải tối ưu của các bài toán con.
- **Bài toán con chồng lặp** xảy ra khi quá trình phân rã cần giải cùng một bài toán con nhiều lần.

Quy hoạch động đặc biệt hữu ích khi có cả hai đặc điểm: cấu trúc con tối ưu giúp xây dựng công thức đúng, còn sự chồng lặp cho phép tiết kiệm công việc bằng cách lưu và tái sử dụng kết quả. Nếu các bài toán con không chồng lặp, chia để trị có thể phù hợp hơn; nếu có chồng lặp nhưng công thức không bảo đảm tính tối ưu, chỉ lưu kết quả cũng không làm thuật toán trở nên đúng.

## 2. Nguyên lý tối ưu và quan hệ truy hồi

Nguyên lý tối ưu thường được diễn đạt như sau: một quyết định tối ưu ở hiện tại phải dẫn đến một phần còn lại tối ưu cho trạng thái tiếp theo. Từ nguyên lý này, ta xây dựng **quan hệ truy hồi** cho giá trị tối ưu.

Giả sử \(F(s)\) là giá trị tối ưu của bài toán con được mô tả bởi trạng thái \(s\). Nếu ở trạng thái \(s\) ta có thể chọn một trong các quyết định \(a\) thuộc tập hợp \(A(s)\), và sau quyết định đó chuyển sang trạng thái con \(s_a\), một dạng công thức phổ biến là:

\[
F(s)=\min_{a\in A(s)}\{c(s,a)+F(s_a)\},
\]

đối với bài toán tối thiểu hóa. Ở đây \(c(s,a)\) là chi phí phát sinh ngay khi chọn \(a\). Với bài toán tối đa hóa, ta thường dùng:

\[
F(s)=\max_{a\in A(s)}\{g(s,a)+F(s_a)\}.
\]

Các công thức trên chỉ là khuôn mẫu. Có bài toán có nhiều bài toán con sau một quyết định, có bài toán kết hợp nhiều kết quả con, và có bài toán cần trạng thái nhiều chiều. Điều cốt yếu là mọi lựa chọn hợp lệ phải được xét và các trạng thái con phải mô tả chính xác phần việc còn lại.

Một quan hệ truy hồi hoàn chỉnh cần có:

1. **Định nghĩa trạng thái:** trạng thái đại diện cho bài toán con nào và giá trị lưu trữ có nghĩa gì.
2. **Các lựa chọn hoặc chuyển tiếp:** những cách hợp lệ để đi từ trạng thái hiện tại đến các trạng thái nhỏ hơn.
3. **Công thức kết hợp:** cách tính giá trị hiện tại từ các giá trị con và chi phí phát sinh.
4. **Trường hợp cơ sở:** kết quả của trạng thái nhỏ nhất, không cần phân rã tiếp.
5. **Thứ tự phụ thuộc:** cách bảo đảm các trạng thái con đã có kết quả trước khi tính trạng thái hiện tại.

Thiếu một trong các thành phần này, công thức có thể không xác định được, tính sai hoặc không thể triển khai theo thứ tự hữu hạn.

## 3. Thiết kế trạng thái: lưu đủ thông tin cần thiết

Trạng thái là mô tả cô đọng của một bài toán con. Một trạng thái tốt giữ lại mọi thông tin ảnh hưởng đến các quyết định còn lại, đồng thời bỏ qua những chi tiết không còn cần thiết.

Ví dụ, với bài toán chọn các công việc không giao nhau, khi các công việc đã được sắp xếp theo thời điểm kết thúc, trạng thái có thể chỉ cần một chỉ số \(j\): giá trị tối ưu khi chỉ xét \(j\) công việc đầu tiên. Chỉ số \(j\) đủ vì nếu chọn công việc thứ \(j\), các công việc còn tương thích đều nằm trong một tiền tố đã được xác định bằng chỉ số \(p(j)\).

Ngược lại, nếu trạng thái bỏ qua một yếu tố có thể làm thay đổi lựa chọn tương lai, hai tình huống khác nhau có thể bị gộp nhầm thành cùng một trạng thái. Khi đó, một giá trị lưu trữ duy nhất không thể đại diện đúng cho cả hai tình huống.

### 3.1. Nguyên tắc kiểm tra trạng thái

Khi đề xuất một trạng thái, hãy tự hỏi:

- Trạng thái này đang giải chính xác bài toán con nào?
- Hai lịch sử khác nhau nhưng cùng trạng thái có thật sự có cùng tập lựa chọn hợp lệ trong tương lai không?
- Giá trị tối ưu của trạng thái có độc lập với những chi tiết lịch sử đã bị bỏ đi không?
- Sau mỗi quyết định, trạng thái con có nhỏ hơn hoặc tiến gần trường hợp cơ sở không?
- Có thể tính trạng thái hiện tại chỉ từ các trạng thái con đã định nghĩa không?

Nếu câu trả lời cho câu hỏi về các lựa chọn tương lai là không, trạng thái có thể thiếu thông tin. Ta cần bổ sung chiều trạng thái hoặc thay đổi cách phân rã.

### 3.2. Trạng thái không nhất thiết chỉ có một chỉ số

Nhiều bài toán cần nhiều tham số. Với bài toán ba lô 0/1, trạng thái thường là \(DP[i,w]\): giá trị lớn nhất có thể đạt khi chỉ xét \(i\) món đồ đầu tiên và sức chứa còn giới hạn ở \(w\). Chỉ số \(i\) mô tả tập món được phép chọn; \(w\) mô tả tài nguyên còn có thể dùng. Nếu chỉ lưu \(i\), ta không thể phân biệt hai sức chứa khác nhau và có thể chọn các tổ hợp không phù hợp.

Với bài toán trên hai chuỗi, trạng thái có thể là \(L[i,j]\), độ dài dãy con chung dài nhất của hai tiền tố có độ dài \(i\) và \(j\). Hai chỉ số là cần thiết vì phần đã xét của mỗi chuỗi có thể dài khác nhau.

Trạng thái nhiều chiều thường làm tăng số trạng thái. Đây là sự đánh đổi giữa tính đầy đủ của mô hình và chi phí tính toán. Không được bỏ một chiều chỉ để giảm độ phức tạp nếu chiều đó cần thiết cho tính đúng đắn.

## 4. Ví dụ chính: chọn công việc không giao nhau có tổng giá trị lớn nhất

Xét \(n\) công việc. Công việc \(j\) có thời điểm bắt đầu \(s_j\), thời điểm kết thúc \(f_j\) và giá trị \(v_j\). Hai công việc tương thích nếu chúng không chồng lấn; theo quy ước ở đây, công việc trước có thể kết thúc đúng lúc công việc sau bắt đầu, tức \(f_i\leq s_j\).

Mục tiêu là chọn một tập công việc đôi một tương thích sao cho tổng giá trị lớn nhất. Có thể bỏ qua mọi công việc và nhận giá trị 0.

### 4.1. Chuẩn bị dữ liệu

Sắp xếp công việc theo thời điểm kết thúc không giảm:

\[
f_1\leq f_2\leq \cdots \leq f_n.
\]

Với mỗi công việc \(j\), định nghĩa \(p(j)\) là chỉ số lớn nhất \(i<j\) sao cho:

\[
f_i\leq s_j.
\]

Nếu không có công việc nào như vậy, đặt \(p(j)=0\). Vì dữ liệu đã sắp xếp theo thời điểm kết thúc, các công việc tương thích với \(j\) ở phía trước nằm trong tiền tố từ 1 đến \(p(j)\).

### 4.2. Định nghĩa trạng thái

Đặt:

\[
OPT(j)=\text{giá trị lớn nhất có thể đạt khi chỉ xét các công việc }1,\ldots,j.
\]

Trạng thái \(j\) là đủ vì ta đã sắp xếp theo thời điểm kết thúc và dùng \(p(j)\) để xác định chính xác tiền tố tương thích nếu chọn công việc \(j\).

Trường hợp cơ sở:

\[
OPT(0)=0.
\]

Không có công việc nào thì giá trị tốt nhất bằng 0.

### 4.3. Xây dựng công thức chuyển

Xét một lịch làm việc tối ưu trong các công việc từ 1 đến \(j\). Chỉ có hai trường hợp:

- **Không chọn công việc \(j\):** khi đó toàn bộ lịch nằm trong các công việc từ 1 đến \(j-1\). Giá trị tốt nhất là \(OPT(j-1)\).
- **Chọn công việc \(j\):** mọi công việc khác trong lịch phải kết thúc không muộn hơn \(s_j\). Chúng thuộc tiền tố từ 1 đến \(p(j)\). Giá trị tốt nhất của phần đó là \(OPT(p(j))\), sau đó cộng thêm \(v_j\).

Do phải chọn phương án tốt hơn trong hai trường hợp:

\[
OPT(j)=\max\left(OPT(j-1),\ v_j+OPT(p(j))\right).
\]

Đây là quan hệ truy hồi của bài toán. Nó xét đầy đủ hai khả năng: bỏ hoặc lấy công việc cuối cùng của tiền tố.

### 4.4. Một ví dụ số

Giả sử các công việc sau đã được sắp xếp theo thời điểm kết thúc:

| Công việc \(j\) | Bắt đầu \(s_j\) | Kết thúc \(f_j\) | Giá trị \(v_j\) | \(p(j)\) |
|---:|---:|---:|---:|---:|
| 1 | 1 | 3 | 5 | 0 |
| 2 | 2 | 5 | 6 | 0 |
| 3 | 4 | 6 | 5 | 1 |
| 4 | 6 | 7 | 4 | 3 |
| 5 | 5 | 8 | 11 | 2 |
| 6 | 8 | 9 | 2 | 5 |

Tính lần lượt:

| \(j\) | \(OPT(j-1)\) | \(v_j+OPT(p(j))\) | \(OPT(j)\) |
|---:|---:|---:|---:|
| 0 | — | — | 0 |
| 1 | 0 | \(5+0=5\) | 5 |
| 2 | 5 | \(6+0=6\) | 6 |
| 3 | 6 | \(5+5=10\) | 10 |
| 4 | 10 | \(4+10=14\) | 14 |
| 5 | 14 | \(11+6=17\) | 17 |
| 6 | 17 | \(2+17=19\) | 19 |

Giá trị tối ưu là \(OPT(6)=19\). Truy vết các quyết định trong bảng cho tập công việc 2, 5 và 6: công việc 2 kết thúc lúc 5, công việc 5 bắt đầu lúc 5 và kết thúc lúc 8, công việc 6 bắt đầu lúc 8. Ba công việc tương thích và có tổng giá trị \(6+11+2=19\).

Ví dụ này cho thấy công thức không đơn giản cộng các công việc có giá trị lớn. Nó chỉ cộng giá trị của công việc \(j\) với một trạng thái con đã được chứng minh là tương thích.

### 4.5. Thuật toán quy hoạch động

Sau khi sắp xếp và tính \(p(j)\), có thể tính bảng theo thứ tự tăng của \(j\):

~~~text
sap_xep cong_viec theo thoi_diem_ket_thuc

for j = 1 to n:
    p[j] = chi_so_lon_nhat_i_nho_hon_j
           sao_cho ket_thuc[i] <= bat_dau[j]
    neu_khong_co_thi p[j] = 0

OPT[0] = 0
for j = 1 to n:
    bo_qua = OPT[j - 1]
    chon = gia_tri[j] + OPT[p[j]]
    OPT[j] = max(bo_qua, chon)

return OPT[n]
~~~

Có thể tìm \(p(j)\) bằng tìm kiếm nhị phân trên các thời điểm kết thúc của các công việc đứng trước \(j\). Việc sắp xếp và tìm các chỉ số tiền nhiệm mất \(O(n\log n)\); bảng quy hoạch động cần \(O(n)\) thời gian. Tổng thời gian là \(O(n\log n)\), bộ nhớ phụ là \(O(n)\).

### 4.6. Khôi phục tập công việc được chọn

Bảng \(OPT\) cho biết giá trị tối ưu, nhưng nếu cần danh sách công việc, ta phải truy vết các quyết định:

~~~text
j = n
danh_sach = rong

while j > 0:
    neu gia_tri[j] + OPT[p[j]] == OPT[j]:
        them j vao danh_sach
        j = p[j]
    else:
        j = j - 1

dao_nguoc(danh_sach)
return danh_sach
~~~

Nếu hai phương án bằng nhau, chọn công việc \(j\) vẫn tạo ra một lời giải tối ưu; chọn bỏ qua cũng có thể tạo ra một lời giải tối ưu. Điều kiện bằng nhau trong đoạn mã trên chọn nhánh lấy công việc. Việc truy vết mất \(O(n)\) thời gian trong trường hợp xấu nhất và cần bộ nhớ cho danh sách kết quả.

## 5. Chứng minh tính đúng đắn của quy hoạch động

Viết được công thức chưa chứng minh thuật toán đúng. Ta cần chứng minh giá trị mà thuật toán tính cho mỗi trạng thái đúng bằng giá trị tối ưu được định nghĩa cho trạng thái đó.

Với bài toán chọn công việc, có thể dùng quy nạp theo \(j\).

### 5.1. Cơ sở quy nạp

Khi \(j=0\), không có công việc nào. Lịch duy nhất có thể chọn là lịch rỗng, có tổng giá trị 0. Thuật toán đặt \(OPT(0)=0\), nên kết quả đúng.

### 5.2. Giả thiết quy nạp

Giả sử với mọi chỉ số nhỏ hơn \(j\), các giá trị mà thuật toán đã tính đều đúng: \(OPT(i)\) là giá trị lớn nhất có thể đạt khi chỉ xét \(i\) công việc đầu tiên.

### 5.3. Bước quy nạp

Xét một lịch tối ưu \(S\) trong các công việc từ 1 đến \(j\). Ta chia thành hai trường hợp loại trừ nhau.

**Trường hợp 1: \(S\) không chứa công việc \(j\).**

Khi đó \(S\) chỉ chứa các công việc từ 1 đến \(j-1\). Theo định nghĩa và giả thiết quy nạp, giá trị của lịch tối ưu trong tiền tố này là \(OPT(j-1)\). Vì vậy phương án bỏ qua \(j\) đạt giá trị tối ưu của trường hợp này.

**Trường hợp 2: \(S\) chứa công việc \(j\).**

Do các công việc trong lịch phải đôi một tương thích, mọi công việc khác trong \(S\) phải kết thúc không muộn hơn thời điểm bắt đầu \(s_j\). Theo định nghĩa \(p(j)\), những công việc đó đều thuộc tiền tố từ 1 đến \(p(j)\).

Phần \(S\) bỏ công việc \(j\) đi phải là một lịch tối ưu cho tiền tố này. Nếu nó không tối ưu, tồn tại một lịch khác trong các công việc 1 đến \(p(j)\) có giá trị lớn hơn. Mọi công việc trong lịch thay thế đều kết thúc không muộn hơn \(s_j\), nên có thể ghép chúng với công việc \(j\). Ta sẽ thu được lịch tương thích có giá trị lớn hơn \(S\), trái với giả định \(S\) là tối ưu.

Do đó giá trị tốt nhất trong trường hợp chọn \(j\) là \(v_j+OPT(p(j))\), theo giả thiết quy nạp.

Hai trường hợp bao phủ mọi lịch có thể có. Lấy giá trị lớn hơn của chúng cho ta:

\[
OPT(j)=\max\left(OPT(j-1),v_j+OPT(p(j))\right).
\]

Đây chính là giá trị mà thuật toán gán cho trạng thái \(j\). Theo quy nạp, mọi trạng thái \(OPT(j)\) đều đúng, đặc biệt \(OPT(n)\) là giá trị tối ưu của toàn bộ bài toán.

### 5.4. Tách hai nghĩa của chứng minh

Một chứng minh đầy đủ thường cần hai phần:

- **Công thức tối ưu:** chứng minh mọi lời giải tối ưu phải thuộc một trong các trường hợp đã xét và mỗi trường hợp được biểu diễn chính xác bởi các trạng thái con.
- **Tính toán đúng thứ tự:** chứng minh thuật toán đã tính các trạng thái con trước khi sử dụng chúng, nên các giá trị được lấy trong công thức là đúng.

Trong ví dụ này, \(p(j)<j\) và \(j-1<j\). Vì vậy khi tính \(OPT(j)\) theo thứ tự tăng dần, cả \(OPT(j-1)\) và \(OPT(p(j))\) đều đã có. Phần quy nạp xác nhận kết quả của từng trạng thái; thứ tự vòng lặp bảo đảm cách cài đặt thực hiện đúng quan hệ truy hồi.

## 6. Một ví dụ ngắn khác: dãy con chung dài nhất

Cho hai chuỗi \(X\) và \(Y\), có độ dài lần lượt là \(n\) và \(m\). Dãy con không nhất thiết gồm các ký tự liên tiếp, nhưng phải giữ nguyên thứ tự xuất hiện. Ta muốn tìm độ dài dãy con chung dài nhất (LCS).

Định nghĩa \(L[i,j]\) là độ dài LCS của hai tiền tố \(X[1..i]\) và \(Y[1..j]\). Trường hợp cơ sở:

\[
L[i,0]=0,\qquad L[0,j]=0.
\]

Nếu ký tự cuối của hai tiền tố giống nhau, tức \(X[i]=Y[j]\), ta có thể ghép ký tự đó vào một LCS của hai tiền tố ngắn hơn:

\[
L[i,j]=L[i-1,j-1]+1.
\]

Nếu hai ký tự cuối khác nhau, một LCS không thể đồng thời kết thúc bằng cả hai ký tự đó. Một trong hai ký tự cuối phải không được dùng; ta xét bỏ ký tự cuối của \(X\) hoặc bỏ ký tự cuối của \(Y\):

\[
L[i,j]=\max(L[i-1,j],L[i,j-1]).
\]

Trạng thái \((i,j)\) chứa đủ thông tin vì phần đã xét của mỗi chuỗi được xác định bởi hai tiền tố. Các trạng thái phụ thuộc vào chỉ số nhỏ hơn, nên có thể tính bảng theo hàng hoặc cột tăng dần. Có \(O(nm)\) trạng thái, mỗi trạng thái cần \(O(1)\) công việc, do đó thời gian là \(O(nm)\). Bảng đầy đủ cần \(O(nm)\) bộ nhớ; nếu chỉ cần độ dài, có thể tối ưu bộ nhớ xuống \(O(\min(n,m))\) bằng cách giữ các hàng cần thiết. Nếu cần khôi phục dãy con, phải lưu thêm thông tin truy vết hoặc dùng phương pháp khôi phục phù hợp.

Ví dụ này minh họa một trạng thái hai chiều. Nó cũng cho thấy cùng một ý tưởng: mô tả bài toán con bằng tiền tố, xét các trường hợp dựa trên ký tự cuối và chứng minh công thức bằng cách phân loại lời giải tối ưu.

## 7. Cấu trúc con tối ưu không đồng nghĩa với lựa chọn tham lam

Thuật toán tham lam thường đưa ra một quyết định cục bộ rồi tiếp tục với phần còn lại. Để cách làm này đúng, cần chứng minh có một lời giải tối ưu chứa lựa chọn tham lam đó (tính chất lựa chọn tham lam), cùng với cấu trúc con tối ưu của phần còn lại.

Quy hoạch động cũng dựa vào cấu trúc con tối ưu, nhưng thường giữ lại nhiều khả năng ở mỗi trạng thái và so sánh chúng bằng công thức. Nó không mặc định rằng lựa chọn có vẻ tốt nhất ở bước hiện tại sẽ nằm trong một lời giải toàn cục tối ưu.

Trong bài toán chọn công việc ở trên, chọn công việc có giá trị lớn nhất trước có thể khiến ta bỏ lỡ nhiều công việc ngắn hơn nhưng tổng giá trị lớn hơn. Chọn công việc kết thúc sớm nhất cũng không giải quyết được bài toán khi mỗi công việc có giá trị riêng. Công thức quy hoạch động xét cả phương án lấy và bỏ công việc cuối cùng, sau đó dùng giá trị tối ưu của trạng thái con để so sánh.

Một bài toán có cấu trúc con tối ưu chưa chắc có thuật toán tham lam đúng. Muốn dùng tham lam, cần thêm lập luận chứng minh lựa chọn cục bộ được phép cố định mà không làm mất mọi lời giải tối ưu. Nếu chưa chứng minh được điều đó, quy hoạch động có thể là cách an toàn hơn để xét các phương án.

## 8. Từ quan hệ tối ưu đến thuật toán có thể chạy

Sau khi xác định trạng thái và công thức, cần chọn cách tính.

### 8.1. Ghi nhớ kết quả từ trên xuống

Trong cách tiếp cận đệ quy có ghi nhớ (memoization), ta viết hàm giải một trạng thái. Trước khi tính, kiểm tra xem trạng thái đó đã có kết quả chưa. Nếu có, trả về ngay; nếu chưa, tính các trạng thái con, lưu kết quả rồi trả về.

~~~text
giai(s):
    neu s la trang_thai_co_so:
        return ket_qua_co_so

    neu da_luu(s):
        return bang[s]

    ket_qua = ket_hop(giai(cac_trang_thai_con_cua_s))
    bang[s] = ket_qua
    return ket_qua
~~~

Ưu điểm là chỉ tính những trạng thái thực sự được yêu cầu từ trạng thái ban đầu. Cách này thường dễ chuyển từ định nghĩa đệ quy sang chương trình. Cần chú ý độ sâu đệ quy và chi phí ngăn xếp.

### 8.2. Tính từ dưới lên

Trong cách tiếp cận lặp (tabulation), ta liệt kê các trạng thái theo thứ tự sao cho mọi trạng thái phụ thuộc đã được tính trước. Sau đó điền bảng bằng vòng lặp.

Với bài toán chọn công việc, trạng thái \(j\) chỉ phụ thuộc vào các chỉ số nhỏ hơn, nên tính \(OPT[0],OPT[1],\ldots,OPT[n]\) là hợp lệ.

Ưu điểm là kiểm soát rõ thứ tự tính toán và thường tránh được chi phí ngăn xếp đệ quy. Tuy nhiên, ta có thể tính cả những trạng thái không cần thiết nếu bảng được duyệt đầy đủ.

### 8.3. Hai cách tính phải dùng cùng một quan hệ đúng

Memoization và tabulation là hai cách thực thi cùng một mô hình trạng thái và công thức. Chuyển từ đệ quy sang vòng lặp không tự sửa được công thức sai. Ngược lại, công thức đúng nhưng thứ tự tính không hợp lệ có thể khiến chương trình đọc một ô bảng chưa được tính.

Khi triển khai, hãy ghi rõ:

- Trạng thái nào là cơ sở và được khởi tạo ở đâu.
- Trạng thái nào phụ thuộc vào trạng thái nào.
- Thứ tự tính bảo đảm mọi phụ thuộc đã sẵn sàng.
- Giá trị chưa tính được phân biệt với giá trị hợp lệ như thế nào.
- Có cần lưu quyết định để khôi phục nghiệm hay chỉ cần giá trị tối ưu.

## 9. Cách xây dựng chứng minh cho một bài toán quy hoạch động

Một khuôn mẫu hữu ích để chứng minh quy hoạch động đúng gồm các bước sau.

**Bước 1 — Phát biểu bất biến của trạng thái.** Viết thành câu chính xác: \(DP[s]\) bằng đại lượng tối ưu nào, trên tập lựa chọn nào và dưới những ràng buộc nào.

**Bước 2 — Chứng minh phân rã bao phủ mọi lời giải.** Lấy một lời giải tối ưu bất kỳ và chỉ ra nó phải thuộc ít nhất một trong các trường hợp được công thức xét. Các trường hợp nên bao phủ mọi khả năng; nếu cần, chúng có thể giao nhau miễn việc lấy min hoặc max vẫn đúng.

**Bước 3 — Chứng minh lời giải con phải tối ưu.** Giả sử một phần của lời giải tối ưu không phải lời giải tối ưu cho trạng thái con. Thay phần đó bằng lời giải tốt hơn của trạng thái con. Nếu phép thay vẫn thỏa mọi ràng buộc và cải thiện mục tiêu, ta có mâu thuẫn. Đây thường là bước cốt lõi để chứng minh cấu trúc con tối ưu.

**Bước 4 — Chứng minh công thức không bỏ sót hoặc thêm lựa chọn sai.** Mỗi chuyển tiếp phải tương ứng với một lựa chọn hợp lệ. Mọi lựa chọn hợp lệ cần được xét hoặc được đại diện bởi một trường hợp trong công thức.

**Bước 5 — Kiểm tra trường hợp cơ sở.** Các trạng thái nhỏ nhất phải có đáp án đúng trực tiếp từ đặc tả. Không được gán một giá trị cơ sở thuận tiện nhưng không có ý nghĩa với bài toán.

**Bước 6 — Chứng minh thứ tự tính.** Với cách tính từ dưới lên, chỉ ra mọi trạng thái phụ thuộc được tính trước. Với cách ghi nhớ, chỉ ra mỗi lời gọi đi đến trạng thái nhỏ hơn hoặc trạng thái đã lưu, và quá trình kết thúc.

**Bước 7 — Kết luận trạng thái đích là đáp án.** Chỉ ra trạng thái nào biểu diễn bài toán gốc. Có bài toán đáp án nằm ở một ô, có bài toán cần lấy min hoặc max trên nhiều trạng thái cuối.

Khuôn mẫu này giúp tránh một lỗi thường gặp: chứng minh rằng công thức có vẻ hợp lý nhưng không chứng minh rằng nó biểu diễn đúng mọi lời giải tối ưu.

## 10. Những dấu hiệu cho thấy trạng thái hoặc công thức chưa đúng

### 10.1. Trạng thái không chứa đủ thông tin

Nếu hai lịch sử khác nhau được ánh xạ vào cùng một trạng thái nhưng có các lựa chọn hợp lệ trong tương lai khác nhau, trạng thái không đủ. Ví dụ, một bài toán đường đi có ràng buộc không được thăm lại đỉnh có thể cần lưu tập đỉnh đã thăm; chỉ lưu đỉnh hiện tại không thể xác định cạnh nào còn được phép đi.

### 10.2. Ghép các bài toán con tạo ra lời giải không hợp lệ

Khi cộng hai giá trị tối ưu con, cần chứng minh hai lời giải con có thể kết hợp mà không vi phạm ràng buộc. Trong bài toán chọn công việc, chỉ cộng \(v_j\) với \(OPT(p(j))\) vì mọi công việc trong tiền tố \(p(j)\) kết thúc trước hoặc đúng thời điểm \(j\) bắt đầu. Nếu chọn sai tiền tố, phép ghép có thể tạo ra lịch chồng lấn.

### 10.3. Dùng kết quả tối ưu con nhưng không tối ưu cho đúng trạng thái

Một trạng thái phải có cùng giới hạn và điều kiện như phần còn lại của bài toán sau quyết định. Nếu đã chọn một món đồ trong ba lô, sức chứa còn lại giảm đi; không thể dùng kết quả tối ưu cho sức chứa ban đầu.

### 10.4. Thiếu trường hợp trong công thức

Nếu lời giải tối ưu có thể bắt đầu bằng một lựa chọn mà công thức không xét, thuật toán có thể bỏ qua đáp án. Hãy phân loại lời giải tối ưu theo một quyết định rõ ràng, chẳng hạn có chọn hay không chọn phần tử cuối, hoặc cạnh cuối cùng của đường đi.

### 10.5. Trường hợp cơ sở không khớp đặc tả

Ví dụ, bài toán tối đa hóa có thể cho phép chọn tập rỗng, khi đó giá trị cơ sở thường là 0. Nếu bắt buộc phải chọn ít nhất một phần tử, giá trị cơ sở và trạng thái cuối phải thay đổi. Cùng một công thức chuyển có thể đúng cho một đặc tả nhưng sai cho đặc tả khác.

### 10.6. Có cấu trúc con tối ưu nhưng số trạng thái quá lớn

Cấu trúc con tối ưu bảo đảm cách phân rã về mặt lời giải, không bảo đảm thuật toán hiệu quả. Nếu số trạng thái là mũ theo kích thước đầu vào hoặc mỗi trạng thái có quá nhiều chuyển tiếp, quy hoạch động vẫn có thể tốn thời gian rất lớn. Cần đếm số trạng thái và số lựa chọn được xét ở mỗi trạng thái.

## 11. Độ phức tạp của quy hoạch động

Với nhiều thuật toán quy hoạch động, có thể ước lượng thời gian bằng:

\[
\text{Thời gian}
=
\text{số trạng thái}
\times
\text{chi phí xử lý mỗi trạng thái}.
\]

Nếu mỗi trạng thái có số chuyển tiếp không đổi, chi phí xử lý là \(O(1)\), nên thời gian thường tỉ lệ với số trạng thái. Nếu một trạng thái xét \(n\) lựa chọn, phải nhân thêm \(n\) hoặc đếm tổng số chuyển tiếp thực tế.

Với bài toán chọn công việc:

- Có \(n+1\) trạng thái \(OPT(0),\ldots,OPT(n)\).
- Mỗi trạng thái xét hai phương án, nên phần điền bảng là \(O(n)\).
- Tìm \(p(j)\) bằng tìm kiếm nhị phân cho mỗi công việc cần \(O(n\log n)\) tổng thời gian.
- Sắp xếp công việc cũng cần \(O(n\log n)\).
- Bảng \(OPT\), mảng \(p\) và dữ liệu công việc cần \(O(n)\) bộ nhớ phụ.

Vì thế tổng thời gian là \(O(n\log n)\), bộ nhớ phụ là \(O(n)\). Nếu các công việc đã được sắp xếp và các chỉ số tiền nhiệm được tính bằng một phương pháp tuyến tính phù hợp, phần chuẩn bị có thể được tối ưu, nhưng phải chứng minh thứ tự quét tính ra đúng \(p(j)\).

Khi phân tích một bài toán quy hoạch động khác, không nên mặc định rằng nó chạy tuyến tính hoặc đa thức. Hãy xác định số chiều của trạng thái, miền giá trị mỗi chiều và số chuyển tiếp. Ví dụ, bảng \(DP[i,w]\) có \(O(nW)\) trạng thái nếu \(i\) chạy từ 0 đến \(n\) và \(w\) từ 0 đến \(W\). Nếu \(W\) là giá trị số học lớn được mã hóa bằng ít bit, thời gian \(O(nW)\) có thể là giả đa thức theo độ dài biểu diễn đầu vào.

## 12. Tối ưu bộ nhớ và khôi phục lời giải

Một bảng quy hoạch động có thể lưu toàn bộ trạng thái để phục vụ truy vết, nhưng đôi khi mỗi hàng chỉ phụ thuộc vào một hoặc vài hàng trước đó. Khi đó có thể giảm bộ nhớ bằng cách chỉ giữ những hàng cần thiết.

Ví dụ với bài toán LCS, nếu chỉ cần độ dài, ta có thể giữ hàng hiện tại và hàng trước, giảm bộ nhớ từ \(O(nm)\) xuống \(O(\min(n,m))\) sau khi chọn chiều ngắn hơn làm chiều lưu. Nhưng nếu cần khôi phục chính dãy con, không thể chỉ giữ hai hàng rồi mong truy vết ngược toàn bộ bảng. Cần lưu quyết định, lưu thêm cấu trúc phù hợp hoặc dùng thuật toán khôi phục có chiến lược chia để trị.

Tương tự, trong bài toán ba lô 0/1, có thể nén chiều \(i\) và chỉ giữ một mảng theo sức chứa. Tuy nhiên phải cập nhật \(w\) theo thứ tự giảm dần; nếu duyệt tăng dần, một món đồ có thể bị dùng nhiều lần trong cùng một lượt, làm thay đổi bài toán từ 0/1 sang dạng không giới hạn. Đây là ví dụ cho thấy tối ưu bộ nhớ có thể làm thay đổi ý nghĩa chuyển tiếp nếu thứ tự cập nhật không được chứng minh cẩn thận.

Trước khi nén bộ nhớ, hãy kiểm tra:

- Trạng thái nào còn được dùng ở các bước tiếp theo?
- Có phụ thuộc vào giá trị cũ của cùng ô trong lượt cập nhật không?
- Thứ tự cập nhật có giữ nguyên quan hệ truy hồi không?
- Có cần khôi phục nghiệm, hay chỉ cần giá trị tối ưu?

## 13. Cấu trúc con tối ưu trong các dạng bài toán khác

Một số dạng bài toán thường có thể xây dựng quy hoạch động:

- **Đường đi ngắn nhất trong DAG:** đường đi ngắn nhất đến một đỉnh \(v\) có thể được xem xét theo cạnh cuối \((u,v)\). Giá trị tối ưu tại \(v\) được tính từ các giá trị tối ưu ở những đỉnh tiền nhiệm. Thứ tự tô-pô bảo đảm các trạng thái trước đã được tính.
- **Ba lô 0/1:** với trạng thái gồm số món đã xét và sức chứa, lời giải tối ưu hoặc không chọn món hiện tại, hoặc chọn nó rồi giải bài toán con với sức chứa giảm.
- **Dãy con chung dài nhất:** trạng thái là hai tiền tố; công thức dựa vào việc hai ký tự cuối bằng nhau hay khác nhau.
- **Chia đoạn hoặc phân hoạch:** trạng thái thường biểu diễn một tiền tố hoặc một khoảng; công thức xét vị trí cắt cuối cùng rồi kết hợp các đoạn con.

Mỗi dạng có công thức và cách chứng minh riêng. Không nên áp dụng một mẫu truy hồi chỉ vì bài toán trông giống một ví dụ đã biết. Hãy quay lại đặc tả và chứng minh rằng quyết định đang xét tạo ra đúng các bài toán con.

## 14. Tự kiểm tra

**Câu 1.** Cấu trúc con tối ưu có nghĩa là gì?

**Đáp án:** Lời giải tối ưu của bài toán có thể được phân rã thành các lời giải tối ưu của những bài toán con phù hợp. Nếu một phần lời giải không tối ưu cho bài toán con tương ứng và có thể thay thế hợp lệ bằng phần tốt hơn, lời giải toàn cục sẽ không còn tối ưu.

**Câu 2.** Cấu trúc con tối ưu và bài toán con chồng lặp khác nhau thế nào?

**Đáp án:** Cấu trúc con tối ưu là tính chất về cách lời giải tối ưu được tạo thành. Bài toán con chồng lặp là hiện tượng cùng một bài toán con xuất hiện nhiều lần. Quy hoạch động tận dụng việc lưu kết quả khi các bài toán con chồng lặp.

**Câu 3.** Trong bài toán chọn công việc, vì sao trạng thái \(OPT(j)\) có thể chỉ dùng một chỉ số?

**Đáp án:** Vì các công việc được sắp theo thời điểm kết thúc và \(p(j)\) xác định tiền tố tương thích với công việc \(j\). Chỉ số \(j\) xác định tập công việc đang xét; quan hệ tương thích được biểu diễn qua \(p(j)\).

**Câu 4.** Vì sao công thức chọn công việc có hai nhánh?

**Đáp án:** Mọi lịch trong tiền tố từ 1 đến \(j\) hoặc có công việc \(j\), hoặc không có. Hai trường hợp bao phủ toàn bộ khả năng và dẫn đến hai giá trị \(OPT(j-1)\) và \(v_j+OPT(p(j))\).

**Câu 5.** Bước thay thế trong chứng minh cấu trúc con tối ưu dùng để làm gì?

**Đáp án:** Nó chứng minh phần lời giải tương ứng với bài toán con phải tối ưu. Nếu có phần thay thế tốt hơn và vẫn hợp lệ, ta tạo được lời giải toàn cục tốt hơn, mâu thuẫn với tính tối ưu ban đầu.

**Câu 6.** Vì sao phải chứng minh thứ tự tính trạng thái?

**Đáp án:** Công thức chỉ dùng được khi các trạng thái phụ thuộc đã có kết quả đúng. Thứ tự tính hợp lệ bảo đảm chương trình không đọc giá trị chưa được tính.

**Câu 7.** Một bài toán có cấu trúc con tối ưu có nhất thiết có thuật toán tham lam đúng không?

**Đáp án:** Không. Tham lam cần thêm tính chất lựa chọn tham lam, tức có thể cố định một lựa chọn cục bộ mà vẫn còn ít nhất một lời giải tối ưu. Quy hoạch động thường xét nhiều lựa chọn rồi so sánh.

**Câu 8.** Vì sao quy hoạch động có thể vẫn chậm dù công thức đúng?

**Đáp án:** Vì số trạng thái có thể quá lớn hoặc mỗi trạng thái có quá nhiều chuyển tiếp. Cấu trúc con tối ưu bảo đảm tính đúng của phân rã, không tự bảo đảm số trạng thái hay thời gian là đa thức.

## Kết luận

Quan hệ tối ưu con là nền tảng để xây dựng quy hoạch động: sau khi cố định một quyết định, phần còn lại của lời giải tối ưu phải là lời giải tối ưu cho trạng thái con tương ứng. Để biến tính chất đó thành thuật toán, cần định nghĩa trạng thái đủ thông tin, liệt kê đầy đủ các lựa chọn, viết công thức chuyển, xác định trường hợp cơ sở và chứng minh bằng cách phân loại lời giải tối ưu cùng lập luận thay thế. Cuối cùng, thứ tự tính phải tôn trọng các phụ thuộc; số trạng thái và số chuyển tiếp quyết định chi phí thời gian, bộ nhớ. Chỉ khi cả mô hình lẫn chứng minh đều khớp với đặc tả, bảng quy hoạch động mới đáng tin cậy.
