# Tổ chức virtual contest và luyện trong điều kiện giới hạn thời gian

## Mục tiêu của buổi luyện

Một **virtual contest** là buổi làm lại một bộ đề cũ với đồng hồ chạy liên tục, quy tắc tra cứu và chấm điểm được chốt từ trước, gần giống một kỳ thi thật. Kết quả quan trọng không chỉ là số bài được chấp nhận (AC), mà còn là chất lượng quyết định: đọc bài nào trước, khi nào bắt đầu viết mã, lúc nào đổi bài và cách xử lý một lần nộp sai.

Sau bài này, bạn có thể:

- Chuẩn bị một buổi virtual đủ nghiêm túc để kết quả có giá trị so sánh.
- Phân bổ thời gian dựa trên mức độ chắc chắn, ràng buộc và tiến độ thực tế.
- Ghi lại các quyết định mà không làm gián đoạn việc giải đề.
- Biến kết quả chấm thành một kế hoạch sửa điểm yếu, thay vì chỉ ghi nhận thành tích.

Bạn nên biết cách biên dịch, chạy chương trình với đầu vào tự tạo, đọc độ phức tạp cơ bản và nộp bài lên một hệ thống chấm. Không cần biết hết thuật toán xuất hiện trong bộ đề mới được luyện virtual.

## 1. Phân biệt ba hình thức luyện

| Hình thức | Cách thực hiện | Điều đang được rèn |
|---|---|---|
| Luyện một chủ đề | Chọn nhiều bài cùng kỹ thuật, có thể tra tài liệu | Nhận diện và cài đặt một thuật toán |
| Bài tập tốc độ | Giải một hoặc vài bài quen trong khoảng ngắn | Độ chính xác và tốc độ triển khai |
| Virtual contest | Làm cả bộ đề chưa biết trước, có giới hạn và thứ tự do bạn tự chọn | Chọn bài, quản trị thời gian, chịu áp lực và phối hợp nhiều kỹ năng |

Nếu biết trước bài nào dùng tìm kiếm nhị phân, một phần khó của kỳ thi đã biến mất. Buổi đó vẫn có ích, nhưng không nên xem kết quả của nó ngang với một virtual chưa biết nhãn thuật toán.

Một buổi virtual tốt phải tạo ra được dữ liệu đáng tin: bạn thực sự biết gì, làm được gì và mắc lỗi gì trong khoảng thời gian đã đặt ra.

## 2. Chọn bộ đề và đặt một mục tiêu duy nhất

### Chọn bộ đề phù hợp

Ưu tiên một bộ đề có đủ đề bài, giới hạn thời gian, bộ nhớ và hệ thống chấm còn dùng được. Trước giờ bắt đầu, chỉ kiểm tra khả năng truy cập; đừng đọc lời giải, nhãn thuật toán hay các bài thảo luận.

Bộ đề nên có một phần bạn có khả năng giải, một phần cần suy nghĩ và một phần thử thách. Nếu cả bộ quá dễ, bạn chủ yếu đo tốc độ gõ và kiểm thử. Nếu cả bộ ngoài kiến thức hiện có, dữ liệu thu được có thể chỉ là “chưa biết thuật toán”, không giúp đánh giá tốt kỹ năng điều phối thời gian.

Giữ nguyên thời lượng gốc nếu mục tiêu là mô phỏng một kỳ thi cụ thể. Nếu chỉ có một khoảng rảnh ngắn hơn, chốt thời lượng mới trước và gọi rõ đây là **buổi luyện rút gọn**. Không kéo dài tùy hứng rồi so thành tích với buổi đủ thời gian.

### Chọn mục tiêu có thể quan sát

Ví dụ mục tiêu tốt:

- Trước khi viết mã cho mỗi bài, ghi được thuật toán và độ phức tạp dự kiến.
- Không nộp trước khi chạy ít nhất một ca biên tự tạo.
- Khi mắc kẹt, đưa ra quyết định tiếp tục hoặc chuyển bài dựa trên tiến triển cụ thể.
- Giảm lỗi tràn số ở các phép cộng dồn.

“Phải giải được nhiều hơn lần trước” không phải lúc nào cũng hợp lý, vì độ khó giữa hai bộ đề khác nhau. Có thể đặt chỉ tiêu số bài, nhưng nên kèm mục tiêu về quy trình mà bạn kiểm soát được.

## 3. Chốt luật trước khi bật đồng hồ

Dùng một bản cam kết ngắn:

| Hạng mục | Nội dung cần chốt |
|---|---|
| Bộ đề | Nguồn, mã bộ đề, bài nào đã từng đọc hoặc làm |
| Thời lượng | Ví dụ 120 phút; xác định giờ bắt đầu và kết thúc |
| Tài liệu | Có được dùng ghi chú, mã mẫu, tài liệu ngôn ngữ không? |
| Hỗ trợ | Không hỏi người khác, không xem lời giải, không dùng AI trong buổi đo độc lập |
| Chấm điểm | Số bài AC, điểm từng phần hoặc mô hình khác |
| Sự cố | Xử lý mất mạng, lỗi môi trường, gián đoạn ngoài ý muốn |
| Nhật ký | Ghi mốc phút, lần nộp và quyết định chuyển bài |

Nếu muốn luyện đúng một cuộc thi, áp dụng quy tắc tài liệu của cuộc thi đó. Nếu muốn học với trợ giúp, vẫn có thể làm, nhưng ghi kết quả là “có trợ giúp”; không gộp với số liệu làm độc lập.

### Không mặc định mọi hệ thống đều chấm giống nhau

Có bộ đề chỉ tính bài được AC, có bộ cho điểm từng phần. Cách tính phạt, cách làm tròn thời gian và các loại lỗi được tính phạt cũng có thể khác nhau. Đọc quy tắc của nguồn đề hoặc tự chọn một quy tắc mô phỏng rõ ràng.

Ví dụ, buổi luyện trong bài này dùng mô hình tự quy định:

1. Ưu tiên người giải được nhiều bài hơn.
2. Nếu bằng số bài, ưu tiên tổng thời gian phạt nhỏ hơn.
3. Với mỗi bài đã AC: lấy phút AC tính từ đầu buổi, cộng 20 phút cho mỗi lần nộp sai trước AC.
4. Bài chưa AC không đóng góp vào tổng thời gian phạt.
5. Thời điểm trong ví dụ được ghi bằng phút nguyên.

Đây là quy ước của ví dụ, không phải khẳng định mọi nền tảng đều dùng cách này.

### Quy tắc đồng hồ

Đồng hồ chạy cả lúc đọc đề, suy nghĩ, biên dịch, tự kiểm thử và chờ kết quả. Không dừng chỉ vì bài khó hoặc có lần nộp sai.

Nếu gặp sự cố ngoài khả năng kiểm soát:

- Ghi thời điểm và bản chất sự cố.
- Dừng hoặc tiếp tục theo quy tắc đã đặt trước.
- Khi phân tích, đánh dấu buổi có gián đoạn; đừng lặng lẽ trừ thời gian rồi coi đó là một lần mô phỏng chuẩn.

Nếu đến giờ kết thúc mà mã chỉ cần “sửa một dòng nữa”, vẫn chốt kết quả tại giờ đó. Phần sửa sau thuộc giai đoạn học tiếp, không thuộc thành tích virtual.

## 4. Chuẩn bị để thời gian thi dành cho giải đề

Hoàn tất trước buổi luyện:

- Kiểm tra trình biên dịch, phiên bản ngôn ngữ và lệnh chạy dự định dùng.
- Biên dịch thử một chương trình ngắn, xác nhận đọc từ đầu vào chuẩn và ghi ra đầu ra chuẩn.
- Chuẩn bị thư mục riêng để không nộp nhầm mã bài khác.
- Kiểm tra cách chọn ngôn ngữ và cách nộp trên hệ thống chấm.
- Mở đồng hồ đếm ngược, giấy nháp hoặc một tệp nhật ký ngắn.
- Tắt thông báo, chuẩn bị nước và chọn khoảng ít bị gián đoạn.
- Nếu được dùng mã mẫu, chọn bộ mã đã hiểu và từng kiểm tra, không thêm một thư viện lạ ngay trước buổi luyện.

Không thay trình soạn thảo, sửa hàng loạt mẫu mã hay cài công cụ mới giữa buổi chỉ để “tối ưu quy trình”. Đó là công việc chuẩn bị, không phải cách giải quyết một bài đang mắc.

## 5. Quét đề và tạo thứ tự làm bài

Trong những phút đầu, đọc lướt tất cả bài để có bản đồ toàn bộ đề. Mục tiêu không phải giải xong trên giấy, mà là trả lời bốn câu:

1. Bài yêu cầu đầu ra nào?
2. Ràng buộc lớn nhất là bao nhiêu?
3. Có hướng giải nào mình biết và có thể giải thích không?
4. Khó khăn chính là ý tưởng, chứng minh, cài đặt hay kiểm thử?

Ví dụ bảng quét đề:

| Bài | Nhận định ban đầu | Điều cần kiểm tra | Ưu tiên tạm |
|---|---|---|---|
| A | Có thể duyệt một lần | So sánh chặt hay không chặt | Cao |
| B | Có vẻ dùng cửa sổ trượt | Giá trị có âm không? Tổng có tràn số không? | Cao sau khi xác nhận |
| C | Đồ thị không trọng số | Đồ thị có hướng không? Có thể không tới đích không? | Trung bình |
| D | Chưa thấy cách đủ nhanh | Hướng đang có là bậc hai | Thấp |

Đừng xếp thứ tự chỉ theo chữ cái, tỷ lệ người khác giải được hay cảm giác đề ngắn là dễ. Một bài dài nhưng thuật toán chắc có thể tốt hơn một bài ngắn với điều kiện tinh vi.

### Đánh giá độ chắc chắn thay vì đoán mò

Bạn có thể dùng ba nhãn:

- **Chắc hướng:** nêu được thuật toán, lý do đúng và độ phức tạp.
- **Có hướng nhưng thiếu:** còn một điều kiện, một chứng minh hoặc một bước chuyển chưa rõ.
- **Chưa có hướng:** mới có cách vét cạn không đáp ứng ràng buộc.

Ưu tiên thường là một bài “chắc hướng” có thời gian hoàn tất ngắn. Nhưng đây không phải luật cứng: một bài quen có cài đặt rất dài có thể kém hấp dẫn hơn bài khác gần hoàn thiện.

Bảng quét đề chỉ là giả thuyết ban đầu. Cập nhật nó khi phát hiện ràng buộc hoặc cấu trúc mà mình đã đọc sai.

## 6. Chia thời gian thành ngân sách linh hoạt

Với buổi 120 phút, một khung tham khảo là:

| Phần | Ngân sách ban đầu |
|---|---:|
| Quét đề và chọn bài đầu | 8 phút |
| Giải, cài đặt, kiểm thử và nộp | 100 phút |
| Rà soát các cơ hội hoàn tất cuối buổi | 12 phút |
| Tổng | 120 phút |

Mười hai phút cuối không có nghĩa là ngồi chờ đến đó mới rà soát. Bạn vẫn kiểm thử trước mỗi lần nộp. Đây là khoảng dành để lựa chọn nốt cơ hội thực tế: sửa một lỗi đã khoanh vùng, hoàn tất một lời giải gần xong hoặc quyết định không lao vào một ý tưởng chưa rõ.

### Vòng làm việc cho một bài

1. **Chốt cách hiểu:** tự diễn đạt yêu cầu, giới hạn và trường hợp không có lời giải.
2. **Chốt thuật toán:** ghi vài dòng đủ giải thích vì sao đúng.
3. **Kiểm tra tài nguyên:** ước lượng thời gian và bộ nhớ.
4. **Cài đặt:** chia thành các bước có thể kiểm tra.
5. **Tự kiểm thử:** không chỉ chạy ví dụ mẫu.
6. **Nộp và đọc kết quả:** dựa trên trạng thái thật, không dựa trên cảm giác.

Trước khi viết mã, tối thiểu nên nói được: “Tôi duyệt mỗi phần tử một số lần hằng số, dùng bộ nhớ tuyến tính, và điều kiện giữ đúng trong vòng lặp là gì.”

### Khi nào nên chuyển bài?

Chuyển bài khi chi phí tiếp tục vượt cơ hội ở bài khác. Một dấu hiệu hữu ích là đã qua một khoảng kiểm tra tiến độ, chẳng hạn 10–15 phút, nhưng chưa có điều mới nào:

- Chưa loại được một hướng sai.
- Chưa có bất biến hoặc bước chuyển cần thiết.
- Chưa thu nhỏ được lỗi.
- Chỉ sửa ngẫu nhiên rồi chạy lại cùng một ví dụ.

Khoảng 10–15 phút là lời nhắc đánh giá, không phải lệnh phải bỏ bài. Nếu vừa tìm ra lỗi cụ thể và cần vài phút sửa, tiếp tục có thể hợp lý.

Trước khi chuyển, lưu một dòng để lần quay lại không phải bắt đầu từ đầu:

```text
B, phút 39:
- Hướng O(n) có vẻ đúng với dãy không âm.
- WA ở phút 34.
- Cần kiểm tra dấu <= K và ca có số 0.
- Chưa sửa; mã đã lưu riêng.
```

Không dùng thời gian đã bỏ ra làm lý do duy nhất để tiếp tục. Hai mươi phút đã mất không làm mười phút tiếp theo tự động trở nên đáng giá.

## 7. Đưa giới hạn thời gian và bộ nhớ vào quyết định

Trong lập trình thi đấu có hai chiếc đồng hồ:

- **Đồng hồ buổi thi:** thời gian của bạn để nghĩ, viết và sửa.
- **Giới hạn chạy của bài:** tài nguyên chương trình được phép dùng trên hệ thống chấm.

Một lời giải cài nhanh nhưng chạy quá chậm không tạo ra AC. Ngược lại, một tối ưu nhỏ không cần thiết có thể làm mất cơ hội giải thêm bài.

### Ví dụ: bài B về đoạn con

Cho dãy gồm `n` số nguyên không âm và số `K`. Tìm độ dài lớn nhất của một đoạn con liên tiếp có tổng không vượt quá `K`; cho phép trả về 0 nếu không có đoạn không rỗng thỏa mãn.

Ràng buộc:

- `1 ≤ n ≤ 200 000`.
- `0 ≤ a[i] ≤ 10^9`.
- `0 ≤ K ≤ 10^18`.

Liệt kê mọi đoạn với tổng được cập nhật dần vẫn cần khoảng `n(n+1)/2` lượt xét, xấp xỉ 20 tỷ khi `n = 200 000`. Đây là dấu hiệu mạnh cho thấy hướng bậc hai không phù hợp với một giới hạn chạy ngắn thông thường; không cần viết xong mới nhận ra.

Do các phần tử không âm, tăng đầu phải không làm tổng giảm. Nếu tổng vượt `K`, có thể dịch đầu trái để giảm tổng. Mỗi đầu mút đi qua dãy nhiều nhất một lần, cho hướng cửa sổ trượt `O(n)`. Tính không âm là điều kiện quan trọng; nếu cho số âm, suy luận này không còn dùng nguyên vẹn được.

Tổng lớn nhất có thể là `2 × 10^14`, vượt phạm vi số nguyên có dấu 32 bit. Trong C++, dùng kiểu như `long long` cho tổng và `K`, đồng thời bảo đảm phép tính trung gian cũng dùng kiểu đủ rộng.

Các ca thử có mục đích:

| Dãy | K | Đáp án | Điều đang kiểm tra |
|---|---:|---:|---|
| `[0, 2, 0]` | 2 | 3 | Tổng được bằng K, có số 0 |
| `[0, 0, 0]` | 0 | 3 | Không thu hẹp cửa sổ quá mức |
| `[5]` | 4 | 0 | Không có đoạn không rỗng hợp lệ |
| `[10^9, 10^9, 10^9]` | 3 000 000 000 | 3 | Kiểu dữ liệu đủ rộng |

Không cần thử hàng chục đầu vào ngẫu nhiên nhỏ nếu tất cả đều kiểm tra cùng một điều. Hãy chọn những ca có khả năng bác bỏ một giả định của lời giải.

### Ví dụ: bài đồ thị

Với khoảng 200 000 đỉnh và 300 000 cạnh, biểu diễn ma trận kề có số ô tỷ lệ với bình phương số đỉnh. Nếu mỗi ô dùng 4 byte, riêng 40 tỷ ô đã cần khoảng 160 tỷ byte, chưa tính phần phụ.

Danh sách kề phù hợp hơn cho đồ thị thưa vì dùng bộ nhớ `O(n + m)`. Nếu lưu cả hai chiều của cạnh vô hướng, phải tính cả hai bản ghi cạnh. Bộ nhớ thực còn phụ thuộc cấu trúc chứa, kiểu dữ liệu và môi trường.

Kết luận cần có trước khi gõ mã là “biểu diễn nào đáp ứng giới hạn”, không phải “máy của tôi chạy được ví dụ mẫu”.

## 8. Xử lý kết quả chấm mà không tiêu hết thời gian

Các tên trạng thái có thể khác nhau theo hệ thống, nhưng ý nghĩa thường gặp là:

| Kết quả | Việc nên làm ngay |
|---|---|
| AC | Ghi phút hoàn tất, chuyển sang cơ hội tiếp theo |
| Wrong Answer (WA) | Tìm ca phản ví dụ, kiểm tra cách hiểu và bất biến |
| Time Limit Exceeded (TLE) | Xem độ phức tạp, vòng lặp, chi phí cấu trúc dữ liệu và I/O |
| Memory Limit Exceeded (MLE) | Kiểm tra kích thước cấp phát, bản sao dữ liệu, ngăn xếp và biểu diễn |
| Runtime Error | Kiểm tra chỉ số, vùng nhớ, phép chia, độ sâu đệ quy và các trường hợp rỗng |
| Compilation Error | Đọc lỗi biên dịch, xác nhận chuẩn ngôn ngữ và tệp đã nộp |

Một nhãn lỗi chỉ là điểm bắt đầu của chẩn đoán. Ví dụ, TLE có thể do thuật toán quá chậm, cũng có thể do vòng lặp không tiến. WA không đồng nghĩa với “sai dấu so sánh”.

### Quy trình sau một lần WA

1. Xác nhận đúng tệp và đúng phiên bản đã được nộp.
2. Kiểm tra lại câu hỏi của đề: đang cần giá trị, số cách hay một cấu hình?
3. Chọn một giả thuyết lỗi.
4. Tạo ca nhỏ phân biệt được giả thuyết đúng và sai.
5. Tự tính đáp án, chạy mã rồi sửa nguyên nhân.
6. Chạy lại mẫu và các ca biên có liên quan trước khi nộp lại.

Không sửa nhiều chỗ không liên quan cùng lúc. Nếu mã từ WA thành AC, bạn vẫn nên biết thay đổi nào thực sự có tác dụng.

Trong lúc chờ chấm, có thể đọc bài tiếp theo hoặc ghi một giả thuyết kiểm thử. Đừng nộp lại hàng loạt chỉ vì chưa thấy kết quả. Phút AC là thời điểm được chấp nhận theo quy tắc của buổi luyện, không phải thời điểm bạn tin mã đã đúng.

## 9. Một buổi virtual 120 phút: nhìn vào quyết định

Giả sử bạn chọn bốn bài giả lập:

- **A:** đếm vị trí tăng so với phần tử ngay trước, với `n ≤ 200 000`.
- **B:** đoạn con có tổng không vượt quá K như mục 7.
- **C:** tìm số cạnh ít nhất từ một đỉnh nguồn tới một đỉnh đích trong đồ thị vô hướng không trọng số; trả `-1` nếu không tới được, với `n ≤ 200 000, m ≤ 300 000`.
- **D:** tìm độ dài dãy con tăng nghiêm ngặt dài nhất, với `n ≤ 200 000`.

Các mô tả này dùng để phân tích chiến thuật, không thay thế bộ đề và hệ thống chấm cho một buổi virtual thật.

Nhật ký diễn ra như sau:

| Khoảng hoặc mốc phút | Sự kiện | Điều có thể học |
|---|---|---|
| 0–8 | Quét bốn bài | A chắc; B cần kiểm tra số 0; C quen BFS; D chưa có hướng đủ nhanh |
| 8–18 | Làm A, AC ở phút 18 | Có kết quả sớm từ bài ít rủi ro |
| 18–39 | Làm B, WA ở phút 34, chưa khoanh vùng xong | Không mặc định hướng quen thì mã chắc đúng |
| 39–49 | Thử D, chưa vượt qua hướng bậc hai | Dừng khi chưa có tiến triển, không chìm cả buổi vào D |
| 49–56 | Quay lại B, thêm ca `[0,2,0], K=2`, sửa điều kiện, AC ở phút 56 | Dòng ghi chú giúp quay lại nhanh |
| 56–94 | Làm C, kiểm tra trường hợp không tới đích, AC ở phút 94 | Kiểm thử điều kiện ngoài ví dụ mẫu |
| 94–120 | Tiếp tục D, không có AC trước khi hết giờ | Chốt kết quả đúng giờ, chuyển phần còn lại sang học tiếp |

Buổi này có 3 bài AC. Theo mô hình phạt ở mục 3:

```text
A: 18
B: 56 + 20 × 1 lần sai = 76
C: 94
Tổng: 18 + 76 + 94 = 188 phút phạt
D chưa AC nên không đóng góp vào tổng phạt.
```

Tổng 188 phút phạt lớn hơn 120 phút vẫn hoàn toàn hợp lệ: đó là tổng các mốc hoàn tất và phần phạt, không phải thời lượng thực đã ngồi thi.

### Không đánh giá quyết định chỉ bằng kết quả sau cùng

Biết sau buổi rằng D không giải được không chứng minh mọi phút dành cho D đều sai. Câu hỏi là ở thời điểm đó bạn có thông tin gì.

Có thể cải thiện quyết định ở phút 39: vì B đã có hướng và chỉ còn lỗi chưa rõ, bạn nên ghi một giả thuyết cụ thể và ca phản ví dụ trước khi chuyển. Nhưng nếu vừa lặp đi lặp lại cùng một hướng sửa, đổi sang D một khoảng ngắn có thể giúp thoát bế tắc.

Điểm đáng sửa chắc chắn hơn là gì? Nếu bạn bỏ qua ca bằng K dù đã ghi nhận rủi ro lúc quét đề, quy trình kiểm thử đã không được thực hiện. Đây là lỗi có thể hành động được trong buổi tiếp theo.

## 10. Sau khi hết giờ: chốt số liệu trước, học tiếp sau

### Bước 1: Đóng băng kết quả

Ghi rõ:

- Thời lượng dự kiến và thực tế.
- Bài AC trong giờ, phút AC và số lần nộp sai.
- Bài đã AC sau giờ, nếu có, ở cột riêng.
- Bất kỳ lần xem gợi ý, tra cứu không được phép hoặc sự cố nào.

Không sửa bảng thành tích trong giờ khi làm được bài sau đó. Hai dữ kiện đều có giá trị nhưng trả lời hai câu hỏi khác nhau.

### Bước 2: Phân loại nguyên nhân

| Nhóm nguyên nhân | Dấu hiệu | Việc luyện tiếp |
|---|---|---|
| Thiếu kiến thức | Không biết kỹ thuật cần dùng | Học khái niệm, giải bài nền tảng |
| Thiếu chứng minh | Có ý tưởng nhưng không biết vì sao đúng | Viết bất biến, tìm phản ví dụ cho các hướng sai |
| Sai triển khai | Ý tưởng đúng nhưng mã lệch | Rút ca lỗi tối thiểu, sửa đúng nguyên nhân |
| Sai ước lượng tài nguyên | Chọn cách không đáp ứng ràng buộc | Luyện chuyển ràng buộc thành độ phức tạp và bộ nhớ |
| Quyết định thời gian | Bám bài không tiến, bỏ bài có cơ hội cao | Đặt mốc kiểm tra tiến độ và ghi lý do chuyển bài |
| Quy trình | Nộp nhầm tệp, bỏ kiểm thử, đọc thiếu đề | Sửa checklist trước mỗi lần nộp |

“Cẩu thả” quá chung chung. “Dùng số nguyên 32 bit cho tổng có thể đạt 2 × 10^14” chỉ ra chính xác điều cần sửa.

### Bước 3: Upsolve có thứ tự

**Upsolve** là tiếp tục giải và học các bài chưa hoàn tất sau kỳ thi.

Một thứ tự hữu ích:

1. Hoàn tất bài có ý tưởng đúng nhưng lỗi triển khai.
2. Giải bài vừa ngoài khả năng hiện tại và có giá trị kiến thức cao.
3. Chỉ sau đó mới đi sâu vào bài quá xa trình độ.

Trước khi đọc toàn bộ lời giải, dành một khoảng suy nghĩ có giới hạn, chẳng hạn 20–30 phút cho một bài gần giải được. Nếu vẫn bế tắc, dùng mức trợ giúp tăng dần:

```text
Gợi ý nhỏ về tính chất
→ tên kỹ thuật
→ ý tưởng chính
→ chứng minh
→ mã tham khảo
```

Dừng ở mức vừa đủ để tự làm tiếp. Sau khi đọc, đóng tài liệu và tự viết lại lời giải từ phần hiểu của mình. Việc chép được mã không phải là dấu hiệu đã làm chủ bài.

### Bước 4: Kiểm tra khả năng nhớ lại

Sau vài ngày, giải lại bài đáng học mà không xem ghi chú. Lần này phải tự nêu được:

- Dấu hiệu nào trong đề dẫn tới kỹ thuật đó.
- Điều kiện khiến kỹ thuật áp dụng được.
- Vì sao cách giải đúng.
- Độ phức tạp và ca biên quan trọng.

Một lần làm lại ngắn có thể cho biết nhiều hơn việc đọc lại lời giải nhiều lần.

## 11. Nhật ký gọn và chỉ số nên theo dõi

Dùng một mẫu đủ ngắn để ghi trong buổi luyện:

```text
Buổi:
Bộ đề / thời lượng:
Đã biết trước bài nào:
Luật tài liệu / chấm điểm:
Mục tiêu quy trình:

Mốc phút | Bài | Hành động / kết quả | Bước tiếp theo
...

Kết quả trong giờ:
Kết quả sau giờ, có trợ giúp nếu có:
Một quyết định tốt:
Một điểm cần sửa:
Bài cần upsolve:
Hành động cụ thể cho buổi sau:
```

Không cần ghi từng phút hay từng lần gõ mã. Chỉ ghi lúc bắt đầu bài, nộp bài, phát hiện quan trọng và chuyển bài.

Các chỉ số có ích:

- Số bài AC trong giờ.
- Thời gian tới AC đầu tiên và các AC tiếp theo.
- Số lần nộp sai có nguyên nhân đã xác định.
- Thời gian mắc kẹt mà không tạo tiến triển.
- Tỷ lệ bài được kiểm thử ca biên trước lần nộp đầu.
- Số bài upsolve có thể tự giải lại sau vài ngày.

Đừng xem số lần nộp ít là mục tiêu tuyệt đối. Có thể bạn chỉ nộp ít vì không dám thử bài khó. Cũng đừng tối ưu điểm luyện bằng cách chọn toàn bộ đề quá dễ.

So sánh xu hướng qua nhiều buổi có mức độ và quy tắc tương đương. Nếu đổi thời lượng, nguồn đề hoặc biết trước nhiều bài, hãy ghi lại thay đổi thay vì kết luận mình tiến bộ hay sa sút chỉ từ một con số.

## 12. Gắn virtual contest vào lộ trình luyện tập

Một chu kỳ thực tế có thể là:

1. **Buổi virtual:** làm độc lập, ghi dữ kiện.
2. **Buổi phân tích:** hoàn tất bài gần AC, xác định một hoặc hai điểm yếu chính.
3. **Buổi luyện có chủ đích:** giải vài bài đúng điểm yếu đó.
4. **Buổi kiểm tra lại:** tự giải lại bài đã học.
5. **Buổi virtual tiếp theo:** kiểm chứng thay đổi.

Nếu chỉ có hai buổi học mỗi tuần, dành một buổi virtual và một buổi phân tích hoặc upsolve thường hữu ích hơn việc thi cả hai buổi nhưng bỏ mặc các lỗi.

Nếu lịch quá bận, có thể dùng bài tập tốc độ ngắn xen kẽ. Tuy nhiên, một buổi 20 phút không thay thế hoàn toàn việc giữ tập trung, chọn bài và phân phối sức trong một kỳ thi dài.

Chưa nên tăng số buổi virtual nếu bài sau thi đang tồn đọng quá nhiều. Thi thêm tạo ra dữ liệu mới; phân tích và luyện đúng chỗ mới biến dữ liệu thành kỹ năng.

## 13. Bài tập thực hành

### Bài tập 1: Chốt buổi luyện của bạn

Lập bản kế hoạch một trang cho một virtual:

- Bộ đề chưa xem lời giải và mức độ biết trước.
- Thời lượng, luật tra cứu, cách chấm điểm.
- Cách xử lý gián đoạn.
- Mục tiêu quy trình duy nhất.
- Khoảng thời gian dành cho phân tích sau buổi.

Kế hoạch đạt yêu cầu nếu người khác đọc xong có thể phân biệt được kết quả trong giờ với kết quả sau giờ và biết điều gì được phép trong buổi luyện.

### Bài tập 2: Ra quyết định ở phút 65

Buổi luyện kết thúc ở phút 90. Bạn có hai lựa chọn:

- Bài P: đã có thuật toán đúng, độ phức tạp phù hợp, mã còn lỗi chỉ số đã tìm ra; ước lượng cần 5–8 phút sửa và 3 phút kiểm thử.
- Bài Q: chưa có thuật toán, hướng hiện tại là bậc hai với `n = 200 000`; không có tiến triển mới trong 15 phút.

Bạn sẽ làm gì trong 25 phút còn lại? Viết một kế hoạch có điểm kiểm tra lại, thay vì khẳng định chắc chắn sẽ AC.

### Bài tập 3: Đọc số liệu đúng

Dùng mô hình phạt ở mục 3:

- A được AC ở phút 22, không có lần nộp sai.
- B có hai lần nộp sai, rồi AC ở phút 71.
- C có ba lần nộp sai nhưng chưa AC khi hết giờ.
- D được AC sau khi buổi luyện đã kết thúc.

Tính số bài AC trong giờ và tổng phạt. Nêu cách ghi nhận D để không làm sai kết quả.

## 14. Tự đối chiếu

### Bài tập 2

Nên ưu tiên P vì đã có căn cứ cụ thể cho khả năng hoàn tất trong thời gian còn lại. Có thể dành tối đa khoảng 11 phút để sửa và kiểm thử, rồi xem trạng thái thật:

- Nếu AC, còn khoảng 14 phút để đánh giá một cơ hội khác.
- Nếu vẫn lỗi nhưng đã khoanh vùng tiếp được, cân nhắc thời gian sửa mới.
- Nếu không có tiến triển, dừng và ghi lại thay vì tiêu cả phần còn lại theo ước lượng cũ.

Không nên tiếp tục Q chỉ vì đã đầu tư 15 phút. Kết luận này dựa trên thông tin trong tình huống, không phải quy tắc rằng luôn phải bỏ bài chưa biết thuật toán.

### Bài tập 3

Có 2 bài AC trong giờ:

```text
A: 22
B: 71 + 2 × 20 = 111
Tổng phạt: 22 + 111 = 133
```

C chưa AC nên không có phần phạt trong mô hình đã chọn. D được ghi riêng là “AC sau giờ”, kèm có hay không có trợ giúp; không cộng vào kết quả virtual.

## Checklist mang vào buổi tiếp theo

- [ ] Bộ đề và mức độ biết trước đã được ghi rõ.
- [ ] Đồng hồ, luật tài liệu và cách tính điểm đã chốt.
- [ ] Môi trường chạy và cách nộp đã kiểm tra.
- [ ] Đã quét toàn bộ đề trước khi sa vào một bài.
- [ ] Mỗi lời giải có kiểm tra đúng đắn, thời gian và bộ nhớ.
- [ ] Mỗi lần nộp có ít nhất một ca kiểm thử nhằm vào rủi ro thực tế.
- [ ] Khi mắc kẹt, quyết định dựa trên tiến triển chứ không dựa vào tiếc thời gian.
- [ ] Kết quả được chốt đúng giờ, phần học tiếp ghi riêng.
- [ ] Sau buổi có một hành động sửa điểm yếu cụ thể.

Virtual contest không chỉ luyện khả năng tìm ra lời giải. Nó luyện cách dùng đúng kiến thức, thời gian và sự chú ý khi bạn không thể làm tất cả mọi thứ cùng lúc.
