# So sánh suffix array, suffix automaton và hashing theo thao tác

Suffix array, suffix automaton và rolling hash đều xuất hiện trong bài toán chuỗi, nhưng chúng lưu những loại thông tin khác nhau. Suffix array giữ thứ tự các hậu tố; suffix automaton gom các đoạn con theo tập vị trí kết thúc; rolling hash cho một dấu vân tay ngắn của từng đoạn.

Vì vậy không chọn cấu trúc chỉ từ câu “bài có nhiều truy vấn chuỗi”. Cần viết rõ truy vấn hỏi tồn tại, số lần, bằng nhau, thứ tự từ điển hay cập nhật, rồi tính cả phần thông tin bổ sung cần xây.

Bài học dùng mô hình chuỗi nguồn cố định để so từng thao tác, sau đó xét trường hợp nối thêm kí tự và các tình huống ràng buộc cụ thể. Mục tiêu là chọn một lời giải đúng và đủ nhanh, đồng thời diễn đạt chính xác mức bảo đảm khi dùng hashing.

## 1. Chốt mô hình trước khi so sánh

Gọi:

- n là độ dài chuỗi nguồn s.
- m là độ dài một mẫu p.
- Q là số truy vấn.
- R là tổng độ dài mọi mẫu truy vấn.
- k là độ dài hai đoạn đang được so bằng nhau.
- z là số lần xuất hiện cần liệt kê nếu đề yêu cầu xuất vị trí.
- sigma là kích thước bảng kí tự dùng để lưu cạnh hoặc mã hóa.

Các đoạn dùng quy ước nửa mở [l,r), có độ dài r-l. Mẫu truy vấn trong các bảng chính là chuỗi không rỗng; các lần xuất hiện được phép chồng lấn. Chuỗi nguồn ban đầu được xem là tĩnh, trừ phần bàn về cập nhật.

Khi nói một thao tác O(1), phải chỉ rõ tiền xử lý nào đã có và kết quả mang mức bảo đảm nào. Một hash của đoạn có sẵn không đồng nghĩa số lần xuất hiện của đoạn đó cũng có sẵn.

### Ba chiều đánh giá phải tách ra

1. **Tính đúng:** kết quả được chứng minh xác định hay phụ thuộc khả năng tránh va chạm?
2. **Chi phí:** tiền xử lý, mỗi truy vấn, tổng trên Q truy vấn và kích thước đầu ra.
3. **Dữ liệu lưu:** chỉ một chuỗi nguồn, mọi mẫu, các vị trí xuất hiện hay một bảng phụ nhiều tầng?

Một lời giải có truy vấn nhanh nhưng vượt bộ nhớ vẫn không phù hợp. Một lời giải có hash O(1) nhưng phải thử O(n) vị trí cho mỗi mẫu cũng không có truy vấn O(1).

## 2. Mỗi cấu trúc đang giữ điều gì?

### Suffix array: thứ tự các hậu tố

SA[r] là vị trí bắt đầu của hậu tố đứng hạng r theo thứ tự từ điển. Với s=`banana`:

```text
hậu tố tăng dần: a, ana, anana, banana, na, nana
SA:             5  3    1       0      4   2
```

Những hậu tố có một mẫu p làm tiền tố nằm trong một khoảng liên tiếp của SA. Đây là nền cho tìm mẫu bằng hai biên.

SA tự nó không lưu độ dài tiền tố chung. Thường bổ sung:

- Rank nghịch đảo: rank[SA[r]]=r.
- LCP giữa các hậu tố kề nhau.
- RMQ trên LCP nếu cần độ khớp của hai hậu tố bất kỳ.

Các phần này có chi phí riêng. Khi viết “SA trả lời được so đoạn”, cần nêu cả dữ liệu LCP/RMQ đang được dùng.

### Suffix automaton: các lớp endpos của đoạn con

Với một đoạn con t, endpos(t) là tập chỉ số kết thúc của mọi lần t xuất hiện trong s. Một trạng thái SAM gom những t có cùng endpos.

Mỗi trạng thái v khác gốc có một khoảng độ dài:

\[
len[link[v]]+1,\ldots,len[v].
\]

Mỗi độ dài trong khoảng tương ứng đúng một nội dung của lớp. Một trạng thái vì thế có thể đại diện nhiều đoạn con khác nhau.

Ví dụ trong s=`ababa`, `b` và `ab` có cùng endpos={1,3}, nên có thể tới cùng trạng thái. Len của trạng thái là 2, nhưng một đường đọc mẫu `b` tới đó mới có độ dài 1.

Đọc một mẫu từ gốc qua các cạnh là cách kiểm tra mẫu có xuất hiện. Nếu đã tổng hợp số lượng endpos trên suffix link, trạng thái cuối còn cho số lần xuất hiện của mẫu.

### Rolling hash: dấu vân tay của một đoạn

Chọn modulo M, cơ số B, mã kí tự c[i]. Một cách tính là:

\[
F[0]=0,\qquad F[i+1]=(F[i]B+c[i])\bmod M,
\]

\[
P[0]=1,\qquad P[j+1]=P[j]B\bmod M.
\]

Hash chuẩn hóa của đoạn [l,r) là:

\[
H(l,r)=\bigl(F[r]-F[l]P[r-l]\bigr)\bmod M,
\]

sau khi chuẩn hóa kết quả về [0,M).

Có thể lấy hash đoạn trong O(1) sau O(n) tiền xử lý. Hai đoạn cùng nội dung, cùng độ dài, dùng chung tham số sẽ có cùng hash. Chiều ngược lại không luôn đúng: hai nội dung khác nhau có thể va chạm.

Hash không tự lưu thứ tự các hậu tố hay mọi tập vị trí xuất hiện. Những thao tác đó cần thêm lượt quét, bảng chỉ mục hoặc thuật toán khác.

## 3. Chi phí tiền xử lý cơ bản

| Cấu trúc được xét | Tiền xử lý | Bộ nhớ theo mô hình đang dùng | Ghi chú |
|---|---|---|---|
| SA bằng doubling và counting sort | O(n log(n+1)) | O(n) | Đây là lựa chọn cụ thể, không phải mọi cách xây SA đều có cùng cận |
| LCP bằng Kasai sau khi có SA | O(n) | O(n) | Cần SA đúng; không bao gồm thời gian dựng SA |
| Sparse table RMQ trên LCP | O(n log(n+1)) | O(n log(n+1)) | Thêm để truy vấn min O(1) |
| Segment tree RMQ trên LCP | O(n) | O(n) | Thêm để truy vấn min O(log n) |
| SAM với bảng chữ nhỏ cố định | O(n) khấu hao | O(sigma*n) với bảng cạnh đặc | Có O(n) trạng thái; sigma cố định thì viết gọn O(n) |
| Tổng hợp số lần SAM sau khi xây | O(n) | O(n) cho thứ tự/phần phụ | Phải truyền theo len giảm dần, clone có dấu ban đầu 0 |
| Một hoặc số cố định hash tiền tố | O(n) | O(n) | Phép so hash vẫn có khả năng va chạm |

Nếu dựng SA bằng comparison sort ở mọi vòng doubling, cận thông thường là O(n log^2 n), không phải O(n log n). Nếu dùng một thuật toán dựng SA khác, cần thay chi phí ở bảng bằng đúng cách cài đã chọn.

Với SAM, bảng cạnh 26 ô ở mọi trạng thái khác cách lưu map hoặc bảng băm cạnh thưa. Thay biểu diễn cạnh làm đổi hệ số bộ nhớ và chi phí tra, chèn, sao chép khi clone. Không lấy cận của bảng chữ nhỏ rồi bỏ qua cách lưu thực tế.

## 4. So sánh theo từng thao tác trên nguồn tĩnh

Các cận của bảng giả sử đã có phần tiền xử lý ghi kèm. Hash trong bảng là rolling hash tiền tố; chưa có một chỉ mục riêng gom mọi đoạn theo hash.

| Thao tác | Suffix array | Suffix automaton | Rolling hash tiền tố |
|---|---|---|---|
| Kiểm tra mẫu p xuất hiện | O(m log(n+1)) bằng tìm hai biên hoặc một biên | O(m) đi cạnh từ gốc | Quét các vị trí: O(n+m) cho bộ lọc hash; xác nhận có chi phí thêm |
| Đếm mọi lần của p | O(m log(n+1)), lấy độ dài khoảng hậu tố | O(m) sau khi occ đã tổng hợp | Cần xét các cửa sổ hoặc có chỉ mục bổ sung; không có sẵn trong hash đoạn |
| So bằng nhau hai đoạn dài k | Dùng LCP+RMQ: O(1) với sparse table hoặc O(log n) với segment tree | Không phải thao tác O(1) trực tiếp của SAM cơ bản | O(1) để so hash; nếu xác nhận nội dung thì có thể thêm O(k) |
| LCP của hai hậu tố bất kỳ | Min trên đoạn LCP theo hai rank | Cần thiết kế/dữ liệu bổ sung, không lấy trực tiếp từ một trạng thái | Có thể nhị phân độ dài bằng hash trong O(log n), nhưng có rủi ro va chạm |
| Đếm đoạn con phân biệt | O(n) từ SA và LCP | O(n) bằng tổng len[v]-len[link[v]] | Liệt kê mọi đoạn và gom hash có tới O(n^2) đối tượng, còn phải xét va chạm |
| Liệt kê các vị trí khớp p | O(z) sau khi có khoảng; chưa theo thứ tự vị trí nguồn | Cần dữ liệu xuất vị trí bổ sung, không chỉ occ | Quét cửa sổ để tìm ứng viên, xác nhận theo yêu cầu |
| Khai thác thứ tự từ điển | SA đã giữ trực tiếp thứ tự hậu tố | Có thể duyệt đường theo kí tự với DP/đếm phù hợp | Giá trị hash không biểu diễn thứ tự từ điển |

Mục “không trực tiếp” không có nghĩa cấu trúc đó không thể mở rộng để giải. Nó có nghĩa phiên bản cơ bản chưa lưu sẵn câu trả lời với cận đang so sánh; cần nêu phần bổ sung trước khi công bố chi phí.

Mọi phép liệt kê ít nhất phải tốn thời gian theo kích thước đầu ra. Một cấu trúc đếm được z nhanh không thể xuất z vị trí trong thời gian độc lập với z.

## 5. Mức bảo đảm của phép so bằng nhau

### SA và SAM dựa trên quan hệ chính xác

SA,LCP,RMQ và SAM dùng thứ tự hoặc phép bằng nhau của kí tự cùng các bất biến cấu trúc. Với mã đúng và hợp đồng dữ liệu phù hợp, các kết quả được chứng minh xác định; không có một xác suất va chạm cần chấp nhận.

Điều đó không làm mọi cách cài đều tự đúng. Nhầm sentinel, khoảng RMQ, clone hoặc thứ tự truyền số đếm vẫn gây lỗi. Mức bảo đảm nói về thuật toán được cài đúng, không thay cho quá trình kiểm tra chương trình.

### Hash bằng nhau chỉ là ứng viên bằng nhau

Với cùng tham số, hai hash khác nhau chứng minh nội dung khác nhau. Hai hash bằng nhau có thể là nội dung bằng hoặc va chạm.

Ví dụ mã hóa a=1,b=2,...,z=26, B=3,M=101:

\[
H(\text{ad})=1\cdot3+4=7,
\qquad H(\text{ba})=2\cdot3+1=7.
\]

Hai nội dung khác nhau, cùng độ dài nhưng cùng hash. Vì biểu thức đã bằng nhau như số nguyên, chỉ đổi sang hai modulo mà vẫn dùng cơ số 3 này cũng không phân biệt được cặp đó.

Double hashing lưu hai dấu vân tay khác nhau để giảm rủi ro trong mô hình phù hợp. Nó không làm miền khóa hữu hạn trở thành mã hóa không va chạm cho mọi chuỗi.

### Xác nhận bằng nội dung thật

Nếu hash khác, loại ngay. Nếu hash bằng, so trực tiếp hai đoạn thật trước khi nhận. Khi luôn xử lý đầy đủ mọi ứng viên cần thiết, cách này cho kết quả chính xác kể cả có va chạm, nhưng phải cộng chi phí xác nhận.

Với hai đoạn dài k thật sự bằng nhau, xác nhận trực tiếp vẫn phải đọc k kí tự. Vì vậy một lời giải có xác nhận không còn bảo đảm mọi truy vấn bằng nhau chỉ O(1).

Chọn giữa phép so hash và xác nhận là chọn hợp đồng kết quả cùng chi phí thực tế, không chỉ thay một dòng if mà giữ nguyên mọi phát biểu cũ về độ phức tạp.
## 6. Cùng một truy vấn mẫu, ba lộ trình khác nhau

Xét s=`ababa`,p=`aba`. Có hai lần xuất hiện ở các vị trí 0 và 2.

### Với suffix array

Ta có:

```text
SA  = [4, 2, 0, 3, 1]
LCP = [0, 1, 3, 0, 2]
```

Các hậu tố bắt đầu bằng `aba` nằm ở hạng 1 và 2: `aba`,`ababa`. Hai biên là [1,3), nên số lần bằng 3-1=2.

Mỗi phép tìm biên so tiền tố của một hậu tố với mẫu. Khi đã đọc hết mẫu, coi nó là một phần tử thuộc nhóm khớp dù hậu tố vẫn còn kí tự phía sau. Không chỉ tìm hậu tố bằng đúng `aba`, vì như vậy sẽ bỏ `ababa`.

Nếu muốn xuất vị trí từ khoảng này, thứ tự SA cho 2 rồi 0. Đề yêu cầu vị trí tăng dần phải đổi thành 0 rồi 2, chẳng hạn sắp các vị trí lấy ra.

### Với suffix automaton

Đọc a,b,a từ gốc tới lớp chứa `ba` và `aba`. Lớp đó có endpos={2,4}, nên sau khi tổng hợp occ, đáp án là 2.

Truy vấn chỉ đi ba cạnh, không tìm nhị phân và không duyệt các vị trí xuất hiện. Nhưng occ phải đã được tính từ các dấu ở trạng thái tiền tố, với clone có dấu ban đầu 0, rồi truyền theo len giảm dần.

Chỉ xây xong cạnh và link chưa có nghĩa mọi trường occ đã là số lần của lớp. Tính tồn tại và tính số lượng là hai mức tiền xử lý khác nhau.

### Với rolling hash

Tính hash mẫu trong O(m), rồi xét các cửa sổ độ dài 3 tại 0,1,2. Các cửa sổ tại 0 và 2 có nội dung `aba`, tại 1 là `bab`.

Hash giúp so mỗi cửa sổ O(1), nhưng vẫn có ba vị trí phải kiểm tra trong ví dụ và O(n) vị trí trong trường hợp tổng quát. Nếu chỉ chấp nhận khi hash bằng nhau, kết quả có rủi ro va chạm. Nếu xác nhận bằng nội dung, có thêm chi phí so các ứng viên.

Cùng đáp án 2 nhưng ba lộ trình đã làm công việc khác nhau: tìm khoảng trong thứ tự, đi đường trong automaton, hoặc quét các cửa sổ dùng dấu vân tay.

## 7. Vì sao hash O(1) không tự cho truy vấn mẫu O(1)?

Một bảng prefix hash trả lời câu hỏi:

> Hash của đoạn [l,r) cụ thể là bao nhiêu?

Truy vấn mẫu lại hỏi:

> Có những vị trí l nào có nội dung bằng mẫu, và có bao nhiêu vị trí như vậy?

Để chuyển từ câu hỏi thứ nhất sang thứ hai, cần tìm hoặc lập chỉ mục các vị trí ứng viên. Với mỗi mẫu mới, quét các cửa sổ là O(n) dù từng cửa sổ được lấy hash O(1).

### Lập chỉ mục cho một độ dài cố định

Nếu mọi mẫu đều có cùng độ dài d, có thể tiền xử lý hash của mọi cửa sổ dài d và gom vào một bảng. Khi đó:

- Có n-d+1 cửa sổ nếu d<=n.
- Tạo các khóa cửa sổ mất O(n) sau prefix hash.
- Tính khóa của một mẫu vẫn mất O(d) nếu chưa có sẵn.
- Tra bảng còn có chi phí theo cấu trúc từ điển đã chọn.

Nếu dùng bảng băm với hành vi trung bình phù hợp, phần tra khóa thường được đánh giá kỳ vọng O(1), nhưng đó là chi phí bảng băm. Nó không xóa chi phí đọc mẫu và không biến khóa hash thành một định danh nội dung không va chạm.

Muốn đếm đúng xác định, phải giữ hoặc xác nhận các nhóm nội dung thật trong một bucket có cùng hash. Hai nội dung khác nhau cùng hash không được gộp chung tần suất rồi trả như thể chúng là cùng một mẫu.

### Nhiều độ dài khác nhau

Lập bảng riêng cho mọi độ dài 1 tới n có thể phải xử lý tổng cộng n(n+1)/2 cửa sổ. Thời gian và số đối tượng tăng theo n^2.

Đó là lý do một lời giải hash rất thuận tiện cho các mẫu cùng độ dài không tự mở rộng thành lời giải hiệu quả cho mọi truy vấn độ dài tùy ý. Cần đánh giá số độ dài phân biệt và tổng lượng cửa sổ thật sự được đưa vào chỉ mục.

SA và SAM tận dụng cấu trúc chung giữa các độ dài. Prefix hash chỉ cho phép truy xuất nhanh một đoạn đã biết vị trí; việc lập chỉ mục mọi nội dung là một phần công việc khác.

### Tổng chi phí xác nhận ứng viên

Gọi C là số cửa sổ qua bộ lọc hash cho một mẫu dài m. Nếu xác nhận từng ứng viên bằng so trực tiếp, thời gian có cận:

\[
O(n+m+Cm).
\]

C có thể gần n ngay cả khi không có một va chạm nào. Văn bản và mẫu đều toàn a khiến mọi cửa sổ đủ dài là một lần khớp thật; xác nhận vẫn đọc lại m kí tự ở mỗi cửa sổ.

Vì vậy “va chạm rất hiếm” không phải chứng minh phần xác nhận luôn rẻ. Phải tính cả những ứng viên thật và lượng nội dung được đọc lại.

## 8. So hai đoạn: SA+LCP, SAM và hash

Xét hai đoạn hợp lệ s[i,i+k),s[j,j+k). Nếu k=0 hoặc i=j, chúng bằng nhau ngay theo hợp đồng đã chốt.

### Cách xác định bằng SA,LCP và RMQ

Dùng quy ước:

\[
LCP[0]=0,
\qquad LCP[r]=LCP(s[SA[r-1],n),s[SA[r],n)).
\]

Với i khác j, đặt a=min(rank[i],rank[j]),b=max(rank[i],rank[j]). Khi ấy:

\[
LCP(s[i,n),s[j,n))=\min_{r=a+1}^{b}LCP[r].
\]

Hai đoạn dài k bằng nhau khi minimum đó ít nhất k. Nếu RMQ nhận đoạn nửa mở, gọi trên [a+1,b+1).

Đoạn mã sau minh họa phần quyết định, với RMQ đã được xây đúng trên LCP:

```cpp
// Hop dong: hai doan [i,i+length), [j,j+length) hop le.
// rmq.queryMin(left, right) lay min tren [left,right).
template <class RangeMinimum>
bool equalBySuffixLCP(int i, int j, int length,
                      const vector<int>& rank,
                      const RangeMinimum& rmq) {
    if (length == 0 || i == j) {
        return true;
    }
    int leftRank = min(rank[i], rank[j]);
    int rightRank = max(rank[i], rank[j]);
    return rmq.queryMin(leftRank + 1, rightRank + 1) >= length;
}
```

Đoạn này cần các khai báo vector,min từ thư viện chuẩn trong chương trình tích hợp. Nó minh họa một hợp đồng rõ ràng, không tự xây SA,LCP hay RMQ trong mỗi lần gọi.

Với `ababa`, so [0,3) và [2,5) có hai hạng 2 và 1; LCP[2]=3 nên bằng nhau. So [0,2) và [1,3) là `ab` với `ba`, minimum trên khoảng hạng tương ứng bằng 0 nên khác nhau.

### Vì sao chỉ một ID trạng thái SAM chưa đủ?

`b` và `ab` trong `ababa` có thể cùng tới một trạng thái nhưng khác nội dung vì khác độ dài. Do đó “cùng trạng thái” không tự là phép bằng nhau của chuỗi bất kỳ.

Trong một lớp endpos, mỗi độ dài chỉ có đúng một nội dung. Vì vậy cùng trạng thái **và cùng độ dài** xác định cùng nội dung. Nhưng một truy vấn cho hai cặp chỉ số đoạn chưa cung cấp sẵn trạng thái của từng đoạn.

Cách đơn giản là đọc nội dung từng đoạn từ gốc để tìm trạng thái, mất O(k). Những cách ánh xạ nhanh từ vị trí và độ dài sang lớp cần thêm thông tin, chẳng hạn xử lý quan hệ suffix link thích hợp; không phải một phép truy cập O(1) có sẵn trong SAM cơ bản.

### Với hash

Hash chuẩn hóa của hai đoạn cùng độ dài được lấy trong O(1). Nếu khác, kết luận khác. Nếu bằng, muốn đúng xác định có thể kiểm tra nội dung thật:

```text
nếu hash hai đoạn khác nhau: trả false
ngược lại: so trực tiếp hai đoạn và trả kết quả so
```

Không cần tạo hai string tạm để xác nhận. Có thể đọc trên chuỗi gốc hoặc dùng một hàm compare nhận vị trí và độ dài. Cận xấu nhất vẫn thêm O(k).

Mẫu rỗng, chỉ số ngoài miền hoặc hai đoạn khác độ dài phải xử lý theo hợp đồng, không giao cho hash tự suy ra ý nghĩa. Với các chuỗi khác nhau, còn cần dùng cùng cơ số,modulo và mã kí tự để so được hash.

## 9. Đếm nội dung phân biệt và khai thác thứ tự

### Hai công thức đếm chính xác

Với SA và LCP theo quy ước trước:

\[
D=\frac{n(n+1)}2-\sum_{r=0}^{n-1}LCP[r].
\]

Mỗi hậu tố thêm các tiền tố chưa có ở những hậu tố trước. Hậu tố ngay trước có độ khớp lớn nhất cần xét để xác định phần đã xuất hiện.

Với SAM:

\[
D=\sum_{v\ne root}\bigl(len[v]-len[link[v]]\bigr).
\]

Mỗi trạng thái góp một nội dung ở mỗi độ dài trong khoảng của lớp, và các lớp không giao nhau theo nội dung.

Hai công thức khác hình thức nhưng cùng đếm số nội dung không rỗng, không phải số cặp chỉ số. Với `ababa`, cả hai cho D=9; tổng số đoạn theo vị trí là 15.

Trong C++ cần kiểu rộng:

```cpp
long long distinctFromLCP(int n, const vector<int>& lcp) {
    long long result = 1LL * n * (n + 1) / 2;
    for (int value : lcp) {
        result -= value;
    }
    return result;
}
```

Tương tự, tổng các hiệu len của SAM nên được tích lũy vào long long. Từng chỉ số hoặc len vừa int không bảo đảm tổng theo n^2 cũng vừa.

### Hash không nén mọi đoạn con thành O(n) đối tượng để đếm

Có thể liệt kê mọi đoạn rồi đưa khóa hash vào một tập. Nhưng số đoạn được xét vẫn là O(n^2), số nội dung khác nhau cũng có thể là O(n^2), và khóa hash còn có thể gộp nhầm hai nội dung do va chạm.

Tính hash mỗi đoạn O(1) chỉ giảm giá của một đối tượng, không giảm số lượng đối tượng phải xử lý. SA và SAM làm được phép đếm tuyến tính sau tiền xử lý vì chúng lưu thêm cấu trúc về thứ tự hoặc các lớp xuất hiện.

### Thứ tự từ điển

SA giữ trực tiếp thứ tự hậu tố. Từ LCP, hậu tố hạng r thêm những tiền tố mới có độ dài LCP[r]+1 tới n-SA[r]. Những đóng góp này có thể dùng để tìm đoạn con phân biệt thứ k theo thứ tự từ điển với một thiết kế đếm phù hợp.

SAM cũng có thể phục vụ thứ tự từ điển bằng cách duyệt các cạnh theo kí tự và tính số đường đi tiếp trên đồ thị chuyển. Mỗi đường từ gốc biểu diễn một nội dung đoạn con; nhiều đường có thể kết thúc cùng trạng thái nhưng vẫn là các nội dung khác nhau.

Số đường đi tiếp không phải occ[v]. Occ đếm vị trí kết thúc của lớp, còn số đường đếm các phần nội dung có thể đọc tiếp. Dùng nhầm hai đại lượng sẽ làm truy vấn thứ k sai.

Giá trị hash không giữ thứ tự từ điển. Không thể so H(x)<H(y) rồi kết luận x<y. Muốn so từ điển bằng hash thường phải tìm vị trí khác nhau đầu tiên rồi so kí tự thật, cùng mức bảo đảm và chi phí của các bước hash đã dùng.

## 10. Khi chuỗi được nối thêm hoặc sửa ở giữa

| Thao tác cập nhật | SA cơ bản | SAM cơ bản | Hash tiền tố cơ bản |
|---|---|---|---|
| Nối một kí tự cuối | Có thể đổi thứ tự nhiều hậu tố; không chỉ chèn một phần tử | Thiết kế mở rộng trực tuyến phù hợp, O(1) khấu hao mỗi kí tự với bảng chữ cố định | Thêm một giá trị prefix và power trong O(1) khấu hao |
| Đếm đoạn con phân biệt sau mỗi lần nối | Cần thiết kế riêng nếu không dựng lại | Có thể duy trì bằng đóng góp của trạng thái mới | Không có sẵn chỉ từ một prefix hash mới |
| Số lần mẫu sau mỗi lần nối | SA tĩnh cũ không tự cập nhật | Occ đã tổng hợp không tự được cập nhật đúng bằng một thao tác đơn giản | Hash mới không tự cập nhật mọi bảng số lần mẫu |
| Sửa một kí tự ở giữa | Cấu trúc tĩnh không có cập nhật cục bộ đơn giản | Có thể làm đổi nhiều lớp endpos | Nhiều giá trị prefix phía sau bị ảnh hưởng; không phải O(1) |

### Nối thêm với SAM

Sau khi mở rộng chuẩn và hoàn tất link, số nội dung mới được thêm là:

\[
len[cur]-len[link[cur]].
\]

Có thể cộng đại lượng này vào tổng D đang duy trì. Nếu có clone, sự chia lại đóng góp của lớp cũ được bảo toàn trong tổng; phần tăng ròng thuộc trạng thái cur của lần mở rộng.

Tuy nhiên, occ tổng hợp theo len giảm là một bước cho chuỗi đã xây. Nối thêm rồi truyền tiếp tùy ý trên mảng occ đã tổng hợp có thể chuyển lại những đóng góp cũ. Cần giữ dữ liệu thô hoặc một thiết kế cập nhật số lần phù hợp nếu truy vấn yêu cầu đếm online.

“Xây online” ở đây nói rằng có thể mở rộng automaton theo từng kí tự, không bảo đảm mọi dữ liệu phụ đều cập nhật online cùng một chi phí.

### Nối thêm với hash

Có thể thêm F[n+1],P[n+1] từ giá trị trước trong O(1), với dung lượng vector tăng theo chiến lược khấu hao. Nhưng để biết mẫu nào vừa có thêm lần xuất hiện vẫn phải có một cơ chế nhận diện mẫu; prefix hash không tự lập danh sách đó.

Khi sửa giữa chuỗi, một segment tree lưu hash có thể là một thiết kế khác để cập nhật và lấy hash đoạn trong O(log n), với cách ghép và chuẩn hóa đúng. Nó không còn là mảng prefix tĩnh với truy vấn O(1), và va chạm hash vẫn là một vấn đề riêng.

### Nối thêm với SA

Chuỗi `aa` có SA=[1,0]. Nối b thành `aab` cho SA=[0,1,2], đổi thứ tự tương đối của hai vị trí cũ. Phần kết thúc của hậu tố cũ đã thay đổi, nên không chỉ tìm chỗ chèn hậu tố mới.

Đối với số ít lần cập nhật, dựng lại có thể phù hợp nếu tổng chi phí chấp nhận được. Đối với nhiều cập nhật, cần chọn mô hình và thuật toán theo yêu cầu thật, không dựa vào giả định thứ tự cũ giữ nguyên.
## 11. Bốn tình huống chọn cấu trúc theo ràng buộc

### Tình huống A: chỉ hỏi mẫu xuất hiện bao nhiêu lần

Dữ kiện:

```text
n <= 200000
Q <= 200000
R <= 1000000
văn bản cố định, bảng chữ a-z
cần số lần chính xác, cho phép chồng lấn
bộ nhớ 128 MiB
```

Một SAM có occ đã tổng hợp cho tổng thời gian O(n+R). Truy vấn chỉ đi các kí tự mẫu rồi lấy số đếm của trạng thái cuối. Với bảng cạnh đặc 26 ô, cần ước lượng vùng trạng thái nhưng vẫn có một cận bộ nhớ cụ thể để đối chiếu.

SA cũng giải chính xác bằng khoảng hậu tố, với cận O(n log(n+1)+R log(n+1)) cho cách tìm mẫu trực tiếp. Nếu đề còn cần nhiều thao tác dựa trên thứ tự hậu tố, cùng một SA có thể phục vụ các yêu cầu đó.

Prefix hash rồi quét văn bản cho mỗi mẫu có phần công việc O(Q*n+R). Với hai cận n,Q cùng là 200000, tích có thể tới 4*10^10 cửa sổ trước khi tính xác nhận. Việc mỗi cửa sổ lấy hash O(1) không làm tổng công việc nhỏ.

Nếu bài chỉ có thao tác đếm như đã nêu, SAM là một lựa chọn có cận tổng trực tiếp tốt. Nếu đã xây SA vì phần khác của đề, cần cân nhắc giá trị của việc dùng lại chỉ mục thay vì giữ thêm một cấu trúc lớn.

### Tình huống B: nhiều truy vấn so hai đoạn, cần chính xác

Dữ kiện:

```text
n <= 200000
Q <= 200000
mỗi truy vấn cho i,j,k hợp lệ
hỏi s[i,i+k) có bằng s[j,j+k) không
không chấp nhận đáp án có thể sai vì va chạm
bộ nhớ 64 MiB
```

SA+rank+LCP+sparse table cho phép trả mỗi truy vấn O(1) sau tiền xử lý O(n log n). Có thể dùng segment tree RMQ nếu muốn bộ nhớ O(n) và chấp nhận O(log n) mỗi truy vấn.

Với n=200000, sparse table dạng khoảng 18 tầng int 4 byte cần xấp xỉ 14.4 MB cho bảng. Cộng SA,rank,LCP và chuỗi nguồn vẫn phải tính vào tổng, cùng vùng tạm lúc dựng. Đây là một ước lượng có cơ sở để đánh giá ngân sách 64 MiB, không chỉ nói chung chung “SA dùng O(n)”.

Double hash cho phép lấy hai dấu vân tay O(1), nhưng riêng điều đó không đáp ứng yêu cầu xác định. Nếu luôn xác nhận nội dung trên hash bằng nhau, tổng chiều dài phải so lại có thể tới Q*n trong những truy vấn dài và thật sự bằng nhau.

SAM cơ bản không có một API so hai cặp chỉ số O(1). Nó có thể được bổ sung thông tin, nhưng cần một thiết kế cụ thể; không nên chọn nó chỉ vì số trạng thái tuyến tính.

### Tình huống C: nối kí tự và báo số đoạn con phân biệt

Dữ kiện:

```text
tổng số kí tự được nối <= 200000
sau mỗi lần nối, in số nội dung đoạn con phân biệt
bảng chữ a-z, chỉ nối ở cuối
```

SAM phù hợp với thao tác mở rộng chuẩn. Sau mỗi lần nối, cập nhật tổng bằng len[cur]-len[link[cur]] sau khi các link và clone của bước đó đã hoàn tất. Tổng xây có thể giữ O(n) khấu hao với bảng chữ cố định.

Dựng lại SA sau mỗi lần nối phải cộng chi phí trên các độ dài 1,2,...,n, lớn hơn nhiều so với một lần dựng cho nguồn tĩnh. Một mảng hash mới được thêm mỗi bước cũng chưa cho số nội dung mới; nếu thử mọi hậu tố mới để gom nội dung, tổng số ứng viên vẫn có thể là O(n^2).

Yêu cầu ở tình huống này là số nội dung phân biệt, không phải số lần của mọi mẫu sau mỗi cập nhật. Lựa chọn SAM trực tuyến không tự bao gồm một lời giải đếm mẫu online với cùng chi phí.

### Tình huống D: các mẫu có cùng một độ dài

Dữ kiện:

```text
văn bản cố định, n lớn
mọi mẫu có cùng độ dài d đã biết
chỉ cần kiểm tra tồn tại hoặc tần suất cửa sổ dài d
bộ nhớ hạn chế
```

Có thể lập chỉ mục các cửa sổ dài d theo hash và tần suất, vì chỉ có một độ dài phải xử lý. Đây là mô hình hẹp hơn nhiều mẫu có độ dài tùy ý.

Nếu lời giải cho phép rủi ro xác suất, cần mô tả rõ bộ hash và quy mô khóa. Nếu cần đúng xác định, phải xử lý các nhóm nội dung thật trong bucket hoặc chọn một chỉ mục chính xác như SA/SAM theo giới hạn.

Các bảng băm có hệ số bộ nhớ và hành vi thời gian riêng. Không kết luận phương án hash luôn nhỏ hơn mọi cấu trúc khác chỉ từ một khóa ngắn; số cửa sổ, dữ liệu xác nhận và chi phí mỗi entry cũng tham gia.

Bài học từ tình huống này là khai thác độ dài cố định trước khi dùng một cấu trúc tổng quát. Nhưng phải giữ đúng yêu cầu về tính đúng và phần tiền xử lý mà mô hình thật sự cho phép.

## 12. Ước lượng bộ nhớ bằng số byte

Các cận O(n) có thể khác nhau nhiều về lượng lưu trữ. Xét n=10^6 để hình dung, với int 4 byte và các kích thước cấu trúc như mô tả dưới đây.

| Vùng dữ liệu | Ước lượng khi n=10^6 |
|---|---:|
| Chỉ SA dạng int | Khoảng 4 MB |
| SA+rank+LCP, mỗi mảng int | Khoảng 12 MB |
| Khoảng 20 tầng sparse table int | Khoảng 80 MB thêm |
| Hai prefix hash và hai power, lưu uint32_t | Khoảng 16 MB |
| Cùng bốn mảng nhưng lưu uint64_t | Khoảng 32 MB |
| SAM reserve gần 2n trạng thái, State chiếm 120 byte | Khoảng 240 MB |

MB trong bảng là đơn vị thập phân để tính nhanh; 1 MiB=1048576 byte. Cần quy đổi đúng khi giới hạn đề dùng MiB.

SAM có nhiều nhất 2n-1 trạng thái với n>=2, nên reserve gần 2n là một lựa chọn thông dụng. Với một State chứa 26 cạnh int,link,len và long long, kích thước 120 byte là một ví dụ trên môi trường có cách căn chỉnh tương ứng. Phải kiểm tra sizeof thực tế thay vì coi con số đó là bất biến của mọi trình biên dịch.

Tại n=10^6, cận reserve đó riêng vùng trạng thái đã vượt 128 MiB. Một lời giải SAM “O(n) bộ nhớ” theo bảng cạnh đặc vì thế có thể không phù hợp giới hạn mà một SA dạng mảng hoặc hash vẫn còn khả năng đáp ứng.

Ngược lại, thêm sparse table cho SA biến phần lưu RMQ thành O(n log n) và có thể làm tổng tăng mạnh. Nếu chỉ cần đếm mẫu bằng khoảng SA, không phải giữ LCP và sparse table chỉ vì chúng thường đi cùng suffix array.

### Vùng tạm và dung lượng cấp phát

Ngoài dữ liệu cuối, cần tính các mảng dựng, thứ tự trạng thái, bucket, chuỗi nguồn và các truy vấn đang lưu. Một vector có capacity lớn hơn size vẫn giữ vùng cấp phát theo capacity.

Nếu các mảng tạm được giải phóng trước khi xây một phần lớn khác, bộ nhớ đỉnh có thể nhỏ hơn việc giữ mọi mảng đến hết main. Cần xét thời điểm chúng cùng tồn tại, không chỉ cộng hoặc bỏ qua một cách máy móc.

Hash lưu bằng uint32_t vẫn phải nhân qua kiểu đủ rộng trước khi lấy modulo. Tiết kiệm vùng lưu không cho phép nhân hai số gần 10^9 bằng int 32 bit rồi lấy modulo sau khi đã tràn.

Giới hạn bộ nhớ có thể quyết định chọn cách tra cạnh thưa, RMQ bằng segment tree hoặc chỉ giữ các phần thật sự cần cho thao tác. Mỗi thay đổi cũng cần cập nhật lại chi phí thời gian.

## 13. Phân tích rủi ro hashing cho toàn bộ lời giải

Không gán một xác suất phổ quát 1/M cho mọi polynomial hash cố định. Với B,M cố định và cặp chuỗi cố định, phép tính hoặc va chạm hoặc không; một phát biểu xác suất cần chỉ rõ nguồn ngẫu nhiên hoặc mô hình phân bố.

Nếu chọn tham số ngẫu nhiên độc lập với đầu vào, có thể thiết lập các cận theo họ hash đang dùng. Nếu một phép kiểm tra có rủi ro tối đa epsilon và có Q cặp cố định cần xét, cận hợp cho xác suất có ít nhất một lỗi không vượt tổng các rủi ro, chặn trên bởi 1. Không cần độc lập giữa các sự kiện để dùng cận hợp, nhưng từng cận phải áp dụng đúng mô hình.

Khi gom K đối tượng và sợ bất kỳ hai đối tượng nào cùng hash, số cặp tiềm năng là K(K-1)/2. Đó là lý do quy mô tập khóa khác một phép so lẻ. Những ước lượng kiểu sinh nhật thường dùng một mô hình gần đều, độc lập; không tự là định lý cho mọi tập đoạn con có quan hệ với nhau.

### Hash điều khiển tìm kiếm hoặc gộp nhóm

Một va chạm không chỉ có thể làm sai một dòng true/false. Nó có thể:

- Gộp hai nội dung khác nhau và làm thiếu số đoạn con phân biệt.
- Tạo ứng viên giả và làm tăng số lần mẫu.
- Khiến một bước tìm kiếm nhị phân đi sai nhánh.
- Làm giữ nhầm một đại diện rồi bỏ một ứng viên thật về sau.

Vì thế “kiểm tra lại kết quả cuối” chưa đủ cho mọi thuật toán dùng hash. Nếu một quyết định trước đó đã bỏ nhánh chứa đáp án thật hoặc gộp mất một nhóm, việc bác bỏ ứng viên cuối không khôi phục thông tin đã bỏ.

Muốn đúng xác định bằng xác nhận, cần bao phủ những quyết định mà hash chi phối hoặc có cách tính lại chính xác đầy đủ khi phát hiện lỗi. Chi phí của cách sửa này phải được phân tích, không chỉ cộng một phép so cuối cùng rồi giữ nguyên cận cũ.

### Không trộn lỗi số học với va chạm

Hai nội dung khác nhau có cùng hash đúng theo định nghĩa là va chạm. Hai nội dung bằng nhau mà hash khác nhau thường cho thấy tham số không nhất quán, sai chuẩn hóa, sai chỉ số hoặc phép nhân tràn.

Thay modulo có thể làm một va chạm cụ thể biến mất nhưng không sửa lỗi công thức hoặc kiểu số. Khi đọc Wrong Answer, phải tìm nguyên nhân cụ thể trước khi đổi tham số.

## 14. Quy trình chọn lời giải theo thao tác

Có thể dùng trình tự sau khi đọc đề:

1. Viết một câu mô tả mỗi truy vấn, gồm đầu vào, đầu ra và việc có cho phép chồng lấn hay không.
2. Xác định dữ liệu cố định: văn bản, bộ mẫu hay không bên nào; có cập nhật và cập nhật ở đâu.
3. Tính tổng khối lượng đầu vào: n,Q,R, số độ dài phân biệt, tổng kích thước đầu ra.
4. Chọn một cách cung cấp thông tin cần thiết, gồm cả dữ liệu phụ như LCP,RMQ hoặc occ.
5. Tính tổng chi phí tiền xử lý và mọi truy vấn, không chỉ chi phí một thao tác con.
6. Ước lượng byte theo cách lưu thực tế.
7. Nêu mức bảo đảm đúng, đặc biệt nếu có hash hoặc xác nhận ứng viên.

Một mô tả thiết kế ngắn nhưng đủ cụ thể có thể là:

> Văn bản cố định, chỉ hỏi tần suất các mẫu. Xây SAM theo a-z, đánh dấu một lần ở mỗi trạng thái cur, clone nhận 0, truyền số đếm theo len giảm dần. Mỗi mẫu đi từ gốc trong O(m), tổng O(n+R); bộ nhớ tính theo tối đa gần 2n trạng thái với 26 cạnh.

Hoặc:

> Truy vấn so hai đoạn cần đúng xác định. Xây SA,LCP,rank và RMQ. Hai đoạn bằng nhau khi LCP hai hậu tố bắt đầu tại chúng ít nhất độ dài truy vấn; RMQ dùng đoạn hạng a+1 tới b. Chọn segment tree để giữ bộ nhớ O(n), mỗi truy vấn O(log n).

Hoặc:

> Truy vấn chỉ so các đoạn đã biết chỉ số và cho phép lời giải xác suất. Xây hai prefix hash dùng chung tham số, so độ dài rồi so cặp hash O(1). Không công bố đây là phép bằng nhau tuyệt đối; tính rủi ro theo mô hình và số phép kiểm tra.

Điểm chung của những mô tả này là gọi đúng thao tác và dữ liệu được giữ. Tên cấu trúc chỉ là phần đầu của lời giải, chưa phải toàn bộ lập luận.

## 15. Những ngộ nhận cần tránh

| Ngộ nhận | Cách hiểu đúng |
|---|---|
| Cùng là cấu trúc chuỗi nên thay thế nhau với cùng chi phí | Mỗi cấu trúc giữ thông tin khác nhau; phải xét thao tác cụ thể |
| Có SA thì so hai đoạn đã O(1) | Thường cần rank,LCP và một RMQ có mức chi phí tương ứng |
| Có prefix hash thì đếm mẫu đã O(1) | Còn phải tìm hoặc lập chỉ mục các vị trí ứng viên |
| Hash nhỏ hơn nghĩa chuỗi nhỏ hơn từ điển | Hash không giữ thứ tự từ điển |
| Cùng trạng thái SAM nghĩa cùng chuỗi | Có thể khác độ dài trong cùng lớp endpos |
| Có SAM thì occ luôn đúng sau mọi lần nối | Số lần đã tổng hợp cần quản lý riêng khi cập nhật |
| Mỗi trạng thái SAM góp một đoạn con | Nó góp len[v]-len[link[v]] nội dung |
| Mọi phương án O(n) bộ nhớ đều dùng gần như nhau | Hệ số cạnh và bảng phụ có thể khác hàng chục lần |
| Double hashing là bảo đảm không va chạm | Cặp khóa hữu hạn vẫn có thể va chạm |
| Xác nhận hash chỉ tốn khi va chạm | Những ứng viên thật cũng cần đọc lại nội dung |
| Kiểm tra kết quả cuối sửa được mọi quyết định hash sai | Có thể đã bỏ đáp án hoặc gộp mất nhóm ở bước trước |
| Một truy vấn mẫu O(m) thì tổng chỉ O(Q) | Cần cộng độ dài mọi mẫu, tức R, và cả đọc đầu vào |
| Liệt kê z vị trí vẫn có cùng giá như chỉ đếm | Riêng đầu ra cần ít nhất O(z) |
| SA chỉ cần chèn hậu tố mới khi nối kí tự | Các hậu tố cũ thay đổi nội dung và có thể đổi thứ tự |

## 16. Tự kiểm tra lựa chọn và cài đặt

Các gợi ý sau dành cho quá trình luyện tập. Chúng chưa phải thông báo đã chạy mã, benchmark hay nhận Accepted.

### Dùng một nguồn tham chiếu bằng nội dung thật

Với chuỗi nhỏ, liệt kê mọi đoạn [l,r) không rỗng và giữ:

- Tập nội dung chuỗi thật để đếm đoạn con phân biệt.
- Tần suất theo nội dung để trả truy vấn số lần.
- Tập vị trí kết thúc cho mỗi nội dung nếu muốn kiểm tra lớp SAM.
- Các hậu tố được sắp trực tiếp để kiểm tra SA.

So bằng nhau của hai đoạn bằng từng kí tự, không bằng một hash khác. Nguồn tham chiếu cần độc lập với phần cấu trúc đang được xác minh.

Liệt kê có thể tốn thời gian và bộ nhớ bậc hai hoặc hơn khi sao chép chuỗi, nên chỉ dùng cho dữ liệu nhỏ. Mục tiêu là kiểm tra đúng trước khi dùng cận nhanh cho giới hạn lớn.

### Các ca nên có

| S | D đúng | Các truy vấn số lần | Điểm được kiểm tra |
|---|---:|---|---|
| `a` | 1 | a:1, aa:0, b:0 | Kích thước nhỏ và mẫu không có |
| `aaaa` | 4 | a:4, aa:3, aaa:2 | Chồng lấn và xác nhận nhiều ứng viên thật |
| `abcd` | 10 | bc:1, ac:0 | Đoạn liên tiếp khác dãy con |
| `abb` | 5 | b:2, ab:1, bb:1 | Clone và số đếm của SAM |
| `ababa` | 9 | b:2, ab:2, aba:2 | Cùng lớp endpos nhưng khác nội dung |
| `banana` | 15 | a:3, ana:2, x:0 | Khoảng hậu tố và hai biên |

Với hash, chủ động dùng bộ tham số yếu và cặp `ad`,`ba` đã phân tích để đi qua đường xử lý va chạm. Nếu lời giải có xác nhận đầy đủ, kết quả cuối vẫn phải đúng; nếu chỉ dùng hash, ca đó minh họa giới hạn của hợp đồng xác suất.

### Các kiểm tra chéo có ý nghĩa

- D tính bằng SA+LCP phải bằng D tính từ các hiệu len của SAM trên cùng nguồn.
- Số lần mẫu từ khoảng SA phải bằng occ tại trạng thái SAM của mẫu, hoặc bằng 0 nếu không có đường.
- Phép so đoạn từ LCP+RMQ phải bằng so kí tự trực tiếp.
- Hash của cùng nội dung, cùng độ dài tại các vị trí khác nhau phải bằng nhau với cùng tham số.
- Sau khi hash bằng, phép so nội dung có thể vẫn cho khác; không coi mọi trường hợp đó là lỗi của bộ kiểm tra.

Hai cấu trúc cho cùng một kết quả chưa đủ nếu chúng chia sẻ cùng một lỗi mô hình, chẳng hạn cùng bỏ chồng lấn. Cần giữ cách tham chiếu trực tiếp và đối chiếu đúng hợp đồng đề.

### Kiểm tra tổng thời gian theo khối lượng thật

Trước khi chạy giới hạn lớn, đếm những đại lượng mà mã thực sự làm việc:

- SA: số vòng dựng, số lần so mẫu và tổng số kí tự được đọc lại.
- SAM: số trạng thái, số cạnh lưu, số kí tự mẫu và số lần tổng hợp occ.
- Hash: số cửa sổ thử, số khóa được lập chỉ mục, số ứng viên xác nhận và tổng độ dài xác nhận.
- Đầu ra: số dòng hoặc số vị trí phải xuất.

Chuỗi toàn một kí tự tạo nhiều lần khớp thật; bảng chữ nhỏ tạo nhiều cấu trúc lặp; chuỗi có nhiều kí tự khác nhau kiểm tra các nhánh và cạnh thiếu. Một ca ngẫu nhiên chạy nhanh không chứng minh cận xấu nhất đã phù hợp.

### Đọc phản hồi từ hệ thống chấm

Nếu bị Wrong Answer, trước hết đối chiếu mô hình: đếm nội dung hay vị trí, có cho chồng lấn, mẫu rỗng có được nhận, chỉ số từ 0 hay 1. Sau đó mới kiểm tra chi tiết SA,LCP,clone hoặc công thức hash.

Nếu bị Time Limit Exceeded, tìm một hệ số đã bị bỏ khỏi phân tích: m trong phép so SA, n cửa sổ trong tìm mẫu bằng hash, z vị trí đầu ra hoặc một lượt tổng hợp lại quá thường xuyên.

Nếu bị Memory Limit Exceeded, tính lại capacity, số ô cạnh, bảng RMQ nhiều tầng, các nhóm hash và những dữ liệu đang tồn tại đồng thời. Không dừng ở việc cả ba phương án đều được ghi O(n) trong một bảng đơn giản.

Nếu bị lỗi thực thi, kiểm tra chỉ số -1 của cạnh hoặc link, mẫu/kí tự ngoài bảng chữ, tràn phép nhân hash và miền truy vấn RMQ. Các lỗi đó khác với va chạm xác suất và cần được sửa theo nguyên nhân cụ thể.

## 17. Câu hỏi tự kiểm tra

1. **SA giữ thông tin chính nào?** Thứ tự từ điển của các hậu tố, từ đó những hậu tố chung tiền tố tạo thành một khoảng.
2. **SAM gom theo điều gì?** Tập vị trí kết thúc endpos, nên mỗi trạng thái có thể chứa nhiều độ dài.
3. **Prefix hash trả lời trực tiếp câu hỏi nào?** Dấu vân tay của một đoạn đã biết chỉ số, không tự cho mọi vị trí xuất hiện của mẫu.
4. **Vì sao cùng trạng thái SAM chưa đủ kết luận bằng nhau?** Hai nội dung có thể khác độ dài; trong một lớp chỉ khi cùng độ dài mới xác định cùng nội dung.
5. **Khi nào SA so đoạn được O(1)?** Khi đã có rank,LCP và một RMQ với truy vấn O(1), chẳng hạn sparse table thông dụng.
6. **SAM đếm mẫu O(m) cần gì ngoài cạnh?** Số lượng endpos đã tổng hợp đúng, với clone không nhận dấu vị trí mới.
7. **Hash O(1) có bảo đảm nội dung bằng nhau không?** Không nếu chỉ so khóa; muốn xác nhận chính xác phải tính thêm việc so nội dung hoặc dùng một phương pháp xác định.
8. **Vì sao quét hash cho Q mẫu có thể chậm?** Mỗi mẫu vẫn có O(n) cửa sổ ứng viên, tạo phần công việc O(Q*n).
9. **Xây SAM online có nghĩa mọi số lần cập nhật online không?** Không. Cạnh/link có thể mở rộng, còn dữ liệu occ đã tổng hợp cần một thiết kế riêng khi cập nhật.
10. **Nên dùng kiểu gì cho số đoạn con phân biệt?** Kiểu đủ rộng như long long vì số lượng có thể tăng theo n^2.
11. **Một phép kiểm tra cuối có sửa mọi lỗi tìm kiếm do hash không?** Không. Quyết định trước đó có thể đã loại nhánh hoặc gộp nhóm chứa đáp án thật.
12. **Điều gì quyết định chọn cấu trúc?** Tập thao tác, dữ liệu cố định hay cập nhật, yêu cầu chính xác, tổng khối lượng truy vấn và bộ nhớ thực tế.

Khi trình bày lựa chọn, hãy nêu thao tác được hỗ trợ, dữ liệu phụ cần xây và tổng chi phí dưới ràng buộc. Một so sánh có ích phải gắn tên cấu trúc với câu hỏi cụ thể mà lời giải cần trả, cùng mức bảo đảm của câu trả lời đó.