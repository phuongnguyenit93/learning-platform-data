# Kết hợp luyện theo chủ đề với bộ đề trộn kỹ thuật

Trong luyện lập trình thi đấu, có hai năng lực khác nhau:

- **Thực hiện một kỹ thuật khi đã biết cần dùng nó**: cài đặt đúng, chứng minh đúng, đáp ứng giới hạn thời gian và bộ nhớ.
- **Chọn kỹ thuật khi đề không gợi ý tên**: đọc dữ kiện, loại những hướng không phù hợp và biến mô tả thành mô hình.

Luyện theo chủ đề phát triển năng lực thứ nhất. Bộ đề trộn kỹ thuật kiểm tra và phát triển năng lực thứ hai. Một lộ trình tốt cần cả hai: học tập trung để có công cụ, rồi đặt công cụ đó cạnh các lựa chọn khác để học cách chọn.

## 1. Kết quả cần đạt

Sau bài này, bạn có thể:

1. Chọn lúc nên luyện tập trung và lúc nên chuyển sang đề trộn.
2. Xây một bộ đề trộn vừa sức mà không vô tình lộ thuật toán.
3. Thực hiện một buổi luyện có giới hạn thời gian, ghi lại bằng chứng thay vì chỉ đếm số bài AC.
4. Dùng kết quả để chọn chủ đề cần bù, sau đó kiểm tra lại bằng một bài chưa gặp.

**AC** là kết quả hệ thống chấm chấp nhận lời giải trên bộ kiểm thử của bài. AC rất quan trọng, nhưng chưa cho biết bạn đã tự nhận ra hướng giải, có dùng gợi ý hay có thể giải một biến thể khác hay không.

## 2. Hai hình thức luyện phục vụ hai mục đích

| Tiêu chí | Luyện theo chủ đề | Bộ đề trộn kỹ thuật |
|---|---|---|
| Điều đã biết trước | Họ kỹ thuật đang học, chẳng hạn tổng tiền tố | Không biết bài nào cần kỹ thuật nào |
| Câu hỏi chính | “Dùng công cụ này như thế nào cho đúng?” | “Dữ kiện nào khiến công cụ này phù hợp?” |
| Nội dung nên tập trung | Điều kiện áp dụng, bất biến, chứng minh, cài đặt, biên | Mô hình hóa, loại trừ, chọn thứ tự giải, phân bổ thời gian |
| Rủi ro | Thấy bài nào cũng cố dùng đúng chủ đề đang học | Đoán mò hoặc mắc kẹt vì nền tảng chưa đủ |
| Bằng chứng tiến bộ | Giải được biến thể, giải thích được vì sao đúng | Tự chọn đúng hướng trên bài chưa biết nhãn |

Ví dụ, sau năm bài liên tiếp về tìm kiếm nhị phân, bạn dễ nghĩ bài thứ sáu cũng cần tìm kiếm nhị phân. Nếu bỏ tên chương mà không nhận ra **tính đơn điệu**, có thể bạn mới học được mẫu cài đặt, chưa học được cách nhận diện.

Ngược lại, làm một đề trộn gồm toàn kỹ thuật chưa học thường không giúp luyện lựa chọn. Nó chỉ xác nhận rằng hộp công cụ còn thiếu. Cần phân biệt **chưa biết công cụ** với **đã biết nhưng không nhận ra lúc dùng**.

## 3. Chu trình kết hợp: tập trung, trộn, rồi quay lại đúng chỗ

Một chu trình nhỏ có thể diễn ra như sau:

```text
Chọn một kỹ năng đang thiếu
          ↓
Học và luyện tập trung có biến thể
          ↓
Giải bài không lộ nhãn, đặt cạnh kỹ thuật khác
          ↓
Phân loại nguyên nhân thất bại
          ↓
Bù đúng điểm yếu rồi kiểm tra lại trên bài mới
```

Không cần “học xong mọi thuật toán” mới làm đề trộn. Chỉ cần một tập công cụ đủ để có lựa chọn thật sự, chẳng hạn duyệt, sắp xếp, tổng tiền tố và hai con trỏ.

### 3.1. Khi nào chuyển một kỹ thuật sang đề trộn?

Dùng các câu hỏi kiểm tra sau:

- Tôi phát biểu được điều kiện áp dụng mà không nhìn tài liệu không?
- Tôi giải thích được vì sao thuật toán trả lời đúng không?
- Tôi tự cài đặt được một bài đại diện không?
- Tôi tự tạo được một trường hợp khiến một cách làm tưởng đúng bị sai không?
- Tôi biết độ phức tạp thời gian, bộ nhớ và kiểu dữ liệu cần dùng không?

Nếu chưa tự cài đặt được, hãy tiếp tục luyện tập trung. Nếu cài đặt được nhưng chỉ nhận ra khi thấy nhãn, hãy thêm các bài trộn nhỏ, không cần đợi đạt sự tự tin tuyệt đối.

Ví dụ, với cửa sổ trượt cho tổng đoạn không vượt quá một ngưỡng, biết viết hai biến trái/phải là chưa đủ. Bạn còn phải giải thích vai trò của các phần tử không âm. Khi xuất hiện số âm, việc mở rộng đoạn có thể làm tổng giảm, nên quy tắc bỏ đầu trái cũ có thể mất nghiệm.

### 3.2. Khi nào quay lại luyện tập trung?

Quay lại khi thấy một mẫu lỗi rõ ràng:

- Nhận ra cần BFS nhưng nhiều lần sai cách đánh dấu đã thăm.
- Chọn được tổng tiền tố nhưng thường sai công thức đoạn hoặc kiểu số.
- Không nhận ra một điều kiện áp dụng trên nhiều bài chưa gặp.
- Chưa biết kỹ thuật mà bài thực sự đòi hỏi.

Không cần dừng toàn bộ đề trộn chỉ vì một lỗi. Có thể dành một phần buổi sau để sửa lỗi đó, rồi vẫn giữ một bài trộn nhằm kiểm tra khả năng lựa chọn.

## 4. Thiết kế buổi luyện theo chủ đề để không học thuộc khuôn

Một cụm luyện theo chủ đề nên có **sự thay đổi có chủ đích**, không chỉ đổi bối cảnh câu chuyện.

Ví dụ với tổng tiền tố:

1. Bài cơ bản: tính nhiều tổng đoạn trên mảng không thay đổi.
2. Bài biến thể: đếm số đoạn thỏa một điều kiện tổng, cần thêm cách lưu trạng thái.
3. Bài phân biệt: mảng có cập nhật xen kẽ truy vấn; phải giải thích vì sao cách dựng tổng tiền tố một lần không còn đủ.
4. Bài tự kiểm tra: xác định giá trị tổng lớn nhất có thể xuất hiện để chọn kiểu số.

Bài thứ ba có thể chỉ dùng để thảo luận giới hạn của kỹ thuật nếu bạn chưa học cấu trúc dữ liệu phù hợp. Không buộc giải trọn một bài vượt nền tảng chỉ để “hoàn thành cụm”.

Với mỗi bài, ghi một thẻ ngắn:

```text
Dấu hiệu từ đề:
Điều kiện bắt buộc:
Đại lượng hoặc trạng thái cần lưu:
Vì sao đáp án đúng:
Thời gian / bộ nhớ:
Một trường hợp không nên dùng cách này:
```

Phần cuối giúp bạn nhận biết ranh giới. Một kỹ thuật không chỉ được định nghĩa bằng bài nó giải được mà còn bằng điều kiện khiến nó không dùng được.

## 5. Cách xây một bộ đề trộn có giá trị

### 5.1. Trộn các công cụ đã có, không chỉ trộn nhãn

Với người đã học duyệt, sắp xếp, tổng tiền tố và hai con trỏ, một bộ nhỏ có thể gồm:

- Một bài tổng đoạn trên dữ liệu tĩnh.
- Một bài tìm cặp có tổng cho trước.
- Một bài đoạn liên tiếp trên số không âm.
- Một bài mà giới hạn nhỏ cho phép duyệt hết, không cần thuật toán phức tạp.

Bài cuối rất hữu ích. Chọn lời giải đơn giản phù hợp ràng buộc cũng là một quyết định thuật toán đúng. Đề trộn không có nghĩa bài nào cũng cần kỹ thuật nâng cao.

Có thể thêm một bài cần kiến thức mới để khám phá, nhưng phải đánh dấu riêng khi tổng kết. Không dùng việc chưa giải được bài đó làm bằng chứng rằng bạn yếu ở kỹ thuật đã học.

### 5.2. Hạn chế gợi ý ngoài ý muốn

Khi mục tiêu là luyện nhận diện:

- Không mở nhãn thuật toán, lời giải hay danh sách “bài tập của chương X”.
- Tránh một bộ mà mọi bài đều thuộc kỹ thuật vừa học.
- Tránh chọn toàn bài từng giải rồi mà chỉ đổi thứ tự.
- Dùng mã bài trung tính trong kế hoạch riêng nếu tiêu đề trực tiếp nêu thuật toán.
- Giữ nguyên dữ kiện, ràng buộc và yêu cầu của đề gốc; đây là các tín hiệu cần phân tích, không phải gợi ý cần che.

Nếu tự chọn đề, bạn có thể đã nhìn thấy nhãn. Khi đó bộ đề vẫn có ích cho cài đặt hoặc quản lý thời gian, nhưng không phải phép đo sạch về khả năng tự nhận diện. Ghi nhận việc đã biết nhãn thay vì coi kết quả là hoàn toàn độc lập.

### 5.3. Giữ độ khó đủ ổn định để so sánh

Đừng tăng đồng thời số bài, độ khó, số kỹ thuật mới và độ ngắn của thời gian. Khi kết quả giảm, bạn sẽ không biết nguyên nhân nằm ở đâu.

Một bộ trộn đầu tiên nên chứa phần lớn bài vừa sức, một vài bài cần suy nghĩ thêm. Mục tiêu là có cơ hội đưa ra nhiều quyết định và kiểm tra chúng, không phải mắc ở bài đầu đến hết buổi.

Số bài chỉ là công cụ tổ chức. Ba bài được phân tích và chữa kỹ có thể hữu ích hơn mười bài mở ra rồi bỏ dở.

## 6. Quy trình một buổi đề trộn

Khung dưới đây dành cho một buổi khoảng 90 phút. Có thể thay đổi theo thời gian rảnh và dạng kỳ thi; các mốc không phải quy tắc bắt buộc.

### Bước 1: Đọc lướt và chọn thứ tự, khoảng 10 phút

Với mỗi bài, ghi:

- Đầu vào và đầu ra thực sự là gì?
- Kích thước lớn nhất, giới hạn thời gian và bộ nhớ?
- Có số âm, cập nhật, nhiều truy vấn, hay yêu cầu giữ thứ tự ban đầu không?
- Hướng giải thô có độ phức tạp nào?
- Mức chắc chắn của bạn và điểm chưa hiểu?

Đừng chỉ ghi “bài này giống bài đã làm”. Hãy ghi một lý do từ dữ kiện, ví dụ: “mảng không đổi, nhiều truy vấn tổng đoạn, có thể trả lời mỗi truy vấn trong thời gian hằng số sau tiền xử lý”.

Chọn bài có khả năng hoàn thành cao để bắt đầu. Nếu mục tiêu buổi này là sửa một điểm yếu cụ thể, có thể ưu tiên bài liên quan nhưng phải ghi rõ đó không còn là mô phỏng chọn bài tự do.

### Bước 2: Giải độc lập trong phần thời gian chính, khoảng 60 phút

Trước khi cài đặt một hướng, viết được bốn dòng:

```text
Ý tưởng:
Lý do đúng:
Thời gian và bộ nhớ:
Ca kiểm thử có thể làm hỏng ý tưởng:
```

Một “lý do đúng” không cần dài, nhưng phải gắn với thuật toán. “Đã gặp bài tương tự” hoặc “chạy ví dụ ra đúng” không phải chứng minh.

Nếu mắc kẹt, ghi điểm mắc cụ thể:

- Không hiểu mô hình.
- Chưa tìm được trạng thái cần lưu.
- Có ý tưởng nhưng không chứng minh được.
- Biết hướng nhưng cài đặt lỗi.

Khi một hướng không tạo thêm tiến triển, đổi bài hoặc đổi cách tiếp cận. Có thể đặt trước một mốc xem lại, chẳng hạn 15–20 phút, nhưng không tự động bỏ bài chỉ vì vừa qua mốc. Một chứng minh gần hoàn tất khác với việc thử nhiều công thức không có căn cứ.

Nếu đang mô phỏng thi, không đọc gợi ý giữa buổi. Nếu đang luyện có hỗ trợ, cho phép gợi ý nhưng ghi thời điểm và mức hỗ trợ; không gộp kết quả này với bài giải độc lập.

### Bước 3: Kiểm thử và kết thúc lượt, khoảng 20 phút

Kiểm tra tùy theo bài:

- Trường hợp nhỏ nhất, không có nghiệm, nhiều nghiệm.
- Các phần tử bằng nhau, bằng 0 hoặc âm nếu đề cho phép.
- Giá trị sát giới hạn, tổng lớn hơn phạm vi số nguyên 32 bit.
- Nghiệm nằm ở đầu hoặc cuối mảng.
- Trường hợp khiến lời giải chậm nhất hoặc dùng nhiều bộ nhớ nhất.

Nộp bài khi đã có cơ sở tin lời giải đúng. Khi nhận kết quả chấm, dùng nó để thu hẹp nghi vấn, không coi nó là mô tả đầy đủ nguyên nhân lỗi.

| Kết quả | Việc cần xem xét | Điều không nên kết luận vội |
|---|---|---|
| WA, sai đáp án | Mô hình, chứng minh, chỉ số, tràn số, định dạng | “Chỉ cần sửa một ca đặc biệt” |
| TLE, quá thời gian | Độ phức tạp thực, vòng lặp, dữ liệu lớn, vào/ra | “Đổi ngôn ngữ là sẽ đủ” |
| MLE, quá bộ nhớ | Kích thước trạng thái, bản sao, biểu diễn dữ liệu | “Thuật toán chắc chắn đúng” |
| RE, lỗi khi chạy | Truy cập ngoài vùng, chia cho 0, đệ quy, lỗi chạy cụ thể | “Chỉ là lỗi hệ thống chấm” |

Các tên kết quả có thể khác giữa hệ thống. Ví dụ, tràn số không nhất thiết gây RE; chương trình cũng có thể chạy xong rồi cho WA.

## 7. Chữa bài: biến kết quả thành buổi luyện tiếp theo

### 7.1. Dùng gợi ý theo mức, không mở toàn bộ ngay

Sau khi kết thúc phần giải độc lập:

1. Viết lại phần đã hiểu và phần chưa làm được.
2. Nếu có sẵn, đọc gợi ý nhỏ về mô hình hoặc tính chất.
3. Tự thử lại.
4. Chỉ đọc ý tưởng đầy đủ khi vẫn không tiến triển.
5. Đóng lời giải, tự viết chứng minh và cài đặt.
6. Ghi mức hỗ trợ đã dùng.

Nếu đã đọc mã lời giải, việc gõ lại có thể giúp hiểu cài đặt nhưng chưa kiểm tra được khả năng tự xây lời giải. Hãy kiểm tra lại sau bằng cách tự giải khi không nhìn tài liệu, rồi bằng một bài khác có cùng ý tưởng nhưng dữ kiện khác.

### 7.2. Phân loại lỗi bằng bằng chứng

| Nhóm lỗi | Ví dụ bằng chứng | Việc bù phù hợp |
|---|---|---|
| Thiếu kiến thức | Chưa biết kỹ thuật đáp ứng ràng buộc | Học tập trung kỹ thuật và bài đại diện |
| Không nhận diện | Biết hai con trỏ nhưng không xét tính không âm | Làm cặp bài có/không có điều kiện áp dụng |
| Suy luận sai | Chọn tham lam nhưng không có lập luận, tồn tại phản ví dụ | Tìm phản ví dụ nhỏ, sửa hoặc loại hướng |
| Cài đặt | Mô hình đúng nhưng sai chỉ số đoạn | Luyện cài đặt ngắn, kiểm tra bất biến và biên |
| Hiệu năng | Lưu cả bảng dù chỉ cần hàng trước | Tính lại thời gian, bộ nhớ và cách biểu diễn |
| Quy trình thi | Dành gần hết giờ cho bài chưa có tiến triển | Luyện đọc lướt, mốc xem lại, đổi bài |

Một bài có thể mang nhiều lỗi. Ví dụ, bạn vừa chọn sai độ phức tạp vừa có lỗi chỉ số. Ghi cả hai, nhưng chọn một nguyên nhân chính để quyết định buổi bù trước mắt.

Đừng gán “không nhận diện” chỉ vì không nghĩ ra trong vài phút. Trước hết kiểm tra xem bạn có thực sự tự cài đặt và giải thích được kỹ thuật đó trong một bài đã biết nhãn hay chưa.

## 8. Ví dụ: cùng hình thức mảng nhưng phải chọn khác nhau

Ba tình huống sau minh họa vì sao luyện theo chủ đề cần nối với đề trộn.

### Tình huống A: nhiều tổng đoạn, mảng không đổi

Có mảng gồm `n` số nguyên và `q` truy vấn; mỗi truy vấn cho hai chỉ số `l, r`, yêu cầu tính tổng từ `l` đến `r`, tính cả hai đầu. Có tới 200.000 phần tử và 200.000 truy vấn; không có cập nhật.

Tín hiệu quan trọng không phải từ “mảng”, mà là **nhiều truy vấn tổng trên dữ liệu tĩnh**. Dựng tổng tiền tố một lần, sau đó trả lời mỗi truy vấn bằng hiệu hai giá trị. Tổng thời gian `O(n+q)`, bộ nhớ `O(n)`.

Nếu mỗi phần tử có độ lớn tới `10^9`, tổng một đoạn có thể có độ lớn tới `2 × 10^14`. Trong C++, cần kiểu số nguyên 64 bit cho các tổng; dùng `int` cho chúng có thể sai dù chọn thuật toán đúng.

### Tình huống B: đoạn dài nhất với các phần tử không âm

Có tới 200.000 phần tử **không âm**. Tìm độ dài lớn nhất của một đoạn liên tiếp có tổng không vượt quá `K`, với `K ≥ 0`. Nếu không có đoạn không rỗng hợp lệ, trả về 0.

Với đầu phải cố định, khi tổng vượt `K`, bỏ các phần tử từ đầu trái không làm tổng tăng. Đầu trái chỉ cần tiến lên. Đây là cơ sở cho cửa sổ trượt với tổng thời gian `O(n)`, bộ nhớ phụ `O(1)`.

Khi bỏ một đầu trái vì tổng đã quá lớn, mọi đoạn sau này vẫn bắt đầu ở vị trí đó cũng không thể hợp lệ nếu chỉ thêm các số không âm. Vì vậy việc không quay lại đầu trái cũ không làm mất nghiệm.

### Tình huống C: chỉ đổi một điều kiện, cửa sổ cũ có thể sai

Giữ yêu cầu của B nhưng cho phép số âm. Xét mảng `[6, -5]`, `K = 1`.

Một cách cửa sổ trượt máy móc sẽ bỏ `6` ngay khi đọc phần tử đầu tiên vì tổng lớn hơn `1`. Sau đó nó không còn xét đoạn `[6, -5]`, dù đoạn này có tổng `1` và độ dài `2`.

Bài học ở đây không phải buộc dùng một thuật toán nâng cao. Bài học là **điều kiện áp dụng đã thay đổi**. Nếu `n ≤ 300`, có thể duyệt mọi đoạn trong `O(n^2)` bằng cách cộng dồn tổng khi kéo dài từng đầu trái. Nếu `n` vẫn rất lớn, bạn cần tìm hướng khác và đánh giá theo ràng buộc mới, không tái sử dụng cửa sổ cũ.

Ba tình huống có thể được xếp cạnh nhau trong một buổi trộn. Người học phải đọc điều kiện, thay vì thấy “tổng đoạn” rồi chọn ngay một mẫu quen.

## 9. Một lịch kết hợp mẫu cho người có ba buổi mỗi tuần

Giả sử mỗi buổi có khoảng 75–90 phút và bạn đã biết một số kỹ thuật cơ bản.

| Buổi | Phần chính | Sản phẩm cần có |
|---|---|---|
| Buổi 1 | Luyện tập trung một điểm yếu, làm bài cơ bản và một biến thể | Thẻ điều kiện áp dụng, lời giải tự cài, ca biên |
| Buổi 2 | Bộ trộn nhỏ từ các kỹ thuật đã học | Nhật ký quyết định, bài nộp, mức hỗ trợ |
| Buổi 3 | Chữa bài, bù nguyên nhân chính, thử một bài chuyển giao mới | Phản ví dụ, bản sửa, kết quả tự giải bài mới |

**Bài chuyển giao** là bài chưa giải mà vẫn cần vận dụng ý tưởng đã học trong một dạng trình bày hoặc tổ hợp khác. Nó kiểm tra việc hiểu có vượt ra ngoài đề cũ hay không.

Sau một vài chu trình:

- Nếu nhiều lỗi do chưa cài đặt nổi kỹ thuật, tăng phần luyện tập trung.
- Nếu làm được bài có nhãn nhưng đề trộn thường chọn sai hướng, tăng phần phân biệt và nhận diện.
- Nếu thường tìm đúng hướng nhưng bỏ sót biên, giữ đề trộn và thêm bước tự tạo kiểm thử.
- Nếu đề trộn quá dễ và phần lớn được giải độc lập với lý do rõ ràng, tăng dần một yếu tố: độ khó, độ đa dạng hoặc áp lực thời gian.

Không có tỷ lệ cố định đúng cho mọi người. Lịch được điều chỉnh bằng loại lỗi đang cản trở tiến bộ, không bằng mong muốn “làm nhiều đề hơn” chung chung.

## 10. Nhật ký ngắn nhưng đủ để ra quyết định

Một bản ghi ngắn cho mỗi bài thường đã đủ:

```text
Mã bài:
Đã gặp / đã biết nhãn trước: có hoặc không
Tự nhận diện hướng: có / một phần / không
Căn cứ chọn hướng:
Thời gian đến ý tưởng / thời gian cài và sửa:
Kết quả chấm:
Hỗ trợ đã dùng:
Nguyên nhân chính:
Bài hoặc hành động kiểm tra lại:
```

Ví dụ:

```text
Mã bài: MIX-07
Đã gặp / đã biết nhãn trước: không
Tự nhận diện hướng: không
Căn cứ chọn hướng ban đầu: thấy đoạn liên tiếp nên thử cửa sổ trượt
Thời gian đến ý tưởng / thời gian cài và sửa: 18 phút / 22 phút
Kết quả chấm: WA
Hỗ trợ đã dùng: gợi ý cần xét dấu của phần tử
Nguyên nhân chính: bỏ qua số âm, không có lập luận cho việc bỏ đầu trái
Kiểm tra lại: tự tạo phản ví dụ; so sánh hai bài chỉ khác điều kiện về dấu
```

Bản ghi này dẫn tới một việc bù cụ thể. “Làm thêm năm bài mảng” thì không.

### Những chỉ số nên xem cùng nhau

- Số bài mới giải được độc lập trong nhóm có độ khó tương đương.
- Số lần chọn hướng có căn cứ đúng nhưng cài đặt chưa đạt.
- Mức hỗ trợ cần dùng.
- Loại lỗi có lặp lại hay không.
- Khả năng giải lại không nhìn tài liệu và giải bài chuyển giao.

Không gộp mọi AC vào một con số. Một bài tự giải, một bài được gợi ý và một bài chép lại mã có giá trị học khác nhau. Cũng không nên so số bài của tuần có đề rất khó với tuần có đề dễ rồi kết luận năng lực tăng hoặc giảm.

## 11. Bài tự luyện: chọn hình thức luyện tiếp theo

Hãy tự quyết định trước khi đọc phần đối chiếu.

### Bài 1: AC theo chủ đề, bế tắc khi bỏ nhãn

Bạn đã tự cài đặt đúng ba bài BFS và giải thích được vì sao BFS tìm khoảng cách ngắn nhất trên đồ thị không trọng số. Trong bộ trộn, bạn không nhận ra một bài mô tả các thao tác biến đổi trạng thái thành một đồ thị ngầm.

- Điểm yếu chính nằm ở đâu?
- Buổi tiếp theo nên gồm những gì?
- Cần một bằng chứng nào để biết việc bù có hiệu quả?

### Bài 2: chọn đúng hướng nhưng lỗi lặp lại

Trong hai bộ trộn, bạn đều chọn đúng tổng tiền tố. Cả hai lần đều WA vì công thức chỉ số cho đoạn bắt đầu ở phần tử đầu tiên.

- Có cần bỏ toàn bộ đề trộn để học lại mọi thuật toán không?
- Hãy nêu ba ca kiểm thử nên thêm.
- Nên kiểm tra lại bằng bài cũ hay bài mới?

### Bài 3: bộ trộn quá sức

Bạn đã học duyệt, sắp xếp và tổng tiền tố. Một bộ gồm bốn bài lần lượt cần luồng cực đại, cây đoạn nâng cao, quy hoạch động trạng thái lớn và một bài duyệt nhỏ. Bạn chỉ giải được bài cuối.

- Có đủ cơ sở kết luận bạn không biết chọn thuật toán không?
- Bạn sẽ sửa bộ tiếp theo thế nào?
- Có thể giữ một bài mới để khám phá không, và ghi nhận ra sao?

## 12. Tự đối chiếu

### Bài 1

Điểm yếu chính có khả năng là mô hình hóa và nhận diện trạng thái, không phải thao tác hàng đợi. Buổi bù nên có một cặp bài: một bài đồ thị hiện rõ, một bài cần tự xác định trạng thái và cạnh. Với mỗi bài, ghi trạng thái là gì, mỗi thao tác là cạnh nào, chi phí cạnh có bằng nhau không, số trạng thái có đáp ứng bộ nhớ không.

Sau đó giải một bài mô tả khác mà không biết nhãn. Nhận ra mô hình, giải thích điều kiện dùng BFS và tự cài đặt được là bằng chứng tốt hơn việc gõ lại một bài BFS quen.

### Bài 2

Không cần học lại toàn bộ. Hãy sửa quy ước chỉ số và kiểm tra một đoạn một phần tử, một đoạn bắt đầu ở phần tử đầu, một đoạn bao phủ toàn mảng. Đối chiếu thêm với cách cộng trực tiếp trên các mảng nhỏ.

Bài cũ giúp xác nhận bản sửa. Một bài mới không lộ nhãn giúp kiểm tra cả lựa chọn lẫn việc không lặp lỗi. Hai việc phục vụ hai mục tiêu khác nhau.

### Bài 3

Chưa đủ cơ sở. Bộ đề chủ yếu đo kiến thức chưa học, không đo sạch việc lựa chọn giữa những công cụ hiện có.

Bộ sau nên chủ yếu dùng duyệt, sắp xếp và tổng tiền tố, với ràng buộc đủ khác nhau để buộc lựa chọn. Có thể giữ một bài kiến thức mới để đọc và khám phá sau phần giải độc lập, nhưng ghi riêng, không cộng nó vào nhóm đánh giá khả năng vận dụng các kỹ thuật đã học.

## 13. Checklist trước chu trình tiếp theo

- [ ] Tôi biết mục tiêu của buổi: học công cụ, chọn công cụ hay mô phỏng thi.
- [ ] Bộ trộn chứa các kỹ thuật tôi thực sự đã học, không chỉ những tên tôi từng nghe.
- [ ] Tôi không vô tình nhìn nhãn hoặc đã ghi rõ nếu nhìn thấy.
- [ ] Tôi dùng ràng buộc để chọn hướng và tính cả thời gian lẫn bộ nhớ.
- [ ] Tôi dành thời gian chứng minh, tự tạo ca kiểm thử và đọc kết quả chấm.
- [ ] Tôi phân biệt tự giải với giải có hỗ trợ.
- [ ] Tôi chọn một hành động bù cụ thể từ lỗi đã gặp.
- [ ] Tôi có một bài mới để kiểm tra khả năng chuyển giao.

**Nguyên tắc cốt lõi:** luyện theo chủ đề để dùng đúng công cụ; luyện đề trộn để chọn đúng công cụ. Chữa bài nối hai hình thức này bằng một vòng phản hồi cụ thể: sai ở đâu, bù điều gì, rồi dùng bài nào để kiểm tra lại.

