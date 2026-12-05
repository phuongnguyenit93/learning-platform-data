# Cây đệ quy không cân bằng và các đường đi có độ sâu khác nhau

Khi giải một hệ thức truy hồi bằng cây đệ quy, ta thường vẽ các lời gọi con thành những nhánh xuất phát từ một lời gọi gốc. Với cây cân bằng, các nhánh thường có kích thước và độ sâu gần nhau nên việc cộng chi phí theo từng mức khá trực quan. Nhưng nhiều thuật toán tạo ra cây không cân bằng: một nhánh có thể tiếp tục rất sâu trong khi nhánh khác dừng sớm; các bài toán con cũng có thể có kích thước khác nhau. Khi đó, không thể giả định mọi lá nằm ở cùng một mức hoặc nhân chi phí của một nhánh với số nhánh một cách máy móc.

Bài học này thuộc chương **Giải truy hồi** của module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. Module học cách phân tích tính đúng đắn, thời gian và bộ nhớ của thuật toán bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất. Việc đánh giá còn kết hợp cận dưới, độ khó bài toán, thuật toán song song, chi phí vào/ra và đo thực nghiệm. Bài học tập trung vào cách đọc cây đệ quy không cân bằng, xác định đường ngắn nhất và dài nhất, cộng chi phí ở các mức có độ sâu khác nhau, rồi phân biệt tổng thời gian tuần tự với đường găng trong tính toán song song.

## 1. Cây đệ quy biểu diễn điều gì?

Một hệ thức truy hồi mô tả chi phí của một bài toán thông qua chi phí của các bài toán con. Cây đệ quy biểu diễn quá trình khai triển đó:

- Gốc biểu diễn bài toán ban đầu có kích thước \(n\).
- Mỗi nút biểu diễn một lời gọi hoặc một bài toán con.
- Các nút con biểu diễn những bài toán được tạo ra từ nút cha.
- Mỗi nút có một chi phí cục bộ, tức công việc thực hiện tại nút đó ngoài các lời gọi con.
- Lá biểu diễn các bài toán dừng ở điều kiện cơ sở.

Nếu lời gọi kích thước \(n\) tạo ra các bài toán con kích thước \(n_1,\ldots,n_k\) và thực hiện chi phí cục bộ \(g(n)\), truy hồi thời gian tuần tự có dạng:

\[
T(n)=g(n)+\sum_{i=1}^{k}T(n_i).
\]

Trong cây, tổng thời gian chính là tổng chi phí cục bộ của tất cả nút, cộng chi phí tại các lá:

\[
T(n)=\sum_{v\in\mathcal{T}(n)}g(\operatorname{size}(v))
+\sum_{\ell\in\operatorname{Leaves}(\mathcal{T}(n))}T_{\mathrm{base}}(\ell).
\]

Ở đây \(\mathcal{T}(n)\) là cây lời gọi được tạo từ đầu vào kích thước \(n\). Nếu chi phí lá đã được tính trong \(g\), không cộng lần thứ hai.

Điểm quan trọng là **các nút không nhất thiết có cùng độ sâu**. Một nhánh có thể dừng sớm trong khi nhánh khác tiếp tục chia nhỏ. Ta cần cộng chi phí của mọi nút thực sự xuất hiện, thay vì giả định tất cả nhánh kéo dài đến cùng một mức.

## 2. Cây cân bằng và cây không cân bằng

Một cây đệ quy cân bằng thường có các bài toán con ở mỗi mức có kích thước gần nhau. Ví dụ:

\[
T(n)=2T(n/2)+\Theta(n).
\]

Mỗi nút không phải lá tạo hai bài toán con có kích thước xấp xỉ một nửa. Các đường từ gốc đến lá có độ dài gần bằng nhau, khoảng \(\log_2 n\).

Một cây không cân bằng có thể có:

- Các bài toán con với kích thước rất khác nhau.
- Các nhánh kết thúc ở những mức khác nhau.
- Một đường đi sâu hơn nhiều so với những đường còn lại.
- Chi phí cục bộ khác nhau theo kích thước từng nút.

Ví dụ:

\[
T(n)=T(n-1)+T(1)+\Theta(n).
\]

Một nhánh tiếp tục với kích thước \(n-1\), nhánh còn lại dừng ngay ở kích thước 1. Cây có dạng một nhánh dài kèm theo nhiều lá ngắn ở các mức khác nhau.

Không cân bằng không đồng nghĩa luôn có thời gian lớn hơn cây cân bằng. Kết quả còn phụ thuộc số nhánh, kích thước bài toán con, chi phí cục bộ và số mức mà các nhánh tiếp tục.

## 3. Độ sâu nhỏ nhất và lớn nhất

Trong cây có các lá ở nhiều mức, cần phân biệt:

- **Độ sâu nhỏ nhất của lá:** số cạnh ít nhất từ gốc đến một lá.
- **Độ sâu lớn nhất của lá:** số cạnh nhiều nhất từ gốc đến một lá, cũng là chiều cao của cây.
- **Độ sâu của một nút:** số cạnh từ gốc đến nút đó.

Nếu đếm số nút thay vì số cạnh, mọi độ sâu tăng thêm 1; khác biệt hằng số này không làm thay đổi lớp tiệm cận.

Độ sâu lớn nhất thường chi phối số khung ngăn xếp cực đại trong đệ quy tuần tự, nếu mỗi khung có kích thước hằng số. Độ sâu nhỏ nhất cho biết có nhánh kết thúc sớm đến mức nào. Cả hai không thay thế được việc đếm tổng số nút.

### 3.1. Độ sâu theo tỉ lệ giảm kích thước

Nếu một nhánh từ kích thước \(n\) chuyển sang kích thước gần \(an\), với hằng số \(0<a<1\), sau \(k\) bước kích thước xấp xỉ:

\[
na^k.
\]

Nhánh dừng khi kích thước không vượt quá hằng số \(c\):

\[
na^k\leq c.
\]

Suy ra:

\[
k\geq\frac{\log(n/c)}{\log(1/a)}
=\Theta(\log n).
\]

Hằng số \(a\) càng gần 1 thì đường đi có thể càng dài, dù vẫn thuộc \(\Theta(\log n)\) khi \(a\) là hằng số nhỏ hơn 1.

### 3.2. Độ sâu khi giảm một lượng cố định

Nếu nhánh tiếp tục với kích thước \(n-c\), trong đó \(c>0\) là hằng số, số bước đến kích thước cơ sở là:

\[
\frac{n}{c}+O(1)=\Theta(n).
\]

Vì vậy, trong một cây không cân bằng, một nhánh giảm theo tỉ lệ có thể có độ sâu logarit, trong khi một nhánh khác giảm theo lượng cố định có thể có độ sâu tuyến tính.

## 4. Ví dụ 1: cây dạng lược có một nhánh dài

Xét truy hồi:

\[
T(n)=T(n-1)+T(1)+\Theta(n),\qquad T(1)=\Theta(1).
\]

Mỗi lời gọi kích thước \(n>1\) tạo:

1. Một lời gọi con kích thước \(n-1\).
2. Một lời gọi con kích thước 1, dừng ngay.
3. Chi phí cục bộ \(\Theta(n)\).

Ta có thể hình dung cây:

~~~text
T(n)
├── T(1)          lá ở độ sâu 1
└── T(n - 1)
    ├── T(1)      lá ở độ sâu 2
    └── T(n - 2)
        ├── T(1)  lá ở độ sâu 3
        └── ...
            └── T(1)
~~~

Các lá không nằm cùng một mức. Một lá dừng sau một cạnh; nhánh lớn nhất tiếp tục đến kích thước 1 sau \(\Theta(n)\) bước.

### 4.1. Đếm số nút

Mỗi mức không phải lá tạo thêm hai lời gọi: một lời gọi cơ sở và một lời gọi tiếp tục. Có khoảng \(n\) mức tiếp tục, nên tổng số nút là \(\Theta(n)\).

Có thể lập truy hồi cho số lời gọi \(C(n)\):

\[
C(n)=C(n-1)+C(1)+1.
\]

Vì \(C(1)=1\), ta có:

\[
C(n)=C(n-1)+2=\Theta(n).
\]

### 4.2. Cộng chi phí theo đường dài

Chi phí cục bộ tại các nút trên nhánh dài lần lượt là:

\[
\Theta(n),\Theta(n-1),\ldots,\Theta(2).
\]

Các lá cơ sở có tổng chi phí \(\Theta(n)\), vì có \(\Theta(n)\) lá và mỗi lá tốn hằng số. Tổng thời gian:

\[
T(n)=\Theta\left(
n+(n-1)+\cdots+2+n
\right).
\]

Do:

\[
\sum_{i=1}^{n}i=\frac{n(n+1)}{2}=\Theta(n^2),
\]

nên:

\[
\boxed{T(n)=\Theta(n^2).}
\]

Độ sâu lớn nhất là \(\Theta(n)\), còn các lá phụ có độ sâu từ 1 đến \(\Theta(n)\). Ví dụ này cho thấy phải cộng chi phí của các nút trên nhánh dài và các nhánh ngắn, chứ không thể giả định toàn bộ cây có cùng độ sâu.

## 5. Ví dụ 2: chia thành hai phần không bằng nhau

Xét truy hồi:

\[
T(n)=T(\lfloor n/3\rfloor)
+T(n-\lfloor n/3\rfloor)+\Theta(n),
\]

với các bài toán kích thước nhỏ hơn một ngưỡng cố định là trường hợp cơ sở.

Để đơn giản, giả sử với \(n\) đủ lớn, mỗi nút chia thành hai phần có kích thước gần \(n/3\) và \(2n/3\). Các kích thước con cộng lại bằng kích thước cha.

### 5.1. Độ sâu của các đường đi

Đường ngắn hơn liên tục chọn nhánh nhỏ, kích thước giảm gần theo:

\[
n,\frac n3,\frac n9,\ldots
\]

Số bước đến kích thước hằng số là khoảng:

\[
\log_3 n=\Theta(\log n).
\]

Đường dài hơn liên tục chọn nhánh lớn:

\[
n,\frac{2n}{3},\left(\frac23\right)^2n,\ldots
\]

Số bước đến kích thước hằng số là khoảng:

\[
\log_{3/2}n=\Theta(\log n).
\]

Hai đường có độ sâu khác nhau về hệ số, nhưng cùng bậc \(\Theta(\log n)\). Các lá vẫn có thể xuất hiện ở nhiều mức khác nhau vì nhánh nhỏ đạt ngưỡng cơ sở sớm hơn nhánh lớn.

### 5.2. Chi phí tại một mức

Ở mỗi nút kích thước \(x\), hai bài toán con có kích thước cộng lại xấp xỉ \(x\). Vì vậy, trước khi các nhánh kết thúc, tổng kích thước các bài toán ở cùng một mức được bảo toàn gần bằng \(n\).

Chi phí cục bộ của một nút kích thước \(x\) là \(\Theta(x)\). Tổng chi phí của các nút ở một mức đầy đủ là:

\[
\sum_{\text{nút }v\text{ ở mức }d}\Theta(\operatorname{size}(v))
=\Theta(n).
\]

Ta có \(\Theta(\log n)\) mức mà mọi nhánh còn lớn hơn ngưỡng cơ sở. Vì vậy, chỉ riêng các mức này đã đóng góp:

\[
\Omega(n\log n).
\]

Mặt khác, tổng kích thước các nút đang hoạt động ở bất kỳ mức nào không vượt quá \(n\), do các bài toán con phân hoạch dữ liệu cha. Chi phí mỗi mức là \(O(n)\), và chiều cao cây là \(O(\log n)\). Do đó tổng chi phí không vượt quá \(O(n\log n)\).

Kết hợp hai phía:

\[
\boxed{T(n)=\Theta(n\log n).}
\]

Phân tích này dựa trên giả định công việc cục bộ tại mỗi nút là tuyến tính theo kích thước và hai bài toán con phân hoạch kích thước của cha. Nếu thuật toán sao chép dữ liệu, tạo phần giao nhau hoặc có chi phí cục bộ khác, phải điều chỉnh tổng kích thước theo đúng mô hình.

## 6. Ví dụ 3: cây có độ sâu tuyến tính và các lá ở nhiều mức

Một dạng tổng quát của cây lược có thể được mô tả bằng:

\[
T(n)=T(n-1)+T(1)+g(n).
\]

Khai triển:

\[
T(n)=T(1)+\sum_{i=2}^{n}\bigl(T(1)+g(i)\bigr).
\]

Nếu \(T(1)=\Theta(1)\), ta có:

\[
T(n)=\Theta\left(n+\sum_{i=2}^{n}g(i)\right).
\]

Kết quả phụ thuộc vào chi phí cục bộ \(g(i)\):

| Chi phí tại nút \(g(i)\) | Tổng thời gian |
|---|---:|
| \(\Theta(1)\) | \(\Theta(n)\) |
| \(\Theta(i)\) | \(\Theta(n^2)\) |
| \(\Theta(i\log i)\) | \(\Theta(n^2\log n)\) |
| \(\Theta(i^2)\) | \(\Theta(n^3)\) |

Số nhánh và chiều cao cây không đủ để xác định thời gian. Cần cộng chi phí cục bộ ở tất cả các nút.

## 7. Không được lấy độ sâu trung bình thay cho tổng chi phí

Một cây có thể có nhiều lá nông và một số lá rất sâu. Độ sâu trung bình của lá có thể nhỏ hơn nhiều so với độ sâu cực đại. Tuy nhiên:

- Thời gian tuần tự tính cả công việc của mọi nút, không chỉ đường trung bình.
- Bộ nhớ ngăn xếp tuần tự thường phụ thuộc độ sâu cực đại, không phụ thuộc độ sâu trung bình.
- Nếu đầu vào hoặc cách rẽ nhánh là ngẫu nhiên, độ sâu kỳ vọng cần được tính theo phân phối xác suất cụ thể.

Ví dụ cây lược ở phần trước có nhiều lá xuất hiện dọc theo một nhánh dài. Một số lá rất nông, nhưng thuật toán vẫn phải xử lý nhánh dài để hoàn thành toàn bộ công việc. Lấy độ sâu trung bình của lá rồi nhân với một chi phí đại diện có thể không cho đúng tổng thời gian.

## 8. Cộng chi phí theo mức khi các nhánh kết thúc khác thời điểm

Đặt \(W_d\) là tổng chi phí cục bộ của các nút ở độ sâu \(d\):

\[
W_d=\sum_{v:\operatorname{depth}(v)=d}g(\operatorname{size}(v)).
\]

Tổng chi phí của cây là:

\[
T(n)=\sum_{d=0}^{H}W_d+T_{\mathrm{leaves}},
\]

trong đó \(H\) là độ sâu lớn nhất và \(T_{\mathrm{leaves}}\) là chi phí của các lời gọi cơ sở nếu chưa tính vào \(W_d\).

Ở cây cân bằng, nhiều mức có cấu trúc gần giống nhau nên \(W_d\) thường có dạng dễ nhận diện. Ở cây không cân bằng:

- Một số nhánh đã trở thành lá, nên không còn đóng góp chi phí đệ quy ở các mức sau.
- Các nhánh chưa kết thúc vẫn tiếp tục tạo nút.
- Số nút ở một mức có thể giảm hoặc tăng theo cách không đều.
- Kích thước bài toán tại cùng một mức có thể rất khác nhau.

Không nên giả định \(W_d\) giống nhau ở mọi mức. Hãy viết biểu thức cho tổng kích thước hoặc tổng chi phí ở mức đó rồi chặn trên và dưới.

### 8.1. Cận trên theo chi phí lớn nhất mỗi mức

Nếu có tối đa \(N_d\) nút ở mức \(d\), và chi phí cục bộ mỗi nút không vượt quá \(G_d\), thì:

\[
W_d\leq N_dG_d.
\]

Đây là một cận trên có thể hữu ích, nhưng thường còn thô. Nếu biết tổng kích thước các bài toán con ở mức đó, có thể chặn trực tiếp tổng chi phí chặt hơn.

### 8.2. Cận dưới theo các mức còn đầy đủ

Nếu mọi đường đi còn hoạt động đến mức \(d_0\), và tổng chi phí tại mỗi mức từ 0 đến \(d_0\) ít nhất là \(L(n)\), thì:

\[
T(n)\geq(d_0+1)L(n).
\]

Đây là cách chứng minh cận dưới thường dùng cho cây không cân bằng: tìm một đoạn các mức mà mọi nhánh chưa dừng và mỗi mức phải thực hiện một lượng công việc đáng kể.

## 9. Độ sâu lớn nhất từ nhánh lớn nhất

Giả sử mọi nút kích thước \(x\) tạo các bài toán con có kích thước không vượt quá \(\rho x\), với hằng số \(0<\rho<1\). Sau \(d\) mức, kích thước trên bất kỳ đường đi nào không vượt quá:

\[
n\rho^d.
\]

Khi \(n\rho^d\leq c\), mọi đường đi đã đến ngưỡng cơ sở. Suy ra:

\[
d\geq\frac{\log(n/c)}{\log(1/\rho)}.
\]

Vì vậy chiều cao là \(O(\log n)\).

Ngược lại, nếu có một đường đi mà mỗi bước giữ lại ít nhất \(\sigma x\), với \(0<\sigma<1\), thì đường đó có thể kéo dài đến ít nhất \(\Omega(\log n)\) mức trước khi kích thước giảm xuống hằng số. Kết hợp hai lập luận có thể chứng minh chiều cao \(\Theta(\log n)\).

Nếu nhánh lớn nhất chỉ giảm một lượng hằng số, chẳng hạn \(x-1\), chiều cao có thể là \(\Theta(n)\). Do đó, để tìm chiều cao, hãy theo dõi nhánh giữ lại bài toán lớn nhất qua mỗi bước.

## 10. Số lá và số nút không quyết định riêng độ sâu

Với một cây nhị phân đầy đủ, mỗi nút trong có đúng hai con, số nút trong \(I\) và số lá \(L\) thỏa:

\[
L=I+1.
\]

Do đó tổng số nút là:

\[
N=I+L=2L-1.
\]

Quan hệ này cho biết số nút khi biết số lá, nhưng không xác định chiều cao. Cùng một số lá có thể được sắp xếp thành cây gần cân bằng hoặc cây rất lệch.

Ví dụ, cây nhị phân có \(L\) lá:

- Nếu gần cân bằng, chiều cao có thể là \(\Theta(\log L)\).
- Nếu có dạng lược, chiều cao có thể là \(\Theta(L)\).

Vì vậy, khi phân tích thời gian bằng tổng số nút và bộ nhớ stack bằng chiều cao, không được suy ra một đại lượng từ đại lượng kia nếu chưa có điều kiện về hình dạng cây.

## 11. Phân biệt tổng thời gian tuần tự và đường găng song song

Trong thực thi tuần tự, nếu mọi lời gọi con đều được thực hiện, thời gian là tổng công việc của tất cả các nhánh:

\[
T_{\mathrm{seq}}(n)=g(n)+\sum_iT_{\mathrm{seq}}(n_i).
\]

Trong tính toán song song, nếu các lời gọi con độc lập và được chạy đồng thời, đường găng có truy hồi dạng:

\[
S(n)=s(n)+\max_iS(n_i),
\]

trong đó \(s(n)\) là phần công việc bắt buộc tuần tự tại nút hiện tại. Span \(S(n)\) đo thời gian tối thiểu theo phụ thuộc trong mô hình song song lý tưởng.

Với \(p\) bộ xử lý, thời gian chạy có cận dưới:

\[
T_p(n)\geq
\max\left(\frac{W(n)}{p},S(n)\right),
\]

trong đó \(W(n)\) là tổng công việc.

Với cây không cân bằng, nhánh sâu nhất có thể trở thành đường găng và giới hạn mức tăng tốc. Dù các nhánh nông có thể hoàn tất sớm, bộ xử lý vẫn phải chờ nhánh dài nếu kết quả cuối cần tất cả nhánh.

Đệ quy nhiều nhánh không tự động có nghĩa là chạy song song. Nếu mã gọi con thứ nhất và đợi trả về rồi mới gọi con thứ hai, thời gian tuần tự vẫn cộng hai chi phí con. Chỉ khi hệ thống thực sự tạo các tác vụ đồng thời mới dùng mô hình span với phép cực đại.

## 12. Bộ nhớ ngăn xếp trong cây không cân bằng

Với lời gọi con được thực hiện tuần tự, khung của lời gọi cha còn tồn tại trong khi một nhánh con chạy. Sau khi nhánh đó trả về, khung con được giải phóng trước khi nhánh kế tiếp đi sâu.

Vì vậy, số khung ngăn xếp cực đại đi theo đường gốc đến lá sâu nhất:

\[
S_{\mathrm{stack}}(n)=\Theta(H(n))
\]

nếu mỗi khung có kích thước hằng số và \(H(n)\) là chiều cao cây.

Ví dụ:

- Cây chia \(n/3\) và \(2n/3\): chiều cao \(\Theta(\log n)\).
- Cây lược có nhánh \(n-1\): chiều cao \(\Theta(n)\).
- Cây duyệt dữ liệu dạng cây: chiều cao phụ thuộc hình dạng cây đầu vào.

Nếu các nhánh được chạy song song, nhiều nhánh có thể cùng giữ trạng thái hoạt động. Khi đó bộ nhớ còn phụ thuộc số tác vụ đồng thời và dữ liệu trung gian, không chỉ chiều cao.

## 13. Khi chi phí cục bộ không tỉ lệ với kích thước

Không phải truy hồi nào cũng có \(g(n)=\Theta(n)\). Có thể gặp:

\[
T(n)=T(n_1)+T(n_2)+\Theta(1),
\]

hoặc:

\[
T(n)=T(n_1)+T(n_2)+\Theta(n\log n).
\]

Trong trường hợp đầu, chi phí ở mỗi nút là hằng số; tổng thời gian gần với số nút của cây. Trong trường hợp sau, nút gốc có thể tốn nhiều hơn các nút con, và tổng chi phí cần được tính theo kích thước từng nút.

Một cây có chiều cao \(H\) và hệ số phân nhánh tối đa \(b\) có nhiều nhất:

\[
1+b+\cdots+b^H=O(b^H)
\]

nút. Đây chỉ là cận trên số nút. Nếu nhiều nhánh dừng sớm hoặc không tạo đủ \(b\) con, số nút thực tế có thể nhỏ hơn đáng kể.

Để giải truy hồi, hãy xác định rõ:

1. Chi phí cục bộ tại mỗi nút.
2. Số lượng và kích thước các nút con.
3. Số nút ở mỗi mức hoặc tổng số nút.
4. Độ sâu lớn nhất và vị trí các lá.
5. Chi phí cơ sở tại các lá.

## 14. Làm tròn kích thước bài toán con

Trong thuật toán thực tế, kích thước bài toán con thường là số nguyên. Công thức có thể chứa:

\[
\lfloor n/3\rfloor,\qquad
\lceil2n/3\rceil.
\]

Các phép làm tròn làm thay đổi kích thước một lượng nhỏ. Khi \(n\) đủ lớn, nếu các tỉ lệ vẫn bị chặn bởi những hằng số nhỏ hơn 1, bậc tăng trưởng của chiều cao thường không thay đổi.

Tuy nhiên, điều kiện cơ sở phải được chọn để mọi bài toán con thật sự nhỏ hơn bài toán cha. Ví dụ, nếu dùng phép làm tròn không phù hợp ở kích thước nhỏ, một nhánh có thể giữ nguyên kích thước và không kết thúc. Cần kiểm tra riêng các giá trị biên trước khi áp dụng lập luận tiệm cận.

## 15. Cây đệ quy có chia sẻ bài toán con

Một cây lời gọi giả định mỗi lần xuất hiện của bài toán con tạo ra một nút riêng. Nếu thuật toán dùng memoization, nhiều lời gọi có cùng trạng thái có thể dùng chung một kết quả đã tính. Khi đó cấu trúc tính toán thực tế gần với đồ thị có hướng không chu trình (DAG) hơn là cây đầy đủ.

Ví dụ Fibonacci ngây thơ tạo nhiều nút tương ứng với cùng một giá trị fib(k). Khi lưu kết quả, mỗi trạng thái chỉ cần tính mới một lần. Số lần truy cập trạng thái vẫn có thể nhiều, nhưng số phép tính mới giảm.

Khi phân tích thuật toán có memoization:

- Đếm số trạng thái khác nhau cần tính.
- Đếm số cạnh hoặc lần tra cứu giữa các trạng thái nếu chúng có chi phí đáng kể.
- Tính bộ nhớ lưu bảng kết quả.
- Phân tích độ sâu của đường gọi còn lại nếu vẫn dùng đệ quy.

Không được cộng lặp chi phí của một trạng thái đã tính và tái sử dụng như thể nó được giải lại từ đầu.

## 16. Chi phí vào/ra và phép đo thực nghiệm

Chi phí tại mỗi nút của cây đệ quy có thể bao gồm đọc dữ liệu, ghi kết quả, cấp phát bộ nhớ hoặc trao đổi dữ liệu. Nếu một nút xử lý \(x\) phần tử nhưng phải đọc theo từng khối kích thước \(B\), số lần I/O có thể phụ thuộc vào:

\[
\left\lceil\frac{x}{B}\right\rceil.
\]

Trong mô hình RAM, thao tác đọc một phần tử thường được xem là hằng số. Trong mô hình I/O, số khối đọc/ghi mới là đại lượng quan trọng. Một cây đệ quy không cân bằng có thể tạo nhiều bài toán con nhỏ gây truy cập dữ liệu rời rạc; tổng số phép toán CPU không phản ánh đầy đủ chi phí I/O.

Khi đo thực nghiệm, có thể ghi nhận:

- Số lời gọi ở từng kích thước.
- Số nút và số lá của cây lời gọi.
- Độ sâu nhỏ nhất và lớn nhất của lá.
- Tổng chi phí cục bộ theo từng mức.
- Đỉnh stack, heap và lượng dữ liệu đang sống.
- Số lần đọc/ghi khối nếu hệ thống cung cấp bộ đếm phù hợp.

Đo lường giúp kiểm tra giả định về phân hoạch và chi phí nút. Tuy nhiên, dữ liệu thực nghiệm trên một số đầu vào không thay thế chứng minh cận cho mọi đầu vào hợp lệ.

## 17. Quy trình giải một truy hồi bằng cây không cân bằng

Khi cây có các đường đi khác độ sâu, hãy làm theo trình tự:

1. **Viết truy hồi chính xác:** nêu kích thước từng bài toán con và chi phí cục bộ.
2. **Xác định trường hợp cơ sở:** bảo đảm mọi nhánh đều tiến đến điều kiện dừng.
3. **Vẽ vài mức đầu:** giữ riêng nhánh lớn, nhánh nhỏ và các nhánh kết thúc sớm.
4. **Tìm đường ngắn nhất và dài nhất:** theo dõi quy tắc giảm kích thước trên từng đường.
5. **Đếm số nút hoặc số lá:** nếu cần, dùng truy hồi số lời gọi hoặc quan hệ cây.
6. **Tính chi phí theo mức:** đặt \(W_d\) là tổng chi phí các nút ở độ sâu \(d\).
7. **Chứng minh cận trên:** chặn chi phí mỗi mức và chiều cao, hoặc chặn tổng chi phí trực tiếp.
8. **Chứng minh cận dưới:** tìm nhiều mức mà mọi nhánh còn hoạt động, hoặc một tập nút bắt buộc có tổng chi phí lớn.
9. **Cộng chi phí lá:** không bỏ các lời gọi cơ sở nếu chúng chưa được tính trong chi phí mức.
10. **Tách thời gian và bộ nhớ:** thời gian tuần tự cộng mọi nút; stack đi theo đường sâu nhất; song song cần thêm work và span.
11. **Kiểm tra giả định:** xác nhận kích thước con thật sự nhỏ hơn, các phần có phân hoạch hay chồng lấp, và chi phí cục bộ đúng với mô hình.

## 18. Những lỗi thường gặp

- **Giả định mọi lá ở cùng độ sâu:** cây không cân bằng có thể kết thúc ở nhiều mức.
- **Lấy độ sâu lớn nhất nhân với chi phí gốc:** chi phí tại các nút con có thể giảm theo kích thước; cần cộng đúng chi phí từng nút.
- **Chỉ phân tích nhánh dài nhất để suy ra tổng thời gian:** nhánh ngắn và các nhánh còn lại vẫn đóng góp công việc.
- **Chỉ đếm số lá:** số lá không xác định chiều cao nếu không biết hình dạng cây.
- **Dùng độ sâu trung bình để tính stack:** bộ nhớ ngăn xếp phụ thuộc độ sâu cực đại trong thực thi tuần tự.
- **Cộng độ sâu các nhánh tuần tự:** các nhánh con không nhất thiết cùng tồn tại trên stack; stack đi theo một đường sâu nhất.
- **Dùng phép cực đại cho thời gian tuần tự:** nếu mọi nhánh đều phải thực hiện, thời gian phải cộng chi phí của tất cả nhánh.
- **Dùng phép cộng cho span của các nhánh chạy song song:** nếu các nhánh độc lập chạy đồng thời, span thường theo nhánh dài nhất cộng phần tuần tự tại nút.
- **Bỏ qua chi phí cục bộ:** cùng một cây có thể có thời gian khác nhau khi \(g(n)\) thay đổi.
- **Quên làm tròn và điều kiện cơ sở:** một bài toán con có thể không giảm ở kích thước nhỏ nếu công thức không được kiểm tra.
- **Không xét bài toán con trùng lặp:** memoization có thể biến cây tính toán thành DAG và giảm số lần giải mới.

## 19. Tự kiểm tra

**Câu 1.** Cây đệ quy không cân bằng có đặc điểm gì?

**Đáp án:** Các bài toán con có thể khác kích thước, các nhánh có thể dừng ở những mức khác nhau và độ sâu các đường từ gốc đến lá không nhất thiết bằng nhau.

**Câu 2.** Trong truy hồi \(T(n)=T(n-1)+T(1)+\Theta(n)\), độ sâu lớn nhất là bao nhiêu?

**Đáp án:** \(\Theta(n)\), vì nhánh kích thước \(n-1\) tiếp tục giảm từng đơn vị cho đến trường hợp cơ sở.

**Câu 3.** Với truy hồi dạng \(T(n)=T(n/3)+T(2n/3)+\Theta(n)\), đường đi theo nhánh nhỏ và nhánh lớn có độ sâu thuộc bậc nào?

**Đáp án:** Cả hai đều có độ sâu \(\Theta(\log n)\), nhưng hằng số khác nhau vì tỉ lệ giảm của hai nhánh khác nhau.

**Câu 4.** Vì sao không thể chỉ lấy nhánh sâu nhất để tính tổng thời gian tuần tự?

**Đáp án:** Vì mọi nhánh được thực hiện đều đóng góp công việc. Nhánh sâu nhất giúp xác định độ sâu hoặc stack, còn thời gian tuần tự phải cộng chi phí của tất cả nút.

**Câu 5.** Nếu chi phí cục bộ ở nút kích thước \(i\) là \(\Theta(i)\) và các kích thước trên nhánh lược lần lượt là \(n,n-1,\ldots,1\), tổng chi phí trên nhánh là bao nhiêu?

**Đáp án:** \(\Theta(n+(n-1)+\cdots+1)=\Theta(n^2)\).

**Câu 6.** Trong thực thi tuần tự, bộ nhớ stack của cây lời gọi phụ thuộc đại lượng nào?

**Đáp án:** Độ sâu lớn nhất của một đường gọi, nếu mỗi khung có kích thước hằng số. Nếu khung có kích thước thay đổi, phải cộng kích thước các khung trên đường đang hoạt động.

**Câu 7.** Khi hai nhánh đệ quy chạy song song, cận dưới thời gian trên \(p\) bộ xử lý thường dùng những đại lượng nào?

**Đáp án:** Tổng công việc \(W(n)\) và span \(S(n)\): \(T_p(n)\geq\max(W(n)/p,S(n))\).

**Câu 8.** Memoization có thể thay đổi cây đệ quy như thế nào?

**Đáp án:** Những trạng thái trùng lặp có thể dùng chung kết quả đã lưu, nên cấu trúc tính toán gần với DAG và mỗi trạng thái chỉ cần tính mới một lần; phải tính thêm chi phí tra cứu và bộ nhớ bảng.

## Kết luận

Cây đệ quy không cân bằng có thể chứa các đường đi với độ sâu khác nhau, vì kích thước các bài toán con và tốc độ giảm trên mỗi nhánh không giống nhau. Để giải truy hồi, cần tìm độ sâu nhỏ nhất và lớn nhất, đếm số nút, rồi cộng chi phí cục bộ của mọi nút theo từng mức. Nhánh sâu nhất thường quyết định stack của đệ quy tuần tự, nhưng không tự quyết định tổng thời gian; tổng thời gian phải tính mọi nhánh được thực hiện. Khi chuyển sang thực thi song song, cần phân biệt tổng công việc với span và tính thêm chi phí lập lịch, giao tiếp cùng bộ nhớ của các tác vụ đang sống. Cách phân tích theo nút, mức và đường đi giúp xử lý chính xác các truy hồi lệch, các nhánh dừng sớm và các thuật toán có phân hoạch không đều.
