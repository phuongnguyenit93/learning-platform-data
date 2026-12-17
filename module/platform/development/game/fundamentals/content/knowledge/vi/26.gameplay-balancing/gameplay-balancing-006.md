# Cân bằng yếu tố ngẫu nhiên với quyền kiểm soát của người chơi

> **Trọng tâm bài học:** Cân bằng biến thiên của kết quả với thông tin và công cụ mà người chơi có thể dùng trước khi khóa lựa chọn; so cả kỳ vọng, đuôi bất lợi và chi phí tài nguyên. **Nguyên tắc cốt lõi:** giữ phần biến thiên tạo ra quyết định có ý nghĩa, nhưng đừng dùng biến thiên để che luật, vô hiệu hóa chuẩn bị hay làm người chơi trả giá cho thông tin họ chưa từng có cơ hội tiếp cận.

## Mục tiêu học tập

1. Phân biệt nguồn ngẫu nhiên, luật biến đổi kết quả, thông tin công khai và hành động của người chơi.
2. So sánh kỳ vọng, phương sai, đuôi bất lợi và ngưỡng nhiệm vụ thay vì chỉ so trung bình.
3. Giải thích vì sao chặn chuỗi khô liên tiếp thay đổi phân phối thời tiết, không chỉ thay cảm giác.
4. Thiết kế công cụ giảm rủi ro có chi phí, giới hạn và thông tin sử dụng rõ ràng.
5. So sánh chính sách trên cùng các băng đầu vào, đồng thời chỉ ra giới hạn của phép so sánh đó.
6. Viết ca kiểm thử tái lập cho luật thời tiết, ngân sách nước, dự báo và lỗi đầu vào mà không cần engine.

## 1. Bối cảnh và kiến thức đầu vào

Một buổi chơi có thể thay đổi mà vẫn cho người chơi lý do rõ ràng để lựa chọn. Vấn đề không chỉ là “xác suất ra mưa bao nhiêu”, mà là người chơi biết gì trước khi quyết định, có công cụ nào để giảm bất lợi, phải đổi lại điều gì và có thể hiểu kết quả sau đó hay không.

Bài này dùng một khu vườn giả tưởng không có tiền thật, mua lượt thử hay cơ chế gây áp lực quay lại. Thời tiết chỉ là biến đầu vào của trò chơi. Mọi số liệu về cây, nước và điểm tăng trưởng đều là dữ kiện tự xây dựng để học thiết kế và kiểm thử, không phải mô phỏng nông nghiệp hay kết quả nghiên cứu người chơi.


Cần biết biến, hàm, mảng, vòng lặp, điều kiện và phép tính trung bình. Chương trình dùng JavaScript chạy bằng Node.js; chỉ cần thư viện chuẩn. Không cần thư viện thống kê, tài khoản dịch vụ hay kết nối mạng khi chạy ví dụ.

“Quyền kiểm soát” ở đây không có nghĩa người chơi luôn thắng hoặc biết toàn bộ tương lai. Nó là khả năng chọn giữa các hành động có hệ quả khác nhau dựa trên thông tin hợp lệ và nhận được phản hồi đủ để hiểu quan hệ đó. Một lựa chọn không đổi được kết quả, không đổi rủi ro, cũng không đổi chi phí chỉ là hình thức.


## 2. Tách bốn lớp thường bị gọi chung là may rủi

### 2.1. Nguồn đầu vào không phải toàn bộ hệ thống

Xét một ngày trong vườn:

- Nguồn số tạo ra một giá trị thô.
- Luật thời tiết biến giá trị đó thành mưa hoặc khô.
- Giao diện đưa một phần thông tin cho người chơi.
- Người chơi chọn cây và cách chăm sóc.
- Luật tăng trưởng kết hợp hành động với thời tiết đã chốt.
- Thế giới xác nhận kết quả; giao diện mới trình bày điểm tăng trưởng.

Hai trò chơi có thể dùng cùng nguồn số nhưng trải nghiệm khác hẳn vì các lớp còn lại khác nhau. Ngược lại, cùng một bảng xác suất công bố vẫn có thể cho trải nghiệm khó hiểu nếu giao diện đổi dự báo sau khi người chơi đã khóa hành động.

| Lớp | Ví dụ trong vườn | Hợp đồng cần kiểm tra |
|---|---|---|
| Đầu vào thô | Một bit cho mỗi ngày logic | Địa chỉ ngày ổn định, không phụ thuộc số frame |
| Luật thời tiết | Mưa cơ sở hoặc mưa do chạm giới hạn chuỗi khô | Đúng thứ tự cập nhật bộ đếm |
| Thông tin | Không dự báo hoặc dự báo chính xác của ngày hiện tại | Hiện trước khi khóa hành động, không đổi ngầm |
| Hành động | Cây ổn định, cây nhạy thời tiết, che phủ | Chi phí nước hợp lệ và được trừ đúng một lần |
| Kết quả | Đơn vị tăng trưởng trong ngày | Tính từ trạng thái đã xác nhận |
| Trình bày | Biểu tượng thời tiết, số nước, tăng trưởng | Không tự lấy thêm mẫu để “diễn lại” |

Việc ghi rõ các lớp giúp truy nguyên một kết quả. “Hạt ngẫu nhiên xấu” không giải thích được lỗi trừ hai đơn vị nước cho một lần che phủ, cũng không giải thích được việc widget thời tiết vô tình tiêu thụ một mẫu khác với phần mô phỏng.

### 2.2. Chưa biết không nhất thiết là ngẫu nhiên

Một đường đi bí mật đã được tác giả đặt cố định tạo ra bất định cho người chơi, nhưng không phải một phép lấy mẫu trong lần chạy. Một dự báo bị giao diện hiển thị chậm là vấn đề thông tin. Một người chơi mới chưa biết cây nhạy thời tiết là vấn đề học luật. Không nên sửa tất cả bằng cách tăng tỷ lệ mưa.

Trong quy trình gỡ lỗi, hỏi lần lượt:

1. Biến nào thực sự được lấy mẫu?
2. Biến nào đã cố định nhưng người chơi chưa thấy?
3. Biến nào do hành động trước đó quyết định?
4. Biến nào là lỗi đồng bộ hay biểu diễn?
5. Kết quả khó chịu có đúng luật không, và luật đó có được truyền đạt đủ không?

Nếu không tách được các câu này, một bản vá “giảm ngẫu nhiên” có thể đang che một lỗi giao diện hoặc làm mất lựa chọn chiến thuật hợp lệ.

### 2.3. Ngẫu nhiên trước và sau quyết định

Với cùng một kết quả thời tiết, đổi thời điểm công bố tạo ra hai loại quyết định:

- **Công bố trước:** người chơi thấy ngày khô rồi chọn cây ổn định hoặc dùng nước che phủ. Thách thức nằm ở phân bổ nguồn lực và hiểu công cụ.
- **Công bố sau:** người chơi chọn trước rồi mới biết trời mưa. Thách thức nằm ở quản trị rủi ro khi thông tin thiếu.

Không có quy tắc rằng loại thứ nhất luôn tốt hơn. Nhưng chúng là hai thiết kế khác nhau. Nếu mục tiêu là “đọc dự báo và thích nghi”, không được cho hành động khóa trước khi dự báo xuất hiện. Nếu mục tiêu là “lập kế hoạch trong bất định”, giao diện không nên gợi ý rằng người chơi có đủ thông tin để chọn một phương án chắc chắn đúng.

## 3. Hợp đồng thông tin và thời điểm khóa lựa chọn

### 3.1. Một ngày có ranh giới rõ ràng

Trong ví dụ, một ngày là một bước logic, không phải 24 giờ thực. Thứ tự chuẩn là:

1. Xác nhận ngày logic hiện tại và trạng thái thời tiết từ hôm trước.
2. Xác định thời tiết của ngày theo băng thô và luật giới hạn.
3. Tạo thông tin quan sát hợp lệ: dự báo hiện tại hoặc dấu hỏi.
4. Nhận đúng một hành động hợp lệ.
5. Khóa hành động và tiêu nước nếu hành động cần nước.
6. Tính tăng trưởng và cập nhật lịch sử.
7. Công bố sự kiện kết quả cho giao diện.

Ở chế độ không dự báo, bước 2 vẫn xảy ra trong mô hình, nhưng bước 3 không cung cấp thời tiết đó cho chính sách. Mô hình không cho phép “thấy kết quả rồi rút lại quyết định” trừ khi đó là một tính năng được định nghĩa riêng.

### 3.2. Thông tin có thể dùng để quyết định

Một quan sát hợp lệ gồm:

- Chỉ số ngày.
- Độ dài chuỗi khô **đã hoàn thành trước ngày hiện tại**.
- Số đơn vị nước còn lại.
- Dự báo `R`, `D` hoặc `?`.

Nó không gồm toàn bộ băng thời tiết tương lai. Một chính sách nhìn thấy cả băng có thể đạt điểm cao hơn nhưng không đại diện cho người chơi bình thường. Đó là rò rỉ thông tin trong thí nghiệm, không phải bằng chứng một chiến lược dễ học hơn.

API nhỏ chỉ minh họa ranh giới dữ liệu. Một hàm JavaScript do tác giả tự viết vẫn có thể đóng trên biến bên ngoài để đọc băng thô. Vì vậy đây không phải hộp cát bảo mật hay cơ chế chống gian lận. Kiểm tra mã chính sách và thiết kế thử nghiệm vẫn là trách nhiệm của người làm bài.

### 3.3. Dự báo phải có ngữ nghĩa cụ thể

“Tỷ lệ dự báo đúng 75%” chưa đủ nếu không biết:

- Tỷ lệ mưa cơ sở là bao nhiêu.
- Sai theo hai hướng có đối xứng không.
- Dự báo xuất hiện trước hay sau khi hành động khóa.
- Dự báo là thông tin chính xác của thế giới hay một tín hiệu nhiễu.
- Người chơi có thể phân biệt dự báo với kết quả đã xác nhận không.

Chương trình chính chỉ có hai chế độ: không thông tin hoặc dự báo **chính xác** ngày hiện tại. Bài tập riêng sử dụng dự báo đối xứng có độ chính xác 75% với đầy đủ bảng xác suất. Không được lấy kết quả của chế độ chính xác rồi gán cho dự báo chưa được kiểm định trong trò chơi thật.

### 3.4. Truyền đạt mà không bắt người chơi đoán ý

Một nhãn như “Ngày 4: khô; còn 1 nước; che phủ tốn 1 nước” hữu ích hơn chỉ một đám mây đổi màu. Thông tin quan trọng nên có chữ hoặc hình dạng dễ phân biệt, cùng trạng thái nguồn lực và phản hồi xác nhận.

Nếu giới hạn chuỗi khô là một phần luật công khai, có thể hiện “Sau hai ngày khô, ngày tiếp theo có mưa”. Nếu chỉ là tùy chọn hỗ trợ, nêu rõ nó đang bật và nó thay đổi luật nào. Không giả vờ các ngày độc lập khi hệ thống đang ép kết quả dựa trên lịch sử.

Các phương án hỗ trợ nên cho người chơi tự chọn và thay đổi được. Không dùng thất bại liên tục để tạo sức ép mua lượt hay để che sự thay đổi xác suất không được thông báo.

## 4. Kỳ vọng bằng nhau không có nghĩa hai lựa chọn tương đương

### 4.1. Bảng tăng trưởng của khu vườn

Ký hiệu `D` là ngày khô, `R` là ngày mưa. Tất cả giá trị là đơn vị tăng trưởng giả tưởng.

| Hành động | Tăng trưởng khi D | Tăng trưởng khi R | Nước tiêu thụ |
|---|---:|---:|---:|
| `steady`: cây ổn định | 4 | 6 | 0 |
| `sensitive`: cây nhạy thời tiết | 1 | 9 | 0 |
| `covered`: cây được che phủ | 5 | 8 | 1 |

Che phủ là một hành động thay thế trong ngày, không cộng thêm vào kết quả của hành động khác. Mỗi ngày chỉ chọn một hàng. Nếu không đủ nước, `covered` không hợp lệ.

Với mưa độc lập xác suất `p = 0,5` mỗi ngày:

- Cây ổn định có trung bình 5, phương sai 1.
- Cây nhạy thời tiết cũng có trung bình 5, nhưng phương sai 16.

Cùng trung bình, cây nhạy có các ngày kém hơn và tốt hơn rõ rệt. Chọn giữa chúng phụ thuộc vào ngưỡng mục tiêu, khả năng chịu biến thiên, điều kiện thất bại và các cách giảm rủi ro.

### 4.2. Công thức với hai kết quả

Với tăng trưởng khô là `a`, tăng trưởng mưa là `b` và xác suất mưa `p`:

$$
E[X] = a(1-p) + bp
$$

$$
\operatorname{Var}(X) = (b-a)^2p(1-p)
$$

Đây là phép đổi thang từ biến Bernoulli. Khi lặp độc lập và giữ `p` cố định, số ngày mưa có phân phối nhị thức; các điều kiện đó quan trọng hơn tên công thức. [NIST giải thích phân phối nhị thức và các thống kê cơ bản.](https://www.itl.nist.gov/div898/handbook/eda/section3/eda366i.htm)

Đối với hai cây không dùng nước:

$$
E[X_{\text{steady}}] = 4 + 2p
$$

$$
E[X_{\text{sensitive}}] = 1 + 8p
$$

Hiệu hai kỳ vọng là `6p − 3`. Chúng bằng nhau tại `p = 0,5`, chứ không bằng nhau với mọi khí hậu. Khi `p = 0,25`, hai trung bình lần lượt là 4,5 và 3. Việc đổi luật thời tiết buộc người thiết kế xem lại bảng tăng trưởng.

### 4.3. Tám ngày và hai loại ngưỡng

Giả sử không dùng nước, không dự báo, không giới hạn chuỗi khô, và tám ngày độc lập với `p = 0,5`:

| Đại lượng của tổng tám ngày | Cây ổn định | Cây nhạy thời tiết |
|---|---:|---:|
| Trung bình | 40 | 40 |
| Phương sai | 8 | 128 |
| Tổng thấp nhất có thể | 32 | 8 |
| Số băng có tổng dưới 32, trên 256 băng đồng xác suất | 0 | 37 |
| Số băng có tổng từ 48 trở lên, trên 256 băng | 1 | 93 |

Một nhiệm vụ chỉ cần tránh tổng dưới 32 khiến cây ổn định hấp dẫn. Một thử thách tùy chọn nhắm tổng từ 48 trở lên khiến cây nhạy có cơ hội đáng kể hơn. Tuy nhiên, chỉ từ bảng này chưa thể kết luận thử thách đó công bằng hay thú vị.

Nếu thất bại ở nhiệm vụ chính làm người chơi mất một giờ tiến trình, cùng phân phối trên có ý nghĩa khác so với một màn thử nghiệm dài một phút có thể bỏ qua. “Công bằng theo kỳ vọng” không thay thế đánh giá chi phí thất bại và khả năng phục hồi.

### 4.4. Không cộng phương sai độc lập khi đã thêm phụ thuộc

Với các ngày độc lập, phương sai tổng là tổng phương sai. Khi ngày sau phụ thuộc chuỗi khô trước đó, phải tính cả hiệp phương sai hoặc trực tiếp liệt kê/mô phỏng đúng quá trình.

Đừng lấy phương sai một ngày của hệ thống chặn chuỗi rồi nhân tám nếu chưa chứng minh độc lập. Trong phần chạy được, ta liệt kê mọi băng thô dài tám và đi qua bộ biến đổi có trạng thái. Cách này giữ đúng trọng số của từng đường đi trong mô hình nhỏ.

### 4.5. Báo đuôi bằng đơn vị người chơi hiểu

Ngoài trung bình, nên xem:

- Tỷ lệ không đủ nguồn lực trước checkpoint.
- Số ngày liên tiếp không có lựa chọn phục hồi.
- Tỷ lệ đạt ngưỡng bắt buộc và ngưỡng tùy chọn.
- Giá trị thấp nhất trong miền đã liệt kê.
- Thời gian hoặc số lần phải lặp lại một đoạn.

Giá trị thấp nhất trong 64 seed không phải mức thấp nhất có thể. Với miền hữu hạn đã vét cạn, có thể nói “thấp nhất trong mô hình tám ngày này”. Với lấy mẫu, chỉ nói “thấp nhất quan sát trong tập seed”. Hai câu không hoán đổi được.

## 5. Giới hạn chuỗi bất lợi là thay luật phân phối

### 5.1. Một chuỗi dài không tự chứng minh RNG hỏng

Trong mô hình ngày độc lập với xác suất khô `q`, xác suất một **cửa sổ cụ thể** ba ngày đều khô là `q³`. Với `q = 0,5`, giá trị là `1/8`.

Đó không phải xác suất có ít nhất một chuỗi ba ngày khô ở bất kỳ đâu trong tám ngày. Các cửa sổ chồng lấn và không độc lập; không được nhân đơn giản số cửa sổ với `1/8` rồi gọi đó là xác suất chính xác. Có thể liệt kê các băng như trong ví dụ hoặc xây một mô hình trạng thái để tính.

Nếu trời khô hai ngày trong mô hình độc lập, xác suất mưa ngày sau vẫn là `0,5`. Lịch sử không làm ngày mưa “đến hạn”. Khi tác giả thêm luật chặn chuỗi, xác suất có điều kiện mới đổi do luật, không phải vì chuỗi độc lập đang tự cân bằng.

### 5.2. Bộ chặn tối đa hai ngày khô

Luật `cap = 2`:

1. Ban đầu `dryRun = 0`.
2. Nếu trước ngày mới `dryRun >= 2`, ngày đó là mưa.
3. Nếu chưa chạm giới hạn, dùng bit thời tiết thô của ngày.
4. Sau mưa đặt `dryRun = 0`; sau khô tăng một.
5. Mỗi ngày vẫn có đúng một vị trí thô, kể cả ngày luật chặn kích hoạt.

Vì kiểm tra bộ đếm **trước** khi tạo ngày, chuỗi ba ngày khô không thể xuất hiện trong một lần chạy liên tục đúng trạng thái. Giá trị `cap = 0` trong chương trình có nghĩa ngày nào cũng mưa; `null` nghĩa không chặn. Hai cấu hình không giống nhau.

Cờ `cause = CAP` nghĩa nhánh giới hạn được chọn. Nếu bit thô vốn đã là mưa, kết quả cuối không thay đổi nhưng nguyên nhân chọn nhánh vẫn được ghi. Muốn đếm số kết quả thực sự bị thay, cần thêm điều kiện bit thô là khô.

### 5.3. Tại sao tỷ lệ mưa trung bình tăng?

Với xác suất mưa thô 1/2 và giới hạn hai ngày khô, khoảng giữa hai ngày mưa có thể dài một, hai hoặc ba ngày. Độ dài chu kỳ kỳ vọng là:

$$
E[L] = 1 + \frac12 + \frac14 = \frac74
$$

Suy ra tỷ lệ mưa dài hạn là `4/7`, không phải `1/2`. Để thấy phép tính, các trường hợp là: mưa ngay với xác suất 1/2; khô rồi mưa với xác suất 1/4; hai ngày khô rồi mưa bắt buộc với xác suất 1/4.

Đây là kết quả của mô hình được định nghĩa ở đây, không phải lời khẳng định về một engine. Tỷ lệ dài hạn cũng không thay cho kỳ vọng tám ngày khi bắt đầu từ bộ đếm không. Ví dụ vét cạn cho tổng cây ổn định trung bình `40,9375`, khác `8 × 36/7` vì điều kiện khởi đầu.

Muốn giữ một mục tiêu trung bình trong khi giảm chuỗi, phải thiết kế lại phân phối và kiểm tra cả cửa sổ hữu hạn. Không chỉ bật chặn rồi tuyên bố “mọi thứ giữ nguyên, chỉ dễ chịu hơn”.

### 5.4. Túi mẫu cũng có biên túi

Một lựa chọn khác là xáo một túi gồm hai mưa, hai khô. Mỗi túi có đúng thành phần đó. Nhưng hai túi hợp lệ có thể ghép thành:

`RRDD | DDRR`

Toàn chuỗi có bốn ngày khô liên tiếp. “Không quá hai khô trong một túi” không phải “không quá hai khô liên tiếp”.

Túi phù hợp khi cần kiểm soát thành phần trong một khối; bộ chặn phù hợp khi hợp đồng là độ dài chuỗi. Có thể kết hợp, nhưng khi ấy phải kiểm tra ràng buộc còn thỏa được ở cuối túi không. Một thuật toán cứ lấy lại mẫu tới khi vừa ý có thể lặp không giới hạn hoặc thay xác suất theo cách khó giải thích.

### 5.5. Trạng thái chặn phải đi cùng trạng thái tiến trình

Nếu mở lại menu làm `dryRun` về không, người chơi không còn nhận được giới hạn đã công bố. Nếu thử lại cùng ngày lại bốc thời tiết mới, “lưu để thử lại” trở thành một luật khác.

Khi lưu/khôi phục hoặc chuyển cảnh, xác định rõ:

- Ngày logic hiện tại.
- Băng/seed và phiên bản thuật toán.
- Luật thời tiết đang dùng.
- Bộ đếm chuỗi khô trước ngày tiếp theo.
- Hành động đã khóa hay chưa.
- Nước đã tiêu và kết quả đã xác nhận hay chưa.

Mã trong bài chưa thực hiện lưu đĩa hay khôi phục giữa ngày. Nó tái chạy từ đầu một băng bất biến. Danh sách trên là hợp đồng tích hợp cần xây thêm, không phải tính năng đã được chứng minh bởi hàm `run`.

## 6. Đặt công cụ giảm rủi ro vào đúng quyết định

### 6.1. Quyền kiểm soát có nhiều trục

Có thể cho người chơi quyền kiểm soát bằng:

- Thông tin tốt hơn trước khi chọn.
- Một phương án ổn định có trần thấp hơn.
- Nguồn lực hữu hạn để bảo vệ một thời điểm quan trọng.
- Đổi mục tiêu hoặc lối đi khi tình huống thay đổi.
- Giữ một phần tiến trình để thất bại không xóa toàn bộ chuẩn bị.
- Tùy chọn hỗ trợ rõ ràng, tự nguyện và có thể đổi lại.

Không nhất thiết phải dùng tất cả. Cần đảm bảo công cụ được giới thiệu trước lúc bắt buộc dùng và không yêu cầu một phản xạ ngoài khả năng mà trò chơi đã cho phép điều chỉnh.

### 6.2. Chi phí phải được tính ở đúng chiều

Che phủ tiêu một nước. Nước không phải điểm tăng trưởng và không tự quy đổi sang tiền hay thời gian. Chương trình ghi riêng tổng tăng trưởng và `waterUsed`, không giấu một hệ số quy đổi trong “điểm hiệu quả”.

Nếu muốn quy đổi một nước thành giá trị cơ hội, phải định nghĩa nước còn dùng cho việc gì. Trong ví dụ ngắn, ngoài che phủ không có công dụng khác; đây là giới hạn mô hình. Không nên từ đó kết luận chi phí một nước đã được cân bằng cho một trò chơi có cả tưới cây, mở đường và cứu cây.

Khi dự báo chính xác và trời khô, che phủ cho thêm một tăng trưởng so với cây ổn định. Khi trời mưa, che phủ chỉ cho 8 thay vì 9 của cây nhạy. Một chính sách dựa vào lịch sử có thể tiêu nước vào ngày mưa; “có dùng công cụ” không đồng nghĩa “đã dùng đúng theo mục tiêu”.

### 6.3. Đừng biến đường an toàn thành lựa chọn giả

Nếu một lựa chọn luôn cho ít hơn, tiêu nhiều hơn và không có ưu điểm theo bất kỳ ngưỡng hay hoàn cảnh nào, nó khó được xem là lựa chọn có ý nghĩa. Nhưng việc ít được dùng chưa tự chứng minh nó vô dụng: có thể nó hỗ trợ người muốn nhịp ổn định hoặc nhóm người chơi chưa được dạy công dụng.

Với bảng hiện tại, hai cây không dùng nước khác nhau về biến thiên và ngưỡng. Dự báo chính xác lại làm một số lựa chọn hiển nhiên hơn. Điều đó phù hợp để dạy giá trị của thông tin, nhưng chưa phải một bản thiết kế cuối cùng có ba phương án cân bằng hoàn hảo.

Muốn tăng chiều sâu, có thể thêm mục tiêu phụ, khác biệt dung lượng, nhu cầu chuẩn bị hoặc thời điểm thu hoạch. Mỗi bổ sung phải có giả thuyết và phép kiểm tra riêng; không nên thêm chi phí vô hình chỉ để ép tỷ lệ sử dụng các nút về bằng nhau.

### 6.4. Hỗ trợ và cạnh tranh cần hợp đồng riêng

Một giới hạn chuỗi giúp giảm thời tiết bất lợi có thể thích hợp trong chơi đơn. Trong thi đấu không đồng bộ, việc hai người có cùng seed nhưng bật luật khác nhau làm điểm số khó so trực tiếp. Cần ghi nhận cấu hình hoặc dùng bảng xếp hạng theo luật tương thích.

“Cùng seed” cũng không đảm bảo hai người có cùng điều kiện nếu đường đi, thời điểm hoặc số lượt bốc phụ thuộc hành động. Thiết kế thi đấu cần định nghĩa dữ liệu ngoại sinh nào được chia sẻ và dữ liệu nào là hệ quả lựa chọn. Ví dụ trong bài không có mạng, xếp hạng hay hệ thống chống gian lận.

## 7. So sánh có kiểm soát thay vì chọn seed kể chuyện

### 7.1. Dùng băng ngoại sinh chung

Một băng thời tiết thô là danh sách bit được đánh địa chỉ theo ngày logic. Khi so hai chính sách:

- Dùng cùng danh sách bit.
- Dùng cùng cấu hình thời tiết, độ dài và tài nguyên ban đầu.
- Chỉ đổi chính sách hành động hoặc một yếu tố đang nghiên cứu.
- Ghi hiệu kết quả cho từng cặp trước khi tổng hợp.

Phần `pairedTotals` làm đúng phép trừ kết quả B trừ A trên từng băng. Với hai cây không nước ở khí hậu độc lập 50/50, hiệu trung bình trên 256 băng là không, dù hiệu ở từng băng có thể lớn.

Ghép cặp giúp tách biến thiên do điều kiện mô hình khác nhau. Nó không tự làm cho lựa chọn mẫu đại diện, và không phải bằng chứng thống kê về người chơi thật. Với nghiên cứu có người, cần kiểm soát yếu tố nhiễu như kinh nghiệm hoặc thiết bị theo thiết kế thích hợp; [NIST mô tả tư tưởng khối hóa và ngẫu nhiên hóa trong thiết kế thí nghiệm.](https://www.itl.nist.gov/div898/handbook/pri/section3/pri332.htm)

### 7.2. Cùng seed chưa chắc cùng sự kiện

Một RNG có trạng thái dùng chung có thể bị tiến thêm khi hệ thống trang trí lấy màu cho chiếc lá. Khi đó thời tiết ở “lần gọi thứ 20” không còn tương ứng với cùng một ngày giữa hai bản.

Có hai hướng kiểm soát:

- Tách nguồn có trạng thái cho từng hệ thống và giữ thứ tự gọi ổn định trong hệ thống.
- Dùng địa chỉ logic như phiên/ngày để truy xuất mẫu, thay vì phụ thuộc số lần gọi toàn cục.

Mã minh họa dùng một hàm trộn số 32 bit nhỏ theo seed và ngày. Nó minh họa tính tái lập và không phụ thuộc số lần vẽ, không được công nhận như một PRNG đã kiểm định thống kê. Nghiên cứu [Random123 của Salmon và cộng sự](https://www.thesalmons.org/john/random123/papers/random123sc11.pdf) cung cấp một hướng counter-based được nghiên cứu bài bản; hàm trong bài không phải cài đặt Philox hay Threefry và không thừa hưởng các bảo đảm của chúng.

### 7.3. Không tái lấy mẫu cho tới khi kết quả hợp ý

Chạy 100 seed, chỉ đưa 5 seed dễ chịu vào báo cáo rồi kết luận hệ thống không có chuỗi xấu là lựa chọn bằng chứng sau khi đã xem kết quả.

Tách ít nhất:

1. Các fixture nhỏ có kết quả tay để bắt lỗi.
2. Tập seed hồi quy cố định để so bản sửa.
3. Tập kiểm tra bổ sung chưa dùng để chỉnh tham số.
4. Các trường hợp biên được tạo có chủ đích, không gán cho chúng một seed tự nhiên không có.

Chương trình còn vét cạn 256 băng dài tám. Mỗi băng có trọng số bằng nhau **chỉ vì** ta quy định các bit thô là độc lập và có xác suất 1/2. Khi đi qua bộ chặn, các băng thời tiết cuối có thể trùng nhau; phải giữ số lần xuất hiện tương ứng, không khử trùng rồi cho mọi băng cuối trọng số bằng nhau.

### 7.4. Khi ghép cùng băng không trả lời đúng câu hỏi

Nếu hành động làm thay thời tiết, hoặc người chơi chờ thêm ngày để đổi điều kiện, thời tiết không còn hoàn toàn ngoại sinh với chính sách. Vẫn có thể so cùng nguồn nhiễu cơ sở, nhưng phải mô tả mô hình tương tác và đo cùng đơn vị thời gian/mục tiêu.

Chương trình giả định chính sách không tác động thời tiết, mỗi ngày có đúng một hành động và tất cả chạy đủ tám ngày trong nghiên cứu chính. Nó không tính lựa chọn bỏ cuộc, đổi nhiệm vụ, kỹ năng thao tác hay chi phí thời gian thực.

## 8. Sản phẩm mẫu: cùng một khu vườn, bốn chính sách

### 8.1. Dữ kiện đầy đủ

Tên ví dụ: **Vườn Nhỏ**.

- Có tám ngày logic, đánh số trong mã từ 0 đến 7.
- Một cây được chọn mỗi ngày; kết quả tăng trưởng được cộng ngay.
- Hai nước đầu phiên, không tự hồi và không có chi tiêu khác.
- Băng thô cố định: `D D D D R D D R`.
- So hai luật: không chặn, hoặc tối đa hai ngày khô liên tiếp.
- Không có tiền thật, mất vật phẩm mua, thưởng đăng nhập hay nhịp thời gian buộc quay lại.
- Dự báo, khi bật, là đúng thời tiết cuối sau bộ chặn của ngày đó.
- Không dự báo thì quan sát chỉ có `?`, dù mô hình nội bộ đã biết kết quả.
- Người học phải dùng bảng tăng trưởng ở mục 4, không tự thêm hệ số “may mắn”.

Đầu ra cần giao là bảng tổng, dấu vết từng ngày và các kiểm tra bất biến. Điểm cao hơn trong ví dụ không tự được diễn giải là trải nghiệm hay hơn.

### 8.2. Bốn chính sách không có thông tin bí mật

| ID | Quy tắc |
|---|---|
| `steady` | Luôn chọn cây ổn định |
| `sensitive` | Luôn chọn cây nhạy thời tiết |
| `history` | Nếu hôm trước kết thúc với ít nhất một ngày khô liên tiếp và còn nước, che phủ; nếu không, chọn cây nhạy |
| `forecast` | Nếu thấy R chọn cây nhạy; nếu thấy D và còn nước chọn che phủ; còn lại chọn cây ổn định |

Chính sách `history` cố tình đơn giản để thấy giới hạn của việc phản ứng với quá khứ. Nó không được mô tả như chiến lược tối ưu. Với thời tiết độc lập, chuỗi trước không dự đoán mưa tiếp theo. Với luật chặn công khai, có thể thiết kế một chính sách nhận biết bộ chặn tốt hơn, nhưng đó là một chính sách khác cần ghi ID khác và so lại.

Chính sách `forecast` không tự biết tương lai. Nếu không được cấp dự báo, nó luôn chọn cây ổn định. Khi có dự báo đúng, nó thích nghi tốt trong bảng tăng trưởng đã cho; đây là thí nghiệm giá trị thông tin, không phải so người chơi giỏi và kém.

### 8.3. Chuỗi xử lý

```mermaid
flowchart TD
  A["Băng thô và cấu hình phiên"] --> B["Kiểm tra kiểu, miền số, độ dài"]
  B -->|Sai| X["Từ chối: không trả kết quả phiên"]
  B -->|Đúng| C["Xác định ngày và chuỗi khô trước đó"]
  C --> D{"Đã chạm giới hạn khô?"}
  D -->|Có| E["Chọn mưa theo luật chặn"]
  D -->|Không| F["Dùng bit thô của ngày"]
  E --> G["Tạo quan sát: dự báo hoặc dấu hỏi"]
  F --> G
  G --> H["Chính sách chọn một hành động"]
  H --> I{"Hợp lệ và đủ nước?"}
  I -->|Không| X
  I -->|Có| J["Trừ nước một lần, tính tăng trưởng"]
  J --> K["Cập nhật chuỗi khô và ghi dấu vết"]
  K --> L{"Còn ngày?"}
  L -->|Có| C
  L -->|Không| M["Đóng băng kết quả và tổng hợp"]
```

Sơ đồ mô tả hợp đồng logic. Cài đặt tính trước băng thời tiết bất biến rồi duyệt hành động; hai bước tương đương trong mô hình vì hành động không đổi thời tiết. Engine có thể thực hiện từng ngày, nhưng phải bảo toàn cùng quan hệ dữ liệu.

### 8.4. Sáu quyết định thiết kế cần bảo vệ

**Một mẫu thô cho mỗi ngày:** bỏ phụ thuộc vào số frame hoặc hiệu ứng. Ngay cả nhánh mưa bắt buộc vẫn giữ vị trí ngày trong băng.

**Tách thời tiết khỏi chính sách:** cùng khí hậu không đổi chỉ vì người chơi chọn cây khác. Điều này giúp so phản ứng thay vì vô tình so hai thế giới khác.

**Tách điểm và nước:** tổng tăng trưởng không che chi phí tài nguyên; dấu vết cho biết nước tiêu vào ngày nào.

**Vét cạn miền nhỏ:** tám bit có 256 khả năng, đủ nhỏ để so kết quả chính xác của mô hình. Không cần gọi một tập seed nhỏ là “đại diện mọi tình huống”.

**Đầu vào bất biến:** mỗi lần chạy chỉ tạo kết quả mới, không sửa băng mà chính sách khác sẽ dùng. Một lỗi sửa mảng đầu vào có thể làm thứ tự chạy chính sách thay đổi kết luận.

**Từ chối ngoài hợp đồng:** không cắt số nước âm về không hoặc tự hiểu chuỗi `"2"` là số 2. Lỗi cấu hình phải lộ ra thay vì tạo một nhánh ngẫu nhiên khó tái lập.

### 8.5. Kết quả fixture và ý nghĩa của ngoại lệ

Không chặn cho băng cuối `DDDDRDDR`; chặn hai ngày cho `DDRDRDDR`.

| Luật | steady | sensitive | history | forecast, dự báo đúng |
|---|---:|---:|---:|---:|
| Không chặn | 36 | 24 | 32 | 44 |
| Chặn hai ngày khô | 38 | 32 | 35 | 49 |

Trong luật chặn, `history` dùng nước ngày 1 và ngày 2. Ngày 2 thực ra mưa do bộ chặn, nên che phủ cho 8 thay vì 9 của cây nhạy. Dấu vết cho thấy tại sao một chiến lược “phòng rủi ro” lại tiêu nước vào ngày thuận lợi.

Nếu dự báo bị tắt, `forecast` trả về 36 hoặc 38, không phải 44 hoặc 49. Nếu nước bằng không nhưng vẫn có dự báo chính xác, nó chọn ổn định vào ngày khô, nhạy vào ngày mưa: tổng 42 hoặc 47. Các nhánh này làm rõ giá trị thông tin riêng với giá trị của hai nước.

Băng rỗng, mảng thưa, giá trị không phải Boolean, giới hạn âm hoặc quá lớn, số nước lẻ và ID chính sách lạ đều bị từ chối. Ví dụ không trả một kết quả “đã thành công một phần” cho dữ liệu ngoài miền.

## 9. Chương trình JavaScript tự chứa

Lưu khối dưới thành `garden-weather.cjs` rồi chạy `node garden-weather.cjs` trong môi trường Node.js có thư viện chuẩn. Mã không đọc hay ghi tệp, không kết nối dịch vụ, không dựng hình và không phát âm thanh. Việc lưu tệp là cách người học chạy ví dụ, không phải một hệ thống lưu game.

Hai dạng dữ liệu có vai trò khác nhau:

- `rawForMask` liệt kê băng để tính đúng phân phối mô hình tám bit.
- `rawFromSeed` cung cấp fixture tái lập theo seed/ngày và kiểm tra việc thêm công việc trang trí không đổi băng. Không dùng nó để chứng minh các bit độc lập, độ đồng đều lý tưởng hay bảo mật.

Hàm `summarize` nhận các kết quả nội bộ do `run` tạo, không phải bộ nhập telemetry tùy ý từ người dùng. `exactStudy` giới hạn tối đa 12 ngày để tránh tăng số tổ hợp ngoài dự kiến. Các giới hạn kích thước và cấu hình là hợp đồng học tập, không phải tối ưu đã đo trong engine.

```javascript
"use strict";
const assert = require("node:assert/strict");
const VERSION = "garden-weather-v1";
const POLICY_IDS = ["steady", "sensitive", "history", "forecast"];
let checks = 0;
function ok(condition, message) {
  checks += 1;
  assert.ok(condition, message);
}
function equal(actual, expected) {
  checks += 1;
  assert.deepEqual(actual, expected);
}
function rejects(fn) {
  checks += 1;
  assert.throws(fn);
}
function integer(value, min, max, name) {
  if (!Number.isSafeInteger(value) || value < min || value > max) {
    throw new TypeError(name + " outside contract");
  }
}
function validateRaw(raw) {
  if (!Array.isArray(raw) || raw.length < 1 || raw.length > 256 ||
      Array.from(raw).some(x => typeof x !== "boolean")) {
    throw new TypeError("raw must contain 1..256 booleans");
  }
}
function validateCap(cap) {
  if (cap !== null) integer(cap, 0, 32, "cap");
}
function mix32(value) {
  let x = value >>> 0;
  x = Math.imul(x ^ (x >>> 16), 0x7feb352d);
  x = Math.imul(x ^ (x >>> 15), 0x846ca68b);
  return (x ^ (x >>> 16)) >>> 0;
}
function rawFromSeed(seed, days) {
  integer(seed, 0, 0xffffffff, "seed");
  integer(days, 1, 256, "days");
  // Address = seed and logical day; no shared mutable RNG.
  // Toy deterministic mixer, NOT a statistically certified PRNG.
  return Object.freeze(Array.from({length: days}, (_, day) =>
    mix32((seed + Math.imul(day + 1, 0x9e3779b9)) >>> 0)
      < 0x80000000));
}
function weatherOf(raw, cap) {
  validateRaw(raw);
  validateCap(cap);
  let dryRun = 0;
  return Object.freeze(raw.map((rawRain, day) => {
    const forced = cap !== null && dryRun >= cap;
    const rain = forced || rawRain;
    const before = dryRun;
    dryRun = rain ? 0 : dryRun + 1;
    return Object.freeze({
      day, rawRain, rain, cause: forced ? "CAP" : "RAW",
      before, after: dryRun
    });
  }));
}
function decide(id, observation) {
  if (id === "steady") return "steady";
  if (id === "sensitive") return "sensitive";
  if (id === "history") {
    return observation.previousDryRun >= 1 && observation.water > 0
      ? "covered" : "sensitive";
  }
  if (id === "forecast") {
    if (observation.hint === "R") return "sensitive";
    if (observation.hint === "D" && observation.water > 0) return "covered";
    return "steady";
  }
  throw new TypeError("unknown policy");
}
const PAYOFF = Object.freeze({
  steady: Object.freeze({dry: 4, rain: 6, cost: 0}),
  sensitive: Object.freeze({dry: 1, rain: 9, cost: 0}),
  covered: Object.freeze({dry: 5, rain: 8, cost: 1})
});
function run(raw, options = {}) {
  validateRaw(raw);
  const {
    cap = null, policy = "steady", water: initialWater = 2,
    reveal = false
  } = options;
  validateCap(cap);
  if (!POLICY_IDS.includes(policy)) throw new TypeError("policy");
  integer(initialWater, 0, 256, "water");
  if (typeof reveal !== "boolean") throw new TypeError("reveal");
  const weather = weatherOf(raw, cap);
  let water = initialWater, total = 0, lowDays = 0;
  const rows = weather.map(w => {
    const observation = Object.freeze({
      day: w.day,
      previousDryRun: w.before,
      water,
      hint: reveal ? (w.rain ? "R" : "D") : "?"
    });
    const action = decide(policy, observation);
    const rule = PAYOFF[action];
    if (!rule || rule.cost > water) throw new Error("illegal action");
    const used = rule.cost;
    const growth = w.rain ? rule.rain : rule.dry;
    water -= used;
    total += growth;
    if (growth < 3) lowDays += 1;
    return Object.freeze({
      day: w.day, hint: observation.hint, action,
      weather: w.rain ? "R" : "D", cause: w.cause,
      growth, water
    });
  });
  return Object.freeze({
    version: VERSION, policy, cap, reveal,
    total, lowDays, waterUsed: initialWater - water,
    maxDry: Math.max(...weather.map(w => w.after)),
    rows: Object.freeze(rows)
  });
}
function rawForMask(mask, days) {
  integer(days, 1, 16, "enumeration days");
  integer(mask, 0, 2 ** days - 1, "mask");
  return Object.freeze(Array.from({length: days}, (_, day) =>
    ((mask >>> day) & 1) === 1));
}
function summarize(results) {
  if (!Array.isArray(results) || results.length === 0) {
    throw new TypeError("nonempty results");
  }
  const n = results.length;
  const mean = results.reduce((a, x) => a + x.total, 0) / n;
  const variance = results.reduce((a, x) => a + (x.total - mean) ** 2, 0) / n;
  return Object.freeze({
    n, mean, variance,
    below32: results.filter(x => x.total < 32).length,
    atLeast48: results.filter(x => x.total >= 48).length,
    worstTotal: Math.min(...results.map(x => x.total)),
    maxDry: Math.max(...results.map(x => x.maxDry))
  });
}
function exactStudy(days, options) {
  integer(days, 1, 12, "exact-study days");
  return summarize(Array.from({length: 2 ** days}, (_, mask) =>
    run(rawForMask(mask, days), options)));
}
function maxDryOfText(text) {
  let now = 0, max = 0;
  for (const x of text) {
    if (x !== "R" && x !== "D") throw new TypeError("weather text");
    now = x === "D" ? now + 1 : 0;
    max = Math.max(max, now);
  }
  return max;
}
function pairedTotals(rawCases, a, b) {
  if (!Array.isArray(rawCases) || rawCases.length === 0) {
    throw new TypeError("nonempty case set");
  }
  return Object.freeze(rawCases.map(raw =>
    run(raw, b).total - run(raw, a).total));
}
const fixture = Object.freeze(
  [false, false, false, false, true, false, false, true]);
const fixtureBefore = JSON.stringify(fixture);
const fixtureOutput = {};
for (const cap of [null, 2]) {
  const label = cap === null ? "iidTape" : "cap2";
  fixtureOutput[label] = {};
  for (const policy of POLICY_IDS) {
    fixtureOutput[label][policy] = run(fixture,
      {cap, policy, reveal: true}).total;
  }
}
equal(fixtureOutput, {
  iidTape: {steady: 36, sensitive: 24, history: 32, forecast: 44},
  cap2: {steady: 38, sensitive: 32, history: 35, forecast: 49}
});
equal(JSON.stringify(fixture), fixtureBefore);
equal(weatherOf(fixture, 2).map(w => w.rain ? "R" : "D").join(""),
  "DDRDRDDR");
equal(run(fixture, {policy:"forecast", reveal:false}).total, 36);
equal(run(fixture, {policy:"forecast", reveal:false}).waterUsed, 0);
equal(run(fixture, {policy:"forecast", reveal:true, water:0}).total, 42);
equal(maxDryOfText("RRDDDDRR"), 4); // Two legal 2R/2D bags.

const iidSteady = exactStudy(8, {policy:"steady"});
const iidSensitive = exactStudy(8, {policy:"sensitive"});
const iidForecast = exactStudy(8, {policy:"forecast", reveal:true});
equal(iidSteady, {
  n:256, mean:40, variance:8, below32:0, atLeast48:1,
  worstTotal:32, maxDry:8
});
equal(iidSensitive, {
  n:256, mean:40, variance:128, below32:37, atLeast48:93,
  worstTotal:8, maxDry:8
});
equal(iidForecast.mean, 53.9609375);

for (let mask = 0; mask < 256; mask += 1) {
  const raw = rawForMask(mask, 8);
  const original = JSON.stringify(raw);
  for (const cap of [null, 0, 1, 2, 3]) {
    const weather = weatherOf(raw, cap);
    equal(weather.length, raw.length);
    for (const w of weather) {
      equal(w.rawRain, raw[w.day]);
      equal(w.rain, w.cause === "CAP" || w.rawRain);
      equal(w.after, w.rain ? 0 : w.before + 1);
      if (cap !== null) ok(w.after <= cap, "streak cap");
    }
    const baselineWeather = weather.map(x => x.rain);
    for (const policy of POLICY_IDS) {
      for (const reveal of [false, true]) {
        const result = run(raw, {cap, policy, reveal, water:2});
        equal(result.rows.map(x => x.weather === "R"), baselineWeather);
        equal(result.total, result.rows.reduce((a, r) => a + r.growth, 0));
        equal(result.waterUsed,
          result.rows.filter(r => r.action === "covered").length);
        ok(result.waterUsed >= 0 && result.waterUsed <= 2, "water budget");
        ok(result.rows.every(r => r.water >= 0), "no negative water");
        if (policy === "forecast" && !reveal) {
          equal(result.rows.map(r => r.action), Array(8).fill("steady"));
        }
      }
    }
  }
  equal(JSON.stringify(raw), original);
}
for (let seed = 0; seed < 64; seed += 1) {
  const raw = rawFromSeed(seed, 64);
  equal(raw, rawFromSeed(seed, 64));
  equal(raw.slice(0, 8), rawFromSeed(seed, 8));
  const noisyDecor = Array.from({length:137}, (_, i) => mix32(i ^ seed));
  ok(noisyDecor.length === 137, "unused decoration work");
  equal(raw, rawFromSeed(seed, 64));
  equal(run(raw, {cap:2, policy:"history"}),
    run(raw, {cap:2, policy:"history"}));
}
for (const bad of [[], [0], ["R"], [true, null],
  Array(257).fill(false), Array(2)]) rejects(() => run(bad));
for (const cap of [-1, 1.5, NaN, 33, "2"]) {
  rejects(() => run(fixture, {cap}));
}
for (const water of [-1, 0.5, NaN, 257]) {
  rejects(() => run(fixture, {water}));
}
rejects(() => run(fixture, {policy:"secretly-perfect"}));
rejects(() => run(fixture, {reveal:1}));
rejects(() => rawFromSeed(-1, 8));
rejects(() => exactStudy(13, {}));
rejects(() => pairedTotals([], {}, {}));
const allCases = Array.from({length:256}, (_, i) => rawForMask(i, 8));
const delta = pairedTotals(allCases,
  {policy:"steady"}, {policy:"sensitive"});
equal(delta.reduce((a, x) => a + x, 0), 0);
equal(run(Array(8).fill(false), {cap:2, policy:"steady"}).maxDry, 2);
equal(run(Array(8).fill(false), {cap:0, policy:"steady"}).total, 48);

const output = {
  version: VERSION, checks, fixture: fixtureOutput,
  exact8: {
    iidSteady, iidSensitive,
    cappedSteady: exactStudy(8, {policy:"steady", cap:2}),
    forecastMean: iidForecast.mean
  }
};
console.log(JSON.stringify(output, null, 2));
```

## 10. Đọc đầu ra và kiểm tra điều đã thực sự được chứng minh

### 10.1. Các giá trị cần khớp

Bản mã trên hoàn tất **93.281 kiểm tra** và in các kết quả chính sau. Tên `iidTape` trong fixture chỉ chỉ chế độ không chặn; bản fixture cố định tự nó không phải một mẫu ngẫu nhiên hay chứng minh độc lập.

```json
{
  "version": "garden-weather-v1",
  "checks": 93281,
  "fixture": {
    "iidTape": {
      "steady": 36,
      "sensitive": 24,
      "history": 32,
      "forecast": 44
    },
    "cap2": {
      "steady": 38,
      "sensitive": 32,
      "history": 35,
      "forecast": 49
    }
  },
  "exact8": {
    "iidSteady": {
      "n": 256,
      "mean": 40,
      "variance": 8,
      "below32": 0,
      "atLeast48": 1,
      "worstTotal": 32,
      "maxDry": 8
    },
    "iidSensitive": {
      "n": 256,
      "mean": 40,
      "variance": 128,
      "below32": 37,
      "atLeast48": 93,
      "worstTotal": 8,
      "maxDry": 8
    },
    "cappedSteady": {
      "n": 256,
      "mean": 40.9375,
      "variance": 4.71484375,
      "below32": 0,
      "atLeast48": 1,
      "worstTotal": 36,
      "maxDry": 2
    },
    "forecastMean": 53.9609375
  }
}
```

Dấu chấm trong JSON là dấu thập phân; các số như 93.281 trong văn xuôi dùng cách viết hàng nghìn tiếng Việt. `below32` và `atLeast48` là **số trường hợp**, không phải phần trăm. Chia cho `n = 256` mới ra xác suất của mô hình đã gán trọng số.

Phương sai dùng mẫu số `n` vì đang tính đúng đại lượng của phân phối hữu hạn được vét cạn. Đây không phải ví dụ ước lượng phương sai tổng thể từ một mẫu người chơi; không đổi sang `n − 1` rồi gọi kết quả là “chính xác hơn” cho câu hỏi này.

### 10.2. Vì sao forecastMean cao hơn?

Không dự báo, cây ổn định cho trung bình tám ngày là 40. Có dự báo chính xác nhưng không nước, chính sách chọn tăng trưởng 4 ở ngày khô và 9 ở ngày mưa, nên trung bình là 52.

Mỗi ngày khô dùng che phủ thay ổn định cho thêm một tăng trưởng, nhưng chỉ có hai nước. Nếu `D` là số ngày khô, phần cộng thêm là `min(D, 2)`. Trên tám ngày độc lập 50/50:

$$
E[\min(D,2)] =
2 - \frac{2+8}{256}
= 1{,}9609375
$$

Do đó trung bình là `52 + 1,9609375 = 53,9609375`.

Điểm khác biệt này đến từ việc cấp thông tin đúng trước quyết định và ngân sách che phủ, không phải một bằng chứng rằng dự báo nhiễu bất kỳ đều cho mức cải thiện tương tự. Trong mô hình, nước chỉ có một công dụng và không có chi phí cơ hội cuối phiên; thay giả định đó phải tính lại.

### 10.3. Tại sao fixture không đủ?

Băng fixture có sáu ngày khô khi không chặn. Nó làm lựa chọn nhạy thời tiết trông rất yếu. Nếu chỉ chọn băng nhiều mưa, kết luận có thể đảo ngược.

Fixture bắt lỗi số học và thứ tự. Vét cạn trả lời các câu xác suất trong một mô hình nhỏ. Thử engine kiểm tra hợp đồng update/render/input. Quan sát người thật kiểm tra họ có thấy, hiểu và sử dụng lựa chọn hay không. Mỗi loại bằng chứng có vai trò riêng.

Không lấy số assertion làm thước đo chất lượng trải nghiệm. Hàng chục nghìn assertion ở đây chủ yếu do lặp một nhóm bất biến qua nhiều băng, chính sách và cấu hình. Một assertion có kết quả tay tại ngưỡng `dryRun = cap` vẫn có thể bắt một lỗi thiết kế quan trọng hơn nhiều lần tái chạy cùng đầu vào.

### 10.4. Những điều chương trình chưa kiểm tra

- Người chơi có nhận ra dự báo không.
- Nút che phủ có bị mờ khó đọc hoặc bị khóa không đúng lúc không.
- Người chơi muốn tối đa tổng hay muốn tránh một ngày quá thấp.
- Lựa chọn có gây mệt mỏi vì phải làm lại mỗi ngày không.
- Cảm giác của các nhóm người chơi với hỗ trợ khác nhau.
- Chất lượng thống kê của hàm trộn toy theo các bộ kiểm định chuyên dụng.
- Khả năng chống sửa seed, bảo mật mạng hoặc công bằng của bảng xếp hạng.
- Tính đúng của lưu/khôi phục giữa ngày trên nền tảng thật.
- Hiệu năng CPU/GPU, khả năng mở rộng số ngày, hay độ trễ giao diện.
- Tính đúng khi thời tiết và hành động tác động qua lại ngoài giả định đã nêu.

Cần ghi những giới hạn này cùng kết quả, không chỉ trong ghi chú mà người đọc khó tìm.

## 11. Tích hợp vào vòng lặp trò chơi mà không đổi luật ngầm

### 11.1. Một nơi sở hữu ngày và kết quả

Bộ mô phỏng hoặc game session sở hữu `dayIndex`, luật thời tiết và nước. Giao diện chỉ gửi yêu cầu chọn hành động cho đúng ngày. Nút bấm hai lần không nên tạo hai kết quả.

Một yêu cầu có thể gồm `sessionId`, `dayIndex`, `choiceRevision` và `actionId`. Khi xử lý:

1. Xác minh phiên và ngày vẫn hiện hành.
2. Kiểm tra ngày chưa khóa.
3. Kiểm tra hành động thuộc tập hợp hợp lệ.
4. Kiểm tra đủ nước theo trạng thái hiện tại.
5. Chốt hành động, tài nguyên và kết quả trong cùng bước mô hình.
6. Trả trạng thái đã xác nhận để HUD dựng lại.

Đây là hợp đồng mô hình, không phải một mô tả triển khai mạng đã hoàn chỉnh. Với nhiều người chơi, quyền chốt trạng thái và xác thực yêu cầu cần được thiết kế thêm ở nơi có thẩm quyền. Không coi seed phía client là nguồn xác thực.

### 11.2. Update hình ảnh không được tiêu mẫu gameplay

Những thao tác sau không nên làm thời tiết đổi:

- Đổi độ phân giải.
- Bật/tắt chuyển động lá.
- Mở đóng bảng giải thích.
- Tăng frame rate.
- Chuyển ngôn ngữ.
- Giao diện dựng lại khi đổi cỡ chữ.
- Phát lại hiệu ứng tăng trưởng.

Nếu một hiệu ứng cần biến thiên riêng, dùng kênh trang trí riêng hoặc dữ liệu đã chốt. Hệ thống hiệu ứng không gọi chung RNG gameplay trong lúc render.

[Godot mô tả các instance RandomNumberGenerator có seed/state riêng](https://docs.godotengine.org/en/stable/tutorials/math/random_number_generation.html). Khi dùng engine đó, cần khóa phiên bản dự án và lưu những gì API thực sự hỗ trợ. [Tài liệu lớp cũng lưu ý thuật toán bên dưới là chi tiết cài đặt](https://docs.godotengine.org/en/stable/classes/class_randomnumbergenerator.html); không hứa seed của mọi bản engine sẽ sinh cùng thế giới mãi mãi.

### 11.3. Tạm dừng và khôi phục có chính sách

Ngày logic không tự tiến chỉ vì thời gian thực đã qua lúc người chơi mở tùy chọn. Nếu trò chơi chủ ý có lịch thời gian thực, đó là một hệ thống khác với mô hình theo lượt ở đây.

Khi tải lại một phiên:

- Trạng thái đang chọn phải khôi phục đúng thông tin đã công bố.
- Trạng thái đã chốt không được nhận thêm một lựa chọn.
- Kết quả đã áp dụng không được cộng lại vì hoạt ảnh phát lại.
- Nước không được phục hồi chỉ vì UI quên đánh dấu đã tiêu.
- Bộ đếm chuỗi không được đặt về không trừ khi bắt đầu một phiên mới theo luật.

Không nên lưu chỉ `seed` khi còn có luật chặn, tài nguyên và hành động đang chờ. Có thể tái dựng từ nhật ký bất biến nếu đã chứng minh nhật ký đủ và phiên bản tương thích; nếu không, lưu snapshot có schema và kiểm tra nhất quán.

### 11.4. Ghi vé tái lập, không ghi một con số thiếu ngữ cảnh

Một báo cáo lỗi tối thiểu cho mô hình này nên có:

| Dữ kiện | Lý do |
|---|---|
| Phiên bản mô hình và bảng tăng trưởng | Cùng thời tiết nhưng bảng khác cho điểm khác |
| Seed hoặc băng thô chính xác | Đầu vào để tái chạy |
| Thuật toán lấy mẫu và phiên bản | Seed không tự mô tả thuật toán |
| Số ngày và chỉ số ngày gây lỗi | Tránh so phiên dài ngắn khác nhau |
| Giới hạn chuỗi và trạng thái trước ngày | Kết quả phụ thuộc lịch sử |
| Nước đầu phiên và hành động đã chốt | Tái tạo tính hợp lệ tài nguyên |
| Chế độ dự báo và thông tin thực sự được cấp | Tránh chính sách dùng thông tin không có |
| Đầu ra mong đợi và thực tế | Phân biệt lỗi code với bất đồng về luật |

Trong bài, `rawFromSeed` chỉ phục vụ fixture; lưu một băng tối đa 256 bit là đủ rẻ cho kiểm thử. Trong sản phẩm lớn cần xem chính sách kích thước, riêng tư và vòng đời nhật ký; không mặc định thu toàn bộ thao tác cá nhân.

### 11.5. Không dùng Math.random như API replay được seed

Trong JavaScript chuẩn, `Math.random` không cung cấp tham số seed do người dùng thiết lập. Điều đó khác với các API engine có seed/state công khai. Không thể thêm một trường `seed: 42` vào log rồi tin rằng mọi lời gọi `Math.random` sẽ tái lập.

[Đặc tả ECMAScript mô tả Math.random](https://tc39.es/ecma262/multipage/numbers-and-dates.html#sec-math.random); mã học tập cố tình không dùng nó. Phép nhân 32 bit của hàm trộn dùng [Math.imul theo đặc tả](https://tc39.es/ecma262/multipage/numbers-and-dates.html#sec-math.imul), tránh nhầm với phép nhân số thực rồi tự cắt tùy tiện.

Điều này chỉ bảo vệ hợp đồng tái lập của ví dụ. Hàm trộn 32 bit không là công cụ bảo mật, không đảm bảo không va chạm cho mọi cặp seed/ngày, cũng không chứng minh các dòng mẫu độc lập thống kê.

## 12. Đo quyền kiểm soát bằng câu hỏi đúng

### 12.1. Tách câu hỏi về luật khỏi câu hỏi về nhận thức

Có thể kiểm tra bằng mã:

- Một hành động có tác động tới phân phối kết quả không.
- Ngân sách có bị vượt không.
- Dự báo có xuất hiện trong observation hay không.
- Thêm công việc trang trí có đổi băng không.
- Giới hạn chuỗi có được giữ trong mô hình không.
- Các kết quả có đạt điều kiện toán học công bố không.

Cần xem trong build và với người chơi:

- Người chơi có đọc đúng thời điểm khóa hành động không.
- Họ hiểu “che phủ” là hành động thay thế hay phần cộng thêm.
- Họ có nhận thấy số nước thay đổi sau xác nhận không.
- Thất bại có chỉ ra được lựa chọn để cải thiện không.
- Họ có chọn đường ổn định vì nhu cầu thật hay vì không hiểu đường còn lại.
- Các tín hiệu có hoạt động khi tắt âm thanh, giảm chuyển động hoặc đổi cỡ chữ không.

Một thuộc tính như “dự báo nằm trong object” không chứng minh nó đã được vẽ, nhìn thấy hay hiểu. Một bài thử đơn lẻ cũng không chứng minh mọi nhóm người đều hiểu được.

### 12.2. Mẫu quan sát nhỏ, tự nguyện

Một bài thử phù hợp có thể cho người tham gia chơi một màn ngắn, nói trước quyền dừng và không gán nhãn họ “thiếu kỹ năng” vì chọn phương án ít biến thiên.

Ví dụ câu hỏi:

1. Trước ngày này, bạn nghĩ trời sẽ ra sao?
2. Bạn còn bao nhiêu nước và che phủ sẽ tiêu bao nhiêu?
3. Vì sao bạn chọn cây đó?
4. Kết quả vừa rồi có khớp điều bạn hiểu về luật không?
5. Bạn muốn thay đổi quyết định ở điểm nào?

Ghi riêng lời quan sát và diễn giải của người nghiên cứu. “Người chơi chọn steady bốn ngày” không tự suy ra “họ không hiểu ngẫu nhiên”. Có thể họ đang ưu tiên tránh một ngày dưới ngưỡng mà nhà thiết kế chưa hỏi.

Không có người tham gia thật nào được tuyển hay thử trong bài này. Đoạn này là quy trình người học có thể chuẩn bị dưới sự đồng ý phù hợp, không phải báo cáo đã thực hiện.

### 12.3. Chỉ số cần mẫu số và bối cảnh

Tỷ lệ dùng che phủ nên nói rõ trên:

- Mọi ngày.
- Chỉ ngày còn nước.
- Chỉ ngày có dự báo khô.
- Chỉ ngày mà che phủ thay đổi việc đạt ngưỡng.

Bốn mẫu số trả lời bốn câu khác nhau. Nếu gộp mọi ngày sau khi nước đã hết vào mẫu số “người chơi không dùng công cụ”, sẽ tạo ra kết luận sai về mức hấp dẫn của công cụ.

Tương tự, “tỷ lệ hoàn thành cao hơn” cần giữ cùng mục tiêu, độ dài, nhóm kinh nghiệm, cài đặt hỗ trợ và điều kiện thoát. Không xóa những phiên dừng sớm khỏi mẫu số mà không giải thích chúng được phân loại thế nào.

## 13. Lỗi thường gặp và cách sửa

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra hoặc sửa |
|---|---|---|
| Hai cây có trung bình bằng nhau nên được tuyên bố cân bằng | Chỉ đo kỳ vọng | Thêm phương sai, ngưỡng dưới 32 và từ 48 trở lên; xem mục tiêu thực |
| Chạm cap rồi vẫn có ba ngày khô | Kiểm tra bộ đếm sau khi đã thêm ngày khô | Kiểm tra trước ngày; thêm băng toàn khô và giá trị cap 0/1/2 |
| “50% mưa” nhưng sau bật chặn thấy mưa nhiều hơn | Chặn chuỗi thay phân phối | Tính lại tỷ lệ dài hạn và kỳ vọng cửa sổ hữu hạn, cập nhật lời mô tả |
| Hai túi đúng thành phần nhưng có chuỗi khô dài | Bỏ qua biên túi | Thêm fixture RRDD nối DDRR; kiểm tra cả chuỗi |
| Chọn nhạy sau hai ngày khô vì “sắp tới mưa” trong chế độ độc lập | Nhầm độc lập với cơ chế bù lịch sử | Hiện đúng luật; tách kiểm thử độc lập và cap |
| Bản sửa đồ họa đổi thời tiết | RNG chung bị tiêu thêm | Đánh địa chỉ theo ngày hoặc tách state; kiểm thử bật/tắt trang trí |
| Dự báo làm chính sách mạnh dù đã tắt | Rò rỉ băng tương lai qua dữ liệu chính sách | Chỉ cấp observation hợp lệ; kiểm thử forecast với reveal false |
| Dùng nước hai lần hoặc âm | Commit tài nguyên phân tán | Một nơi xác nhận hành động/ngày; kiểm thử đếm covered bằng waterUsed |
| Bảng thống kê đổi khi đổi thứ tự chạy chính sách | Chính sách sửa mảng đầu vào | Đóng băng/bản sao đúng tầng; so fingerprint trước/sau |
| Mọi băng cuối sau cap được gán trọng số bằng nhau | Khử trùng làm mất xác suất đường vào | Liệt kê băng thô và giữ bội số của băng cuối |
| Tải lại menu đặt lại chuỗi khô | Lẫn state phiên với state UI | State thời tiết do session sở hữu; UI chỉ đọc |
| Một seed được gọi là bằng chứng không có đuôi xấu | Chọn mẫu sau khi xem kết quả | Tách fixture, corpus hồi quy, seed bổ sung và trường hợp biên |
| Số assertion lớn được gọi là chứng nhận công bằng | Nhầm kiểm tra mô hình với hiểu biết người chơi | Ghi phạm vi và kế hoạch kiểm tra build/người thật riêng |
| Thêm nút che phủ nhưng người chơi không có cơ hội đọc | Thông tin đến sau thời điểm khóa | Kiểm tra timeline và phản hồi, không vội tăng lợi ích số học |
| Lấy lại mẫu trong vòng lặp tới khi đúng cap | Không có cận số lần thử và phân phối không rõ | Dùng chuyển trạng thái trực tiếp hoặc thuật toán có cận, kiểm tra luật thật |
| Áp công thức phương sai độc lập cho thời tiết có cap | Bỏ tương quan giữa các ngày | Dùng quy hoạch trạng thái hoặc liệt kê đúng quá trình |
| Phiên bản engine mới không replay cùng seed | Chưa ghi thuật toán/phiên bản | Khóa dependency, lưu băng/ticket đủ dữ kiện và có chính sách tương thích |
| Nói hỗ trợ chỉ thay cảm giác | Bỏ qua thay đổi kết quả hoặc thông tin | Nêu chính xác hỗ trợ đổi luật nào; tách cấu hình khi so sánh |

Các bản sửa trên nên có một fixture chứng minh đã sửa đúng và một ca bảo vệ phần không được đổi. Ví dụ sửa nhánh cap không được làm nước tự tăng, còn tách RNG trang trí không được làm dữ liệu dự báo rò rỉ thêm.

## 14. Bài thực hành

Mỗi bài có đủ dữ kiện riêng. Không cộng dồn thay đổi giữa các bài trừ khi đề yêu cầu. Giữ đáp án đóng lại trong lúc làm.

### Bài 1 — Cùng bảng cây, khác khí hậu

Giữ bảng tăng trưởng: steady nhận 4 khi khô, 6 khi mưa; sensitive nhận 1 khi khô, 9 khi mưa. Không nước, không cap, các ngày độc lập.

1. Với xác suất mưa `p = 0,25`, tính kỳ vọng và phương sai tăng trưởng một ngày của hai cây.
2. Tính xác suất ba ngày khô trong một cửa sổ ba ngày xác định.
3. Tìm `p` làm hai kỳ vọng bằng nhau.
4. Nêu một điều chưa thể kết luận về cảm giác người chơi từ các con số đó.

### Bài 2 — Hai cách “giảm xui” không tương đương

Xét hai thiết kế riêng:

- Thiết kế A xáo các túi 2R/2D, không kiểm soát nối túi.
- Thiết kế B dùng mưa thô độc lập xác suất 1/2, ép mưa sau tối đa hai ngày khô.

1. Cho một cặp túi A hợp lệ tạo bốn ngày khô liền.
2. Tính tỷ lệ mưa dài hạn của B.
3. Tính tăng trưởng trung bình dài hạn mỗi ngày của steady trong B.
4. Có được lấy trung bình đó nhân tám để thay số chính xác từ `exactStudy` bắt đầu `dryRun = 0` không? Giải thích.

### Bài 3 — Theo từng bước, không đoán từ tổng

Bắt đầu mới với băng thô `D D D D R D D R`, cap 2 và hai nước. Dùng chính sách history đúng mô tả mục 8.

1. Ghi thời tiết cuối.
2. Ghi tám giá trị tăng trưởng theo thứ tự ngày.
3. Xác định ngày nào tiêu nước; vì sao có một lần che phủ vào ngày mưa?
4. Chạy forecast với dự báo tắt và hai nước: tổng, số nước đã dùng là gì?
5. Chạy forecast có dự báo chính xác nhưng không nước: tổng là gì?

### Bài 4 — Dự báo không hoàn hảo

Không cap, không che phủ và không nước. Thời tiết thật độc lập có mưa xác suất 1/2.

Dự báo có độ đúng đối xứng `q = 0,75`: nếu thực tế mưa, nó nói mưa xác suất q; nếu thực tế khô, nó nói khô xác suất q. Người chơi chọn sensitive khi dự báo mưa, steady khi dự báo khô.

1. Lập bốn xác suất đồng thời thực tế/dự báo.
2. Tính kỳ vọng tăng trưởng một ngày của chính sách đó.
3. Tính dạng kỳ vọng theo q và đối chiếu tại q = 1/2.
4. Giải thích vì sao không được đưa kết quả `forecastMean` của chương trình chính vào thiết kế dự báo này.

### Bài 5 — Một bảng trung bình, hai mục tiêu

Dùng đủ 256 băng tám ngày độc lập 50/50, không cap, không nước, một cây cố định suốt phiên.

1. Xác suất sensitive có tổng dưới 32 là bao nhiêu?
2. Xác suất sensitive đạt từ 48 trở lên là bao nhiêu?
3. So hai xác suất đó với steady.
4. Viết hai câu tư vấn thiết kế khác nhau: một câu cho nhiệm vụ bắt buộc cần ổn định, một câu cho thử thách điểm cao tùy chọn. Không tuyên bố cây nào tốt hơn cho mọi người.

### Bài 6 — Hồi quy và dữ liệu tái lập

Một bản sửa giao diện thêm 137 lần chọn màu lá; một bản sửa tải lại menu vô tình đặt `dryRun` về không.

1. Viết tiêu chí hồi quy để lần chọn màu không đổi thời tiết, điểm và nước của cùng phiên.
2. Với tám bit thô đều khô và cap 2, cho chuỗi cuối đúng.
3. Nếu reset bộ đếm mỗi ngày, chuỗi cuối sai sẽ là gì?
4. Khi khôi phục trước ngày 2 sau hai ngày khô đã xác nhận, ngày tiếp phải ra sao?
5. Liệt kê ít nhất năm dữ kiện ngoài seed cần có để tái lập một báo cáo. Nêu rõ giới hạn của kiểm thử so bằng seed.

<details>
<summary>Đáp án và hướng đối chiếu sáu bài tập</summary>

### Đáp án bài 1

Với `p = 1/4`:

- Steady: `E = 4 + 2/4 = 4,5`; phương sai `(6−4)² × (1/4) × (3/4) = 0,75`.
- Sensitive: `E = 1 + 8/4 = 3`; phương sai `(9−1)² × (1/4) × (3/4) = 12`.
- Ba ngày khô ở cửa sổ xác định có xác suất `(3/4)³ = 27/64 = 0,421875`.
- Hai kỳ vọng bằng nhau khi `6p − 3 = 0`, tức `p = 1/2`.

Chưa thể kết luận người chơi thích cây nào hoặc họ cảm thấy công bằng ra sao. Mục tiêu, chi phí thất bại, thông tin và mức hiểu luật chưa có trong phép tính.

### Đáp án bài 2

A có thể ghép `RRDD | DDRR`, tạo chuỗi bốn khô. Đây không phải lỗi xáo túi.

B có khoảng cách giữa hai mưa kỳ vọng `1 + 1/2 + 1/4 = 7/4`, nên tỷ lệ mưa dài hạn `4/7`. Steady có trung bình dài hạn `4 + 2 × 4/7 = 36/7 ≈ 5,142857`.

Không thay trung bình hữu hạn bằng giới hạn dài hạn. Với khởi đầu dryRun bằng không và tám ngày, mã cho tổng trung bình `40,9375`; `8 × 36/7 ≈ 41,142857` trả lời một phép tính khác. Đừng làm tròn một trong hai để giấu khác biệt.

### Đáp án bài 3

Thời tiết cuối là `D D R D R D D R`. History cho dãy tăng trưởng:

`1, 5, 8, 1, 9, 1, 1, 9`

Tổng là 35. Nó tiêu nước ngày 1 và 2 tính từ 0. Trước ngày 2 có hai khô, nên cap ép mưa; history chỉ xét “trước đó có chuỗi khô và còn nước”, vẫn chọn covered. Nó không có nhánh tận dụng sự chắc chắn từ cap.

Forecast không được dự báo chọn steady mỗi ngày: tổng 38, tiêu 0 nước. Forecast được dự báo đúng nhưng nước 0 cho năm ngày khô × 4 cộng ba ngày mưa × 9, bằng 47.

### Đáp án bài 4

Bảng đồng thời:

| Thực tế | Dự báo | Xác suất | Hành động | Tăng trưởng |
|---|---|---:|---|---:|
| R | R | 3/8 | sensitive | 9 |
| R | D | 1/8 | steady | 6 |
| D | R | 1/8 | sensitive | 1 |
| D | D | 3/8 | steady | 4 |

Kỳ vọng bằng `27/8 + 6/8 + 1/8 + 12/8 = 46/8 = 5,75`.

Theo q, giá trị là `3,5 + 3q`. Tại q bằng 1/2, kỳ vọng bằng 5; tín hiệu không mang thêm thông tin trong mô hình đối xứng này. Tại q bằng 1, kỳ vọng bằng 6,5.

Chương trình chính bật dự báo chính xác, có thể dùng hai nước và báo tổng tám ngày, còn bài này dự báo nhiễu, không nước và hỏi một ngày. Khác cả thông tin, nguồn lực và đơn vị tổng hợp nên không dùng chung con số.

### Đáp án bài 5

Gọi R là số ngày mưa:

- Sensitive có tổng `8 + 8R`.
- Dưới 32 tương ứng `R ≤ 2`, có `1 + 8 + 28 = 37` băng, xác suất `37/256 = 14,453125%`.
- Từ 48 trở lên tương ứng `R ≥ 5`, có `56 + 28 + 8 + 1 = 93` băng, xác suất `93/256 = 36,328125%`.
- Steady có tổng `32 + 2R`, không bao giờ dưới 32; từ 48 trở lên chỉ khi mưa cả tám ngày, xác suất `1/256 = 0,390625%`.

Với nhiệm vụ bắt buộc, hãy kiểm tra lựa chọn ổn định và chi phí thử lại, đừng để tiến trình bắt buộc phụ thuộc vào một đuôi hiếm. Với thử thách điểm cao tùy chọn, biến thiên lớn có thể tạo một mục tiêu khác, nhưng cần nêu rõ không đảm bảo thành công và tránh phạt người không muốn tham gia. Đây là hướng thiết kế để kiểm tra tiếp, không phải kết quả khảo sát sở thích.

### Đáp án bài 6

So băng thời tiết và kết quả chuẩn hóa trước/sau bản sửa trên cùng phiên bản mô hình, raw/seed, cap, nước, chính sách và chế độ dự báo. Thay số lần trang trí không được thay các giá trị gameplay. So từng ngày để tìm chỗ sai, không chỉ tổng cuối.

Với băng toàn khô, cap 2 cho `D D R D D R D D`. Reset mỗi ngày cho `D D D D D D D D` và phá hợp đồng. Khôi phục đúng trước ngày 2 với dryRun bằng 2 phải cho mưa; mở menu không tạo một phiên mới.

Ngoài seed, cần thuật toán/phiên bản, số ngày, cap, state chuỗi trước ngày, nước, hành động/nhật ký, chính sách và dữ liệu dự báo thực được cấp. Cùng seed không đủ nếu thuật toán hoặc thứ tự gọi đổi; hàm toy trong bài không hứa tương thích với RNG engine.

</details>

## 15. Câu hỏi tự kiểm tra

1. Vì sao hai cây cùng trung bình 5 vẫn có thể phù hợp hai mục tiêu khác nhau?
2. Trong mô hình độc lập, hai ngày khô có làm mưa ngày sau dễ hơn không?
3. Nhánh cap có thể kích hoạt dù bit thô vốn đã là mưa không?
4. Tại sao không khử trùng các băng cuối sau cap rồi lấy trung bình đều?
5. Một chính sách có quyền đọc dryRun trước ngày và dự báo hiện tại có đang được đọc toàn bộ tương lai không?
6. Tại sao ghép cặp cùng seed không đủ nếu hành động thay số lần lấy mẫu?
7. Kiểm thử reveal false cần bảo vệ điều gì ngoài việc một biến Boolean đã tắt?
8. Từ 93.281 assertion PASS có thể kết luận người chơi thấy công bằng hay tuân thủ đầy đủ tiêu chuẩn khả năng tiếp cận không?

<details>
<summary>Hướng trả lời tám câu tự kiểm tra</summary>

1. Trung bình không mô tả phương sai và xác suất vượt các ngưỡng. Steady có sàn tổng cao hơn; sensitive có nhiều cơ hội đạt ngưỡng cao trong mô hình tám ngày.
2. Không, nếu các ngày thực sự độc lập và p không đổi. Mưa chỉ được chắc chắn hơn khi luật lịch sử như cap quy định điều đó.
3. Có. Cause ghi nhánh được chọn, không phải chỉ cờ “kết quả khác raw”. Muốn đếm sửa thực tế phải so thêm rawRain.
4. Nhiều băng thô có thể dồn vào cùng một băng cuối; khử trùng làm thay trọng số xác suất.
5. Không theo observation đã định nghĩa: dryRun là lịch sử, dự báo chỉ thuộc ngày hiện tại. Tuy nhiên chính sách do tác giả tự viết vẫn phải được kiểm tra không đọc biến ngoài.
6. Cùng seed không bảo toàn ánh xạ mẫu→sự kiện khi dòng điều khiển tiêu mẫu khác nhau. Cần địa chỉ logic hoặc cơ chế ghép ngoại sinh đúng.
7. Bảo vệ việc dữ liệu thời tiết không rò rỉ và chính sách thực sự dùng fallback hợp lệ; trong ví dụ forecast phải chọn steady và không tiêu nước khi không có hint.
8. Không. Nó chỉ chứng minh các assertion của mô hình và miền thử đã chạy qua. Cần kiểm tra build, thông tin được trình bày, người thật tự nguyện và phạm vi tiêu chuẩn thích hợp riêng.

</details>

## 16. Checklist nghiệm thu

- [ ] Có mô tả tách nguồn thô, luật biến đổi, thông tin, hành động và phản hồi.
- [ ] Xác định rõ thông tin xuất hiện trước hay sau ranh giới khóa hành động.
- [ ] Các lựa chọn có kết quả, biến thiên hoặc chi phí khác nhau theo mục tiêu cụ thể.
- [ ] Bảng cân bằng báo trung bình cùng ít nhất một ngưỡng bất lợi và một ngưỡng mục tiêu.
- [ ] Khi thay luật chặn chuỗi, đã tính lại phân phối hữu hạn và không giả vờ giữ p độc lập.
- [ ] Có fixture kiểm tra biên túi hoặc biên cap nếu dùng cơ chế tương ứng.
- [ ] Ngân sách tài nguyên được xác nhận một lần, không âm và được hiển thị đúng.
- [ ] Dữ liệu được cấp cho chính sách không chứa thông tin bí mật ngoài thiết kế.
- [ ] Thêm/bớt trang trí, render hoặc mở menu không làm thay đầu vào gameplay đã chốt.
- [ ] Vé tái lập ghi đủ phiên bản và state, không chỉ một seed.
- [ ] Báo cáo phân biệt vét cạn mô hình, tập seed lấy mẫu, kiểm tra build và quan sát người thật.
- [ ] Tùy chọn hỗ trợ minh bạch, có thể thay lại, không gắn sức ép mua hoặc phạt việc dừng chơi.
- [ ] Không dùng số assertion hay trung bình mô phỏng làm chứng nhận cảm giác công bằng.
- [ ] Các ca ngoài miền bị từ chối rõ ràng, không tự sửa thành một phiên “hợp lệ” khác.

## 17. Tài liệu tham khảo

Các nguồn sau được kiểm tra khi biên soạn. Chúng hỗ trợ toán, API hoặc cách tổ chức thí nghiệm; bảng tăng trưởng, thời tiết Vườn Nhỏ, chính sách, mã và bài tập là mô hình tự xây dựng. Tài liệu trực tuyến và đường `stable` có thể đổi; chọn phiên bản khớp dự án trước khi tích hợp.

1. [NIST/SEMATECH — Binomial Distribution](https://www.itl.nist.gov/div898/handbook/eda/section3/eda366i.htm): mô hình số lần xuất hiện với xác suất cố định và các thống kê cơ bản. Chỉ áp dụng trực tiếp khi thỏa giả định tương ứng; thời tiết đã chặn chuỗi không còn là dãy độc lập ban đầu.
2. [NIST/SEMATECH — Randomized Block Designs](https://www.itl.nist.gov/div898/handbook/pri/section3/pri332.htm): tư tưởng kiểm soát yếu tố nhiễu và so trong khối. Việc dùng băng chung trong ví dụ là một lựa chọn thí nghiệm mô hình, không tự chứng minh quan hệ nhân quả ở người.
3. [Godot Engine — RandomNumberGenerator](https://docs.godotengine.org/en/stable/classes/class_randomnumbergenerator.html): seed/state và giới hạn phụ thuộc thuật toán nội bộ. Không dùng ghi chú phiên bản hiện tại như hợp đồng replay vĩnh viễn.
4. [Godot Engine — Random number generation](https://docs.godotengine.org/en/stable/tutorials/math/random_number_generation.html): phân biệt nguồn toàn cục và các instance có trạng thái riêng; hữu ích khi tách gameplay khỏi trang trí.
5. [ECMAScript — Math.random](https://tc39.es/ecma262/multipage/numbers-and-dates.html#sec-math.random): ngữ nghĩa phương thức chuẩn; không phải API replay nhận seed của ứng dụng.
6. [ECMAScript — Math.imul](https://tc39.es/ecma262/multipage/numbers-and-dates.html#sec-math.imul): phép nhân 32 bit dùng trong bộ trộn toy; không cung cấp chứng nhận chất lượng hay bảo mật cho thuật toán tự viết.
7. [Salmon, Moraes, Dror và Shaw — Parallel Random Numbers: As Easy as 1, 2, 3](https://www.thesalmons.org/john/random123/papers/random123sc11.pdf): nghiên cứu gốc về hướng tạo mẫu theo bộ đếm và khóa. Không đồng nhất hàm mix32 ngắn trong bài với các thuật toán và kết quả kiểm định của công trình.
