# Dòng dữ liệu, số lượt đọc và giới hạn bộ nhớ lưu trạng thái

Thuật toán xử lý dòng dữ liệu (streaming algorithm) nhận các phần tử lần lượt và thường không thể lưu toàn bộ đầu vào. Thay vì giữ cả dãy, thuật toán duy trì một trạng thái nhỏ, cập nhật trạng thái khi phần tử mới đến và trả lời truy vấn từ trạng thái đó.

Hai tài nguyên quan trọng là số lượt đọc dòng dữ liệu (passes) và lượng bộ nhớ trạng thái (space). Một thuật toán có thể đọc mỗi phần tử một lần nhưng cần nhiều bộ nhớ; thuật toán khác có thể dùng ít bộ nhớ hơn bằng cách đọc lại dữ liệu nhiều lần. Vì vậy cần phân tích đồng thời số lượt đọc, số bit trạng thái, thời gian cập nhật và độ chính xác của kết quả.

Bài học xây dựng mô hình dòng dữ liệu, phân biệt các kiểu cập nhật, phân tích bộ nhớ theo bit và word, minh họa bằng bộ đếm, reservoir sampling và sketch, đồng thời chứng minh một cận dưới bộ nhớ cho bài toán phát hiện phần tử trùng lặp.

## 1. Mô hình dòng dữ liệu

Một dòng dữ liệu hữu hạn có thể viết:

~~~text
S = (a_1, a_2, ..., a_n)
~~~

Thuật toán nhận a_1 trước, sau đó a_2 và tiếp tục đến a_n. Tại thời điểm xử lý a_i, thuật toán không nhất thiết còn truy cập được các phần tử trước đó.

Một thuật toán streaming thường có dạng:

~~~text
state = initialize()
for each item a_i in the stream:
    state = update(state, a_i)
answer = query(state)
~~~

Trạng thái là toàn bộ thông tin thuật toán giữ lại để xử lý phần còn lại của dòng và trả lời truy vấn. Nếu hai tiền tố khác nhau dẫn đến cùng trạng thái, thuật toán sẽ không phân biệt được chúng trong tương lai.

### 1.1. Mô hình insertion-only

Trong mô hình insertion-only, mỗi phần tử mới chỉ làm tăng tần suất hoặc thêm một mục vào dữ liệu. Không có thao tác xóa hay cập nhật âm.

Ví dụ: lượt xem trang, sự kiện click, giao dịch mới hoặc số lần xuất hiện của một khóa.

### 1.2. Mô hình turnstile

Trong mô hình turnstile, dòng gồm các cập nhật có dấu:

~~~text
(i, delta), where delta may be positive or negative
~~~

Một cập nhật có thể tăng hoặc giảm tần suất của mục i. Mô hình strict turnstile yêu cầu vector tần suất không âm sau mỗi cập nhật; mô hình general turnstile có thể cho phép tần suất trung gian âm. Một số bài toán general turnstile vẫn áp đặt điều kiện vector cuối cùng không âm.

Thuật toán phù hợp với insertion-only chưa chắc dùng được trong turnstile, vì một cập nhật xóa có thể làm mất hiệu lực của trạng thái đã tích lũy.

## 2. Số lượt đọc và số lần truy cập phần tử

### 2.1. Một lượt đọc

Thuật toán một lượt (one-pass) xử lý mỗi phần tử theo thứ tự và không quay lại đầu vào. Sau khi đọc xong a_i, thuật toán chỉ còn trạng thái đã lưu và phần tử hiện tại.

One-pass hữu ích khi dữ liệu đến trực tuyến, nguồn dữ liệu không thể tua lại, hoặc việc đọc lại rất đắt.

### 2.2. Nhiều lượt đọc

Thuật toán p-pass có thể quét lại toàn bộ dòng p lần. Nếu mỗi lượt đọc n phần tử, tổng số lượt truy cập phần tử là p*n, chưa kể chi phí tìm kiếm, giải mã hoặc truyền dữ liệu từ nguồn.

Nhiều lượt đọc có thể giảm nhu cầu lưu trạng thái vì thuật toán được phép tính một phần kết quả trong lượt trước rồi dùng lượt sau để hoàn thiện. Tuy nhiên, việc đọc lại có thể tốn I/O, độ trễ mạng và năng lượng.

### 2.3. Online và streaming không hoàn toàn đồng nghĩa

Một thuật toán online phải đưa ra quyết định khi chưa biết tương lai và thường không thể sửa lại quyết định đã cam kết. Một thuật toán streaming tập trung vào việc xử lý dòng với bộ nhớ hạn chế; nó có thể chỉ cần trả lời truy vấn sau khi đọc xong.

Vì vậy, cần nêu rõ thuật toán phải xuất kết quả ngay khi phần tử đến hay được phép chờ đến cuối dòng.

## 3. Bộ nhớ trạng thái được đo như thế nào?

Nếu thuật toán có tối đa M bit trạng thái, số trạng thái có thể phân biệt không vượt:

~~~text
number_of_states <= 2^M
~~~

Do đó, một cận dưới bộ nhớ thường được chứng minh bằng cách chỉ ra thuật toán phải phân biệt ít nhất K trường hợp tiền tố:

~~~text
2^M >= K
M >= log_2(K)
~~~

Đây là nguyên tắc đếm trạng thái. Nếu hai tiền tố cần dẫn đến hai câu trả lời khác nhau khi nối cùng một hậu tố, chúng không thể được gộp vào cùng trạng thái.

### 3.1. Bit và word

Không nên chỉ nói thuật toán dùng O(k) bộ nhớ mà không nêu một đơn vị. Nếu một word có w bit:

~~~text
O(k) words = O(k * w) bits
~~~

Một khóa trong miền U cần khoảng ceil(log_2 U) bit để biểu diễn. Vì vậy lưu k khóa có thể cần O(k log U) bit, chưa tính chỉ số, bộ đếm, con trỏ và metadata.

### 3.2. Những gì được tính vào trạng thái

Thông thường cần tính:

- Các khóa hoặc mẫu được giữ lại.
- Bộ đếm số phần tử đã đọc.
- Bảng băm, cây, heap hoặc cấu trúc tóm tắt.
- Seed hoặc trạng thái bộ sinh số ngẫu nhiên nếu cần tái lập lựa chọn.
- Bộ đệm và metadata do thuật toán yêu cầu.

Nếu mô hình loại trừ input buffer, output buffer hoặc bộ nhớ của hệ thống, phải nêu rõ. Hai kết quả space chỉ có thể so sánh khi cùng quy ước.

## 4. Ví dụ: tính tổng chính xác bằng một lượt

Giả sử dòng gồm n số nguyên không âm, mỗi số không vượt U. Ta muốn tính tổng chính xác:

~~~text
sum = 0
for each value a_i:
    sum = sum + a_i
return sum
~~~

Thuật toán chỉ cần một bộ tích lũy. Tổng lớn nhất là nU, nên bộ tích lũy cần:

~~~text
ceil(log_2(nU + 1)) bits
~~~

Nếu cần xuất thêm số phần tử đã đọc, thuật toán có thể cần thêm O(log n) bit cho bộ đếm. Đây là thuật toán một lượt, work O(n), trạng thái rất nhỏ so với lưu toàn bộ dòng.

Ví dụ cho thấy streaming không nhất thiết phải xấp xỉ. Với một số phép tổng hợp có tính kết hợp, có thể tính kết quả chính xác bằng trạng thái nhỏ.

## 5. Ví dụ: reservoir sampling

Giả sử dòng có n phần tử nhưng n chưa biết trước. Ta muốn lấy mẫu ngẫu nhiên đều k phần tử mà không lưu toàn bộ dòng.

Reservoir sampling duy trì một reservoir có tối đa k phần tử:

~~~text
reservoir = first k items
for i = k+1, k+2, ...:
    choose j uniformly from {1, ..., i}
    if j <= k:
        reservoir[j] = item_i
return reservoir
~~~

Sau khi xử lý i phần tử, mỗi phần tử trong i phần tử đã thấy có xác suất k/i được nằm trong reservoir. Vì vậy, khi dòng kết thúc, mọi tập con kích thước k có xác suất như nhau được chọn.

### 5.1. Vì sao mẫu là đều?

Một phần tử mới ở vị trí i được đưa vào reservoir với xác suất k/i. Nếu được chọn, nó thay thế một trong k vị trí. Do đó xác suất phần tử mới còn trong reservoir là k/i.

Với một phần tử cũ đã có trong reservoir sau i-1 phần tử, nó bị thay thế ở bước i nếu j chọn đúng vị trí của nó, xác suất 1/i. Xác suất nó tiếp tục ở lại là 1 - 1/i = (i-1)/i.

Nếu trước bước i xác suất một phần tử cũ có mặt là k/(i-1), sau bước i:

~~~text
(k/(i-1)) * ((i-1)/i) = k/i
~~~

Vì vậy bất biến xác suất k/i được duy trì cho mọi phần tử đã thấy.

Để chứng minh cả tập mẫu là đều, xét một tập con S kích thước k của i phần tử đầu. Giả sử ở bước i-1, mọi tập con kích thước k đều có xác suất 1/C(i-1,k).

- Nếu phần tử thứ i không thuộc S, reservoir trước bước i phải đúng bằng S và thuật toán phải không thay thế phần tử nào. Xác suất là (1/C(i-1,k)) * ((i-k)/i) = 1/C(i,k).
- Nếu phần tử thứ i thuộc S, reservoir trước bước i phải chứa S bỏ phần tử mới và thêm đúng một phần tử e ngoài S. Có i-k lựa chọn cho e; mỗi reservoir cũ có xác suất 1/C(i-1,k), và xác suất chọn đúng slot chứa e để thay là 1/i. Tổng xác suất là (i-k)/(i*C(i-1,k)) = 1/C(i,k).

Hai trường hợp cho thấy mọi tập con S kích thước k của i phần tử đều có cùng xác suất 1/C(i,k). Bởi vậy reservoir là mẫu không hoàn lại đều.

### 5.2. Tài nguyên

Reservoir lưu k phần tử, mỗi phần tử cần O(log U) bit nếu miền giá trị có U khả năng. Bộ đếm i cần O(log n) bit. Tổng bộ nhớ:

~~~text
O(k log U + log n) bits
~~~

Thuật toán đọc một lượt, dùng O(n) lần cập nhật tổng thể và O(k) trạng thái phần tử. Việc chọn số ngẫu nhiên và thay thế có chi phí hằng số kỳ vọng trên mỗi phần tử trong mô hình phù hợp.

## 6. Ví dụ: Count-Min Sketch cho tần suất

Giả sử dòng là insertion-only và f(x) là số lần khóa x xuất hiện. Nếu lưu một bộ đếm cho mọi khóa trong miền U, bộ nhớ có thể là O(U log n) bit. Khi U lớn, ta có thể dùng một sketch để ước lượng tần suất với sai số có kiểm soát.

Count-Min Sketch dùng một bảng w cột và d hàng, cùng d hàm băm h_1, ..., h_d. Khi phần tử x xuất hiện:

~~~text
for row r = 1 to d:
    C[r, h_r(x)] += 1
~~~

Để truy vấn tần suất x, lấy giá trị nhỏ nhất trong các ô tương ứng:

~~~text
estimate(x) = min_r C[r, h_r(x)]
~~~

Với cập nhật không âm, một cấu hình thường dùng là:

~~~text
w = ceil(e / epsilon)
d = ceil(ln(1 / delta))
~~~

Khi chọn hàm băm phù hợp, với xác suất ít nhất 1 - delta, ước lượng cho một khóa truy vấn cố định không nhỏ hơn tần suất thật và sai số cộng không vượt epsilon * ||f||_1. Nếu truy vấn được chọn thích nghi dựa trên các câu trả lời trước, cần phân tích bảo đảm xác suất riêng; không tự động dùng lại cận cho một truy vấn cố định.

### 6.1. Tài nguyên và đánh đổi

- Bộ nhớ có w*d bộ đếm, tức O((1/epsilon) log(1/delta)) bộ đếm.
- Nếu mỗi bộ đếm cần O(log n) bit, bộ nhớ bit là O((1/epsilon) log(1/delta) log n).
- Cần tính thêm seed hoặc mô tả các hàm băm; phần bộ nhớ này phụ thuộc họ hàm băm và cách cài đặt.
- Mỗi cập nhật chạm d ô, nên thời gian cập nhật là O(log(1/delta)).
- Truy vấn cũng đọc d ô và lấy giá trị nhỏ nhất.

Sketch dùng ít bộ nhớ hơn bảng tần suất đầy đủ nhưng không trả lời chính xác mọi tần suất. Sai số và xác suất thất bại là một phần của đặc tả thuật toán, không phải chi tiết có thể bỏ qua.

Count-Min Sketch chuẩn phù hợp với tần suất không âm. Với dòng turnstile có cập nhật âm, cần cấu trúc và định lý khác; không được tự động áp dụng bảo đảm trên.

## 7. Cận dưới bộ nhớ: phát hiện phần tử trùng lặp

Xét bài toán: dòng gồm các phần tử thuộc vũ trụ [U], thuật toán phải trả lời Có nếu có ít nhất một phần tử xuất hiện từ hai lần trở lên và Không nếu mọi phần tử đều khác nhau.

Ta chứng minh một thuật toán một lượt chính xác cần Omega(U) bit trạng thái. Lập luận còn áp dụng cho thuật toán ngẫu nhiên có xác suất sai bị chặn bởi một hằng số, theo cận dưới giao tiếp tương ứng.

### 7.1. Quy dẫn từ Set Disjointness

Giả sử Alice có tập A thuộc [U], Bob có tập B thuộc [U]. Mục tiêu Set Disjointness là xác định A giao B có rỗng hay không.

Tạo dòng dữ liệu gồm:

~~~text
first:  each element of A exactly once
second: each element of B exactly once
~~~

Vì mỗi phần riêng không có phần tử lặp, toàn bộ dòng có phần tử trùng khi và chỉ khi A giao B khác rỗng.

### 7.2. Trạng thái streaming trở thành thông điệp

Alice chạy thuật toán streaming trên phần đầu chứa A. Sau khi đọc xong A, Alice gửi toàn bộ trạng thái M bit của thuật toán cho Bob. Bob khôi phục trạng thái đó, tiếp tục chạy trên các phần tử của B và đọc câu trả lời cuối.

Như vậy, một thuật toán streaming một lượt với M bit bộ nhớ tạo ra một giao thức giao tiếp một chiều dùng M bit để giải Set Disjointness.

Độ phức tạp giao tiếp một chiều của Set Disjointness trên vũ trụ U cần Omega(U) bit trong mô hình tất định và cả mô hình ngẫu nhiên với xác suất sai hằng số. Do đó:

~~~text
M = Omega(U) bits
~~~

Đây là cận dưới cho phát hiện trùng lặp một lượt trên miền khóa tổng quát. Nó cho thấy không thể luôn giải bài toán chính xác bằng một trạng thái nhỏ chỉ vì mỗi phần tử được xử lý đúng một lần.

### 7.3. Ý nghĩa của số lượt đọc

Lập luận trên dùng việc thuật toán chỉ chuyển một trạng thái từ tiền tố A sang hậu tố B. Nếu cho phép nhiều lượt, thuật toán có thể trao đổi thêm thông tin qua các lần quét; khi đó cận dưới phải tính cả số lượt và dạng giao tiếp nhiều vòng.

Không được kết luận rằng tăng số lượt luôn giảm bộ nhớ theo một công thức cố định. Mức trade-off phụ thuộc bài toán và cận dưới tương ứng; cần chứng minh cho từng mô hình.

## 8. Phân tích thời gian và chi phí đọc dữ liệu

Nếu thuật toán xử lý n phần tử trong p lượt, số lần phần tử được đọc là p*n. Nếu mỗi lần cập nhật trạng thái tốn t_update và mỗi lượt có chi phí khởi tạo t_pass, một mô hình thời gian đơn giản là:

~~~text
T(n, p) = O(p * n * t_update + p * t_pass + T_query)
~~~

Mô hình này chưa tính chi phí mạng hoặc truy cập lưu trữ ngoài. Nếu dữ liệu nằm trên đĩa và mỗi block chứa B phần tử, một lượt quét tuần tự cần xấp xỉ ceil(n/B) lần đọc block; p lượt cần p * ceil(n/B) lần đọc block, cộng chi phí seek hoặc truy cập ngẫu nhiên nếu có.

Một thuật toán có bộ nhớ nhỏ nhưng cần nhiều lượt đọc có thể tốn thời gian I/O lớn. Ngược lại, tăng bộ nhớ để lưu một chỉ mục hoặc summary có thể giảm số lần quét. Đây là trade-off giữa space, passes và I/O.

### 8.1. Nguồn dữ liệu có cho phép đọc lại không?

Nhiều dòng dữ liệu trực tiếp từ mạng, cảm biến hoặc log chỉ có thể đọc một lần. Một thuật toán p-pass chỉ khả thi nếu nguồn có thể tua lại, dữ liệu được lưu tạm, hoặc hệ thống có thể yêu cầu phát lại.

Nếu phải ghi toàn bộ dòng ra đĩa chỉ để có thể đọc lại, chi phí ghi và lưu trữ đó phải được tính. Không thể xem nhiều lượt đọc là miễn phí.

## 9. Cách chọn thiết kế streaming

Khi thiết kế thuật toán cho dòng dữ liệu, hãy xác định:

1. Dòng là insertion-only hay turnstile?
2. Thuật toán phải trả lời online hay chỉ cần kết quả sau khi đọc xong?
3. Nguồn cho phép một lượt hay nhiều lượt đọc?
4. Bộ nhớ được giới hạn theo bit, word, số khóa hay số bộ đếm?
5. Kết quả cần chính xác tuyệt đối hay chấp nhận sai số?
6. Nếu xấp xỉ, sai số cộng hay tương đối, và xác suất thất bại delta là bao nhiêu?
7. Chi phí cập nhật mỗi phần tử và chi phí truy vấn là bao nhiêu?
8. Nếu dùng nhiều pass, chi phí đọc lại từ nguồn là bao nhiêu?
9. Nếu dùng ngẫu nhiên, seed và trạng thái ngẫu nhiên có được tính vào bộ nhớ không?

| Thuộc tính | Câu hỏi cần trả lời |
|---|---|
| Passes | Đọc dòng bao nhiêu lượt? |
| Space | Trạng thái cần bao nhiêu bit hoặc word? |
| Accuracy | Chính xác hay có sai số và xác suất thất bại? |
| Update time | Mỗi phần tử cần bao nhiêu thời gian? |
| Query time | Trả lời truy vấn từ trạng thái tốn bao nhiêu thời gian? |

## 10. Những lỗi thường gặp

- Đếm số biến mà không đổi sang bit. Lưu k khóa trong miền U thường cần O(k log U) bit, không phải chỉ O(k) bit.
- Bỏ qua bộ đếm và metadata. Bộ đếm vị trí, seed, bảng băm và bộ đệm đều có thể góp phần vào trạng thái.
- Nhầm one-pass với online output. Một thuật toán có thể đọc một lượt nhưng chỉ trả lời sau khi dòng kết thúc.
- Giả định có thể đọc lại dòng. Nguồn trực tiếp có thể không tua lại; nhiều pass có thể đòi hỏi lưu trữ hoặc phát lại.
- Không nêu mô hình cập nhật. Thuật toán insertion-only có thể sai khi gặp cập nhật âm hoặc xóa.
- Tuyên bố chính xác khi thuật toán chỉ lưu sketch. Cần ghi rõ sai số, xác suất thất bại và điều kiện của định lý.
- Dùng bảo đảm Count-Min cho tần suất âm. Cận chuẩn cần cập nhật không âm; turnstile tổng quát cần công cụ khác.
- Suy ra mẫu reservoir đều chỉ từ xác suất biên. Muốn chứng minh mẫu đều, cần kiểm tra xác suất của từng tập con kích thước k.
- Bỏ qua chi phí đọc lại. Thuật toán ít bộ nhớ nhưng nhiều pass có thể bị giới hạn bởi I/O.
- Dùng cận dưới mà không nêu vũ trụ khóa. Bộ nhớ phụ thuộc U, n, số pass và loại bảo đảm.

## 11. Câu hỏi tự kiểm tra

1. Trạng thái của một thuật toán streaming cần đủ thông tin để làm gì?
2. Insertion-only khác turnstile ở loại cập nhật nào?
3. Một thuật toán p-pass đọc bao nhiêu lần từng phần tử trong mô hình quét toàn dòng?
4. Vì sao cần phân biệt số bit và số word khi báo cáo bộ nhớ?
5. Một bộ tích lũy tính tổng chính xác cần bao nhiêu bit theo n và U?
6. Reservoir sampling duy trì tính đều của mẫu như thế nào?
7. Count-Min Sketch dùng bao nhiêu bộ đếm và đánh đổi chính xác bằng sai số ra sao?
8. Vì sao Count-Min Sketch chuẩn không tự động áp dụng cho cập nhật âm?
9. Cận dưới Set Disjointness chuyển thành cận dưới bộ nhớ streaming như thế nào?
10. Vì sao hai tiền tố cần cho kết quả khác nhau trên cùng hậu tố phải dẫn đến hai trạng thái khác nhau?
11. Nhiều lượt đọc có thể giảm bộ nhớ nhưng làm tăng chi phí nào?
12. Khi mô tả thuật toán streaming, cần báo cáo những đại lượng tài nguyên và độ chính xác nào?

Phân tích streaming cần xem trạng thái như một tài nguyên hữu hạn, đo bằng bit hoặc word, đồng thời ghi rõ số lượt đọc và thời gian cập nhật. Cận trên cho biết thuật toán có thể làm được gì với một trạng thái nhỏ; cận dưới cho biết thông tin nào bắt buộc phải giữ. Khi cho phép xấp xỉ, sai số và xác suất thất bại phải trở thành một phần của đặc tả.
