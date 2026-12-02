# Counting Bloom filter và rủi ro khi cập nhật bộ đếm sai

## 1. Khi bộ lọc Bloom cần hỗ trợ xóa

Bloom filter là cấu trúc xác suất dùng để kiểm tra một phần tử có thể thuộc tập hợp hay chắc chắn không thuộc tập hợp. Nó tiết kiệm bộ nhớ hơn một tập hợp chính xác, đổi lại có thể trả lời dương tính giả (*false positive*):

- Trả lời âm tính: phần tử chắc chắn chưa được thêm.
- Trả lời dương tính: phần tử có thể đã được thêm.

Bloom filter chuẩn dùng một mảng bit. Khi thêm phần tử, ta đặt một số bit thành 1. Khi xóa phần tử, ta không thể đơn giản đặt các bit tương ứng về 0, vì những bit đó có thể đang được nhiều phần tử khác dùng chung. Một lần xóa như vậy có thể làm phần tử khác bị báo âm tính dù nó vẫn còn trong tập.

**Counting Bloom filter** giải quyết vấn đề này bằng cách thay mỗi bit bằng một bộ đếm. Khi thêm một phần tử, ta tăng các bộ đếm tại các vị trí hash; khi xóa một lần chèn đã biết là hợp lệ, ta giảm các bộ đếm đó. Phép kiểm tra vẫn chỉ cần xem các bộ đếm có lớn hơn 0 hay không.

Nhưng khả năng xóa đi kèm một rủi ro quan trọng: nếu giảm bộ đếm cho một phần tử chưa từng được thêm, các bộ đếm đang được phần tử thật sử dụng có thể về 0. Khi đó, bộ lọc tạo **false negative** — một lỗi nghiêm trọng hơn false positive trong nhiều ứng dụng.

Trong chương **Cấu trúc xác suất** của module **COMPUTER_SCIENCE_DATA_STRUCTURES**, bài này xây dựng mô hình bộ đếm, bất biến cần duy trì, phân tích lỗi khi xóa nhầm, tràn/thiếu bộ đếm, cập nhật đồng thời và lỗi giữa chừng. Ta cũng cài đặt một phiên bản Python tham chiếu có sổ theo dõi chính xác để minh họa cách xóa an toàn.

**Sau bài học, bạn có thể:**

1. Giải thích cách Counting Bloom filter thêm, kiểm tra và xóa phần tử.
2. Phát biểu bất biến của từng bộ đếm sau chuỗi thao tác hợp lệ.
3. Chứng minh vì sao kết quả membership dương tính không đủ để cho phép xóa.
4. Phân tích tác động của phần tử trùng, va chạm hash và vị trí hash lặp.
5. Nhận biết lỗi underflow, overflow, saturation và lost update.
6. Thiết kế cập nhật an toàn khi có đồng thời, retry hoặc crash.
7. Chọn chính sách bộ đếm và cơ chế xác minh phù hợp với yêu cầu hệ thống.

## 2. Ôn lại Bloom filter chuẩn

Bloom filter gồm:

- Một mảng m bit, ban đầu tất cả bằng 0.
- k hàm hash hoặc k vị trí hash được sinh từ một cơ chế hash.
- Một tập các phần tử được thêm vào.

Với phần tử x, ta tính các vị trí:

\[
h_1(x),h_2(x),\ldots,h_k(x)\pmod m.
\]

Khi thêm x, đặt tất cả bit tại các vị trí này thành 1. Khi kiểm tra x:

- Nếu có ít nhất một bit bằng 0, x chắc chắn chưa được thêm.
- Nếu mọi bit đều bằng 1, x có thể đã được thêm.

Một phần tử khác có thể đã đặt các bit đó thành 1, vì vậy dương tính không chứng minh sự tồn tại chính xác.

### 2.1. Xác suất false positive

Với n phần tử phân biệt, m bit và k hàm hash độc lập, xác suất gần đúng một bit vẫn bằng 0 sau khi chèn là:

\[
P(bit=0)\approx e^{-kn/m}.
\]

Do đó, xác suất false positive gần đúng:

\[
p\approx(1-e^{-kn/m})^k.
\]

Giá trị k tối ưu gần đúng:

\[
k\approx\frac{m}{n}\ln 2.
\]

Và số bit tối ưu trên mỗi phần tử cho xác suất p là:

\[
\frac{m}{n}\approx-\frac{\ln p}{(\ln 2)^2}.
\]

Các công thức này là xấp xỉ dưới giả định hash phân bố đều và độc lập. Trong triển khai, có thể dùng double hashing để sinh k vị trí từ hai giá trị hash; khi đó cần đo và kiểm tra chất lượng hash thực tế.

## 3. Từ bit sang bộ đếm

Counting Bloom filter thay mảng bit bằng m bộ đếm không âm:

\[
C[0],C[1],\ldots,C[m-1].
\]

Ban đầu:

\[
C[j]=0\qquad\forall j.
\]

Với phần tử x, các vị trí hash là:

\[
H(x)=(h_1(x),\ldots,h_k(x)).
\]

Khi thêm một lần x, tăng bộ đếm ở mọi vị trí do các hàm hash tạo ra. Khi kiểm tra x, trả về có thể tồn tại nếu mọi bộ đếm tương ứng đều dương:

\[
maybeContains(x)=\bigwedge_{i=1}^{k}(C[h_i(x)]>0).
\]

Khi xóa một lần chèn hợp lệ của x, giảm đúng các đóng góp mà lần chèn đó đã tạo ra.

### 3.1. Vì sao dùng bộ đếm?

Trong Bloom filter chuẩn, một bit chỉ ghi nhận có ít nhất một phần tử sử dụng vị trí đó. Ta không biết có bao nhiêu phần tử cùng dùng bit.

Trong Counting Bloom filter, bộ đếm ghi nhận số đóng góp hash đang còn hiệu lực tại vị trí. Khi xóa một phần tử đã được xác nhận, ta giảm một đóng góp. Bit tương ứng chỉ trở thành 0 khi không còn đóng góp nào.

### 3.2. Đếm đóng góp, không đếm phần tử phân biệt

Một bộ đếm không lưu danh tính phần tử. Nó chỉ lưu tổng số lần các lần chèn đang hoạt động đóng góp vào vị trí đó.

Nếu hai phần tử cùng hash tới một vị trí, cả hai cùng tăng bộ đếm. Nếu một phần tử được chèn hai lần, nó cũng tạo hai lần đóng góp tại mỗi vị trí hash của nó.

Vì vậy, bộ đếm không thể tự trả lời câu hỏi "phần tử x đã được chèn bao nhiêu lần?". Muốn xóa đúng số lần, ứng dụng cần biết lịch sử hoặc multiplicity của x từ một nguồn chính xác.

## 4. Bất biến của bộ đếm

Đây là phần quan trọng nhất để hiểu rủi ro cập nhật.

Giả sử mỗi lần chèn đang hoạt động được xem là một bản ghi riêng. Với vị trí j, bất biến lý tưởng là:

\[
C[j]=\sum_{x\in ActiveInsertions}
\sum_{i=1}^{k}\mathbf{1}[h_i(x)=j].
\]

Trong đó:

- ActiveInsertions là đa tập các lần chèn chưa bị xóa hợp lệ.
- \(\mathbf{1}[condition]\) bằng 1 nếu điều kiện đúng, ngược lại bằng 0.
- Nếu nhiều hàm hash của cùng x trùng một vị trí, mỗi lần xuất hiện vẫn là một đóng góp.

Nói cách khác, C[j] bằng chính xác số đóng góp hash còn hoạt động tại j.

### 4.1. Bất biến khi thêm

Thêm một lần x phải tạo ra:

\[
C'[j]=C[j]+
\sum_{i=1}^{k}\mathbf{1}[h_i(x)=j].
\]

### 4.2. Bất biến khi xóa

Chỉ khi biết một lần chèn x thực sự đang hoạt động, ta mới được giảm:

\[
C'[j]=C[j]-
\sum_{i=1}^{k}\mathbf{1}[h_i(x)=j].
\]

Sau thao tác hợp lệ, mọi bộ đếm phải vẫn không âm.

### 4.3. Bất biến membership

Nếu x còn ít nhất một lần chèn đang hoạt động, mọi vị trí hash của x phải có bộ đếm dương:

\[
x\in Active\Rightarrow maybeContains(x)=true.
\]

Điều này đảm bảo không có false negative nếu bộ đếm và cập nhật được duy trì đúng.

Chiều ngược lại không đúng:

\[
maybeContains(x)=true\not\Rightarrow x\in Active.
\]

Đây là lý do không được dùng kết quả dương tính của Bloom filter làm bằng chứng duy nhất để xóa.

## 5. Các thao tác cơ bản

### 5.1. Thêm phần tử

Với phần tử x:

1. Chuẩn hóa biểu diễn của x.
2. Tính k vị trí hash.
3. Tăng bộ đếm tại từng vị trí theo đúng số lần vị trí xuất hiện.
4. Ghi nhận lần chèn thành công trong nguồn dữ liệu có thẩm quyền nếu cần hỗ trợ xóa.

### 5.2. Kiểm tra membership

Với phần tử x:

1. Chuẩn hóa x giống hệt lúc thêm.
2. Tính lại đúng k vị trí bằng cùng hash algorithm, seed và cấu hình.
3. Nếu có bộ đếm bằng 0, trả về chắc chắn không có.
4. Nếu tất cả dương, trả về có thể có.

Không được diễn giải kết quả dương tính thành "đã tồn tại chắc chắn".

### 5.3. Xóa phần tử

Xóa an toàn cần hai điều kiện:

- Hệ thống biết một lần chèn tương ứng đang hoạt động.
- Mọi bộ đếm cần giảm còn đủ số đóng góp để giảm mà không vi phạm bất biến.

Sau đó mới giảm các bộ đếm và cập nhật sổ theo dõi chính xác hoặc nguồn dữ liệu có thẩm quyền.

Chỉ kiểm tra mọi bộ đếm đều dương là chưa đủ. Một phần tử chưa từng được thêm vẫn có thể có tất cả bộ đếm dương do va chạm hash.

## 6. Rủi ro cốt lõi: xóa một false positive

Xét bộ lọc có ba bộ đếm và hai vị trí hash cho mỗi phần tử. Giả sử:

- Phần tử thật a dùng vị trí 0 và 1.
- Phần tử thật b dùng vị trí 1 và 2.
- Bộ đếm sau khi thêm a và b là [1, 2, 1].

Một phần tử chưa từng được thêm là x có thể va chạm và dùng vị trí 0 và 2. Vì cả hai bộ đếm đều dương, kiểm tra membership trả về có thể tồn tại.

Nếu hệ thống gọi remove(x) chỉ vì kiểm tra này trả về true:

```text
Trước remove(x):
  C = [1, 2, 1]

x dùng các vị trí [0, 2]

Sau remove(x) sai:
  C = [0, 2, 0]

Kiểm tra a dùng [0, 1] -> false
Kiểm tra b dùng [1, 2] -> false
```

Cả a và b vẫn đang tồn tại, nhưng bộ lọc trả về âm tính cho chúng. False positive của x đã biến thành false negative của a và b.

### 6.1. Kiểm tra bộ đếm dương không bảo vệ được

Một cách cài đặt sai thường làm:

```python
def unsafe_remove(item):
    positions = hashes(item)
    if all(counters[p] > 0 for p in positions):
        for p in positions:
            counters[p] -= 1
```

Điều kiện trên chỉ ngăn giảm một bộ đếm đang bằng 0. Nó không xác minh item đã từng được thêm.

### 6.2. Không thể suy ra danh tính từ bộ đếm tổng hợp

Các bộ đếm đã gộp đóng góp của nhiều phần tử. Không có thông tin nào trong một bộ đếm riêng lẻ cho biết đóng góp đến từ a, b hay x.

Do đó, Counting Bloom filter thuần không thể tự xác minh một yêu cầu xóa tùy ý. Ứng dụng phải có một nguồn sự thật khác, ví dụ:

- Tập hợp chính xác các phần tử đang hoạt động.
- Bảng ID hoặc khóa với multiplicity.
- Cơ sở dữ liệu chính xác đứng sau bộ lọc.
- Nhật ký giao dịch đáng tin cậy ghi nhận lần chèn và lần xóa.

## 7. Phần tử trùng và multiplicity

Giả sử x được thêm hai lần. Mỗi lần thêm tăng các bộ đếm của x một lần. Sau lần xóa đầu tiên, x vẫn còn một lần chèn hoạt động.

Nếu hệ thống chỉ lưu một bit "x đã có" trong sổ theo dõi, nó không thể phân biệt:

- x được thêm một lần.
- x được thêm ba lần.
- Một lần xóa đã xử lý.
- Một lần xóa cần retry.

### 7.1. Dùng số lần tham chiếu

Một sổ theo dõi chính xác có thể lưu:

\[
activeCount[x]=\text{số lần chèn x chưa bị xóa}.
\]

Quy tắc:

- add(x): tăng activeCount[x].
- remove(x): chỉ thực hiện nếu activeCount[x] > 0, rồi giảm một.
- Khi activeCount[x] về 0, x không còn lần chèn hoạt động.

Mỗi lần remove phải giảm đúng một đóng góp hash, không phải xóa toàn bộ các lần chèn của x.

### 7.2. Nếu bộ lọc đại diện cho tập hợp thay vì đa tập?

Một số ứng dụng chỉ muốn biểu diễn membership của tập hợp, không muốn một phần tử được thêm lặp làm tăng multiplicity. Khi đó, lớp bao phải chỉ gọi add khi phần tử chuyển từ absent sang present, và chỉ gọi remove khi chuyển từ present sang absent.

Việc chuyển trạng thái này cần nguồn dữ liệu chính xác. Bloom filter không thể tự quyết định vì câu trả lời dương tính có thể là false positive.

## 8. Va chạm hash và vị trí lặp

Hai phần tử khác nhau có thể dùng chung một hoặc nhiều vị trí hash. Đây là đặc tính bình thường của Bloom filter.

Ngoài ra, với một phần tử, hai hàm hash khác nhau đôi khi có thể tạo cùng vị trí sau phép modulo m.

### 8.1. Vị trí lặp phải được xử lý nhất quán

Giả sử H(x) là [4, 4, 9]. Nếu thuật toán thêm tăng theo từng hàm hash, bộ đếm 4 phải tăng hai lần và bộ đếm 9 tăng một lần.

Khi xóa, phải giảm bộ đếm 4 hai lần và bộ đếm 9 một lần. Nếu khi thêm ta loại vị trí trùng nhưng khi xóa lại đếm cả ba hash, bộ đếm sẽ bị sai.

Có hai cách hợp lệ:

1. Giữ danh sách vị trí có lặp và tăng/giảm theo từng lần xuất hiện.
2. Gộp thành map vị trí → số lần đóng góp rồi cập nhật theo multiplicity.

Không được dùng set để loại trùng ở một phía mà không áp dụng cùng quy tắc ở phía còn lại.

### 8.2. Double hashing

Một cách phổ biến để giảm chi phí tính k hash là:

\[
h_i(x)=(h_1(x)+i\cdot h_2(x))\bmod m.
\]

Đây là kỹ thuật double hashing. Chất lượng phân bố phụ thuộc hash nền, cách chọn m và h2. Nếu m có cấu trúc ước chung bất lợi với h2, dãy vị trí có thể lặp sớm. Cần kiểm tra cấu hình và đo tỷ lệ vị trí phân biệt.

## 9. Underflow: bộ đếm bị giảm quá mức

Underflow xảy ra khi một thao tác giảm làm bộ đếm nhỏ hơn 0. Với bộ đếm unsigned cố định, phép trừ có thể wrap-around về một số rất lớn.

Ví dụ với bộ đếm 4-bit:

\[
0-1\pmod {16}=15.
\]

Một bộ đếm lẽ ra bằng 0 trở thành 15, làm bộ lọc có thể trả dương tính cho rất nhiều phần tử.

### 9.1. Các nguyên nhân

- Xóa một phần tử chưa từng được thêm.
- Xóa cùng một lần chèn hai lần.
- Retry một yêu cầu xóa không có tính idempotent.
- Giảm sai số lần khi vị trí hash bị lặp.
- Hai luồng đồng thời cùng giảm hoặc cập nhật mất đồng bộ.
- Khôi phục từ snapshot không nhất quán giữa bộ đếm và sổ theo dõi.

### 9.2. Guard chống underflow

Implementation nên kiểm tra số đóng góp cần giảm tại từng vị trí trước khi cập nhật. Nếu bộ đếm không đủ, từ chối thao tác và phát cảnh báo.

Tuy nhiên, guard chỉ phát hiện một số lỗi số học. Nó không chứng minh phần tử được yêu cầu xóa thực sự đã được thêm. Ví dụ xóa false positive có thể giảm các bộ đếm đang dương và không gây underflow, nhưng vẫn tạo false negative cho phần tử thật.

## 10. Overflow và saturation

Counting Bloom filter thường dùng bộ đếm nhỏ để tiết kiệm bộ nhớ, chẳng hạn 4-bit hoặc 8-bit. Bộ đếm có giới hạn tối đa.

Với bộ đếm b-bit không dấu:

\[
0\le C[j]\le 2^b-1.
\]

Nếu có quá nhiều đóng góp vào cùng một vị trí, bộ đếm có thể vượt giới hạn.

### 10.1. Wrap-around

Nếu phép cộng vượt giới hạn và quay vòng modulo, một bộ đếm lớn có thể trở thành 0 hoặc một số nhỏ. Điều đó có thể khiến phần tử đang tồn tại bị báo âm tính.

### 10.2. Saturating counter

Một lựa chọn là không tăng quá giá trị cực đại:

\[
C[j]\leftarrow\min(C[j]+1,C_{max}).
\]

Nhưng saturation làm mất thông tin về số đóng góp vượt giới hạn. Nếu sau đó giảm bình thường, bộ đếm có thể về 0 trong khi vẫn còn đóng góp chưa được ghi nhận.

Ví dụ: giá trị thật là 20, bộ đếm 4-bit bão hòa ở 15. Sau 15 lần xóa, bộ đếm về 0 dù vẫn còn 5 đóng góp. Đây là false negative.

### 10.3. Các chính sách an toàn hơn

- Chọn độ rộng bộ đếm đủ lớn dựa trên tải tối đa dự kiến.
- Dùng bảng overflow lưu phần vượt quá giới hạn.
- Dùng cờ sticky overflow: một bộ đếm đã tràn được giữ ở trạng thái luôn dương cho tới khi rebuild. Cách này bảo toàn tính không âm tính giả do tràn nhưng làm tăng false positive.
- Theo dõi counter gần ngưỡng và lên kế hoạch rebuild trước khi tràn.

Không được giả định saturation đơn thuần vẫn cho phép xóa chính xác.

## 11. Cập nhật đồng thời

Một lần thêm hoặc xóa cần cập nhật k bộ đếm. Dù từng phép tăng/giảm riêng lẻ là atomic, toàn bộ nhóm cập nhật vẫn có thể không atomic.

### 11.1. Lost update

Hai luồng cùng đọc bộ đếm bằng 5, mỗi luồng muốn tăng 1. Nếu cả hai cùng ghi 6, kết quả cuối là 6 thay vì 7. Đây là lost update.

Dùng atomic fetch_add/fetch_sub cho từng bộ đếm ngăn lost update tại một vị trí, nhưng chưa bảo đảm toàn bộ k vị trí được cập nhật như một giao dịch.

### 11.2. Reader nhìn thấy cập nhật một phần

Giả sử một lần chèn cần tăng các vị trí [2, 5, 8]. Một truy vấn đồng thời có thể chạy sau khi vị trí 2 đã tăng nhưng trước khi 5 và 8 được cập nhật. Nó có thể nhìn thấy một số bộ đếm bằng 0 và trả âm tính cho phần tử đang được thêm.

Nếu ứng dụng yêu cầu truy vấn tuyến tính hóa (*linearizable*) theo từng thao tác, cần cơ chế đồng bộ để reader không quan sát trạng thái dở dang.

### 11.3. Các lựa chọn

- Khóa toàn bộ filter trong lúc cập nhật và truy vấn.
- Dùng striped locks theo nhóm bộ đếm, kết hợp quy tắc khóa theo thứ tự để tránh deadlock.
- Dùng transaction hoặc versioned snapshot để reader chỉ thấy trạng thái hoàn chỉnh.
- Ghi cập nhật vào delta log rồi áp dụng theo batch có version.

Atomic counter hữu ích, nhưng không tự tạo ra transaction nhiều bộ đếm.

## 12. Crash giữa chừng và retry

Một tiến trình có thể dừng sau khi đã cập nhật một số bộ đếm nhưng chưa cập nhật hết.

### 12.1. Chèn dở dang

Nếu chỉ một phần vị trí được tăng, phần tử mới có thể bị báo âm tính vì các vị trí còn lại vẫn bằng 0.

### 12.2. Xóa dở dang

Nếu chỉ một phần vị trí bị giảm, bộ lọc có trạng thái không tương ứng với tập phần tử đang hoạt động. Một số phần tử khác chia sẻ vị trí có thể bị báo âm tính.

### 12.3. Retry không idempotent

Nếu một yêu cầu add đã cập nhật xong bộ đếm nhưng phản hồi bị mất, client retry có thể tăng bộ đếm lần thứ hai. Nếu một yêu cầu remove được thực hiện hai lần, nó có thể giảm quá mức.

### 12.4. Cách bảo vệ

- Dùng operation ID duy nhất và lưu trạng thái xử lý.
- Ghi write-ahead log trước khi thay đổi bộ đếm.
- Ghi nhận đủ các vị trí và multiplicity của thao tác để rollback hoặc replay.
- Commit bộ đếm và sổ theo dõi trong cùng transaction nếu hệ lưu trữ hỗ trợ.
- Khi phát hiện trạng thái không nhất quán, rebuild từ nguồn dữ liệu chính xác thay vì đoán bộ đếm cần sửa.

## 13. Hash seed, chuẩn hóa khóa và phiên bản cấu hình

Một Counting Bloom filter chỉ hoạt động đúng nếu cùng một phần tử luôn được ánh xạ tới cùng các vị trí trong suốt vòng đời của bộ lọc.

Các thông tin phải giữ nhất quán:

- Kích thước m.
- Số hàm hash k.
- Thuật toán hash.
- Seed hoặc secret key.
- Quy tắc chuẩn hóa dữ liệu.
- Encoding byte.
- Quy tắc xử lý vị trí trùng.

Nếu thay seed hoặc thuật toán hash mà vẫn giữ nguyên bộ đếm cũ, truy vấn sẽ đọc các vị trí khác và có thể trả false negative.

### 13.1. Chuẩn hóa dữ liệu

Ví dụ chuỗi "Cafe" và "cafe" có thể được xem là cùng khóa hoặc hai khóa khác nhau tùy ứng dụng. Nếu lúc add dùng lowercase nhưng lúc query không lowercase, bộ lọc sẽ không nhất quán.

Nên có một hàm canonicalize dùng chung cho add, query và remove.

### 13.2. Đổi cấu hình

Khi thay m, k hoặc hash seed:

1. Tạo filter mới với cấu hình mới.
2. Duyệt nguồn dữ liệu chính xác đang hoạt động.
3. Thêm lại từng phần tử và multiplicity cần thiết.
4. Xác minh kết quả.
5. Chuyển reader sang filter mới.
6. Loại filter cũ sau khi không còn reader sử dụng.

Không thể chỉ đổi cấu hình hash rồi tiếp tục đọc bộ đếm cũ.

## 14. Cài đặt Python tham chiếu

Ví dụ sau dùng bộ đếm số nguyên không giới hạn của Python để tập trung vào logic. Nó cũng lưu một Counter chính xác theo khóa để xác minh xóa và multiplicity.

Sổ theo dõi này làm tăng bộ nhớ lên O(n) theo số khóa phân biệt đang hoạt động. Trong hệ thống thực, nguồn xác minh có thể là database hoặc registry chính xác đã tồn tại; không nên coi sổ này là miễn phí.

Implementation giả định khóa là chuỗi UTF-8 đã được chuẩn hóa ở phía gọi. Hash được domain-separate theo chỉ số hàm bằng cách đưa i vào đầu vào BLAKE2b. Danh sách vị trí có thể chứa phần tử trùng và được giữ nguyên multiplicity.

```python
from collections import Counter
import hashlib


class CountingBloomFilter:
    def __init__(self, m, k):
        if m <= 0:
            raise ValueError("m must be positive")
        if k <= 0:
            raise ValueError("k must be positive")

        self.m = m
        self.k = k
        self.counters = [0] * m

        # Sổ chính xác để chỉ xóa các lần chèn thực sự đang hoạt động.
        # Đây là phần minh họa tính đúng đắn, không phải bộ nhớ miễn phí.
        self.active_counts = Counter()

    def _positions(self, item):
        if not isinstance(item, str):
            raise TypeError("item must be a normalized string")

        data = item.encode("utf-8")
        positions = []

        for i in range(self.k):
            payload = i.to_bytes(4, "big") + data
            digest = hashlib.blake2b(payload, digest_size=8).digest()
            positions.append(int.from_bytes(digest, "big") % self.m)

        return positions

    def add(self, item):
        positions = self._positions(item)

        # Giữ cả vị trí trùng: mỗi hash occurrence là một đóng góp.
        for position in positions:
            self.counters[position] += 1

        self.active_counts[item] += 1

    def might_contain(self, item):
        positions = self._positions(item)
        return all(self.counters[position] > 0 for position in positions)

    def remove(self, item):
        # Membership dương tính không đủ để chứng minh item đã được thêm.
        if self.active_counts.get(item, 0) == 0:
            return False

        positions = self._positions(item)
        needed = Counter(positions)

        # Kiểm tra đủ multiplicity ở từng vị trí trước khi sửa bất kỳ ô nào.
        for position, amount in needed.items():
            if self.counters[position] < amount:
                raise RuntimeError("counter invariant is corrupted")

        for position, amount in needed.items():
            self.counters[position] -= amount

        self.active_counts[item] -= 1
        if self.active_counts[item] == 0:
            del self.active_counts[item]

        return True

    def exact_active_count(self, item):
        # Chỉ dùng cho ví dụ và kiểm tra; không phải truy vấn Bloom.
        return self.active_counts.get(item, 0)


cbf = CountingBloomFilter(m=100, k=4)
cbf.add("alpha")
cbf.add("beta")
cbf.add("alpha")

assert cbf.might_contain("alpha")
assert cbf.exact_active_count("alpha") == 2

assert cbf.remove("alpha")
assert cbf.exact_active_count("alpha") == 1
assert cbf.might_contain("alpha")

assert cbf.remove("alpha")
assert cbf.exact_active_count("alpha") == 0
assert not cbf.remove("alpha")

assert cbf.might_contain("beta")
```

### 14.1. Vì sao remove dùng Counter(positions)?

Nếu hai hàm hash tạo cùng vị trí, ví dụ [4,4,9], một lần add tăng bộ đếm 4 hai lần. Khi remove, cần giảm đúng hai lần tại 4. Counter(positions) giúp kiểm tra và trừ theo multiplicity.

### 14.2. Vì sao cần active_counts?

Nếu item chưa từng được thêm nhưng tình cờ có tất cả bộ đếm dương, might_contain vẫn có thể trả true. active_counts mới là nguồn xác nhận chính xác trong ví dụ này.

### 14.3. Giới hạn của implementation

- Không hỗ trợ cập nhật đồng thời; cần khóa hoặc giao thức đồng bộ bên ngoài.
- Bộ đếm Python không tràn nhưng không đại diện cho bộ đếm 4-bit/8-bit trong hệ thống tiết kiệm bộ nhớ.
- Sổ active_counts tiêu tốn bộ nhớ tỷ lệ với số khóa phân biệt.
- Chưa triển khai write-ahead log hoặc phục hồi crash.
- Không hỗ trợ đổi hash seed/config trên dữ liệu đang tồn tại.

Đây là implementation tham chiếu để học bất biến và rủi ro xóa, không phải thư viện production hoàn chỉnh.

## 15. Ví dụ lỗi: membership dương tính nhưng xóa không an toàn

Ta mô phỏng trực tiếp ba bộ đếm:

```python
counters = [1, 2, 1]

positions_a = [0, 1]
positions_b = [1, 2]
positions_absent_x = [0, 2]

assert all(counters[p] > 0 for p in positions_absent_x)

# Lỗi: x chưa từng được thêm nhưng bị xóa chỉ vì membership dương tính.
for p in positions_absent_x:
    counters[p] -= 1

assert counters == [0, 2, 0]
assert not all(counters[p] > 0 for p in positions_a)
assert not all(counters[p] > 0 for p in positions_b)
```

Hai phần tử thật a và b đều bị báo không tồn tại sau thao tác sai. Ví dụ này cho thấy kiểm tra chống underflow không thay thế được xác minh danh tính.

## 16. Phân tích bộ nhớ và xác suất

Counting Bloom filter dùng m bộ đếm thay vì m bit. Nếu mỗi bộ đếm có b bit, phần bộ nhớ chính là:

\[
M=m\cdot b\text{ bit}.
\]

Với cùng mục tiêu false positive p và n khóa phân biệt đang hoạt động, xấp xỉ:

\[
\frac{m}{n}\approx-\frac{\ln p}{(\ln 2)^2}
\]

và:

\[
k\approx\frac{m}{n}\ln 2.
\]

### 16.1. Ví dụ với false positive 1%

Với p = 0,01:

- m/n xấp xỉ 9,59 bộ đếm cho mỗi khóa phân biệt.
- k xấp xỉ 6,64, thường chọn 7.
- Nếu mỗi bộ đếm dùng 4 bit, bộ nhớ bộ đếm xấp xỉ 38,4 bit cho mỗi khóa.

Với một triệu khóa phân biệt, ước lượng này tương đương khoảng 4,8 MB thập phân cho mảng bộ đếm 4-bit, chưa tính metadata, căn chỉnh và cấu trúc overflow.

Bloom filter chuẩn với cùng p cần khoảng 9,6 bit mỗi khóa, tức xấp xỉ 1,2 MB cho một triệu khóa. Counting Bloom filter tốn thêm bộ nhớ để hỗ trợ xóa.

### 16.2. Phần tử trùng ảnh hưởng ra sao?

Về occupancy và false positive, số khóa phân biệt đang hoạt động là đại lượng quan trọng: chèn cùng một khóa nhiều lần không tạo thêm vị trí hash mới.

Nhưng multiplicity vẫn làm giá trị bộ đếm tăng. Vì vậy, phần tử trùng có thể làm một số bộ đếm tiến gần giới hạn nhanh hơn dù xác suất false positive do số khóa phân biệt không tăng tương ứng.

### 16.3. Chọn độ rộng counter

Độ rộng b phải dựa trên tải đóng góp lớn nhất có thể dồn vào một vị trí, không chỉ dựa trên số khóa trung bình. Hash skew, khóa lặp và vị trí hash lặp đều có thể làm một số bộ đếm cao hơn kỳ vọng.

Nên đo histogram bộ đếm, tỷ lệ bộ đếm gần max và số lần overflow. Nếu cần bảo đảm không false negative, không được để counter âm thầm wrap hoặc saturation rồi tiếp tục giảm như thể giá trị chính xác.

### 16.4. Độ phức tạp thao tác

Gọi k là số vị trí hash, m là số bộ đếm và n là số khóa phân biệt đang hoạt động:

| Thao tác | Thời gian | Ghi chú |
| --- | ---: | --- |
| add(x) | O(k) | Tính k vị trí và tăng các đóng góp |
| might_contain(x) | O(k) | Kiểm tra k bộ đếm |
| remove(x) | O(k) | Có thêm bước xác minh chính xác |
| Bộ đếm | O(m) bộ nhớ | m counter, mỗi counter b bit |
| Exact active-count registry | O(n) bộ nhớ | Lưu khóa và multiplicity |

Nếu dùng map vị trí để gộp các hash index lặp, việc tạo map tốn O(k) thời gian và O(k) bộ nhớ tạm. Với registry dùng hash table, tra cứu khóa có thời gian kỳ vọng O(1), nhưng vẫn cần tính chi phí lưu khóa, ID hoặc operation log. Counting Bloom filter chỉ giữ được ưu thế bộ nhớ khi nguồn xác minh chính xác đã tồn tại vì mục đích khác hoặc được quản lý riêng theo một trade-off chấp nhận được.

Các bậc O(k) ở bảng trên tính số lần truy cập bộ đếm và giả định chi phí tính mỗi hash là hằng số. Với khóa dài L byte và implementation phải đọc toàn bộ khóa để tính từng digest, chi phí hash có thể là O(kL); có thể giảm hằng số bằng double hashing nhưng vẫn phải xử lý nội dung khóa ít nhất một lần.

## 17. Counting Bloom filter so với các lựa chọn khác

| Cấu trúc | False positive | False negative do cấu trúc | Xóa |
| --- | --- | --- | --- |
| Bloom filter chuẩn | Có | Không nếu chỉ thêm và hash nhất quán | Không hỗ trợ trực tiếp |
| Counting Bloom filter | Có | Có thể xảy ra nếu xóa/cập nhật sai | Có, nếu xác minh lần chèn và giữ bộ đếm đúng |
| Hash set chính xác | Không | Không do xác suất | Có |
| Cuckoo filter | Có | Có thể xảy ra nếu xóa nhầm fingerprint/cấu hình sai | Hỗ trợ xóa theo fingerprint |
| Database/index chính xác | Không do Bloom | Phụ thuộc tính đúng đắn hệ lưu trữ | Có |

### 17.1. Khi nào Counting Bloom filter phù hợp?

- Tập dữ liệu lớn, cần membership gần đúng.
- Có nhu cầu xóa phần tử.
- Có nguồn dữ liệu chính xác để xác minh thao tác xóa.
- Chấp nhận false positive nhưng không chấp nhận false negative do lỗi cập nhật.
- Có thể quản lý counter width, đồng bộ và rebuild.

### 17.2. Khi nào không nên dùng?

- Không có cách xác minh một lần chèn trước khi xóa.
- Xóa tùy ý dựa trên kết quả membership của chính bộ lọc.
- Cần tính đúng đắn tuyệt đối nhưng không có nguồn dữ liệu chính xác.
- Tải cập nhật đồng thời cao mà không có cơ chế giao dịch.
- Bộ đếm nhỏ có nguy cơ tràn nhưng không có overflow strategy.

Nếu không cần xóa, Bloom filter chuẩn thường đơn giản và tiết kiệm bộ nhớ hơn. Nếu cần xóa nhưng có thể lưu fingerprint và chấp nhận trade-off tương ứng, có thể đánh giá Cuckoo filter; nó cũng cần API xóa được thiết kế cẩn thận.

## 18. Quy trình cập nhật an toàn

Một API production nên phân biệt rõ:

- add(item): ghi nhận một lần chèn mới.
- might_contain(item): truy vấn gần đúng.
- remove(item): xóa một lần chèn đã được xác minh.

Không nên để remove gọi might_contain rồi coi kết quả true là đủ điều kiện xóa.

### 18.1. Quy trình remove

1. Xác minh item đang hoạt động bằng nguồn dữ liệu chính xác.
2. Xác định multiplicity hoặc ID của lần chèn cần xóa.
3. Tính đúng vị trí hash và số lần mỗi vị trí xuất hiện.
4. Kiểm tra bộ đếm đủ lớn cho toàn bộ đóng góp cần giảm.
5. Áp dụng cập nhật theo transaction hoặc cơ chế có thể phục hồi.
6. Đánh dấu lần xóa đã commit để retry không thực hiện lần hai.
7. Ghi metric và phát hiện trạng thái bất thường.

### 18.2. Khi không có exact membership store

Nếu hệ thống không có nguồn xác minh chính xác, có ba hướng:

- Không hỗ trợ remove; dùng Bloom filter chuẩn hoặc rebuild theo snapshot.
- Thêm registry chính xác cho các phần tử có thể bị xóa.
- Thay cấu trúc bằng một bộ lọc khác có semantics phù hợp và vẫn đánh giá rủi ro collision khi xóa.

Không có phép kiểm tra nội bộ nào trên các bộ đếm tổng hợp có thể chứng minh một khóa đã được thêm.

## 19. Theo dõi và kiểm tra bất biến

Các metric hữu ích:

| Metric | Mục đích |
| --- | --- |
| Counter zero ratio | Tỷ lệ vị trí chưa có đóng góp |
| Counter histogram | Phân bố giá trị bộ đếm |
| Near-overflow count | Số bộ đếm gần giới hạn |
| Overflow events | Số lần chạm ngưỡng hoặc dùng overflow table |
| Underflow attempts | Số thao tác bị từ chối vì thiếu đóng góp |
| False-positive estimate | Ước lượng tỷ lệ dương tính giả |
| Active key count | Số khóa phân biệt đang hoạt động từ nguồn chính xác |
| Add/remove operations | Đối chiếu tổng thao tác và nhật ký |
| Rebuild count | Tần suất tái tạo bộ lọc |

### 19.1. Kiểm tra đối chiếu

Trong môi trường kiểm thử, duy trì một tập chính xác S. Sau mỗi chuỗi thao tác:

- Với mọi x trong S, filter phải trả might_contain(x) = true.
- Với x không thuộc S, filter có thể trả true hoặc false.
- Sau khi remove hợp lệ, nếu x không còn multiplicity, bộ lọc không được bắt buộc trả true; false positive vẫn có thể xảy ra do phần tử khác.
- Mọi counter phải không âm và khớp số đóng góp hash được tính lại từ S cùng multiplicity.

Kiểm tra bộ đếm bằng cách tái tính từ tập chính xác là cách mạnh để phát hiện lost update, remove lặp hoặc sai multiplicity.

### 19.2. Property-based testing

Có thể tạo ngẫu nhiên chuỗi add/remove/query, duy trì Counter chính xác làm oracle và sau mỗi thao tác kiểm tra:

1. Counter không âm.
2. Bộ đếm khớp phép tính lại từ các lần chèn đang hoạt động.
3. Không có false negative cho khóa còn hoạt động.
4. Remove khóa không hoạt động không làm thay đổi bộ lọc.
5. Add/remove lặp được xử lý theo multiplicity đã định nghĩa.

Với bộ lọc fixed-width, bổ sung kiểm thử tại ngưỡng 0, max-1, max và overflow.

## 20. Lỗi thường gặp

### Lỗi 1 — Xóa chỉ vì might_contain trả true

Dương tính có thể là false positive. Cần nguồn xác minh chính xác trước khi giảm counter.

### Lỗi 2 — Nghĩ mỗi counter thuộc về một phần tử

Một counter có thể chứa đóng góp của rất nhiều phần tử. Bộ lọc không lưu danh tính các phần tử đó.

### Lỗi 3 — Bỏ qua duplicate insert

Chèn một khóa nhiều lần tạo multiplicity. Một lần remove chỉ nên đảo một lần add.

### Lỗi 4 — Dùng set cho vị trí hash

Nếu add đếm vị trí lặp nhưng remove loại trùng, hoặc ngược lại, bộ đếm sẽ lệch. Giữ cùng semantics ở cả hai phía.

### Lỗi 5 — Chỉ guard counter > 0

Điều kiện này không bảo đảm đủ multiplicity khi vị trí lặp, và cũng không chứng minh item đã được chèn.

### Lỗi 6 — Cho phép unsigned underflow

Wrap-around có thể biến 0 thành giá trị lớn và làm membership sai. Dùng checked decrement.

### Lỗi 7 — Saturation rồi vẫn decrement bình thường

Saturation làm mất thông tin về số đóng góp vượt ngưỡng. Cần overflow table, sticky policy hoặc rebuild.

### Lỗi 8 — Cho rằng atomic counter là atomic filter

Một thao tác cập nhật k bộ đếm là một nhóm thay đổi. Reader có thể thấy trạng thái dở dang nếu không có đồng bộ.

### Lỗi 9 — Retry add/remove mà không có operation ID

Retry có thể tăng hoặc giảm nhiều lần. Cần idempotency key hoặc log giao dịch.

### Lỗi 10 — Đổi hash seed nhưng giữ counter cũ

Các vị trí mới không tương ứng bộ đếm cũ. Phải rebuild từ nguồn chính xác.

### Lỗi 11 — Chỉ kiểm tra membership mà không đối chiếu counter

False positive vốn là hành vi hợp lệ. Cần kiểm tra bất biến bộ đếm với oracle chính xác trong kiểm thử.

### Lỗi 12 — Không phân biệt false positive và false negative

False positive làm kiểm tra tốn thêm công việc; false negative có thể khiến hệ thống bỏ qua một phần tử thực sự tồn tại. Xóa sai có thể biến một bộ lọc vốn chỉ có false positive thành bộ lọc có false negative.

## 21. Bài tập tự kiểm tra

**Bài 1 — Cấu trúc.** Counting Bloom filter thay bit bằng loại dữ liệu nào và vì sao?

**Bài 2 — Membership.** Nếu tất cả counter tại các vị trí hash đều dương, ta có thể kết luận điều gì?

**Bài 3 — Bất biến.** Viết ý nghĩa của C[j] sau một chuỗi add/remove hợp lệ.

**Bài 4 — Xóa false positive.** Vì sao kiểm tra mọi counter > 0 trước khi remove vẫn có thể tạo false negative cho phần tử khác?

**Bài 5 — Phần tử trùng.** Nếu x được add hai lần, remove một lần thì trạng thái multiplicity đúng của x là bao nhiêu?

**Bài 6 — Vị trí lặp.** Nếu H(x) = [4,4,9], một lần add phải thay đổi các counter như thế nào?

**Bài 7 — Underflow.** Bộ đếm unsigned 4-bit bị giảm từ 0 có thể trở thành giá trị nào theo modulo 16?

**Bài 8 — Saturation.** Vì sao counter bão hòa ở 15 không thể giảm chính xác sau khi giá trị thật từng vượt 15?

**Bài 9 — Đồng thời.** Atomic fetch_add cho từng counter có bảo đảm reader không thấy một lần add dở dang không?

**Bài 10 — Retry.** Vì sao operation ID hữu ích khi client không biết yêu cầu add đã commit hay chưa?

**Bài 11 — Hash version.** Điều gì xảy ra nếu đổi seed hash mà giữ nguyên counter array?

**Bài 12 — Thiết kế.** Nếu ứng dụng cần xóa nhưng không có tập chính xác hoặc nhật ký lần chèn, nên thay đổi API/chọn cấu trúc thế nào?

### Gợi ý đáp án chọn lọc

- **Bài 1:** Dùng m bộ đếm để ghi số đóng góp hash, nhờ đó có thể giảm đóng góp khi xóa một lần chèn hợp lệ.
- **Bài 2:** Chỉ kết luận phần tử có thể tồn tại; vẫn có thể là false positive.
- **Bài 3:** C[j] bằng tổng số lần các lần chèn đang hoạt động có một hàm hash ánh xạ tới j.
- **Bài 4:** Một khóa chưa từng thêm có thể va chạm với các counter dương; giảm chúng có thể đưa counter dùng chung về 0.
- **Bài 5:** Còn một lần chèn đang hoạt động.
- **Bài 6:** Tăng counter 4 hai lần và counter 9 một lần; remove phải giảm đúng như vậy.
- **Bài 7:** 15, vì 0-1 modulo 16 bằng 15.
- **Bài 8:** Bộ đếm đã mất thông tin về số đóng góp vượt 15; giảm từ giá trị bão hòa có thể về 0 quá sớm.
- **Bài 9:** Không. Reader vẫn có thể quan sát một số counter đã tăng và các counter khác chưa tăng.
- **Bài 10:** Để retry cùng một thao tác không tạo thêm một lần tăng ngoài ý muốn.
- **Bài 11:** Query tính vị trí khác với lúc add và có thể trả false negative.
- **Bài 12:** Không cho phép remove chỉ dựa trên membership; dùng nguồn xác minh chính xác, registry multiplicity hoặc chọn filter không hỗ trợ xóa.

## 22. Ghi nhớ

Counting Bloom filter thay mảng bit bằng bộ đếm để hỗ trợ xóa các lần chèn đã được xác minh. Mỗi counter phải bằng tổng đóng góp hash còn hoạt động tại vị trí đó. Kiểm tra mọi counter dương chỉ cho biết phần tử có thể tồn tại; false positive không phải bằng chứng để xóa. Remove sai có thể giảm counter dùng chung và tạo false negative cho phần tử thật. Cần quản lý multiplicity, vị trí hash lặp, underflow, overflow, saturation, đồng thời, crash và retry. Muốn xóa an toàn phải có nguồn dữ liệu chính xác hoặc nhật ký lần chèn; các cập nhật nhiều counter cần transaction hay cơ chế phục hồi phù hợp. Hãy coi bất biến counter là điều kiện đúng đắn cốt lõi và kiểm tra nó bằng một oracle chính xác trong kiểm thử.
