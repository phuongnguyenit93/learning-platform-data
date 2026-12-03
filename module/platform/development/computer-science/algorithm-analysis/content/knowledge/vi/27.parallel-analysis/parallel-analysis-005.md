# Nguyên lý Brent và điều kiện của mô hình lập lịch

Khi một thuật toán có thể chia thành nhiều công việc độc lập, tăng số bộ xử lý có thể làm giảm thời gian chạy. Tuy nhiên, không phải mọi phần việc đều có thể thực hiện đồng thời: một số thao tác phải chờ kết quả của thao tác trước. Nguyên lý Brent mô tả mối quan hệ giữa tổng công việc, đường phụ thuộc dài nhất và số bộ xử lý cần dùng.

Nguyên lý này thường được phát biểu bằng hai đại lượng: **work** là tổng công việc của toàn bộ phép tính và **span** là độ dài đường phụ thuộc dài nhất. Nếu phép tính có work \(W\), span \(S\), và được lập lịch trên \(P\) bộ xử lý giống nhau theo mô hình lý tưởng, thời gian có thể được chặn bởi:

\[
T_P\le \frac{W}{P}+S.
\]

Đây là một cận lập lịch, không phải lời hứa rằng cứ thêm bộ xử lý là thời gian sẽ giảm theo đúng tỷ lệ. Cận chỉ có ý nghĩa khi các giả định về đồ thị phụ thuộc, chi phí thao tác, bộ xử lý và bộ lập lịch được nêu rõ. Trong hệ thống thực, giao tiếp, đồng bộ, tranh chấp bộ nhớ và chi phí tạo tác vụ có thể làm thời gian lớn hơn.

Sau bài học, người học có thể:

- Biểu diễn phép tính song song bằng đồ thị có hướng không chu trình (DAG).
- Phân biệt work, span, độ song song trung bình và thời gian trên \(P\) bộ xử lý.
- Phát biểu và giải thích cận Brent \(T_P\le W/P+S\).
- Chứng minh các cận dưới \(T_P\ge W/P\) và \(T_P\ge S\).
- Xác định điều kiện để một bộ lập lịch tham lam có thể đạt cận work-span.
- Phân biệt lịch hợp lệ, lịch tham lam và lịch cố ý để bộ xử lý rỗi.
- Nhận biết chi phí lập lịch, giao tiếp, đồng bộ và bộ nhớ không được mô hình lý tưởng tự động tính vào.
- Dùng work-span để chọn số bộ xử lý và kích thước tác vụ hợp lý.

## 1. Mô hình phép tính song song

Một thuật toán song song gồm các thao tác và quan hệ phụ thuộc giữa chúng. Ta biểu diễn nó bằng đồ thị có hướng không chu trình (directed acyclic graph, DAG):

- Mỗi đỉnh là một thao tác hoặc tác vụ.
- Cạnh \(u\to v\) có nghĩa là \(v\) chỉ được bắt đầu sau khi \(u\) hoàn tất.
- Hai đỉnh không có quan hệ phụ thuộc có thể được thực hiện đồng thời nếu có đủ bộ xử lý.
- Đồ thị không có chu trình vì một thao tác không thể phụ thuộc vòng trở lại chính nó trong một phép tính hữu hạn.

Ví dụ, để tính \(a+b+c+d\), ta có thể thực hiện:

    x = a + b
    y = c + d
    result = x + y

Hai phép cộng đầu độc lập. Phép cộng cuối phải chờ cả hai kết quả. DAG có ba đỉnh, hai đỉnh đầu cùng dẫn đến đỉnh cuối.

Nếu thực hiện tuần tự theo thứ tự \(((a+b)+c)+d\), có ba phép cộng trên một đường phụ thuộc. Nếu dùng cây cân bằng, vẫn có ba phép cộng nhưng đường phụ thuộc chỉ gồm hai mức. Work không đổi, span giảm.

## 2. Work: tổng công việc

Work \(W\), đôi khi ký hiệu \(T_1\), là tổng thời gian của tất cả thao tác nếu thực hiện trên một bộ xử lý theo mô hình đã chọn:

\[
W=T_1=\sum_{v\in V}w(v),
\]

trong đó \(w(v)\) là chi phí của thao tác tại đỉnh \(v\). Với mô hình mỗi thao tác có chi phí đơn vị, \(W\) chính là số đỉnh của DAG.

Work cho biết lượng tính toán tổng thể. Nếu thuật toán tạo 1.000.000 phép cộng, dù chúng được chia thành nhiều nhánh song song, work vẫn là 1.000.000 đơn vị.

Work không cho biết các phép toán có thể chạy đồng thời đến mức nào. Một chuỗi gồm một triệu thao tác có work bằng một triệu nhưng gần như không có khả năng song song nếu mỗi thao tác phụ thuộc kết quả thao tác trước.

## 3. Span: đường phụ thuộc dài nhất

Span \(S\), đôi khi ký hiệu \(T_\infty\), là tổng chi phí trên đường đi có trọng số lớn nhất trong DAG:

\[
S=T_\infty=
\max_{\pi\text{ là đường đi trong DAG}}
\sum_{v\in\pi}w(v).
\]

Với các thao tác đơn vị, span bằng số đỉnh trên đường phụ thuộc dài nhất. Đây là thời gian tối thiểu nếu có vô hạn bộ xử lý nhưng vẫn phải tôn trọng mọi quan hệ phụ thuộc.

Span phản ánh phần tuần tự không thể loại bỏ bằng cách thêm bộ xử lý. Nếu một phép tính có đường phụ thuộc dài 100 bước, không bộ xử lý nào có thể hoàn tất nó trong dưới 100 đơn vị thời gian theo mô hình đơn vị.

Work và span đo hai khía cạnh khác nhau:

- Work đo tổng lượng công việc.
- Span đo độ dài chuỗi phụ thuộc bắt buộc.

Một thuật toán tốt cho song song thường tìm cách giữ work thấp và giảm span mà không làm tăng quá nhiều chi phí phụ.

## 4. Các cận dưới của thời gian thực thi

Trên \(P\) bộ xử lý giống nhau, mỗi bộ xử lý thực hiện tối đa một đơn vị công việc trong một đơn vị thời gian. Vì tổng công việc là \(W\), thời gian không thể nhỏ hơn:

\[
T_P\ge\frac{W}{P}.
\]

Mặt khác, các thao tác trên đường phụ thuộc dài nhất phải thực hiện theo thứ tự. Do đó:

\[
T_P\ge S.
\]

Kết hợp:

\[
\boxed{T_P\ge\max\left(\frac{W}{P},S\right).}
\]

Đây là cận dưới cơ bản. Nó cho biết thời gian thực tế bị giới hạn bởi hai yếu tố: năng lực xử lý tổng cộng và đường tuần tự dài nhất.

Nếu \(W/P\) lớn hơn \(S\), hệ thống có thể bị giới hạn bởi tổng công việc. Nếu \(S\) lớn hơn \(W/P\), thêm bộ xử lý khó cải thiện vì phần phụ thuộc đã chi phối.

## 5. Phát biểu nguyên lý Brent

Trong mô hình work-span chuẩn, với DAG hữu hạn gồm các thao tác có chi phí đơn vị và \(P\) bộ xử lý giống nhau, có thể lập lịch các thao tác sao cho:

\[
\boxed{T_P\le\frac{W}{P}+S.}
\]

Nếu cần số bước nguyên, cận có thể được viết với phép làm tròn thích hợp. Ý nghĩa của biểu thức:

- \(\frac{W}{P}\) là phần thời gian cần để phân chia tổng công việc cho \(P\) bộ xử lý.
- \(S\) là phần thời gian dự phòng cho các phụ thuộc tuần tự.

Một cách hiểu trực quan là lịch lập theo các mức phụ thuộc. Các thao tác ở cùng một mức có thể chạy đồng thời. Nếu mức \(i\) có \(w_i\) thao tác đơn vị, có thể chạy mức đó trong \(\lceil w_i/P\rceil\) đợt. Gọi số mức là \(S\) trong mô hình đơn vị và \(\sum_i w_i=W\), tổng thời gian của lịch theo mức bị chặn bởi:

\[
\sum_i\left\lceil\frac{w_i}{P}\right\rceil
\le\frac{W}{P}+S.
\]

Đây là một cách xây dựng lịch hợp lệ để thấy nguồn gốc của cận. Bộ lập lịch tham lam lý tưởng trong mô hình chuẩn cũng có thể đạt bảo đảm work-span này. Với thao tác có thời lượng khác nhau, cần mô hình hóa trọng số và dùng dạng định lý phù hợp thay vì áp dụng máy móc phép đếm mức đơn vị.

## 6. Điều kiện của mô hình lập lịch

Cận Brent có ý nghĩa khi các điều kiện mô hình được xác định. Một phiên bản cơ bản thường giả định:

1. **DAG hữu hạn:** phép tính có tập thao tác hữu hạn và không có chu trình phụ thuộc.
2. **Phụ thuộc đầy đủ:** cạnh trong DAG mô tả mọi quan hệ bắt buộc giữa các thao tác.
3. **Bộ xử lý đồng nhất:** \(P\) bộ xử lý có năng lực như nhau.
4. **Chi phí thao tác đã biết:** thường giả sử mỗi thao tác có chi phí đơn vị; nếu chi phí khác nhau, phải đưa trọng số vào mô hình.
5. **Không có giới hạn tài nguyên ẩn:** ngoài số bộ xử lý và phụ thuộc DAG, thao tác sẵn sàng có thể chạy.
6. **Lập lịch tham lam:** khi còn tác vụ sẵn sàng và bộ xử lý rỗi, bộ lập lịch không cố ý để bộ xử lý đó rỗi.
7. **Chi phí điều phối được bỏ qua hoặc tính riêng:** tạo tác vụ, lấy tác vụ khỏi hàng đợi, đồng bộ và chuyển dữ liệu không tự biến mất.

Mô hình lý tưởng thường bỏ qua tranh chấp cache, băng thông bộ nhớ, khóa, giới hạn số luồng, chi phí truyền dữ liệu và lỗi phần cứng. Nếu các yếu tố này quan trọng, cần đưa chúng vào chi phí tác vụ/cạnh hoặc dùng mô hình hiệu năng giàu hơn.

## 7. Lập lịch tham lam và bộ xử lý rỗi

Một bộ lập lịch tham lam (greedy scheduler) cố gắng sử dụng bộ xử lý khi có công việc sẵn sàng:

- Tác vụ chỉ sẵn sàng khi mọi tiền nhiệm đã hoàn tất.
- Nếu còn tác vụ sẵn sàng và còn bộ xử lý rỗi, bộ lập lịch giao tác vụ cho bộ xử lý đó.
- Khi không có tác vụ sẵn sàng, bộ xử lý có thể phải chờ.

Lập lịch tham lam không có nghĩa chọn tác vụ có giá trị nhỏ nhất hay lớn nhất. Nó chỉ nói rằng bộ lập lịch không bỏ trống năng lực xử lý khi có tác vụ đủ điều kiện.

Một lịch không tham lam có thể vi phạm trực giác của cận. Ví dụ, nếu chỉ có một tác vụ sẵn sàng nhưng bộ lập lịch cố ý để tất cả bộ xử lý rỗi trong 100 bước, thời gian chạy tăng thêm 100 dù work và span của DAG không thay đổi. Khoảng chờ do chính sách lập lịch gây ra không nằm trong mô hình lý tưởng.

## 8. Work-span và độ song song trung bình

Độ song song trung bình (parallelism) được định nghĩa:

\[
\mathcal{P}=\frac{W}{S}.
\]

Đây là tỷ lệ giữa tổng công việc và đường phụ thuộc dài nhất. Nó biểu thị số bộ xử lý trung bình mà phép tính có thể tận dụng trong giới hạn lý tưởng.

- Nếu \(P\ll\mathcal{P}\), tổng công việc thường là yếu tố chi phối.
- Nếu \(P\gg\mathcal{P}\), span trở thành giới hạn chính.
- Nếu \(P\approx\mathcal{P}\), cả work và span đều ảnh hưởng đáng kể.

Từ cận dưới và cận Brent:

\[
\max(W/P,S)\le T_P\le W/P+S.
\]

Nếu \(P\le W/S\), ta có \(S\le W/P\), nên:

\[
T_P\le 2W/P.
\]

Vì vậy, trong vùng số bộ xử lý không vượt quá độ song song trung bình, thời gian có cận cùng bậc với \(W/P\). Khi \(P\) lớn hơn nhiều so với \(W/S\), tăng thêm bộ xử lý không tạo được mức tăng tốc tương ứng.

## 9. Speedup và hiệu suất

Speedup trên \(P\) bộ xử lý:

\[
S_P=\frac{T_1}{T_P}=\frac{W}{T_P}.
\]

Hiệu suất:

\[
E_P=\frac{S_P}{P}=\frac{W}{P T_P}.
\]

Speedup lý tưởng là \(P\), tương ứng hiệu suất 1. Nhưng cận span cho biết:

\[
S_P\le\frac{W}{S}=\mathcal{P}.
\]

Do đó:

\[
S_P\le\min(P,\mathcal{P}).
\]

Nếu số bộ xử lý vượt độ song song trung bình, speedup không thể tăng tuyến tính theo \(P\). Trong hệ thống thật, hiệu suất còn giảm bởi điều phối, giao tiếp, đồng bộ và tranh chấp tài nguyên.

## 10. Ví dụ: phép giảm cây trên 1.024 phần tử

Giả sử cần tính tổng 1.024 phần tử bằng cây nhị phân cân bằng. Ở mỗi mức, các cặp phần tử được cộng độc lập:

| Mức | Số phép cộng |
|---:|---:|
| 1 | 512 |
| 2 | 256 |
| 3 | 128 |
| 4 | 64 |
| 5 | 32 |
| 6 | 16 |
| 7 | 8 |
| 8 | 4 |
| 9 | 2 |
| 10 | 1 |

Tổng work:

\[
W=512+256+\cdots+1=1023.
\]

Có 10 mức phụ thuộc, nên:

\[
S=10.
\]

Độ song song trung bình:

\[
\mathcal{P}=\frac{1023}{10}=102{,}3.
\]

Với \(P=8\), cận dưới:

\[
T_8\ge\max(1023/8,10)=127{,}875.
\]

Cận Brent:

\[
T_8\le127{,}875+10=137{,}875.
\]

Nếu lập lịch theo từng mức và đợi toàn bộ mức hoàn tất mới chuyển mức, số đợt là:

\[
64+32+16+8+4+2+1+1+1+1=130.
\]

Lịch theo mức này hợp lệ và nằm trong cận trên. Bộ lập lịch linh hoạt hơn có thể bắt đầu một số phép toán ở mức sau sớm hơn khi các đầu vào của chúng đã sẵn sàng.

## 11. Ví dụ: chuỗi phụ thuộc giới hạn tốc độ

Xét một thuật toán thực hiện 1.000 thao tác, mỗi thao tác phụ thuộc thao tác trước:

    x = initial
    for i = 1 to 1000:
        x = f(x)

DAG là một đường thẳng. Do đó:

\[
W=1000,\qquad S=1000,\qquad\mathcal{P}=1.
\]

Trên 1 bộ xử lý, thời gian là 1.000 đơn vị. Trên 64 bộ xử lý, cận dưới vẫn là:

\[
T_{64}\ge\max(1000/64,1000)=1000.
\]

Không thể tăng tốc bằng cách chỉ thêm bộ xử lý vì mỗi bước cần kết quả của bước trước. Muốn song song hóa, phải thay đổi thuật toán hoặc tìm cách tính trước/biến đổi biểu thức để giảm phụ thuộc.

## 12. Work có thể tăng khi giảm span

Một thuật toán song song không nhất thiết giữ nguyên work so với thuật toán tuần tự. Nó có thể:

- Tạo thêm tác vụ và phép kết hợp.
- Sao chép dữ liệu để giảm tranh chấp.
- Tính trước nhiều trường hợp.
- Dùng cấu trúc dữ liệu hỗ trợ truy cập đồng thời.

Nếu work tăng từ \(W\) lên \(W'\), span giảm từ \(S\) xuống \(S'\), cần so sánh cả hai. Một thuật toán có span rất nhỏ nhưng work tăng quá lớn có thể chạy kém trên số bộ xử lý hữu hạn.

Mục tiêu thường là tối ưu thời gian:

\[
T_P\approx\frac{W'}{P}+S'
\]

trong khi kiểm soát chi phí bộ nhớ và giao tiếp. Không nên chỉ tối ưu span hoặc chỉ tối ưu work riêng lẻ.

## 13. Kích thước tác vụ và chi phí lập lịch

Mô hình lý tưởng coi mỗi thao tác được đưa vào lịch với chi phí không đáng kể. Trong runtime thực, tạo và điều phối một tác vụ có thể tốn nhiều thời gian hơn phần tính toán của tác vụ đó.

Nếu chia công việc thành quá nhiều tác vụ rất nhỏ:

- Hàng đợi tác vụ lớn.
- Bộ lập lịch phải thực hiện nhiều thao tác điều phối.
- Chi phí đồng bộ và truyền metadata tăng.
- Tính cục bộ có thể giảm do dữ liệu bị phân tán.

Nếu tác vụ quá lớn:

- Số tác vụ sẵn sàng có thể ít hơn \(P\).
- Một bộ xử lý bận lâu trong khi các bộ xử lý khác rỗi.
- Cân bằng tải kém khi thời gian từng tác vụ khác nhau.

Chọn độ hạt (granularity) là cân bằng giữa chi phí điều phối và khả năng tạo đủ song song. Một kỹ thuật phổ biến là chia đệ quy đến khi bài toán con đủ nhỏ rồi xử lý tuần tự bên trong.

## 14. Tác vụ có thời lượng khác nhau

Nếu thao tác \(v\) có thời lượng \(w(v)\) khác nhau, work và span phải tính theo trọng số:

\[
W=\sum_v w(v),
\qquad
S=\max_{\pi}\sum_{v\in\pi}w(v).
\]

Một thao tác dài có thể chiếm một bộ xử lý trong nhiều đơn vị thời gian. Nếu dùng bộ lập lịch không cho ngắt tác vụ, các tác vụ dài có thể làm mất cân bằng tải. Nếu cho phép preemption, cần tính chi phí chuyển ngữ cảnh và điều kiện có thể tạm dừng an toàn.

Đối với DAG trọng số, cận work/span vẫn là khung phân tích hữu ích, nhưng cách chứng minh và dạng bảo đảm cụ thể phụ thuộc mô hình lập lịch. Không nên áp dụng phép đếm số mức đơn vị cho các tác vụ dài mà không chuyển đổi hoặc chứng minh lại.

## 15. Phụ thuộc dữ liệu và phụ thuộc tài nguyên

DAG thường mô tả phụ thuộc dữ liệu: thao tác \(v\) cần kết quả của \(u\). Nhưng trong hệ thống thực, hai tác vụ không có cạnh phụ thuộc vẫn có thể không chạy hiệu quả đồng thời nếu chúng tranh chấp:

- Cùng một khóa hoặc vùng dữ liệu có thể ghi.
- Băng thông bộ nhớ hoặc cache dùng chung.
- Một thiết bị I/O chỉ xử lý được số yêu cầu giới hạn.
- GPU hoặc accelerator có giới hạn số khối đang hoạt động.
- Bộ nhớ không đủ cho working set của tất cả tác vụ.

Các giới hạn này là phụ thuộc tài nguyên. Nếu bỏ qua chúng, DAG có thể cho thấy nhiều song song hơn mức hệ thống thực hiện được.

Có thể mở rộng mô hình bằng cách thêm chi phí khóa, giao tiếp, truy cập bộ nhớ hoặc ràng buộc tài nguyên vào DAG hay mô hình hiệu năng. Khi đó work và span phải được tính lại theo chi phí đã mở rộng.

## 16. Giao tiếp và đồng bộ

Trong thuật toán song song, kết quả thường phải được chuyển giữa bộ xử lý hoặc luồng. Một mô hình đơn giản cho chi phí giao tiếp gồm:

\[
T_{\mathrm{comm}}=\alpha+\beta m,
\]

trong đó \(\alpha\) là độ trễ khởi tạo thông điệp, \(\beta\) là thời gian trên mỗi đơn vị dữ liệu và \(m\) là kích thước dữ liệu.

Đồng bộ cũng có chi phí. Một hàng rào (barrier) buộc các tác vụ chờ nhau có thể làm các bộ xử lý rỗi dù đã có một phần kết quả sẵn sàng.

Nếu mỗi vòng tính toán có một barrier và \(k\) vòng, chi phí đồng bộ có thể tích lũy theo số vòng. Khi các tác vụ rất nhỏ, chi phí này có thể chi phối thời gian tổng.

Nguyên lý Brent không tự động làm cho giao tiếp và đồng bộ miễn phí. Cần cộng hoặc mô hình hóa các chi phí này khi đánh giá hệ thống thực.

## 17. Bộ nhớ khi có nhiều tác vụ đồng thời

Work-span chủ yếu mô tả thời gian. Nó không tự đưa ra cận bộ nhớ cực đại.

Giả sử mỗi tác vụ đang hoạt động dùng \(m\) byte bộ nhớ riêng, và tối đa \(P\) tác vụ chạy đồng thời. Bộ nhớ riêng cho tác vụ có thể lên đến:

\[
M_{\mathrm{tasks}}=O(Pm).
\]

Ngoài ra còn có:

- Dữ liệu đầu vào và đầu ra dùng chung.
- Hàng đợi tác vụ chưa chạy.
- Stack hoặc trạng thái của mỗi tác vụ.
- Bộ đệm giao tiếp và bản sao dữ liệu.
- Metadata đồng bộ.

Một thuật toán có work/span tốt có thể không phù hợp nếu tạo quá nhiều tác vụ hoặc giữ quá nhiều dữ liệu đồng thời. Cần phân tích peak memory cùng thời gian.

## 18. Điều kiện để áp dụng Brent trong thực hành

Trước khi dùng cận \(W/P+S\), hãy kiểm tra:

- DAG đã mô tả đầy đủ các phụ thuộc dữ liệu chưa?
- Work và span đã tính đúng chi phí của các thao tác chưa?
- Các bộ xử lý có đồng nhất không?
- Có đủ bộ nhớ để chạy các tác vụ đồng thời không?
- Bộ lập lịch có giao tác vụ sẵn sàng cho bộ xử lý rỗi không?
- Tác vụ có thời lượng nhỏ và tương đối đồng nhất hay không?
- Chi phí tạo tác vụ, đồng bộ và giao tiếp đã được tính chưa?
- Có tranh chấp khóa, cache, băng thông hoặc thiết bị I/O không?
- Có phần tuần tự bắt buộc nằm ngoài DAG đã mô hình hóa không?

Nếu một điều kiện không đúng, cận lý tưởng vẫn có thể dùng làm mốc tham chiếu, nhưng không được xem là dự báo chính xác thời gian chạy.

## 19. Quy trình phân tích một thuật toán song song

1. **Vẽ DAG.** Mỗi đỉnh là thao tác; mỗi cạnh biểu diễn phụ thuộc bắt buộc.
2. **Gán chi phí.** Dùng chi phí đơn vị hoặc trọng số theo thời gian thực hiện.
3. **Tính work.** Cộng chi phí tất cả thao tác.
4. **Tính span.** Tìm đường phụ thuộc dài nhất.
5. **Tính parallelism.** Dùng \(W/S\) để ước lượng mức song song trung bình.
6. **Tính cận dưới.** Dùng \(\max(W/P,S)\).
7. **Tính cận Brent.** Dùng \(W/P+S\) trong mô hình thỏa điều kiện.
8. **Kiểm tra bộ lập lịch.** Xác định có tham lam, có để bộ xử lý rỗi khi còn tác vụ sẵn sàng hay không.
9. **Cộng chi phí thực tế.** Điều phối, giao tiếp, đồng bộ, bộ nhớ và tranh chấp tài nguyên.
10. **Chọn số bộ xử lý.** Tránh dùng nhiều bộ xử lý hơn mức parallelism có thể tận dụng.
11. **Đo thực nghiệm.** So sánh thời gian, speedup, efficiency, tải từng bộ xử lý và peak memory.
12. **Đối chiếu mô hình.** Nếu thời gian thực tế vượt xa cận dự kiến, tìm chi phí chưa được mô hình hóa hoặc DAG chưa đầy đủ.

## 20. Những lỗi thường gặp

**Nhầm work với span.** Work là tổng công việc; span là đường phụ thuộc dài nhất. Hai đại lượng có thể chênh lệch rất lớn.

**Dùng \(W/P\) làm thời gian chính xác.** Đây chỉ là cận dưới do năng lực xử lý tổng cộng; phụ thuộc có thể khiến thời gian lớn hơn.

**Quên cận span.** Dù có vô hạn bộ xử lý, thời gian vẫn không nhỏ hơn đường phụ thuộc dài nhất.

**Áp dụng cận Brent cho bộ lập lịch tùy ý.** Một bộ lập lịch cố ý để bộ xử lý rỗi khi còn tác vụ sẵn sàng có thể tạo thời gian lớn hơn cận lý tưởng.

**Giả sử DAG đã chứa mọi chi phí.** Nếu bỏ qua khóa, giao tiếp, I/O hoặc tranh chấp bộ nhớ, mô hình có thể đánh giá quá lạc quan.

**Đếm số luồng thay cho mức song song hữu ích.** Tạo nhiều luồng không làm tăng parallelism nếu DAG chỉ có một đường phụ thuộc.

**Bỏ qua độ hạt tác vụ.** Tác vụ quá nhỏ làm tăng overhead; tác vụ quá lớn làm giảm khả năng cân bằng tải.

**Suy ra bộ nhớ từ work hoặc span.** Work-span không tự mô tả peak memory, số tác vụ chờ hoặc lượng dữ liệu giữ đồng thời.

## 21. Bài tập tự kiểm tra

### Bài 1. Tính work và span

Một phép tính có 8 thao tác đơn vị. Bốn thao tác đầu độc lập, hai thao tác tiếp theo mỗi thao tác phụ thuộc một thao tác đầu, và hai thao tác cuối phải chờ cả hai thao tác giữa. Hãy xác định work, span và parallelism trung bình.

**Gợi ý:** Work là tổng số thao tác; span là số thao tác trên đường phụ thuộc dài nhất.

### Bài 2. Cận thời gian trên nhiều bộ xử lý

Một DAG có \(W=12.000\), \(S=80\). Tính cận dưới và cận Brent trên \(P=16\) bộ xử lý. Nếu tăng lên \(P=256\), thành phần nào trở thành giới hạn chính?

**Gợi ý:** Dùng \(\max(W/P,S)\) và \(W/P+S\); so sánh \(W/P\) với \(S\).

### Bài 3. Giới hạn song song

Một thuật toán có \(W=5.000\), \(S=500\). Tính parallelism trung bình. Vì sao dùng 64 bộ xử lý có thể hữu ích hơn nhiều so với dùng 2.048 bộ xử lý?

**Gợi ý:** Tính \(W/S\); khi \(P\) vượt xa giá trị này, span giới hạn speedup.

### Bài 4. Kiểm tra điều kiện mô hình

Một DAG có nhiều tác vụ độc lập nhưng tất cả đều ghi vào cùng một cấu trúc dữ liệu cần khóa toàn cục. Vì sao cận work-span lý tưởng có thể quá lạc quan? Có thể bổ sung chi phí nào vào mô hình?

**Gợi ý:** Xét thời gian chờ khóa, đồng bộ và tranh chấp tài nguyên.

### Bài 5. Độ hạt tác vụ

Một chương trình tạo một triệu tác vụ, mỗi tác vụ chỉ thực hiện hai phép cộng. Nêu lý do chi phí lập lịch có thể chi phối và một cách thay đổi độ hạt để giảm overhead.

**Gợi ý:** Gom nhiều phép cộng vào một tác vụ lớn hơn, nhưng vẫn giữ đủ tác vụ sẵn sàng để sử dụng các bộ xử lý.

## 22. Kết luận

Nguyên lý Brent liên hệ tổng công việc \(W\), đường phụ thuộc dài nhất \(S\) và số bộ xử lý \(P\) qua cận:

\[
T_P\le\frac{W}{P}+S.
\]

Cận dưới tương ứng là:

\[
T_P\ge\max\left(\frac{W}{P},S\right).
\]

Work cho biết cần làm bao nhiêu việc; span cho biết phần tuần tự không thể vượt qua; tỷ lệ \(W/S\) ước lượng mức song song trung bình. Cận lập lịch chỉ đáng tin khi DAG mô tả đầy đủ phụ thuộc, bộ xử lý và thao tác phù hợp mô hình, và bộ lập lịch không để tài nguyên rỗi khi còn tác vụ sẵn sàng. Khi áp dụng vào hệ thống thực, cần tính thêm điều phối, giao tiếp, đồng bộ, tranh chấp tài nguyên và bộ nhớ đồng thời.
