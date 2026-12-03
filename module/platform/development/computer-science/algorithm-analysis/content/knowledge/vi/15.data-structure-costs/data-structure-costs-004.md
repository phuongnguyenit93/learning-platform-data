# Bảng băm: chi phí băm khóa, hệ số tải và va chạm

Bảng băm (*hash table*) lưu trữ các cặp khóa–giá trị bằng cách ánh xạ khóa đến một vị trí trong một mảng. Khi hàm băm phân bố khóa tốt và bảng được giữ ở mức tải phù hợp, thao tác tìm kiếm, thêm và xóa thường có thời gian kỳ vọng gần hằng số. Tuy nhiên, chi phí thực tế còn phụ thuộc vào độ dài khóa, cách xử lý va chạm, hệ số tải và chất lượng hàm băm.

Để phân tích đúng, cần tách ba phần: chi phí tính mã băm của khóa, chi phí tìm vị trí hoặc xử lý va chạm trong bảng, và chi phí so sánh khóa để xác nhận hai khóa có bằng nhau hay không. Chỉ nói thao tác bảng băm là \(O(1)\) mà không nêu giả thiết có thể che khuất các chi phí này.

## 1. Bảng băm và hàm băm

Giả sử bảng có \(m\) ô, đánh chỉ số từ 0 đến \(m-1\). Hàm băm ánh xạ khóa \(k\) thành một số nguyên không âm, sau đó dùng phép lấy dư để chọn ô:

\[
h(k)\in\mathbb{Z}_{\ge0}.
\]

Một cách xây dựng phổ biến là:

\[
\operatorname{index}(k)=h(k)\bmod m.
\]

Trong đó:

- \(k\) là khóa cần lưu hoặc tra cứu.
- \(h(k)\) là giá trị băm do hàm băm tạo ra.
- \(m\) là dung lượng bảng hiện tại.
- \(\operatorname{index}(k)\) là vị trí ban đầu được chọn trong bảng.

Hàm băm phải nhất quán với phép so sánh khóa: nếu hai khóa được xem là bằng nhau thì chúng phải tạo cùng mã băm. Chiều ngược lại không bắt buộc đúng. Hai khóa khác nhau có thể có cùng mã băm hoặc cùng vị trí trong bảng; đó là nguồn gốc của va chạm.

Ví dụ, một bảng có 10 ô có thể dùng vị trí ban đầu \(h(k)\bmod10\). Hai khóa khác nhau có mã băm lần lượt là 27 và 57 đều được ánh xạ đến ô 7. Bảng phải có cơ chế xử lý trường hợp này.

## 2. Chi phí tính mã băm của khóa

Chi phí tính \(h(k)\) phụ thuộc kiểu dữ liệu và cách cài đặt hàm băm. Gọi \(L(k)\) là độ dài biểu diễn của khóa, tính bằng số ký tự, byte hoặc bit theo cách phù hợp.

Một số trường hợp thường gặp:

- **Số nguyên trong một từ máy cố định:** có thể tính mã băm trong \(O(1)\) theo mô hình RAM.
- **Số nguyên lớn:** nếu phải đọc toàn bộ biểu diễn gồm \(B\) bit, chi phí thường là \(O(B)\).
- **Chuỗi ký tự dài \(L\):** hàm băm phổ biến phải duyệt các ký tự để trộn thông tin, nên chi phí là \(O(L)\).
- **Khóa dạng cấu trúc:** chi phí phụ thuộc số trường và tổng lượng dữ liệu mà hàm băm phải xem xét.

Ví dụ, để băm chuỗi "algorithm", một hàm băm đơn giản có thể đọc lần lượt từng ký tự và cập nhật trạng thái. Nếu chuỗi có \(L\) ký tự, chi phí tính mã băm thường là \(\Theta(L)\). Vì vậy, một lần tra cứu chuỗi dài không nhất thiết có chi phí hằng số theo độ dài khóa, dù số lần dò trong bảng là hằng số kỳ vọng.

Một số thư viện lưu hoặc ghi nhớ mã băm đã tính. Khi đó, các lần tra cứu lặp lại cùng một đối tượng có thể không cần duyệt lại toàn bộ khóa. Đây là tối ưu phụ thuộc thư viện và vòng đời đối tượng; phân tích tổng quát nên tính chi phí băm lần đầu, trừ khi đã nêu rõ mã băm được lưu sẵn.

## 3. Hệ số tải

Gọi \(n\) là số khóa đang được lưu và \(m\) là số ô của bảng. **Hệ số tải** (*load factor*) được định nghĩa:

\[
\boxed{\alpha=\frac{n}{m}.}
\]

Hệ số tải cho biết trung bình có bao nhiêu khóa trên mỗi ô bảng. Nó là chỉ báo quan trọng về mức độ va chạm và chi phí tìm kiếm.

Ví dụ, nếu bảng có \(m=16\) ô và lưu \(n=12\) khóa:

\[
\alpha=\frac{12}{16}=0.75.
\]

Khi tăng dung lượng bảng lên 32 ô mà vẫn giữ 12 khóa:

\[
\alpha=\frac{12}{32}=0.375.
\]

Thông thường, giảm hệ số tải làm giảm mức độ va chạm và số bước dò trung bình, nhưng cần nhiều bộ nhớ hơn. Tăng hệ số tải tiết kiệm bộ nhớ nhưng có thể khiến thao tác chậm đi.

Ý nghĩa và giới hạn của \(\alpha\) phụ thuộc cách xử lý va chạm:

- Với **dây chuyền (*separate chaining*)**, mỗi ô chứa một danh sách hoặc cấu trúc phụ; \(\alpha\) có thể lớn hơn 1.
- Với **địa chỉ mở (*open addressing*)**, mọi khóa nằm trực tiếp trong mảng; bảng thường phải giữ ít nhất một ô trống để quá trình dò thất bại có điểm dừng tự nhiên và để còn chỗ chèn, nên \(\alpha<1\).

## 4. Va chạm là gì?

Va chạm (*collision*) xảy ra khi hai khóa khác nhau được ánh xạ đến cùng vị trí ban đầu:

\[
k_1\ne k_2,\qquad h(k_1)\bmod m=h(k_2)\bmod m.
\]

Va chạm là điều không thể tránh khỏi khi số khóa có thể lớn hơn số ô bảng. Theo nguyên lý Dirichlet, nếu lưu nhiều hơn \(m\) khóa vào \(m\) ô thì ít nhất hai khóa phải dùng chung một vị trí. Ngay cả khi \(n\le m\), va chạm vẫn có thể xuất hiện vì hàm băm ánh xạ nhiều khóa tiềm năng vào cùng một ô.

Nếu mỗi khóa được ánh xạ độc lập và đều đến một trong \(m\) ô, xác suất hai khóa cụ thể va chạm là \(1/m\). Với \(n\) khóa, số cặp khóa kỳ vọng cùng vị trí ban đầu là:

\[
\mathbb{E}[\text{số cặp va chạm}]
=\binom n2\frac1m
=\frac{n(n-1)}{2m}.
\]

Đây là số cặp có cùng vị trí ban đầu, không phải số lượng ô bị va chạm hoặc số lần dò chính xác trong một cách cài đặt cụ thể. Khi \(n\) tăng so với \(m\), số cặp va chạm kỳ vọng tăng nhanh.

## 5. Xử lý va chạm bằng dây chuyền

Với dây chuyền, mỗi ô của bảng trỏ đến một danh sách liên kết hoặc một cấu trúc chứa các khóa cùng ánh xạ đến ô đó. Khi thêm khóa, thuật toán tính vị trí ban đầu rồi chèn khóa vào chuỗi tương ứng. Khi tìm kiếm, thuật toán duyệt các phần tử trong chuỗi để so sánh khóa.

<svg viewBox="0 0 340 196" width="100%" xmlns="http://www.w3.org/2000/svg">
  <g fill="none" stroke="currentColor" strokeWidth="1.5" opacity="0.75">
    <path d="M86 32 L128 32 L168 32 L208 32 M86 82 L128 82 L168 82 M86 132 L128 132"/>
    <path d="M52 32 L86 32 M52 82 L86 82 M52 132 L86 132"/>
  </g>
  <g fill="#2563EB" stroke="#1D4ED8" strokeWidth="1">
    <rect x="12" y="17" width="40" height="30" rx="5"/>
    <rect x="12" y="67" width="40" height="30" rx="5"/>
    <rect x="12" y="117" width="40" height="30" rx="5"/>
  </g>
  <g fill="#0F172A" fontSize="11" textAnchor="middle">
    <text x="32" y="36" fill="white">0</text>
    <text x="32" y="86" fill="white">1</text>
    <text x="32" y="136" fill="white">2</text>
  </g>
  <g fill="#DBEAFE" stroke="#2563EB" strokeWidth="1">
    <rect x="86" y="17" width="42" height="30" rx="5"/>
    <rect x="128" y="17" width="42" height="30" rx="5"/>
    <rect x="170" y="17" width="42" height="30" rx="5"/>
    <rect x="86" y="67" width="42" height="30" rx="5"/>
    <rect x="128" y="67" width="42" height="30" rx="5"/>
    <rect x="86" y="117" width="42" height="30" rx="5"/>
  </g>
  <g fill="#0F172A" fontSize="11" textAnchor="middle">
    <text x="107" y="36">K1</text><text x="149" y="36">K4</text><text x="191" y="36">K7</text>
    <text x="107" y="86">K2</text><text x="149" y="86">K5</text>
    <text x="107" y="136">K3</text>
  </g>
  <g fill="currentColor" fontSize="11">
    <text x="225" y="36">cùng bucket 0</text>
    <text x="183" y="86">bucket 1</text>
    <text x="143" y="136">bucket 2</text>
    <text x="12" y="177">Mỗi ô quản lý một chuỗi khóa.</text>
  </g>
</svg>

Nếu hàm băm phân bố đều các khóa, độ dài chuỗi trung bình là:

\[
\frac{n}{m}=\alpha.
\]

Vì vậy, với hệ số tải được giữ dưới một hằng số, số phần tử cần kiểm tra trong chuỗi có kỳ vọng \(O(1)\). Trong mô hình băm đều đơn giản:

- Tìm kiếm không thành công có số phần tử kỳ vọng phải kiểm tra bằng \(\alpha\).
- Tìm kiếm thành công có số phép so sánh kỳ vọng không quá khoảng \(1+\alpha/2\), nếu khóa được tìm phân bố đều trong tập khóa đã lưu và danh sách được tổ chức theo cách chèn thông dụng.

Các biểu thức này phụ thuộc giả thiết phân bố đều và mô hình thao tác. Nếu nhiều khóa tập trung vào cùng một ô, một chuỗi có thể dài đến \(n\), khiến tìm kiếm xấu nhất là \(O(n)\).

## 6. Xử lý va chạm bằng địa chỉ mở

Với địa chỉ mở, mỗi khóa được lưu trực tiếp trong một ô của mảng. Nếu vị trí ban đầu đã có khóa, thuật toán thử một dãy vị trí khác theo quy tắc dò (*probing sequence*) cho đến khi tìm được ô phù hợp.

Các cách dò phổ biến:

- **Dò tuyến tính:** thử lần lượt \(h(k), h(k)+1, h(k)+2,\ldots\) theo modulo \(m\).
- **Dò bậc hai:** khoảng cách giữa các lần dò tăng theo một biểu thức bậc hai.
- **Băm kép:** dùng một hàm băm thứ hai để xác định bước nhảy.

Ví dụ dò tuyến tính:

\[
h_i(k)=(h(k)+i)\bmod m,\qquad i=0,1,2,\ldots
\]

Nếu vị trí đầu tiên bị chiếm, thuật toán thử vị trí tiếp theo. Quá trình tìm kiếm phải đi theo cùng quy tắc dò đã dùng khi chèn; gặp một ô thực sự rỗng có thể kết luận khóa không tồn tại.

### Hiện tượng gom cụm

Với dò tuyến tính, các ô bị chiếm liên tiếp tạo thành cụm (*cluster*). Khóa mới rơi vào gần cụm có thể làm cụm dài thêm, khiến những lần tìm kiếm sau phải dò qua nhiều ô hơn. Hiện tượng này gọi là gom cụm sơ cấp (*primary clustering*).

Dò bậc hai và băm kép có thể giảm một số kiểu gom cụm, nhưng hiệu quả phụ thuộc quy tắc dò và các điều kiện toán học của bảng. Chẳng hạn, với băm kép, bước nhảy cần phù hợp với kích thước bảng để chuỗi dò có thể thăm mọi ô cần thiết.

## 7. Chi phí kỳ vọng của địa chỉ mở

Trong mô hình băm đều (*uniform hashing*), giả sử mỗi khóa có một thứ tự dò là một hoán vị đều trong \(m\) ô. Khi hệ số tải là \(\alpha=n/m<1\), các cận thường dùng cho số lần dò là:

- Tìm kiếm không thành công: kỳ vọng không quá

\[
\frac{1}{1-\alpha}.
\]

- Tìm kiếm thành công: cận kỳ vọng thường dùng là

\[
\frac{1}{\alpha}\ln\left(\frac{1}{1-\alpha}\right).
\]

Các cận này áp dụng trong mô hình băm đều lý tưởng; không nên dùng chúng như bảo đảm chính xác cho mọi cách dò thực tế. Với dò tuyến tính, gom cụm có thể làm số lần dò cao hơn mô hình lý tưởng.

Khi \(\alpha\) tiến gần 1, mẫu số \(1-\alpha\) tiến về 0, nên số lần dò không thành công có thể tăng mạnh. Điều này giải thích vì sao bảng địa chỉ mở thường cần giữ hệ số tải thấp hơn một ngưỡng nhất định và mở rộng trước khi bảng quá đầy.

| Hệ số tải \(\alpha\) | Cận kỳ vọng số lần dò không thành công \(1/(1-\alpha)\) |
|---:|---:|
| 0.50 | 2 |
| 0.70 | khoảng 3.33 |
| 0.75 | 4 |
| 0.90 | 10 |
| 0.95 | 20 |

## 8. Tách chi phí băm, dò và so sánh

Để phân tích một thao tác bảng băm, có thể dùng mô hình:

\[
\text{Chi phí}
=\text{chi phí băm khóa}
+\text{chi phí dò}
+\text{chi phí xác nhận khóa}.
\]

Giả sử khóa là chuỗi dài \(L\), hàm băm phải đọc toàn bộ chuỗi, số lần dò kỳ vọng là hằng số và phép so sánh khóa có chi phí tối đa \(O(L)\). Khi đó:

\[
\mathbb{E}[T_{\mathrm{lookup}}]=O(L+L)=O(L)
\]

trong mô hình có hệ số tải bị chặn và phân bố băm phù hợp. Nếu khóa là số nguyên có kích thước một từ máy, cả băm và so sánh có thể được xem là \(O(1)\), nên thao tác tra cứu có thời gian kỳ vọng \(O(1)\).

Với dây chuyền, số phép so sánh kỳ vọng thường là \(O(1+\alpha)\) dưới giả thiết băm đều. Với địa chỉ mở, số lần dò kỳ vọng phụ thuộc mạnh vào \(\alpha\). Nếu khóa có độ dài thay đổi, chi phí so sánh mỗi lần cũng có thể thay đổi theo độ dài tiền tố chung và nội dung khóa.

Do đó, phát biểu “tra cứu bảng băm \(O(1)\)” thường ngầm giả định:

1. Khóa có kích thước cố định hoặc chi phí tính mã băm được xem là hằng số.
2. Hệ số tải được giữ dưới một hằng số phù hợp.
3. Hàm băm phân bố khóa đủ đều.
4. Chi phí so sánh khóa được xem là hằng số.

Nếu một trong các giả định này không đúng, cần bổ sung chi phí tương ứng vào phân tích.

## 9. Trường hợp xấu nhất và đầu vào đối kháng

Hàm băm phân bố không tốt có thể đưa nhiều khóa khác nhau vào cùng một vị trí. Với dây chuyền, nếu toàn bộ \(n\) khóa nằm trong một chuỗi, tìm kiếm có thể cần \(O(n)\) phép so sánh. Với địa chỉ mở, cụm chiếm dụng dài có thể khiến thao tác dò cần \(O(n)\) bước.

Vì vậy, độ phức tạp xấu nhất của một thao tác tìm kiếm hoặc thêm khóa có thể là \(O(n)\), chưa kể chi phí tính mã băm và so sánh khóa. Một chuỗi \(n\) lần chèn trong trường hợp mỗi lần phải dò qua số ô tăng dần có thể tạo tổng chi phí \(O(n^2)\).

Nếu khóa đến từ người dùng hoặc nguồn không đáng tin cậy, kẻ tấn công có thể cố tình tạo nhiều khóa va chạm nếu biết hoặc đoán được hàm băm. Một số hệ thống dùng hàm băm có khóa bí mật hoặc cơ chế giới hạn tài nguyên để giảm nguy cơ tấn công gom cụm. Hàm băm mật mã và hàm băm dùng cho bảng băm có mục tiêu thiết kế khác nhau; không nên mặc định rằng một hàm nhanh luôn có khả năng chống đầu vào đối kháng.

## 10. Mở rộng bảng và chi phí tái băm

Khi số khóa tăng, bảng thường được cấp phát mảng lớn hơn để giảm hệ số tải. Quá trình này gọi là mở rộng (*resize*) và thường phải chèn lại các khóa vào bảng mới vì vị trí phụ thuộc vào dung lượng \(m\).

Một chiến lược phổ biến là tăng dung lượng theo hệ số cố định, ví dụ nhân đôi:

1. Khi \(\alpha\) vượt ngưỡng, cấp phát bảng mới có dung lượng khoảng \(2m\).
2. Duyệt các khóa đang lưu.
3. Tính vị trí mới và chèn từng khóa vào bảng mới.
4. Giải phóng bảng cũ.

Một lần mở rộng phải xử lý lại \(n\) khóa. Với giả thiết hàm băm phân bố tốt và mỗi lần chèn lại có chi phí kỳ vọng hằng số, chi phí kỳ vọng của một lần mở rộng là \(O(n)\). Tuy nhiên, nếu mọi khóa va chạm trong trường hợp xấu nhất, một lần tái chèn có thể tốn \(O(n^2)\). Khi dung lượng tăng theo cấp số nhân, các lần mở rộng xảy ra ngày càng thưa. Với khóa có kích thước cố định và giả thiết băm tốt nêu trên, tổng chi phí tái băm kỳ vọng qua \(n\) lần thêm là \(O(n)\), nên chi phí khấu hao kỳ vọng cho mỗi lần thêm là \(O(1)\), ngoài chi phí băm và xử lý va chạm thông thường.

Nếu độ dài khóa thay đổi, chi phí tính lại mã băm trong một lần tái băm tỷ lệ với tổng độ dài biểu diễn của các khóa được xử lý ở lần đó. Qua nhiều lần mở rộng, một khóa có thể được băm lại nhiều lần; tổng chi phí phụ thuộc cả độ dài khóa lẫn số lần nó được tái băm. Một số triển khai lưu mã băm đã tính để tránh đọc lại khóa, nhưng vẫn phải xử lý việc đặt khóa vào bảng mới.

### Ví dụ tăng dung lượng

Giả sử bảng ban đầu có 8 ô và ngưỡng tải là 0.75. Khi số khóa vượt quá \(8\cdot0.75=6\), bảng được mở rộng lên 16 ô. Nếu có 7 khóa sau khi mở rộng:

\[
\alpha_{\mathrm{new}}=\frac7{16}\approx0.4375.
\]

Việc mở rộng tạm thời tốn thêm thời gian và bộ nhớ để giữ hai bảng, nhưng hệ số tải giảm, làm các thao tác tiếp theo thường nhanh hơn.

## 11. Xóa khóa và dấu đánh dấu

Trong địa chỉ mở, xóa một khóa bằng cách biến ô của nó thành rỗng hoàn toàn có thể làm hỏng chuỗi dò. Một khóa được chèn sau vị trí đó có thể không còn được tìm thấy vì quá trình tìm kiếm dừng tại ô rỗng đầu tiên.

Một cách xử lý là dùng dấu đánh dấu đã xóa (*tombstone*):

- Ô trống thực sự cho biết chưa có khóa nào trong chuỗi dò đi qua vị trí đó.
- Ô chứa khóa lưu trữ một phần tử đang hoạt động.
- Ô tombstone đã từng chứa khóa nhưng được xóa; quá trình tìm kiếm phải tiếp tục đi qua ô này.

Khi có nhiều tombstone, dù số khóa đang hoạt động không lớn, chuỗi dò vẫn có thể dài. Vì thế, với địa chỉ mở cần phân biệt:

\[
\alpha_{\mathrm{live}}=\frac{\text{số khóa đang hoạt động}}{m}
\]

và hệ số chiếm dụng hiệu dụng:

\[
\alpha_{\mathrm{effective}}
=\frac{\text{số khóa đang hoạt động}+\text{số tombstone}}{m}.
\]

Hệ số hiệu dụng phản ánh số ô không còn rỗng thực sự và thường liên quan trực tiếp hơn đến chi phí dò. Một lần tái tạo bảng có thể loại bỏ tombstone và rút ngắn các chuỗi dò.

## 12. Bảng tổng hợp chi phí

| Thành phần | Giả thiết | Chi phí điển hình |
|---|---|---|
| Tính hash của khóa | Khóa có độ dài \(L\), cần đọc toàn bộ | \(O(L)\) |
| Băm số nguyên một từ | Mô hình RAM, từ có độ rộng cố định | \(O(1)\) |
| Tra cứu chaining | Băm đều, \(\alpha=O(1)\), so sánh khóa hằng số | Kỳ vọng \(O(1)\) |
| Tra cứu open addressing | Băm đều, \(\alpha\) bị chặn dưới 1 một khoảng hằng số | Kỳ vọng \(O(1)\) |
| Tra cứu xấu nhất | Nhiều khóa va chạm hoặc cụm dò dài | \(O(n)\) phép dò/so sánh |
| Resize và rehash | Tái chèn \(n\) khóa | \(O(n)\) cho một lần mở rộng |
| Chèn khấu hao | Tăng dung lượng theo cấp số nhân, khóa kích thước cố định | \(O(1)\) mỗi lần chèn, chưa kể chi phí va chạm ngoài mô hình |

Các cận trong bảng mô tả phần chi phí bảng băm theo các giả thiết đã nêu. Nếu khóa có độ dài thay đổi, cần cộng chi phí tính hash và so sánh khóa. Nếu hàm băm không phân bố đều hoặc hệ số tải quá cao, chi phí kỳ vọng có thể lớn hơn.

## 13. Quy trình phân tích một thao tác bảng băm

Khi đánh giá thao tác tìm kiếm, thêm hoặc xóa, hãy làm theo các bước:

1. Xác định kiểu khóa và độ dài biểu diễn \(L\); tính chi phí tạo mã băm.
2. Xác định dung lượng bảng \(m\), số khóa \(n\) và hệ số tải \(\alpha=n/m\).
3. Xác định cơ chế xử lý va chạm: chaining hay open addressing.
4. Với chaining, ước lượng độ dài chuỗi và số phép so sánh khóa; với open addressing, ước lượng số lần dò theo mô hình băm và hệ số tải.
5. Tính riêng chi phí xác nhận khóa bằng phép so sánh bằng.
6. Phân biệt cận kỳ vọng với cận xấu nhất; nêu rõ giả thiết về hàm băm và phân bố khóa.
7. Nếu có resize hoặc xóa bằng tombstone, tính chi phí tái băm hoặc hệ số chiếm dụng hiệu dụng.
8. Kết hợp các thành phần để đưa ra cận thời gian và bộ nhớ phù hợp với thao tác đang xét.

Ví dụ, tra cứu một chuỗi dài \(L\) trong bảng chaining có \(\alpha\le1\), hàm băm phải đọc toàn bộ chuỗi và số khóa cần so sánh kỳ vọng là hằng số. Nếu mỗi phép so sánh có thể đọc \(O(L)\) ký tự, cận kỳ vọng tổng quát là \(O(L)\), dù số nút chuỗi được duyệt kỳ vọng là \(O(1)\).

## 14. Những lỗi thường gặp

- **Coi chi phí băm luôn là hằng số:** chuỗi dài hoặc số nguyên lớn có thể cần đọc nhiều byte hoặc bit.
- **Nhầm hệ số tải với xác suất va chạm:** \(\alpha\) là số khóa chia cho số ô; xác suất va chạm còn phụ thuộc phân bố hàm băm và số khóa.
- **Cho rằng va chạm chỉ xảy ra khi bảng đầy:** hai khóa khác nhau có thể cùng vị trí ngay cả khi còn nhiều ô trống.
- **Áp dụng cận kỳ vọng cho mọi đầu vào:** băm đều là giả thiết mô hình, không phải bảo đảm cho mọi hàm băm và mọi tập khóa.
- **Bỏ qua chi phí so sánh:** sau khi dò đến một ứng viên, thuật toán vẫn phải xác nhận khóa có bằng khóa cần tìm hay không.
- **Đẩy hệ số tải địa chỉ mở quá gần 1:** số lần dò có thể tăng mạnh, nhất là khi tìm kiếm không thành công.
- **Không tính tombstone:** ô đã xóa vẫn có thể kéo dài chuỗi dò.
- **Coi resize là miễn phí:** một lần tái băm tốn \(O(n)\), dù chi phí chèn có thể là \(O(1)\) khấu hao khi tăng dung lượng theo cấp số nhân.
- **Bỏ qua đầu vào đối kháng:** nhiều khóa va chạm có thể khiến thời gian xấu nhất tăng lên tuyến tính.

Bảng băm có thể cung cấp thao tác rất nhanh khi hàm băm phân bố tốt, hệ số tải được kiểm soát và chi phí xử lý khóa phù hợp với mô hình. Phân tích tách riêng chi phí băm, hệ số tải, va chạm, so sánh và tái băm giúp giải thích rõ khi nào cận kỳ vọng gần \(O(1)\) có ý nghĩa và khi nào thao tác có thể chậm đến \(O(n)\).
