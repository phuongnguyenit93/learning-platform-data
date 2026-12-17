# Khai thác cấu trúc đặc biệt, miền giá trị và tính đối xứng

Một bài toán có thể rất khó ở dạng tổng quát nhưng trở nên đơn giản khi dữ liệu có thêm cấu trúc. Đồ thị là cây, các giá trị chỉ nằm trong một khoảng nhỏ, thứ tự đã được sắp xếp hoặc nhiều cách chọn thực chất tương đương nhau: mỗi thông tin như vậy đều có thể giúp giảm lượng công việc cần làm.

Điều cần học không phải là thấy một từ khóa rồi chọn ngay thuật toán. Bạn cần xác định chính xác thông tin đặc biệt, chỉ ra nó cho phép loại bỏ hoặc gộp những trường hợp nào, và kiểm tra rằng phép đơn giản hóa vẫn giữ nguyên yêu cầu của bài. Bài học này trình bày ba hướng phân tích: **khai thác cấu trúc**, **khai thác miền giá trị** và **khai thác đối xứng**.

## 1. Ba câu hỏi để tìm cơ hội giảm bài toán

Khi đã hiểu đầu vào và đầu ra, hãy thử hỏi:

1. **Quan hệ giữa các đối tượng có gì đặc biệt?** Dãy có thứ tự, đồ thị không có chu trình, các đoạn lồng nhau hay dữ liệu rất thưa?
2. **Các giá trị có thể nhận bao nhiêu khả năng?** Miền số nhỏ, chỉ vài giá trị phân biệt, số lượng bit ít hay tất cả cùng có một ước chung?
3. **Có những cách biểu diễn nào tương đương đối với yêu cầu?** Đổi thứ tự hai phần tử, đổi tên nhóm, phản chiếu hoặc xoay có làm thay đổi tính hợp lệ và kết quả không?

Mỗi phát hiện nên đi kèm một lập luận:

```text
Tính chất được cho → hệ quả có thể chứng minh → phép giảm công việc → thuật toán
```

Ví dụ, dãy đã sắp xếp không giảm làm cho các giá trị nằm trong một khoảng cũng xuất hiện liên tiếp theo vị trí. Hệ quả này có thể giúp tìm biên bằng tìm kiếm nhị phân hoặc dịch hai con trỏ. Nhưng dãy có thứ tự không tự bảo đảm mọi điều kiện kiểm tra đều đơn điệu.

## 2. Cấu trúc đặc biệt làm thay đổi cách duyệt và trạng thái

### 2.1. Dãy đã sắp xếp

Thứ tự là một dạng thông tin có giá trị. Trên dãy không giảm:

- Các lần xuất hiện của cùng một giá trị nằm liên tiếp.
- Tập phần tử nhỏ hơn một ngưỡng tạo thành một đoạn đầu dãy.
- Với hai chỉ số cố định theo một phía, tổng hoặc hiệu có thể biến đổi đơn điệu khi dịch chỉ số còn lại theo điều kiện phù hợp.

Những tính chất này có thể thay thế việc thử mọi cặp bằng tìm kiếm biên hoặc hai con trỏ.

Nếu dãy chưa được sắp xếp, phải hỏi liệu có được phép sắp xếp không. Sắp xếp giữ lại các giá trị và số lần xuất hiện, nhưng thay đổi quan hệ kề nhau và thứ tự ban đầu. Nó có thể phù hợp với bài đếm cặp theo giá trị, nhưng làm sai một bài hỏi đoạn con liên tiếp nếu bạn dùng dãy đã sắp xếp thay cho dãy gốc.

Nếu cần in chỉ số ban đầu, có thể lưu cặp `(giá trị, chỉ số gốc)` trước khi sắp xếp. Điều này giữ thông tin truy vết, nhưng không tự làm cho mọi bài phụ thuộc thứ tự trở thành bài được phép sắp xếp.

### 2.2. Cây thay cho đồ thị tổng quát

Trên cây vô hướng, giữa hai đỉnh có đúng một đường đi đơn. Khi chọn một gốc để phân tích, mỗi đỉnh khác gốc có một cha và có thể được xử lý cùng các cây con.

Cấu trúc này thường giúp:

- Tính kết quả từ các cây con bằng quy hoạch động.
- Duyệt mọi đỉnh và cạnh trong thời gian tuyến tính.
- Chia bài toán theo việc có hoặc không chọn một đỉnh, một cạnh hay một trạng thái tại đỉnh.

Điều kiện nối các cây con vẫn phải được mô hình hóa. Hai cây con không phải lúc nào cũng độc lập hoàn toàn: chúng có thể cùng phụ thuộc lựa chọn ở cha hoặc cùng dùng một ngân sách.

Nếu đề cho cây không có gốc, bạn có thể chọn gốc để tổ chức thuật toán, nhưng đáp án của bài vẫn phải được giải thích theo yêu cầu gốc. Với câu hỏi về độ sâu từ một đỉnh chỉ định, thay gốc có thể làm thay đổi đại lượng cần tính. “Chọn gốc tùy ý” cần phù hợp với bài, không phải đặc quyền cho mọi phép tính trên cây.

### 2.3. Đồ thị có hướng không chu trình

Trong đồ thị có hướng không chu trình, tồn tại thứ tự topo sao cho mọi cạnh hướng từ trước ra sau. Nếu trạng thái ở một đỉnh phụ thuộc trạng thái ở các đỉnh trước nó theo cạnh, thứ tự này giúp tránh phụ thuộc vòng.

Chẳng hạn, đếm số đường đi từ một nguồn trong đồ thị có hướng không chu trình có thể được tổ chức bằng cách truyền số cách theo thứ tự topo. Nếu đồ thị có chu trình, cùng công thức cập nhật một lượt không còn được bảo đảm đúng; bài toán còn có thể cần định nghĩa rõ có cho phép đi lặp đỉnh hay không.

Điểm khai thác là **không có phụ thuộc vòng**, chứ không chỉ là việc đồ thị có hướng.

### 2.4. Dữ liệu thưa

Một bảng quan hệ có `n` đối tượng có thể có đến `n²` vị trí, nhưng nếu chỉ một số ít quan hệ tồn tại, lưu toàn bộ bảng sẽ lãng phí.

Với đồ thị có `n` đỉnh và `m` cạnh, danh sách kề thường dùng bộ nhớ `O(n + m)`, trong khi ma trận kề dùng `O(n²)`. Tuy nhiên, hai cách biểu diễn có chi phí khác nhau cho truy vấn “có cạnh giữa hai đỉnh này không”. Phải chọn theo thao tác cần thực hiện, không chỉ theo dung lượng.

Tương tự, nếu các sự kiện chỉ xảy ra ở một số thời điểm, có thể xử lý các thời điểm sự kiện thay vì lặp qua mọi đơn vị thời gian. Điều này chỉ đúng khi có thể tính được điều xảy ra giữa hai sự kiện mà không mô phỏng từng bước.

## 3. Miền giá trị có thể quan trọng hơn số phần tử

Ký hiệu `n` là số phần tử và `U` là số giá trị có thể nhận. Hai đại lượng này có vai trò khác nhau.

Nếu `n` rất lớn nhưng mỗi giá trị chỉ thuộc một tập nhỏ, có thể đếm tần suất thay vì xử lý từng đối tượng trong các bước tiếp theo. Nếu `n` nhỏ nhưng giá trị trải đến `10^18`, một mảng đánh chỉ số trực tiếp theo giá trị thường không phù hợp.

| Dữ kiện | Hướng khai thác có thể xem xét |
| --- | --- |
| Giá trị nguyên trong `[0, U]` với `U` nhỏ | Mảng tần suất, tổng tiền tố theo giá trị |
| Giá trị lớn nhưng ít giá trị phân biệt | Bảng ánh xạ hoặc nén tọa độ |
| Chỉ có `k` thuộc tính nhị phân với `k` nhỏ | Biểu diễn trạng thái bằng mặt nạ bit |
| Mọi giá trị là bội của một số `g` | Xem xét chia đơn vị để giảm miền trạng thái |
| Chỉ quan tâm số dư theo `k` | Nhóm giá trị hoặc tổng theo lớp đồng dư |

Đây là những hướng phân tích, chưa phải kết luận cuối cùng. Cần kiểm tra phép gộp có giữ lại thông tin mà đầu ra cần hay không.

## 4. Dùng tần suất thay cho từng phần tử

### 4.1. Khi nào có thể gộp?

Nếu bài chỉ quan tâm giá trị và số lần xuất hiện, các phần tử có cùng giá trị có thể được mô tả bằng một số đếm. Nhưng nếu bài quan tâm vị trí, quan hệ kề nhau hoặc danh tính, chỉ lưu tần suất có thể làm mất dữ liệu.

Ví dụ:

- Đếm số phần tử bằng `x`: tần suất là đủ.
- Đếm số cặp chỉ số có cùng giá trị: tần suất theo giá trị là đủ.
- Tìm đoạn liên tiếp dài nhất có tính chất nào đó: tần suất toàn dãy thường không đủ vì thiếu thứ tự.

Hai dãy `[1, 2, 1]` và `[1, 1, 2]` có cùng tần suất nhưng cấu trúc đoạn liên tiếp khác nhau.

### 4.2. Đếm cặp có cùng giá trị

Nếu giá trị `v` xuất hiện `f[v]` lần, số cặp chỉ số không thứ tự phân biệt cùng mang giá trị đó là:

```text
f[v] × (f[v] − 1) / 2
```

Tổng số cặp là tổng biểu thức trên mọi giá trị.

Ví dụ, dãy `[2, 2, 2, 5, 5]` có:

```text
Giá trị 2: 3 × 2 / 2 = 3 cặp
Giá trị 5: 2 × 1 / 2 = 1 cặp
Tổng: 4 cặp
```

Công thức đếm **cặp chỉ số**, dù các giá trị bằng nhau. Nếu bài hỏi số cặp giá trị phân biệt thỏa một điều kiện, đó lại là đối tượng khác và không thể dùng công thức theo cùng ý nghĩa.

### 4.3. Chi phí của mảng tần suất

Nếu miền giá trị là `[0, 1000000]`, mảng gồm `1000001` bộ đếm 4 byte cần khoảng 4 triệu byte cho riêng vùng lưu bộ đếm, chưa kể chi phí khác. Nếu miền là `[0, 10^9]`, số bộ đếm lên đến hơn một tỉ; cùng cách lưu cần khoảng 4 tỉ byte.

Bởi vậy, không chỉ thấy “giá trị là số nguyên” rồi cấp phát mảng theo giá trị. Phải tính cả số ô lẫn kích thước mỗi ô. Nếu số đếm hoặc tổng tích lũy có thể lớn, chính bộ đếm cũng có thể cần kiểu rộng hơn.

Trong bài nhiều test, việc xóa một mảng miền lớn sau mỗi test cũng có chi phí. Có thể cân nhắc chỉ đặt lại những vị trí đã dùng hoặc chọn cách lưu khác, nhưng phải thiết kế sao cho không giữ nhầm dữ liệu giữa các test.

## 5. Nén tọa độ: giữ thứ tự, không giữ mọi đại lượng

Nén tọa độ ánh xạ các giá trị phân biệt sang chỉ số liên tiếp theo thứ tự.

Ví dụ:

```text
Giá trị gốc:        100, 1000, 1000000000
Chỉ số đã nén:        0,    1,          2
```

Ánh xạ này giữ:

- Quan hệ bằng nhau.
- Quan hệ nhỏ hơn, lớn hơn.
- Thứ tự của các giá trị đã xuất hiện trong tập được nén.

Nó **không** giữ khoảng cách hoặc phép toán số học nói chung:

```text
1000 − 100 = 900
1 − 0 = 1
```

Do đó, có thể dùng chỉ số nén để truy cập một cấu trúc dữ liệu theo thứ tự, nhưng không được lấy hiệu chỉ số nén thay cho độ dài thực tế. Với bài hình học hoặc độ dài hợp các đoạn, thường phải lưu cả các tọa độ gốc và độ dài khoảng giữa chúng.

Tương tự, điều kiện `a + b = X` không được giữ bằng cách thay cả ba giá trị bằng hạng của chúng. Điều kiện chia hết cũng không tự được bảo toàn.

Một quy trình nén điển hình là sao chép các giá trị cần có, sắp xếp, bỏ trùng rồi tìm hạng của từng giá trị. Chi phí thường là `O(n log n)` và số hạng không vượt số giá trị phân biệt. Với dữ liệu xuất hiện trực tuyến hoặc có thêm các giá trị truy vấn, cần tính rõ tập nào được biết trước; không mặc định mọi giá trị tương lai đều đã có trong bản nén.

## 6. Giảm miền bằng đơn vị, số dư và bit

### 6.1. Chia theo ước chung

Giả sử bài chọn một tập con các số nguyên không âm để có tổng đúng bằng `T`, và mọi số đều chia hết cho `g > 0`.

- Nếu `T` không chia hết cho `g`, không có tập con nào đạt tổng đó.
- Nếu `T` chia hết cho `g`, có thể chia mọi số và `T` cho `g` để tạo bài toán tương đương về việc chọn các phần tử.

Ví dụ, với các giá trị `[20, 30, 50]` và mục tiêu `70`, chia cho `10` được `[2, 3, 5]`, mục tiêu `7`. Một quy hoạch động theo tổng có thể dùng miền trạng thái nhỏ hơn.

Lập luận này dựa vào việc phép chia giữ quan hệ tổng trong bài. Nếu còn điều kiện khác gắn với giá trị gốc, phải xem điều kiện ấy được chuyển đổi thế nào. Đừng chia và làm tròn khi mục tiêu không chia hết rồi coi là tương đương.

### 6.2. Nhóm theo số dư

Nếu yêu cầu chỉ quan tâm chia hết cho `k`, các tổng có thể được xét thông qua số dư modulo `k`.

Ví dụ, gọi `P[i]` là tổng `i` phần tử đầu, trong đó `P[0] = 0`. Đoạn từ sau vị trí tiền tố `i` đến hết tiền tố `j` có tổng chia hết cho `k > 0` khi và chỉ khi:

```text
P[j] mod k = P[i] mod k
```

Vì vậy, có thể đếm các cặp tiền tố cùng số dư thay vì thử mọi đoạn. Nếu ngôn ngữ có cách trả phần dư âm, cần chuẩn hóa về cùng một tập đại diện trước khi dùng làm chỉ số hoặc khóa.

Điểm giảm bài toán là từ nhiều giá trị tổng sang `k` lớp đồng dư. Nhưng nếu bài cần in tổng thực tế hoặc so sánh tổng lớn nhất, chỉ giữ số dư thường không đủ.

### 6.3. Mặt nạ bit khi số thuộc tính nhỏ

Nếu có `k` đối tượng hoặc thuộc tính có thể chọn hay không chọn, mỗi trạng thái có thể được biểu diễn bằng `k` bit. Số trạng thái là `2^k`.

Điều quan trọng là **`k` nhỏ**, không phải các giá trị đầu vào nhỏ theo một nghĩa mơ hồ. `2^20` khoảng một triệu trạng thái, trong khi `2^60` đã vượt xa khả năng liệt kê thông thường. Ngoài số trạng thái, phải nhân với số bước chuyển và dung lượng mỗi trạng thái.

Mặt nạ bit giữ thông tin chọn từng đối tượng theo bit. Nếu các đối tượng có danh tính riêng, không được tự gộp chúng chỉ vì có cùng một giá trị.

## 7. Đối xứng: khi nhiều trường hợp có cùng vai trò

Đối xứng trong phân tích thuật toán là một phép biến đổi giữ lại những thông tin mà bài quan tâm. Đổi chỗ hai phần tử, đổi tên các nhóm, xoay một vòng tròn hoặc phản chiếu một hình có thể là đối xứng, nhưng phải kiểm tra theo yêu cầu cụ thể.

Có ba cách sử dụng thường gặp:

1. **Tránh xét lặp:** chỉ duyệt một đại diện của mỗi cặp trường hợp tương đương.
2. **Gộp trạng thái:** dùng một dạng chuẩn để nhận biết các biểu diễn tương đương.
3. **Đếm lớp tương đương:** đếm mỗi đối tượng theo đúng định nghĩa “khác nhau” của đề.

Điểm dễ nhầm là bài toán có thể cố tình phân biệt những trường hợp bạn thấy giống nhau. Nếu các ghế được đánh số, xoay cách xếp người sang ghế khác thường tạo ra một cách xếp khác. Nếu đề xem các cách xếp quanh vòng tròn giống nhau khi xoay, cách đếm lại thay đổi.

## 8. Đối xứng của cặp và trường hợp cố định

### 8.1. Cặp có thứ tự và không thứ tự

Với hai chỉ số khác nhau `i`, `j`, phép đổi chỗ tạo cặp `(j, i)`.

Nếu điều kiện có tính đối xứng, ví dụ `a[i] + a[j] = X` hoặc `|a[i] - a[j]| ≤ D`, và đề chỉ cần cặp không thứ tự, có thể chỉ duyệt `i < j`. Khi đó mỗi cặp được xét đúng một lần.

Nếu bài hỏi quan hệ có hướng hoặc điều kiện `a[i] < a[j]` theo vai trò của hai vị trí, phải xem phép đổi chỗ có giữ điều kiện và ý nghĩa đầu ra không. Không thể mặc định mọi bài hai chỉ số đều chia đôi được.

### 8.2. Vì sao không phải lúc nào cũng chia cho 2?

Nếu cho phép `i = j`, các cặp trên đường chéo `(i, i)` không tạo thành nhóm hai phần tử khác nhau dưới phép đổi chỗ. Vì vậy, lấy toàn bộ số cặp có thứ tự rồi chia `2` có thể sai.

Ví dụ, có ba đối tượng và cho phép chọn cặp không thứ tự có lặp. Có ba cặp dạng `(i, i)` và ba cặp với hai chỉ số khác nhau, tổng là `6`. Trong khi số cặp có thứ tự có lặp là `9`, không thể lấy `9 / 2` để ra kết quả.

Cách phân tích an toàn là tách trường hợp cố định dưới phép đổi chỗ ra trước, hoặc xây dựng trực tiếp quy tắc duyệt đại diện như `i ≤ j`.

### 8.3. Phần tử bằng nhau vẫn có thể có danh tính khác nhau

Trong dãy `[5, 5]`, có hai chỉ số khác nhau. Nếu chọn đúng một chỉ số, có hai cách chọn chỉ số. Nếu chỉ hỏi có bao nhiêu giá trị khác nhau có thể nhận, chỉ có một giá trị là `5`.

Sự khác biệt này quyết định cách gộp theo tần suất và cách đếm sau gộp. Đừng xóa các phần tử trùng mà không xem đầu ra có phân biệt vị trí hay không.

## 9. Dạng chuẩn và giới hạn của phép chia theo đối xứng

### 9.1. Chọn một đại diện

Nếu một trạng thái gồm hai nhóm không có tên riêng và hoán đổi hai nhóm không thay đổi bài toán, có thể chọn một quy ước để biểu diễn, chẳng hạn nhóm chứa phần tử nhỏ nhất luôn là nhóm thứ nhất. Quy ước cần bảo đảm mỗi trường hợp tương đương có đúng một đại diện, kể cả các trường hợp biên mà bài cho phép.

Một ví dụ khác là cạnh vô hướng: lưu cặp đầu mút dưới dạng `(min(u, v), max(u, v))` để hai cách ghi cùng một cạnh có chung khóa. Nhưng nếu đồ thị cho phép nhiều cạnh song song và bài cần giữ số lượng cạnh, chuẩn hóa đầu mút không có nghĩa được bỏ các bản sao.

### 9.2. Xoay và phản chiếu không tự được phép

Một chuỗi có thể có các bản xoay mang cùng nội dung theo quan điểm hình ảnh, nhưng đề về chuỗi tuyến tính vẫn phân biệt chúng. Một lưới có chướng ngại có thể đối xứng về kích thước nhưng không đối xứng về vị trí chướng ngại. Đổi hàng và cột cũng có thể làm thay đổi yêu cầu nếu vai trò hai chiều khác nhau.

Trước khi dùng đối xứng, kiểm tra cả bốn phần:

- Dữ liệu và các đối tượng có được ánh xạ sang dữ liệu hợp lệ không?
- Các điều kiện có được giữ nguyên không?
- Hàm mục tiêu hoặc giá trị cần tính có được giữ không?
- Đề có coi hai kết quả sau biến đổi là một hay là hai kết quả khác nhau?

### 9.3. Vì sao xoay không luôn cho các nhóm có cùng kích thước?

Xét các chuỗi nhị phân dài `4`, xem hai chuỗi là tương đương nếu một chuỗi là bản xoay vòng của chuỗi kia. Có `16` chuỗi tuyến tính, nhưng không thể chỉ lấy `16 / 4`.

Lý do là số bản xoay phân biệt không bằng nhau: `0000` chỉ có một bản, `0101` có hai bản và `0001` có bốn bản. Các lớp tương đương không cùng kích thước.

Có thể kiểm tra trực tiếp rằng sáu lớp được đại diện bởi:

```text
0000
0001
0011
0101
0111
1111
```

Ví dụ này cho thấy điều kiện để chia đều là quan trọng. Khi học các kỹ thuật đếm đối xứng sâu hơn, người học sẽ gặp cách đếm dựa trên các cấu hình được giữ nguyên bởi từng phép biến đổi. Ở bước phân tích cơ bản, chỉ cần nhớ rằng sự tồn tại của bốn phép xoay không tự chứng minh mỗi đáp án đã bị đếm đúng bốn lần.

## 10. Ví dụ kết hợp: đếm cặp gần nhau về giá trị

### 10.1. Đặc tả

Cho dãy `n` số nguyên và một số nguyên `D`, với:

- `1 ≤ n ≤ 200000`.
- `0 ≤ a[i] ≤ 10^9`.
- `0 ≤ D ≤ 10^9`.

Đếm số cặp chỉ số `(i, j)` thỏa `i < j` và `|a[i] - a[j]| ≤ D`.

Ví dụ, với dãy `[1, 1, 2, 5]` và `D = 1`, có `3` cặp hợp lệ: hai phần tử `1` ghép với nhau, và mỗi phần tử `1` ghép với phần tử `2`.

### 10.2. Phân tích ba hướng

**Miền giá trị:** giá trị lên đến `10^9`, nên mảng tần suất đánh chỉ số trực tiếp có thể rất lớn. Không thể chỉ dựa vào việc giá trị là số nguyên để chọn mảng tần suất.

**Cấu trúc:** có thể sắp xếp vì điều kiện chỉ phụ thuộc hai giá trị và bài chỉ cần số lượng cặp, không yêu cầu đoạn liên tiếp theo thứ tự gốc. Sau sắp xếp, với `left ≤ right`, hiệu là `a[right] - a[left]`.

**Đối xứng:** điều kiện khoảng cách là đối xứng giữa hai phần tử, và bài chỉ đếm cặp không thứ tự. Có thể quy định mỗi cặp được đếm khi xử lý phần tử nằm bên phải trong thứ tự đã sắp xếp.

Sắp xếp vẫn giữ từng lần xuất hiện như một phần tử riêng, nên các giá trị trùng không bị mất. Việc mỗi cặp phần tử gốc tương ứng với đúng một cặp vị trí trong dãy đã sắp xếp bảo đảm số cặp được giữ nguyên.

### 10.3. Hai con trỏ sau sắp xếp

Với mỗi `right`, dịch `left` đến khi:

```text
a[right] − a[left] ≤ D
```

Khi đó, mọi vị trí từ `left` đến `right - 1` đều ghép được với `right`. Có đúng `right - left` cặp mới.

Không cần giảm `left` khi `right` tăng: các giá trị bên phải không giảm, nên một phần tử đã quá xa về bên trái không thể trở nên gần lại khi tăng giá trị đầu phải.

### 10.4. Cài đặt C++17

```cpp
#include <algorithm>
#include <cstdint>
#include <iostream>
#include <vector>

int main() {
    std::ios::sync_with_stdio(false);
    std::cin.tie(nullptr);

    int n;
    std::int64_t distance;
    if (!(std::cin >> n >> distance)) {
        return 0;
    }

    std::vector<std::int64_t> a(n);
    for (auto& value : a) {
        std::cin >> value;
    }
    std::sort(a.begin(), a.end());

    int left = 0;
    std::int64_t answer = 0;

    for (int right = 0; right < n; ++right) {
        while (a[right] - a[left] > distance) {
            ++left;
        }
        answer += right - left;
    }

    std::cout << answer << '\n';
    return 0;
}
```

Đầu vào là `n D`, tiếp theo là `n` giá trị. Do `D ≥ 0`, tại `left = right` hiệu bằng `0`, nên vòng lặp tăng `left` sẽ dừng chậm nhất ở vị trí đó.

Sắp xếp tốn `O(n log n)`. Sau đó mỗi con trỏ chỉ tăng tối đa `n` lần, nên phần quét là `O(n)`. Chương trình lưu dãy trong `O(n)` bộ nhớ; bộ nhớ phụ của thao tác sắp xếp phụ thuộc cách triển khai thư viện.

Số cặp lớn nhất là:

```text
n × (n − 1) / 2
```

Với `n = 200000`, giá trị này bằng `19999900000`, vượt phạm vi số nguyên có dấu 32 bit. Vì vậy, biến đáp án dùng kiểu 64 bit.

### 10.5. Những ca kiểm thử xuất phát từ phân tích

- `n = 1`: không có cặp nào.
- Tất cả giá trị bằng nhau và `D = 0`: mọi cặp chỉ số đều hợp lệ.
- Các giá trị khác nhau, `D = 0`: chỉ các giá trị trùng mới có thể ghép được.
- Hai giá trị có hiệu đúng bằng `D`: phải được tính vì điều kiện là `≤`.
- Dãy đầu vào chưa có thứ tự: kết quả không được phụ thuộc việc dữ liệu ban đầu đã sắp xếp hay chưa.
- Dãy lớn với mọi cặp hợp lệ: kiểm tra phạm vi của biến đếm.

Nếu đổi yêu cầu thành “đếm cặp có `i < j` và `a[i] < a[j]` theo thứ tự gốc”, việc sắp xếp rồi bỏ thông tin vị trí không còn giữ nguyên bài toán. Điều kiện mới có hướng theo chỉ số, nên phải phân tích lại.

## 11. Những phép đơn giản hóa thường bị dùng sai

| Phép đơn giản hóa | Điều cần xác nhận |
| --- | --- |
| Sắp xếp dãy | Thứ tự gốc có còn ảnh hưởng yêu cầu không? |
| Bỏ phần tử trùng | Bài phân biệt giá trị hay phân biệt từng lần xuất hiện? |
| Nén tọa độ | Chỉ cần thứ tự hay còn cần khoảng cách, tổng, chia hết? |
| Gộp theo tần suất | Vị trí và quan hệ giữa từng đối tượng có bị mất không? |
| Chia mọi giá trị cho một số | Tính tương đương và các điều kiện khác có được giữ không? |
| Chỉ xét một nửa trường hợp | Có song ánh giữa hai nửa và có trường hợp cố định không? |
| Chia kết quả cho số phép biến đổi | Mỗi lớp có cùng số biểu diễn không? |
| Áp dụng tính chất của cây | Đề bảo đảm cây hay chỉ cho một số tính chất giống cây? |
| Duyệt mọi trạng thái bit | Số bit và số bước chuyển có đủ nhỏ không? |

Mỗi phép giảm bài toán đều là một lời khẳng định về thông tin được giữ lại. Nếu chưa giải thích được thông tin nào bị bỏ và vì sao không cần nó, chưa nên xem phép giảm là an toàn.

## 12. Bài tập tự kiểm tra

### Đề bài

**Bài 1 — Miền nhỏ và thứ tự.** Một dãy có một triệu phần tử, mỗi phần tử trong `[0, 100]`. Nếu cần đếm số cặp bằng nhau, mảng tần suất có ích thế nào? Nếu đổi sang tìm đoạn liên tiếp dài nhất toàn phần tử bằng nhau, chỉ mảng tần suất toàn dãy đã đủ chưa?

**Bài 2 — Nén tọa độ.** Các tọa độ gốc là `[10, 20, 1000]`, được nén thành `[0, 1, 2]`. Có thể dùng `2 - 0` làm độ dài đoạn từ `10` đến `1000` không? Những quan hệ nào được giữ?

**Bài 3 — Danh tính và giá trị.** Dãy `[3, 3, 3]` có bao nhiêu cặp chỉ số `i < j` cùng giá trị? Có bao nhiêu giá trị phân biệt xuất hiện? Vì sao hai kết quả khác nhau?

**Bài 4 — Đối xứng.** Có thể lấy số chuỗi nhị phân dài `4` chia cho `4` để đếm các lớp tương đương theo xoay vòng không? Dùng ít nhất hai chuỗi để giải thích.

**Bài 5 — Kiểm tra phép chia đơn vị.** Mọi số của một bài tổng tập con đều chia hết cho `6`. Mục tiêu là `25`. Có thể chia rồi làm tròn mục tiêu thành `4` để tiếp tục không? Kết luận đúng là gì?

**Bài 6 — Biến thể đếm cặp.** Với bài ở mục 10, tính kết quả cho `a = [4, 1, 4, 7]`, `D = 3`. Nếu chỉ giữ các giá trị phân biệt trước khi đếm, kết quả có còn đúng không?

### Gợi ý tự đối chiếu

1. Có thể quét dãy để lập `101` bộ đếm rồi cộng `f × (f - 1) / 2`; phải dùng kiểu đủ rộng cho số cặp. Đoạn liên tiếp phụ thuộc thứ tự nên tần suất toàn dãy không đủ.
2. Không. Độ dài thực là `990`; hiệu hạng là `2`. Phép nén giữ bằng nhau và thứ tự, không giữ độ dài.
3. Có `3` cặp chỉ số nhưng chỉ `1` giá trị phân biệt. Các lần xuất hiện có danh tính theo vị trí trong bài đếm cặp.
4. Không. `0000` có một bản xoay phân biệt, `0101` có hai và `0001` có bốn. Các lớp không cùng kích thước nên không thể chia đều theo cách đó.
5. Không được làm tròn. Mọi tổng tập con đều chia hết cho `6`, còn `25` không chia hết cho `6`, nên không có nghiệm.
6. Có `5` cặp: cặp hai số `4`, hai cặp giữa `1` và mỗi số `4`, hai cặp giữa `7` và mỗi số `4`; cặp `1` với `7` không đạt. Bỏ trùng sẽ làm mất số lần xuất hiện và chỉ đếm được `2` cặp trong tập giá trị `[1, 4, 7]`.

Khi gặp một ràng buộc đặc biệt, hãy biến nó thành một hệ quả cụ thể rồi kiểm tra hệ quả ấy có giúp giảm số trạng thái, số lần duyệt hoặc số biểu diễn trùng lặp không. Phép đơn giản hóa tốt vừa giảm chi phí, vừa giữ được toàn bộ thông tin mà đáp án cần.