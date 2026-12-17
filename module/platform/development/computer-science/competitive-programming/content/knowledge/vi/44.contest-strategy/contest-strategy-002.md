# Ước lượng độ khó theo mô hình, kỹ thuật và thời gian cài đặt

Trong thi lập trình, bài “dễ” không nhất thiết là bài có đề ngắn hoặc tên thuật toán quen thuộc. Một bài chỉ thật sự dễ **đối với bạn ở thời điểm hiện tại** khi bạn hiểu đúng mô hình, có lời giải phù hợp ràng buộc và có khả năng cài đặt, kiểm thử trong phần thời gian còn lại.

Mục tiêu của việc ước lượng không phải đoán nhãn độ khó của ban tổ chức. Mục tiêu là chọn được công việc tiếp theo có cơ hội đem lại kết quả tốt nhất, đồng thời nhận ra sớm khi một dự đoán không còn đúng.

## 1. Tách độ khó thành những phần quan sát được

Có thể nhìn một bài qua năm lớp:

| Lớp | Câu hỏi cần trả lời | Dấu hiệu đang đánh giá quá lạc quan |
|---|---|---|
| Hiểu đề | Đối tượng, thao tác hợp lệ và đầu ra chính xác là gì? | Chưa rõ “đúng một lần” khác “không quá một lần” |
| Mô hình | Đại lượng nào là trạng thái, quan hệ hoặc điều kiện cần tối ưu? | Chỉ thấy từ khóa, chưa mô tả được bài bằng ký hiệu |
| Kỹ thuật | Thuật toán nào giải mô hình và vì sao đúng? | Gọi tên thuật toán nhưng chưa nêu điều kiện áp dụng |
| Cài đặt | Cần bao nhiêu thành phần dễ viết sai? | Chỉ đếm số dòng, bỏ qua kiểu số và quản lý trạng thái |
| Kiểm chứng | Có thể tự tạo đáp án hoặc phản ví dụ thế nào? | Chỉ dự định chạy lại mẫu của đề |

Một lớp khó có thể chi phối toàn bộ bài. Lời giải chỉ dài hai mươi dòng vẫn rủi ro cao nếu dựa trên một nhận xét chưa chứng minh. Ngược lại, một bài dài hơn có thể an toàn nếu các thành phần đều quen thuộc và có bộ kiểm thử tốt.

Không nên gộp mọi thứ ngay thành một điểm như “6/10”. Ghi rõ **khó ở đâu** giúp bạn biết nên đầu tư thêm vài phút suy luận hay chuyển sang bài khác.

## 2. Từ đề văn sang mô hình trước khi chọn thuật toán

### 2.1. Viết bản tóm tắt ba dòng

Sau khi đọc đề, thử ghi:

1. **Dữ liệu:** những đối tượng nào tồn tại, kích thước tối đa và miền giá trị.
2. **Quy tắc:** được phép làm gì, thứ tự có quan trọng không, có điều kiện cấm nào.
3. **Mục tiêu:** tìm giá trị, đếm phương án, dựng một phương án hay trả lời nhiều truy vấn.

Ví dụ:

> Có dãy gồm `n` số nguyên không âm. Chia toàn bộ dãy thành không quá `k` đoạn liên tiếp không rỗng. Tìm giá trị nhỏ nhất có thể của tổng lớn nhất trong một đoạn.

Bản mô hình ngắn:

- Đối tượng là các đoạn liên tiếp tạo thành một phân hoạch của dãy.
- Không được đổi thứ tự, bỏ phần tử hoặc tạo đoạn rỗng.
- Cần tối thiểu hóa `max(tổng từng đoạn)`, không phải tối thiểu hóa tổng của cả dãy.

Ba dòng này đã loại bỏ nhiều cách tiếp cận sai. Sắp xếp dãy làm mất điều kiện liên tiếp; chọn riêng các phần tử lớn cũng không biểu diễn đúng phân hoạch.

### 2.2. Phân biệt “nhìn giống” với “đã nhận dạng”

Các từ khóa chỉ gợi ý hướng tìm kiếm:

- Có “ngắn nhất” chưa đủ để dùng Dijkstra; phải xét đồ thị, trọng số và trạng thái.
- Có “đoạn con” chưa đủ để dùng hai con trỏ; cần kiểm tra điều kiện có duy trì được khi dịch hai đầu hay không.
- Có “tối thiểu giá trị lớn nhất” có thể gợi tìm kiếm nhị phân đáp án, nhưng cần xây được phép kiểm tra khả thi có tính đơn điệu.
- Có “chọn tốt nhất tại mỗi bước” không đồng nghĩa với một thuật toán tham lam đúng.

Một dấu hiệu nhận dạng đáng tin hơn là bạn có thể hoàn thành câu:

> “Tôi dùng kỹ thuật X vì điều kiện Y đúng; bước Z bảo toàn bất biến sau…”

Nếu chưa hoàn thành được câu này, hãy đánh dấu bài là **còn thiếu ý tưởng hoặc chứng minh**, thay vì **chỉ còn cài đặt**.

## 3. Dùng ràng buộc để loại phương án, không dùng để đoán mò

Ràng buộc giúp kiểm tra tính khả thi của một mô hình, nhưng không tự cung cấp lời giải.

### 3.1. Ước lượng số bước chính

Với `n = 200 000`:

- Duyệt mọi cặp có khoảng `n² = 40 000 000 000` lượt.
- Một lần sắp xếp có quy mô `n log₂ n`, khoảng vài triệu phép so sánh.
- Một phép kiểm tra tuyến tính chạy 48 lần có khoảng `9 600 000` lượt duyệt phần tử.

Đây là cách so sánh quy mô, **không phải cam kết thời gian chạy**. Một lượt truy cập mảng, một thao tác trên bảng băm và một lần thêm vào heap có chi phí khác nhau. Ngôn ngữ, bộ nhớ, cách nhập dữ liệu và hệ thống chấm cũng ảnh hưởng kết quả. Không dùng một con số “phép tính mỗi giây” như quy luật tuyệt đối.

Nếu có nhiều bộ dữ liệu, phải tính trên tổng kích thước mà đề cho phép, không chỉ kích thước của một bộ.

### 3.2. Ước lượng cả bộ nhớ

Một bảng `n × n` với `n = 200 000` có 40 tỷ ô. Dù mỗi ô chỉ chiếm một byte, quy mô vẫn khoảng 40 GB theo đơn vị thập phân, chưa kể chi phí quản lý.

Trong khi đó, hai giá trị khoảng cách 64 bit cho mỗi đỉnh trong đồ thị `200 000` đỉnh chỉ riêng phần dữ liệu khoảng cách chiếm:

```text
2 × 200 000 × 8 = 3 200 000 byte
```

Nhưng đây chưa phải toàn bộ bộ nhớ của lời giải: còn danh sách cạnh, heap, cấu trúc chứa và dữ liệu đầu vào. Khi ước lượng độ khó cài đặt, cũng cần hỏi liệu cách biểu diễn quen thuộc của mình có phù hợp giới hạn hay không.

### 3.3. Ghi giả định quyết định tính đúng

Với bài chia đoạn ở trên, giả định “không âm” rất quan trọng. Nó giúp tổng đoạn không giảm khi thêm phần tử, từ đó hỗ trợ cách kiểm tra tham lam.

Nếu đề cho số âm, không được giữ nguyên lập luận rồi chỉ thay kiểu số. Phần “nhận dạng kỹ thuật” phải được làm lại. Một thay đổi nhỏ trong miền dữ liệu có thể biến bài quen thành một bài khác hẳn.

## 4. Đánh giá kỹ thuật bằng phần chưa biết lớn nhất

Đừng chỉ đếm số thuật toán cần dùng. Hãy tách:

- **Phần đã biết chắc:** có thể mô tả, chứng minh và cài từ đầu.
- **Phần nhớ nhưng chưa chắc:** biết tên nhưng hay sai điều kiện hoặc chi tiết.
- **Phần chưa biết:** chưa có cách giải hoặc chưa nối được các thành phần.

Ví dụ với bài tối thiểu hóa tổng đoạn lớn nhất:

1. Đoán một ngưỡng `X`.
2. Kiểm tra có thể chia thành không quá `k` đoạn, mỗi tổng không vượt `X`.
3. Tìm ngưỡng nhỏ nhất có thể.

Nếu đã biết tìm kiếm nhị phân nhưng chưa biết cách kiểm tra bước 2, bài vẫn còn nút thắt thuật toán. Ngược lại, nếu cả ba bước đã rõ, rủi ro chủ yếu chuyển sang biên tìm kiếm, tràn số và kiểm thử.

### Ví dụ đầy đủ: tại sao phép kiểm tra là đáng tin?

Giả sử:

```text
1 ≤ k ≤ n ≤ 200 000
0 ≤ a[i] ≤ 10^9
```

Với một ngưỡng `X` không nhỏ hơn phần tử lớn nhất, ta duyệt từ trái sang phải, thêm phần tử vào đoạn hiện tại nếu tổng vẫn không quá `X`; nếu không thì mở đoạn mới.

```text
feasible(X):
    segments = 1
    current = 0

    for value in a:
        if value > X:
            return false

        if current + value > X:
            segments += 1
            current = value
        else:
            current += value

    return segments <= k
```

Vì các phần tử không âm, ở mỗi đoạn, cách tham lam lấy tiền tố dài nhất có thể mà không vượt `X`. Điểm kết thúc đoạn đầu của bất kỳ phân hoạch hợp lệ nào không thể nằm xa hơn điểm tham lam chọn. Áp dụng lập luận tương tự trên phần còn lại cho thấy tham lam không cần nhiều đoạn hơn một phân hoạch hợp lệ khác.

Một cách diễn đạt bằng trao đổi: nếu phân hoạch khác kết thúc đoạn đầu sớm hơn, chuyển thêm các phần tử kế tiếp vào đoạn đầu đến điểm tham lam vẫn giữ tổng đoạn đầu không vượt `X`. Việc bỏ những phần tử không âm ấy khỏi các đoạn sau không làm các tổng sau tăng lên; đoạn rỗng nếu xuất hiện có thể bỏ đi. Lặp lại cho các đoạn kế tiếp.

Do đó, phép kiểm tra cho biết đúng khả năng chia. Nếu `X` khả thi thì mọi `Y ≥ X` cũng khả thi vì có thể giữ nguyên phân hoạch. Đây mới là cơ sở của tính đơn điệu.

Biên tìm kiếm:

```text
low = max(a)
high = sum(a)

while low < high:
    mid = low + (high - low) // 2
    if feasible(mid):
        high = mid
    else:
        low = mid + 1

answer = low
```

Tổng tối đa là `2 × 10^14`, nên tổng, ngưỡng và phép cộng cần kiểu số nguyên đủ rộng, chẳng hạn số nguyên 64 bit trong C++. Khoảng tìm kiếm cần không quá khoảng 48 lượt thu hẹp; mỗi lượt duyệt `n` phần tử. Lời giải có thời gian `O(n log(S + 1))`, với `S = sum(a)`, và dùng `O(n)` bộ nhớ nếu lưu dãy.

Không cần cài đầy đủ ngay trong lúc lướt đề. Tuy nhiên, tự lập được bản phác thảo này là bằng chứng mạnh hơn rất nhiều so với ghi “bài nhị phân, dễ”.

## 5. Thời gian đến lời giải được chấp nhận không chỉ là thời gian gõ mã

Một dự toán hữu ích gồm:

```text
Tổng thời gian dự kiến
= hiểu và mô hình hóa
+ tìm ý tưởng, chứng minh
+ cài đặt
+ kiểm thử
+ dự phòng sửa lỗi
```

Các phần có thể đan xen; công thức dùng để không bỏ sót công việc, không yêu cầu bấm giờ từng phút thật chính xác.

### 5.1. Đếm những bề mặt dễ sai

Các yếu tố thường kéo dài thời gian cài đặt:

- Nhiều chiều trạng thái và nhiều kiểu chuyển.
- Điều kiện hợp lệ thay đổi theo từng bước.
- Cần truy vết hoặc dựng đáp án, không chỉ tính giá trị.
- Nhiều cấu trúc dữ liệu phối hợp.
- Chỉ số khác nhau giữa đề và mã nguồn.
- Quy tắc cập nhật tại cùng một thời điểm.
- Giá trị vô cùng, kiểu số lớn và phép cộng có nguy cơ tràn.
- Đệ quy sâu, nhiều test hoặc yêu cầu khởi tạo lại dữ liệu.

Ví dụ, “Dijkstra với một phiếu giảm giá” không chỉ là thêm một biến. Nếu được dùng phiếu không quá một lần và mọi trọng số đều không âm, mô hình có thể dùng trạng thái `(đỉnh, đã dùng phiếu hay chưa)`. Người giải phải quản lý hai khoảng cách cho mỗi đỉnh, cạnh thường, cạnh dùng phiếu, trạng thái ban đầu và cách lấy đáp án ở đích. Nếu chưa từng cài trạng thái mở rộng, không nên dự toán như Dijkstra một lớp quen thuộc.

### 5.2. Dùng khoảng thời gian thay vì một con số chính xác giả

Một người có thể ghi:

| Hạng mục của bài chia đoạn | Khoảng dự kiến |
|---|---:|
| Xác nhận mô hình và chứng minh phép kiểm tra | 5–10 phút |
| Cài đặt | 8–12 phút |
| Kiểm thử có chủ đích | 5–8 phút |
| Dự phòng sửa một lỗi thông thường | 5–10 phút |
| Tổng | 23–40 phút |

Các số này chỉ minh họa cách dự toán, không phải chuẩn chung. Nếu bạn vừa học tìm kiếm nhị phân hoặc thường sai biên, khoảng thời gian phải lớn hơn. Nếu chỉ còn 25 phút, bài này không thể được xem là “chắc kịp” chỉ vì đầu dưới của khoảng là 23 phút.

Phân biệt rõ hai điều:

- **Thời gian đã bỏ ra:** không thể lấy lại.
- **Thời gian còn cần từ bây giờ:** quyết định có tiếp tục hay không.

Không cộng lại phần đã làm vào dự toán tương lai, nhưng cũng không tiếp tục chỉ để “khỏi phí công”.

## 6. Tạo một bảng chọn bài gọn trong lúc thi

Sau vòng đọc ban đầu, có thể ghi một dòng cho mỗi bài. Ví dụ giả định còn 95 phút, thể lệ ưu tiên số bài giải đúng và ba bài dưới đây có giá trị như nhau:

| Bài | Mô hình và kỹ thuật dự kiến | Khoảng thời gian còn cần | Mức chắc chắn | Rủi ro lớn nhất |
|---|---|---:|---|---|
| A | Mảng hiệu, cộng trên đoạn rồi khôi phục | 15–25 phút | Cao | Nhầm đầu mút; tổng vượt số nguyên 32 bit |
| B | Chia dãy không âm; nhị phân đáp án và tham lam | 23–40 phút | Vừa | Cần chốt chứng minh; biên tìm kiếm |
| C | Đường đi ngắn nhất trên hai lớp trạng thái | 40–65 phút | Vừa | Chuyển trạng thái và kiểm thử chưa quen |

Đây là đánh giá cá nhân, không phải xếp hạng độ khó khách quan.

Trong hoàn cảnh này, chọn A trước là hợp lý vì mô hình rõ, rủi ro cụ thể và có thể kiểm thử nhanh. Sau A, phải cập nhật bảng:

- Nếu A mất 20 phút, còn 75 phút.
- Nếu B đã chốt được chứng minh trong lúc đọc, thời gian còn cần của B giảm.
- Nếu phát hiện C có trọng số âm, dự kiến Dijkstra ban đầu không còn hợp lệ; phải hạ mức chắc chắn hoặc bỏ mô hình đó.

Không “khóa” thứ tự từ đầu cuộc thi. Thứ tự tốt phải phản ánh hiểu biết mới và đồng hồ hiện tại.

### Khi các bài không có giá trị như nhau

Nếu thể lệ có điểm khác nhau, điểm từng phần hoặc phạt nộp sai, cần tính thêm yếu tố đó. Một phép so sánh thô là:

```text
lợi ích kỳ vọng trên thời gian
≈ (xác suất đạt kết quả × giá trị kết quả) / thời gian còn cần
```

Công thức chỉ là công cụ suy nghĩ. Xác suất tự ước lượng thường rất thiếu chính xác; hai phương án còn có thể ảnh hưởng nhau qua thời gian còn lại. Đừng biến một ước đoán cảm tính thành con số có vẻ khoa học.

Trong cuộc thi không cho điểm từng phần, một lời giải làm xong 80% vẫn có thể chưa tạo ra kết quả nào. Trong cuộc thi có điểm từng phần, một phương án đơn giản hơn nhưng chắc đạt một nhóm ràng buộc có thể đáng làm trước. Luôn đọc thể lệ và phần chấm điểm của chính cuộc thi.

## 7. Đặt điểm kiểm tra tiến triển, không chỉ đặt giờ bỏ bài

Một giới hạn thời gian hữu ích phải gắn với một sản phẩm cụ thể.

Ví dụ, dành 8 phút tiếp theo cho bài B với mục tiêu:

> “Tôi phải giải thích được vì sao phép kiểm tra tham lam dùng ít đoạn nhất và vì sao điều kiện khả thi đơn điệu.”

Sau 8 phút:

- Nếu có chứng minh và tìm được biên, tiếp tục sang cài đặt.
- Nếu chỉ lặp lại ý “có lẽ là nhị phân”, chưa có tiến triển đủ mạnh.
- Nếu tìm được phản ví dụ cho ý tưởng, đó là tiến triển thông tin, nhưng dự toán phải tính lại từ mô hình mới.

Một bảng kiểm ngắn:

| Giai đoạn | Bằng chứng nên có trước khi tiếp tục |
|---|---|
| Đọc đề | Tự mô tả đúng đầu vào, thao tác và mục tiêu |
| Chọn mô hình | Trạng thái hoặc đại lượng quyết định được định nghĩa rõ |
| Chọn kỹ thuật | Có lý do đúng và độ phức tạp phù hợp |
| Trước khi gõ | Có phác thảo chuyển trạng thái hoặc các bước chính |
| Trước khi nộp | Có kiểm thử mẫu, biên và ca đánh vào giả định |

Không cần cứng nhắc dừng đúng một phút đã định nếu vừa tháo được nút thắt quan trọng. Điều cần tránh là kéo dài vô hạn mà không có bằng chứng mới.

Khi tạm chuyển bài, để lại ghi chú ngắn: ý tưởng hiện tại, điểm chưa chứng minh, phản ví dụ đã tìm và phần mã chưa xong. Nhờ vậy, quay lại không phải đọc và nghĩ từ đầu.

## 8. Ước lượng cả khả năng tự kiểm thử

Một bài có lời giải tưởng đơn giản nhưng không có cách kiểm tra đáng tin có thể tốn nhiều thời gian hơn dự kiến.

Với bài chia đoạn, bộ kiểm tra nên gồm:

| Dữ liệu | Kết quả hoặc tính chất cần thấy |
|---|---|
| `a = [7]`, `k = 1` | Đáp án 7 |
| `a = [0, 0, 0]`, `k = 2` | Đáp án 0 |
| `a = [7, 2, 5, 10, 8]`, `k = 1` | Đáp án 32 |
| Cùng dãy trên, `k = 5` | Đáp án 10 |
| Cùng dãy trên, `k = 2` | Đáp án 18: `[7,2,5]` và `[10,8]` |
| 200 000 phần tử đều bằng `10^9`, `k = 1` | Đáp án `2 × 10^14`; kiểm tra kiểu số |

Có thể tự kiểm tra thêm bằng vét cạn trên dãy rất nhỏ: thử các tập vị trí cắt giữa các phần tử, chỉ giữ phân hoạch có không quá `k` đoạn rồi lấy giá trị tốt nhất. Chẳng hạn `n ≤ 10` có nhiều nhất `2^9 = 512` tập vị trí cắt. So sánh kết quả vét cạn với lời giải nhanh trên các ca nhỏ giúp phát hiện sai biên và sai phép kiểm tra.

Trong lúc chọn bài, chỉ cần nhận ra có cách đối chiếu này; việc viết bộ so sánh cũng phải được tính vào ngân sách thời gian nếu bạn dự định làm.

## 9. Những bẫy làm lệch dự đoán độ khó

### “Bài này dùng thuật toán tôi biết nên chắc dễ”

Biết thuật toán không đồng nghĩa nhận ra mô hình đúng. Hãy chỉ ra cách biến dữ liệu đề thành đầu vào thuật toán và chứng minh không làm mất điều kiện quan trọng.

### “Code ngắn nên làm nhanh”

Một đoạn mã ngắn dựa trên công thức chưa chứng minh có thể mất rất lâu để sửa. Độ dài mã không đo được chi phí tìm nhận xét.

### “Tôi đã làm gần xong”

Hỏi cụ thể còn thiếu gì. Nếu chỉ còn kiểm tra một lỗi chỉ số đã khoanh vùng, dự toán khác hẳn việc “mã chạy nhưng không biết vì sao sai”.

### “Mẫu đúng thì phần kiểm thử gần như xong”

Mẫu thường không bao phủ mọi trường hợp. Cần đánh vào giả định của lời giải: phần tử bằng không, biên cực đại, có nhiều đáp án, trạng thái không tới được hoặc lựa chọn có vẻ tốt nhưng không hợp lệ.

### “Nhiều người giải được thì tôi cũng nên cố tiếp”

Thông tin từ bảng kết quả có thể gợi ý một bài đáng đọc lại nếu cuộc thi cho phép xem, nhưng không thay thế chứng minh hay kinh nghiệm cá nhân. Một kỹ thuật phổ biến với người khác vẫn có thể là điểm yếu của bạn.

### “Càng sửa mã càng tiến gần đáp án”

Nếu mỗi lần sửa chỉ để khớp một ca mà không có bất biến đúng, vấn đề có thể nằm ở mô hình. Dừng sửa vá và kiểm tra lại ý tưởng trước khi tiêu thêm thời gian.

## 10. Luyện khả năng dự toán sau cuộc thi

Sau cuộc thi, đối chiếu dự đoán với thực tế theo các phần:

```text
Bài:
Dự đoán mô hình/kỹ thuật:
Khoảng thời gian dự kiến:
Thời gian thực tế đến kết quả cuối:
Phần chênh lớn nhất:
Nguyên nhân cụ thể:
Điều chỉnh cho lần sau:
```

Ví dụ:

> Dự đoán 25–35 phút vì đã biết Dijkstra. Thực tế mất 60 phút. Sai lệch không nằm ở heap mà ở việc thiếu trạng thái đã dùng phiếu, rồi lấy sai đáp án ở đích. Lần sau, với bài có tài nguyên dùng một lần, phải viết rõ các lớp trạng thái và chuyển trạng thái trước khi dự toán.

Không cần tự gán nhãn “yếu đồ thị” từ một bài. Hãy tìm mẫu lặp qua nhiều lần: hay đọc thiếu điều kiện, hay sai nhị phân, cài cấu trúc dữ liệu chậm, hay bỏ kiểm thử số lớn. Điều chỉnh theo bằng chứng lặp lại giúp dự toán sát hơn.

## 11. Bài tập tự đánh giá

### Đề luyện

Còn 45 phút trong một cuộc thi giả định, các bài có giá trị như nhau và không có điểm từng phần:

- **P:** Đã có mô hình đúng, độ phức tạp phù hợp. Cần 12–18 phút cài và 8–12 phút kiểm thử, sửa lỗi thông thường.
- **Q:** Mã đã viết được khoảng một nửa. Chưa chứng minh được bước tham lam; có một ca tự tạo đang cho kết quả đáng ngờ. Chưa ước lượng được thời gian xử lý nút thắt.
- **R:** Cần kỹ thuật chưa từng cài. Ước lượng lạc quan là 20 phút gõ mã, chưa tính học lại và kiểm thử.

Hãy trả lời:

1. Nên bắt đầu với bài nào, vì sao?
2. Với Q, cần đạt bằng chứng gì trước khi tiếp tục viết mã?
3. Con số 20 phút của R thiếu những phần nào?
4. Sau 15 phút làm P, còn một lỗi chỉ số đã tái hiện được bằng ca nhỏ. Có nên tự động đổi bài vì đã dùng hết phần lớn thời gian cài dự kiến không?

### Gợi ý tự đối chiếu

1. P là lựa chọn an toàn hơn theo dữ kiện hiện có: khoảng tổng 20–30 phút có cơ sở, để lại một phần đệm trong 45 phút.
2. Cần xác nhận hoặc bác bỏ bước tham lam, đặc biệt giải thích ca đáng ngờ. “Đã viết nửa mã” không phải bằng chứng cho tính đúng.
3. Thiếu thời gian hiểu kỹ thuật, nối vào mô hình, chứng minh điều kiện áp dụng, kiểm thử và dự phòng lỗi.
4. Không tự động đổi. Cần dự toán phần còn lại: lỗi đã khoanh vùng có thể xử lý nhanh hơn rủi ro bắt đầu một bài chưa rõ. Nếu sau đó xuất hiện lỗi mô hình, phải đánh giá lại.

## 12. Phiếu quyết định trong một phút

Trước khi chọn bài tiếp theo, tự hỏi:

- Tôi đã hiểu chính xác đối tượng và mục tiêu chưa?
- Mô hình có giữ mọi điều kiện quan trọng của đề không?
- Vì sao kỹ thuật dự kiến đúng, và điểm nào còn chưa chắc?
- Độ phức tạp có tính cả số bộ dữ liệu và bộ nhớ không?
- Những phần dễ sai khi cài là gì?
- Tôi cần bao lâu để kiểm thử và sửa lỗi, không chỉ gõ mã?
- Bằng chứng nào sẽ khiến tôi tiếp tục hoặc chuyển bài?

**Ước lượng tốt không phải đoán đúng ngay từ đầu. Đó là biết mình đang dựa vào bằng chứng nào, phần nào còn mơ hồ, rồi cập nhật lựa chọn trước khi sự mơ hồ tiêu hết thời gian thi.**

