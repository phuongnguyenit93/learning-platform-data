# Set, timer và cách ánh xạ từ StatsD/DogStatsD

Bạn muốn biết có bao nhiêu giá trị khác nhau xuất hiện trong một khoảng và một thao tác mất bao lâu. StatsD/DogStatsD có kiểu gửi phù hợp cho hai nhu cầu này: **Set** và **timer**. Tuy nhiên, kết quả trong Datadog thường đã được tổng hợp, không còn là danh sách mọi phần tử hoặc mọi lần đo ban đầu.

Set có thể trở thành một gauge đếm distinct trong phạm vi thu thập. Timer trong DogStatsD đi theo cơ chế histogram và có thể sinh nhiều metric tổng hợp. Hiểu đường ánh xạ giúp bạn tránh cộng sai số người dùng, đọc sai đơn vị hoặc lấy trung bình các phân vị cục bộ.

Bài học sử dụng các cửa sổ và số liệu minh họa. Cấu hình tổng hợp, danh sách kết quả và cách xuất metrics có thể khác giữa server StatsD, DogStatsD và những exporter khác.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Đọc payload Set và timer trong StatsD/DogStatsD.
- Giải thích Set đang đếm distinct theo phạm vi nào.
- Phân biệt phần tử của Set với tag của metric.
- Giải thích timer DogStatsD được ánh xạ sang histogram và các metric dẫn xuất.
- Chọn đơn vị thời gian và ranh giới thao tác nhất quán.
- Nhận diện giới hạn của distinct và phân vị đã tổng hợp cục bộ.
- Thiết kế một phép thử nhỏ để xác nhận dữ liệu từ client tới giao diện.

Bạn nên biết tên metric, tag và cửa sổ thu thập. Chưa cần gửi dữ liệu vào organization thật để thực hiện bài tập.

## 2. StatsD và DogStatsD: cùng nền tảng cú pháp, cần kiểm tra phần mở rộng

Một payload metric thường có hình dạng cơ bản:

```text
<metric_name>:<value>|<type>
```

Ví dụ:

```text
lab.unique_members:member-a|s
lab.operation_duration_ms:120|ms
```

DogStatsD bổ sung những khả năng như tag theo cú pháp được hỗ trợ:

```text
lab.unique_members:member-a|s|#env:lab,service:type-demo
lab.operation_duration_ms:120|ms|#env:lab,service:type-demo
```

Trong bài:

- `s` chỉ Set.
- `ms` chỉ timer với giá trị thời lượng theo mili giây.
- Phần `|#...` là các tag của ngữ cảnh metric trong DogStatsD.

Không mặc định mọi server tự gọi là StatsD đều xử lý mọi phần mở rộng DogStatsD. Một exporter có thể đổi tên, hậu tố, loại metric hoặc cách tổng hợp.

Trước khi đọc kết quả, xác định client đang gửi tới DogStatsD của Datadog Agent, một server StatsD khác hay một bộ chuyển đổi trung gian.

## 3. Set đếm những giá trị khác nhau đã nhận

Set thu nhận các phần tử và tạo kết quả về số giá trị khác nhau trong ngữ cảnh cùng cửa sổ xử lý.

Giả sử một DogStatsD nhận:

```text
lab.unique_members:member-a|s|#env:lab
lab.unique_members:member-a|s|#env:lab
lab.unique_members:member-b|s|#env:lab
lab.unique_members:member-c|s|#env:lab
```

Có bốn lần gửi nhưng chỉ ba phần tử khác nhau. Trong cửa sổ và ngữ cảnh đang xét, kết quả distinct là 3.

Với luồng Set DogStatsD, kết quả được biểu diễn như một giá trị gauge về số distinct theo cơ chế thu thập. Nó không trở thành bốn sự kiện counter chỉ vì có bốn payload.

### Set khác counter

```text
Counter:
Đếm số lần xuất hiện hoặc lượng increment.

Set:
Đếm số giá trị khác nhau đã quan sát được trong phạm vi.
```

Nếu cùng request ID được gửi hai lần, counter có thể ghi nhận hai lần gửi, còn Set có thể chỉ ghi một ID trong cùng phạm vi. Hai số trả lời hai câu hỏi khác nhau.

Không dùng Set thay counter chỉ để “loại trùng” nếu chưa xác định ID có thực sự đại diện cùng một sự kiện và phạm vi khử trùng có đáp ứng nhu cầu hay không.

## 4. Phần tử Set khác tag metric

So sánh:

```text
lab.unique_members:member-a|s|#env:lab,service:type-demo
lab.unique_members:member-b|s|#env:lab,service:type-demo
```

`member-a` và `member-b` là hai giá trị đưa vào cùng Set. Các tag giống nhau nên chúng thuộc cùng ngữ cảnh theo mô hình ví dụ.

Nếu đổi thành:

```text
lab.unique_members:member-a|s|#env:lab,service:type-demo,user_id:member-a
lab.unique_members:member-b|s|#env:lab,service:type-demo,user_id:member-b
```

Bạn đã tách dữ liệu thành hai ngữ cảnh tag. Mỗi Set có thể chỉ thấy một phần tử, còn số chuỗi metric tăng theo người dùng.

### Hai loại cardinality khác nhau

| Phạm vi | Điều đang tăng | Tác động cần đánh giá |
| --- | --- | --- |
| Các phần tử trong một Set | Số giá trị distinct đầu vào | Bộ nhớ hoặc tài nguyên tổng hợp, lưu lượng và dữ liệu nhạy cảm ở nơi thu nhận |
| Các tổ hợp tag | Số ngữ cảnh hoặc chuỗi metric | Mức sử dụng metrics, truy vấn và khả năng quản lý |

Một Set có nhiều phần tử không tự tạo một tag metric cho từng phần tử nếu tag được giữ cố định. Tuy vậy, bộ thu thập vẫn phải xử lý dữ liệu đầu vào đó theo implementation.

Không đưa ID vào tag chỉ vì đang muốn đếm ID bằng Set.

## 5. Distinct cục bộ không tự thành distinct toàn hệ thống

Giả sử hai Agent nhận dữ liệu:

| Agent | Các phần tử đã thấy | Số distinct cục bộ |
| --- | --- | --- |
| A | `member-a`, `member-b` | 2 |
| B | `member-b`, `member-c` | 2 |

Toàn hệ thống có ba phần tử khác nhau. Cộng hai gauge cho ra 4 vì `member-b` bị đếm ở cả hai nơi.

Lấy trung bình cho ra 2, lấy lớn nhất cũng cho ra 2. Không phép nào trong ba phép đó khôi phục đúng tập hợp toàn cục trong ví dụ.

### Cửa sổ thời gian cũng là một ranh giới

Một Agent thấy `member-a`, `member-b` trong cửa sổ đầu và `member-b`, `member-c` trong cửa sổ tiếp theo. Cộng số distinct hai cửa sổ cho ra 4, trong khi distinct của cả hai cửa sổ là 3.

Khi chỉ còn số đếm mỗi cửa sổ, bạn đã không còn tập phần tử để thực hiện phép hợp đầy đủ.

### Cần chọn công cụ theo câu hỏi

Nếu cần số distinct chính xác hoặc một ước lượng hợp nhất được qua nhiều nguồn và khoảng thời gian, chọn giải pháp dữ liệu có khả năng tương ứng. Có thể cần dữ liệu sự kiện hoặc cấu trúc tổng hợp được thiết kế để hợp nhất distinct, cùng chính sách lưu và quyền phù hợp.

Không gọi một tổng gauge Set là “người dùng duy nhất mỗi ngày toàn hệ thống” nếu chưa chứng minh phạm vi và phép hợp là đúng.

## 6. Độ đầy đủ và quyền riêng tư của Set

Set chỉ biết những giá trị thực sự đến nơi tổng hợp. Nếu payload mất trên đường, lọc hoặc chọn mẫu, kết quả có thể khác distinct thật.

Không sampling tùy tiện dữ liệu Set rồi kỳ vọng số distinct không thay đổi. Muốn ước lượng distinct từ dữ liệu chọn lọc cần một phương pháp và giả định phù hợp, không chỉ nhân kết quả bằng một hệ số chung.

Các phần tử cũng có thể là định danh nhạy cảm. Việc metric đầu ra chỉ là một số không có nghĩa các ID chưa từng được gửi tới bộ thu nhận.

Hash một ID có thể thay đổi biểu diễn nhưng không tự giảm số phần tử khác nhau hoặc loại bỏ mọi yêu cầu bảo vệ dữ liệu. Nếu không cần danh tính người dùng, chọn dữ liệu đầu vào khác đáp ứng câu hỏi mà hạn chế thông tin cá nhân.

## 7. Timer đo thời lượng một thao tác

Payload timer minh họa:

```text
lab.operation_duration_ms:120|ms|#env:lab,service:type-demo,operation:checkout
```

Trong ngữ cảnh này, 120 là một quan sát thời lượng 120 mili giây. Nó không có nghĩa 120 lần checkout.

Timer cần một ranh giới đo rõ:

```text
Bắt đầu:
Trước thao tác cần đo.

Kết thúc:
Khi thao tác đã hoàn tất theo định nghĩa.
```

Ví dụ, đo thời gian đưa việc vào hàng đợi khác với đo thời gian việc được worker xử lý xong. Cả hai đều có ích nếu được đặt tên và diễn giải đúng.

### Dùng đồng hồ phù hợp để đo elapsed time

Khi đo thời lượng trong một tiến trình, ưu tiên đồng hồ đơn điệu mà runtime cung cấp. Chênh lệch thời gian theo đồng hồ lịch có thể bị ảnh hưởng bởi điều chỉnh đồng hồ.

Mô hình tính:

```text
elapsed_ms = (monotonic_end - monotonic_start) × hệ số đổi sang mili giây
```

Hệ số phụ thuộc đơn vị API nguồn. Java `System.nanoTime()` trả độ đo ở thang nano giây; một API khác có thể trả giây. Không dùng cùng một hệ số cho mọi thư viện.

## 8. Đơn vị của client phải được kiểm tra

Timer wire type `ms` biểu diễn mili giây trong luồng đang xét. Nhưng phương thức ở thư viện client có thể nhận giá trị hoặc đối tượng thời lượng theo cách riêng.

Ví dụ một helper có thể tự đo giây rồi đổi sang ms trước khi gửi; một hàm khác có thể yêu cầu caller đã truyền ms.

Trước khi sử dụng client:

- Tham số đầu vào có đơn vị gì?
- Helper có tự chuyển đơn vị không?
- Payload cuối cùng dùng kiểu nào?
- Tên metric và metadata có khớp giá trị không?

Đo một thao tác khoảng 100 ms nhưng gửi 0,1 với type `ms` sẽ tạo dữ liệu nhỏ hơn dự kiến nếu 0,1 vốn là số giây chưa được đổi.

Đổi tên metric hoặc gán đơn vị trên biểu đồ không tự sửa giá trị số gửi sai.

## 9. Timer DogStatsD được xử lý theo histogram

Trong DogStatsD, timer đi theo cơ chế histogram cho các quan sát thời lượng. Bộ thu thập có thể tạo nhiều metric tổng hợp thay vì lưu mọi lần đo như một event riêng.

Giả sử trong một cửa sổ 10 giây nhận:

```text
lab.operation_duration_ms:100|ms
lab.operation_duration_ms:200|ms
lab.operation_duration_ms:300|ms
```

Có ba quan sát, với trung bình 200 ms và lớn nhất 300 ms.

Các kết quả có thể gồm những hậu tố như `.avg`, `.count`, `.max` và phân vị tùy cấu hình hỗ trợ. Danh sách thực tế phải được kiểm tra trên pipeline đang dùng.

| Kết quả | Ý nghĩa minh họa | Cần đọc đúng |
| --- | --- | --- |
| `.avg` | Trung bình thời lượng trong ngữ cảnh tổng hợp | Không phải tổng thời gian của mọi request |
| `.max` | Thời lượng lớn nhất đã được tổng hợp | Không phải phân vị của toàn dịch vụ |
| `.count` | Số quan sát, có thể được chuẩn hóa theo thời gian trong luồng DogStatsD | Không phải tổng các giá trị thời lượng |
| Metric phân vị | Phân vị theo tập quan sát cục bộ và cấu hình | Không được trung bình tùy ý giữa nguồn |

Trong cửa sổ ví dụ, phần số lượng liên quan ba quan sát. Nếu được biểu diễn như rate theo 10 giây, nó tương ứng khoảng 0,3 quan sát/giây. Nó không phải 600 ms hay ba quan sát mỗi giây.

### Timer không giữ ID từng request

Sau tổng hợp, bạn có số liệu để theo dõi hành vi nhưng không mặc nhiên tìm lại được lần request cụ thể từ metric timer. Muốn điều tra một lần thực thi, sử dụng logs hoặc traces theo thiết kế và dữ liệu còn được giữ.

Không thêm request ID vào mọi tag timer để bù cho giới hạn này; cách đó có thể làm số tổ hợp metric tăng rất mạnh.

## 10. Trung bình phân vị cục bộ không phải phân vị toàn cục

Giả sử:

- Agent A nhận 1.000 quan sát, mỗi quan sát khoảng 10 ms.
- Agent B nhận 10 quan sát, mỗi quan sát khoảng 1.000 ms.

P95 cục bộ có thể gần 10 ms ở A và 1.000 ms ở B. Trung bình hai P95 là 505 ms.

Nhưng trong toàn bộ 1.010 quan sát, đại đa số có giá trị khoảng 10 ms. P95 toàn tập trong ví dụ gần 10 ms, không phải 505 ms.

Khi đã chỉ giữ phân vị cục bộ, thông tin cần để hợp nhất phân vị có thể không còn. Đây là giới hạn dữ liệu, không phải vấn đề có thể sửa bằng đổi kiểu biểu đồ.

### Trung bình có thể cần trọng số

Nếu có trung bình và số lượng tương ứng đầy đủ trên cùng phạm vi, có thể tính trung bình có trọng số:

```text
(1.000 × 10 + 10 × 1.000) / 1.010 ≈ 19,8 ms
```

Trung bình đơn giản hai giá trị trung bình cho ra 505 ms, khác hẳn kết quả trên.

Khi số lượng được biểu diễn dạng rate, cần đưa về cùng cửa sổ và đọc đúng ngữ nghĩa trước khi dùng làm trọng số. Không trộn số đếm một cửa sổ với rate của cửa sổ khác.

### Khi cần phân vị qua nhiều nguồn

Cân nhắc cách thu thập hỗ trợ tổng hợp phân bố phù hợp, chẳng hạn distribution theo khả năng Datadog đang dùng. Kiểm tra cấu hình phân vị, tập tag và mức sử dụng liên quan.

Chuyển loại thu thập chỉ ảnh hưởng dữ liệu được tạo theo cơ chế mới; nó không khôi phục mọi quan sát từ những histogram cũ đã tổng hợp.

## 11. Ranh giới thời gian thay đổi ý nghĩa của timer

Một số câu hỏi dễ bị trộn:

| Phép đo | Ranh giới |
| --- | --- |
| Thời gian tiếp nhận | Từ lúc vào handler tới lúc chấp nhận công việc |
| Thời gian xử lý | Từ lúc worker bắt đầu tới khi xử lý xong |
| Thời gian chờ hàng đợi | Từ lúc xếp hàng tới khi bắt đầu xử lý |
| Thời gian toàn hành trình | Từ điểm bắt đầu đã định nghĩa tới kết quả cuối cần quan sát |

Một timer kết thúc khi enqueue không phản ánh thời gian xử lý nền. Với công việc bất đồng bộ, cần kết thúc phép đo ở đúng thời điểm hoặc thiết kế dữ liệu cho các giai đoạn riêng.

Elapsed time cũng không phải CPU time. Một thao tác chờ mạng hoặc `sleep` có thể kéo dài trong khi CPU thấp.

Nếu nhiều thao tác chạy song song hoặc lồng nhau, cộng tất cả thời lượng không tự bằng thời gian người dùng chờ. Traces có thể bổ sung cấu trúc thực thi để giải thích.

### Đo cả đường thành công và thất bại

Nếu chỉ ghi timer sau khi thành công, những request lỗi hoặc exception có thể biến mất khỏi tập thời lượng. Khi nhu cầu yêu cầu bao phủ cả hai, thiết kế ghi nhận theo ranh giới phù hợp, chẳng hạn cơ chế hoàn tất hoặc `finally` của ngôn ngữ.

Tag kết quả nên là tập hữu hạn, không dùng toàn bộ thông báo lỗi động. Khi so sánh, biết tập timer có gồm lỗi và timeout hay không.

## 12. Ánh xạ qua một server StatsD khác cần được xác nhận

Một ứng dụng có thể gửi `|ms` tới server StatsD rồi server đó xuất dữ liệu sang backend. Đường này có thể có cấu hình tên, đơn vị và bộ tổng hợp riêng.

Không giả định các metric sẽ có đúng tên và kiểu như khi gửi trực tiếp tới DogStatsD của Agent.

Kiểm tra:

```text
Client và đơn vị đầu vào
→ Payload wire
→ Server nhận
→ Cửa sổ và phép tổng hợp
→ Exporter / backend mapping
→ Tên, kiểu, đơn vị metric tại Datadog
→ Truy vấn đang sử dụng
```

Một metric có hậu tố `.count` có thể đang biểu diễn số quan sát mỗi giây trong một luồng, nhưng luồng khác có thể xuất theo cách khác. Phải đọc hợp đồng dữ liệu của nguồn.

Cùng tên metric nhưng thay đường xuất là một thay đổi cần đánh giá lại, không chỉ đổi địa chỉ đích.

## 13. Phép thử nhỏ để xác nhận ánh xạ

Dùng tên metric lab riêng và một tập tag cố định. Không thử thay đổi kiểu của metric production đang được monitor sử dụng.

### Thử Set

Trong một khoảng thu thập được kiểm soát, gửi các phần tử:

```text
member-a, member-a, member-b
```

Kỳ vọng khái niệm: ba payload, hai phần tử khác nhau trong cùng ngữ cảnh và cửa sổ. Kiểm tra kết quả gauge cùng ranh giới xử lý thực tế.

### Thử timer

Gửi ba quan sát được biết trước:

```text
100 ms, 200 ms, 300 ms
```

Kỳ vọng khái niệm: ba quan sát, trung bình 200 ms, max 300 ms trong cùng tập tổng hợp. Phần số lượng phải được đọc theo đơn vị và cửa sổ.

### Ghi bằng chứng

- Thời gian gửi và múi giờ.
- Agent hoặc server nhận.
- Cấu hình tổng hợp liên quan.
- Tên metric đầu vào và đầu ra.
- Kiểu trong Datadog và đơn vị.
- Truy vấn, rollup và tập tag.

Các payload có thể rơi qua ranh giới flush nên kết quả có thể bị chia thành nhiều cửa sổ. Nếu vậy, giải thích bằng thời gian và cơ chế xử lý trước khi kết luận sai kiểu.

Không tăng tải hoặc lặp vô hạn. Một tập nhỏ có dấu mốc đủ rõ thường hữu ích hơn nhiều dữ liệu khó kiểm soát.

## 14. Cardinality, chi phí và dữ liệu nhạy cảm

Set và timer có các loại chi phí khác nhau ở từng chặng:

- Set cần xử lý các phần tử distinct trong phạm vi tổng hợp.
- Timer/histogram có thể sinh nhiều metric dẫn xuất.
- Mọi tổ hợp tag bổ sung có thể tăng số ngữ cảnh metric.
- Logs hoặc traces giữ chi tiết riêng có mức sử dụng và thời gian lưu riêng.

Không suy ra chi phí chỉ từ số tên metric trong mã nguồn. Cần xem dữ liệu đầu ra, loại metric, tag và mô hình sử dụng của sản phẩm.

Tránh đặt user ID, session ID hoặc request ID vào tag mặc định của mọi timer. Với Set, việc ID nằm ở giá trị thay vì tag cũng vẫn cần đánh giá dữ liệu được truyền tới nơi thu nhận.

Các giá trị trong bài là dữ liệu giả. Không dùng token, email hoặc thông tin nhạy cảm làm phần tử lab.

## 15. Bảng lỗi diễn giải thường gặp

| Nhận định | Vì sao chưa đúng? | Cách kiểm tra |
| --- | --- | --- |
| Set đếm số payload | Set đếm phần tử khác nhau trong phạm vi | Gửi phần tử lặp và so sánh |
| Cộng Set nhiều Agent là distinct toàn hệ thống | Một phần tử có thể xuất hiện ở nhiều nơi | Kiểm tra tập hợp và mô hình hợp nhất |
| Set không ảnh hưởng cardinality | Tag và phần tử là hai phạm vi khác nhau | Kiểm tra cả tài nguyên tổng hợp lẫn số tổ hợp tag |
| Timer 120 nghĩa là 120 request | 120 là một giá trị thời lượng | Xem kiểu `ms` và đơn vị |
| `.count` của timer là tổng thời lượng | Nó liên quan số quan sát theo mapping | Đọc metadata và truy vấn |
| Trung bình P95 từng Agent là P95 dịch vụ | Phân vị không hợp nhất như vậy | Dùng dữ liệu phân bố phù hợp |
| Đổi tên sang `_ms` là đổi đơn vị | Giá trị số chưa được chuyển | Kiểm tra client và payload |
| Logs có cùng tên service nên tự tìm được request từ timer | Timer không giữ danh tính từng lần thực thi | Thiết kế logs/traces và correlation phù hợp |

## 16. Bài tập thực hành tư duy

Hai Agent nhận dữ liệu trong hai cửa sổ:

```text
Cửa sổ 1:
Agent A: user-a, user-b
Agent B: user-b, user-c

Cửa sổ 2:
Agent A: user-a
Agent B: user-c, user-d
```

Hãy trả lời:

1. Số distinct cục bộ ở từng Agent và cửa sổ là bao nhiêu?
2. Distinct của toàn tập phần tử là bao nhiêu?
3. Vì sao chỉ cộng các gauge cục bộ không khôi phục được distinct đó?
4. Điều gì thay đổi nếu thêm mỗi user ID làm tag của Set?

Tiếp theo, một client đo 0,2 giây nhưng gửi payload timer `0.2|ms`:

5. Sai lệch đơn vị là gì?
6. Payload phải biểu diễn giá trị nào nếu dùng ms?
7. Cần kiểm tra metric dẫn xuất nào và đọc phần số lượng ra sao?
8. Nếu chỉ ghi timer cho request thành công, tập dữ liệu có giới hạn gì?

Bài làm đạt yêu cầu khi phân biệt phạm vi distinct, giá trị với tag, đơn vị wire và số quan sát với tổng thời lượng.

## 17. Tự kiểm tra

1. Set và counter trả lời hai câu hỏi khác nhau nào?
2. Vì sao Set đầu ra là một số không có nghĩa collector chưa từng nhận ID?
3. Distinct cục bộ bị giới hạn bởi Agent, tag và cửa sổ như thế nào?
4. Timer DogStatsD có quan hệ gì với histogram?
5. Vì sao timer có thể xuất hiện thành nhiều metric trong giao diện?
6. Một client helper có thể làm bạn nhầm đơn vị ở bước nào?
7. Vì sao trung bình P95 không phải P95 toàn tập?
8. Ranh giới đo bất đồng bộ cần được thiết kế ra sao?
9. Khi chuyển từ server StatsD này sang DogStatsD, cần kiểm tra lại những lớp ánh xạ nào?

Hãy trả lời bằng một tập đầu vào cụ thể, phạm vi tổng hợp và dữ liệu đầu ra mong đợi. Cách này giúp Set và timer trở thành công cụ đo có ý nghĩa thay vì chỉ là những ký hiệu trong payload.
