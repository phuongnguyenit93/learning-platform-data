# Thời gian kỳ vọng của bảng băm khác với bảo đảm xấu nhất

Bảng băm thường được mô tả là có thao tác tìm kiếm, thêm và xóa trong \(O(1)\). Phát biểu này hữu ích khi nói về hiệu năng thông thường, nhưng không phải là bảo đảm cho mọi đầu vào. Một thao tác có thể cần thời gian kỳ vọng hằng số dưới giả thiết phân bố băm phù hợp, trong khi vẫn có trường hợp xấu nhất cần thời gian tuyến tính theo số khóa.

Để hiểu đúng sự khác biệt, cần xác định kỳ vọng được tính theo nguồn ngẫu nhiên nào, hàm băm có giả thiết gì, hệ số tải được kiểm soát ra sao và cơ chế xử lý va chạm là gì. Bài viết tập trung phân biệt thời gian kỳ vọng với bảo đảm xấu nhất, đồng thời chỉ ra khi nào có thể dựa vào mỗi loại kết quả.

## 1. Hai cách nhìn về chi phí của bảng băm

Gọi \(S\) là tập gồm \(n\) khóa đang lưu trong bảng có \(m\) ô. Một thao tác tìm kiếm một khóa \(q\) có chi phí:

\[
C(S,q,h),
\]

trong đó \(h\) là hàm băm và chi phí có thể đếm số phép dò, số khóa phải so sánh hoặc thời gian thực tế.

Với một hàm băm \(h\) cố định, **bảo đảm xấu nhất** xét tập khóa và truy vấn tốn kém nhất trong miền hợp lệ:

\[
W_h(n,m)=\max_{\substack{|S|=n\\q\text{ hợp lệ}}} C(S,q,h).
\]

Với hàm băm xác định và có thể bị khai thác, nhiều khóa có thể cùng vị trí ban đầu. Khi đó, thao tác tìm kiếm có thể phải xem xét gần như toàn bộ \(n\) khóa.

**Thời gian kỳ vọng** lấy trung bình theo một phân bố xác suất đã xác định. Nhưng có hai nguồn ngẫu nhiên khác nhau thường được nhắc đến:

1. **Đầu vào ngẫu nhiên:** hàm băm được cố định, còn tập khóa hoặc truy vấn được lấy theo phân bố \(D\).
2. **Hàm băm ngẫu nhiên:** tập khóa và truy vấn được cố định, còn hàm băm được chọn ngẫu nhiên từ một họ hàm băm.

Hai cách nhìn này không tương đương. Một kết quả kỳ vọng phải nói rõ đang lấy kỳ vọng theo dữ liệu, theo lựa chọn hàm băm hay theo cả hai.

## 2. Kỳ vọng không có nghĩa mọi thao tác đều nhanh

Nếu một thao tác có thời gian kỳ vọng \(O(1)\), điều đó chỉ nói rằng trung bình theo mô hình xác suất đã nêu được chặn bởi một hằng số. Nó không khẳng định từng lần thực hiện đều mất thời gian hằng số.

Ví dụ, giả sử phần lớn thao tác tìm kiếm chỉ cần kiểm tra một hoặc hai khóa, nhưng một số ít truy vấn phải duyệt chuỗi dài. Trung bình vẫn có thể nhỏ nếu các trường hợp dài đủ hiếm. Tuy nhiên, một truy vấn cụ thể vẫn có thể rơi vào trường hợp tốn kém.

Điều này quan trọng với hệ thống có giới hạn độ trễ nghiêm ngặt. Thời gian trung bình thấp không tự bảo đảm độ trễ tối đa thấp. Nếu cần giới hạn cho mọi truy vấn, phải xét cận xấu nhất hoặc một bảo đảm xác suất mạnh hơn, chẳng hạn xác suất vượt ngưỡng độ trễ.

## 3. Vai trò của hệ số tải

Với \(n\) khóa và bảng có \(m\) ô, hệ số tải là:

\[
\boxed{\alpha=\frac{n}{m}.}
\]

Hệ số tải ảnh hưởng đến mức độ va chạm và chi phí xử lý va chạm.

- Với **separate chaining**, mỗi ô quản lý một chuỗi khóa; \(\alpha\) có thể lớn hơn 1.
- Với **open addressing**, khóa nằm trực tiếp trong mảng; bảng cần còn ô trống để chèn và kết thúc tìm kiếm thất bại, nên \(\alpha<1\).

Một phân tích kỳ vọng thường giả sử \(\alpha\) được giữ dưới một hằng số. Với chaining, điều đó giới hạn độ dài chuỗi trung bình. Với open addressing, cần giữ \(\alpha\) cách 1 một khoảng đủ lớn; khi \(\alpha\) tiến gần 1, số lần dò kỳ vọng tăng mạnh.

Giữ hệ số tải thấp cần nhiều bộ nhớ hơn, nhưng thường giảm số lần so sánh hoặc dò. Hệ số tải chỉ mô tả mật độ khóa; nó không tự bảo đảm rằng các khóa được phân bố đều.

## 4. Separate chaining: chi phí kỳ vọng

Trong separate chaining, các khóa có cùng vị trí băm ban đầu được lưu trong cùng một chuỗi. Giả sử hàm băm phân bố đều và độc lập trên \(m\) ô.

Với một truy vấn không thành công, vị trí băm của truy vấn có thể xem như một ô được chọn đều. Độ dài chuỗi trung bình là:

\[
\mathbb{E}[L_{\mathrm{chain}}]=\frac{n}{m}=\alpha.
\]

Vì vậy, số khóa cần kiểm tra kỳ vọng cho tìm kiếm không thành công là \(\alpha\), cộng chi phí hằng số để tính hash và truy cập ô. Khi \(\alpha=O(1)\), số phép so sánh kỳ vọng là \(O(1)\).

Với tìm kiếm thành công, giả sử khóa truy vấn được chọn đều trong \(n\) khóa đang lưu và các khóa được chèn vào đầu chuỗi. Mỗi khóa có một số khóa được chèn sau nó có thể đứng phía trước trong chuỗi. Theo mô hình băm đều, số phép so sánh kỳ vọng trung bình là:

\[
1+\frac{n-1}{2m}
=1+\frac{\alpha}{2}-\frac{1}{2m}.
\]

Lý do là với một khóa truy vấn cố định, chỉ các khóa được chèn sau nó mới có thể đứng trước nó trong chuỗi. Mỗi khóa như vậy có xác suất \(1/m\) rơi vào cùng ô; khi lấy trung bình trên thứ tự của khóa truy vấn trong \(n\) khóa, số khóa được chèn sau trung bình là \((n-1)/2\).

Do đó, khi \(\alpha\) bị chặn bởi một hằng số, tìm kiếm thành công cũng có số phép so sánh kỳ vọng \(O(1)\).

Các công thức này phụ thuộc giả thiết phân bố đều. Nếu hàm băm đưa phần lớn khóa vào cùng một ô, độ dài chuỗi có thể gần \(n\), dù hệ số tải tổng thể nhỏ.

## 5. Separate chaining: trường hợp xấu nhất

Xét hàm băm xác định:

\[
h(k)=k\bmod m.
\]

Nếu tập khóa gồm:

\[
0,\ m,\ 2m,\ 3m,\ldots,(n-1)m,
\]

thì tất cả khóa có cùng vị trí ban đầu. Chúng cùng nằm trong một chuỗi.

Trong trường hợp này:

- Tìm kiếm không thành công phải duyệt hết chuỗi: \(\Theta(n)\).
- Tìm kiếm thành công có thể phải so sánh đến \(n\) khóa, tùy vị trí khóa trong chuỗi: \(O(n)\).
- Chèn có kiểm tra khóa trùng trước khi thêm có thể phải duyệt chuỗi: \(O(n)\) cho một lần chèn.

Vì thế, với chaining:

\[
\text{Thời gian kỳ vọng}=O(1+\alpha)
\]

trong mô hình băm đều, nhưng:

\[
\text{Thời gian xấu nhất}=O(n).
\]

Nếu \(\alpha=O(1)\), cận kỳ vọng trở thành \(O(1)\); cận xấu nhất vẫn là \(O(n)\). Đây là khác biệt cốt lõi giữa hai loại bảo đảm.

## 6. Open addressing: chi phí kỳ vọng

Trong open addressing, mỗi khóa được lưu ở một ô trong mảng. Nếu vị trí ban đầu đã bị chiếm, thuật toán dò theo một chuỗi vị trí. Số lần dò phụ thuộc hệ số tải và cách các chuỗi dò phân bố.

Trong mô hình **uniform hashing**, giả sử mỗi khóa có một hoán vị dò được chọn đều trong tất cả hoán vị của \(m\) ô. Khi:

\[
\alpha=\frac nm<1,
\]

các cận kỳ vọng thường dùng là:

- Tìm kiếm không thành công:

\[
\mathbb{E}[P_{\mathrm{unsuccessful}}]
\le\frac{1}{1-\alpha}.
\]

- Tìm kiếm thành công:

\[
\mathbb{E}[P_{\mathrm{successful}}]
\le
\frac{1}{\alpha}
\ln\left(\frac{1}{1-\alpha}\right).
\]

Ở đây \(P\) là số lần dò ô. Đây là các cận trong mô hình uniform hashing lý tưởng, không phải công thức chính xác cho mọi cách dò tuyến tính, dò bậc hai hoặc băm kép.

Khi \(\alpha\le1-\varepsilon\) với một hằng số \(\varepsilon>0\), các cận trên bị chặn bởi hằng số phụ thuộc \(\varepsilon\). Vì vậy, số lần dò kỳ vọng là \(O(1)\).

Nếu \(\alpha\) tiến sát 1, cận tìm kiếm thất bại tăng không giới hạn:

| Hệ số tải \(\alpha\) | \(1/(1-\alpha)\) |
|---:|---:|
| 0.50 | 2 |
| 0.75 | 4 |
| 0.90 | 10 |
| 0.95 | 20 |
| 0.99 | 100 |

Bảng cho thấy vì sao một bảng địa chỉ mở gần đầy có thể chậm đáng kể ngay cả khi chưa xảy ra trường hợp va chạm cực đoan.

## 7. Open addressing: trường hợp xấu nhất

Nếu nhiều khóa tạo ra cùng vị trí ban đầu hoặc các chuỗi dò chồng lấn mạnh, một thao tác có thể phải kiểm tra gần hết bảng.

Với bảng có \(m\) ô, số lần dò của một thao tác bị chặn trên bởi \(O(m)\). Khi hệ số tải được giữ ở mức hằng số dương, \(m=\Theta(n)\), nên cận xấu nhất có thể viết là:

\[
O(m)=O(n).
\]

Với tìm kiếm không thành công, thuật toán có thể đi qua gần như toàn bộ các ô đã chiếm trước khi gặp ô trống. Với tìm kiếm thành công, khóa cần tìm có thể nằm ở cuối chuỗi dò.

Nếu bảng đầy, thao tác chèn không thể tìm được ô trống; triển khai phải báo lỗi hoặc mở rộng bảng trước khi tiếp tục. Điều kiện \(\alpha<1\) là cần thiết cho thao tác chèn thông thường, nhưng chưa đủ để bảo đảm thời gian kỳ vọng nhỏ nếu hệ số tải quá sát 1.

## 8. Phân biệt đầu vào ngẫu nhiên và hàm băm ngẫu nhiên

Một phát biểu kỳ vọng nên ghi rõ biến ngẫu nhiên:

### Kỳ vọng theo đầu vào

Với hàm băm \(h\) cố định và phân bố đầu vào \(D\), gọi \(x\) là toàn bộ đầu vào gồm tập khóa và truy vấn:

\[
\mathbb{E}_{x\sim D}[C(x,h)].
\]

Kết quả phụ thuộc dữ liệu thực tế thường xuất hiện. Nếu dữ liệu có cấu trúc khiến nhiều khóa va chạm, kỳ vọng theo \(D\) có thể lớn dù hàm băm có vẻ tốt trên dữ liệu ngẫu nhiên.

### Kỳ vọng theo họ hàm băm

Với tập khóa \(S\) và truy vấn \(q\) cố định, chọn ngẫu nhiên hàm băm \(h\) từ họ \(\mathcal H\):

\[
\mathbb{E}_{h\sim\mathcal H}[C(S,q,h)].
\]

Kết quả này có thể bảo vệ trước một tập khóa cố định, miễn là hàm băm được chọn độc lập với tập khóa hoặc truy vấn.

### Kỳ vọng theo cả hai

Nếu cả đầu vào và hàm băm đều ngẫu nhiên:

\[
\mathbb{E}_{x\sim D,\,h\sim\mathcal H}[C(x,h)].
\]

Không nên dùng cụm “trung bình \(O(1)\)” mà không nêu mô hình nào đang được giả định. Kỳ vọng theo một phân bố dữ liệu thuận lợi không tự động bảo vệ trước đầu vào đối kháng.

## 9. Hàm băm phổ quát và bảo đảm cho tập khóa cố định

Một cách xây dựng bảo đảm kỳ vọng có cơ sở là dùng **họ hàm băm phổ quát** (*universal hashing*). Một họ \(\mathcal H\) là phổ quát nếu với mọi hai khóa khác nhau \(x\ne y\):

\[
\Pr_{h\sim\mathcal H}[h(x)=h(y)]\le\frac1m.
\]

Ở đây \(h\) trả về một trong \(m\) vị trí của bảng, và xác suất được lấy theo việc chọn ngẫu nhiên \(h\) từ họ. Với một tập \(S\) gồm \(n\) khóa đã cố định, số khóa khác \(q\) có cùng vị trí với \(q\) có kỳ vọng không quá:

\[
\sum_{x\in S}\Pr[h(x)=h(q)]
\le\frac nm=\alpha.
\]

Do đó, trong chaining, số phần tử phải xem xét khi tìm kiếm không thành công có kỳ vọng \(O(1+\alpha)\). Với tìm kiếm thành công, số phần tử trong chuỗi chứa khóa cũng có kỳ vọng bị chặn bởi \(1+(n-1)/m\), nên là \(O(1+\alpha)\).

Điểm quan trọng là tập khóa phải được cố định độc lập với lựa chọn hàm băm. Nếu đối thủ biết hàm băm đã chọn rồi mới xây dựng khóa để gây va chạm, bảo đảm phổ quát cơ bản không trực tiếp bảo vệ trước chiến lược thích nghi đó.

## 10. Vì sao đầu vào đối kháng làm mất bảo đảm kỳ vọng?

Giả sử bảng dùng một hàm băm xác định và công khai. Nếu người dùng có thể chọn khóa, họ có thể tìm các khóa cùng phần dư modulo \(m\). Khi đó, tất cả khóa có thể tập trung vào một chuỗi trong chaining hoặc tạo một vùng dò dài trong open addressing.

Ví dụ với \(m=1009\), các số:

\[
7,\ 1016,\ 2025,\ 3034,\ldots
\]

đều có cùng phần dư 7 khi chia cho 1009. Nếu hàm băm chỉ dùng phép lấy dư này, chúng va chạm tại cùng vị trí ban đầu.

Một hàm băm phân bố tốt trên dữ liệu thông thường vẫn có thể bị khai thác nếu đối thủ biết cấu trúc hàm và kiểm soát khóa đầu vào. Các biện pháp giảm rủi ro gồm:

- Chọn ngẫu nhiên một hàm băm từ họ phù hợp khi khởi tạo bảng.
- Giữ bí mật hạt giống ngẫu nhiên nếu mô hình đe dọa yêu cầu.
- Dùng hàm băm có khóa hoặc cơ chế chống tấn công va chạm phù hợp với môi trường.
- Giới hạn kích thước đầu vào, số khóa hoặc tài nguyên mỗi yêu cầu.
- Theo dõi phân bố chuỗi và tái cấu trúc bảng khi có dấu hiệu bất thường.

Không có một hàm băm nhanh duy nhất vừa tối ưu mọi mục tiêu tốc độ, vừa bảo đảm chống mọi chiến lược đối kháng. Lựa chọn phụ thuộc vào mô hình đe dọa và yêu cầu của hệ thống.

## 11. So sánh kỳ vọng và xấu nhất

| Cơ chế | Điều kiện | Chi phí tìm kiếm kỳ vọng | Chi phí xấu nhất |
|---|---|---:|---:|
| Chaining | Băm đều, \(\alpha=O(1)\), khóa có chi phí so sánh hằng số | \(O(1)\) | \(O(n)\) |
| Open addressing | Uniform hashing, \(\alpha\le1-\varepsilon\) | \(O(1)\) | \(O(m)\), thường \(O(n)\) khi \(m=\Theta(n)\) |
| Chaining với khóa dài \(L\) | Băm đọc toàn bộ khóa, số so sánh kỳ vọng hằng số | \(O(L)\) | Có thể \(O(nL)\) |
| Open addressing với khóa dài \(L\) | Mỗi lần so sánh có thể tốn \(O(L)\) | Phụ thuộc số lần dò kỳ vọng và \(L\) | Có thể \(O(nL)\) |

Các cận trong bảng chỉ tính theo mô hình chi phí đã nêu. Nếu phép tính hash hoặc phép so sánh khóa không có chi phí hằng số, cần cộng phần chi phí đó. Nếu số lần dò kỳ vọng không được chặn bởi hằng số, không thể kết luận thao tác kỳ vọng \(O(1)\).

## 12. Kỳ vọng của một thao tác và chi phí khấu hao là hai khái niệm khác nhau

Khi bảng cần mở rộng, một lần chèn có thể kích hoạt tái băm toàn bộ \(n\) khóa và tốn \(O(n)\). Nếu dung lượng tăng theo cấp số nhân, chi phí của các lần mở rộng được phân bố trên nhiều thao tác chèn.

**Phân tích khấu hao** giới hạn tổng chi phí của một chuỗi thao tác, không cần giả định xác suất. **Phân tích kỳ vọng** lấy trung bình theo một phân bố xác suất hoặc lựa chọn hàm băm ngẫu nhiên. Một bảng băm có thể cần cả hai loại phân tích:

- Kỳ vọng số lần dò hoặc số phép so sánh trong một thao tác.
- Chi phí khấu hao của các lần mở rộng trong một chuỗi chèn.

Nếu một lần chèn có kỳ vọng \(O(1)\) nhưng thỉnh thoảng phải tái băm \(O(n)\), phát biểu kỳ vọng cho thao tác thông thường và phát biểu khấu hao cho chuỗi thao tác cần được nêu riêng. Không nên dùng từ “trung bình” để thay thế cho cả hai.

## 13. Cách trình bày một kết quả độ phức tạp

Khi báo cáo hiệu năng bảng băm, nên ghi đủ:

1. Cơ chế va chạm: chaining hay open addressing.
2. Hệ số tải và ngưỡng duy trì bảng.
3. Giả thiết phân bố: dữ liệu ngẫu nhiên, uniform hashing hay họ hàm băm phổ quát.
4. Nguồn ngẫu nhiên: đầu vào, hàm băm hay cả hai.
5. Loại thao tác: tìm kiếm thành công, tìm kiếm thất bại, chèn hay xóa.
6. Loại bảo đảm: kỳ vọng, xấu nhất hay khấu hao.
7. Mô hình chi phí khóa: kích thước cố định hay độ dài \(L\) thay đổi.

Ví dụ về một phát biểu rõ ràng:

> Với bảng chaining, hàm băm phân bố đều, hệ số tải \(\alpha\le c\) với \(c\) là hằng số và khóa có kích thước cố định, số phép so sánh kỳ vọng cho một lần tìm kiếm là \(O(1)\). Tuy nhiên, nếu tất cả \(n\) khóa va chạm vào cùng một ô, thời gian tìm kiếm xấu nhất là \(O(n)\).

Phát biểu này cho biết cả điều kiện để có hiệu năng kỳ vọng lẫn giới hạn khi điều kiện phân bố không còn đúng.

## 14. Những lỗi thường gặp

- **Nói bảng băm luôn có thời gian \(O(1)\):** đây thường là kết quả kỳ vọng dưới giả thiết, không phải cận xấu nhất.
- **Không nói kỳ vọng theo biến ngẫu nhiên nào:** dữ liệu ngẫu nhiên và hàm băm ngẫu nhiên tạo ra hai mô hình khác nhau.
- **Coi hệ số tải nhỏ là đủ:** hệ số tải nhỏ không ngăn một hàm băm kém phân bố đưa nhiều khóa vào cùng ô.
- **Dùng uniform hashing như mô tả mọi cách dò:** dò tuyến tính có hiện tượng gom cụm và không tạo hoán vị ngẫu nhiên đều như mô hình lý tưởng.
- **Bỏ qua khóa dài:** băm và so sánh chuỗi có thể tốn thời gian theo độ dài khóa.
- **Nhầm kỳ vọng với bảo đảm cho từng truy vấn:** một số truy vấn vẫn có thể chậm dù thời gian trung bình thấp.
- **Nhầm khấu hao với trung bình xác suất:** khấu hao giới hạn tổng chi phí chuỗi thao tác mà không cần phân bố xác suất.
- **Bỏ qua đối thủ kiểm soát đầu vào:** hàm băm xác định và công khai có thể bị khai thác để tạo nhiều va chạm.

Thời gian kỳ vọng của bảng băm mô tả hiệu năng dưới một mô hình xác suất cụ thể. Bảo đảm xấu nhất mô tả mức chi phí có thể xảy ra khi đầu vào bất lợi nhất. Một phân tích đầy đủ cần nêu cả hai khi hệ thống vừa cần hiệu năng thông thường tốt vừa phải chịu được dữ liệu bất thường hoặc đối kháng.
