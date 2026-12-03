# Kích thước đầu ra và giới hạn khi phải liệt kê nhiều kết quả

Khi phân tích một thuật toán, ta thường tập trung vào kích thước đầu vào \(n\). Tuy nhiên, có những bài toán yêu cầu tạo ra rất nhiều kết quả: liệt kê mọi tập con, mọi hoán vị, mọi đường đi thỏa điều kiện hoặc tất cả bản ghi khớp truy vấn. Trong các bài toán này, kích thước đầu ra có thể lớn hơn đầu vào theo cấp số nhân. Dù thuật toán tìm được cách tính toán rất hiệu quả, nó vẫn phải dành thời gian để tạo và ghi những kết quả mà người dùng yêu cầu.

Trong module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, việc đánh giá thuật toán cần xét cả tính đúng đắn, thời gian, bộ nhớ, chi phí I/O và quy mô đầu vào. Với bài toán liệt kê, ta cần mở rộng cách nhìn bằng cách đo số lượng kết quả và tổng lượng dữ liệu phải xuất. Hai đại lượng đó giúp giải thích vì sao một thuật toán có thể nhanh ở bước tìm kiếm nhưng vẫn mất nhiều thời gian để hoàn tất việc trả kết quả.

Sau bài học, người học có thể:

- Phân biệt kích thước đầu vào, số lượng kết quả và tổng kích thước đầu ra.
- Giải thích cận dưới thời gian do yêu cầu xuất kết quả tạo ra.
- Nhận biết các bài toán có số kết quả tăng theo cấp số nhân hoặc giai thừa.
- Phân biệt thời gian tổng, thời gian tạo từng kết quả, độ trễ và bộ nhớ khi liệt kê.
- Chọn cách trả kết quả phù hợp như phát trực tiếp, phân trang, giới hạn số lượng, đếm hoặc biểu diễn nén.
- Nêu rõ khi một giới hạn đầu ra làm thay đổi yêu cầu của bài toán.

## 1. Đầu ra là một phần của công việc

Một thuật toán không chỉ thực hiện các phép tính nội bộ. Nó còn phải tạo ra kết quả theo định dạng mà chương trình gọi, hệ thống lưu trữ hoặc người dùng có thể tiếp nhận. Nếu yêu cầu chỉ là kiểm tra xem có tồn tại nghiệm hay không, thuật toán có thể dừng ngay khi tìm thấy một nghiệm. Nếu yêu cầu là liệt kê tất cả nghiệm, nó phải tiếp tục cho đến khi đã phát ra mọi nghiệm hợp lệ.

Hãy phân biệt ba yêu cầu:

1. **Quyết định**: trả lời có hay không. Ví dụ: có tồn tại đường đi từ đỉnh \(s\) đến đỉnh \(t\) không?
2. **Tìm một nghiệm**: trả về một đối tượng thỏa điều kiện. Ví dụ: tìm một đường đi từ \(s\) đến \(t\).
3. **Liệt kê tất cả nghiệm**: trả về mọi đối tượng thỏa điều kiện. Ví dụ: liệt kê tất cả đường đi đơn từ \(s\) đến \(t\).

Ba yêu cầu có thể có độ khó và chi phí đầu ra rất khác nhau. Tìm được một nghiệm không chứng minh rằng đã tìm đủ mọi nghiệm. Ngược lại, nếu đề bài yêu cầu liệt kê đầy đủ, dừng sau một số kết quả tùy ý sẽ không đáp ứng hợp đồng đầu ra.

Một ví dụ đơn giản là tìm các bản ghi phù hợp trong một bảng dữ liệu. Nếu chỉ cần biết có bản ghi nào hay không, hệ thống có thể dừng sau lần khớp đầu tiên. Nếu cần trả về tất cả bản ghi, thời gian truyền kết quả và dung lượng phản hồi có thể trở thành phần chi phí lớn nhất.

## 2. Ba đại lượng cần theo dõi

Để mô tả một bài toán liệt kê, ngoài kích thước đầu vào \(n\), hãy dùng thêm hai đại lượng:

- \(K\): số lượng kết quả hợp lệ cần liệt kê.
- \(L\): tổng kích thước của tất cả kết quả sau khi biểu diễn theo định dạng đầu ra đã chọn.

Có thể đo \(L\) bằng bit, byte, ký tự, từ máy hoặc khối I/O. Đơn vị phải nhất quán với mô hình chi phí đang dùng. Nếu các kết quả có độ dài khác nhau, \(K\) không đủ để mô tả khối lượng đầu ra: mười kết quả ngắn và mười kết quả chứa hàng triệu phần tử có chi phí ghi rất khác nhau.

Ví dụ, một truy vấn có thể trả về \(K=100\) bản ghi. Nếu mỗi bản ghi chỉ gồm một mã định danh ngắn thì \(L\) nhỏ. Nếu mỗi bản ghi chứa nội dung văn bản dài, ảnh được mã hóa hoặc một cấu trúc lồng nhau, \(L\) có thể lớn hơn rất nhiều dù \(K\) không đổi.

Kích thước đầu ra cũng phụ thuộc vào cách mã hóa. Một số nguyên có thể được biểu diễn bằng chuỗi thập phân, chuỗi nhị phân, hoặc một trường số trong định dạng dữ liệu. Một ký tự Unicode có thể chiếm số byte UTF-8 khác nhau. Khi ước lượng dung lượng truyền hoặc lưu trữ, phải tính theo byte thực tế sau tuần tự hóa, không chỉ đếm số đối tượng ở mức logic.

Một mô hình hữu ích là:

\[
T(n,K,L)=T_{\text{tìm kiếm}}+T_{\text{tạo}}+T_{\text{mã hóa}}+T_{\text{ghi}}.
\]

Các thành phần có thể chồng lấp nếu hệ thống vừa tạo vừa truyền kết quả. Công thức này dùng để nhắc rằng chi phí xuất dữ liệu là một phần của tổng thời gian; khi đo thực nghiệm, cần xác định rõ thời gian nào đã được tính.

## 3. Cận dưới do kích thước đầu ra

Giả sử bài toán yêu cầu xuất tường minh \(L\) đơn vị dữ liệu. Nếu mô hình tính toán tính một thao tác ghi cho mỗi đơn vị đầu ra, thuật toán cần ít nhất một lượng công việc tỷ lệ với \(L\):

\[
T(n,K,L)\in\Omega(L).
\]

Đây là **cận dưới do đầu ra**. Nó không phụ thuộc vào việc thuật toán tìm ra các kết quả bằng tìm kiếm, quy hoạch động hay một kỹ thuật thông minh khác. Khi hợp đồng yêu cầu ghi mọi đơn vị dữ liệu, các đơn vị đó vẫn phải được tạo và chuyển đến nơi nhận.

Đơn vị của \(L\) phải khớp với mô hình:

- Nếu đo \(L\) bằng từ máy và mỗi lần ghi một từ có chi phí hằng số, cận dưới là \(\Omega(L)\) thao tác ghi từ.
- Nếu đo bằng bit, trong mô hình đếm thao tác trên từng bit, cận dưới là \(\Omega(L)\) thao tác bit. Trong mô hình từ máy có độ rộng \(w\), số lần ghi từ tối thiểu có thể được biểu diễn là \(\Omega(\lceil L/w\rceil)\), nhưng hệ thống vẫn phải chuyển đủ \(L\) bit.
- Nếu truyền dữ liệu theo khối có kích thước \(B\), riêng số lần chuyển khối cần ít nhất \(\Omega(\lceil L/B\rceil)\) I/O trong mô hình khối.

Nếu mỗi kết quả có kích thước cố định ít nhất \(c>0\), thì \(L\ge cK\). Khi đó:

\[
T(n,K,L)\in\Omega(K).
\]

Cận \(\Omega(K)\) chỉ đủ để phản ánh số kết quả khi kích thước mỗi kết quả được giới hạn dưới bởi một hằng số. Với kết quả có độ dài biến thiên, cận theo \(L\) thường chính xác hơn.

Cận dưới này giúp đánh giá một thuật toán có thể tối ưu đến đâu. Nếu riêng việc ghi đầu ra đã cần \(\Omega(L)\), không thể kỳ vọng tổng thời gian nhỏ hơn bậc đó trong cùng mô hình. Mục tiêu hợp lý là giảm phần tính toán ngoài chi phí bắt buộc của đầu ra, hoặc thay đổi hình thức kết quả khi yêu cầu cho phép.

## 4. Khi số kết quả tăng rất nhanh

Một số bài toán có số nghiệm tăng theo cấp số nhân hoặc giai thừa. Khi đó, liệt kê tất cả nghiệm có thể trở nên bất khả thi với đầu vào chỉ lớn hơn một chút.

### Ví dụ 1: liệt kê mọi tập con

Một tập có \(n\) phần tử có \(2^n\) tập con. Mỗi phần tử có hai lựa chọn độc lập: có mặt hoặc không có mặt. Do đó:

\[
K=2^n.
\]

Nếu biểu diễn mỗi tập con bằng một vector bit có đúng \(n\) bit, tổng kích thước đầu ra là:

\[
L=n2^n\text{ bit}.
\]

Chỉ riêng việc ghi tất cả các vector bit đã cần \(\Omega(n2^n)\) thao tác bit. Một thuật toán không thể liệt kê tường minh mọi tập con trong thời gian đa thức theo \(n\), bởi số bit đầu ra tự nó đã tăng theo cấp số nhân.

Với \(n=3\), có tám tập con: tập rỗng, ba tập chứa một phần tử, ba tập chứa hai phần tử và tập gồm cả ba phần tử. Khi \(n\) tăng lên 10, số tập con là 1.024; khi \(n\) tăng lên 20, số tập con đã vượt một triệu. Việc tăng gấp đôi số phần tử làm số tập con tăng gấp bốn lần.

### Ví dụ 2: liệt kê mọi hoán vị

Một tập gồm \(n\) phần tử có:

\[
K=n!
\]

hoán vị. Nếu mỗi hoán vị được ghi dưới dạng danh sách gồm \(n\) phần tử, tổng số lần xuất hiện phần tử trong đầu ra là \(n\cdot n!\). Nếu mỗi phần tử cần một số bit để mã hóa, kích thước thực tế còn phụ thuộc vào độ dài mã hóa đó.

Vì giai thừa tăng rất nhanh, việc liệt kê toàn bộ hoán vị chỉ phù hợp với \(n\) nhỏ hoặc khi người dùng thực sự cần từng hoán vị.

### Ví dụ 3: liệt kê đường đi trong đồ thị

Một đồ thị có thể chứa rất nhiều đường đi đơn giữa hai đỉnh. Trong một số họ đồ thị, số đường đi tăng theo cấp số nhân theo số đỉnh. Vì thế, thuật toán tìm đường đi đầu tiên có thể kết thúc nhanh, trong khi thuật toán liệt kê tất cả đường đi phải xử lý và xuất một lượng kết quả khổng lồ.

Điểm chung của ba ví dụ là số kết quả \(K\) có thể tăng nhanh hơn nhiều so với kích thước đầu vào \(n\). Khi đó, thời gian chạy cần được mô tả theo cả \(n\) và kích thước đầu ra.

## 5. Phân tích thời gian cho thuật toán liệt kê

Một cách phân tích hữu ích là tách thời gian thành:

- \(P(n)\): chi phí chuẩn bị hoặc tiền xử lý.
- \(G(n,K)\): chi phí tìm và tạo các kết quả, chưa tính phần ghi đầu ra nếu mô hình tách riêng.
- \(E(L)\): chi phí mã hóa và ghi \(L\) đơn vị dữ liệu.

Khi các giai đoạn được thực hiện tuần tự, ta có:

\[
T(n,K,L)=P(n)+G(n,K)+E(L).
\]

Nếu mỗi đơn vị đầu ra được ghi với chi phí hằng số, \(E(L)=\Theta(L)\). Một thuật toán có thể có phần tìm kiếm rất hiệu quả nhưng vẫn có tổng thời gian ít nhất \(\Omega(L)\).

Với kết quả có kích thước gần như cố định, đôi khi có thể viết:

\[
T(n,K)=P(n)+O(K\cdot C(n)),
\]

trong đó \(C(n)\) là chi phí trung bình để tìm và tạo một kết quả. Cách viết này cần nêu rõ \(C(n)\) có bao gồm mã hóa và ghi kết quả hay không.

Không nên chỉ báo một con số \(O(n^2)\) cho thuật toán liệt kê nếu số kết quả có thể lớn hơn \(n^2\). Chẳng hạn, thuật toán tạo mọi tập con cần ít nhất thời gian tỷ lệ với tổng đầu ra tường minh. Một cận chỉ phụ thuộc \(n\) có thể che khuất chi phí bắt buộc này.

### Thời gian tổng và độ trễ giữa các kết quả

Ngoài tổng thời gian, một số ứng dụng cần biết khi nào kết quả đầu tiên xuất hiện và khoảng cách giữa hai kết quả liên tiếp:

- **Thời gian đến kết quả đầu tiên**: từ lúc bắt đầu đến khi phát ra kết quả hợp lệ đầu tiên.
- **Độ trễ (delay)**: thời gian giữa hai kết quả liên tiếp; cũng có thể xét khoảng từ lúc bắt đầu đến kết quả đầu tiên và từ kết quả cuối đến khi thuật toán kết thúc.
- **Tổng thời gian**: thời gian để hoàn tất việc liệt kê toàn bộ kết quả theo yêu cầu.

Một thuật toán có thể có tổng thời gian tốt nhưng phải chờ rất lâu mới có kết quả đầu tiên. Ngược lại, thuật toán có thể phát kết quả đầu tiên nhanh rồi mất nhiều thời gian giữa các kết quả tiếp theo.

Với bài toán cần tương tác, độ trễ thấp thường quan trọng: người dùng muốn thấy kết quả sớm trong lúc hệ thống tiếp tục tìm. Với tác vụ xử lý hàng loạt, tổng thời gian và thông lượng có thể quan trọng hơn.

Một thuật toán **đa thức theo kích thước đầu ra** (output-polynomial) có tổng thời gian được chặn bởi một đa thức theo kích thước đầu vào cộng kích thước đầu ra, chẳng hạn \(O((n+L)^c)\) với một hằng số \(c\). Một thuật toán **đa thức độ trễ** (polynomial delay) bảo đảm khoảng thời gian trước kết quả đầu tiên, giữa các kết quả liên tiếp và sau kết quả cuối đều được chặn bởi một đa thức theo kích thước đầu vào. Đây là hai tiêu chí khác nhau: tổng thời gian tốt không tự động bảo đảm độ trễ giữa các kết quả nhỏ.

## 6. Bộ nhớ: giữ tất cả hay phát từng phần?

Cách triển khai đầu ra ảnh hưởng trực tiếp đến bộ nhớ.

**Tích lũy tất cả kết quả rồi mới trả về** thường cần bộ nhớ tỷ lệ với tổng kích thước đầu ra, tức có thể là \(\Theta(L)\), ngoài bộ nhớ làm việc của thuật toán. Cách này tiện nếu cần sắp xếp, loại trùng hoặc xử lý toàn bộ kết quả trước khi trả về, nhưng dễ vượt giới hạn bộ nhớ khi \(L\) lớn.

**Phát kết quả từng phần (streaming)** chuyển mỗi kết quả đến nơi nhận ngay khi tạo xong. Nếu thuật toán có thể sinh kết quả mà không cần giữ toàn bộ các kết quả trước đó, bộ nhớ làm việc có thể nhỏ hơn nhiều so với \(L\). Bộ nhớ vẫn cần cho trạng thái tìm kiếm, ngăn xếp đệ quy, cấu trúc chống trùng và bộ đệm truyền dữ liệu. Vì vậy không thể mặc định mọi thuật toán streaming đều dùng \(O(1)\) bộ nhớ.

**Ghi ra tệp hoặc kho dữ liệu theo lô** giúp tránh giữ toàn bộ đầu ra trong RAM. Hệ thống có thể ghi tuần tự, chia tệp thành nhiều phần hoặc lưu từng trang kết quả. Khi làm việc với dữ liệu lớn hơn bộ nhớ chính, chi phí I/O và kích thước khối cần được tính vào mô hình.

Ví dụ, một chương trình tạo hàng triệu bản ghi có thể phát từng bản ghi thành một dòng JSON vào tệp. Bộ nhớ chỉ cần giữ trạng thái sinh và một bộ đệm nhỏ, trong khi tệp lưu toàn bộ kết quả. Nếu chương trình gom tất cả bản ghi vào một danh sách rồi mới tuần tự hóa, bộ nhớ có thể tăng theo kích thước toàn bộ danh sách và cả bản sao tạm trong quá trình mã hóa.

## 7. Cách kiểm soát đầu ra lớn

Không phải ứng dụng nào cũng cần nhận toàn bộ kết quả trong một lần. Có nhiều chiến lược, nhưng mỗi chiến lược cần được thể hiện rõ trong hợp đồng đầu ra.

### Giới hạn số kết quả

Tham số giới hạn như \(K_{\max}\) cho phép trả tối đa một số kết quả nhất định. Đây là lựa chọn phù hợp khi giao diện chỉ cần một danh sách ngắn hoặc người dùng chỉ muốn xem một phần.

Phải nói rõ hệ thống đã tìm đủ kết quả hay chỉ dừng ở giới hạn. Nếu có thể còn kết quả khác, phản hồi nên có trạng thái cho biết danh sách bị giới hạn và cách yêu cầu phần tiếp theo.

### Phân trang

Phân trang chia kết quả thành các trang có kích thước \(b\). Mỗi lần gọi chỉ trả một phần, giúp giới hạn kích thước phản hồi và bộ nhớ phía nhận.

- **Offset pagination** yêu cầu bỏ qua một số kết quả đầu tiên. Cách này dễ hiểu nhưng có thể tốn kém nếu phải duyệt qua nhiều kết quả bị bỏ qua.
- **Cursor pagination** dùng một điểm tiếp tục hoặc trạng thái duyệt để lấy trang kế tiếp. Cách này thường ổn định hơn với tập kết quả lớn hoặc thay đổi liên tục, nhưng cần xác định cách cursor gắn với thứ tự và phiên truy vấn.

Nếu dữ liệu thay đổi trong lúc phân trang, hệ thống cần quy định các trang có phản ánh cùng một ảnh chụp dữ liệu hay mỗi trang đọc trạng thái mới. Nếu không, người dùng có thể thấy bản ghi lặp hoặc bị bỏ sót.

### Lọc trước khi liệt kê

Bộ lọc giúp giảm số kết quả cần trả. Ví dụ, thay vì liệt kê mọi đường đi, người dùng có thể yêu cầu đường đi có độ dài tối đa \(d\), chỉ xét một vùng đồ thị hoặc chỉ lấy kết quả thỏa thêm điều kiện.

Lọc có thể giảm \(K\) và \(L\), nhưng chi phí kiểm tra điều kiện vẫn phải được tính. Một bộ lọc không chọn lọc có thể buộc thuật toán duyệt gần như toàn bộ không gian tìm kiếm.

### Đếm thay vì liệt kê

Nếu người dùng chỉ cần biết có bao nhiêu nghiệm, hãy tính số lượng thay vì tạo từng nghiệm. Một bài toán đếm có thể có thuật toán hiệu quả hơn nhiều so với bài toán liệt kê, tùy cấu trúc bài toán. Không được suy ra rằng đếm luôn dễ hơn: một số bài toán đếm cũng rất khó. Tuy vậy, khi yêu cầu chỉ là số lượng, việc tạo và truyền từng đối tượng là công việc không cần thiết.

### Lấy mẫu hoặc chọn một phần

Lấy mẫu ngẫu nhiên, lấy một số kết quả đại diện hoặc chỉ lấy \(k\) kết quả đầu tiên có thể phù hợp cho khám phá dữ liệu. Kết quả lấy mẫu cần được đánh dấu rõ; nó không phải danh sách đầy đủ. Nếu dùng lấy mẫu ngẫu nhiên để ước lượng số lượng hoặc tính chất của toàn bộ tập nghiệm, cần mô tả phương pháp lấy mẫu và mức bất định.

### Biểu diễn nén hoặc mô tả có cấu trúc

Đôi khi có thể mô tả một tập kết quả bằng công thức, cây quyết định, biểu thức chính quy, DAG chia sẻ tiền tố hoặc một cấu trúc nén. Ví dụ, thay vì ghi tất cả chuỗi nhị phân có độ dài \(n\), có thể mô tả rằng tập kết quả là toàn bộ chuỗi thuộc \(\{0,1\}^n\).

Biểu diễn nén chỉ thay thế việc liệt kê khi người nhận chấp nhận dạng mô tả đó và có thể sử dụng nó. Nếu hợp đồng yêu cầu từng kết quả tường minh, một công thức nén không đáp ứng cùng yêu cầu. Cần phân biệt kích thước của mô tả nén với kích thước khi giải nén toàn bộ kết quả.

## 8. Ví dụ: sinh mọi chuỗi nhị phân độ dài n

Bài toán yêu cầu sinh tất cả chuỗi gồm \(n\) bit. Mỗi vị trí có hai lựa chọn, nên số kết quả là:

\[
K=2^n.
\]

Mỗi kết quả có đúng \(n\) bit, do đó tổng đầu ra có:

\[
L=n2^n\text{ bit}.
\]

Một cách sinh đơn giản là duyệt các số từ 0 đến \(2^n-1\), rồi biểu diễn mỗi số bằng đúng \(n\) bit. Mã giả:

    for value = 0 .. 2^n - 1:
        bits = binary_representation(value, width = n)
        emit(bits)

Nếu phép tạo và ghi một chuỗi \(n\) bit tốn \(\Theta(n)\), tổng thời gian là \(\Theta(n2^n)\). Cận này khớp với kích thước đầu ra tường minh, nên thuật toán đạt mức tối ưu theo bậc đối với yêu cầu xuất mọi chuỗi trong mô hình đó.

Nếu chương trình lưu tất cả chuỗi vào một danh sách, bộ nhớ đầu ra là \(\Theta(n2^n)\) bit, chưa tính cấu trúc quản lý. Nếu chỉ phát từng chuỗi rồi giải phóng bộ đệm, bộ nhớ có thể giảm xuống còn phần trạng thái và bộ đệm \(O(n)\), tùy cách cài đặt. Tổng lượng dữ liệu phải truyền vẫn là \(n2^n\) bit.

Nếu giao diện chỉ cần xem 20 chuỗi đầu tiên, hệ thống có thể dừng sau 20 kết quả. Khi đó, tác vụ thực tế đã đổi thành “lấy tối đa 20 kết quả theo thứ tự sinh”. Cần ghi rõ giới hạn này và không mô tả nó là đã liệt kê toàn bộ \(2^n\) chuỗi.

## 9. Đầu ra trong API, tệp và giao diện người dùng

Giới hạn đầu ra không chỉ là vấn đề lý thuyết. Các hệ thống thực tế thường có giới hạn về kích thước phản hồi HTTP, thời gian chờ, bộ nhớ, dung lượng lưu trữ và khả năng hiển thị.

Khi thiết kế API trả danh sách lớn, cần xác định:

- Kích thước trang tối đa và cách lấy trang tiếp theo.
- Thứ tự kết quả có ổn định giữa các lần gọi hay không.
- Cursor có hết hạn hoặc phụ thuộc phiên truy vấn không.
- Phản hồi có thông tin tổng số kết quả hay chỉ báo còn dữ liệu.
- Hệ thống xử lý thế nào nếu người dùng ngắt kết nối giữa chừng.
- Có giới hạn thời gian, giới hạn số kết quả hoặc giới hạn byte không.

Kích thước phản hồi phải tính trên dữ liệu sau tuần tự hóa. Một danh sách 1.000 đối tượng có thể lớn hơn nhiều so với 1.000 mã định danh vì JSON thêm tên trường, dấu ngoặc, dấu phẩy, chuỗi thoát và biểu diễn Unicode. Nếu mỗi đối tượng chứa nội dung dài, kích thước byte có thể tăng nhanh hơn số lượng bản ghi.

Với tệp đầu ra, có thể ghi tuần tự theo luồng và báo tiến độ bằng số kết quả đã ghi hoặc số byte đã ghi. Nên xác định cách xử lý khi hết dung lượng, lỗi I/O hoặc tiến trình bị dừng giữa chừng. Nếu cần tệp hoàn chỉnh, có thể ghi vào tệp tạm rồi đổi tên sau khi ghi thành công; thao tác này cần phù hợp với tính nguyên tử của hệ thống tệp đang dùng.

Với giao diện, không nên cố dựng hàng triệu phần tử cùng lúc. Có thể dùng phân trang, tải thêm khi cuộn, tìm kiếm thu hẹp hoặc hiển thị thống kê trước khi người dùng yêu cầu xem chi tiết. Những lựa chọn này giúp hệ thống phản hồi tốt hơn và người dùng tập trung vào phần dữ liệu có ích.

## 10. Đo và báo cáo hiệu năng đúng cách

Một phép đo hữu ích cần tách các giai đoạn:

1. Tiền xử lý hoặc xây dựng cấu trúc dữ liệu.
2. Tìm kiếm và tạo kết quả.
3. Tuần tự hóa hoặc mã hóa kết quả.
4. Ghi ra tệp hoặc truyền qua mạng.
5. Phía nhận phân tích và hiển thị kết quả, nếu phần này thuộc phạm vi đo.

Nếu chỉ đo thời gian tạo đối tượng trong bộ nhớ rồi công bố đó là thời gian trả toàn bộ kết quả qua mạng, phép đo đã bỏ qua một phần chi phí đáng kể.

Khi benchmark, hãy ghi lại ít nhất kích thước đầu vào \(n\), số kết quả \(K\), kích thước đầu ra \(L\), thời gian tiền xử lý, thời gian sinh, thời gian ghi và bộ nhớ đỉnh. Nếu dùng phân trang, ghi cả kích thước trang và số trang. Với đầu ra ngẫu nhiên, cần mô tả hạt giống hoặc cách lấy mẫu để có thể tái lập phép đo.

Một báo cáo tốt có thể trình bày tốc độ tạo dữ liệu theo kết quả mỗi giây hoặc byte mỗi giây. Hai số đo này trả lời hai câu hỏi khác nhau: kết quả mỗi giây phản ánh tốc độ sinh đối tượng, còn byte mỗi giây phản ánh tốc độ tạo hoặc chuyển dữ liệu. Khi kích thước mỗi kết quả thay đổi, chỉ số byte mỗi giây thường giúp so sánh chi phí truyền chính xác hơn.

## 11. Các lỗi thường gặp

**Chỉ phân tích theo kích thước đầu vào.** Với bài toán liệt kê, phải tính thêm số kết quả \(K\) và tổng kích thước \(L\). Nếu không, cận thời gian có thể bỏ qua phần công việc bắt buộc.

**Cho rằng thuật toán nhanh thì đầu ra sẽ nhỏ.** Thời gian tìm một nghiệm và thời gian xuất mọi nghiệm là hai yêu cầu khác nhau. Một thuật toán có thể tìm từng nghiệm hiệu quả nhưng vẫn phải xuất lượng dữ liệu khổng lồ.

**Dùng \(O(K)\) khi kết quả có kích thước biến thiên.** Số lượng kết quả không phản ánh độ dài từng kết quả. Hãy dùng tổng kích thước \(L\), hoặc nêu rõ giả định mỗi kết quả có kích thước bị chặn.

**Gom toàn bộ kết quả vào RAM.** Cách làm này có thể tạo thêm bản sao trong quá trình tuần tự hóa và làm bộ nhớ tăng vượt dự kiến. Hãy cân nhắc streaming hoặc ghi theo lô nếu không cần giữ toàn bộ kết quả.

**Cắt bớt kết quả mà không thông báo.** Trả tối đa một số phần tử không đồng nghĩa với liệt kê đầy đủ. Phản hồi cần thể hiện giới hạn và cách tiếp tục nếu còn dữ liệu.

**Nhầm mô tả nén với danh sách đầy đủ.** Một biểu thức có thể đại diện cho rất nhiều kết quả, nhưng chỉ đáp ứng yêu cầu khi người nhận chấp nhận và có thể sử dụng biểu thức đó.

**Bỏ qua chi phí mã hóa và I/O.** Đếm số đối tượng được tạo không đủ để ước lượng thời gian truyền. Cần đo số byte thực tế và số lần chuyển khối khi phù hợp.

## 12. Quy trình phân tích một bài toán liệt kê

Khi gặp bài toán phải tạo nhiều kết quả, hãy lần lượt trả lời:

1. **Đầu vào được đo bằng gì?** Xác định \(n\), hoặc các đại lượng như số đỉnh \(V\), số cạnh \(E\).
2. **Yêu cầu đầu ra là gì?** Quyết định, tìm một nghiệm, đếm nghiệm hay liệt kê tất cả nghiệm?
3. **Có bao nhiêu kết quả?** Xác định \(K\), hoặc tìm một cận trên/cận dưới cho \(K\) theo \(n\).
4. **Mỗi kết quả dài bao nhiêu?** Ước lượng tổng kích thước \(L\) theo định dạng mã hóa.
5. **Cận dưới do đầu ra là gì?** Với đầu ra tường minh, đưa chi phí ghi \(L\) vào phân tích.
6. **Đo những loại thời gian nào?** Tách tiền xử lý, tìm kiếm, tạo kết quả, mã hóa và ghi.
7. **Bộ nhớ được quản lý ra sao?** Quyết định giữ tất cả, phát trực tiếp hay ghi theo lô.
8. **Có thể thay đổi cách trả kết quả không?** Xem xét phân trang, giới hạn, lọc, đếm, lấy mẫu hoặc biểu diễn nén; ghi rõ thay đổi đó trong hợp đồng đầu ra.
9. **Báo cáo giới hạn thế nào?** Nêu số kết quả đã trả, tổng byte, trạng thái còn kết quả và cách tiếp tục.

## 13. Tự kiểm tra cách hiểu

**Tình huống 1.** Một thuật toán phải xuất 50.000 chuỗi, mỗi chuỗi dài 200 ký tự. Nếu mỗi ký tự được ghi với chi phí hằng số, riêng việc ghi đầu ra cần ít nhất bao nhiêu thao tác theo mô hình đếm ký tự? Cần ít nhất \(50.000\times200=10.000.000\) thao tác ghi ký tự, chưa tính dấu phân cách và chi phí mã hóa.

**Tình huống 2.** Một bài toán có \(2^n\) nghiệm, mỗi nghiệm được mã hóa bằng \(n\) bit. Tổng kích thước đầu ra là bao nhiêu? Là \(n2^n\) bit. Vì thế, thuật toán liệt kê tường minh mọi nghiệm có cận dưới \(\Omega(n2^n)\) thao tác bit trong mô hình ghi từng bit.

**Tình huống 3.** Một API trả về 100 kết quả đầu tiên và có thể còn nhiều kết quả khác. Có thể ghi trạng thái tác vụ là “đã liệt kê tất cả” không? Không. API chỉ trả một trang hoặc một phần bị giới hạn; cần báo còn kết quả và cung cấp cách tiếp tục nếu hỗ trợ.

**Tình huống 4.** Một chương trình phát từng kết quả ra tệp, không giữ danh sách trong RAM. Điều đó có làm tổng kích thước dữ liệu phải ghi giảm đi không? Không. Streaming có thể giảm bộ nhớ đỉnh, nhưng tổng lượng đầu ra \(L\) và chi phí ghi vẫn còn.

**Tình huống 5.** Người dùng chỉ cần số lượng nghiệm. Có nhất thiết phải tạo từng nghiệm rồi đếm không? Không. Có thể tìm một thuật toán đếm trực tiếp nếu cấu trúc bài toán cho phép; độ khó của bài toán đếm cần được phân tích riêng.

## Kết luận

Với bài toán liệt kê, kích thước đầu vào chưa đủ để mô tả toàn bộ chi phí. Cần theo dõi số lượng kết quả \(K\) và tổng kích thước dữ liệu \(L\). Khi phải xuất tường minh mọi kết quả, riêng thao tác ghi đầu ra đã tạo ra cận dưới tỷ lệ với \(L\) theo mô hình chi phí phù hợp. Streaming, phân trang, lọc, giới hạn số lượng, đếm và biểu diễn nén giúp kiểm soát bộ nhớ hoặc lượng dữ liệu phải truyền khi hợp đồng cho phép. Một phân tích tốt luôn nêu rõ đang tìm một nghiệm hay liệt kê tất cả, đầu ra được mã hóa thế nào và phần chi phí nào đã được tính.