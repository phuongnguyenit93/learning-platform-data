# Quản lý rủi ro nộp sai, sửa gấp và thay đổi gần giờ kết thúc

Trong một cuộc thi lập trình, lời giải chỉ có giá trị khi đúng bài, đúng phiên bản và được hệ thống ghi nhận trong thời gian hợp lệ. Một ý tưởng tốt vẫn có thể không đem lại điểm nếu bạn nộp nhầm tệp, sửa một lỗi nhưng tạo lỗi khác, hoặc dùng hết thời gian kiểm tra cho một thay đổi không cần thiết.

Bài học này tập trung vào quyết định **có nên sửa, sửa đến đâu và khi nào nên nộp**. Mục tiêu là tăng kết quả cuối cùng trong giới hạn thời gian và bộ nhớ, không phải giảm số lần nộp bằng mọi giá.

## 1. Nhìn rủi ro theo cả chuỗi làm bài

Rủi ro không chỉ nằm ở thuật toán. Nó xuất hiện từ lúc đọc đề đến khi xem trạng thái bài nộp:

| Khâu | Rủi ro điển hình | Dấu hiệu cần kiểm tra |
|---|---|---|
| Hiểu đề | Bỏ sót số âm, phần tử trùng, nhiều bộ dữ liệu | Giả định trong code không có trong đề |
| Chọn thuật toán | Đúng với ví dụ nhưng vượt giới hạn lớn nhất | Chưa tính số phép toán hoặc bộ nhớ |
| Cài đặt | Tràn số, lệch chỉ số, quên xóa trạng thái | Có phép nhân, biên mảng, dữ liệu dùng lại |
| Sửa lỗi | Vá triệu chứng thay vì nguyên nhân | Không giải thích được vì sao thay đổi đúng |
| Chuẩn bị nộp | Nhầm tệp, ngôn ngữ, bài, phiên bản | Tên tệp giống nhau, nhiều cửa sổ đang mở |
| Gửi bài | Gửi trùng, gửi muộn, chưa được ghi nhận | Chưa có mã bài nộp hoặc trạng thái xác nhận |
| Đọc kết quả | Đoán bộ kiểm thử ẩn từ một nhãn lỗi | Sửa ngẫu nhiên sau mỗi lần bị từ chối |

Một bản sao trên máy chỉ giúp khôi phục mã nguồn. Nó không tự bảo vệ điểm nếu luật chọn lần nộp cuối hoặc nếu thời gian đã hết trước khi bạn nộp lại.

### Ba trạng thái cần phân biệt

- **Đã kiểm tra cục bộ:** chương trình qua những ca bạn đã chạy.
- **Đã gửi và được ghi nhận:** hệ thống có bản ghi bài nộp hợp lệ.
- **Đã được chấm:** có kết quả tương ứng với chính bản ghi đó.

Qua ví dụ mẫu không đồng nghĩa với đúng toàn bộ. Bấm nút gửi không đồng nghĩa với đã được ghi nhận. Kết quả của bản cũ không chứng minh bản vừa sửa cũng đúng.

## 2. Hiểu luật trước khi tính lời và lỗ

Không dùng một chiến thuật nộp bài cho mọi cuộc thi. Trước khi bắt đầu, hãy xác định trong thể lệ:

1. Điểm được lấy theo lần tốt nhất, lần cuối, hay theo từng nhóm kiểm thử?
2. Lần nộp sai có bị phạt không? Loại kết quả nào bị tính phạt và trong điều kiện nào?
3. Có giới hạn số lần nộp hoặc khoảng cách giữa các lần nộp không?
4. Bài gửi trước giờ kết thúc nhưng còn chờ chấm được xử lý thế nào?
5. Trạng thái nào xác nhận đã nhận bài? Có cho nộp lại sau khi đã giải đúng không?
6. Bảng xếp hạng có thể bị ẩn hoặc đóng băng không?

Nếu điều gì ảnh hưởng trực tiếp đến quyết định mà chưa rõ, xem thể lệ hoặc thông báo chính thức. Không suy luật từ thói quen của một hệ thống khác.

| Cơ chế giả định | Ý nghĩa với quyết định cuối giờ |
|---|---|
| Giữ điểm cao nhất của các lần nộp | Bản thấp điểm hơn có thể không làm mất điểm đã có, nhưng vẫn tốn thời gian và có thể chịu các ràng buộc khác |
| Chỉ tính lần nộp cuối hợp lệ | Bản mới có thể thay thế bản tốt; cần đánh giá mất điểm và khả năng quay lại |
| Xếp theo số bài giải đúng và thời gian phạt | Một bài mới được giải có thể đáng hơn việc tránh một lần sai; phải xét đúng công thức phạt |
| Có điểm bộ phận theo nhóm | Bản chắc chắn qua một nhóm có thể là mốc nền tốt; thay đổi rộng có thể làm mất nhóm đã qua nếu luật không giữ điểm tốt nhất |

Đây là các mô hình để phân tích, không phải quy định mặc định của mọi nền tảng.

### Đừng quyết định chỉ từ bảng xếp hạng

Khi kết quả của người khác không còn được cập nhật đầy đủ, thứ hạng đang thấy không phản ánh chắc chắn thứ hạng cuối. Dùng thời gian còn lại, mức tin cậy của lời giải và luật tính điểm làm căn cứ chính. Tránh đổi cả thuật toán chỉ vì vừa thấy mình tụt một bậc.

## 3. Giữ một mốc an toàn có thể nhận diện

Một **mốc an toàn** là phiên bản mà bạn biết rõ:

- Nó giải bài nào và dựa trên thuật toán nào.
- Độ phức tạp đáp ứng nhóm ràng buộc nào.
- Những ca kiểm thử nào đã chạy.
- Nó đã được nộp chưa, có mã bài nộp nào và kết quả gì.

“Mã đang ở trong trình soạn thảo” chưa đủ làm mốc an toàn. Bạn cần nhận diện được chính xác nội dung đã kiểm tra.

Có thể giữ bản sao có tên rõ ràng, hoặc dùng commit cục bộ nếu môi trường thi cho phép. Không cần dựng quy trình quản lý mã phức tạp giữa cuộc thi. Chỉ cần tránh hai tình huống:

- Ghi đè bản tốt rồi không nhớ đã sửa gì.
- Khôi phục được tệp nhưng không biết tệp đó đã qua kiểm tra nào.

Ví dụ ghi chú ngắn:

```text
Bài C
Mốc nền: c_base.cpp
Thuật toán: sắp xếp + hai con trỏ
Đã kiểm tra: mẫu, n=1, nhiều giá trị bằng nhau, biên lớn
Đã nộp: mã bài nộp 731, kết quả WA
Ứng viên sửa: c_fix_sum.cpp
Khác biệt dự kiến: chỉ đổi kiểu biến tổng
```

Một bản bị WA vẫn có thể là mốc nền về mặt mã nguồn, nhưng không phải lời giải đã được chứng minh đúng. Ghi đúng mức tin cậy, không gắn nhãn “bản chắc chắn” cho một bản chỉ qua mẫu.

## 4. Từ kết quả chấm đến một giả thuyết kiểm tra được

Các nhãn sau là cách gọi thường gặp; ý nghĩa chi tiết phải đọc theo hệ thống đang dùng.

| Kết quả | Bước kiểm tra ưu tiên | Không nên kết luận vội |
|---|---|---|
| CE, lỗi biên dịch | Đúng tệp, chuẩn ngôn ngữ, thông báo lỗi biên dịch | Thuật toán sai |
| WA, sai đáp án | Hiểu đề, phản ví dụ nhỏ, biên, định dạng | Chắc chắn chỉ có một lỗi dấu so sánh |
| TLE, quá thời gian | Độ phức tạp, kích thước dữ liệu, vòng lặp không dừng | Chỉ cần thay một hàm nhập xuất là đủ |
| MLE, quá bộ nhớ | Kích thước cấp phát, kiểu dữ liệu, số trạng thái giữ lại | Chỉ cần tăng một hằng số |
| RE, lỗi khi chạy | Truy cập ngoài mảng, chia cho không, ngăn xếp, tài nguyên | Nhất định do đệ quy |
| Đang chờ chấm | Mã bài nộp và trạng thái ghi nhận | Bài đã đúng hoặc bài chưa được nhận |

Một nhãn lỗi cung cấp hướng điều tra, không tiết lộ toàn bộ bộ kiểm thử ẩn. Một hệ thống có thể chỉ báo lỗi gặp trước trong quá trình chấm; sửa lỗi đó chưa chắc đã xử lý mọi lỗi còn lại.

### Viết giả thuyết trước khi sửa

Một giả thuyết tốt có bốn phần:

> Với điều kiện X, đoạn Y vi phạm điều Z. Ca kiểm thử T làm lộ vi phạm. Thay đổi P khôi phục Z mà không thay đổi phần còn lại.

Ví dụ:

> Khi có nhiều giá trị lớn, tổng vượt miền biểu diễn của `int`. Ca ba số bằng một tỷ cần tổng ba tỷ. Đổi biến tích lũy sang `long long` để giữ được tổng theo ràng buộc.

Một giả thuyết yếu là “đổi kiểu số xem có AC không”. Nó không nêu giới hạn, không có ca chứng minh và dễ bỏ sót nơi khác cũng bị tràn.

Nếu chưa tìm được phản ví dụ, vẫn có thể sửa khi có lập luận rõ ràng, chẳng hạn chứng minh một phép nhân vượt giới hạn kiểu dữ liệu. Nhưng phải biết lý do, thay vì thay đổi ngẫu nhiên để chờ hệ thống chấm xác nhận.

## 5. Giao thức sửa gấp: mỗi vòng chỉ một nguyên nhân

Khi thời gian ít, một vòng sửa nên ngắn nhưng đủ các bước sau:

1. **Chụp mốc nền.** Giữ nguyên bản đã kiểm tra và ghi mã bài nộp gần nhất.
2. **Nêu lỗi cụ thể.** Xác định giả định, bất biến hoặc giới hạn bị vi phạm.
3. **Chọn thay đổi nhỏ nhất.** Chỉ chạm vào phần cần thiết để sửa nguyên nhân.
4. **Biên dịch lại đúng ứng viên.** Không chạy nhầm tệp thực thi từ lần biên dịch cũ.
5. **Chạy ca làm lộ lỗi.** Kết quả phải khớp đáp án được tính độc lập.
6. **Chạy hồi quy ngắn.** Chạy lại mẫu và các biên chịu tác động của thay đổi.
7. **Kiểm tra chênh lệch.** Đảm bảo không kèm sửa dở, mã gỡ lỗi hoặc thay đổi ngoài ý định.
8. **Nộp đúng bản và xác nhận ghi nhận.** Lưu mã bài nộp, không gửi lại chỉ vì hàng đợi chậm.

Nếu một bước phát hiện thêm nguyên nhân khác, tách nó thành vòng mới. Không gom nhiều phỏng đoán vào một lần nộp, vì khi kết quả thay đổi bạn sẽ khó biết thay đổi nào có tác dụng.

### Phân biệt vá lỗi và thay lời giải

- Đổi kiểu biến tích lũy sau khi chứng minh bị tràn: thường có phạm vi nhỏ.
- Sửa điều kiện dừng hai con trỏ: ít dòng nhưng có thể ảnh hưởng bất biến, cần kiểm tra các nhánh liên quan.
- Thay quy hoạch động bằng tham lam: thay luận cứ đúng đắn của toàn bộ lời giải.
- Đổi cấu trúc dữ liệu để giảm thời gian: có thể thay cả thứ tự xử lý, trường hợp trùng và cách cập nhật.

Số dòng sửa không đo được rủi ro. Một ký tự `<` thành `<=` có thể làm thay đổi định nghĩa bài toán. Ngược lại, nhiều dòng khai báo kiểu có thể chỉ thực hiện một sửa đổi đã được chứng minh.

## 6. Ví dụ: sửa tràn số mà không viết lại thuật toán

### Đề bài dùng trong ví dụ

Cho mảng gồm `n` số nguyên, với:

- `1 ≤ n ≤ 200000`.
- `0 ≤ a[i] ≤ 1000000000`.

Hãy in tổng tất cả phần tử. Đầu vào gồm `n`, sau đó là `n` giá trị. Đầu ra là một số nguyên biểu diễn tổng chính xác.

Thuật toán cộng tuần tự cần thời gian `O(n)`. Nếu xử lý ngay khi đọc, chỉ cần `O(1)` bộ nhớ phụ. Không cần thay thuật toán để sửa lỗi kiểu dữ liệu.

### Phiên bản có lỗi

```cpp
int total = 0;
for (int x : a) {
    total += x;
}
cout << total << '\n';
```

Nếu `int` của môi trường là số nguyên có dấu 32 bit, nó không biểu diễn được tổng ba tỷ. Tổng lớn nhất theo đề là:

```text
200000 × 1000000000 = 200000000000000
```

Giới hạn này nằm trong miền biểu diễn của `long long` mà C++ bảo đảm tối thiểu 64 bit. Tràn số nguyên có dấu trong C++ là hành vi không xác định; không dựa vào một giá trị âm cụ thể để nhận diện lỗi.

### Bản sửa tối thiểu

```cpp
long long total = 0;
for (int x : a) {
    total += x;
}
cout << total << '\n';
```

Lý do đúng: mỗi lần cộng diễn ra với biến tích lũy kiểu `long long`, và mọi tổng trung gian đều từ 0 đến tổng lớn nhất nêu trên.

Cách sửa sau **không đủ**:

```cpp
int total = 0;
// ... cộng bằng int ...
cout << static_cast<long long>(total) << '\n';
```

Ép kiểu sau khi cộng không khôi phục được phép tính đã bị tràn.

### Gói kiểm thử tối thiểu cho thay đổi này

| Mảng | Tổng mong đợi | Mục đích |
|---|---:|---|
| `[0]` | 0 | Kích thước nhỏ nhất |
| `[1000000000]` | 1000000000 | Một phần tử lớn |
| `[1000000000, 1000000000, 1000000000]` | 3000000000 | Làm lộ lỗi tích lũy 32 bit |
| `[0, 7, 0, 5]` | 12 | Không làm hỏng trường hợp thông thường |
| 200000 phần tử đều bằng 1000000000 | 200000000000000 | Tổng và kích thước lớn nhất |

Với ca ba phần tử lớn, dữ liệu đầu vào cụ thể là:

```text
3
1000000000 1000000000 1000000000
```

Đầu ra:

```text
3000000000
```

Trong bài thực tế, kiểm tra cả các biểu thức trung gian. Ví dụ `long long z = x * y;` vẫn có thể nhân bằng `int` trước khi gán nếu cả `x` và `y` đều là `int`. Khi cần phép nhân 64 bit, đưa ít nhất một toán hạng sang kiểu phù hợp trước phép nhân, chẳng hạn `1LL * x * y`, đồng thời chứng minh kết quả không vượt `long long`.

## 7. Chọn ca kiểm thử theo vùng bị tác động

Cuối giờ không phải lúc chạy thật nhiều ca ngẫu nhiên không có mục đích. Hãy chọn ca có khả năng phân biệt phiên bản sai với phiên bản đúng.

| Thay đổi | Các ca ưu tiên |
|---|---|
| Dấu `<`, `<=`, hoặc điều kiện bằng nhau | Giá trị bằng ngưỡng, ngay dưới và ngay trên ngưỡng |
| Chỉ số vòng lặp | Kích thước nhỏ nhất, phần tử đầu và cuối |
| Kiểu dữ liệu | Giá trị lớn, tổng lớn, tích trung gian lớn |
| Xóa trạng thái giữa các test | Hai test liên tiếp, test sau nhỏ hơn hoặc khác cấu trúc test trước |
| Nén tọa độ, sắp xếp, đếm tần suất | Phần tử trùng, tất cả bằng nhau, thứ tự đảo |
| Khởi tạo quy hoạch động | Trạng thái không thể đạt, đáp án bằng 0, kích thước cơ sở |
| Tối ưu bộ nhớ | Trường hợp cần dùng lại trạng thái cũ trước khi ghi đè |

Một ca tốt cần có đáp án đáng tin. Có thể tính tay với dữ liệu nhỏ hoặc đối chiếu với lời giải vét cạn đã kiểm tra trên miền nhỏ. Nếu đã có sẵn bộ đối chiếu và còn đủ thời gian, dùng nó để tìm phản ví dụ. Đừng viết vội cả chương trình đối chiếu phức tạp ngay trước hạn rồi coi kết quả của nó là chân lý.

Không đưa dữ liệu ngoài ràng buộc vào tiêu chí đúng sai của đề. Dữ liệu ngoài miền có thể hữu ích khi kiểm tra phòng vệ, nhưng không thay thế kiểm thử các biên hợp lệ.

## 8. Phân bổ thời gian theo đường tới một lần nộp hợp lệ

Thời gian cần cho một thay đổi không chỉ là thời gian gõ code. Đặt:

- `T_sửa`: thời gian sửa và kiểm tra phần chênh lệch.
- `T_build`: thời gian biên dịch.
- `T_test`: thời gian chạy các ca bắt buộc và đọc kết quả.
- `T_gửi`: thời gian chọn bài, chọn tệp, gửi và xác nhận đã được nhận.
- `T_đệm`: dự phòng cho thao tác nhầm, mạng chậm hoặc công cụ phản hồi chậm.

Chỉ bắt đầu thay đổi nếu có kế hoạch thực tế thỏa mãn:

```text
T_sửa + T_build + T_test + T_gửi + T_đệm ≤ thời gian còn lại
```

Các ước lượng cần dựa trên môi trường đang dùng. Không có quy tắc “luôn chừa đúng hai phút” phù hợp mọi cuộc thi.

Nếu kế hoạch phụ thuộc vào việc xem kết quả chấm rồi sửa thêm, cần tính cả thời gian chờ kết quả và vòng sửa tiếp theo. Khi hàng đợi không đoán được, đừng xây kế hoạch trên giả định chắc chắn sẽ có kết quả trước hạn.

### Đặt điểm dừng trước khi bị cuốn vào sửa

Ví dụ còn 8 phút:

- Tối đa 3 phút xác định và sửa một lỗi có bằng chứng.
- 2 phút biên dịch và chạy gói kiểm thử.
- Phần còn lại dành cho gửi bài, xác nhận và dự phòng.

Đây chỉ là phân bổ minh họa. Nếu sau 3 phút vẫn không xác định được nguyên nhân, dừng để đánh giá lại thay vì tiếp tục vì “đã mất công rồi”.

Một điểm dừng hữu ích có dạng:

> Nếu đến mốc X chưa có bản biên dịch thành công và qua ca phản ví dụ, không mở rộng thay đổi; quay về mốc nền hoặc nộp bản đã kiểm tra tùy luật.

## 9. Đánh giá lợi ích kỳ vọng nhưng không giả vờ biết xác suất

Có thể dùng mô hình đơn giản để nhìn rõ đánh đổi:

```text
Lợi ích kỳ vọng = p × G − (1 − p) × L − C
```

Trong đó:

- `p`: ước lượng xác suất thay đổi đem lại kết quả mong muốn.
- `G`: lợi ích thêm khi thành công so với giữ nguyên.
- `L`: thiệt hại khi thất bại so với giữ nguyên.
- `C`: chi phí cơ hội và chi phí khác của lần thử.

Tất cả phải được quy về cùng một thước đo. Không cộng trực tiếp “điểm”, “phút” và “thứ hạng” nếu chưa có cách quy đổi phù hợp. Trong nhiều cuộc thi, chỉ cần so sánh định tính cũng đủ.

Mô hình này giản lược nhiều kết quả thành thành công và thất bại. Một bản mới có thể tăng một phần điểm, giữ nguyên điểm, bị lỗi biên dịch hoặc không kịp được nhận. Nếu các trường hợp đó quan trọng, phân tích riêng từng trường hợp.

### Ví dụ về độ nhạy

Giả sử một bài tính điểm theo lần nộp cuối hợp lệ. Bạn đang có 70 điểm, ứng viên mới có thể đạt 100 điểm hoặc rơi về 0. Tạm bỏ qua chi phí khác:

- Nếu `p = 0,8`: lợi ích kỳ vọng là `0,8 × 30 − 0,2 × 70 = 10` điểm.
- Nếu `p = 0,6`: lợi ích kỳ vọng là `0,6 × 30 − 0,4 × 70 = −10` điểm.

Cùng một thay đổi nhưng kết luận đảo chiều khi mức tin cậy thay đổi. Vì bạn hiếm khi biết `p` chính xác, hãy hỏi:

- Có phản ví dụ đã được sửa đúng không?
- Có chứng minh cho thay đổi không?
- Có qua các ca liên quan không?
- Nếu ước lượng lạc quan đang sai, mình có chấp nhận kết quả xấu không?
- Có công việc khác với cơ hội lấy điểm rõ hơn không?

Không dùng một con số `p` tự đặt để hợp thức hóa quyết định đã muốn làm. Giá trị của mô hình là buộc bạn nói rõ phần được và phần mất.

## 10. Tình huống ra quyết định cuối giờ

### Dữ kiện

Một cuộc thi giả định có các quy định sau:

- Mỗi bài được chấm từ 0 đến 100 điểm.
- Chỉ tính **lần nộp cuối hợp lệ** của mỗi bài.
- Bài được hệ thống nhận trước hạn vẫn được chấm nếu còn trong hàng đợi.
- Không có phạt riêng cho lần sai và không có giới hạn số lần nộp.

Bài A đang có 70 điểm. Còn 6 phút. Bạn giữ được mã nguồn của bản 70 điểm.

Có hai hướng:

1. **Sửa hẹp:** đã tìm được lỗi tổng bị tràn, ước tính 30 giây sửa, 30 giây biên dịch, 1 phút kiểm thử, 30 giây gửi và xác nhận; muốn chừa 1 phút dự phòng.
2. **Viết lại:** đổi sang một thuật toán khác chưa chứng minh, ước tính 4 phút cài đặt, 30 giây biên dịch, 1 phút kiểm thử, 30 giây gửi; chưa tính dự phòng.

### Tự quyết định trước khi đọc gợi ý

- Hướng nào nằm trong ngân sách thời gian?
- Việc có bản sao 70 điểm có bảo đảm giữ được 70 điểm không?
- Nếu ứng viên sửa hẹp chưa qua ca phản ví dụ, có nên nộp chỉ vì còn ít thời gian?
- Nếu đổi luật thành giữ điểm cao nhất, điều gì thay đổi và điều gì không?

### Gợi ý tự đối chiếu

Hướng sửa hẹp cần tổng cộng 3 phút 30 giây kể cả dự phòng, nên có đường kiểm tra và nộp khả thi trong 6 phút. Hướng viết lại đã cần đúng 6 phút ngay cả khi mọi bước suôn sẻ, chưa có thời gian dự phòng và còn thiếu chứng minh. Không nên chọn hướng viết lại chỉ vì nó có trần điểm cao hơn.

Bản sao 70 điểm không tự bảo đảm điểm. Sau khi nộp ứng viên, muốn quay lại bạn phải nộp lại bản cũ và được ghi nhận trước hạn. Nếu chưa có kết quả chấm của ứng viên, bạn cũng chưa biết có cần quay lại hay không.

Với sửa hẹp, ngân sách thời gian đủ là điều kiện cần, chưa đủ. Chỉ nộp khi lỗi và bản sửa có cơ sở, biên dịch thành công và qua các ca quan trọng. Nếu ca phản ví dụ vẫn sai, phải điều tra hoặc dừng, không lấy đồng hồ làm lý do bỏ qua bằng chứng.

Nếu giữ điểm cao nhất, nguy cơ mất 70 điểm theo cơ chế thay bản giảm đi. Tuy nhiên, nguy cơ nộp nhầm bài, không kịp nhận bài, tốn thời gian cơ hội và hiểu sai thuật toán vẫn còn. Cũng cần kiểm tra xem các quy định khác có thay đổi hay không.

## 11. Những lỗi chiến thuật hay gặp

### Nộp liên tục để “thử vận may”

**Vấn đề:** mỗi lần chỉ đổi một chi tiết đoán mò, không có giả thuyết. Bạn tốn thời gian và có thể chịu phạt mà không học được nhiều từ kết quả.

**Cách sửa:** viết một câu giải thích lỗi, chuẩn bị ca phân biệt và chỉ nộp khi thay đổi có căn cứ. Tuy vậy, cũng không giữ một lời giải đã có chứng minh và kiểm tra hợp lý chỉ vì muốn số lần nộp bằng một.

### Dọn code trong lúc sửa lỗi

**Vấn đề:** đổi tên biến, tách hàm và tối ưu không cần thiết làm tăng phần chênh lệch, che mất sửa đổi quan trọng.

**Cách sửa:** giữ nguyên cấu trúc nếu nó không gây lỗi. Sau cuộc thi mới làm sạch mã.

### Đổi thuật toán mà không tính lại bộ nhớ

**Vấn đề:** bản mới nhanh hơn nhưng có thêm bảng trạng thái hoặc mảng theo tích hai kích thước.

**Cách sửa:** tính số phần tử nhân số byte, cộng các cấu trúc cùng tồn tại và dự phòng chi phí phụ. Không đánh đổi một TLE đã hiểu thành một MLE chưa kiểm tra.

### Nộp bản cũ sau khi kiểm tra bản mới

**Vấn đề:** đúng thuật toán nhưng sai hiện vật được gửi.

**Cách sửa:** chọn một tệp ứng viên rõ ràng; kiểm tra đường dẫn, nội dung và lần biên dịch. Nếu sửa tiếp sau khi kiểm tra, kết quả kiểm tra trước đó chưa bao phủ các thay đổi mới.

### Gửi lại vì chưa thấy kết quả

**Vấn đề:** nhầm “đang chờ chấm” với “chưa được nhận”.

**Cách sửa:** tìm bản ghi và mã bài nộp. Nếu đã nhận, theo dõi đúng bản ghi đó. Nếu không rõ đã nhận hay chưa, kiểm tra trạng thái hệ thống theo hướng dẫn của cuộc thi trước khi gửi trùng.

### Gỡ một bản được chấp nhận chỉ để tiết kiệm vài mili giây

**Vấn đề:** lợi ích không phục vụ mục tiêu tính điểm, trong khi tạo thêm rủi ro.

**Cách sửa:** chỉ tối ưu tiếp nếu có mục tiêu rõ, chẳng hạn nhóm ràng buộc lớn chưa qua hoặc luật thật sự thưởng chất lượng tối ưu. Đừng thay một bản đã đủ yêu cầu vì cảm giác code “chưa đẹp”.

## 12. Danh sách kiểm tra trước lần nộp cuối

### Thuật toán và bản sửa

- [ ] Hiểu bản mới khác bản cũ ở đâu và vì sao thay đổi đúng.
- [ ] Đã kiểm tra ràng buộc thời gian, bộ nhớ và kiểu dữ liệu.
- [ ] Bản đang nộp biên dịch được với ngôn ngữ và chuẩn được chọn.
- [ ] Đã chạy ca làm lộ lỗi, mẫu và các biên liên quan.
- [ ] Không còn đầu ra gỡ lỗi hoặc chuyển hướng nhập xuất không được phép.

### Phiên bản và thao tác gửi

- [ ] Chọn đúng bài, đúng tệp, đúng ngôn ngữ.
- [ ] Nội dung gửi là nội dung vừa kiểm tra.
- [ ] Giữ được mốc nền nếu vẫn cần khả năng quay lại.
- [ ] Hiểu lần nộp mới ảnh hưởng điểm đã có theo luật nào.
- [ ] Còn thời gian cho gửi và xác nhận, không chỉ vừa đủ để gõ xong.

### Sau khi gửi

- [ ] Có bản ghi, mã bài nộp và thời điểm nhận phù hợp với thể lệ.
- [ ] Theo dõi kết quả của đúng mã bài nộp, không nhầm với bản trước.
- [ ] Phân biệt đang chờ chấm với đã hoàn tất.
- [ ] Không tiếp tục sửa và nộp khi không còn lợi ích hoặc không đủ kiểm tra.

## 13. Bài tập ngắn

### Bài 1: phân loại thay đổi

Còn 4 phút, bản hiện tại bị WA. Bạn có ba đề xuất:

- A: đổi `int ans` sang `long long ans`, vì đã tính được đáp án lớn nhất vượt 32 bit và có ca làm lộ lỗi.
- B: đổi mọi dấu `<` thành `<=` vì nghi lỗi ở biên.
- C: viết lại lời giải từ quy hoạch động sang tham lam vì code ngắn hơn.

Hãy chọn hướng điều tra trước và nêu điều kiện cần trước khi nộp.

### Bài 2: ngân sách thời gian

Còn 150 giây. Sửa mất 40 giây, biên dịch 10 giây, kiểm thử 50 giây, gửi và xác nhận 20 giây, dự phòng 40 giây. Kế hoạch có khả thi theo ngân sách đã đặt không? Nên thay đổi gì?

### Bài 3: bị mất điểm sau lần nộp mới

Bạn có 60 điểm. Thể lệ chỉ tính lần cuối hợp lệ. Sau khi nộp bản mới, bạn nhận 20 điểm lúc còn 45 giây. Bản cũ vẫn còn trên máy. Hãy mô tả điều cần kiểm tra trước khi quyết định nộp lại bản cũ.

### Gợi ý trả lời

1. A có căn cứ tốt nhất để điều tra trước, nhưng vẫn phải xác nhận mọi phép tính liên quan an toàn, biên dịch đúng bản và chạy ca hồi quy. B thay đổi quá rộng, chưa xác định ý nghĩa dấu bằng. C chưa có chứng minh và lý do hiệu năng cần thiết.
2. Tổng là 160 giây, vượt 150 giây. Không coi kế hoạch là khả thi như đã đặt. Có thể giảm phạm vi sửa hoặc chọn gói kiểm thử ngắn hơn nhưng vẫn bao phủ lỗi và rủi ro chính; không âm thầm bỏ toàn bộ dự phòng hay xác nhận gửi. Nếu không có phương án đáng tin, giữ bản đã kiểm tra phù hợp luật.
3. Xác nhận 20 điểm là của đúng bản mới, 60 điểm thật sự đến từ bản cũ đang giữ, và luật cho phép nộp lại. Kiểm tra tệp, ngôn ngữ, khả năng được nhận trước hạn và các hạn chế gửi. Không chỉnh thêm bản cũ trong lúc khôi phục. Chỉ khi nộp lại được ghi nhận theo thể lệ mới có cơ sở kỳ vọng kết quả cũ được khôi phục; việc giữ bản sao không tự khôi phục điểm.

## Kết luận

Cuối giờ, ưu tiên một thay đổi có nguyên nhân rõ, phạm vi hẹp, ca kiểm thử phân biệt và đường nộp hợp lệ. Bảo vệ điểm đã có theo đúng luật, nhưng vẫn nhận rủi ro có cơ sở khi lợi ích đủ lớn.

Trước mỗi lần sửa gấp, hãy trả lời bốn câu: **đang sửa lỗi nào, bằng chứng ở đâu, có đủ thời gian kiểm tra không, và nếu thất bại thì mất gì?** Nếu chưa trả lời được, đừng để sức ép đồng hồ quyết định thay bạn.
