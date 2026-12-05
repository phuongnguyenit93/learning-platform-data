# Thuật toán ngẫu nhiên với đối thủ không thích nghi hoặc có thích nghi

Trong phân tích thuật toán trực tuyến, đầu vào xuất hiện dần theo thời gian. Thuật toán phải đưa ra quyết định khi mới biết phần đầu vào đã đến, trong khi các yêu cầu tương lai còn chưa được tiết lộ. Một thuật toán ngẫu nhiên dùng các bit ngẫu nhiên nội bộ để lựa chọn giữa nhiều hành động hợp lệ. Kết quả của nó vì vậy có thể khác nhau giữa hai lần chạy trên cùng một chuỗi yêu cầu.

Để đánh giá công bằng thuật toán như vậy, ta cần nói rõ ai tạo ra chuỗi yêu cầu và người tạo chuỗi đó biết những gì. **Đối thủ không thích nghi** (*oblivious adversary*) chọn toàn bộ chuỗi đầu vào trước khi các bit ngẫu nhiên của thuật toán được tung. **Đối thủ có thích nghi** (*adaptive adversary*) có thể quan sát lịch sử đã diễn ra, bao gồm các quyết định công khai của thuật toán, rồi chọn yêu cầu tiếp theo dựa trên lịch sử ấy. Một mô hình mạnh hơn có thể cho đối thủ biết cả lựa chọn ngẫu nhiên hiện tại trước khi nó quyết định yêu cầu; đây là giả định cần nêu riêng vì nó có thể làm mất lợi ích của ngẫu nhiên hóa.

Sự khác biệt này ảnh hưởng trực tiếp đến bảo đảm kỳ vọng. Với đối thủ không thích nghi, chuỗi đầu vào được cố định và kỳ vọng chỉ lấy theo các bit ngẫu nhiên của thuật toán. Với đối thủ có thích nghi, chuỗi đầu vào có thể phụ thuộc vào những quyết định ngẫu nhiên đã được bộc lộ; ta phải phân tích đồng thời ngẫu nhiên của thuật toán và chiến lược chọn yêu cầu của đối thủ.

Bài học thuộc môn **Computer Science Algorithm Analysis**, nơi ta đánh giá tính đúng đắn, thời gian, bộ nhớ và chất lượng thuật toán theo quy mô đầu vào. Ta sẽ xây dựng mô hình đối thủ, viết bảo đảm cạnh tranh theo kỳ vọng, so sánh các mức quan sát của đối thủ, phân tích ví dụ chọn tài nguyên trực tuyến, và giới thiệu nguyên lý Yao để chứng minh cận dưới cho thuật toán ngẫu nhiên.

Sau bài học, bạn có thể:

- Phân biệt thuật toán trực tuyến với thuật toán biết trước toàn bộ đầu vào.
- Giải thích vai trò của các bit ngẫu nhiên nội bộ trong thuật toán.
- Định nghĩa đối thủ không thích nghi và đối thủ có thích nghi.
- Phân biệt đối thủ chỉ thấy lịch sử đã công khai với đối thủ biết cả bit ngẫu nhiên chưa được sử dụng.
- Viết bảo đảm cạnh tranh theo kỳ vọng cho một chuỗi đầu vào cố định.
- Phân tích cách chuỗi yêu cầu thay đổi khi đối thủ thích nghi với quyết định trước đó.
- So sánh chi phí kỳ vọng, chi phí xấu nhất và bảo đảm xác suất cao.
- Dùng ví dụ để nhận diện khi nào ngẫu nhiên hóa tạo lợi thế.
- Mô tả nguyên lý Yao và quy trình dùng phân phối đầu vào để chứng minh cận dưới.
- Nêu rõ mô hình đối thủ khi báo cáo kết quả phân tích thuật toán.

## 1. Thuật toán trực tuyến và nguồn ngẫu nhiên

Một thuật toán trực tuyến xử lý yêu cầu theo thứ tự xuất hiện. Khi nhận yêu cầu thứ \(t\), thuật toán biết:

- Các yêu cầu đã đến từ đầu đến thời điểm \(t\).
- Trạng thái hiện tại do những quyết định trước tạo ra.
- Các thông tin công khai khác mà mô hình cho phép.

Thuật toán không biết các yêu cầu tương lai, trừ khi bài toán quy định có thông tin dự báo hoặc lời hứa bổ sung.

### Quyết định trực tuyến

Ví dụ, một hệ thống lưu trữ có dung lượng bộ nhớ đệm hữu hạn. Khi một trang dữ liệu được yêu cầu:

- Nếu trang đang có trong bộ nhớ đệm, hệ thống phục vụ ngay.
- Nếu trang chưa có, hệ thống phải nạp trang.
- Nếu bộ nhớ đệm đã đầy, hệ thống phải chọn trang nào bị loại bỏ.

Quyết định loại bỏ có ảnh hưởng đến chi phí của các yêu cầu sau. Thuật toán phải quyết định dựa trên trạng thái hiện tại mà không biết chắc trang nào sẽ được yêu cầu tiếp theo.

### Ngẫu nhiên hóa nội bộ

Một thuật toán ngẫu nhiên có thể dùng bit ngẫu nhiên để:

- Chọn một phần tử đại diện.
- Phân phối yêu cầu vào các máy chủ.
- Chọn trang hoặc mục cần loại bỏ.
- Phá vỡ thế hòa giữa các lựa chọn.
- Xáo trộn thứ tự xử lý.
- Chọn một cấu trúc dữ liệu hoặc nhánh thuật toán.

Gọi \(R\) là toàn bộ nguồn ngẫu nhiên nội bộ. Khi cố định đầu vào \(\sigma\), kết quả chạy có thể được viết:

\[
A(\sigma;R).
\]

Chi phí chạy là biến ngẫu nhiên:

\[
C_A(\sigma;R).
\]

Kỳ vọng theo ngẫu nhiên của thuật toán là:

\[
\mathbb{E}_R[C_A(\sigma;R)].
\]

Ký hiệu này làm rõ rằng đầu vào đang được giữ cố định, còn các bit ngẫu nhiên có thể thay đổi.

### Ngẫu nhiên của thuật toán và ngẫu nhiên của đầu vào

Hai nguồn ngẫu nhiên này khác nhau:

- **Thuật toán ngẫu nhiên:** đầu vào có thể cố định, thuật toán tự tung bit ngẫu nhiên.
- **Đầu vào ngẫu nhiên:** thuật toán có thể hoàn toàn xác định, nhưng chuỗi đầu vào được lấy từ một phân phối xác suất.

Một phân tích trung bình trên dữ liệu ngẫu nhiên không tự động là phân tích thuật toán ngẫu nhiên. Khi có cả hai nguồn, cần ghi rõ kỳ vọng được lấy theo nguồn nào:

\[
\mathbb{E}_{\sigma,R}[C_A(\sigma;R)].
\]

Nếu đầu vào được tạo độc lập với các bit ngẫu nhiên của thuật toán, phân phối đầu vào và phân phối ngẫu nhiên nội bộ có thể được phân tích riêng rồi kết hợp.

## 2. Đối thủ trong phân tích trực tuyến

Đối thủ là mô hình dùng để mô tả cách chuỗi yêu cầu được tạo ra. Đối thủ không nhất thiết là một người thực; nó có thể là quy tắc toán học chọn đầu vào nhằm làm thuật toán tốn kém nhất.

Một kết quả phân tích chỉ có ý nghĩa khi nêu rõ đối thủ được phép quan sát gì và được quyết định vào thời điểm nào.

### Đối thủ không thích nghi

Đối thủ không thích nghi chọn toàn bộ chuỗi đầu vào trước khi thuật toán tung các bit ngẫu nhiên.

Gọi chuỗi đó là \(\sigma\). Đối thủ có thể biết thuật toán, biết phân phối ngẫu nhiên và chọn chuỗi khó nhất đối với thuật toán nói chung. Tuy nhiên, nó không biết kết quả của lần tung ngẫu nhiên cụ thể sẽ xảy ra trong lần chạy.

Với \(\sigma\) cố định, ta đánh giá:

\[
\mathbb{E}_R[C_A(\sigma;R)].
\]

Điểm quan trọng: đối thủ không thích nghi không có nghĩa là chọn đầu vào một cách ngây thơ hoặc ngẫu nhiên. Nó có thể chọn chuỗi xấu nhất, miễn là quyết định đó không phụ thuộc vào kết quả các bit ngẫu nhiên chưa được thuật toán sử dụng tại lần chạy đang xét.

### Đối thủ có thích nghi

Đối thủ có thích nghi chọn yêu cầu tiếp theo dựa trên lịch sử đã quan sát. Lịch sử có thể gồm:

- Các yêu cầu đã gửi.
- Các hành động công khai của thuật toán.
- Trạng thái hoặc kết quả mà hệ thống để lộ.
- Các lần thành công, thất bại, nạp dữ liệu hoặc loại bỏ đã xảy ra.

Ký hiệu \(h_t\) là lịch sử trước yêu cầu thứ \(t\). Chiến lược đối thủ có thể chọn:

\[
\sigma_t=f(h_t).
\]

Vì quyết định ngẫu nhiên trước đó của thuật toán có thể xuất hiện trong \(h_t\), chuỗi yêu cầu được tạo ra có thể phụ thuộc vào ngẫu nhiên nội bộ.

### Đối thủ có thích nghi nhưng không biết tương lai

Trong mô hình thường dùng cho thuật toán trực tuyến, đối thủ có thể quan sát những gì thuật toán đã bộc lộ và chọn yêu cầu tiếp theo, nhưng không biết trước các bit ngẫu nhiên độc lập mà thuật toán chưa tung.

Đây là mô hình **không nhìn trước** (*nonanticipating*) theo nghĩa đối thủ không dự đoán được các lựa chọn ngẫu nhiên tương lai. Thuật toán vẫn có thể giữ lợi thế nhờ các bit mới được lấy độc lập sau khi yêu cầu hiện tại đã được chọn.

### Đối thủ biết bit ngẫu nhiên hiện tại

Một mô hình mạnh hơn cho phép đối thủ biết kết quả lựa chọn ngẫu nhiên của thuật toán trước khi chọn yêu cầu tương ứng. Khi đó, nó có thể cố tình chọn đầu vào gây bất lợi cho đúng hành động vừa được chọn.

Nếu thuật toán chọn một hành động ngẫu nhiên nhằm che giấu quyết định với đối thủ, giả định đối thủ nhìn thấy bit ngẫu nhiên đó sẽ loại bỏ sự che giấu. Nhiều bảo đảm ngẫu nhiên không còn đúng trong mô hình mạnh này.

Vì thuật ngữ adaptive adversary đôi khi được dùng với các mức quan sát khác nhau trong tài liệu, khi trình bày một định lý hãy mô tả quyền quan sát cụ thể thay vì chỉ ghi nhãn adaptive.

## 3. Bảng so sánh các mô hình đối thủ

| Mô hình | Thời điểm chọn yêu cầu | Có thể dùng lịch sử quyết định trước? | Biết bit ngẫu nhiên tương lai? |
|---|---|---|---|
| Không thích nghi | Cố định toàn bộ chuỗi trước lần chạy | Không cần thích nghi theo lịch sử của lần chạy | Không |
| Có thích nghi, không nhìn trước | Chọn từng yêu cầu dựa trên lịch sử đã công khai | Có | Không |
| Biết lựa chọn hiện tại | Chọn yêu cầu sau khi thấy hành động ngẫu nhiên hiện tại | Có, kể cả hành động vừa lộ | Mô hình có thể giả định biết lựa chọn liên quan trước khi yêu cầu được chốt |

Đối thủ càng có nhiều thông tin và quyền chọn đầu vào muộn, bài toán bảo đảm cho thuật toán càng khó.

### Những gì cần cố định trong mô hình

Một mô tả đầy đủ nên trả lời:

1. Đối thủ biết mã thuật toán hay chỉ biết giao diện?
2. Đối thủ biết phân phối xác suất của thuật toán hay không?
3. Đối thủ thấy các quyết định đã công khai ở thời điểm nào?
4. Đối thủ có thấy bit ngẫu nhiên trước khi thuật toán dùng nó không?
5. Đối thủ có thể thay đổi yêu cầu đã gửi hay chỉ chọn yêu cầu mới?
6. Đối thủ có giới hạn thời gian, bộ nhớ hoặc số lần quan sát không?

Không nên suy ra một bảo đảm cho mô hình mạnh hơn từ định lý chỉ được chứng minh cho mô hình yếu hơn.

## 4. Bảo đảm cạnh tranh theo kỳ vọng với đối thủ không thích nghi

Trong phân tích cạnh tranh, ta so sánh chi phí của thuật toán trực tuyến với chi phí của một thuật toán tối ưu ngoại tuyến biết trước toàn bộ chuỗi yêu cầu.

Gọi:

- \(A\) là thuật toán trực tuyến ngẫu nhiên.
- \(\sigma\) là chuỗi yêu cầu cố định.
- \(C_A(\sigma;R)\) là chi phí của A với nguồn ngẫu nhiên \(R\).
- \(OPT(\sigma)\) là chi phí tối ưu ngoại tuyến trên cùng chuỗi.

Với đối thủ không thích nghi, một bảo đảm cạnh tranh theo kỳ vọng có dạng:

\[
\boxed{
\mathbb{E}_R[C_A(\sigma;R)]
\le \rho\,OPT(\sigma)+\beta
}
\]

với mọi chuỗi cố định \(\sigma\).

Trong đó:

- \(\rho\) là hệ số cạnh tranh.
- \(\beta\) là hằng số cộng, thường dùng để xử lý chi phí khởi tạo hoặc trường hợp nhỏ.
- Kỳ vọng chỉ lấy theo các bit ngẫu nhiên của thuật toán vì \(\sigma\) đã được cố định.

Nếu \(\beta=0\), bất đẳng thức nói rằng chi phí kỳ vọng không vượt quá \(\rho\) lần chi phí tối ưu ngoại tuyến.

### Ý nghĩa của lượng từ “với mọi chuỗi”

Bảo đảm không có nghĩa thuật toán chạy tốt trên một chuỗi trung bình được chọn thuận lợi. Nó phải đúng cho từng chuỗi \(\sigma\) mà đối thủ không thích nghi có thể chọn.

Đối thủ có thể chọn chuỗi sau khi nghiên cứu thuật toán và phân phối ngẫu nhiên, nhưng trước khi biết lần tung cụ thể. Do đó, phân tích vẫn phải xét đầu vào xấu nhất.

### Không nhầm kỳ vọng với từng lần chạy

Bất đẳng thức trên không khẳng định mọi lần chạy đều có chi phí nhỏ hơn \(\rho OPT+\beta\). Một số lần chạy có thể đắt hơn, miễn là trung bình theo ngẫu nhiên thỏa bảo đảm.

Nếu ứng dụng cần giới hạn rủi ro của từng lần chạy, cần thêm một bảo đảm xác suất, chẳng hạn:

\[
\Pr_R\left[
C_A(\sigma;R)\le K
\right]\ge1-\delta.
\]

Bảo đảm kỳ vọng và bảo đảm xác suất cao là hai loại kết quả khác nhau.

## 5. Bảo đảm khi đối thủ có thích nghi

Với đối thủ có thích nghi, chuỗi yêu cầu không còn nhất thiết được cố định trước các quyết định ngẫu nhiên. Hãy ký hiệu chiến lược của đối thủ là \(\mathcal{B}\), và chuỗi được tạo ra là:

\[
\sigma=\sigma(\mathcal{B},R).
\]

Chuỗi này có thể phụ thuộc vào lịch sử quyết định đã được công khai, nên chi phí và cả chuỗi đầu vào đều là biến ngẫu nhiên.

Một dạng bảo đảm kỳ vọng có thể được yêu cầu là:

\[
\boxed{
\mathbb{E}_{R,\mathcal{B}}[C_A]
\le
\rho\,
\mathbb{E}_{R,\mathcal{B}}[OPT(\sigma)]
+\beta
}
\]

với mọi chiến lược đối thủ \(\mathcal{B}\) thuộc mô hình đã quy định.

Cần đọc kỹ định nghĩa của từng bài toán: có tài liệu dùng kỳ vọng của tỷ số, có tài liệu dùng tỷ số của các kỳ vọng, và có tài liệu so sánh với một đối thủ có cùng quyền quan sát. Các cách định nghĩa này không tự động tương đương.

### Vì sao phân tích khó hơn?

Với chuỗi cố định, ta có thể xét một đầu vào rồi lấy kỳ vọng theo bit ngẫu nhiên. Với đối thủ có thích nghi:

- Quyết định trước có thể làm thay đổi yêu cầu tiếp theo.
- Trạng thái thuật toán và phân phối của yêu cầu kế tiếp có thể phụ thuộc nhau.
- Các sự kiện trong những vòng khác nhau không nhất thiết độc lập.
- Không thể thay chuỗi ngẫu nhiên thích nghi bằng một chuỗi cố định tùy ý mà không chứng minh bước thay thế đó hợp lệ.

Một cách phân tích thường dùng là xét lịch sử \(h_t\), điều kiện hóa theo lịch sử đó, rồi tính kỳ vọng có điều kiện của chi phí ở bước tiếp theo.

### Kỳ vọng có điều kiện

Nếu \(X_t\) là chi phí tại bước \(t\), ta có:

\[
\mathbb{E}[X_t]
=
\mathbb{E}\left[
\mathbb{E}[X_t\mid h_t]
\right].
\]

Ta có thể chứng minh rằng với mọi lịch sử hợp lệ \(h_t\), chi phí kỳ vọng ở bước tiếp theo bị chặn bởi một đại lượng nào đó. Sau đó lấy kỳ vọng bên ngoài và cộng qua các bước.

Phương pháp này hữu ích vì nó cho phép đối thủ thích nghi với quá khứ nhưng vẫn giữ các bit ngẫu nhiên mới độc lập với lịch sử đã biết.

## 6. Ví dụ một bước: chọn vị trí trước khi yêu cầu đến

Xét một dịch vụ có hai vị trí A và B. Trước khi yêu cầu tiếp theo được công bố, hệ thống phải đặt sẵn một bản sao nóng tại một vị trí. Sau đó, một yêu cầu đến từ A hoặc B:

- Nếu bản sao nóng ở đúng vị trí yêu cầu, chi phí phục vụ là 1.
- Nếu ở vị trí còn lại, chi phí là 2 vì phải chuyển dữ liệu.

Thuật toán trực tuyến không biết trước yêu cầu. Thuật toán tối ưu ngoại tuyến biết yêu cầu và có thể đặt bản sao đúng vị trí, nên:

\[
OPT=1.
\]

### Thuật toán ngẫu nhiên

Thuật toán chọn A hoặc B với xác suất bằng nhau:

\[
\Pr[\text{chọn A}]=\Pr[\text{chọn B}]=\frac12.
\]

### Đối thủ không thích nghi

Đối thủ cố định yêu cầu là A trước khi thuật toán tung đồng xu.

- Với xác suất \(1/2\), thuật toán chọn A và trả chi phí 1.
- Với xác suất \(1/2\), thuật toán chọn B và trả chi phí 2.

Kỳ vọng:

\[
\mathbb{E}[C_A]
=
\frac12\cdot1+\frac12\cdot2
=
\frac32.
\]

Nếu đối thủ cố định B, kết quả kỳ vọng vẫn là \(3/2\). Vì vậy, trong mô hình này, đối thủ không thích nghi không thể dùng lựa chọn ngẫu nhiên cụ thể để luôn ép hệ thống trả chi phí 2.

Hệ số cạnh tranh kỳ vọng của ví dụ là:

\[
\frac{\mathbb{E}[C_A]}{OPT}
=
\frac{3/2}{1}
=
\frac32.
\]

### Đối thủ nhìn thấy lựa chọn hiện tại

Nếu đối thủ được thấy vị trí đã chọn trước khi gửi yêu cầu, nó luôn gửi yêu cầu đến vị trí còn lại. Khi đó, thuật toán trả chi phí 2 với xác suất 1:

\[
\mathbb{E}[C_A]=2.
\]

Tỷ số so với tối ưu là 2.

Ví dụ cho thấy cùng một thuật toán có thể có bảo đảm khác nhau khi quyền quan sát của đối thủ thay đổi. Đây là trò chơi đơn giản để minh họa mô hình; trong một bài toán trực tuyến thực tế, cần xác định chính xác thời điểm yêu cầu đến và thời điểm quyết định được công khai.

## 7. Ví dụ theo nhiều vòng: đối thủ thích nghi với lịch sử

Giả sử hệ thống có hai máy chủ và thuật toán phân công yêu cầu đến một máy chủ. Mỗi yêu cầu sau có thể làm thay đổi tải hiện tại. Thuật toán dùng ngẫu nhiên để chọn một trong các máy chủ có tải thấp.

Một đối thủ không thích nghi phải cố định toàn bộ chuỗi yêu cầu trước lần chạy. Nó có thể chọn chuỗi tạo tải khó cân bằng, nhưng không thể sửa yêu cầu thứ \(t+1\) sau khi thấy chính xác máy chủ mà thuật toán đã chọn ở bước \(t\).

Một đối thủ có thích nghi có thể quan sát các quyết định phân công công khai. Nó chọn yêu cầu tiếp theo để khai thác trạng thái tải vừa hình thành. Chẳng hạn, nó có thể gửi yêu cầu lớn tới máy chủ đang có tải cao nếu quy tắc của hệ thống khiến yêu cầu đó phải đến máy chủ ấy.

Để chứng minh một bảo đảm trước đối thủ này, ta cần mô hình hóa:

- Trạng thái tải sau mỗi bước.
- Thông tin đối thủ quan sát được.
- Phân phối lựa chọn của thuật toán có điều kiện theo trạng thái.
- Cách đối thủ chọn yêu cầu kế tiếp.
- Chi phí của từng yêu cầu và chi phí tối ưu ngoại tuyến trên chuỗi thực tế.

Không đủ để phân tích mỗi bước như thể yêu cầu độc lập nếu đối thủ có thể tạo tương quan giữa yêu cầu mới và trạng thái cũ.

## 8. Khi nào ngẫu nhiên hóa giúp ích?

Ngẫu nhiên hóa có thể giúp khi một thuật toán xác định dễ bị khai thác bởi một chuỗi đầu vào được thiết kế riêng cho quy tắc quyết định của nó.

### Phá vỡ quy luật có thể dự đoán

Một thuật toán xác định có thể luôn chọn cùng một phần tử khi có nhiều lựa chọn tương đương. Đối thủ biết quy tắc này có thể tạo đầu vào khiến lựa chọn đó liên tục bất lợi. Chọn ngẫu nhiên giữa các ứng viên làm cho hành động cụ thể khó dự đoán hơn.

### Tránh trường hợp xấu cố định

Một số thuật toán ngẫu nhiên có kỳ vọng tốt trên mọi chuỗi đầu vào cố định, dù từng chuỗi vẫn có thể tạo ra lần chạy tốn kém. Đối thủ không thích nghi không thể điều chỉnh chuỗi theo kết quả ngẫu nhiên cụ thể, nên không thể luôn chọn đúng nhánh bất lợi sau khi quan sát bit đã tung.

### Không tự động bảo vệ trước đối thủ mạnh

Nếu quyết định ngẫu nhiên được công khai trước khi đối thủ chọn yêu cầu, đối thủ có thể phản ứng với quyết định đó. Ngẫu nhiên hóa chỉ tạo lợi thế khi có sự không chắc chắn thực sự đối với đối thủ trong mô hình.

### Ngẫu nhiên hóa không thay thế tính đúng đắn

Mọi kết quả có thể được tạo ra bởi các bit ngẫu nhiên phải thỏa điều kiện đúng đắn mà bài toán yêu cầu. Nếu thuật toán chỉ đúng với xác suất cao, cần nêu xác suất lỗi và cách kiểm soát lỗi.

## 9. Chi phí kỳ vọng, chi phí xấu nhất và xác suất cao

Một thuật toán ngẫu nhiên có nhiều cách được đánh giá. Không nên dùng một kết quả kỳ vọng để khẳng định rằng thuật toán luôn có chi phí thấp.

### Chi phí kỳ vọng

\[
\mathbb{E}[C_A(\sigma;R)].
\]

Đây là trung bình chi phí qua các lần chạy trên cùng chuỗi cố định \(\sigma\). Một số lần chạy có thể vượt xa giá trị trung bình.

### Chi phí xấu nhất theo bit ngẫu nhiên

\[
\max_R C_A(\sigma;R).
\]

Đại lượng này xét kết quả đắt nhất có thể xảy ra khi giữ đầu vào cố định. Nó thường mạnh hơn nhiều so với kỳ vọng và có thể không hữu ích nếu các kết quả rất xấu có xác suất cực nhỏ.

### Bảo đảm xác suất cao

Một bảo đảm dạng:

\[
\Pr_R[C_A(\sigma;R)\le K(n)]\ge1-\delta
\]

nói rằng chi phí không vượt quá \(K(n)\) với xác suất ít nhất \(1-\delta\). Ở đây \(n\) biểu thị kích thước đầu vào, còn \(\delta\) là xác suất thất bại được cho phép.

Có thể cần dùng bất đẳng thức Markov, Chebyshev, Chernoff hoặc các công cụ tập trung xác suất khác để chuyển kỳ vọng thành bảo đảm xác suất, tùy điều kiện độc lập và phân phối.

### Bảng so sánh

| Loại kết quả | Điều được bảo đảm | Điều chưa được bảo đảm |
|---|---|---|
| Kỳ vọng | Chi phí trung bình | Mọi lần chạy đều tốt |
| Xấu nhất theo bit ngẫu nhiên | Mọi kết quả ngẫu nhiên hợp lệ | Có thể quá bảo thủ |
| Xác suất cao | Chi phí tốt với xác suất ít nhất \(1-\delta\) | Vẫn có xác suất ngoại lệ |
| Trung bình trên đầu vào | Hiệu năng theo một phân phối dữ liệu | Hiệu năng trên mọi chuỗi |

Trong báo cáo, hãy ghi rõ kỳ vọng lấy theo bit ngẫu nhiên, theo phân phối đầu vào hay theo cả hai.

## 10. Phân tích bằng lịch sử và kỳ vọng có điều kiện

Đối với đối thủ có thích nghi, một công cụ quan trọng là điều kiện hóa theo lịch sử.

Gọi \(H_t\) là toàn bộ thông tin công khai trước khi thuật toán xử lý yêu cầu thứ \(t\). Thuật toán chọn hành động \(A_t\) bằng một nguồn ngẫu nhiên mới \(R_t\). Đối thủ chọn yêu cầu \(X_t\) theo \(H_t\), theo mô hình không nhìn trước.

Sau khi \(X_t\) được chọn, thuật toán dùng \(R_t\) để quyết định và lịch sử được cập nhật.

### Trình tự thông tin

~~~text
H_t: lịch sử đã công khai
       |
       v
Đối thủ chọn X_t dựa trên H_t
       |
       v
Thuật toán dùng R_t độc lập để chọn A_t
       |
       v
Phát sinh chi phí C_t và cập nhật trạng thái
       |
       v
H_{t+1}: lịch sử mới được công khai
~~~

Trong mô hình này, đối thủ có thể chọn yêu cầu dựa trên quá khứ nhưng không biết bit ngẫu nhiên mới \(R_t\) trước khi chọn \(X_t\).

### Bất đẳng thức có điều kiện

Nếu chứng minh được với mọi lịch sử hợp lệ:

\[
\mathbb{E}[C_t\mid H_t]\le b_t(H_t),
\]

thì lấy kỳ vọng hai vế:

\[
\mathbb{E}[C_t]\le\mathbb{E}[b_t(H_t)].
\]

Cộng qua \(t=1,\ldots,n\):

\[
\mathbb{E}\left[\sum_{t=1}^{n}C_t\right]
\le
\sum_{t=1}^{n}\mathbb{E}[b_t(H_t)].
\]

Đây là cách chuyển một bảo đảm từng bước thành bảo đảm tổng chi phí. Nếu \(b_t\) là hằng số \(b\), ta thu được cận \(nb\).

### Vì sao không giả định các bước độc lập?

Đối thủ có thể chọn yêu cầu mới dựa trên lịch sử. Vì vậy, \(X_t\) và \(X_{t+1}\) có thể phụ thuộc. Tuy nhiên, nếu \(R_t\) là bit mới độc lập với lịch sử trước khi được dùng, ta vẫn có thể tính kỳ vọng có điều kiện theo \(H_t\).

Điều kiện độc lập cần được nêu chính xác. Nếu thuật toán tái sử dụng bit cũ hoặc nguồn ngẫu nhiên bị lộ, lập luận có điều kiện có thể không còn đúng như mong đợi.

## 11. Nguyên lý Yao: dùng đầu vào ngẫu nhiên để chứng minh cận dưới

Nguyên lý Yao là công cụ quan trọng để chứng minh rằng không thuật toán ngẫu nhiên nào có thể vượt qua một cận dưới nhất định trong mô hình đối thủ không thích nghi.

Ý tưởng là chuyển câu hỏi:

“Thuật toán ngẫu nhiên tốt đến mức nào trên chuỗi xấu nhất?”

thành câu hỏi:

“Có phân phối đầu vào nào khiến mọi thuật toán xác định đều có chi phí kỳ vọng lớn không?”

Nếu tìm được một phân phối đầu vào khó đối với mọi thuật toán xác định, ta có thể suy ra cận dưới cho thuật toán ngẫu nhiên trước đối thủ không thích nghi.

### Ma trận chi phí hữu hạn

Giả sử có:

- Tập thuật toán xác định \(D_1,\ldots,D_k\).
- Tập đầu vào \(\sigma_1,\ldots,\sigma_m\).
- Chi phí \(C_{ij}\) khi thuật toán \(D_i\) xử lý đầu vào \(\sigma_j\).

Một thuật toán ngẫu nhiên có thể được xem như chọn một thuật toán xác định theo một phân phối xác suất trên các lựa chọn \(D_i\), tương ứng với việc cố định trước toàn bộ bit ngẫu nhiên.

Đối thủ không thích nghi chọn một cột đầu vào hoặc một phân phối trên các cột. Kỳ vọng chi phí là hàm tuyến tính theo phân phối của thuật toán và phân phối đầu vào.

Trong trò chơi hữu hạn hai phía, nguyên lý minimax cho phép hoán đổi thứ tự tối ưu hóa giữa phân phối của thuật toán và phân phối đầu vào dưới các giả định thích hợp. Đây là nền tảng của nguyên lý Yao.

### Phát biểu trực giác

Nếu ta tìm được một phân phối \(D\) trên các chuỗi đầu vào sao cho mọi thuật toán trực tuyến xác định có chi phí kỳ vọng ít nhất \(L\) khi đầu vào được lấy theo \(D\), thì mọi thuật toán ngẫu nhiên cũng có một chuỗi cố định mà chi phí kỳ vọng của nó ít nhất ở mức tương ứng.

Đầu vào được lấy từ phân phối \(D\) độc lập với bit ngẫu nhiên của thuật toán. Vì vậy, đây là cận dưới chống lại đối thủ không thích nghi.

### Lưu ý về tỷ số cạnh tranh

Khi chứng minh cận dưới cho tỷ số cạnh tranh, không thể luôn lấy cận dưới chi phí tuyệt đối rồi chia một cách tùy tiện. Cần chọn hàm mục tiêu phù hợp với định nghĩa cạnh tranh, ví dụ chi phí đã chuẩn hóa theo \(OPT(\sigma)\) khi \(OPT(\sigma)>0\), hoặc xét chi phí trừ đi \(\rho OPT(\sigma)\) để chứng minh rằng không thể đạt một hệ số \(\rho\) nhất định.

Phân phối đầu vào phải được chọn sao cho phép so sánh với tối ưu ngoại tuyến vẫn hợp lệ trên các chuỗi trong hỗ trợ của phân phối.

## 12. Quy trình áp dụng nguyên lý Yao

Một chứng minh theo hướng Yao thường có các bước:

1. **Chọn họ đầu vào:** xác định một tập chuỗi yêu cầu có cấu trúc phù hợp.
2. **Xây dựng phân phối:** gán xác suất cho các chuỗi mà không phụ thuộc vào bit ngẫu nhiên của thuật toán.
3. **Xét thuật toán xác định bất kỳ:** không giả định thuật toán cụ thể nào.
4. **Tính kỳ vọng chi phí:** lấy kỳ vọng theo phân phối đầu vào đã chọn.
5. **Chứng minh cận dưới đồng đều:** chỉ ra mọi thuật toán xác định đều có kỳ vọng chi phí ít nhất \(L\).
6. **Chuyển sang thuật toán ngẫu nhiên:** dùng nguyên lý minimax/Yao để suy ra cận dưới tương ứng.
7. **Đối chiếu mô hình:** bảo đảm đối thủ là oblivious và hàm mục tiêu đúng với định nghĩa cạnh tranh đang dùng.

### Vì sao bước “mọi thuật toán xác định” quan trọng?

Nếu chỉ phân tích một thuật toán xác định cụ thể, kết quả không nói được gì về các thuật toán xác định khác. Thuật toán ngẫu nhiên có thể là tổ hợp xác suất của nhiều chiến lược xác định. Cận dưới phải áp dụng cho mọi chiến lược xác định trong tập xét.

### Vì sao phân phối phải độc lập với bit ngẫu nhiên?

Nếu phân phối đầu vào được chọn sau khi quan sát kết quả ngẫu nhiên hiện tại, ta đã chuyển sang mô hình đối thủ thích nghi mạnh hơn. Lập luận minimax tiêu chuẩn cho đối thủ không thích nghi không thể được áp dụng nguyên xi cho tình huống đó.

## 13. Ví dụ ma trận nhỏ cho Yao

Xét hai thuật toán xác định \(D_A,D_B\) và hai đầu vào \(\sigma_A,\sigma_B\). Chi phí được cho bởi bảng:

| Thuật toán | \(\sigma_A\) | \(\sigma_B\) |
|---|---:|---:|
| \(D_A\) | 1 | 3 |
| \(D_B\) | 3 | 1 |

Nếu đối thủ biết thuật toán xác định nào được chọn, nó chọn đầu vào làm chi phí bằng 3.

Một thuật toán ngẫu nhiên chọn \(D_A\) hoặc \(D_B\) với xác suất \(1/2\). Nếu đối thủ cố định \(\sigma_A\) trước, chi phí kỳ vọng là:

\[
\frac12\cdot1+\frac12\cdot3=2.
\]

Nếu đối thủ cố định \(\sigma_B\), chi phí kỳ vọng cũng bằng 2.

Vì vậy, hỗn hợp ngẫu nhiên cân bằng tránh được việc một đầu vào cố định luôn làm thuật toán trả chi phí 3. Tuy nhiên, nếu đối thủ có thể quan sát lựa chọn \(D_A\) hay \(D_B\) trước khi chọn đầu vào, nó sẽ chọn cột gây chi phí 3.

Bảng này minh họa cấu trúc trò chơi và vai trò của thứ tự thông tin. Nó không tự thân là chứng minh một tỷ số cạnh tranh cho bài toán thực tế; muốn làm điều đó cần định nghĩa \(OPT\), tập chuỗi hợp lệ và hàm mục tiêu đầy đủ.

## 14. So sánh thuật toán xác định và ngẫu nhiên

| Khía cạnh | Thuật toán xác định | Thuật toán ngẫu nhiên |
|---|---|---|
| Quyết định trên cùng lịch sử | Cố định | Có thể khác nhau theo bit ngẫu nhiên |
| Phân tích xấu nhất | Xét chuỗi đầu vào xấu nhất | Có thể xét cả đầu vào và bit ngẫu nhiên |
| Kỳ vọng | Có thể chỉ theo phân phối đầu vào | Có thể theo bit ngẫu nhiên, đầu vào hoặc cả hai |
| Đối thủ | Có thể khai thác quy tắc cố định | Mô hình đối thủ quyết định mức lợi ích của ngẫu nhiên |
| Tính tái lập | Thường dễ tái lập | Cần cố định seed hoặc lưu nguồn ngẫu nhiên |
| Bảo đảm | Thường là tất định với mọi đầu vào hợp lệ | Có thể là kỳ vọng hoặc xác suất cao |

Ngẫu nhiên hóa không tự động làm thuật toán tốt hơn. Nó có thể giảm chi phí kỳ vọng trước một lớp đối thủ nhất định, nhưng có thể làm tăng chi phí điều phối, khiến kết quả khó tái lập hoặc tạo xác suất xảy ra trường hợp xấu.

## 15. Cách đọc một định lý về thuật toán ngẫu nhiên

Khi gặp phát biểu “thuật toán A có hệ số cạnh tranh kỳ vọng \(\rho\)”, hãy kiểm tra các điểm sau:

- **Đối thủ:** oblivious, adaptive không nhìn trước hay fully informed?
- **Đối tượng kỳ vọng:** bit ngẫu nhiên của thuật toán, đầu vào ngẫu nhiên hay cả hai?
- **Hàm so sánh:** \(OPT\) có biết toàn bộ chuỗi hay có cùng giới hạn thông tin?
- **Chi phí:** đo số lần phục vụ, số lần nạp, thời gian, bộ nhớ hay chi phí có trọng số?
- **Hằng số cộng:** có \(\beta\) hay không?
- **Xác suất:** bảo đảm trung bình hay xác suất ít nhất \(1-\delta\)?
- **Đầu vào:** mọi chuỗi, chuỗi có độ dài cố định, hay chuỗi thỏa điều kiện riêng?
- **Nguồn ngẫu nhiên:** các lần tung có độc lập và được giữ bí mật đúng theo giả định không?

Một định lý chỉ đúng trong mô hình mà nó đã chứng minh. Không được chuyển một hệ số cạnh tranh chống oblivious adversary thành bảo đảm chống mọi adaptive adversary nếu chưa có chứng minh bổ sung.

## 16. Thiết kế thuật toán vững trước đối thủ có thích nghi

Khi hệ thống phải đối mặt với đối thủ có thể quan sát lịch sử, có một số nguyên tắc thiết kế hữu ích.

### Giữ bí mật nguồn ngẫu nhiên chưa dùng

Nếu thuật toán cần dựa vào bit ngẫu nhiên mới, không công khai seed hoặc trạng thái bộ sinh trước khi quyết định liên quan được thực hiện. Nếu đối thủ biết toàn bộ seed, nó có thể dự đoán các hành động tương lai.

### Lấy ngẫu nhiên mới đúng thời điểm

Một bit được lấy trước và công khai sớm có thể bị đối thủ khai thác. Trong một số mô hình, lấy bit độc lập ngay trước quyết định giúp giữ tính không dự đoán được.

### Giới hạn thông tin rò rỉ

Đầu ra công khai, thời gian phản hồi, trạng thái tải và thông báo lỗi có thể tiết lộ thông tin về lựa chọn nội bộ. Phân tích đối thủ cần xem các kênh quan sát thực tế, không chỉ giá trị trả về chính thức.

### Không dựa vào giả định độc lập sai

Nếu đối thủ điều chỉnh đầu vào dựa trên hành vi trước đó, các yêu cầu có thể tương quan. Thuật toán phải được phân tích bằng điều kiện hóa hoặc một mô hình xác suất phù hợp, không giả định các yêu cầu độc lập khi không có cơ sở.

### Đo chi phí thực tế

Ngẫu nhiên hóa có thể làm tăng số lần truy cập bộ nhớ, phân tán dữ liệu hoặc gây tải không đều. Khi triển khai, cần đo thời gian, độ lệch tải, bộ nhớ và độ ổn định trên các chuỗi đại diện cho mô hình đối thủ.

## 17. Các lỗi thường gặp

**Gọi mọi đầu vào xấu là đối thủ thích nghi.** Một chuỗi xấu nhưng được cố định trước các bit ngẫu nhiên vẫn thuộc mô hình đối thủ không thích nghi.

**Cho rằng oblivious adversary không biết thuật toán.** Đối thủ có thể biết thuật toán và phân phối ngẫu nhiên; nó chỉ không được điều chỉnh chuỗi theo kết quả ngẫu nhiên cụ thể của lần chạy.

**Dùng bảo đảm chống đối thủ không thích nghi cho đối thủ có thích nghi.** Quyền quan sát lịch sử có thể làm chuỗi yêu cầu phụ thuộc vào quyết định ngẫu nhiên trước đó.

**Không phân biệt adaptive và fully informed.** Đối thủ thấy hành động quá khứ không nhất thiết biết bit ngẫu nhiên tương lai. Phải nêu thời điểm quan sát.

**Nhầm đầu vào ngẫu nhiên với thuật toán ngẫu nhiên.** Hai nguồn ngẫu nhiên khác nhau và tạo ra các lượng kỳ vọng khác nhau.

**Cho rằng kỳ vọng là giới hạn cho từng lần chạy.** Một thuật toán có kỳ vọng nhỏ vẫn có thể có một số lần chạy rất đắt.

**Quên chi phí tối ưu ngoại tuyến.** Tỷ số cạnh tranh cần so sánh với \(OPT\) trên đúng chuỗi yêu cầu đã phát sinh.

**Áp dụng Yao mà chỉ xét một thuật toán xác định.** Cần chứng minh cận cho mọi thuật toán xác định thuộc lớp đang xét.

**Chọn phân phối đầu vào phụ thuộc vào bit ngẫu nhiên của thuật toán.** Điều này làm thay đổi mô hình đối thủ và phá vỡ lập luận Yao tiêu chuẩn.

**Bỏ qua thứ tự thông tin.** Ai biết điều gì và biết vào thời điểm nào có thể quyết định kết quả phân tích.

**Không phân biệt tỷ số kỳ vọng với kỳ vọng tỷ số.** Hai đại lượng có thể khác nhau, nhất là khi chuỗi đầu vào và \(OPT\) là biến ngẫu nhiên.

## 18. Bài tập tự kiểm tra

### Bài 1 — Đối thủ không thích nghi

Đối thủ chọn toàn bộ chuỗi yêu cầu trước khi thuật toán tung bit ngẫu nhiên. Đây là mô hình nào?

**Đáp án:** Đối thủ không thích nghi (oblivious adversary).

### Bài 2 — Đối thủ có thích nghi

Đối thủ quan sát hành động công khai ở vòng trước rồi mới chọn yêu cầu vòng sau. Đây là mô hình nào?

**Đáp án:** Đối thủ có thích nghi. Nếu nó không biết bit ngẫu nhiên tương lai, đây là mô hình adaptive không nhìn trước.

### Bài 3 — Bảo đảm theo kỳ vọng

Với chuỗi cố định \(\sigma\), viết dạng bảo đảm cạnh tranh kỳ vọng.

**Đáp án:**

\[
\mathbb{E}_R[C_A(\sigma;R)]
\le \rho OPT(\sigma)+\beta.
\]

### Bài 4 — Nguồn kỳ vọng

Nếu thuật toán xác định chạy trên đầu vào được lấy ngẫu nhiên, kỳ vọng lấy theo nguồn nào?

**Đáp án:** Theo phân phối đầu vào. Thuật toán không có bit ngẫu nhiên nội bộ trong mô hình này.

### Bài 5 — Ví dụ chọn vị trí

Thuật toán chọn ngẫu nhiên A hoặc B với xác suất bằng nhau. Chi phí đúng vị trí là 1, sai vị trí là 2. Đối thủ cố định A trước khi thuật toán tung đồng xu. Chi phí kỳ vọng là bao nhiêu?

**Đáp án:**

\[
\frac12\cdot1+\frac12\cdot2=\frac32.
\]

### Bài 6 — Đối thủ nhìn thấy hành động

Trong ví dụ trên, đối thủ thấy vị trí đã chọn rồi gửi yêu cầu đến vị trí còn lại. Chi phí là bao nhiêu?

**Đáp án:** \(2\) với xác suất 1.

### Bài 7 — Bảo đảm xác suất cao

Bảo đảm kỳ vọng nhỏ có đồng nghĩa mọi lần chạy đều có chi phí nhỏ không?

**Đáp án:** Không. Cần thêm một bất đẳng thức xác suất hoặc cận xấu nhất theo bit ngẫu nhiên.

### Bài 8 — Yao

Muốn dùng Yao để chứng minh cận dưới cho thuật toán ngẫu nhiên, ta thường xây dựng đối tượng nào?

**Đáp án:** Một phân phối trên các chuỗi đầu vào độc lập với bit ngẫu nhiên của thuật toán, rồi chứng minh mọi thuật toán xác định có chi phí kỳ vọng đủ lớn dưới phân phối đó.

### Bài 9 — Kỳ vọng có điều kiện

Vì sao phân tích theo lịch sử \(H_t\) hữu ích trước đối thủ thích nghi?

**Đáp án:** Vì nó cho phép xét quyết định tiếp theo với điều kiện trên lịch sử đã quan sát, trong khi bit ngẫu nhiên mới vẫn có thể độc lập với lịch sử theo giả định.

### Bài 10 — Mô hình đối thủ

Một định lý chỉ chứng minh bảo đảm chống oblivious adversary. Có thể kết luận bảo đảm đó đúng trước mọi adaptive adversary không?

**Đáp án:** Không. Cần chứng minh riêng cho mô hình có thích nghi với quyền quan sát đã nêu.

## 19. Tiêu chí hoàn thành bài học

Bạn đã nắm được thuật toán ngẫu nhiên với đối thủ không thích nghi hoặc có thích nghi khi có thể:

- Mô tả thông tin mà thuật toán trực tuyến biết ở mỗi bước.
- Phân biệt bit ngẫu nhiên của thuật toán với phân phối ngẫu nhiên của đầu vào.
- Định nghĩa đối thủ cố định toàn bộ chuỗi trước lần chạy.
- Định nghĩa đối thủ chọn yêu cầu dựa trên lịch sử công khai.
- Phân biệt đối thủ không nhìn trước với đối thủ biết lựa chọn ngẫu nhiên hiện tại.
- Viết bảo đảm cạnh tranh kỳ vọng cho một chuỗi cố định.
- Giải thích vì sao chuỗi thích nghi có thể tương quan với quyết định ngẫu nhiên trước đó.
- Dùng kỳ vọng có điều kiện để phân tích từng bước.
- Nêu đúng giới hạn và cách dùng nguyên lý Yao.
- Phân biệt bảo đảm kỳ vọng, xấu nhất và xác suất cao.
- Ghi rõ mô hình đối thủ và lượng kỳ vọng trong một kết quả phân tích.

Ngẫu nhiên hóa chỉ có ý nghĩa tương đối với thông tin mà đối thủ được phép quan sát. Đối thủ không thích nghi phải chọn chuỗi trước khi biết kết quả ngẫu nhiên cụ thể; đối thủ có thích nghi có thể tận dụng lịch sử đã công khai để điều chỉnh yêu cầu tiếp theo. Khi phân tích, hãy xác định thứ tự thông tin trước, rồi mới chọn công cụ kỳ vọng, cạnh tranh hoặc Yao phù hợp.
