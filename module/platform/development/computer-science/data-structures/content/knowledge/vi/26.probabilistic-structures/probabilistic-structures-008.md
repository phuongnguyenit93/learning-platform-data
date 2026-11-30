# Count-Min Sketch cho ước lượng tần suất phần tử

Trong một luồng dữ liệu lớn, hệ thống có thể nhận hàng triệu sự kiện mỗi phút nhưng chỉ cần biết gần đúng những khóa nào xuất hiện thường xuyên và tần suất của chúng. Lưu một bộ đếm riêng cho mọi khóa bằng bảng băm có thể tiêu tốn bộ nhớ tăng theo số khóa khác nhau. **Count-Min Sketch (CMS)** là cấu trúc dữ liệu xác suất dùng một ma trận bộ đếm nhỏ và các hàm băm để ước lượng tần suất phần tử với bộ nhớ được giới hạn trước.

CMS phù hợp với dữ liệu dạng luồng như lượt xem trang, truy vấn tìm kiếm, yêu cầu API, sự kiện mạng hoặc số lần một sản phẩm được nhắc đến. Với cập nhật không âm, cấu trúc không đánh giá thấp tần suất thật; nó có thể đánh giá cao do nhiều khóa cùng va chạm vào một bộ đếm. Thiết kế tham số cho phép kiểm soát mức sai số cộng và xác suất bảo đảm.

Bài học thuộc module **COMPUTER_SCIENCE_DATA_STRUCTURES**. Module xây dựng nền tảng về mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị, đồng thời rèn cách đọc bất biến và đánh giá độ phức tạp thời gian, bộ nhớ để chọn cấu trúc phù hợp. CMS là một ví dụ về cách dùng mảng và hàm băm để xử lý dữ liệu lớn khi không thể lưu trạng thái chính xác cho mọi khóa.

## 1. Bài toán ước lượng tần suất

Giả sử hệ thống nhận một luồng sự kiện:

~~~text
search, view, search, click, search, view, ...
~~~

Với mỗi khóa x, tần suất thật f(x) là số lần khóa đó xuất hiện trong luồng. Một bảng băm có thể lưu cặp khóa và bộ đếm:

~~~text
frequency[x] = frequency[x] + 1
~~~

Tra cứu và cập nhật bảng băm thường nhanh, nhưng bộ nhớ phải lưu khóa và bộ đếm cho mọi khóa khác nhau. Nếu luồng chứa hàng trăm triệu địa chỉ IP, URL hoặc mã truy vấn, số khóa phân biệt có thể quá lớn.

CMS giải quyết bài toán bằng cách không lưu khóa. Mỗi sự kiện chỉ cập nhật một số bộ đếm được chọn bởi hàm băm. Khi cần hỏi tần suất của khóa x, CMS tính lại các vị trí tương ứng và kết hợp các bộ đếm ở đó để đưa ra ước lượng.

Đây là cấu trúc **ước lượng điểm** (point-frequency estimation): nó trả lời câu hỏi “khóa x đã xuất hiện khoảng bao nhiêu lần?”. CMS không tự lưu danh sách khóa đã gặp, do đó không thể tự liệt kê tất cả khóa hoặc tìm khóa có tần suất cao nhất nếu không có cơ chế theo dõi ứng viên bổ sung.

## 2. Cấu tạo của Count-Min Sketch

CMS chuẩn gồm:

1. Một ma trận bộ đếm có **d hàng** và **w cột**. Tất cả bộ đếm ban đầu bằng 0.
2. d hàm băm, mỗi hàm gắn với một hàng và ánh xạ khóa vào một cột trong khoảng từ 0 đến w - 1.
3. Một quy tắc cập nhật và truy vấn dùng cùng các hàm băm, kích thước ma trận và cấu hình.

Mỗi hàng có một hàm băm riêng. Với một khóa x, mỗi hàm chọn một bộ đếm trong hàng tương ứng. Các hàm băm cần phân bố khóa tương đối đều; phân tích bảo đảm thường giả định một họ hàm băm độc lập từng cặp (pairwise independent) hoặc một giả định tương đương phù hợp.

Ký hiệu:

- **w:** số cột, tức số bộ đếm trong mỗi hàng.
- **d:** số hàng, cũng là số hàm băm.
- **N:** tổng trọng số cập nhật không âm đã xử lý.
- **f(x):** tần suất thật của khóa x trong luồng.
- **estimate(x):** tần suất CMS ước lượng cho x.

Mỗi hàng là một bản tóm tắt khác nhau của luồng. Một va chạm trong một hàng có thể làm bộ đếm lớn hơn tần suất của khóa, nhưng nếu khóa không va chạm với nhiều dữ liệu ở một hàng khác thì hàng đó có thể cho ước lượng gần tần suất thật hơn.

## 3. Hai thao tác cốt lõi

### 3.1. Cập nhật tần suất

Khi luồng nhận một bản ghi gồm khóa x và trọng số tăng c, CMS cập nhật đúng một bộ đếm trong mỗi hàng:

1. Với từng hàng i, tính cột j = h_i(x).
2. Cộng c vào bộ đếm tại hàng i, cột j.
3. Lặp lại cho tất cả d hàng.

Với luồng đếm số lần xuất hiện, c thường bằng 1. Dùng trọng số cho phép một sự kiện đại diện cho nhiều lượt, miễn là trọng số không âm nếu muốn giữ bảo đảm một phía của CMS chuẩn.

~~~text
update(x, c):
    for i from 0 to d - 1:
        j = h_i(x)
        table[i][j] = table[i][j] + c
~~~

### 3.2. Ước lượng tần suất

Để truy vấn khóa x:

1. Tính một cột trong mỗi hàng bằng chính hàm băm đã dùng khi cập nhật.
2. Đọc d bộ đếm tại các vị trí đó.
3. Trả về giá trị nhỏ nhất trong d bộ đếm.

~~~text
estimate(x):
    result = +infinity
    for i from 0 to d - 1:
        j = h_i(x)
        result = min(result, table[i][j])
    return result
~~~

Tên Count-Min xuất phát từ thao tác này: đếm các bộ đếm được chọn rồi lấy giá trị nhỏ nhất. Nếu cập nhật chỉ tăng hoặc giữ nguyên bộ đếm, mỗi bộ đếm được truy vấn chứa ít nhất đóng góp của khóa x cùng các khóa va chạm với x. Vì vậy, từng bộ đếm được chọn không nhỏ hơn tần suất thật; lấy giá trị nhỏ nhất giảm ảnh hưởng của va chạm.

## 4. Ví dụ ma trận và một truy vấn

Xét ma trận có 3 hàng và 5 cột, chỉ số cột từ 0 đến 4. Giả sử các hàm băm cho ba khóa như sau:

| Khóa | Hàng 0 | Hàng 1 | Hàng 2 |
|---|---:|---:|---:|
| A | 1 | 3 | 0 |
| B | 1 | 2 | 4 |
| C | 3 | 3 | 2 |

Luồng có 3 lần xuất hiện của A, 5 lần của B và 2 lần của C. Sau khi cập nhật, ma trận là:

| Hàng / cột | 0 | 1 | 2 | 3 | 4 |
|---|---:|---:|---:|---:|---:|
| Hàng 0 | 0 | 8 | 0 | 2 | 0 |
| Hàng 1 | 0 | 0 | 5 | 5 | 0 |
| Hàng 2 | 3 | 0 | 2 | 0 | 5 |

Khóa A được truy vấn tại các bộ đếm 8, 5 và 3. CMS trả về:

~~~text
estimate(A) = min(8, 5, 3) = 3
~~~

Tần suất thật của A là 3, nên ví dụ này cho kết quả chính xác. Hai hàng đầu có va chạm với B hoặc C, còn hàng cuối không có khóa khác cùng vị trí với A.

Nếu truy vấn khóa X chưa từng xuất hiện nhưng các hàm băm của X lần lượt cho cột 1, 2 và 4, CMS đọc được các bộ đếm 8, 5 và 5:

~~~text
estimate(X) = min(8, 5, 5) = 5
~~~

Tần suất thật của X là 0, nhưng CMS ước lượng thành 5 vì X va chạm với các khóa đã cập nhật. Đây là một ví dụ về ước lượng cao do va chạm. CMS không thể xác nhận một khóa đã xuất hiện chỉ từ kết quả ước lượng dương.

## 5. Bảo đảm sai số

Với cập nhật không âm, CMS có hai tính chất quan trọng:

- **Không đánh giá thấp:** estimate(x) luôn lớn hơn hoặc bằng f(x).
- **Giới hạn sai số cộng với xác suất cao:** với tham số được chọn phù hợp, phần vượt quá tần suất thật được giới hạn bởi một phần của tổng trọng số luồng.

Cho hai tham số:

- **ε (epsilon):** mức sai số tương đối theo tổng trọng số.
- **δ (delta):** xác suất thất bại tối đa của bảo đảm.

Một lựa chọn tham số phổ biến là:

~~~text
w = ceil(e / ε)
d = ceil(ln(1 / δ))
~~~

Với họ hàm băm phù hợp và cập nhật không âm, với xác suất ít nhất **1 - δ**, truy vấn cho một khóa x thỏa:

~~~text
f(x) <= estimate(x) <= f(x) + εN
~~~

Trong đó N là tổng trọng số của toàn bộ luồng. Đây là giới hạn sai số cộng (additive error). Ví dụ, nếu N = 1.000.000 và ε = 0,01 thì phần vượt quá tần suất thật được giới hạn ở khoảng 10.000 trong sự kiện bảo đảm nêu trên.

Xác suất 1 - δ áp dụng cho bảo đảm của truy vấn theo mô hình phân tích và họ hàm băm đã chọn. Khi cần bảo đảm đồng thời cho một tập lớn truy vấn, cần xem xét cách chọn tham số và phân bổ xác suất thất bại cho toàn bộ tập truy vấn; không nên diễn giải bảo đảm một truy vấn thành cam kết tuyệt đối cho mọi khóa và mọi luồng.

### 5.1. Ý nghĩa của ε và δ

- Giảm ε làm sai số cho phép nhỏ hơn, vì vậy cần tăng w và dùng nhiều bộ nhớ hơn.
- Giảm δ làm xác suất bảo đảm thất bại nhỏ hơn, vì vậy cần tăng d.
- Tăng N làm giới hạn sai số cộng εN lớn hơn. Vì vậy, cùng một cấu hình có thể cho sai số tuyệt đối lớn hơn khi luồng kéo dài.

ε không phải tỷ lệ phần trăm sai số của riêng từng khóa. Nó nhân với tổng trọng số N. Với khóa hiếm, sai số cộng εN có thể lớn hơn nhiều lần tần suất thật của khóa. Đây là lý do CMS có thể hữu ích để theo dõi lưu lượng lớn hoặc tìm các khóa rất phổ biến, nhưng không phù hợp nếu cần số đếm chính xác cho mọi khóa hiếm.

## 6. Chọn kích thước và tính bộ nhớ

Số cột và số hàng được xác định từ ngân sách sai số:

- w tỷ lệ nghịch với ε.
- d tăng theo logarit của 1/δ.
- Tổng số bộ đếm là w × d.

Do đó, số bộ đếm cần thiết có bậc:

~~~text
O((1 / ε) × ln(1 / δ))
~~~

Nếu mỗi bộ đếm dùng B bit, bộ nhớ cho ma trận xấp xỉ:

~~~text
memory_bits = w × d × B
~~~

Chọn độ rộng bộ đếm theo tổng trọng số lớn nhất dự kiến. Nếu bộ đếm có thể tràn số nguyên, kết quả cập nhật có thể sai và bảo đảm toán học không còn áp dụng. Với bộ đếm không dấu có B bit, giá trị lớn nhất là 2^B - 1; hệ thống phải chọn B đủ lớn, dùng bộ đếm mở rộng hoặc có quy tắc xử lý bão hòa rõ ràng.

### 6.1. Ví dụ cấu hình

Giả sử hệ thống muốn:

- ε = 0,01.
- δ = 0,001.
- Mỗi bộ đếm dùng số nguyên 64 bit.

Ta có:

~~~text
w = ceil(e / 0.01) = 272
d = ceil(ln(1000)) = 7
number_of_counters = 272 × 7 = 1,904
~~~

Ma trận cần 1.904 bộ đếm. Với 8 byte mỗi bộ đếm, phần dữ liệu bộ đếm chiếm 15.232 byte, xấp xỉ 14,9 KiB, chưa tính phần lưu hàm băm và cấu trúc quản lý. Dung lượng này không phụ thuộc trực tiếp vào số khóa khác nhau trong luồng; nó được quyết định trước bởi ε, δ và độ rộng bộ đếm.

## 7. Độ phức tạp thời gian và bộ nhớ

Với ma trận d hàng và w cột:

| Thao tác | Độ phức tạp | Giải thích |
|---|---:|---|
| Khởi tạo | O(wd) | Đặt toàn bộ bộ đếm về 0 |
| Cập nhật một khóa | O(d) | Tính d hàm băm và tăng d bộ đếm |
| Truy vấn tần suất | O(d) | Đọc d bộ đếm và lấy giá trị nhỏ nhất |
| Bộ nhớ | O(wd) bộ đếm | Kích thước ma trận cố định theo cấu hình |

Các mức trên xem việc tính một hàm băm và truy cập một bộ đếm là thao tác hằng số. Thời gian thực tế còn phụ thuộc chi phí chuẩn hóa khóa, hàm băm, truy cập bộ nhớ và đồng bộ khi nhiều luồng cập nhật cùng lúc.

Vì CMS không lưu khóa, bộ nhớ không tăng theo số khóa phân biệt. Đổi lại, nó không thể trả lời câu hỏi “những khóa nào có tần suất này?” nếu không có cấu trúc phụ lưu các ứng viên.

## 8. Ứng dụng: theo dõi tần suất và heavy hitters

### 8.1. Phân tích sự kiện trực tuyến

Một dịch vụ có thể cập nhật CMS cho mỗi lượt xem trang, yêu cầu API hoặc truy vấn tìm kiếm. Hệ thống định kỳ hỏi tần suất của những khóa quan tâm mà không cần lưu bộ đếm chính xác cho toàn bộ không gian khóa.

Ví dụ, bộ giám sát API có thể ước lượng số yêu cầu theo từng API key. Nếu một số khóa có tần suất ước lượng cao, hệ thống có thể đưa chúng vào danh sách cần kiểm tra giới hạn tốc độ hoặc điều tra bất thường. Các hành động ảnh hưởng đến quyền truy cập hoặc thanh toán nên dùng dữ liệu chính xác hay xác minh bổ sung theo yêu cầu nghiệp vụ.

### 8.2. Tìm phần tử xuất hiện nhiều

Phần tử có tần suất lớn được gọi là heavy hitter. CMS có thể ước lượng tần suất của một khóa ứng viên và giúp xếp hạng các khóa đã biết. Tuy nhiên, bản thân ma trận CMS không giữ khóa nào đã tạo ra các bộ đếm. Để tìm heavy hitters trong toàn luồng, thường cần kết hợp CMS với một cấu trúc theo dõi ứng viên, chẳng hạn Space-Saving, bảng băm giới hạn kích thước hoặc thuật toán tìm ứng viên phù hợp.

Quy trình kết hợp thường gồm:

1. Cập nhật CMS cho mọi sự kiện để có ước lượng tần suất.
2. Cập nhật cấu trúc ứng viên để giữ một tập khóa có khả năng phổ biến.
3. Dùng CMS ước lượng lại các ứng viên và xếp hạng.
4. Nếu cần kết quả chính xác, xác minh các khóa đứng đầu bằng dữ liệu gốc hoặc một lượt xử lý bổ sung.

CMS đảm nhiệm việc ước lượng tần suất; cấu trúc ứng viên đảm nhiệm việc ghi nhớ khóa cần xem xét. Hai nhiệm vụ này không nên bị nhầm lẫn.

### 8.3. Hợp nhất các bản tóm tắt

Hai CMS có thể được hợp nhất bằng cách cộng từng ô tương ứng nếu chúng có cùng số hàng, số cột, cùng các hàm băm, cùng seed và cùng quy ước khóa. Nếu một bản tóm tắt xử lý nửa đầu luồng và bản còn lại xử lý nửa sau, ma trận tổng là bản tóm tắt cho toàn bộ luồng.

~~~text
merge(A, B):
    require same dimensions and hash configuration
    for each row i:
        for each column j:
            A[i][j] = A[i][j] + B[i][j]
    return A
~~~

Không thể cộng trực tiếp hai ma trận dùng hàm băm hoặc cấu hình khác nhau vì cùng một ô có thể đại diện cho các nhóm khóa khác nhau. Cũng cần kiểm tra tràn bộ đếm sau khi hợp nhất.

## 9. Cập nhật âm, biến thể và giới hạn

### 9.1. Vì sao cập nhật âm làm thay đổi bảo đảm?

CMS chuẩn được phân tích cho luồng cập nhật không âm. Khi cập nhật chỉ tăng bộ đếm, mỗi ô được chọn luôn chứa đóng góp của khóa đang truy vấn cộng với nhiễu không âm từ các khóa va chạm. Vì thế, ước lượng lấy min không nhỏ hơn tần suất thật.

Nếu giảm bộ đếm, một cập nhật âm của khóa khác có thể làm giảm ô đang được khóa x sử dụng. Khi đó, bộ đếm được truy vấn có thể nhỏ hơn tần suất hiện tại của x và tính chất không đánh giá thấp không còn được bảo đảm. Dữ liệu có cập nhật tăng và giảm cần một mô hình hoặc cấu trúc phù hợp với signed updates; không nên áp dụng nguyên kết luận của CMS chuẩn cho trường hợp này. Count Sketch là một lựa chọn thường được xem xét cho các luồng có cập nhật âm.

### 9.2. Conservative update

Một biến thể có tên conservative update chỉ tăng các bộ đếm được chọn nếu chúng đang bằng giá trị nhỏ nhất trong số các bộ đếm mà khóa ánh xạ tới. Ý tưởng là hạn chế việc tăng quá mức những ô vốn đã lớn do va chạm, qua đó có thể cải thiện sai số thực nghiệm trong một số phân bố dữ liệu.

Biến thể này có quy tắc cập nhật khác CMS chuẩn và cần được phân tích, cài đặt cũng như đánh giá riêng. Không nên thay thao tác cập nhật chuẩn bằng conservative update rồi mặc nhiên dùng mọi bảo đảm hoặc giả định của một triển khai khác.

### 9.3. Va chạm và phân bố hàm băm

Nếu hàm băm phân bố kém hoặc dữ liệu có thể chủ động tạo va chạm, một số bộ đếm có thể tăng nhanh và làm ước lượng cao. Cần chọn hàm băm phù hợp, dùng seed hoặc họ hàm băm được kiểm soát, và giám sát tải cũng như sai số quan sát. Tăng w giảm va chạm trung bình; tăng d tăng số hàng độc lập để phép lấy min có nhiều cơ hội tránh nhiễu.

### 9.4. Không thay thế kho dữ liệu chính xác

CMS không lưu khóa, không liệt kê được toàn bộ phần tử, không trả về bản ghi gốc và không đảm bảo giá trị chính xác cho từng khóa. Nếu nghiệp vụ cần kiểm toán số đếm, đối soát giao dịch hoặc tính phí chính xác, hãy dùng nguồn dữ liệu chính xác. CMS phù hợp cho đo lường, giám sát, xếp hạng sơ bộ và quyết định có thể chịu được sai số đã định lượng.

## 10. So sánh với các cấu trúc liên quan

| Cấu trúc | Câu hỏi chính | Kết quả và đánh đổi |
|---|---|---|
| Bảng băm / Hash map | Khóa có tồn tại và bộ đếm chính xác là bao nhiêu? | Lưu khóa và giá trị; bộ nhớ tăng theo số khóa |
| Bloom filter | Khóa chắc chắn vắng mặt hay có thể tồn tại? | Kiểm tra thành viên nhỏ gọn; có dương tính giả, không ước lượng tần suất |
| Count-Min Sketch | Khóa xuất hiện khoảng bao nhiêu lần? | Ước lượng tần suất; với cập nhật không âm, sai số chỉ theo hướng cao |
| Count Sketch | Tần suất trong luồng có cập nhật tăng và giảm là bao nhiêu? | Dùng dấu ngẫu nhiên để xử lý nhiễu có dấu; có bảo đảm và tham số khác |
| Space-Saving | Những khóa nào có khả năng là heavy hitters? | Theo dõi ứng viên trong bộ nhớ giới hạn; không thay thế bộ đếm chính xác cho mọi khóa |

Chọn cấu trúc theo câu hỏi cần trả lời. Bloom filter dùng để sàng lọc sự tồn tại; CMS dùng để ước lượng tần suất; bảng băm dùng khi cần lưu khóa và kết quả chính xác; thuật toán heavy hitters dùng khi cần tìm các khóa nổi bật trong luồng.

## 11. Bất biến và lưu ý khi triển khai

### Cùng một cấu hình băm

Mọi cập nhật và truy vấn phải dùng cùng số hàng, số cột, hàm băm, seed và cách chuẩn hóa khóa. Nếu một nút cập nhật dùng cấu hình khác với nút truy vấn, hệ thống có thể đọc nhầm bộ đếm và phá vỡ bảo đảm.

### Bộ đếm không âm và không tràn

Với CMS chuẩn, bộ đếm khởi đầu từ 0 và chỉ tăng bằng trọng số không âm. Bộ đếm phải đủ rộng để lưu tổng trọng số có thể dồn vào một ô. Tràn số nguyên có thể biến một giá trị lớn thành số nhỏ, làm sai kết quả và tạo ra ước lượng thấp giả tạo.

### Cập nhật đồng thời

Nhiều luồng có thể cập nhật cùng một ô. Phép cộng cần an toàn trước tranh chấp dữ liệu, bằng thao tác nguyên tử, khóa hoặc cách phân vùng phù hợp. Nếu cập nhật bị mất do ghi đè đồng thời, ma trận không còn phản ánh đầy đủ luồng và bảo đảm sai số không còn áp dụng.

### Chuẩn hóa khóa

Quy tắc chuẩn hóa phải giống nhau ở bước cập nhật và truy vấn. Ví dụ, nếu hệ thống coi chữ hoa và chữ thường là cùng một khóa, cần chuyển về cùng dạng trước khi băm. Tương tự, URL, Unicode và khoảng trắng cần có quy ước nhất quán.

### Kiểm tra sai số thực tế

Nếu có thể lấy một mẫu hoặc một cửa sổ dữ liệu để đếm chính xác, hãy so sánh ước lượng CMS với tần suất thật. Theo dõi sai số tuyệt đối, sai số theo tổng trọng số, mức sử dụng bộ nhớ và thời gian cập nhật giúp xác nhận cấu hình còn phù hợp khi phân bố luồng thay đổi.

## 12. Ghi nhớ

Count-Min Sketch dùng ma trận d × w bộ đếm và d hàm băm để tóm tắt luồng dữ liệu. Mỗi cập nhật tăng một ô trong mỗi hàng; mỗi truy vấn lấy giá trị nhỏ nhất trong các ô được chọn. Với cập nhật không âm, ước lượng không thấp hơn tần suất thật và có giới hạn sai số cộng εN với xác suất ít nhất 1 - δ khi chọn w và d theo công thức thiết kế.

CMS có thời gian cập nhật và truy vấn O(d), bộ nhớ O(wd), không phụ thuộc trực tiếp số khóa phân biệt. Hãy dùng nó khi cần ước lượng tần suất trong luồng lớn và có thể chấp nhận sai số định lượng; kết hợp cấu trúc ứng viên nếu cần tìm heavy hitters, và giữ nguồn chính xác cho các quyết định đòi hỏi số đếm tuyệt đối.
