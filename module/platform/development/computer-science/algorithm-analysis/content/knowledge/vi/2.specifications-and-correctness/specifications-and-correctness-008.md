# Chứng minh bằng trao đổi trong thuật toán tham lam

Thuật toán tham lam xây dựng lời giải từng bước bằng cách chọn phương án có vẻ tốt nhất tại thời điểm hiện tại. Cách làm này thường đơn giản và hiệu quả, nhưng một lựa chọn tốt trước mắt không tự động dẫn đến lời giải tốt nhất toàn cục. Muốn chứng minh thuật toán tham lam đúng, ta phải chỉ ra rằng lựa chọn mà thuật toán đưa ra luôn có thể xuất hiện trong ít nhất một lời giải tối ưu.

**Chứng minh bằng trao đổi (exchange argument)** là một kỹ thuật quan trọng để lập luận điều đó. Ta bắt đầu từ một lời giải tối ưu bất kỳ, thay một phần quyết định của nó bằng lựa chọn tham lam, rồi chứng minh lời giải sau khi thay vẫn hợp lệ và không kém tốt hơn. Nếu có thể lặp lại việc thay thế cho từng bước, ta biến được một lời giải tối ưu thành lời giải do thuật toán tham lam tạo ra.

Bài học thuộc chương **Đặc tả và tính đúng** của module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. Module này nghiên cứu tính đúng đắn, thời gian và bộ nhớ của thuật toán bằng ký pháp tiệm cận, phân tích vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời xem xét cận dưới, độ khó, thuật toán song song, chi phí I/O và đo thực nghiệm. Trong bài học này, trọng tâm là cách chứng minh tính đúng đắn của một thuật toán tham lam bằng cách so sánh lời giải do thuật toán tạo ra với lời giải tối ưu.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích lựa chọn tham lam và vì sao cần chứng minh tính đúng đắn của nó.
- Mô tả cấu trúc của một chứng minh bằng trao đổi.
- Xác định phần tử hoặc quyết định cần thay trong một lời giải tối ưu.
- Chứng minh phép thay thế giữ tính khả thi và không làm xấu giá trị mục tiêu.
- Dùng lập luận trao đổi để chứng minh thuật toán chọn hoạt động kết thúc sớm nhất.
- Nhận biết các trường hợp không thể áp dụng trực tiếp một lập luận trao đổi và các lỗi chứng minh thường gặp.

## 1. Bài toán tối ưu và lựa chọn tham lam

Một bài toán tối ưu yêu cầu tìm một lời giải hợp lệ làm cực đại hoặc cực tiểu một hàm mục tiêu. Có thể mô tả bài toán bằng ba thành phần:

1. **Tập đầu vào:** dữ liệu mà bài toán nhận.
2. **Tập lời giải khả thi:** các phương án thỏa mọi ràng buộc của bài toán.
3. **Hàm mục tiêu:** giá trị dùng để so sánh các lời giải khả thi.

Ví dụ, trong bài toán lập lịch hoạt động, đầu vào là một tập hoạt động, mỗi hoạt động có thời điểm bắt đầu và kết thúc. Một lịch khả thi là tập các hoạt động không chồng lấn. Mục tiêu là chọn được số hoạt động lớn nhất.

Thuật toán tham lam xây dựng lời giải bằng cách lặp lại một quy tắc lựa chọn cục bộ. Ở mỗi bước, thuật toán:

- Xem xét những lựa chọn còn khả thi trong trạng thái hiện tại.
- Chọn một lựa chọn được đánh giá là tốt nhất theo quy tắc tham lam.
- Cố định lựa chọn đó và cập nhật trạng thái.
- Tiếp tục cho đến khi hoàn thành lời giải.

Ví dụ, khi lập lịch hoạt động để chọn được nhiều hoạt động nhất, một quy tắc tự nhiên là luôn chọn hoạt động kết thúc sớm nhất trong số các hoạt động hiện còn khả thi. Lựa chọn này để lại nhiều thời gian cho các hoạt động tiếp theo. Tuy nhiên, trực giác đó chưa phải là chứng minh: ta cần chỉ ra vì sao một lịch tối ưu luôn có thể được điều chỉnh để bắt đầu bằng hoạt động mà thuật toán chọn.

### Hai thuộc tính cần quan tâm

Khi chứng minh một thuật toán tham lam, thường cần làm rõ hai ý:

- **Lựa chọn tham lam có thể thuộc một lời giải tối ưu:** tồn tại ít nhất một lời giải tối ưu chứa lựa chọn mà thuật toán vừa đưa ra.
- **Bài toán còn lại có cấu trúc phù hợp:** sau khi cố định lựa chọn đó, phần việc chưa giải vẫn là một bài toán con mà ta có thể giải theo cùng nguyên tắc.

Ý thứ nhất thường được chứng minh bằng trao đổi. Ý thứ hai liên quan đến cấu trúc con tối ưu: phần còn lại của một lời giải tối ưu phải là lời giải tối ưu cho bài toán con tương ứng. Nếu phần còn lại chưa tối ưu, ta có thể thay nó bằng lời giải tốt hơn và cải thiện lời giải ban đầu, trái với giả thiết tối ưu.

## 2. Ý tưởng của chứng minh bằng trao đổi

Giả sử thuật toán tham lam chọn \(g\) ở bước đầu. Gọi \(O\) là một lời giải tối ưu bất kỳ. Nếu \(O\) đã chứa \(g\), ta có thể giữ nguyên. Nếu chưa, ta tìm một quyết định \(o\) trong \(O\) có thể thay bằng \(g\).

Ta tạo lời giải mới:

\[
O' = (O \setminus \{o\}) \cup \{g\}
\]

Ký hiệu trên chỉ minh họa phép thay một phần tử; trong bài toán khác, phép trao đổi có thể thay một cạnh, đổi thứ tự một số phần tử hoặc thay cả một nhóm quyết định.

Để phép trao đổi có ích, cần chứng minh hai điều:

1. **Tính khả thi:** \(O'\) vẫn thỏa tất cả ràng buộc của bài toán.
2. **Chất lượng không giảm:** với bài toán cực đại, giá trị mục tiêu của \(O'\) không nhỏ hơn \(O\); với bài toán cực tiểu, giá trị mục tiêu của \(O'\) không lớn hơn \(O\).

Vì \(O\) đã tối ưu, không thể có một lời giải khả thi tốt hơn nó. Do đó, nếu \(O'\) không kém hơn \(O\), thì \(O'\) cũng là một lời giải tối ưu. Ta đã chứng minh tồn tại một lời giải tối ưu chứa lựa chọn tham lam \(g\).

Sau đó, ta cố định \(g\), loại bỏ những lựa chọn không còn khả thi và xét bài toán con. Lặp lại lập luận cho từng bước sẽ cho thấy luôn tồn tại một lời giải tối ưu có cùng các lựa chọn với thuật toán tham lam. Vì thế, lời giải do thuật toán tạo ra là tối ưu.

### Mẫu lập luận tổng quát

Một chứng minh trao đổi thường có cấu trúc sau:

1. Chọn một lời giải tối ưu \(O\) của bài toán hiện tại.
2. Gọi \(g\) là lựa chọn tham lam ở bước kế tiếp.
3. Nếu \(O\) chưa chứa \(g\), xác định quyết định \(o\) sẽ được thay thế.
4. Xây dựng lời giải \(O'\) bằng cách thay \(o\) bằng \(g\).
5. Chứng minh \(O'\) vẫn khả thi.
6. So sánh hàm mục tiêu để chứng minh \(O'\) không kém hơn \(O\).
7. Kết luận \(O'\) cũng tối ưu và có chứa \(g\).
8. Xét bài toán còn lại sau khi cố định \(g\), rồi dùng quy nạp hoặc lặp lại lập luận.

Điểm khó nhất thường nằm ở bước 4 đến bước 6: phải tìm được phép thay cụ thể và chứng minh nó giữ mọi ràng buộc. Không thể chỉ nói rằng lựa chọn tham lam “có vẻ tốt hơn”.

## 3. Ví dụ đầy đủ: chọn nhiều hoạt động không chồng lấn nhất

Cho \(n\) hoạt động. Hoạt động \(i\) có thời điểm bắt đầu \(s_i\) và thời điểm kết thúc \(f_i\), với \(s_i < f_i\). Hai hoạt động tương thích nếu hoạt động trước kết thúc không muộn hơn thời điểm hoạt động sau bắt đầu.

Ta cần chọn tập hoạt động có số lượng lớn nhất sao cho không có hai hoạt động được chọn nào chồng lấn.

### Thuật toán tham lam

Quy tắc tham lam là chọn hoạt động kết thúc sớm nhất trong số các hoạt động hiện còn khả thi. Sau khi chọn một hoạt động, chỉ giữ lại những hoạt động bắt đầu từ hoặc sau thời điểm kết thúc của hoạt động vừa chọn.

~~~text
ACTIVITY-SELECTION(activities):
    sort activities by nondecreasing finish time
    selected = []
    last_finish = -infinity

    for activity in activities:
        if activity.start >= last_finish:
            append activity to selected
            last_finish = activity.finish

    return selected
~~~

Việc sắp xếp bảo đảm các hoạt động được xét theo thứ tự kết thúc không giảm. Điều kiện start >= last_finish bảo đảm hoạt động mới không chồng lấn với hoạt động đã chọn gần nhất.

### Chứng minh lựa chọn đầu tiên là an toàn

Gọi \(g\) là hoạt động có thời điểm kết thúc sớm nhất trong toàn bộ tập hoạt động. Ta cần chứng minh tồn tại một lịch tối ưu có chứa \(g\).

Xét một lịch tối ưu bất kỳ \(O\). Sắp các hoạt động trong \(O\) theo thứ tự thời gian. Gọi \(o\) là hoạt động đầu tiên của lịch này.

Vì \(g\) có thời điểm kết thúc sớm nhất trong tất cả hoạt động nên:

\[
f_g \leq f_o
\]

Nếu \(O\) đã chứa \(g\), kết luận đã đúng. Nếu chưa, thay \(o\) bằng \(g\), thu được lịch \(O'\).

Ta kiểm tra hai điều kiện:

- **Lịch vẫn khả thi:** \(g\) là hoạt động đầu tiên nên không có hoạt động nào trong lịch phải đứng trước nó. Mọi hoạt động tiếp theo trong \(O\) bắt đầu không sớm hơn \(f_o\). Vì \(f_g \leq f_o\), chúng cũng bắt đầu không sớm hơn \(f_g\), nên không chồng lấn với \(g\).
- **Số hoạt động không đổi:** ta chỉ thay một hoạt động bằng một hoạt động khác, nên \(|O'|=|O|\).

Do \(O\) là tối ưu và \(O'\) vẫn khả thi với cùng số hoạt động, \(O'\) cũng tối ưu. Như vậy, luôn tồn tại một lịch tối ưu bắt đầu bằng hoạt động \(g\) mà thuật toán tham lam chọn.

Đây chính là bước trao đổi: thay hoạt động đầu tiên của một lịch tối ưu bằng hoạt động kết thúc sớm nhất, mà không làm giảm số hoạt động có thể chọn.

### Chứng minh các bước tiếp theo

Sau khi chọn \(g\), các hoạt động còn có thể chọn là những hoạt động \(i\) thỏa:

\[
s_i \geq f_g
\]

Gọi tập này là \(R_g\). Phần còn lại của một lịch tối ưu có chứa \(g\) phải là một lịch tối ưu cho bài toán chọn hoạt động trên \(R_g\). Nếu phần còn lại không tối ưu, ta có thể thay nó bằng một lịch tốt hơn trên \(R_g\), vẫn ghép được với \(g\), và thu được lịch ban đầu tốt hơn. Điều đó mâu thuẫn với tính tối ưu.

Vì vậy, sau khi cố định \(g\), bài toán còn lại có cùng dạng với bài toán ban đầu nhưng trên một tập hoạt động nhỏ hơn. Ta có thể áp dụng lại lập luận trao đổi cho lựa chọn tham lam tiếp theo. Theo quy nạp trên số hoạt động còn lại, mọi lựa chọn của thuật toán đều có thể nằm trong một lời giải tối ưu.

Do thuật toán dừng khi không còn hoạt động khả thi, tập hoạt động cuối cùng là một lịch tối ưu.

### Ví dụ với dữ liệu cụ thể

Xét các hoạt động sau:

| Hoạt động | Bắt đầu \(s_i\) | Kết thúc \(f_i\) |
| --- | ---: | ---: |
| A | 1 | 4 |
| B | 3 | 5 |
| C | 0 | 6 |
| D | 5 | 7 |
| E | 8 | 9 |
| F | 5 | 9 |
| G | 6 | 10 |
| H | 8 | 11 |

Thuật toán xét theo thời điểm kết thúc:

1. Chọn A, kết thúc tại 4.
2. B và C bắt đầu trước 4 nên bỏ qua.
3. Chọn D vì bắt đầu tại 5, không sớm hơn thời điểm kết thúc 4.
4. Chọn E vì bắt đầu tại 8, không sớm hơn thời điểm kết thúc 7.

Kết quả là lịch \(\{A,D,E\}\), gồm ba hoạt động. Chứng minh trao đổi ở trên bảo đảm không có lịch khả thi nào chọn được nhiều hơn ba hoạt động.

### Độ phức tạp

Sắp xếp \(n\) hoạt động tốn \(O(n\log n)\). Vòng quét sau đó kiểm tra mỗi hoạt động một lần, tốn \(O(n)\). Tổng thời gian là:

\[
O(n\log n) + O(n) = O(n\log n)
\]

Nếu cần lưu danh sách hoạt động đã sắp xếp và danh sách kết quả, bộ nhớ phụ phụ thuộc vào cách cài đặt; bản thân vòng quét chỉ cần một số biến và danh sách đầu ra. Phần phân tích này mô tả chi phí của thuật toán. Chứng minh trao đổi ở trên mới là phần bảo đảm thuật toán trả về lời giải tối ưu.

## 4. Ví dụ khác: chứng minh Kruskal tìm cây khung nhỏ nhất

Lập luận trao đổi cũng xuất hiện trong thuật toán Kruskal. Cho đồ thị vô hướng liên thông có trọng số. Mục tiêu là tìm cây khung có tổng trọng số nhỏ nhất, gọi là cây khung nhỏ nhất (MST).

Kruskal sắp xếp các cạnh theo trọng số tăng dần. Duyệt lần lượt từng cạnh và thêm cạnh vào rừng hiện tại nếu hai đầu cạnh đang thuộc hai thành phần liên thông khác nhau. Nếu hai đầu đã cùng thành phần, bỏ qua cạnh vì thêm nó sẽ tạo chu trình.

### Bất biến cần chứng minh

Ta dùng bất biến:

**Sau mỗi lần Kruskal thêm cạnh, rừng hiện tại là một phần của ít nhất một cây khung nhỏ nhất.**

Ban đầu, rừng không có cạnh và có thể nằm trong mọi cây khung. Giả sử bất biến đúng trước khi xét cạnh \(e\). Nếu hai đầu của \(e\) đã cùng thành phần, thuật toán bỏ qua và bất biến không đổi.

Xét trường hợp \(e=(u,v)\) nối hai thành phần khác nhau của rừng. Theo giả thiết quy nạp, tồn tại một cây khung nhỏ nhất \(T\) chứa tất cả cạnh của rừng hiện tại.

Nếu \(e\) đã thuộc \(T\), ta có thể thêm \(e\) vào rừng mà vẫn giữ \(T\) chứa rừng mới.

Nếu \(e\) chưa thuộc \(T\), thêm \(e\) vào \(T\) tạo ra đúng một chu trình. Trên đường đi trong \(T\) nối \(u\) với \(v\), phải có ít nhất một cạnh \(f\) nối hai thành phần khác nhau của rừng hiện tại. Cạnh \(f\) không thuộc rừng hiện tại, vì các cạnh của rừng chỉ nối những đỉnh bên trong cùng một thành phần.

Kruskal đã chọn cạnh \(e\) có trọng số nhỏ nhất trong các cạnh đang nối hai thành phần khác nhau. Do đó:

\[
w(e) \leq w(f)
\]

Loại \(f\) khỏi \(T\) và thêm \(e\), ta thu được:

\[
T' = T - \{f\} + \{e\}
\]

Đồ thị \(T'\) vẫn liên thông và không có chu trình, nên vẫn là cây khung. Trọng số của nó không lớn hơn \(T\):

\[
w(T') = w(T) - w(f) + w(e) \leq w(T)
\]

Vì \(T\) là cây khung nhỏ nhất, \(T'\) cũng phải là cây khung nhỏ nhất. Đồng thời, \(T'\) chứa các cạnh của rừng mới vì \(f\) không nằm trong rừng và \(e\) đã được thêm vào. Bất biến được duy trì.

Khi thuật toán kết thúc trên đồ thị liên thông, rừng có một thành phần và là cây khung. Theo bất biến, nó nằm trong một cây khung nhỏ nhất; vì cả hai đều là cây khung có cùng số cạnh, rừng đó chính là một cây khung nhỏ nhất.

Đây cũng là một chứng minh trao đổi: nếu cạnh tham lam chưa nằm trong cây tối ưu đang xét, ta loại một cạnh thích hợp trên chu trình và thay bằng cạnh tham lam có trọng số không lớn hơn.

## 5. Một quy tắc tham lam sai: chọn đồng xu lớn nhất trước

Không phải mọi quy tắc chọn cục bộ đều có thể được chứng minh bằng trao đổi. Xét hệ tiền có các mệnh giá \(1\), \(3\) và \(4\), và cần tạo tổng \(6\) bằng số đồng ít nhất.

Quy tắc tham lam “luôn lấy đồng có mệnh giá lớn nhất không vượt quá số tiền còn lại” chọn:

\[
4 + 1 + 1 = 6
\]

Kết quả dùng ba đồng. Nhưng lời giải tối ưu là:

\[
3 + 3 = 6
\]

chỉ dùng hai đồng.

Ở đây, lựa chọn đồng \(4\) đầu tiên không thể được trao đổi để tạo ra một lời giải tối ưu có chứa đồng \(4\), bởi mọi cách biểu diễn tổng \(6\) có chứa đồng \(4\) cần ít nhất hai đồng \(1\) nữa. Lời giải tối ưu \(\{3,3\}\) không thể thay một đồng \(3\) bằng đồng \(4\) mà vẫn giữ tổng bằng \(6\).

Ví dụ này cho thấy trực giác “chọn phần tử lớn nhất” không đủ để chứng minh. Một thuật toán tham lam chỉ đúng với những bài toán có cấu trúc cho phép lựa chọn cục bộ được mở rộng thành lời giải tối ưu. Một hệ mệnh giá khác có thể khiến cùng quy tắc tham lam đúng, nhưng cần chứng minh cho hệ mệnh giá và giả định cụ thể đó.

## 6. Cách tìm phép trao đổi phù hợp

Khi thiết kế chứng minh, hãy bắt đầu từ đặc điểm của lựa chọn tham lam và ràng buộc của lời giải:

### Với bài toán lập lịch

Nếu lựa chọn tham lam kết thúc sớm, hãy xem thời điểm kết thúc đó ảnh hưởng thế nào đến các hoạt động sau. Thay hoạt động đầu tiên của lịch tối ưu bằng hoạt động kết thúc sớm hơn thường giữ được mọi hoạt động phía sau.

Nếu lựa chọn tham lam bắt đầu sớm nhất hoặc có thời lượng ngắn nhất, cần kiểm tra kỹ hơn. Những tiêu chí này không tự động giữ được không gian cho phần còn lại và có thể dẫn đến phản ví dụ.

### Với bài toán cây và đồ thị

Nếu lựa chọn tham lam là một cạnh, hãy xét việc thêm cạnh đó tạo chu trình nào hoặc cắt nào trong đồ thị. Có thể tìm một cạnh khác trên chu trình để loại bỏ, sao cho cấu trúc vẫn hợp lệ và tổng trọng số không tăng.

### Với bài toán phân bổ

Nếu lựa chọn tham lam phân bổ một lượng tài nguyên cho một đối tượng, hãy so sánh với một phân bổ tối ưu. Cần chứng minh có thể chuyển một phần tài nguyên từ đối tượng này sang đối tượng khác mà không vi phạm giới hạn và không làm mục tiêu xấu đi.

### Với bài toán có thứ tự

Nếu lời giải là một chuỗi quyết định, hãy so sánh vị trí đầu tiên mà lời giải tối ưu khác lời giải tham lam. Một phép đổi thứ tự hai quyết định có thể tạo ra lời giải bắt đầu giống tham lam mà vẫn giữ tính khả thi và chi phí.

Trong mọi trường hợp, đừng chọn phép trao đổi chỉ vì nó dễ viết. Phải kiểm tra tất cả ràng buộc có thể bị ảnh hưởng, bao gồm ràng buộc với phần trước, phần sau và toàn bộ lời giải.

## 7. Những điều phải chứng minh trong một lập luận trao đổi

Một phép thay thế hợp lệ cần được kiểm tra có hệ thống:

| Câu hỏi | Điều cần chỉ ra |
| --- | --- |
| Lời giải ban đầu là gì? | Đó là một lời giải tối ưu bất kỳ, hoặc tối ưu cho bài toán con hiện tại |
| Lựa chọn tham lam là gì? | Nêu rõ quy tắc và tập lựa chọn đang khả thi |
| Quyết định nào được thay? | Xác định phần tử, cạnh, vị trí hoặc nhóm quyết định cụ thể |
| Tính khả thi có được giữ không? | Kiểm tra mọi ràng buộc sau khi thay |
| Hàm mục tiêu thay đổi ra sao? | Chứng minh không xấu hơn theo hướng cực đại hoặc cực tiểu |
| Vì sao vẫn tối ưu? | Lời giải mới khả thi và không kém lời giải tối ưu ban đầu |
| Các bước sau có áp dụng được không? | Xác định bài toán con và chứng minh phần còn lại tối ưu |

Với bài toán cực đại, nếu \(F(O') \geq F(O)\) và \(O\) đã tối đa hóa \(F\), thì \(O'\) cũng tối ưu. Với bài toán cực tiểu, dùng chiều bất đẳng thức ngược lại: \(F(O') \leq F(O)\). Việc so sánh phải dựa trên đúng hàm mục tiêu, không chỉ số lượng quyết định nếu bài toán tối ưu một đại lượng khác.

Nếu có nhiều lời giải tối ưu hoặc nhiều lựa chọn tham lam đồng hạng, ta chỉ cần chứng minh tồn tại một lời giải tối ưu tương thích với lựa chọn được thuật toán chọn. Không cần chứng minh mọi lời giải tối ưu đều đã chứa lựa chọn đó.

## 8. Dùng quy nạp để hoàn tất chứng minh

Trao đổi thường chứng minh được rằng có một lời giải tối ưu chứa lựa chọn tham lam ở bước hiện tại. Để chứng minh toàn bộ thuật toán đúng, ta kết hợp kết quả này với quy nạp.

Một cách trình bày phổ biến là quy nạp theo số quyết định còn lại:

- **Cơ sở:** nếu không còn lựa chọn hoặc bài toán con có kích thước bằng không, lời giải rỗng là tối ưu cho bài toán con đó.
- **Giả thiết quy nạp:** thuật toán tham lam tạo lời giải tối ưu cho mọi bài toán con có ít hơn \(k\) lựa chọn.
- **Bước quy nạp:** với bài toán có \(k\) lựa chọn, phép trao đổi cho biết tồn tại một lời giải tối ưu bắt đầu bằng lựa chọn tham lam \(g\). Phần còn lại của lời giải tối ưu đó phải tối ưu cho bài toán con sau khi cố định \(g\). Theo giả thiết quy nạp, thuật toán tham lam giải bài toán con này tối ưu. Ghép \(g\) với lời giải con thu được lời giải tối ưu cho bài toán ban đầu.

Một cách tương đương là duy trì bất biến: sau mỗi bước, tồn tại ít nhất một lời giải tối ưu chứa toàn bộ các lựa chọn mà thuật toán đã cố định. Phép trao đổi bảo đảm bất biến tiếp tục đúng ở bước kế tiếp. Khi thuật toán dừng, toàn bộ lời giải tham lam là một lời giải tối ưu.

## 9. Các lỗi thường gặp khi chứng minh tham lam

- **Chỉ mô tả trực giác:** nói lựa chọn “để lại nhiều cơ hội hơn” nhưng không chứng minh bằng bất đẳng thức hoặc quan hệ khả thi cụ thể.
- **Không chọn một lời giải tối ưu để so sánh:** phép trao đổi cần xuất phát từ lời giải tối ưu, không phải một lời giải bất kỳ.
- **Không xác định phần bị thay:** cần nói rõ thay quyết định nào và xây dựng lời giải mới ra sao.
- **Chỉ kiểm tra mục tiêu mà quên tính khả thi:** lời giải có giá trị tốt hơn nhưng vi phạm ràng buộc thì không hợp lệ.
- **Không kiểm tra phần còn lại:** một lựa chọn an toàn ở bước đầu chưa đủ nếu phần bài toán còn lại không được giải tối ưu.
- **Dùng sai chiều bất đẳng thức:** bài toán cực đại và cực tiểu có hướng so sánh khác nhau.
- **Cho rằng mọi tối ưu đều phải chứa lựa chọn tham lam:** thông thường chỉ cần chứng minh có ít nhất một lời giải tối ưu chứa lựa chọn đó.
- **Bỏ qua trường hợp bằng nhau:** nếu nhiều lựa chọn có cùng giá trị, cần bảo đảm quy tắc xử lý hòa vẫn thỏa lập luận.
- **Khái quát từ một ví dụ:** một ví dụ thành công chỉ minh họa kỹ thuật, không chứng minh quy tắc tham lam đúng cho mọi đầu vào.

## 10. Quy trình viết chứng minh bằng trao đổi

Khi hoàn thiện lời giải cho một bài toán tham lam, có thể dùng trình tự sau:

1. Phát biểu chính xác bài toán tối ưu, các ràng buộc và hàm mục tiêu.
2. Mô tả quy tắc tham lam và xác định tập lựa chọn khả thi tại mỗi trạng thái.
3. Xác định trạng thái hoặc bài toán con sau khi cố định một lựa chọn.
4. Chọn một lời giải tối ưu bất kỳ cho trạng thái hiện tại.
5. So sánh lựa chọn đầu tiên của lời giải tối ưu với lựa chọn tham lam.
6. Xây dựng phép trao đổi cụ thể.
7. Chứng minh lời giải sau trao đổi vẫn khả thi.
8. Chứng minh giá trị mục tiêu không xấu đi.
9. Kết luận tồn tại một lời giải tối ưu có lựa chọn tham lam.
10. Dùng cấu trúc con tối ưu và quy nạp hoặc bất biến để chứng minh mọi bước còn lại.
11. Sau khi chứng minh đúng, phân tích riêng thời gian, bộ nhớ và các tài nguyên liên quan.

Chứng minh tính đúng đắn và phân tích độ phức tạp trả lời hai câu hỏi khác nhau. Phép trao đổi bảo đảm thuật toán giải đúng bài toán tối ưu; phân tích vòng lặp hoặc cấu trúc dữ liệu cho biết thuật toán cần bao nhiêu tài nguyên.

## Kết luận

Chứng minh bằng trao đổi cho thấy lựa chọn tham lam có thể được đưa vào một lời giải tối ưu mà không làm mất tính khả thi hoặc làm xấu hàm mục tiêu. Khi lặp lại lập luận này cho từng bước và chứng minh phần bài toán còn lại vẫn được giải tối ưu, ta có thể kết luận thuật toán tham lam tạo ra lời giải tối ưu toàn cục.

Để lập luận chặt chẽ, luôn bắt đầu từ một lời giải tối ưu, xác định chính xác phần cần thay, kiểm tra mọi ràng buộc, so sánh hàm mục tiêu và hoàn tất bằng quy nạp hoặc bất biến. Nếu không tìm được phép trao đổi hợp lệ, trực giác tham lam chưa đủ để kết luận thuật toán đúng; cần tìm một cấu trúc chứng minh khác hoặc kiểm tra quy tắc lựa chọn bằng phản ví dụ.
