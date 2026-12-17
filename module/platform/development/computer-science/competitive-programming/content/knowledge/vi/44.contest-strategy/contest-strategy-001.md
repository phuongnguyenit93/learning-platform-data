# Đọc nhanh toàn bộ đề và chọn thứ tự giải

Trong một kỳ thi lập trình, thời gian không chỉ mất ở việc viết chương trình. Nó còn mất khi bạn chọn nhầm bài để bắt đầu, đọc quá sâu một bài khó, hoặc tiếp tục sửa một lời giải chưa có cơ sở đúng.

Mục tiêu của lượt đọc đầu tiên không phải là giải hết đề trong đầu. Bạn cần tạo được một bản đồ ngắn: bài nào có thể lấy điểm chắc, bài nào cần suy nghĩ thêm, bài nào nên để sau. Sau đó, thứ tự giải phải được cập nhật theo tiến triển thực tế, không bị khóa bởi quyết định lúc mới vào thi.

## 1. Kết quả cần có sau lượt đọc đầu

Sau khi lướt toàn bộ bộ đề, bạn nên trả lời được bốn câu hỏi:

1. Mỗi bài yêu cầu tính hoặc quyết định điều gì?
2. Ràng buộc nào quyết định độ phức tạp thời gian và bộ nhớ?
3. Bài nào mình đã có hướng giải đủ rõ để triển khai?
4. Bắt đầu bài nào, đổi sang bài nào nếu bị kẹt, và khi nào đánh giá lại?

Một phiếu đọc có thể ngắn như sau:

| Bài | Hạt nhân bài toán | Ràng buộc chính | Hướng đang có | Điểm chưa chắc | Ưu tiên |
|---|---|---|---|---|---|
| A | Trả lời tổng trên đoạn | `n, q ≤ 2·10^5` | Tổng tiền tố | Tổng có vượt số nguyên 32 bit? | Làm đầu |
| B | Chọn nhiều khoảng nhất | `n ≤ 2·10^5` | Sắp xếp theo đầu phải | Hai khoảng chạm đầu mút có được chọn cùng? | Sau A, D |
| C | Lộ trình qua mọi đỉnh | `n ≤ 20` | Có thể dùng DP bitmask | Chưa kiểm tra thời gian, bộ nhớ | Để sau |
| D | Ít cạnh nhất từ nguồn đến đích | Đồ thị không trọng số lớn | BFS | Trường hợp không có đường đi | Làm sau A |
| E | Quan hệ giữa các đường tròn | Có tọa độ thực | Chưa chắc | Phân loại tiếp xúc, sai số | Cuối |

Đây là ghi chú làm việc, không phải một bản tóm tắt đẹp. Nếu đang thi, vài dòng trên giấy cũng đủ. Quan trọng nhất là ghi được sự khác nhau giữa **đã hiểu đề**, **có ý tưởng** và **sẵn sàng viết lời giải**.

## 2. Biết cơ chế tính điểm trước khi xếp bài

Cùng một bộ đề nhưng cơ chế tính điểm khác nhau có thể dẫn tới thứ tự giải khác nhau. Hãy đọc quy định thực tế của cuộc thi, đặc biệt là:

- Một bài chỉ có điểm khi vượt toàn bộ kiểm thử, hay có điểm theo nhóm kiểm thử?
- Các bài có cùng số điểm không?
- Thời điểm giải xong và các lần nộp sai có ảnh hưởng thứ hạng không?
- Điểm từng nhóm có độc lập không, hay nhóm sau yêu cầu vượt nhóm trước?
- Có giới hạn số lần nộp, khoảng cách giữa các lần nộp hoặc thời điểm ngừng chấm không?
- Bảng xếp hạng có bị đóng băng hoặc cập nhật chậm không?

Không suy ra quy tắc chỉ từ giao diện giống một hệ thống quen thuộc.

### Khi ưu tiên số bài giải trọn vẹn

Nếu tiêu chí chính là số bài vượt toàn bộ kiểm thử, một bài bạn làm đúng trong khoảng 20 phút thường đáng ưu tiên hơn một bài cần 50 phút mà hướng giải còn mơ hồ. Tuy nhiên, không có quy tắc rằng “bài ít dòng mã hơn luôn làm trước”: một công thức ngắn nhưng khó chứng minh có thể rủi ro hơn BFS dài hơn một chút mà bạn hiểu rõ.

Nếu có tính phạt, cần phân biệt:

- Kiểm thử cục bộ trước khi nộp giúp tránh các lần nộp sai không cần thiết.
- Chờ thêm mà không kiểm tra điều gì cụ thể chỉ làm trễ thời điểm được chấp nhận.
- Công thức phạt phụ thuộc cuộc thi; không tự áp dụng một con số cố định cho mọi nơi.

### Khi có điểm từng phần

Một hướng giải chưa đạt ràng buộc đầy đủ vẫn có thể có giá trị nếu nó vượt một nhóm kiểm thử được chấm điểm riêng.

Ví dụ giả định: Bài X có 30 điểm cho `n ≤ 20` và 70 điểm còn lại cho ràng buộc lớn. Bạn có lời giải vét cạn đúng cho nhóm nhỏ trong 12 phút, nhưng chưa biết hướng đầy đủ. Bài Y cho 100 điểm khi giải trọn, dự kiến cần 45 phút.

Không thể quyết định chỉ từ con số 30 và 100. Bạn còn cần biết:

- Còn bao nhiêu thời gian?
- Lời giải nhóm nhỏ có thật sự nằm trong giới hạn không?
- Làm nhóm nhỏ có giúp phát triển lời giải đầy đủ không?
- Bạn có thể quay lại Y sau đó không?
- Điểm nhóm nhỏ có độc lập theo quy định không?

Điểm từng phần phải dựa trên một lời giải đúng trong phạm vi xác định, không phải hy vọng chương trình sai sẽ tình cờ vượt vài kiểm thử.

## 3. Quy trình đọc hai lượt

### Lượt 1: Quét để phân loại

Dành một phần nhỏ đầu cuộc thi để nhìn tất cả các bài. Không có số phút đúng cho mọi bộ đề. Với kỳ thi 120 phút có năm bài, khoảng 6–10 phút là một điểm khởi đầu hợp lý để tự thử, không phải hạn mức bắt buộc.

Với mỗi bài, đọc theo thứ tự sau:

1. **Mục tiêu:** cần xuất một số, một cấu hình, một đường đi hay câu trả lời cho nhiều truy vấn?
2. **Dữ liệu vào và ra:** có bao nhiêu đối tượng, những giá trị nào là bắt buộc?
3. **Ràng buộc:** kích thước lớn nhất, miền giá trị, số bộ kiểm thử, giới hạn tổng kích thước.
4. **Điều kiện đặc biệt:** có trọng số âm không, có cạnh trùng không, các phần tử có thể bằng nhau không?
5. **Ví dụ:** dùng để xác nhận cách hiểu, không dùng để thay thế định nghĩa trong đề.

Nếu đề dài, tạm nén câu chuyện thành một câu toán học. Ví dụ:

> Có một dãy số cố định. Với mỗi truy vấn `l, r`, trả về tổng các phần tử từ `l` đến `r`, kể cả hai đầu.

Câu này giúp nhận ra tổng tiền tố. Nhưng trước khi viết mã, bạn vẫn phải đọc đủ cách đánh chỉ số, miền giá trị và quy tắc xuất.

Lượt quét chỉ cho phép ghi “ứng viên BFS”, “có vẻ tham lam” hoặc “chưa rõ”. Đừng biến một từ khóa quen thành kết luận đã chứng minh.

### Lượt 2: Đọc kỹ các ứng viên đầu

Chọn một hoặc hai bài sáng nhất để kiểm tra sâu hơn. Với bài dự định làm đầu, phải xác nhận:

- Hiểu mọi điều kiện ảnh hưởng đáp án.
- Có thuật toán cụ thể, không chỉ tên kỹ thuật.
- Nêu được vì sao thuật toán đúng.
- Ước lượng được thời gian và bộ nhớ theo ràng buộc.
- Có cách cài đặt và một danh sách kiểm thử ngắn.

Nếu một điều kiện phá hỏng hướng ban đầu, hạ ưu tiên bài đó ngay. Đây là lợi ích của việc đọc kỹ trước khi viết, không phải thời gian bị lãng phí.

Trong bộ đề rất lớn, có thể phải quét nông hơn. Trong bài thi chỉ có vài bài dài và nhiều nhóm điểm, có thể phải đọc kỹ cấu trúc điểm sớm hơn. Giữ mục đích của hai lượt, đừng cứng nhắc về đồng hồ.

## 4. Đọc ràng buộc như một bộ lọc thuật toán

Ràng buộc không tự cho đáp án, nhưng giúp loại những hướng không phù hợp.

### 4.1. Đếm đúng kích thước công việc

Giả sử `n = q = 200000`. Với mỗi truy vấn, nếu cộng lại tối đa `n` phần tử thì trường hợp xấu có thể cần:

```text
n · q = 200000 · 200000 = 40 000 000 000
```

Đó là khoảng 40 tỷ lần xử lý phần tử. Nếu dãy không thay đổi, tổng tiền tố đưa tổng công việc về `O(n + q)`, tức số bước tăng tuyến tính theo tổng số phần tử và truy vấn.

Không dùng quy tắc “một giây bằng đúng bao nhiêu phép tính” như một bảo đảm. Thời gian còn tùy thao tác, ngôn ngữ, máy chấm và cách truy cập bộ nhớ. Khi xếp ưu tiên, cần tìm lời giải có khoảng an toàn, không phải lời giải chỉ vừa đủ theo một phép quy đổi lạc quan.

### 4.2. Đọc giới hạn tổng trên nhiều bộ kiểm thử

Nếu có `t` bộ kiểm thử, đừng chỉ nhìn giới hạn `n` của một bộ.

- Nếu đề giới hạn `Σn ≤ 2·10^5`, tổng xử lý tuyến tính theo `n` thường được đánh giá theo giới hạn tổng này.
- Nếu không có giới hạn tổng, phải xét `t` và kích thước tối đa có thể xảy ra.
- Với `O(n²)`, biết `Σn` thôi chưa cho phép thay trực tiếp thành `O(Σn)`. Chi phí thực là tổng các bình phương.

Đọc nhầm điều này có thể khiến một bài tưởng dễ trở thành bài tốn thời gian hoặc quá giới hạn.

### 4.3. Kiểm tra bộ nhớ trước khi coi bài là “quen”

Giả sử một phương án lưu bảng gồm `2^n · n` giá trị 64 bit. Với `n = 20`, riêng dữ liệu của bảng cần:

```text
2^20 · 20 · 8 = 167 772 160 byte = 160 MiB
```

Nếu giới hạn bộ nhớ là 128 MiB, bảng này đã vượt giới hạn trước khi tính các cấu trúc khác. Việc “đã học DP bitmask” chưa đủ để xếp bài vào nhóm chắc làm được.

Có thể tồn tại cách giảm trạng thái hoặc cách lưu tốt hơn, nhưng nếu bạn chưa tìm ra thì hãy ghi đúng: **hướng hiện tại chưa phù hợp bộ nhớ**. Đừng đưa một cải tiến chưa có vào ước lượng thời gian hoàn thành.

### 4.4. Miền giá trị cũng làm thay đổi rủi ro

Một bài tổng tiền tố rất ngắn vẫn có thể sai vì tràn số. Nếu có tối đa `2·10^5` phần tử, mỗi phần tử có trị tuyệt đối đến `10^9`, trị tuyệt đối của tổng có thể tới `2·10^14`.

Khi cân nhắc bài này, hãy tính cả thời gian chọn kiểu số phù hợp và kiểm thử giá trị lớn. “Thuật toán dễ” không có nghĩa là “không cần kiểm tra”.

## 5. Xếp thứ tự theo mức sẵn sàng, không theo cảm giác

Một cách phân loại thực dụng là:

| Nhóm | Dấu hiệu | Cách xử lý |
|---|---|---|
| Sẵn sàng | Thuật toán rõ, có lập luận đúng, độ phức tạp phù hợp | Ưu tiên triển khai |
| Gần sẵn sàng | Đã có phần lớn hướng giải, còn một câu hỏi cụ thể | Dành một phiên suy nghĩ ngắn |
| Còn mơ hồ | Chỉ nhận ra chủ đề, chưa có thuật toán hoặc chứng minh | Để sau các bài chắc |
| Rủi ro cao | Nhiều trường hợp biên, kỹ thuật chưa vững, hướng hiện tại vượt giới hạn | Chỉ đầu tư khi đáng với mục tiêu điểm |

Trong cùng một nhóm, so sánh thêm ba yếu tố:

1. **Thời gian đến lần nộp có cơ sở đúng:** gồm đọc kỹ, chứng minh, viết mã, kiểm thử và sửa lỗi dự kiến.
2. **Độ tin cậy:** bạn đã giải dạng tương tự và có thể tự giải thích không?
3. **Giá trị theo luật thi:** một bài trọn vẹn, một nhóm điểm, hay cơ hội cải thiện thứ hạng.

Có thể dùng ý niệm:

```text
Mức hấp dẫn gần đúng ≈ (điểm có thể đạt · độ tin cậy) / thời gian cần thêm
```

Đây chỉ là công cụ so sánh, không phải công thức tối ưu bắt buộc. Các con số về độ tin cậy thường là phán đoán cá nhân. Một ước lượng “cao / vừa / thấp” thành thật hữu ích hơn xác suất có nhiều chữ số nhưng không có căn cứ.

Ngoài ra, thời gian còn lại là giới hạn cứng. Một bài có tỷ lệ hấp dẫn nhưng cần ít nhất 40 phút không phù hợp khi chỉ còn 15 phút và không có điểm từng phần.

### Không dùng các dấu hiệu yếu làm quyết định chính

- **Thứ tự chữ cái:** bài A không được bảo đảm dễ nhất.
- **Độ dài đề:** câu chuyện dài có thể quy về BFS rất chuẩn.
- **Độ dài mã dự kiến:** mã ngắn vẫn có thể chứa ý tưởng khó.
- **Số người giải:** nhiều người giải là tín hiệu đáng đọc lại, không phải bằng chứng bạn sẽ làm nhanh.
- **Chủ đề yêu thích:** thích đồ thị không làm mọi bài đồ thị trở nên phù hợp.

Bảng xếp hạng, nếu có, chỉ là nguồn thông tin bổ sung. Số người giải còn phụ thuộc thời điểm, nhóm thí sinh và trạng thái cập nhật. Nếu xem bảng liên tục mà không thay đổi được quyết định nào, nó đang lấy mất thời gian giải bài.

## 6. Ví dụ chọn thứ tự trong một cuộc thi 120 phút

Xét một cuộc thi giả định có năm bài, chỉ tính một bài khi vượt toàn bộ kiểm thử. Tiêu chí chính là số bài giải được. Các ước lượng dưới đây thuộc về một thí sinh cụ thể, không phải độ khó tuyệt đối của bài.

| Bài | Dữ kiện quan trọng sau khi đọc kỹ | Ước lượng để hoàn tất | Độ tin cậy hiện tại |
|---|---|---:|---|
| A | Dãy cố định, truy vấn tổng đoạn; `n, q ≤ 2·10^5` | 18–25 phút | Cao: tổng tiền tố, cần số 64 bit |
| B | Chọn nhiều khoảng không giao nhau nhất; `n ≤ 2·10^5` | 25–40 phút | Vừa: biết chọn theo đầu phải, cần chốt quy tắc đầu mút |
| C | Lộ trình qua mọi đỉnh; `n ≤ 20`, bộ nhớ 128 MiB | Trên 45 phút, chưa chắc | Thấp: bảng DP dự kiến vượt bộ nhớ |
| D | Ít cạnh nhất trên đồ thị không trọng số; `n ≤ 2·10^5, m ≤ 4·10^5` | 20–30 phút | Cao: BFS, dùng danh sách kề |
| E | Quan hệ hình học giữa các đường tròn | Trên 50 phút, chưa chắc | Thấp: chưa kiểm soát được trường hợp biên |

Thứ tự ban đầu hợp lý là **A → D → B → đánh giá lại C và E**.

Lý do cụ thể:

- A có phương án `O(n + q)`, ít rủi ro cài đặt, là ứng viên lấy một bài chắc.
- D có phương án `O(n + m)`. Đề có thể dài nhưng hạt nhân và cách xử lý đã rõ.
- B có triển vọng tốt nhưng còn điều kiện cần xác nhận; không nên đứng trước hai bài đã sẵn sàng.
- C và E chưa có cơ sở để dự đoán thời điểm hoàn tất. Không lấy thời gian lạc quan của chúng để lập kế hoạch chính.

Một lịch làm việc minh họa:

| Khoảng thời gian | Mục tiêu |
|---|---|
| Phút 0–8 | Quét năm bài, đọc kỹ A và D |
| Phút 8–30 | Hoàn tất và kiểm thử A |
| Phút 30–58 | Hoàn tất và kiểm thử D |
| Phút 58–95 | Đọc lại điều kiện, chứng minh và triển khai B |
| Phút 95–120 | Kiểm tra trạng thái; sửa lỗi có mục tiêu hoặc chọn phần việc khả thi tiếp theo |

Các mốc là **điểm đánh giá**, không phải lời cam kết rằng mọi bài sẽ đúng giờ. Nếu A hoàn thành sớm, chuyển ngay sang D. Nếu A gặp một lỗi cụ thể có thể khoanh vùng, có thể điều chỉnh mốc thay vì bỏ máy móc.

Nếu đã giải được A, D, B ở phút 95, đừng tự động mở C vì C đứng trước E trong danh sách. Hãy hỏi lại: với 25 phút còn lại, có bài nào nay đã có hướng khả thi không? Nếu chưa, kiểm tra các lần nộp đang chờ hoặc một lời giải còn nghi ngờ sẽ hữu ích hơn lao vào một kế hoạch không thể hoàn tất. Khi mọi bài đã nộp đều được chấp nhận và không có việc kiểm tra còn giá trị, có thể dùng thời gian còn lại để tìm ý tưởng mới.

## 7. Quy tắc đổi bài khi bị kẹt

Chọn đúng lúc đầu chưa đủ. Bạn còn cần tránh biến một bài thành nơi hút hết thời gian.

### 7.1. Đặt mục tiêu cho từng phiên

Thay vì “nghĩ B thêm một chút”, hãy đặt câu hỏi có thể kiểm tra:

> Trong khoảng 10 phút tới, mình cần xác định hai khoảng chạm đầu mút có xung đột không và viết được lập luận đổi chỗ cho cách chọn khoảng kết thúc sớm nhất.

Nếu hết phiên mà vẫn chỉ lặp lại cùng ý tưởng, ghi lại điểm vướng rồi chuyển sang bài sẵn sàng khác.

Một ghi chú tạm dừng hữu ích:

```text
B:
- Đã hiểu mục tiêu tối đa số khoảng.
- Điều kiện đầu mút đã xác nhận từ đề.
- Đang kiểm tra lập luận chọn khoảng kết thúc sớm nhất.
- Chưa viết mã.
- Lần sau: thử thay khoảng đầu của một nghiệm tối ưu bằng khoảng kết thúc sớm nhất.
```

Ghi chú này giảm chi phí đọc lại khi quay về. Không cần giữ toàn bộ bài trong trí nhớ khi đang giải D.

### 7.2. Phân biệt ba loại bế tắc

| Bế tắc | Dấu hiệu | Quyết định phù hợp |
|---|---|---|
| Hiểu đề | Không xác định được kết quả trên ví dụ nhỏ | Đọc lại định nghĩa, tự mô phỏng trước khi lập trình |
| Thuật toán | Hiểu yêu cầu nhưng chưa có cách đúng hoặc đủ nhanh | Giới hạn phiên suy nghĩ, cân nhắc chuyển bài |
| Cài đặt | Có thuật toán rõ nhưng mã cho kết quả sai | Tạo ca nhỏ phân biệt đúng/sai, khoanh vùng lỗi |

Một lỗi cài đặt với phản ví dụ gồm ba phần tử khác hẳn một thuật toán chưa chứng minh. Đừng gán cùng một hạn mức cứng cho cả hai.

### 7.3. So sánh chi phí tương lai, không tiếc thời gian đã mất

Giả sử bạn đã dành 25 phút cho B nhưng vẫn chưa có thuật toán đúng. D chưa làm và dự kiến cần 25 phút với độ tin cậy cao.

“Đã mất nhiều công cho B” không làm B dễ hoàn thành hơn. Cần so sánh:

- Từ **bây giờ**, B còn cần bao nhiêu công việc và bất định?
- Từ **bây giờ**, D có thể đem lại kết quả gì?
- Sau khi làm D, còn cơ hội quay lại B không?

Cũng không nên chuyển bài chỉ vì vừa gặp một lỗi nhỏ. Nếu bạn đã tìm đúng nguyên nhân và cần vài phút để sửa, hoàn tất sửa lỗi có thể là lựa chọn tốt nhất. Thay đổi thứ tự phải dựa trên thông tin mới, không chỉ trên sự bực bội.

## 8. Sau một lần nộp, cập nhật bản đồ bài

Kết quả chấm là thông tin để ra quyết định tiếp theo:

- **Được chấp nhận:** đánh dấu hoàn tất và chuyển bài. Không tiếp tục chỉnh một lời giải đã đúng chỉ để làm nó đẹp hơn trong lúc thi.
- **Sai đáp án:** trước hết phân loại nghi ngờ: hiểu nhầm đề, chứng minh sai, hay lỗi cài đặt. Tìm một phản ví dụ nhỏ thay vì sửa ngẫu nhiên.
- **Quá thời gian:** kiểm tra lại độ phức tạp theo trường hợp xấu và tổng dữ liệu. Không mặc định thay vài thao tác nhập xuất sẽ cứu một thuật toán sai bậc.
- **Vượt bộ nhớ hoặc lỗi chạy:** xem lại lượng lưu trữ, chỉ số, kích thước ngăn xếp và dữ liệu biên.
- **Đang chờ chấm:** nếu quy định cho phép, dùng thời gian cho việc đọc bài kế tiếp; không coi kết quả chưa có là đã được chấp nhận.

Đừng sửa đồng thời nhiều giả thuyết rồi nộp lại mà không biết thay đổi nào có ý nghĩa. Nếu một bài đang ngốn thời gian gỡ lỗi nhưng còn một bài khác đã sẵn sàng, hãy áp dụng lại quy tắc so sánh chi phí cần thêm.

## 9. Bài tập tự luyện

### Tình huống 1: Đề dài hay hướng rõ?

Bạn còn 50 phút, chưa làm hai bài sau:

- P có đề dài ba trang, nhưng sau khi đọc đã xác nhận là tìm đường đi ít cạnh nhất trên đồ thị không trọng số. Bạn thành thạo BFS và dự kiến cần 20 phút.
- Q có đề nửa trang, yêu cầu tối ưu một biểu thức. Bạn chưa có thuật toán và mới kiểm tra được vài ví dụ.

Hãy chọn bài trước, nêu lý do và đặt một điểm đánh giá.

### Tình huống 2: Nhận diện rủi ro bộ nhớ

Một bài có `n ≤ 20`, giới hạn 128 MiB. Bạn định lưu bảng `dp[1 << n][n]`, mỗi ô 8 byte.

1. Bảng cần bao nhiêu MiB ở kích thước tối đa?
2. Có nên xếp bài vào nhóm “sẵn sàng” chỉ vì đã nhớ công thức chuyển DP không?
3. Nên ghi gì vào phiếu đọc?

### Tình huống 3: Thời gian còn lại và điểm từng phần

Cuộc thi giả định còn 18 phút, hai bài chưa làm:

- R có một nhóm độc lập trị giá 20 điểm, bạn có thuật toán đúng cho nhóm đó và dự kiến cần 10 phút cả kiểm thử.
- S chỉ có điểm khi giải trọn, bạn ước lượng cần ít nhất 30 phút.

Bạn chọn gì nếu mục tiêu là tăng điểm trước khi hết giờ? Điều kiện nào trong quy định phải kiểm tra trước?

### Tự đối chiếu

**Tình huống 1:** Ưu tiên P vì có thuật toán phù hợp và thời gian hoàn tất có căn cứ. Độ dài câu chuyện không phải tiêu chí chính. Có thể đặt mốc kiểm tra sau khoảng 10 phút triển khai: đã có mã lõi chưa, có phát hiện điều kiện mới phá BFS không? Dành đủ thời gian kiểm thử trước khi nộp.

**Tình huống 2:** Bảng cần 160 MiB, chưa tính phần còn lại của chương trình, nên không phù hợp giới hạn 128 MiB. Chưa được coi là sẵn sàng. Ghi “có hướng DP bitmask, cách lưu hiện tại vượt bộ nhớ; cần giảm trạng thái hoặc tìm cách khác”. Không tự giả định rằng giảm bộ nhớ luôn dễ.

**Tình huống 3:** Với các ước lượng đã cho, ưu tiên nhóm nhỏ của R vì có cơ hội hoàn tất trước hạn. Cần xác nhận nhóm được chấm độc lập, lời giải thỏa đầy đủ giới hạn của nhóm và việc nộp vẫn còn hợp lệ. Đây là quyết định theo tình huống, không phải quy tắc luôn chọn điểm từng phần trước.

## 10. Checklist mang vào buổi thi thử

Trước khi bắt đầu viết bài đầu tiên:

- [ ] Đã đọc luật điểm, phạt và nhóm kiểm thử có liên quan.
- [ ] Đã nhìn qua toàn bộ bộ đề.
- [ ] Mỗi bài có một dòng mục tiêu và ràng buộc chính.
- [ ] Bài được chọn có thuật toán cụ thể, lập luận đúng và tài nguyên phù hợp.
- [ ] Ước lượng đã tính cả kiểm thử, không chỉ thời gian gõ mã.
- [ ] Có bài dự phòng và một mốc đánh giá lại.

Khi đổi bài:

- [ ] Có thông tin mới làm thay đổi ưu tiên, hoặc phiên hiện tại không tạo thêm tiến triển.
- [ ] Đã ghi rõ phần làm xong và nút thắt để quay lại nhanh.
- [ ] Đang so sánh công việc còn lại, không cố “gỡ vốn” thời gian đã mất.

Sau buổi thi thử, ghi lại thứ tự dự kiến, thứ tự thực tế và nguyên nhân đổi bài. Đối chiếu thời gian ước lượng với thời gian thật để cải thiện lần sau.

Nguyên tắc cốt lõi: **đọc rộng để có lựa chọn, đọc kỹ trước khi triển khai, và giải theo mức sẵn sàng cùng giá trị thực tế trong thời gian còn lại.**
