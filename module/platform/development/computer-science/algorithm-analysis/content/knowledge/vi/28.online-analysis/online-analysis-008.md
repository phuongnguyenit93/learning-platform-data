# Phân tích pha hoặc thế năng trong chứng minh cạnh tranh

Thuật toán trực tuyến (online algorithm) phải xử lý từng yêu cầu khi yêu cầu đó xuất hiện, trong khi chưa biết toàn bộ phần còn lại của đầu vào. Vì không có thông tin tương lai, ta thường không thể so sánh nó bằng cách chỉ đếm số phép toán trên một đầu vào đã biết trước. **Phân tích cạnh tranh** so sánh chi phí của thuật toán trực tuyến với chi phí của một thuật toán tối ưu ngoại tuyến trên cùng chuỗi yêu cầu.

Hai kỹ thuật thường dùng để chứng minh một cận cạnh tranh là phân tích pha (phase analysis) và phương pháp thế năng (potential method). Phân tích pha chia chuỗi yêu cầu thành các đoạn có cấu trúc dễ kiểm soát; phương pháp thế năng gán một đại lượng cho trạng thái để theo dõi phần chi phí được tích lũy hoặc bù trừ qua các bước. Cả hai giúp chuyển lập luận cục bộ thành một cận tổng thể.

## 1. Mô hình và tỷ số cạnh tranh

Một thuật toán trực tuyến nhận chuỗi yêu cầu:

\[
\sigma=(r_1,r_2,\ldots,r_T).
\]

Khi xử lý \(r_i\), thuật toán chỉ được dựa vào các yêu cầu \(r_1,\ldots,r_i\), trạng thái hiện tại và thông tin đã biết. Thuật toán ngoại tuyến (offline) có thể biết toàn bộ chuỗi \(\sigma\) trước khi quyết định.

Gọi:

- \(ALG(\sigma)\) là tổng chi phí thuật toán trực tuyến trên chuỗi \(\sigma\).
- \(OPT(\sigma)\) là chi phí nhỏ nhất mà một thuật toán ngoại tuyến có thể đạt được trên cùng chuỗi đó.

Ta nói thuật toán là \(c\)-competitive nếu tồn tại một hằng số cộng \(\beta\geq0\), không phụ thuộc chuỗi yêu cầu, sao cho:

\[
ALG(\sigma)\leq c\cdot OPT(\sigma)+\beta
\]

với mọi chuỗi \(\sigma\). Hằng số \(c\) là tỷ số cạnh tranh; \(\beta\) xử lý các chi phí khởi tạo hoặc các trường hợp đầu vào ngắn.

Một chứng minh cạnh tranh cần nêu rõ mô hình chi phí, trạng thái ban đầu và loại đối thủ ngoại tuyến. Với thuật toán ngẫu nhiên, còn phải xác định đối thủ có thể chọn chuỗi sau khi biết kết quả ngẫu nhiên hay phải chọn chuỗi trước khi thấy các lựa chọn ngẫu nhiên.

## 2. Phân tích pha: chia chuỗi thành các đoạn có cấu trúc

Phân tích pha chia chuỗi yêu cầu thành các đoạn liên tiếp, gọi là pha. Ranh giới pha được chọn sao cho mỗi pha có một tính chất dễ đếm, chẳng hạn chứa không quá \(k\) phần tử phân biệt hoặc không vượt quá một ngân sách nào đó.

Sau khi có phân hoạch:

1. Chặn chi phí của thuật toán trực tuyến trong từng pha.
2. Chứng minh thuật toán ngoại tuyến phải trả một chi phí tối thiểu trên một pha hoặc một nhóm pha.
3. Cộng các cận theo pha để thu được quan hệ giữa \(ALG\) và \(OPT\).

Phân hoạch phải được định nghĩa chỉ từ chuỗi yêu cầu và tham số bài toán, không phụ thuộc vào việc thuật toán trực tuyến đã xử lý pha đó tốt hay xấu. Nếu ranh giới pha được chọn tùy ý sau khi biết kết quả phân tích, lập luận có thể không còn đúng cho mọi đầu vào.

## 3. Ví dụ: phân tích pha cho bài toán paging

Trong bài toán paging, hệ thống có cache chứa tối đa \(k\) trang. Mỗi yêu cầu là một trang cần truy cập:

- Nếu trang đã ở trong cache, ta có một lần hit với chi phí 0.
- Nếu trang chưa ở trong cache, ta có một lần fault; trang phải được nạp vào cache và có thể phải thay một trang khác.

Thuật toán LRU (Least Recently Used) thay trang ít được sử dụng gần đây nhất khi xảy ra fault. Ta sẽ dùng phân tích pha để chứng minh một cận cạnh tranh đơn giản cho LRU.

### 3.1. Định nghĩa pha

Chia chuỗi yêu cầu thành các pha cực đại sao cho mỗi pha chứa không quá \(k\) trang phân biệt. Một pha kết thúc ngay trước yêu cầu đầu tiên làm số trang phân biệt trong pha vượt quá \(k\); yêu cầu đó bắt đầu pha kế tiếp.

Vì vậy, mọi pha trừ pha cuối đều chứa đúng \(k\) trang phân biệt. Gọi \(P\) là tổng số pha.

### 3.2. Chi phí của LRU trong một pha

Trong một pha có không quá \(k\) trang phân biệt, LRU gây nhiều nhất \(k\) fault:

- Mỗi trang phân biệt có thể gây một fault ở lần xuất hiện đầu tiên trong pha nếu nó chưa ở cache.
- Sau khi tất cả các trang phân biệt của pha đã được nạp, số trang cần dùng trong pha không vượt quá dung lượng cache \(k\).
- Không có trang mới thứ \(k+1\) xuất hiện trong cùng pha để buộc LRU phải đẩy một trang của pha ra khỏi cache.

Do đó:

\[
ALG(\sigma)\leq kP.
\]

### 3.3. Cận dưới cho OPT trên các cặp pha

Xét hai pha liên tiếp, trong đó pha đầu không phải pha cuối và chứa đúng \(k\) trang phân biệt. Trang đầu tiên của pha tiếp theo không nằm trong tập trang của pha trước, theo cách định nghĩa ranh giới pha.

Ta chứng minh OPT phải có ít nhất một fault trong hợp của hai pha này:

- Nếu OPT có một fault trong pha đầu, ta đã có chi phí cần tìm.
- Nếu OPT không có fault nào trong pha đầu, cache của OPT phải giữ được cả \(k\) trang phân biệt của pha đó trong lúc chúng được yêu cầu. Vì cache chỉ chứa được \(k\) trang, nó không thể đồng thời giữ trang mới bắt đầu pha kế tiếp. Trang mới đó chưa được yêu cầu trong pha trước nên không thể được nạp trong pha trước. Vì vậy, yêu cầu đầu tiên của pha tiếp theo gây một fault.

Ghép các pha thành những cặp rời nhau \((1,2),(3,4),\ldots\). Mỗi cặp có ít nhất một fault của OPT, nên:

\[
OPT(\sigma)\geq \left\lfloor\frac{P}{2}\right\rfloor.
\]

Kết hợp với \(ALG(\sigma)\leq kP\), ta có:

\[
ALG(\sigma)\leq 2k\cdot OPT(\sigma)+k.
\]

Vậy phân tích pha đơn giản này chứng minh LRU là \(2k\)-competitive với hằng số cộng \(k\) trong mô hình paging chuẩn. Đây là một cận đủ để minh họa kỹ thuật; các chứng minh tinh hơn có thể đạt cận cạnh tranh \(k\) cho LRU.

## 4. Phương pháp thế năng

Phương pháp thế năng (potential method) gán một giá trị không âm \(\Phi_i\) cho trạng thái sau khi xử lý yêu cầu thứ \(i\). Giá trị này biểu diễn một dạng “công việc tiềm ẩn” hoặc mức chênh lệch trạng thái giữa thuật toán trực tuyến và thuật toán ngoại tuyến.

Gọi:

- \(c_i^{ALG}\) là chi phí thực tế của thuật toán trực tuyến ở bước \(i\).
- \(c_i^{OPT}\) là chi phí mà một lời giải ngoại tuyến tối ưu đã chọn phải trả cho yêu cầu \(i\).
- \(\Phi_i\) là thế năng sau bước \(i\), với \(\Phi_i\geq0\).

Định nghĩa chi phí khấu hao của thuật toán trực tuyến:

\[
\widehat c_i=c_i^{ALG}+\Phi_i-\Phi_{i-1}.
\]

Nếu có thể chứng minh cho mọi bước:

\[
\widehat c_i\leq
c\cdot c_i^{OPT}+\delta_i,
\]

và tổng các số hạng phụ bị chặn bởi một hằng số \(\sum_i\delta_i\leq\beta\), thì cộng qua mọi bước:

\[
\sum_{i=1}^{T}c_i^{ALG}
+\Phi_T-\Phi_0
\leq
c\sum_{i=1}^{T}c_i^{OPT}+\beta.
\]

Chọn \(\Phi_0=0\) và dùng \(\Phi_T\geq0\), ta thu được:

\[
ALG(\sigma)\leq c\cdot OPT(\sigma)+\beta.
\]

Các số hạng thế năng triệt tiêu theo kiểu tổng lồng (telescoping sum). Một bước có thể làm thế năng tăng, khiến chi phí khấu hao lớn hơn chi phí thực tế; một bước khác có thể làm thế năng giảm và “trả lại” phần chi phí đã tích lũy. Điều cần chứng minh là tổng chi phí khấu hao bị chặn bởi chi phí ngoại tuyến nhân với tỷ số cạnh tranh.

## 5. Cách thiết kế một hàm thế năng

Một hàm thế năng hữu ích thường phản ánh sự khác biệt giữa trạng thái của thuật toán trực tuyến và trạng thái của lời giải ngoại tuyến. Có thể thiết kế theo các bước:

1. **Chọn trạng thái cần so sánh.** Xác định dữ liệu mà thuật toán trực tuyến đang giữ và dữ liệu mà lời giải ngoại tuyến giữ sau cùng yêu cầu.
2. **Định nghĩa độ lệch.** Chọn đại lượng đo mức khác biệt, số phần tử chưa được chuẩn bị hoặc số thao tác có thể phải trả trong tương lai.
3. **Bảo đảm không âm.** Thường chọn \(\Phi_i\geq0\) để bỏ số hạng \(-\Phi_T\) khi cộng các bất đẳng thức.
4. **Tính thay đổi theo từng loại bước.** Xét riêng hit, fault, thay thế, chèn, xóa hoặc quyết định mua/thuê tùy bài toán.
5. **Chứng minh bất đẳng thức cục bộ.** Mục tiêu là chặn \(c_i^{ALG}+\Delta\Phi_i\) bằng một bội của chi phí ngoại tuyến cộng số hạng phụ.
6. **Cộng theo toàn bộ chuỗi.** Kiểm tra thế năng ban đầu và cuối cùng để suy ra cận cạnh tranh.

Thế năng không cần là một đại lượng vật lý. Nó có thể là số trang cache khác nhau giữa hai trạng thái, số phần tử mất trật tự trong một danh sách hoặc một hàm khoảng cách giữa trạng thái thuật toán và trạng thái chuẩn.

### 5.1. Vì sao không thể chọn thế năng tùy ý?

Nếu thế năng có thể âm rất lớn ở cuối chuỗi, tổng khấu hao có thể nhỏ hơn chi phí thực tế mà không tạo ra một cận cạnh tranh hợp lệ. Nếu thế năng tăng quá nhanh, bất đẳng thức cục bộ có thể không chứng minh được. Vì vậy cần kiểm tra đồng thời:

- Giá trị ban đầu có được kiểm soát không?
- Thế năng có luôn không âm không?
- Mỗi loại thao tác làm thế năng thay đổi bao nhiêu?
- Tổng chi phí ngoại tuyến được dùng trong bất đẳng thức có đúng là chi phí của một lời giải tối ưu cố định trên toàn chuỗi không?

## 6. Phân tích pha và phương pháp thế năng khác nhau thế nào?

| Khía cạnh | Phân tích pha | Phương pháp thế năng |
|---|---|---|
| Đơn vị lập luận | Một pha hoặc một nhóm pha | Một yêu cầu hoặc một thao tác |
| Đại lượng theo dõi | Số yêu cầu, số phần tử phân biệt hoặc chi phí trong pha | Giá trị \(\Phi\) của trạng thái |
| Cách cộng cận | Cộng chi phí theo pha | Cộng chi phí khấu hao và triệt tiêu thế năng |
| Phù hợp khi | Chuỗi có thể chia thành các đoạn có cấu trúc rõ | Trạng thái thay đổi qua từng thao tác và có thể định lượng độ lệch |
| Khó khăn chính | Chứng minh OPT phải trả chi phí trên pha hoặc nhóm pha | Tìm thế năng có bất đẳng thức cục bộ đúng |

Hai kỹ thuật có thể bổ trợ nhau. Phân tích pha thường cho một cách nhìn toàn cục dễ hiểu; thế năng cho phép theo dõi chi tiết hơn cách chi phí được chuyển giữa các bước. Một chứng minh có thể dùng pha để xác định đại lượng cần đo, rồi dùng thế năng để định lượng sự thay đổi của đại lượng đó.

## 7. Đối thủ và mô hình đánh giá

Trong phân tích cạnh tranh, đối thủ ngoại tuyến biết trước toàn bộ chuỗi yêu cầu. Tuy nhiên, cách chuỗi được chọn còn phụ thuộc thuật toán:

- Với thuật toán tất định, có thể xét chuỗi xấu nhất đối với thuật toán.
- Với thuật toán ngẫu nhiên, một **oblivious adversary** chọn chuỗi mà không quan sát các lựa chọn ngẫu nhiên của thuật toán.
- Một **adaptive adversary** có thể chọn yêu cầu tiếp theo dựa trên hành vi hoặc trạng thái đã quan sát; mô hình này mạnh hơn và cần được nêu rõ.

Đối với thuật toán ngẫu nhiên, thường cần phát biểu dạng:

\[
\mathbb{E}[ALG(\sigma)]\leq c\cdot OPT(\sigma)+\beta
\]

trong mô hình đối thủ đã xác định. Không nên bỏ kỳ vọng hoặc thay đổi loại đối thủ giữa phần giả thiết và phần kết luận.

## 8. Những lỗi thường gặp trong chứng minh cạnh tranh

1. **So sánh với một thuật toán ngoại tuyến tùy ý.** Cần so sánh với chi phí tối ưu \(OPT\), hoặc chứng minh thuật toán ngoại tuyến đang xét có chi phí không vượt quá một cận của \(OPT\).
2. **Quên hằng số cộng.** Một số thuật toán có chi phí khởi tạo; tỷ số cạnh tranh thường cần dạng \(ALG\leq cOPT+\beta\).
3. **Đếm pha không nhất quán.** Mỗi pha phải được định nghĩa bằng cùng một quy tắc và ranh giới phải được xác định rõ.
4. **Đếm trùng fault của OPT.** Khi dùng các cặp pha, cần chọn các cặp rời nhau hoặc chứng minh rõ mỗi fault chỉ được tính một lần.
5. **Thế năng cuối âm.** Nếu \(\Phi_T\) không được chặn dưới, không thể đơn giản bỏ số hạng cuối khi cộng bất đẳng thức.
6. **Nhầm chi phí khấu hao với chi phí thực tế.** Phải giữ số hạng \(\Phi_i-\Phi_{i-1}\) và chỉ triệt tiêu sau khi cộng toàn bộ chuỗi.
7. **Không nêu mô hình đối thủ.** Kết quả cho đối thủ oblivious không tự động áp dụng cho đối thủ adaptive.

## 9. Quy trình xây dựng một chứng minh

Khi phân tích một thuật toán trực tuyến, hãy làm theo trình tự:

1. Xác định yêu cầu, trạng thái, chi phí và thông tin thuật toán được phép biết.
2. Định nghĩa thuật toán ngoại tuyến tối ưu và ký hiệu \(OPT\).
3. Chọn tỷ số cạnh tranh mục tiêu \(c\), cùng hằng số cộng nếu cần.
4. Nếu dùng phân tích pha, định nghĩa ranh giới pha và tìm cận trên cho thuật toán trực tuyến cùng cận dưới cho OPT.
5. Nếu dùng thế năng, định nghĩa \(\Phi\), chứng minh \(\Phi\geq0\) và bất đẳng thức chi phí khấu hao cho từng bước.
6. Cộng các cận, kiểm tra các số hạng đầu-cuối và bảo đảm không đếm trùng chi phí.
7. Nêu rõ kết luận áp dụng cho mọi chuỗi, cho kỳ vọng hay cho một mô hình đối thủ cụ thể.

Phân tích pha biến chuỗi yêu cầu thành các đoạn có thể đếm; phương pháp thế năng biến thay đổi trạng thái thành một khoản chi phí khấu hao có thể cộng dồn. Cả hai kỹ thuật đều nhằm chứng minh một bất đẳng thức toàn cục giữa chi phí trực tuyến và chi phí tối ưu ngoại tuyến, đồng thời làm rõ giả thiết nào khiến cận cạnh tranh có hiệu lực.
