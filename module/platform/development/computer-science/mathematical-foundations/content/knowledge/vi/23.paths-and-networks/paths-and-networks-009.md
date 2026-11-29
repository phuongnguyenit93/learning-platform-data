# Mạng luồng, sức chứa và điều kiện bảo toàn luồng

Một hệ thống vận chuyển có thể có nhiều tuyến đường, nhưng không phải tuyến nào cũng chở được cùng một lượng hàng. Một mạng truyền dữ liệu có thể có nhiều đường đi từ nơi gửi đến nơi nhận, nhưng lượng dữ liệu đi qua một bộ định tuyến vẫn phải được cân bằng: dữ liệu không tự sinh ra hoặc biến mất tại đó.

**Mạng luồng** kết hợp hai ý tưởng này thành một mô hình toán học:

- **Sức chứa** giới hạn lượng có thể đi qua mỗi liên kết.
- **Bảo toàn luồng** ràng buộc lượng đi vào và đi ra tại các đỉnh trung gian.

Bài học xây dựng mô hình, kiểm tra một luồng có hợp lệ hay không, và giải thích vì sao cộng sức chứa của vài cạnh chưa đủ để xác định khả năng truyền tải của toàn mạng. Các công thức cũng tạo nền tảng để lập luận về tính đúng đắn của thuật toán luồng.

## 1. Từ tình huống thực tế đến đồ thị có hướng

Xét một mạng vận chuyển hàng từ kho nguồn đến điểm nhận. Mỗi tuyến có thể chuyển một lượng hàng tối đa trong một giờ. Ta mô hình hóa bằng đồ thị có hướng hữu hạn

\[
G=(V,E),
\]

trong đó:

- \(V\) là tập các địa điểm hoặc nút xử lý.
- \(E\subseteq V\times V\) là tập các cung có hướng.
- \(s\in V\) là **nguồn**.
- \(t\in V\), \(t\ne s\), là **đích**.
- \(c(u,v)\ge0\) là **sức chứa**, hay dung lượng, của cung \((u,v)\in E\).

Trong bài, sức chứa là các số hữu hạn. Ta xét đồ thị không có khuyên và không có nhiều cung trùng cùng một cặp đầu mút có thứ tự. Hai cung \((u,v)\) và \((v,u)\) có thể cùng tồn tại; chúng là hai liên kết có hướng khác nhau.

Để phần đầu dễ theo dõi, ta dùng dạng mạng thông dụng: **không có cung đi vào nguồn và không có cung đi ra khỏi đích**. Phần sau sẽ giải thích công thức tổng quát khi bỏ giả thiết này.

### 1.1. Chiều của cung là một phần của mô hình

Một cung \(u\to v\) cho phép truyền từ \(u\) sang \(v\). Nó không tự động cho phép truyền theo chiều ngược lại.

Nếu một kết nối có thể truyền hai chiều độc lập, có thể biểu diễn bằng hai cung riêng. Nếu hai chiều phải chia sẻ chung một sức chứa vật lý, hai cung độc lập với cùng giới hạn chưa mô tả đầy đủ sự chia sẻ đó; cần thêm ràng buộc hoặc một mô hình thích hợp hơn.

### 1.2. Mọi đại lượng phải dùng đơn vị nhất quán

Ví dụ:

| Bài toán | Đơn vị sức chứa và luồng |
|---|---|
| Truyền dữ liệu | megabit mỗi giây |
| Vận chuyển hàng | kiện hàng mỗi giờ |
| Hệ thống đường ống | lít mỗi phút |
| Phân bổ công việc trong một kỳ | số tác vụ trong kỳ |

Không được cộng trực tiếp một lượng tính theo phút với một lượng tính theo giờ. Mỗi cung phải sử dụng cùng đơn vị và cùng khoảng thời gian mô hình hóa.

Nếu luồng biểu diễn tốc độ, mô hình đang mô tả một trạng thái vận hành ổn định. Nó chưa thể hiện thời gian di chuyển, độ trễ hoặc lượng tích trữ thay đổi theo thời gian.

## 2. Luồng là một phép gán trên các cung

Một **luồng** là hàm

\[
f:E\to\mathbb{R}_{\ge0},
\]

trong đó \(f(u,v)\) là lượng thực sự được truyền trên cung \((u,v)\).

Sức chứa và luồng có vai trò khác nhau:

\[
\text{sức chứa: khả năng tối đa},
\qquad
\text{luồng: lượng đang sử dụng}.
\]

Ví dụ, nếu tuyến \(a\to b\) chuyển được tối đa \(8\) kiện/giờ và hiện chuyển \(5\) kiện/giờ thì

\[
c(a,b)=8,\qquad f(a,b)=5.
\]

Nhãn dạng \(5/8\) trên cung thường được đọc là “luồng bằng 5, sức chứa bằng 8”. Cần ghi rõ quy ước này để tránh nhầm với một phân số hoặc với nhãn sức chứa đơn thuần.

Một phép gán số lên các cung chưa chắc là luồng hợp lệ. Nó phải thỏa mãn đồng thời ràng buộc sức chứa và điều kiện bảo toàn.

## 3. Ràng buộc sức chứa

Với mọi cung \((u,v)\in E\), yêu cầu

\[
\boxed{0\le f(u,v)\le c(u,v).}
\]

Hai phía của bất đẳng thức đều có ý nghĩa:

- \(f(u,v)\ge0\): không truyền một lượng âm trên cung đang xét.
- \(f(u,v)\le c(u,v)\): không dùng quá khả năng của cung.

Trong quy ước này, muốn truyền theo chiều ngược lại phải sử dụng cung ngược nếu cung đó có trong mô hình. Không biểu diễn bằng cách đặt \(f(u,v)<0\).

### 3.1. Cung bão hòa và phần sức chứa chưa dùng

Cung \((u,v)\) **bão hòa** khi

\[
f(u,v)=c(u,v).
\]

Phần sức chứa còn chưa sử dụng theo chiều đó là

\[
c(u,v)-f(u,v).
\]

Nếu \(f(u,v)=0\), cung chưa được sử dụng; nếu \(c(u,v)=0\), mọi luồng hợp lệ đều phải gán \(f(u,v)=0\).

Một cung còn sức chứa không có nghĩa toàn mạng có thể truyền thêm. Có thể không còn đường tiếp tục từ đầu ra của nó đến đích, hoặc một ràng buộc ở nơi khác đã chặn toàn bộ khả năng tăng luồng.

### 3.2. Ràng buộc trên cung chưa đủ

Xét hai cung

\[
s\xrightarrow{10}a\xrightarrow{10}t.
\]

Phép gán \(f(s,a)=8\), \(f(a,t)=5\) không vi phạm sức chứa. Tuy nhiên, nó để lại \(3\) đơn vị tại \(a\) trong mỗi đơn vị thời gian. Nếu \(a\) chỉ là nút trung chuyển không tích trữ, phép gán này không hợp lệ.

Đó là lý do cần điều kiện bảo toàn luồng.

## 4. Điều kiện bảo toàn tại đỉnh trung gian

Đặt

\[
\operatorname{in}_f(v)
=
\sum_{u:(u,v)\in E}f(u,v),
\]

\[
\operatorname{out}_f(v)
=
\sum_{w:(v,w)\in E}f(v,w).
\]

Đây lần lượt là tổng luồng đi vào và tổng luồng đi ra khỏi \(v\).

Với mọi đỉnh trung gian \(v\in V\setminus\{s,t\}\), yêu cầu

\[
\boxed{
\operatorname{in}_f(v)=\operatorname{out}_f(v).
}
\]

Tương đương:

\[
\sum_{u:(u,v)\in E}f(u,v)
-
\sum_{w:(v,w)\in E}f(v,w)
=0.
\]

Đỉnh trung gian không tự tạo thêm, tiêu thụ hoặc tích lũy lượng đang được mô hình hóa.

### 4.1. Bảo toàn tổng, không bảo toàn từng cặp cung

Nếu \(v\) nhận \(4\) đơn vị từ \(a\) và \(3\) đơn vị từ \(b\), nó có thể gửi \(2\) đơn vị tới \(x\) và \(5\) đơn vị tới \(y\). Tổng vào và tổng ra đều bằng \(7\).

Không cần mỗi cung vào phải tương ứng với một cung ra cùng lượng. Luồng có thể được gộp hoặc chia tại đỉnh trung gian.

### 4.2. Nguồn và đích là hai ngoại lệ có chủ đích

Nguồn cung cấp lượng cần chuyển; đích nhận lượng đó. Vì vậy không áp dụng phương trình tổng vào bằng tổng ra cho \(s,t\).

Trong dạng mạng không có cung vào \(s\) và không có cung ra \(t\):

- Nguồn có tổng luồng vào bằng \(0\), tổng luồng ra là lượng gửi.
- Đích có tổng luồng ra bằng \(0\), tổng luồng vào là lượng nhận.

Nếu bắt buộc bảo toàn cả ở nguồn, một nguồn không có cung vào chỉ có thể gửi \(0\). Khi đó ta đã vô tình loại bỏ mục tiêu vận chuyển từ mô hình.

## 5. Luồng khả thi và giá trị của luồng

Một luồng **khả thi**, hay hợp lệ, là phép gán \(f\) thỏa mãn:

1. \(0\le f(u,v)\le c(u,v)\) với mọi cung.
2. Tổng vào bằng tổng ra tại mọi đỉnh ngoài \(s,t\).

Trong dạng mạng đang xét, **giá trị luồng** là tổng lượng được gửi khỏi nguồn:

\[
\boxed{|f|=\sum_{v:(s,v)\in E}f(s,v).}
\]

Bảo toàn ở các đỉnh trung gian bảo đảm nó cũng bằng tổng lượng đến đích:

\[
|f|=\sum_{u:(u,t)\in E}f(u,t).
\]

Ký hiệu \(|f|\) là giá trị của luồng; nó không phải số cung có luồng dương và không phải tổng luồng trên mọi cung.

### 5.1. Vì sao lượng gửi bằng lượng nhận?

Đặt độ lệch tại đỉnh \(v\) là

\[
b_f(v)=\operatorname{out}_f(v)-\operatorname{in}_f(v).
\]

Cộng trên mọi đỉnh:

\[
\sum_{v\in V}b_f(v)=0.
\]

Mỗi cung \((u,v)\) xuất hiện đúng hai lần: một lần với dấu cộng ở \(u\), một lần với dấu trừ ở \(v\). Hai đóng góp triệt tiêu nhau.

Mọi đỉnh trung gian có độ lệch bằng \(0\), nên

\[
b_f(s)+b_f(t)=0.
\]

Do nguồn không có cung vào và đích không có cung ra, ta có tổng ra ở nguồn bằng tổng vào ở đích.

Đây là một mẫu chứng minh quan trọng: cộng các phương trình cục bộ để suy ra một bất biến toàn cục.

### 5.2. Luồng bằng không luôn khả thi

Nếu mọi sức chứa đều không âm thì phép gán

\[
f(u,v)=0\qquad\forall (u,v)\in E
\]

thỏa mãn mọi ràng buộc. Điều này cung cấp một nghiệm khởi đầu đơn giản cho nhiều thuật toán.

Nó không bảo đảm có thể gửi lượng dương. Muốn có giá trị dương, phải có ít nhất một đường từ \(s\) đến \(t\) mà mọi cung trên đó có sức chứa dương.

## 6. Ví dụ đầy đủ: kiểm tra một luồng giá trị 11

Cho mạng có các cung và sức chứa:

| Cung | Sức chứa \(c\) | Luồng đề xuất \(f\) |
|---|---:|---:|
| \(s\to a\) | 8 | 7 |
| \(s\to b\) | 5 | 4 |
| \(a\to b\) | 3 | 2 |
| \(a\to t\) | 5 | 5 |
| \(b\to t\) | 7 | 6 |

```mermaid
graph LR
    s((s)) -->|7/8| a((a))
    s -->|4/5| b((b))
    a -->|2/3| b
    a -->|5/5| t((t))
    b -->|6/7| t
```

Nhãn trên mỗi cung là \(f/c\).

### 6.1. Kiểm tra sức chứa

Ta có

\[
7\le8,\quad4\le5,\quad2\le3,\quad5\le5,\quad6\le7.
\]

Tất cả giá trị đều không âm. Do đó mọi cung thỏa mãn ràng buộc sức chứa. Cung \(a\to t\) đang bão hòa.

### 6.2. Kiểm tra bảo toàn

Tại \(a\):

\[
\operatorname{in}_f(a)=7,
\qquad
\operatorname{out}_f(a)=2+5=7.
\]

Tại \(b\):

\[
\operatorname{in}_f(b)=4+2=6,
\qquad
\operatorname{out}_f(b)=6.
\]

Cả hai đỉnh trung gian đều bảo toàn luồng.

### 6.3. Tính giá trị

Tại nguồn:

\[
|f|=7+4=11.
\]

Tại đích:

\[
5+6=11.
\]

Hai cách tính nhất quán. Luồng đề xuất khả thi và có giá trị \(11\).

### 6.4. Vì sao không cộng mọi nhãn luồng?

Tổng luồng trên mọi cung là

\[
7+4+2+5+6=24.
\]

Giá trị này đếm lại cùng một lượng khi nó đi qua nhiều chặng. Chẳng hạn, lượng đi theo \(s\to a\to b\to t\) được tính ở ba cung, nhưng chỉ được gửi một lần từ nguồn.

Vì vậy tổng tất cả \(f(u,v)\) không phải thông lượng từ \(s\) đến \(t\).

## 7. Chẩn đoán một phép gán không hợp lệ

Giữ nguyên mạng trên, nhưng thay luồng \(a\to b\) từ \(2\) thành \(3\), còn mọi cung khác giữ nguyên.

Sức chứa vẫn được tôn trọng, vì \(3\le c(a,b)=3\). Tuy nhiên:

| Đỉnh | Tổng vào | Tổng ra | Kết luận |
|---|---:|---:|---|
| \(a\) | 7 | \(3+5=8\) | Đi ra nhiều hơn đi vào 1 |
| \(b\) | \(4+3=7\) | 6 | Đi vào nhiều hơn đi ra 1 |

Phép gán này không phải luồng khả thi.

Đáng chú ý, tổng ra khỏi nguồn vẫn bằng tổng vào đích, đều là \(11\). Chỉ kiểm tra hai tổng này sẽ bỏ sót lỗi ở giữa mạng. Điều kiện toàn cục là hệ quả cần thiết, nhưng không thay thế được các điều kiện bảo toàn tại từng đỉnh.

Để sửa phép gán, phải điều chỉnh những cung liên quan sao cho tất cả phương trình cùng đúng. Không thể tùy ý tăng một cung ở giữa mạng mà bỏ qua đầu vào và đầu ra của hai đầu mút.

## 8. Một luồng có thể được chia theo nhiều đường

Luồng hợp lệ trong ví dụ có thể được hiểu như tổng của ba phần:

| Đường đi | Lượng được gửi |
|---|---:|
| \(s\to a\to t\) | 5 |
| \(s\to a\to b\to t\) | 2 |
| \(s\to b\to t\) | 4 |

Cộng các phần đóng góp trên từng cung sẽ khôi phục đúng bảng luồng:

- \(s\to a\) mang \(5+2=7\).
- \(s\to b\) mang \(4\).
- \(a\to b\) mang \(2\).
- \(a\to t\) mang \(5\).
- \(b\to t\) mang \(2+4=6\).

Tổng lượng gửi trên các đường là \(5+2+4=11\).

### 8.1. Đường đi của luồng không nhất thiết rời nhau

Hai phần luồng có thể cùng sử dụng một cung, miễn tổng lượng trên cung không vượt sức chứa. Bài toán luồng thông thường không yêu cầu mọi đường đi phải rời cạnh hoặc rời đỉnh.

Nếu mỗi cạnh chỉ được dùng tối đa một đơn vị và yêu cầu luồng nguyên, ta có thể liên hệ với các bài toán đường đi rời nhau. Tuy nhiên, đó là một lựa chọn mô hình cụ thể, không phải định nghĩa chung của luồng.

### 8.2. Luồng có thể chứa chu trình

Bảo toàn không cấm việc một lượng lưu thông quanh chu trình có hướng, chẳng hạn

\[
a\to b\to c\to a.
\]

Nếu gửi cùng một lượng quanh cả chu trình, mỗi đỉnh nhận bao nhiêu thì gửi ra bấy nhiêu. Luồng đó không làm tăng lượng từ nguồn đến đích.

Trong dạng mạng có nguồn không nhận luồng vào và đích không gửi luồng ra, một luồng khả thi có thể được phân rã thành các luồng trên đường \(s\)–\(t\) và các luồng trên chu trình. Loại bỏ phần chu trình vẫn giữ giá trị luồng và không làm vi phạm sức chứa.

Vì vậy, một luồng khả thi có thể sử dụng nhiều cung mà không tạo thêm thông lượng có ích. Đây là thêm một lý do không dùng tổng luồng trên tất cả các cung làm mục tiêu thông thường.

## 9. Sức chứa của một đường và sức chứa của toàn mạng

Xét một đường đi

\[
s=v_0\to v_1\to\cdots\to v_k=t.
\]

Nếu chỉ gửi luồng trên đường đó, lượng tối đa bị giới hạn bởi cung nhỏ nhất:

\[
\min_{0\le i<k}c(v_i,v_{i+1}).
\]

Ví dụ, đường có các sức chứa \(9,4,7\) chỉ chuyển được tối đa \(4\) đơn vị. Tăng cung đầu từ \(9\) lên \(20\) không làm tăng khả năng chuyển của riêng đường này.

Nếu một luồng đã tồn tại và chỉ muốn tăng thêm dọc một đường theo các cung ban đầu, lượng tăng trực tiếp không vượt quá

\[
\min_{0\le i<k}\bigl(c(v_i,v_{i+1})-f(v_i,v_{i+1})\bigr).
\]

Tuy nhiên, khả năng của toàn mạng không phải sức chứa của đường tốt nhất. Nhiều đường có thể cùng đóng góp, và chúng có thể cạnh tranh sức chứa ở những đoạn chung.

Ví dụ, hai đường có các đoạn đầu riêng biệt nhưng cùng đi qua một cung cuối sức chứa \(5\) thì tổng lượng trên hai đường vẫn không vượt \(5\). Cộng độc lập sức chứa từng đường sẽ đếm trùng tài nguyên dùng chung.

## 10. Lát cắt tạo giới hạn cho giá trị luồng

Chọn \(S\subseteq V\) sao cho \(s\in S\) và \(t\notin S\). Đặt \(T=V\setminus S\). Cặp \((S,T)\) là một lát cắt phân tách nguồn và đích.

Sức chứa của lát cắt là tổng sức chứa các cung đi **từ \(S\) sang \(T\)**:

\[
c(S,T)=\sum_{\substack{u\in S,\ v\in T\\(u,v)\in E}}c(u,v).
\]

Không cộng các cung đi ngược từ \(T\) sang \(S\) vào sức chứa này.

### 10.1. Luồng ròng qua một lát cắt

Cộng các phương trình độ lệch tại mọi đỉnh thuộc \(S\). Các cung nội bộ của \(S\) triệt tiêu. Do \(S\) chứa nguồn nhưng không chứa đích, chỉ còn:

\[
|f|
=
\sum_{\substack{u\in S,\ v\in T\\(u,v)\in E}}f(u,v)
-
\sum_{\substack{u\in T,\ v\in S\\(u,v)\in E}}f(u,v).
\]

Giá trị luồng bằng lượng đi ra khỏi phía nguồn trừ lượng quay trở lại phía nguồn. Vì thế, nếu có cung chạy ngược qua lát cắt, không được bỏ qua dấu trừ.

### 10.2. Suy ra cận trên

Luồng đi ngược không âm, còn luồng đi xuôi không vượt sức chứa. Do đó

\[
\boxed{|f|\le c(S,T).}
\]

Bất đẳng thức đúng với mọi luồng khả thi và mọi lát cắt nguồn–đích.

Trong ví dụ, chọn \(S=\{s,a,b\}\), \(T=\{t\}\). Các cung đi từ \(S\) sang \(T\) là \(a\to t\) và \(b\to t\), nên

\[
|f|\le5+7=12.
\]

Luồng giá trị \(11\) còn thấp hơn cận này.

### 10.3. Tìm một luồng chạm cận

Tăng \(f(s,b)\) từ \(4\) lên \(5\) và tăng \(f(b,t)\) từ \(6\) lên \(7\), giữ các cung khác như cũ. Ta được:

\[
f(s,a)=7,\quad f(s,b)=5,\quad f(a,b)=2,
\]

\[
f(a,t)=5,\quad f(b,t)=7.
\]

Bảo toàn tại \(a\) vẫn là \(7=2+5\); tại \(b\) trở thành \(5+2=7\). Giá trị luồng mới là \(12\).

Vì đã có một luồng khả thi giá trị \(12\), đồng thời mọi luồng đều không vượt \(12\) theo lát cắt trên, luồng mới là cực đại.

Ở đây, ta không cần thử mọi phép gán. Một nghiệm khả thi và một cận trên bằng nhau đã tạo thành chứng nhận tối ưu.

## 11. Bài toán luồng cực đại dưới dạng hệ ràng buộc

Trong dạng mạng đang xét, bài toán là chọn các biến \(f(u,v)\) để cực đại hóa

\[
\max\sum_{v:(s,v)\in E}f(s,v),
\]

với các điều kiện

\[
0\le f(u,v)\le c(u,v)
\qquad\forall (u,v)\in E,
\]

\[
\sum_{u:(u,v)\in E}f(u,v)
=
\sum_{w:(v,w)\in E}f(v,w)
\qquad\forall v\notin\{s,t\}.
\]

Các biến gắn với cung; các phương trình bảo toàn gắn với đỉnh. Mọi ràng buộc và hàm mục tiêu đều tuyến tính.

Cách viết này tách rõ hai việc:

- **Tính khả thi:** một phép gán có thỏa toàn bộ ràng buộc không?
- **Tính tối ưu:** trong các phép gán khả thi, nó có đạt giá trị lớn nhất không?

Kiểm tra một luồng khả thi dễ hơn việc tìm luồng cực đại. Không nên suy ra “tối ưu” chỉ từ việc không tìm thấy vi phạm.

Với sức chứa nguyên, bài toán luồng cực đại chuẩn có ít nhất một nghiệm cực đại nguyên. Điều đó không có nghĩa mọi luồng khả thi đều nguyên: trên đường có sức chứa \(1\), việc gửi \(0{,}5\) đơn vị vẫn thỏa các phương trình nếu mô hình cho phép chia nhỏ.

## 12. Nếu có cung vào nguồn hoặc ra khỏi đích

Bỏ giả thiết đơn giản hóa ban đầu, vẫn giữ nguyên ràng buộc sức chứa và bảo toàn tại mọi đỉnh ngoài \(s,t\). Khi đó định nghĩa tổng quát của giá trị luồng là

\[
\boxed{
|f|=\operatorname{out}_f(s)-\operatorname{in}_f(s).
}
\]

Từ phép cộng độ lệch trên mọi đỉnh, ta vẫn có

\[
|f|=\operatorname{in}_f(t)-\operatorname{out}_f(t).
\]

Phải dùng **lượng ròng**. Nếu nguồn gửi \(10\) đơn vị nhưng nhận lại \(3\), lượng ròng mà nguồn cung cấp là \(7\), không phải \(10\).

Công thức luồng ròng qua lát cắt và cận \(|f|\le c(S,T)\) vẫn đúng với định nghĩa này. Trong bài toán cực đại hóa lượng truyền từ \(s\) đến \(t\), nghiệm luồng bằng không luôn có giá trị \(0\), nên giá trị cực đại không âm.

Một số tài liệu dùng cách định nghĩa khác với luồng có dấu trên các cặp đỉnh. Trong bài này, luồng trên mỗi cung ban đầu luôn không âm. Khi đọc hoặc viết code, phải chọn nhất quán một quy ước.

## 13. Kiểm tra luồng bằng một lượt duyệt

Nếu đồ thị được biểu diễn bằng danh sách cung, ta có thể kiểm tra sức chứa và cộng dồn tổng vào, tổng ra trong cùng một lượt.

Đoạn mã dưới đây minh họa mạng theo giả thiết ban đầu: không có cung vào nguồn, không có cung ra khỏi đích. Nó dùng số nguyên để các phép kiểm tra bằng nhau là chính xác.

```python
def check_flow(vertices, edges, source, sink):
    # edges: danh sách (u, v, capacity, flow).
    # Giả thiết: vertices là tập đỉnh; các cung không trùng nhau.
    if source == sink or source not in vertices or sink not in vertices:
        return False, "Nguồn hoặc đích không hợp lệ"

    incoming = {v: 0 for v in vertices}
    outgoing = {v: 0 for v in vertices}

    for u, v, capacity, flow in edges:
        if u not in vertices or v not in vertices or u == v:
            return False, "Cung không hợp lệ"
        if capacity < 0 or flow < 0 or flow > capacity:
            return False, "Vi phạm sức chứa"
        if v == source or u == sink:
            return False, "Không đúng dạng mạng đang kiểm tra"

        outgoing[u] += flow
        incoming[v] += flow

    for v in vertices:
        if v != source and v != sink:
            if incoming[v] != outgoing[v]:
                return False, f"Không bảo toàn tại {v}"

    value = outgoing[source]
    return True, value


vertices = {"s", "a", "b", "t"}
edges = [
    ("s", "a", 8, 7),
    ("s", "b", 5, 4),
    ("a", "b", 3, 2),
    ("a", "t", 5, 5),
    ("b", "t", 7, 6),
]

print(check_flow(vertices, edges, "s", "t"))
# (True, 11)
```

Bộ kiểm tra này xác minh tính khả thi, không xác minh tính cực đại. Với \(n=|V|\), \(m=|E|\), nó dùng \(O(n+m)\) thời gian và \(O(n)\) bộ nhớ phụ, theo giả thiết thao tác tra cứu tập và từ điển có thời gian trung bình hằng số.

Nếu dùng số thực dấu phẩy động, việc so sánh bằng tuyệt đối có thể không phù hợp do sai số biểu diễn. Khi triển khai, cần lựa chọn kiểu dữ liệu và sai số cho phép theo đơn vị, độ lớn và yêu cầu chính xác của bài toán; với đại lượng nguyên, nên giữ phép tính nguyên khi có thể.

## 14. Những giới hạn cần nhận diện trong mô hình

### 14.1. Sức chứa đỉnh chưa có trong định nghĩa cơ bản

Mô hình ban đầu giới hạn trên cung. Nếu một máy chủ chỉ xử lý tối đa \(B\) tác vụ/giây dù có nhiều liên kết, việc chỉ đặt sức chứa riêng cho từng liên kết có thể cho phép tổng đi qua máy chủ vượt \(B\).

Một cách mô hình hóa là tách đỉnh \(v\) thành \(v_{in}\) và \(v_{out}\), thêm cung \(v_{in}\to v_{out}\) sức chứa \(B\). Mọi luồng đi qua thực thể đó phải đi qua cung mới.

### 14.2. Nhiều nguồn hoặc nhiều đích cần được diễn đạt rõ

Có thể thêm một siêu nguồn nối tới từng nguồn bằng cung mang giới hạn cung cấp, và một siêu đích nhận từ từng đích bằng cung mang giới hạn tiếp nhận.

Nếu mỗi nơi nhận bắt buộc phải nhận chính xác một lượng nhất định, các giới hạn trên đơn thuần chưa diễn đạt yêu cầu đó. Cần thêm ràng buộc nhu cầu hoặc kiểm tra rằng toàn bộ lượng bắt buộc đã được đáp ứng.

### 14.3. Tích trữ và độ trễ là phần mở rộng

Một kho có thể nhận \(8\) kiện trong giờ này nhưng chỉ gửi \(5\), giữ lại \(3\) kiện cho giờ sau. Điều này có nghĩa lượng tồn kho thay đổi theo thời gian; nó không thỏa mô hình trung chuyển ổn định với bảo toàn tức thời đang dùng.

Để mô tả chính xác, có thể bổ sung trạng thái tồn kho hoặc mô hình nhiều mốc thời gian. Không nên kết luận một hệ thống thực tế vô lý chỉ vì nó có khả năng tích trữ mà mô hình đơn giản đã bỏ qua.

## 15. Những lỗi thường gặp

| Lỗi | Cách sửa lập luận |
|---|---|
| Gán luồng bằng sức chứa trên mọi cung | Kiểm tra các phương trình bảo toàn; mọi cung bão hòa có thể không tạo thành luồng khả thi |
| Chỉ kiểm tra \(f\le c\) | Kiểm tra thêm không âm và bảo toàn tại mọi đỉnh trung gian |
| Cộng toàn bộ luồng trên mọi cung | Tính lượng ròng tại nguồn hoặc đích |
| Cho rằng tổng gửi bằng tổng nhận là đủ | Kiểm tra cân bằng từng đỉnh; sai lệch nội bộ có thể bù nhau về tổng |
| Cộng sức chứa các đường có đoạn chung | Đếm giới hạn trên các cung dùng chung thay vì xem các đường độc lập |
| Áp dụng bảo toàn cả ở nguồn và đích | Cho phép nguồn cung cấp và đích hấp thụ lượng truyền |
| Coi luồng khả thi là luồng cực đại | Cần thêm chứng minh tối ưu, chẳng hạn một lát cắt đạt cùng giá trị |
| Tự động xem liên kết hai chiều là hai sức chứa độc lập | Xác định hai chiều độc lập hay chia sẻ cùng một tài nguyên |

## 16. Bài tập tự kiểm tra

### Bài 1: đường đơn

Mạng chỉ có \(s\to a\) sức chứa \(9\) và \(a\to t\) sức chứa \(4\). Tìm giá trị luồng lớn nhất và giải thích bằng bảo toàn.

**Gợi ý lời giải:** Tại \(a\), hai cung phải mang cùng lượng \(x\). Ràng buộc sức chứa cho \(0\le x\le9\) và \(x\le4\), nên giá trị lớn nhất là \(4\).

### Bài 2: tổng đầu cuối đúng nhưng luồng sai

Cho hai nhánh \(s\to a\to t\) và \(s\to b\to t\), mọi cung có sức chứa \(10\). Gán lần lượt các luồng \(6,4\) trên nhánh qua \(a\), và \(3,5\) trên nhánh qua \(b\). Tổng gửi và nhận đều bằng \(9\). Phép gán có khả thi không?

**Gợi ý lời giải:** Không. Tại \(a\), nhận \(6\) nhưng gửi \(4\); tại \(b\), nhận \(3\) nhưng gửi \(5\). Hai sai lệch trái dấu không làm các điều kiện bảo toàn riêng lẻ trở nên đúng.

### Bài 3: sức chứa còn trống

Mạng là \(s\to a\to b\to t\), sức chứa lần lượt \(10,3,10\). Một luồng giá trị \(3\) đã bão hòa cung giữa. Tăng sức chứa cung \(s\to a\) lên \(100\) có tăng giá trị cực đại không?

**Gợi ý lời giải:** Không. Lát cắt với phía nguồn \(\{s,a\}\) chỉ có cung \(a\to b\) đi ra, sức chứa \(3\). Đây vẫn là cận trên, và luồng giá trị \(3\) đã đạt cận đó.

### Bài 4: kiểm tra khả thi và tối ưu

Trong mạng ví dụ chính, thay luồng thành \(f(s,a)=8\), \(f(s,b)=4\), \(f(a,b)=3\), \(f(a,t)=5\), \(f(b,t)=7\). Kiểm tra khả thi rồi xác định có cực đại không.

**Gợi ý lời giải:** Tại \(a\), \(8=3+5\); tại \(b\), \(4+3=7\). Mọi sức chứa đều được tôn trọng. Giá trị là \(8+4=12\), bằng sức chứa lát cắt vào đích \(5+7=12\), nên luồng cực đại.

### Bài 5: luồng trên chu trình

Giả sử có một luồng khả thi và một chu trình mà mỗi cung trên chu trình đang mang ít nhất \(2\) đơn vị. Nếu giảm luồng trên mọi cung của chu trình đi \(2\), các điều kiện còn đúng không?

**Gợi ý lời giải:** Có. Tại mỗi đỉnh trên chu trình, một cung vào và một cung ra cùng giảm \(2\), nên độ lệch không đổi. Luồng vẫn không âm và không vượt sức chứa. Giá trị luồng không đổi vì thay đổi trên một chu trình không làm thay đổi lượng ròng tại nguồn hoặc đích.

## 17. Những điều cần nắm vững

Một mạng luồng gồm đồ thị có hướng, sức chứa trên cung, nguồn và đích. Một phép gán trở thành luồng khả thi khi không âm, không vượt sức chứa và bảo toàn tại mọi đỉnh trung gian.

Giá trị luồng đo lượng ròng được chuyển từ nguồn đến đích. Bảo toàn cục bộ giải thích vì sao lượng nguồn cung cấp bằng lượng đích nhận, và vì sao giá trị đó không vượt sức chứa của bất kỳ lát cắt nguồn–đích nào.

Khi phân tích một lời giải, hãy kiểm tra tính khả thi trước, rồi mới xét tính tối ưu. Một luồng khả thi chạm một cận trên từ lát cắt là một bằng chứng ngắn gọn, có thể kiểm tra được cho khả năng truyền tải lớn nhất của mạng.
