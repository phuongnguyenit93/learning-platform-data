# Tổ chức lượt thi 90 phút với ba đề chưa xem lời giải và ghi thời điểm chuyển bài

Một lượt thi thử không chỉ đo số bài giải được. Nó còn cho biết bạn mất thời gian ở khâu đọc đề, tìm thuật toán, cài đặt hay sửa lỗi; đặc biệt là bạn có nhận ra lúc nên chuyển sang bài khác hay không. Muốn nhìn thấy những điều đó, cần giữ điều kiện thi ổn định và ghi lại quyết định trong lúc chúng xảy ra, thay vì nhớ lại sau buổi thi.

Bài này hướng dẫn tổ chức một lượt 90 phút của tình huống **`thi-thu-90-phut`**. Phạm vi là chuẩn bị bộ ba đề, vận hành đồng hồ, chọn và chuyển bài, ghi nhật ký, rồi chốt đúng kết quả tại hạn thi. Không cần đọc lời giải hay giải trước ba bài để áp dụng quy trình.

## 1. Kết quả cần đạt

Sau bài học, bạn có thể:

- Chọn ba đề chưa biết cách giải, phát hiện đề không còn phù hợp và thay trước khi bấm giờ.
- Gắn một mốc bắt đầu chung cho cả lượt thi, không dừng đồng hồ khi bí bài hoặc gặp lỗi.
- Quyết định tiếp tục hay chuyển bài dựa trên tiến triển cụ thể.
- Ghi đủ thời điểm để phân biệt thời gian thực sự làm một bài với thời gian dành cho bài khác.
- Báo cáo số bài được chấp nhận trong hạn, tách khỏi kết quả tự kiểm tra và phần làm sau hạn.

Đây là bài tập về ra quyết định dưới giới hạn thời gian và bộ nhớ, không phải cuộc đua viết mã nhanh bằng mọi giá. Một ý tưởng cần phù hợp ràng buộc, có lý do đúng và có cách kiểm tra trước khi được xem là sẵn sàng cài đặt.

## 2. Chốt bộ ba đề trước giờ thi

Bộ đề của tình huống có ba bài độc lập, mỗi bài tối đa một điểm:

| Nhãn trong nhật ký | Mã đề và trang đề | Điểm tối đa |
|---|---|---:|
| A | [CSES 1094](https://cses.fi/problemset/task/1094) | 1 |
| B | [CSES 1634](https://cses.fi/problemset/task/1634) | 1 |
| C | [CSES 1667](https://cses.fi/problemset/task/1667) | 1 |

Các liên kết là nơi lấy phát biểu, định dạng vào/ra và giới hạn chính thức khi thi. Không suy ra độ khó hoặc thứ tự giải chỉ từ nhãn A, B, C. Bài này không trình bày thuật toán của ba đề, để việc đọc tài liệu tổ chức không làm lộ lời giải trước lượt thi.

### Kiểm tra tính “chưa biết”

Trước buổi thi, đối chiếu mã đề với lịch sử luyện tập:

- Nếu đã giải một bài, dù lâu rồi, không dùng bài đó để đo khả năng giải đề mới.
- Nếu đã đọc hoặc xem lời giải, kể cả chưa tự cài đặt, bài đó cũng không còn đáp ứng điều kiện.
- Nhờ người cùng học thay bằng đề chưa xem có độ khó tương đương. Ghi mã thay thế và nhãn A/B/C tương ứng **trước khi bấm giờ**.
- Không đổi sang đề dễ hơn giữa buổi chỉ vì bài hiện tại khó. Khi đó phép đo đã thay đổi.

Nếu chưa có người chọn được đề thay thế, hãy hoàn tất việc chọn trước rồi mới tổ chức lượt thi đúng điều kiện. Một buổi ôn đề đã biết vẫn có ích, nhưng phải ghi là ôn tập, không gắn nhãn thi thử đề mới.

Mẫu chốt bộ đề:

```text
Lượt thi: thi-thu-90-phut
Thời lượng: 90 phút
A: CSES 1094
B: CSES 1634
C: CSES 1667
Thay thế trước giờ thi: không có / nhãn cũ -> mã mới, người chọn
Tình trạng: chưa tự giải và chưa xem lời giải của các đề đã chốt
```

Không cần mở trước toàn văn đề để chọn bài. Người chuẩn bị có thể dùng mã đề và lịch sử đã học; thời gian thi bắt đầu khi người giải mở đề đầu tiên.

## 3. Chuẩn bị môi trường mà không làm trước bài

Hoàn tất những việc sau trước khi mở đề đầu tiên:

1. Chọn ngôn ngữ, trình biên dịch và cách chạy chương trình.
2. Kiểm tra bằng một chương trình nhập/xuất đơn giản, không phải lời giải của đề thi.
3. Chuẩn bị thư mục cho ba bài, tệp nhập thử, tệp nhật ký và đồng hồ đếm liên tục.
4. Kiểm tra quyền truy cập tài khoản hệ thống chấm nếu buổi thi dùng chấm trực tuyến.
5. Thống nhất công cụ được dùng: tài liệu cú pháp, mẫu mã cá nhân, trình gỡ lỗi hoặc công cụ khác. Không thay đổi chính sách giữa buổi.
6. Tắt thông báo không cần thiết và chuẩn bị một khoảng 90 phút không bị gián đoạn.

Để đo khả năng tự giải, không dùng lời giải, gợi ý thuật toán, trao đổi cách giải với người khác hoặc công cụ sinh lời giải trong lượt thi. Nếu đã dùng trợ giúp, ghi rõ lần dùng và bài liên quan; không báo cáo phần đó như một lần tự giải thuần túy.

Nếu không thể chấm trực tuyến, vẫn có thể làm ngoại tuyến và tự kiểm tra. Tuy nhiên, trạng thái phải là **“chưa chấm”**; chạy qua ví dụ hoặc bộ kiểm tra tự tạo không thay thế kết quả Accepted từ hệ thống chấm.

### Quy ước thời gian

- `t = 0`: mở đề đầu tiên và bắt đầu tính giờ.
- `t = 90`: dừng sửa mã và dừng nộp bài của lượt thi.
- Mọi mốc trong nhật ký là số phút tính từ `t = 0`, không phải giờ đồng hồ.
- Đồng hồ vẫn chạy khi đọc lại đề, biên dịch lỗi, chờ chấm hoặc đang bí.
- Nếu có sự cố làm lượt thi không còn liên tục, ghi sự cố. Không âm thầm dừng rồi bù giờ và vẫn báo cáo là cùng điều kiện.

Có thể ghi phút thập phân, chẳng hạn `14.5`, nếu cần phân biệt các sự kiện gần nhau. Hãy dùng một kiểu ghi xuyên suốt; ở sát hạn thi, giữ độ chính xác đủ để biết sự kiện nằm trước hay sau mốc 90.

## 4. Chọn bài và phân bổ thời gian có căn cứ

Bạn tự phân bổ toàn bộ 90 phút. Không bắt buộc chia đều 30 phút mỗi bài, cũng không bắt buộc giải theo thứ tự A, B, C.

Khi đọc một đề, tạo một ghi chú ngắn:

| Câu hỏi | Điều phải ghi được |
|---|---|
| Đề yêu cầu tính gì? | Đại lượng cần xuất, không chỉ kể lại câu chuyện |
| Giới hạn đầu vào là gì? | Kích thước lớn nhất, miền giá trị, trường hợp đặc biệt |
| Phương án trực tiếp tốn bao nhiêu? | Độ phức tạp thời gian và bộ nhớ dự kiến |
| Vì sao phương án có thể đúng? | Bất biến, lập luận hoặc cách chia trường hợp |
| Kiểm tra bằng gì? | Một ví dụ nhỏ tự tính và một ca dễ làm sai |

Ràng buộc giúp loại bỏ phương án trước khi đầu tư cài đặt. Ví dụ, nếu một cách cần lưu bảng có quá nhiều phần tử so với giới hạn bộ nhớ, “viết thử rồi xem” thường là quyết định tốn kém hơn việc tìm cách giảm trạng thái ngay lúc phân tích. Ngược lại, một phương án đơn giản đã đủ nhanh thường đáng ưu tiên hơn phương án phức tạp chỉ có lợi trên lý thuyết.

### Dùng mốc rà soát, không dùng hạn cứng máy móc

Bạn có thể đặt mốc tự hỏi sau khoảng 8–12 phút chưa có hướng đi, hoặc sau vài phút sửa lỗi mà chưa tạo được ca tái hiện. Đây chỉ là lời nhắc đánh giá tiến triển, không phải quy tắc bắt buộc đổi bài.

Tại mốc rà soát, trả lời ba câu:

1. Tôi vừa học được điều gì mới về bài này?
2. Bước tiếp theo có cụ thể và kiểm chứng được không?
3. Thời gian còn lại có đủ để cài đặt, kiểm tra và nộp phương án đó không?

Nếu câu trả lời chỉ là “chắc sắp nghĩ ra”, bạn chưa có một bước tiếp theo rõ ràng. Hãy cân nhắc chuyển bài. Nếu đã có lập luận đúng, mã gần xong và chỉ còn kiểm tra một điều kiện biên, tiếp tục có thể hợp lý hơn.

Dành một phần cuối buổi để kiểm tra hoặc hoàn tất phương án có khả năng đạt điểm cao nhất. Không coi vài phút cuối là đủ để bắt đầu bất kỳ bài mới nào chỉ vì chưa mở bài đó.

## 5. Chuyển bài là một quyết định cần có dấu vết

Một lần chuyển bài xảy ra khi bạn ngừng làm bài hiện tại để dành sự chú ý cho bài khác, dù chỉ để đọc đề hoặc kiểm tra một ý tưởng. Phải ghi ngay thời điểm chuyển và lý do.

Các tín hiệu thường đáng cân nhắc:

- Chưa có phương án đáp ứng giới hạn dù đã thử và bác bỏ một vài hướng.
- Không giải thích được vì sao ý tưởng đúng, trong khi đang định viết nhiều mã.
- Lặp lại cùng một lần sửa nhưng không có giả thuyết lỗi mới.
- Còn bài chưa đọc có thể mở ra cơ hội tốt hơn.
- Bài hiện tại đòi hỏi nhiều thời gian hoàn thiện hơn số phút còn lại.

Không chuyển chỉ vì thấy một verdict không mong muốn. Nếu đã dựng được ca nhỏ làm sai, tìm được vị trí lỗi và biết cách sửa, bạn đang có tiến triển thực chất.

### Để lại “điểm nối” trước khi rời bài

Chỉ cần một hoặc hai dòng:

```text
B, dừng phút 37
Đã có: mô tả ý tưởng và đánh giá độ phức tạp sơ bộ.
Chưa chắc: điều kiện áp dụng bước lựa chọn hiện tại.
Khi quay lại: thử vét cạn vài đầu vào rất nhỏ để tìm phản ví dụ.
```

Điểm nối giúp bạn quay lại mà không đọc lại toàn bộ mã từ đầu. Tránh ghi “bí” hoặc “debug tiếp” vì chúng không nói cần làm gì.

Nếu đang chờ hệ thống chấm và chuyển sang bài khác, ghi thời điểm chuyển như bình thường. Khi kết quả về, ghi verdict nhưng không tự động coi toàn bộ thời gian chờ là thời gian làm bài cũ. Mỗi khoảng thời gian chỉ thuộc một hoạt động chính; không tính trùng cho hai bài.

## 6. Ghi hai lớp nhật ký

Chỉ một danh sách các lần nộp chưa đủ để biết thời gian đã đi đâu. Bạn cần:

1. **Nhật ký lần nộp** để theo dõi mã và verdict.
2. **Nhật ký khoảng làm việc/chuyển bài** để biết bài nào được làm trong từng khoảng.

### 6.1. Nhật ký lần nộp

Dùng đúng hàng tiêu đề của tình huống:

```csv
problem,opened_min,idea_min,submitted_min,verdict,first_error,next_action
```

| Trường | Cách ghi |
|---|---|
| `problem` | Nhãn A/B/C; mã đề thật nằm trong bảng chốt bộ đề |
| `opened_min` | Lần đầu mở đề của bài đó; không đặt lại khi quay lại |
| `idea_min` | Lần đầu có một hướng giải mô tả được; chưa khẳng định đó là hướng đúng |
| `submitted_min` | Thời điểm gửi lần nộp này |
| `verdict` | Kết quả hệ thống trả về; nếu đang chờ thì ghi đang chờ |
| `first_error` | Lỗi đầu tiên nhận diện được; nếu chưa biết nguyên nhân thì ghi chưa rõ |
| `next_action` | Một việc tiếp theo cụ thể, hoặc chốt bài nếu đã đúng |

Mỗi lần nộp là một dòng. Khi kết quả về, cập nhật verdict của chính dòng đó; không tạo một dòng mới giả như có thêm lần nộp. Một bài có nhiều lần nộp vẫn tối đa một điểm.

`idea_min` giúp đo tốc độ hình thành hướng giải, không chứng minh chất lượng hướng giải. Nếu hướng đầu tiên sai, giữ mốc đó và ghi thay đổi hướng trong nhật ký sự kiện. Nếu chưa có ý tưởng hoặc chưa nộp, để trống trường tương ứng khi ghi tình trạng dừng; không dùng `0` để chỉ thiếu dữ liệu.

`WA` chỉ cho biết đáp án sai, không cho biết ngay nguyên nhân. Tương tự, quá thời gian không tự chứng minh rằng mọi phần cài đặt đều đúng. Hãy phân biệt điều hệ thống báo với điều bạn đã tự xác minh.

### 6.2. Nhật ký khoảng làm việc

Mẫu đơn giản:

```text
start_min,end_min,problem,reason_end,resume_note
```

- `start_min`, `end_min`: đầu và cuối một khoảng làm liên tục.
- `problem`: bài nhận sự chú ý trong khoảng đó.
- `reason_end`: đã đúng, cần đổi hướng, thử bài khác hoặc hết giờ.
- `resume_note`: điều đã có và bước tiếp theo khi quay lại.

Các khoảng dùng quy ước `[start_min, end_min)`: mốc kết thúc của bài trước là mốc bắt đầu của bài sau. Nếu có thời gian không làm bài nào, ghi riêng là `OTHER` cùng lý do, không ép vào một bài cho đủ 90 phút.

Nếu đọc lướt cả ba đề đầu buổi, cũng ghi những lần chuyển ngắn đó. Không thể báo rằng B mở ở phút 18 nếu thực tế đã mở và đọc B ở phút 2.

Với bài chưa nộp, nhật ký khoảng làm việc và ghi chú dừng vẫn phải cho thấy bạn dừng lúc nào, đã thử gì và vướng ở đâu.

## 7. Ví dụ một lượt thi và cách tính thời gian

Dưới đây là **dữ liệu minh họa**, không phải kết quả thật trên CSES và không tiết lộ cách giải bộ đề. Người giải mở các bài lần lượt, không đọc lướt cả bộ lúc đầu.

### Khoảng làm việc

| Bắt đầu | Kết thúc | Bài | Lý do kết thúc và ghi chú |
|---:|---:|---|---|
| 0 | 18 | A | Đã nhận AC; chốt bài |
| 18 | 37 | B | Chưa chứng minh được ý tưởng; để lại bước tìm phản ví dụ |
| 37 | 68 | C | Đã nhận AC sau khi sửa một lỗi |
| 68 | 90 | B | Quay lại; hết giờ, chưa nhận AC |

Các khoảng không chồng nhau và phủ đủ 90 phút. B được làm trong hai khoảng, nên không thể lấy `90 - 18` làm thời gian chủ động làm B.

### Các lần nộp minh họa

```csv
problem,opened_min,idea_min,submitted_min,verdict,first_error,next_action
A,0,6,14,WA,"sai xử lý ca biên","dựng ca nhỏ và sửa điều kiện"
A,0,6,18,AC,"đã sửa lỗi ca biên","chốt bài"
C,37,45,60,WA,"chưa rõ nguyên nhân","so sánh với kết quả tính tay"
C,37,45,68,AC,"đã xác định và sửa lỗi","chốt bài"
B,18,27,82,WA,"chưa rõ nguyên nhân","lưu ca đang kiểm tra khi hết giờ"
```

Trong ví dụ, AC của A đã được ghi nhận ở phút 18 và AC của C ở phút 68; WA của B được trả về trước khi hết giờ. Đây là giả định riêng của bảng minh họa. Khi làm thật, nếu thời điểm gửi và thời điểm nhận verdict khác nhau, ghi thêm sự kiện nhận verdict để xác định trạng thái lúc chốt.

### Thời gian thực sự làm bài

Tổng thời gian chủ động làm một bài là tổng độ dài các khoảng của bài đó:

```text
A: 18 - 0 = 18 phút
B: (37 - 18) + (90 - 68) = 19 + 22 = 41 phút
C: 68 - 37 = 31 phút

Kiểm tra tổng: 18 + 41 + 31 = 90 phút
```

Nếu có thời gian `OTHER`, cộng cả thời gian đó khi kiểm tra tổng của lượt thi, nhưng không cộng vào thời gian làm từng bài.

### Tách tìm ý tưởng khỏi hoàn thiện lời giải

Để tính thời gian từ mở đề đến ý tưởng đầu tiên hoặc từ ý tưởng đến lần nộp đúng, chỉ cộng phần giao với các khoảng thực sự làm bài đó.

| Bài | Từ mở đề đến ý tưởng đầu tiên | Từ ý tưởng đến lần nộp đúng |
|---|---:|---:|
| A | `6 - 0 = 6` phút | `18 - 6 = 12` phút |
| B | `27 - 18 = 9` phút | Chưa có lần nộp đúng |
| C | `45 - 37 = 8` phút | `68 - 45 = 23` phút |

Với B, sau ý tưởng đầu tiên có `(37 - 27) + (90 - 68) = 32` phút làm việc, nhưng đây là **thời gian đến lúc dừng**, không phải thời gian đến AC. Không điền 32 vào cột “đến lần nộp đúng”.

Nếu một bài bị ngắt trước khi có ý tưởng, áp dụng cùng cách cộng khoảng. Ví dụ độc lập: làm từ phút 10 đến 16, quay lại lúc 30 và có ý tưởng ở 34 thì thời gian tìm ý tưởng là `6 + 4 = 10` phút, không phải `34 - 10 = 24` phút.

## 8. Chốt kết quả tại phút 90

Ngay khi hết giờ:

1. Dừng sửa mã và dừng gửi bài của lượt thi.
2. Lưu bản mã đúng tại thời điểm dừng để không lẫn với bản sửa sau đó.
3. Ghi tình trạng từng bài, các lần nộp còn đang chờ và vướng mắc chưa giải quyết.
4. Chốt số bài có kết quả chấp nhận trong hạn.
5. Nếu tiếp tục luyện, bắt đầu một phần nhật ký riêng mang nhãn **sau hạn**.

Trong tình huống này, mỗi bài chỉ có một điểm khi có lần nộp được chấp nhận trong thời gian thi. Không có điểm một phần cho “ý tưởng gần đúng”, chạy đúng ví dụ, hoặc số lần nộp nhiều.

Với dữ liệu minh họa ở trên:

| Bài | Trạng thái tại mốc chốt | Điểm |
|---|---|---:|
| A | Đã nhận AC ở phút 18 | 1 |
| B | Chưa có AC | 0 |
| C | Đã nhận AC ở phút 68 | 1 |
| **Tổng** | **Hai bài được chấp nhận trong hạn** | **2/3** |

Nếu một lần nộp còn đang chờ tại mốc 90, ghi là **chưa có kết quả xác nhận tại hạn**, không tự đoán AC. Kết quả được trả về sau đó phải nằm trong ghi chú riêng, không âm thầm nhập vào điểm đã chốt của lượt này. Quy ước của cuộc thi thật có thể khác; ở đây đang giữ đúng quy tắc của buổi thi thử.

Một lần AC sau phút 90 cũng không làm điểm thi tăng lên. Nó có giá trị cho việc học, nhưng trả lời một câu hỏi khác: “Sau buổi thi, tôi hoàn thiện được bài nào?”

Nếu làm ngoại tuyến, báo cáo “đã tự kiểm tra, chưa chấm” cho từng bài tương ứng và không cộng thành điểm AC. Khi chấm về sau, lưu kết quả chấm riêng khỏi kết quả trong 90 phút.

## 9. Đọc nhật ký mà không tự đánh lừa mình

Một tổng điểm không đủ kết luận vì sao lượt thi tốt hay kém. Hãy tìm dấu vết cụ thể:

| Quan sát | Câu hỏi nên kiểm tra |
|---|---|
| Mất lâu mới có ý tưởng | Có bỏ qua ràng buộc hoặc mô hình hóa sai yêu cầu không? |
| Có ý tưởng nhanh nhưng sửa mã lâu | Ý tưởng chưa được chứng minh hay lỗi nằm ở cài đặt? |
| Ở một bài rất lâu, không nộp | Có đánh giá lại sau khi hướng đầu tiên thất bại không? |
| Chuyển bài nhiều nhưng không tiến triển | Có để lại điểm nối và bước tiếp theo đủ rõ không? |
| Chạy đúng ví dụ nhưng liên tục WA | Có tự tạo ca biên, ca đối lập hoặc cách tính tay không? |
| Chỉ kịp nộp sát hạn | Có dành đủ thời gian cho kiểm tra trước khi gửi không? |

Không mặc định “chuyển bài nhiều là xấu” hay “kiên trì một bài là tốt”. Chuyển bài có ích khi nó tránh một khoảng mắc kẹt không có hướng. Tiếp tục có ích khi bạn đang thực hiện một chuỗi bước có khả năng kiểm chứng.

Cũng không dùng thời gian làm lại đề đã biết để kết luận mình tìm ý tưởng cho đề mới nhanh hơn. Bộ đề, mức trợ giúp và tình trạng đã biết lời giải đều là điều kiện của phép đo, cần được giữ trong báo cáo.

## 10. Thực hành và tự đối chiếu

### Việc cần làm

Với bộ ba đề đã chốt của tình huống `thi-thu-90-phut`:

1. Điền bảng mã đề và mọi mã thay thế trước giờ thi.
2. Chuẩn bị đồng hồ, mã nguồn và hai loại nhật ký.
3. Chạy một lượt liên tục 90 phút; ghi mỗi lần chuyển bài và mỗi lần nộp.
4. Tại hạn, chốt điểm và tình trạng các bài chưa xong.
5. Tính thời gian làm thực tế của từng bài và hai chặng thời gian ở nơi đủ dữ liệu.

Không cần đọc lời giải để hoàn thành bài thực hành về tổ chức lượt thi này. Bản ghi trung thực của một bài chưa có AC có giá trị hơn việc sửa nhật ký để trông như đã giải được trong hạn.

### Tiêu chí tự đối chiếu

Chỉ mở phần này để kiểm tra cách ghi, không dùng nó làm lời giải cho ba đề:

- Bộ đề có đúng ba nhãn, mỗi nhãn gắn với một mã đã chốt; mã thay thế không xuất hiện giữa buổi.
- Đồng hồ bắt đầu ở lần mở đề đầu tiên, không ở lần viết dòng mã đầu tiên.
- Từng lần chuyển có thời điểm, lý do và ghi chú quay lại nếu cần.
- Các khoảng làm việc không chồng lấn; tổng các khoảng và thời gian khác khớp 90 phút.
- Các lần nộp của cùng một bài giữ nguyên mốc mở đề đầu tiên.
- Bài chưa nộp vẫn có thời điểm dừng và vướng mắc.
- Thời gian dành cho bài khác đã được trừ khỏi các chỉ số của bài đang tính.
- Điểm chỉ phản ánh kết quả chấp nhận trong hạn, không lẫn tự kiểm tra hay kết quả sau hạn.
- Mọi sự cố, trợ giúp và thông tin chưa biết đều được ghi đúng trạng thái.

### Mẫu báo cáo cuối lượt

```text
Lượt thi: thi-thu-90-phut
Bộ đề thực dùng: A=..., B=..., C=...
Thời lượng: 90 phút liên tục / có sự cố: ...
Công cụ và trợ giúp đã dùng: ...

Kết quả trong hạn:
A: ...
B: ...
C: ...
Điểm AC trong hạn: .../3
Lần nộp đang chờ ở hạn, nếu có: ...

Thời gian chủ động:
A: ... phút
B: ... phút
C: ... phút
OTHER: ... phút
Tổng kiểm tra: 90 phút

Điểm chuyển bài quan trọng nhất:
phút ..., từ ... sang ..., vì ...

Bài chưa xong:
đã có ..., còn vướng ..., bước tiếp theo cụ thể ...

Kết quả tự kiểm tra: ...
Kết quả hệ thống chấm: ...
Kết quả sau hạn: ghi riêng, không cộng điểm thi.
```

## Kết luận

Một lượt thi thử đáng tin cần ba điều: đề chưa biết lời giải, đồng hồ không bị sửa theo kết quả và nhật ký đủ chi tiết để giải thích các lần chuyển bài. Hãy tối ưu số bài thực sự hoàn thành trong điều kiện đã chốt, đồng thời giữ dấu vết của những quyết định chưa tốt. Chính dấu vết đó mới cho bạn biết cần cải thiện khâu nào ở lượt tiếp theo.

