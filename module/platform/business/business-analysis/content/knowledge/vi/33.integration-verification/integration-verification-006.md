# Phân tích sự kiện đến muộn, sai thứ tự hoặc trùng lặp

Trong tích hợp theo sự kiện, thứ tự nhận không nhất thiết là thứ tự nghiệp vụ. Một sự kiện có thể được truyền nhiều lần; một bản tin chưa xuất hiện ở thời điểm đối soát có thể tới sau. Nếu cứ ghi đè bằng bản nhận cuối hoặc cộng mỗi lần nhận thành một nghiệp vụ mới, kết quả có thể sai dù từng lần gọi API đều thành công.

BA cần làm rõ **đối tượng được nhận diện, các mốc thời gian, căn cứ xác định thứ tự và tác động nghiệp vụ phải bảo toàn**. Sau đó mới có thể thống nhất cách xử lý, phản hồi và kiểm chứng. Các thuật toán hoặc cấu hình kỹ thuật phải phục vụ những yêu cầu đã được xác nhận này.

Bài dùng dữ liệu và phương án giả lập. Không mặc định một nhà vận chuyển có thứ tự trạng thái, SLA hoặc cơ chế gửi lại cụ thể ngoài dữ kiện được cho.

## 1. Kết quả học tập

Sau bài học, người học có thể:

- Phân biệt đến muộn, sai thứ tự, truyền lặp, xung đột cùng khóa và thiếu quan sát.
- Phân biệt thời điểm nghiệp vụ xảy ra, tiếp nhận và xử lý.
- Đối soát sự kiện giao hàng theo mã vận đơn + mã sự kiện.
- Tái dựng tập dữ kiện tại từng mốc chốt và giữ giới hạn của kết luận.
- Phân tích tác động tới trạng thái, tổng hợp, cảnh báo và hành động bên ngoài.
- Ghi yêu cầu về nhận diện lặp, thứ tự, hiệu chỉnh và xử lý lại có căn cứ.
- Thiết kế tình huống kiểm chứng bao phủ sự kiện đến khác thứ tự hoặc lặp.

## 2. Phân biệt các hiện tượng

| Hiện tượng | Ý nghĩa cần xác định | Không được tự suy |
|---|---|---|
| Đến muộn | Dữ kiện đến sau một mốc hoặc kỳ vọng đã được nêu rõ | Chắc chắn vi phạm SLA hoặc không còn giá trị |
| Sai thứ tự | Thứ tự nhận/xử lý khác thứ tự nghiệp vụ có căn cứ | Bản nhận cuối là trạng thái nghiệp vụ cuối |
| Truyền lặp | Nhiều lần truyền liên quan cùng một sự kiện/yêu cầu theo nhận diện | Có thêm một nghiệp vụ mới |
| Cùng khóa, khác nội dung | Khác biệt cần kiểm tra cơ chế hiệu chỉnh hoặc lỗi dữ liệu | Bản đến sau luôn được ghi đè |
| Thiếu trong tập quan sát | Chưa thấy một dữ kiện trong phạm vi/mốc đang xem | Dữ kiện chắc chắn không xảy ra hoặc mất vĩnh viễn |
| Chưa xử lý | Đã có bằng chứng nhận nhưng bước sau chưa hoàn tất | Nguồn chưa gửi |

Một sự kiện có thể vừa truyền lặp vừa đến sau mốc chốt. Không ép các nhãn thành những nhóm loại trừ nhau nếu chúng mô tả các chiều khác nhau.

### 2.1. “Muộn” phải có mốc so sánh

Có thể nói:

- Đến sau khi một sự kiện xảy ra muộn hơn đã được nhận.
- Đến sau mốc chốt một báo cáo.
- Đến sau điều kiện xử lý được thiết kế.
- Đến sau thời hạn đã được các bên xác nhận.

Chỉ trường hợp cuối có căn cứ thời hạn mới cho phép đánh giá theo thời hạn đó. Bài không cung cấp SLA, nên không gọi một khoảng trễ quan sát được là vi phạm SLA.

### 2.2. Không biến tên mã thành thứ tự

Mã EV-A và EV-B không tự nói A xảy ra trước B. Mã sự kiện có thể chỉ dùng nhận diện.

Muốn xác định thứ tự cần nguồn: mốc xảy ra có nghĩa và đủ tin cậy, số thứ tự trong một phạm vi đã được xác nhận, quan hệ trước–sau của nghiệp vụ hoặc quy tắc khác. Nếu chưa có, giữ kết luận chưa xác định.

Ngay cả mốc thời gian bằng nhau cũng chưa tự tạo thứ tự. Khi cần phân xử, phải làm rõ quy tắc; không tự dùng thứ tự chữ cái hoặc thời điểm nhận như mặc định nghiệp vụ.

## 3. Các mốc thời gian cần tách

| Mốc | Câu hỏi nó trả lời | Nguồn thường cần xác minh |
|---|---|---|
| Thời điểm xảy ra | Sự kiện được xác nhận xảy ra lúc nào? | Bên phát sinh/xác nhận nghiệp vụ |
| Thời điểm gửi | Khi nào một lần truyền được tạo/gửi? | Bên gửi hoặc thành phần trung gian |
| Thời điểm nhận | Khi nào bên nhận quan sát bản tin? | Bên nhận tại từng chặng |
| Thời điểm xử lý | Khi nào bước xử lý cụ thể thực hiện? | Thành phần thực hiện bước đó |
| Mốc chốt | Tập dữ liệu/báo cáo đang xem đến thời điểm nào? | Quy ước của phép đối soát |

Apache Beam phân biệt thời gian sự kiện và thời gian xử lý, đồng thời chỉ ra dữ liệu không nhất thiết xuất hiện theo thứ tự phát sinh. Bài dùng sự phân biệt này để phân tích nghiệp vụ; không yêu cầu giải pháp phải sử dụng Beam. [Apache Beam — Watermarks and late data](https://beam.apache.org/documentation/programming-guide/#watermarks-and-late-data)

### 3.1. Độ trễ quan sát khác thời gian xử lý

Nếu có hai mốc đã xác minh và cùng quy ước:

**Độ trễ đến lần đầu = thời điểm nhận đầu tiên − thời điểm xảy ra.**

**Khoảng chờ trước xử lý = thời điểm bắt đầu bước xử lý − thời điểm nhận tương ứng.**

Hai công thức phục vụ câu hỏi khác nhau. Nếu chỉ có mốc nhận, không thể tính độ trễ từ khi xảy ra. Nếu dùng một mốc do nguồn khác ghi, cần kiểm tra quy ước thời gian và độ tin cậy phù hợp.

Một kết quả âm cần được xác minh về mốc, đồng hồ hoặc nghĩa dữ kiện; không tự đổi thành 0 để báo cáo có vẻ hợp lý.

### 3.2. Mốc chốt không làm dữ kiện ngoài đời biến mất

Một báo cáo tại C chỉ thể hiện những dữ kiện được đưa vào theo quy tắc tại C. Sự kiện tới sau có thể làm cần bổ sung hoặc điều chỉnh báo cáo.

Cần giữ bản kết quả tại mốc cũ và giải thích cập nhật nếu mục đích yêu cầu. Không sửa một kết quả lịch sử mà xóa dấu vết khiến người đọc tưởng ngay tại C đã biết mọi dữ kiện.

### 3.3. Có cơ chế đóng cửa sổ vẫn cần nghĩa nghiệp vụ

Một nền tảng có thể có cơ chế chốt hoặc ước lượng tiến độ dữ liệu. Việc cấu hình đó không tự chứng minh mọi sự kiện nghiệp vụ đã tới hoặc cho phép bỏ dữ kiện tới sau.

Nếu giải pháp dùng cửa sổ thời gian, cần xác nhận cách xử lý dữ kiện sau chốt, tính tạm thời của kết quả, khả năng cập nhật và quyền quyết định. Bài không đặt độ dài cửa sổ hay thời gian cho phép muộn.

## 4. Nhận diện sự kiện và lần truyền

### 4.1. Khóa đối soát của bài

Dữ kiện giao hàng yêu cầu đối soát bằng **mã vận đơn + mã sự kiện**. Cần dùng cả hai thành phần.

- Cùng mã sự kiện ở hai vận đơn khác nhau không tự là trùng.
- Nhiều lần nhận cùng cặp khóa không tự là nhiều sự kiện.
- Cùng cặp khóa nhưng khác nội dung không tự là lặp bình thường.
- Thiếu thành phần khóa cần được nhận diện, không tự ghép bằng một trường gần giống.

Nếu nhiều nguồn có phạm vi mã khác nhau, đó là câu hỏi hợp đồng cần làm rõ trong bối cảnh thực tế; không tự thay khóa được cho trong bài.

### 4.2. Nội dung giống không tự chứng minh cùng ý định

Hai nghiệp vụ riêng có thể mang nội dung giống nhau. Ngược lại, hai lần truyền cùng sự kiện có thể có khác biệt kỹ thuật như nhận diện lần truyền hoặc mốc gửi.

Phép xác định nội dung tương đương phải có căn cứ: so dữ kiện nghiệp vụ nào, chuẩn hóa gì, trường nào chỉ là quan sát của lần truyền. Không chỉ so toàn chuỗi JSON hoặc chỉ so số tiền rồi kết luận mọi trường hợp.

AWS Builders' Library giải thích nhận diện ý định và xử lý tham số khác nhau khi dùng lại một nhận diện là phần quan trọng của hợp đồng thử lại. Vì vậy, cần phân biệt truyền lại cùng ý định với yêu cầu thay đổi kết quả. [AWS — Making retries safe with idempotent APIs](https://aws.amazon.com/builders-library/making-retries-safe-with-idempotent-APIs/)

### 4.3. Giữ được bằng chứng ở nhiều lớp

Một cách tổ chức phân tích gồm:

1. **Lần truyền quan sát:** nhận lúc nào, qua chặng nào, nội dung gì.
2. **Sự kiện được nhận diện:** cặp khóa và nội dung nghiệp vụ sau kiểm tra.
3. **Kết quả sử dụng:** trạng thái, tổng hợp hoặc hành động sinh ra.

Đây là phân biệt khái niệm, không bắt buộc ba bảng dữ liệu. Nó giúp tránh xóa một dòng nhận rồi tưởng đã hủy tác động, hoặc đếm mỗi log thành một sự kiện.

## 5. Ca chính: dữ liệu giao hàng theo hai mốc chốt

### 5.1. Dữ kiện đã cho và giả định bổ sung

Dữ kiện của tình huống: sự kiện API giao hàng có thể **sai thứ tự, gửi trùng hoặc thất lạc**, đối soát theo **mã vận đơn + mã sự kiện**.

Để có thể tính và tự đối chiếu, bài bổ sung **dữ liệu giả lập**:

- Các giờ thuộc cùng ngày và cùng quy ước thời gian.
- Mốc xảy ra trong bảng đã được nguồn xác nhận cho phạm vi bài tập.
- Nguồn đối chiếu xác nhận tập sự kiện của riêng vận đơn VD-01 phát sinh đến C1 = 09:10 gồm E-A, E-B, E-C.
- Nguồn này chưa xác nhận tập đầy đủ của vận đơn khác.
- E-A/B/C là mã nhận diện; không có nghĩa trạng thái hoặc thứ tự từ tên mã.
- Bài chưa có quy tắc xác định trạng thái cuối.

Các giả định chỉ phục vụ tính toán, không khẳng định nhà vận chuyển thực tế có dữ liệu hoặc khả năng đó.

### 5.2. Tập nguồn được xác nhận cho VD-01

| Vận đơn | Sự kiện | Thời điểm xảy ra | Nội dung ký hiệu |
|---|---|---|---|
| VD-01 | E-A | 09:00 | P-A |
| VD-01 | E-B | 09:05 | P-B |
| VD-01 | E-C | 09:08 | P-C |

Trong phạm vi giả định mốc đáng tin cậy, thứ tự xảy ra là E-A → E-B → E-C. Điều này chưa nói chúng tương ứng những trạng thái nào.

### 5.3. Lịch sử tiếp nhận

| Lần nhận | Thời điểm nhận | Vận đơn | Sự kiện | Thời điểm xảy ra được cung cấp | Nội dung |
|---:|---|---|---|---|---|
| 1 | 09:06 | VD-01 | E-B | 09:05 | P-B |
| 2 | 09:07 | VD-01 | E-B | 09:05 | P-B |
| 3 | 09:09 | VD-02 | E-A | 09:02 | Q-A |
| 4 | 09:12 | VD-01 | E-A | 09:00 | P-A |
| 5 | 09:15 | VD-01 | E-C | 09:08 | P-C |

Lần 2 lặp cùng cặp khóa và nội dung với lần 1 theo dữ kiện bài. VD-02/E-A khác VD-01/E-A, dù trùng tên sự kiện.

### 5.4. Tại C1 = 09:10

Tập quan sát chỉ gồm lần 1, 2, 3.

| Phạm vi | Số lần nhận | Số cặp khóa duy nhất |
|---|---:|---:|
| Toàn tập đã nhận tại C1 | 3 | 2 |
| Riêng VD-01 | 2 | 1 |

Với VD-01:

- Đã thấy E-B, có một lần truyền lặp.
- Chưa thấy E-A và E-C trong tập nhận tại C1.
- So với nguồn đã xác nhận cho VD-01 tại C1, có hai cặp khóa chưa nhận được.
- Chưa xác định nơi chậm/mất hoặc việc chúng có tới sau không từ riêng ảnh chụp tại C1.

Không gọi VD-02/E-A là dư hoặc sai chỉ vì nó không có trong tập nguồn của VD-01. Hai tập khác phạm vi.

Không kết luận trạng thái giao hàng cuối. Thậm chí có mốc xảy ra của E-B, bài vẫn chưa có quy tắc chuyển trạng thái hoặc đủ dữ kiện quan sát tại C1.

### 5.5. Tại C2 = 09:16

Lúc này đã có cả năm lần nhận.

| Phạm vi | Số lần nhận | Số cặp khóa duy nhất |
|---|---:|---:|
| Toàn tập đã nhận tại C2 | 5 | 4 |
| Riêng VD-01 | 4 | 3 |

Ba cặp của VD-01 đã khớp với **tập nguồn phát sinh đến C1**. Hai cặp chưa thấy ở C1 đã tới sau.

Kết luận có giới hạn:

> Tại C2, tập nhận có đủ ba cặp khóa VD-01 được nguồn xác nhận phát sinh đến C1. Có một lần truyền lặp E-B. Chưa có căn cứ về các sự kiện có thể phát sinh sau C1 hoặc trạng thái nghiệp vụ cuối.

Không nên viết “VD-01 đã đủ toàn bộ lịch sử mãi về sau” hoặc “đã giao hàng”. Nguồn chỉ xác nhận phạm vi và mốc đã nêu.

### 5.6. Phân tích độ trễ và thứ tự

Độ trễ đến lần đầu của VD-01:

| Sự kiện | Xảy ra | Nhận đầu tiên | Độ trễ |
|---|---|---|---:|
| E-A | 09:00 | 09:12 | 12 phút |
| E-B | 09:05 | 09:06 | 1 phút |
| E-C | 09:08 | 09:15 | 7 phút |

Lần 2 của E-B được nhận sau 2 phút tính từ 09:05, nhưng đó là khoảng đến của một lần truyền lặp, không thay độ trễ nhận đầu tiên 1 phút.

E-A xảy ra trước E-B nhưng tới sau E-B: có sai thứ tự tiếp nhận so với thứ tự xảy ra được giả định xác nhận. E-A và E-C đến sau mốc chốt C1; đây là “muộn so với mốc C1”, chưa phải vi phạm SLA.

Trung bình độ trễ nhận đầu tiên cho ba sự kiện VD-01 là **(12 + 1 + 7)/3 ≈ 6,67 phút**. Cần ghi đúng ba sự kiện trong tập đã có đủ hai mốc, không biến thành thời gian xử lý hay mục tiêu vận hành.

### 5.7. Một xung đột mới sau đó

Giả sử tại 09:18 nhận **VD-01/E-B với nội dung P-B2**, khác P-B.

Bài chưa có cơ chế sửa sự kiện cùng mã. Do đó:

- Vẫn nhận diện cùng cặp khóa.
- Có nội dung khác cần xác minh.
- Không tự đếm như sự kiện nghiệp vụ mới.
- Không tự bỏ qua như lặp cùng nội dung.
- Không lấy 09:18 để quyết định P-B2 là dữ kiện đúng hơn.

Cần hỏi P-B2 có phải hiệu chỉnh hợp lệ không, nội dung đổi ở nguồn hay ánh xạ, có phiên bản/căn cứ nào và kết quả trước chịu ảnh hưởng thế nào.

## 6. Phân tích tác động tới kết quả nghiệp vụ

### 6.1. Lịch sử sự kiện khác trạng thái hiện tại

Có thể cần giữ E-A dù nó đến sau E-B để giải thích lịch sử. Việc có thêm E-A không tự nói trạng thái hiện tại phải đổi về “trước E-B”.

Cách xác định trạng thái phụ thuộc quy tắc nghiệp vụ. Những cách như chọn theo mốc xảy ra, số thứ tự nguồn, quan hệ chuyển trạng thái hoặc hiệu chỉnh có thể được xem xét; chưa có căn cứ thì chưa chọn một cách làm mặc định.

Không tạo thứ bậc trạng thái theo tên hoặc lấy giá trị “cao hơn” để tránh lùi. Có nghiệp vụ cho phép hủy, sửa hoặc đảo kết quả; có nghiệp vụ không. Phải có nguồn xác nhận.

### 6.2. Tổng hợp có thể đúng dù thứ tự khác, nhưng không mặc định

Một phép đếm sự kiện duy nhất trong tập đóng có thể không phụ thuộc thứ tự nhận nếu nhận diện đúng và không có hiệu chỉnh. Một chuỗi chuyển trạng thái hoặc hành động có thể phụ thuộc thứ tự.

Cần hỏi:

- Kết quả đang là tập hợp, tổng số, lịch sử hay trạng thái?
- Thêm một sự kiện cũ có làm kết quả khác không?
- Tác vụ xử lý lại có lặp thông báo hoặc giao dịch không?
- Hiệu chỉnh nội dung có cần thay kết quả cũ không?

Không suy một thuật toán dùng được cho phép đếm cũng dùng được cho mọi quyết định.

### 6.3. Tác động bên ngoài cần được theo dõi riêng

Một sự kiện có thể gây thông báo, tạo công việc hoặc một tác động nghiệp vụ khác trong bối cảnh thật. Nếu gửi lại/tính lại, cần xác định tác động nào đã xảy ra và cách bảo toàn ý định.

Nhận biết trùng ở đầu vào chưa tự chứng minh mọi bên tiêu thụ không lặp tác động. Ngược lại, việc nhận lại cùng sự kiện có thể cần trả kết quả đã biết mà không tạo nghiệp vụ mới.

Bài chưa đặt ra các hành động cụ thể cho sự kiện giao hàng. Chúng là câu hỏi để phân tích khi thiết kế thật có tác động.

### 6.4. Báo cáo tạm thời cần được nhận diện

Nếu tại C1 chỉ có E-B, báo cáo nên phản ánh tập biết tại C1 và giới hạn nguồn. Sau C2, có thể cập nhật kết quả hoặc tạo phiên bản theo cơ chế đã được chọn.

Cần làm rõ:

- Báo cáo có phải kết quả tạm thời không?
- Khi nào/điều kiện nào được chốt?
- Dữ kiện tới sau có làm mở lại hoặc điều chỉnh không?
- Ai cần được biết về chênh lệch?
- Làm sao lấy lại kết quả cũ và giải thích phần bổ sung?

Không tự sửa báo cáo cũ mà làm mất việc trước đây chưa có đủ dữ kiện.

## 7. Yêu cầu cần thống nhất trước khi chọn giải pháp

| Nhóm | Câu hỏi cần có căn cứ |
|---|---|
| Nhận diện | Khóa đầy đủ, phạm vi duy nhất, quan hệ sự kiện và lần truyền là gì? |
| Tương đương nội dung | Trường nào quyết định cùng ý định, phép chuyển đổi nào được phép? |
| Thứ tự | Nguồn nào xác định, trong phạm vi nào, xử lý mốc bằng/thiếu thế nào? |
| Muộn | Đang so với mốc nào; có điều kiện đóng hoặc thời hạn thực tế không? |
| Trùng | Kết quả lần gửi lại nghĩa là gì; tác động nào không được lặp? |
| Xung đột | Ai xác minh cùng khóa khác nội dung, có cơ chế hiệu chỉnh không? |
| Thiếu | Nguồn nào chứng minh tập kỳ vọng và tính đầy đủ? |
| Kết quả | Trạng thái, lịch sử, tổng hợp và phản hồi cần biểu diễn điều gì? |
| Xử lý lại | Ai có quyền, phạm vi, phụ thuộc và bằng chứng kiểm chứng? |
| Vận hành | Ai tiếp nhận câu hỏi, cung cấp log/nguồn và kết luận xử lý? |

Một câu hỏi chưa có trả lời không làm mất giá trị phần đã phân tích. Cần ghi công việc hoặc kết luận nào chưa thể dựa vào giả định đó.

## 8. Các hướng xử lý cần đánh giá

Bảng dưới là lựa chọn phân tích, không phải cấu hình đã được chấp thuận cho tình huống.

| Hướng | Mục đích | Giới hạn cần xem |
|---|---|---|
| Nhận diện truyền lặp theo khóa và nội dung | Không tạo thêm tác động từ cùng ý định | Phải xử lý cả trường hợp bước trước đã nhận nhưng bước sau chưa xong |
| Giữ lịch sử và tính lại kết quả dẫn xuất | Bổ sung dữ kiện tới sau mà vẫn giải thích được | Tác động bên ngoài đã xảy ra cần được xét riêng |
| Chờ thêm dữ kiện trước một kết luận | Giảm quyết định quá sớm khi thiếu điều kiện | Cần xác nhận điều kiện chờ, hành vi với dữ kiện không tới và thông tin cho người dùng |
| Xử lý theo thứ tự có căn cứ | Bảo toàn chuỗi khi nghiệp vụ yêu cầu | Cần nguồn thứ tự, phạm vi và cách xử lý thiếu/xung đột |
| Đối soát với nguồn | Phát hiện thiếu hoặc khác nội dung | Nguồn phải có phạm vi/mốc đủ rõ; chưa chắc có khả năng cung cấp lại |
| Giữ ngoại lệ để xác minh | Tránh tự ghi đè khi chưa đủ căn cứ | Cần chủ trách nhiệm và cách tiếp tục, không chỉ đưa vào danh sách rồi quên |
| Cập nhật kết quả tạm thời | Cho người dùng biết dữ liệu đã thay đổi | Cần cách trình bày, lịch sử và nguồn xác nhận phù hợp |

Không chọn “bỏ mọi sự kiện cũ” chỉ để tránh trạng thái lùi. Sự kiện cũ vẫn có thể quan trọng cho lịch sử, tổng hợp hoặc giải thích.

### 8.1. Sắp xếp lại không tự xử lý được mọi vấn đề

Sắp theo mốc xảy ra chỉ phù hợp nếu mốc có nghĩa và quy tắc dùng nó được xác nhận. Nó chưa giải quyết:

- Dữ kiện bị thiếu.
- Hai sự kiện cùng mốc nhưng cần phân xử.
- Đồng hồ/định dạng chưa đáng tin.
- Cùng khóa khác nội dung.
- Tác động đã xảy ra trước khi đủ tập dữ kiện.

Sắp theo mã sự kiện cũng chưa có căn cứ nếu mã không có ngữ nghĩa thứ tự. Bài không cho một số thứ tự nguồn để mặc định sử dụng.

### 8.2. Lưu nhận diện không tự nghĩa tác động đã xong

Cần phân biệt các kết quả:

- Đã quan sát lần truyền.
- Đã nhận diện sự kiện.
- Đã kiểm tra đủ điều kiện.
- Đã hoàn tất bước xử lý.
- Đã tạo tác động nghiệp vụ.
- Đã đối soát kết quả.

Nếu đánh dấu “đã xử lý” ngay sau khi nhận rồi bước sau lỗi, lần gửi lại có thể bị bỏ qua trong khi tác động chưa hoàn tất. Nếu chỉ đánh dấu sau tác động mà không kiểm soát liên hệ phù hợp, gửi lại có thể gây lặp.

Đây là câu hỏi cần bên kỹ thuật giải quyết bằng thiết kế phù hợp, có bằng chứng. BA không cần chọn cơ chế giao dịch cụ thể khi chưa có kiến trúc, nhưng phải mô tả được ý nghĩa và kết quả cần bảo toàn.

### 8.3. Thử lại sau mất phản hồi

Không có phản hồi không chứng minh bên nhận chưa thực hiện. Hợp đồng phải làm rõ giữ định danh nào, kết quả gửi lại nói gì và cách xác minh trước đó đã tác động hay chưa.

Tự tạo mã sự kiện mới để vượt kiểm tra lặp có thể biến cùng sự kiện thành đối tượng khác trong hệ thống. Bài chưa cho phép cơ chế đó.

Số lần thử, khoảng chờ và thời hạn giữ nhận diện là quyết định cần căn cứ thực tế; không tự đặt. Sau khi dữ liệu nhận diện hết phạm vi được giữ, rủi ro nhận một lần gửi rất muộn phải được phân tích trong hợp đồng, không giả vờ mọi lần trùng sẽ được nhớ vĩnh viễn.

### 8.4. Xử lý lại khác tạo nghiệp vụ mới

Cung cấp lại bản tin, xử lý lại bước bị lỗi, tính lại trạng thái và hiệu chỉnh dữ kiện là các hành động khác nhau. Cần gọi đúng tên và phạm vi.

Nếu sự kiện E-A tới sau, có thể cần đưa vào lịch sử hoặc tính lại kết quả theo quy tắc được chọn. Không tự tạo thêm một hành động nghiệp vụ chỉ vì xử lý lại dữ liệu.

Nếu dữ kiện nguồn cần sửa, phải biết cơ chế và quyền. Không xóa/sửa nhật ký để làm tập nhận trông như ngay từ đầu đã đủ và đúng thứ tự.

## 9. Tổ chức phép phân tích trên dữ liệu

### 9.1. Chọn phạm vi trước khi đếm

Nên ghi:

- Hệ thống/chặng quan sát.
- Mã đối tượng hoặc nhóm đối tượng.
- Mốc chốt và loại mốc dùng để lọc.
- Nguồn đối chiếu và mức bao phủ.
- Phiên bản hợp đồng/quy tắc.
- Dữ liệu nào chưa truy xuất được.

Lọc theo thời điểm xảy ra và lọc theo thời điểm nhận cho hai tập khác nhau. Ở ca VD-01, E-A thuộc tập phát sinh trước C1 nhưng chưa thuộc tập nhận trước C1.

Không dùng hai bộ lọc khác nghĩa rồi kết luận một bên làm mất dữ liệu.

### 9.2. Tách các phép đếm

| Phép đếm | Đơn vị |
|---|---|
| Số lần nhận | Lần truyền quan sát |
| Số sự kiện nhận diện duy nhất | Cặp mã vận đơn + mã sự kiện theo phạm vi |
| Số cặp có nội dung xung đột | Khóa có khác biệt cần xác minh |
| Số sự kiện đã hoàn tất bước xử lý | Sự kiện có bằng chứng cho bước cụ thể |
| Số tác động nghiệp vụ | Kết quả thực tế theo định nghĩa của nghiệp vụ |

Bốn lần nhận VD-01 tại C2 không có nghĩa bốn sự kiện hoặc bốn tác động. Cũng không mặc định ba sự kiện duy nhất đều đã được mọi bên xử lý.

### 9.3. SQL hoặc công cụ so tập cần giữ nghĩa

Có thể dùng nhóm theo cặp khóa để tìm nhiều lần xuất hiện, nhưng count lớn hơn 1 mới chỉ báo nhiều dòng cùng khóa. Còn cần xem chúng tương đương hay xung đột nội dung.

So tập khóa tìm dữ kiện chỉ có ở một bên. Muốn kết luận thiếu phải có nguồn và phạm vi tương đương. Không dùng một phép DISTINCT tùy ý để xóa mất trường hợp cùng khóa khác dữ liệu.

Kết quả truy vấn là bằng chứng quan sát, không tự là thẩm quyền chọn dữ kiện đúng hoặc sửa nguồn.

### 9.4. Ghi giả thuyết nguyên nhân riêng với quan sát

“E-A chưa có ở I tại C1” là quan sát theo tập dữ liệu. “S gửi chậm” là giả thuyết cần log nguồn/chặng. Có thể còn nguyên nhân ở đường truyền, tiếp nhận hoặc tập log chưa đầy đủ.

Một hồ sơ nên cho biết điều chắc, điều đang giả định, bằng chứng cần tìm và bên có thể cung cấp. Không quy lỗi từ việc một màn hình chưa hiển thị.

## 10. Kiểm chứng các tình huống kết hợp

### 10.1. Cùng tập sự kiện, nhiều thứ tự nhận

Với một tập dữ kiện được xác nhận, có thể đi thử các thứ tự:

- Theo thứ tự xảy ra.
- Sự kiện trước tới sau.
- Thêm lần truyền lặp vào giữa.
- Tạm thiếu một sự kiện rồi bổ sung.
- Cùng khóa khác nội dung.
- Sự kiện tới sau mốc chốt.

Câu hỏi là kết quả có đáp ứng quy tắc và mục đích đã xác nhận không. Không mặc định mọi kết quả đều phải bằng nhau ở mọi thời điểm; nếu tập dữ kiện tại mốc chốt khác nhau, kết quả tạm thời có thể khác nhưng phải được nhận diện đúng.

### 10.2. Ma trận bằng chứng

| Ca | Bằng chứng cần thấy |
|---|---|
| Lặp cùng khóa/nội dung | Không có nghiệp vụ mới chỉ do lần truyền lại; trạng thái bước xử lý được giải thích |
| Cùng mã sự kiện, vận đơn khác | Không gộp sai khóa |
| Sự kiện trước tới sau | Lịch sử và kết quả theo quy tắc, không đơn giản ghi đè bằng lần nhận cuối |
| Thiếu tại C1, tới ở C2 | Kết luận mỗi mốc đúng phạm vi; phần bổ sung được giải thích |
| Cùng khóa/khác nội dung | Không âm thầm chọn bản; có đường xác minh |
| Đã nhận, bước sau chưa xong | Lần thử lại không làm bỏ sót hoặc lặp tác động ngoài hợp đồng |
| Mốc xảy ra chưa xác minh | Không tự khẳng định thứ tự hoặc độ trễ nghiệp vụ |
| Nguồn chưa chứng minh đủ tập | Không tuyên bố toàn bộ dữ liệu đã đủ |

Bảng là kế hoạch kiểm chứng, chưa phải kết quả kiểm thử đã chạy. Cần dữ liệu, môi trường và quyền phù hợp nếu thực hiện trong dự án.

### 10.3. Tiêu chí kết luận

Một kết luận có ích:

> Trong tập VD-01 phát sinh đến C1 và quan sát đến C2, đã nhận đủ ba cặp khóa nguồn xác nhận, với một lần truyền lặp. Thứ tự nhận khác thứ tự xảy ra trong giả định mốc của bài. Chưa đủ quy tắc để kết luận trạng thái giao hàng cuối; chưa kiểm chứng các tác động phía sau.

Kết luận “tích hợp hoàn hảo” hoặc “chỉ chậm, không có vấn đề” vượt quá bằng chứng. Có thể hết chênh lệch khóa trong tập nhưng vẫn còn vấn đề nội dung, xử lý hoặc kết quả.

## 11. Ca hoàn tiền độc lập

Dữ kiện giả lập:

- Đơn hàng **900.000 đồng**.
- Hai khoản hoàn **300.000** và **200.000 đồng**.
- Yêu cầu thứ hai gửi trùng.

Tổng hoàn duy nhất là **500.000 đồng**, còn **400.000 đồng**. Lần gửi lại không tạo khoản thứ ba.

Nếu có ba lần truyền, không được cộng thành 700.000 đồng chỉ vì ba dòng nhận. Cần nhận diện cùng ý định và kết quả thực hiện.

Dữ kiện chưa cho khóa kỹ thuật hoàn tiền. Không dùng cặp mã vận đơn + mã sự kiện để điền cho ca này, cũng không gộp mọi khoản cùng số tiền thành trùng. Hai yêu cầu nghiệp vụ khác nhau có thể cùng giá trị.

Nếu phản hồi của khoản 200.000 bị mất, đó là kết quả chưa xác định ở bên gọi; chưa có căn cứ tạo khoản mới. Hợp đồng cần xác định cách gửi lại/đối soát và giữ ý nghĩa khoản nghiệp vụ.

## 12. Ca phê duyệt chi phí độc lập

### 12.1. Quy tắc nguồn

1. Kiểm tra tiền là **số nguyên dương trước tiên**.
2. Tiền hợp lệ nhưng thiếu chứng từ thì **trả bổ sung trước chọn cấp**.
3. Phiếu hợp lệ, đủ chứng từ:
   - Trưởng bộ phận duyệt **dưới 20.000.000 đồng**.
   - Giám đốc duyệt **từ 20.000.000 đồng**, gồm bằng ngưỡng.
4. Đo thời gian chờ và tỷ lệ sai cấp.

Chưa có danh mục chứng từ, nguồn xác nhận đầy đủ, SLA, mục tiêu, lịch hiệu lực hoặc quyền đổi quy tắc.

### 12.2. Sự kiện tới sau không được xóa lỗi lịch sử

Nếu một sự kiện chuyển lại đúng cấp tới sau sự kiện giao sai, cần giữ được lần giao đầu thực tế. Không lấy cấp cuối để nói chưa từng có sai.

Nếu dữ kiện chứng từ được cập nhật sau, không tự dùng trạng thái đầy đủ hiện tại để suy rằng lúc giao đầu phiếu đã đủ. Cần dữ kiện phù hợp thời điểm và nguồn.

### 12.3. Phép đo dùng trong bài

**Tỷ lệ sai cấp lần đầu:**

- Mẫu số: phiếu tiền nguyên dương, chứng từ đã xác nhận đầy đủ và cấp giao đầu thực tế đã xác minh.
- Tử số: các phiếu trong mẫu số có cấp giao đầu khác cấp đúng theo quy tắc.
- Giữ lỗi đầu dù sửa sau.
- Phiếu tiền không hợp lệ hoặc thiếu chứng từ đã chọn cấp báo riêng là vi phạm điều kiện định tuyến.
- Mẫu số bằng 0 không phải 0% sai.

**Chờ hoàn tất = lúc người nhận lần đầu bắt đầu xử lý − lúc phân công lần đầu.**

Có đủ hai mốc xác minh thì tính chờ hoàn tất. Có mốc giao và xác nhận chưa bắt đầu tại mốc chốt thì báo tuổi chờ đang mở. Chưa xác minh tình trạng thì báo chưa xác định, không gán 0 và không tự coi đang mở.

Người nhận sai cấp bắt đầu vẫn là mốc người nhận đầu. Ví dụ giao đầu 09:00, sai cấp bắt đầu 09:04, giao lại 09:10, đúng cấp bắt đầu 09:18: chờ người nhận đầu **4 phút**; từ giao đầu đến đúng cấp bắt đầu **18 phút**; từ giao lại đến đúng cấp bắt đầu **8 phút**. Các phép đo cần tên/định nghĩa riêng.

Sự kiện bắt đầu tới sau có thể bổ sung bằng chứng cho phép đo, nhưng phải giữ mốc nghiệp vụ và giới hạn báo cáo. Không thay mốc xảy ra bằng mốc tiếp nhận chỉ để tính được số.

Không có SLA hoặc bằng chứng phê duyệt cuối để kết luận đạt SLA hay đã duyệt xong.

## 13. Hai bài lựa chọn không trộn dữ kiện

- Fit-Gap so sánh **hai phương án CRM**.
- Lựa chọn nhà cung cấp dùng **ba hồ sơ độc lập**, loại bên **chưa chứng minh đủ điều kiện trước khi chấm điểm**.

Một cập nhật bằng chứng điều kiện đến sau cần được quản lý theo cơ chế đánh giá thực tế. Tại thời điểm chưa chứng minh đủ, hồ sơ không được đưa vào chấm chỉ vì dự kiến sẽ bổ sung.

Nếu cơ chế cho phép xét bổ sung, phải hoàn tất xác minh trước khi chấm ở phạm vi tương ứng. Không dùng điểm cao để sửa ngược kết luận điều kiện, không trộn ba hồ sơ nhà cung cấp với hai CRM.

Bài không cung cấp lịch đánh giá, hạn nộp hay nội dung điều kiện cụ thể. Không tự đặt chúng từ ví dụ sự kiện tới muộn.

## 14. Hồ sơ phân tích để các bên cùng hành động

### 14.1. Một phiếu phân tích sự kiện

Có thể dùng các trường:

| Trường | Nội dung |
|---|---|
| Phạm vi | Hệ thống/chặng, đối tượng, mốc chốt |
| Căn cứ | Khóa, nguồn thời gian, nguồn tập kỳ vọng và phiên bản |
| Quan sát | Các lần nhận, sự kiện duy nhất, nội dung khác biệt |
| Phân loại | Muộn so mốc nào, đảo thứ tự theo căn cứ nào, lặp hay xung đột |
| Tác động | Trạng thái, báo cáo hoặc hành động nào có thể khác |
| Điều biết | Kết luận có bằng chứng |
| Điều chưa biết | Nguồn còn thiếu, giả thuyết nguyên nhân và giới hạn |
| Câu hỏi quyết định | Cách xử lý nào cần được xác nhận |
| Trách nhiệm | Bên cung cấp dữ kiện, chủ quy tắc và người thực hiện theo quyền |
| Kiểm chứng | Ca, kết quả mong đợi và bằng chứng sau xử lý |

Một phiếu có thể ngắn nếu phạm vi rõ. Không chỉ ghi “event trễ, nhờ IT xử lý” khi chưa biết cần bổ sung dữ kiện, tính lại hay xác minh nội dung.

### 14.2. Phân trách nhiệm theo loại câu hỏi

- Bên phát sinh/cung cấp nguồn giải thích nghĩa dữ kiện và khả năng cung cấp bằng chứng.
- Bên tiếp nhận giải thích các lần nhận, kiểm tra và bước đã thực hiện.
- Bên tiêu thụ giải thích tập dữ kiện đã dùng và tác động đã tạo.
- Chủ quy tắc xác nhận cách xác định trạng thái hoặc kết quả trong phạm vi.
- Đầu mối phối hợp giữ câu hỏi, phụ thuộc và bằng chứng kiểm chứng.

Đây là nhóm trách nhiệm để làm rõ, không gán chức danh hoặc quyền thật. Một hệ thống có thể đảm nhiệm nhiều chức năng; vẫn cần người/nhóm chịu trách nhiệm khi có ngoại lệ.

### 14.3. Khi nào đủ căn cứ kết luận đã xử lý?

Tùy phát hiện, có thể cần:

- Dữ kiện thiếu đã được xác minh/bổ sung trong phạm vi.
- Xung đột đã có căn cứ và cách xử lý phù hợp.
- Kết quả dẫn xuất phản ánh đúng tập dữ kiện và quy tắc.
- Không tạo tác động nghiệp vụ lặp ngoài ý định.
- Báo cáo tạm thời và phần điều chỉnh có thể giải thích.
- Câu hỏi chưa giải không bị che.
- Bằng chứng và phiên bản được tìm lại.

“Đã gửi lại” hoặc “đã sắp theo thời gian” chỉ là hành động. Cần kết quả đúng nghĩa để đóng phát hiện.

Bài không đặt thời hạn lưu bằng chứng, tần suất đối soát hoặc mức dịch vụ. Những nội dung đó cần căn cứ thực tế nếu nằm trong phạm vi hợp đồng.

## 15. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Gọi mọi khoảng trễ là vi phạm SLA | Tạo kết luận không có căn cứ | Nêu mốc so sánh và dữ kiện thời hạn nếu có |
| Dùng nhận cuối làm nghiệp vụ cuối | Sai khi bản tin tới muộn | Có nguồn và quy tắc thứ tự |
| Chỉ dùng mã sự kiện | Gộp các vận đơn khác nhau | Dùng cặp mã vận đơn + mã sự kiện |
| Cùng khóa đều coi cùng nội dung | Mất xung đột/hiệu chỉnh | So nội dung theo hợp đồng |
| Nội dung giống đều coi trùng | Gộp hai ý định khác nhau | Dùng nhận diện nghiệp vụ có căn cứ |
| Không thấy tại C1 là mất vĩnh viễn | Bỏ khả năng tới sau | Giữ kết luận theo tập và mốc |
| Sắp theo mã chữ | Tạo thứ tự không có nguồn | Không suy thứ tự từ nhãn |
| Lưu “đã thấy” là coi “đã làm xong” | Lần gửi lại bị bỏ trong khi bước sau chưa xong | Theo dõi đúng nghĩa trạng thái xử lý |
| Nhận biết trùng là coi mọi bên không lặp tác động | Lỗi có thể nằm ở bước tiêu thụ | Kiểm chứng kết quả xuyên phạm vi |
| Xóa log lặp là coi đã sửa nghiệp vụ | Mất bằng chứng, hậu quả có thể còn | Phân biệt lần truyền, sự kiện và tác động |
| Mốc thiếu gán 0 | Độ trễ/chờ bị giảm giả | Báo chưa xác định |
| Kết quả lịch sử bị sửa không dấu vết | Không giải thích được lúc đó đã biết gì | Giữ mốc và phần bổ sung |
| Cấu hình kỹ thuật thay quyết định nghiệp vụ | Bỏ dữ kiện hoặc đổi kết quả ngoài căn cứ | Xác nhận yêu cầu trước lựa chọn cấu hình |
| Cùng số dòng là coi cùng dữ kiện | Thiếu có thể bị che bởi trùng | So khóa, nội dung và phạm vi |

## 16. Bài tập tự thực hành

Các bài dùng dữ kiện giả lập. Phần tự đối chiếu ở mục sau; không tự thêm SLA, thứ tự trạng thái, quyền hiệu chỉnh hoặc thời hạn thử lại.

### Bài 1. Phân biệt hiện tượng và kết luận

Đánh giá các phát biểu:

1. “E-A nhận sau E-B nên E-A chắc chắn là trạng thái mới hơn.”
2. “Hai lần nhận cùng cặp mã và nội dung là hai sự kiện nghiệp vụ.”
3. “Chưa thấy E-C tại C1 nghĩa E-C không xảy ra.”
4. “Cùng khóa khác nội dung thì lấy lần nhận cuối.”
5. “Độ trễ 12 phút là vi phạm SLA.”
6. “Có thể biết thứ tự xảy ra nếu nguồn mốc đã được xác nhận trong phạm vi.”
7. “Sự kiện tới sau có thể cần bổ sung lịch sử nhưng chưa chắc làm đổi trạng thái hiện tại.”

Với từng phát biểu, nêu điều có/không có căn cứ và cách diễn đạt phù hợp.

### Bài 2. Tái dựng hai tập quan sát

Giả định nguồn xác nhận đủ tập **VD-01 phát sinh đến C1 = 09:10** gồm:

| Khóa sự kiện | Xảy ra | Nội dung |
|---|---|---|
| VD-01/E-A | 09:00 | P-A |
| VD-01/E-B | 09:05 | P-B |
| VD-01/E-C | 09:08 | P-C |

Lịch sử nhận:

| Nhận lúc | Khóa | Nội dung |
|---|---|---|
| 09:06 | VD-01/E-B | P-B |
| 09:07 | VD-01/E-B | P-B |
| 09:09 | VD-02/E-A | Q-A |
| 09:12 | VD-01/E-A | P-A |
| 09:15 | VD-01/E-C | P-C |

Các giờ cùng ngày/cùng quy ước; mốc xảy ra trong bảng được xác nhận cho bài tập. C2 = 09:16.

Yêu cầu:

- Đếm lần nhận và cặp khóa duy nhất tại mỗi mốc cho toàn tập và riêng VD-01.
- Nêu dữ kiện VD-01 chưa có tại C1.
- Nêu thứ tự nhận nào khác thứ tự xảy ra.
- Tính độ trễ nhận đầu của ba sự kiện VD-01 và trung bình.
- Nêu giới hạn của kết luận đầy đủ tại C2.
- Nêu có được gọi VD-02 là dư/sai từ nguồn trên không.

### Bài 3. Mốc thời gian chưa có căn cứ

Một tập dữ liệu khác chỉ có mã vận đơn, mã sự kiện và thời điểm nhận. Không có mốc xảy ra, số thứ tự hoặc quy tắc nghiệp vụ.

Một người đề nghị sắp theo mã sự kiện rồi tính độ trễ bằng cách trừ thời điểm nhận với ngày sửa bản ghi.

Hãy nêu điều có thể phân tích, điều chưa thể kết luận và thông tin cần bổ sung. Không tự tạo thứ tự hoặc đồng nhất ngày sửa với thời điểm xảy ra.

### Bài 4. Đã thấy không phải đã hoàn tất

I nhận một sự kiện, đánh dấu “đã thấy”, sau đó bước tạo kết quả ở T chưa hoàn tất. Lần gửi lại bị bỏ ngay vì I thấy khóa đã có. Chưa có đủ bằng chứng tác động nghiệp vụ xảy ra hay chưa.

Hãy:

1. Nêu vì sao kiểm tra khóa tồn tại chưa đủ.
2. Phân biệt các trạng thái cần biết.
3. Nêu câu hỏi về thử lại/xử lý lại và tác động.
4. Viết một kết luận có giới hạn.
5. Nêu vì sao không được tự tạo mã sự kiện mới để “chạy cho xong”.

### Bài 5. Xung đột cùng khóa

Sau dữ liệu Bài 2, tại 09:18 nhận VD-01/E-B/P-B2. Chưa có cơ chế hiệu chỉnh cùng mã.

Nêu phân loại, điều không được tự làm và các loại nguồn/bằng chứng cần xác minh. Giải thích vì sao cùng khóa không cho phép coi đây là lặp bình thường.

### Bài 6. Hoàn tiền độc lập

Đơn 900.000 đồng, hai khoản hoàn 300.000 và 200.000 đồng; yêu cầu thứ hai gửi trùng.

Hãy tính tổng duy nhất và số còn lại. Nêu vì sao ba lần gửi không tạo ba khoản và tại sao không thể dùng riêng giá trị 200.000 để xác định mọi trường hợp trùng. Không dùng khóa giao hàng cho ca này.

### Bài 7. Phê duyệt và phép đo độc lập

Nguồn quy tắc:

- Tiền nguyên dương kiểm tra trước.
- Tiền hợp lệ nhưng thiếu chứng từ trả bổ sung trước chọn cấp.
- Phiếu đủ điều kiện dưới 20 triệu tới trưởng bộ phận; từ 20 triệu tới giám đốc.

Dữ kiện giả lập:

- Có 4 phiếu tiền nguyên dương, chứng từ đủ đã xác nhận và cấp giao đầu thực tế đã xác minh.
- Một phiếu sai đầu rồi được chuyển đúng.
- Một phiếu khác thiếu chứng từ nhưng đã chọn cấp.
- Trong nhóm 4 phiếu, hai phiếu có chờ hoàn tất 5 và 9 phút; một phiếu xác nhận chưa bắt đầu có tuổi chờ 25 phút tại mốc chốt; một phiếu chưa xác minh tình trạng.
- Một sự kiện chuyển đúng cấp được nhận sau mốc ghi nhận giao sai.

Tính kết quả và các nhóm báo riêng. Giải thích sự kiện chuyển đúng tới sau có xóa lỗi đầu không; nêu điều chưa đủ căn cứ để kết luận.

### Bài 8. Hai bộ lựa chọn riêng

Fit-Gap có hai CRM. Lựa chọn nhà cung cấp có ba hồ sơ độc lập. Một hồ sơ chưa chứng minh đủ điều kiện nhưng có thể bổ sung sau; người đánh giá muốn chấm ngay rồi xem lại.

Nêu quy tắc phải giữ tại thời điểm hiện tại, câu hỏi về cơ chế bổ sung và lý do không tự đặt lịch/hạn từ ví dụ sự kiện muộn. Không trộn hai bộ hồ sơ.

## 17. Gợi ý tự đối chiếu

### Bài 1

1. Không có căn cứ: thứ tự nhận khác thứ tự nghiệp vụ. Cần nguồn thứ tự.
2. Sai theo giả thiết cùng sự kiện truyền lại: hai lần truyền không tự là hai nghiệp vụ.
3. Không đủ căn cứ: có thể chưa nhận tại C1, chưa xử lý hoặc còn thiếu quan sát.
4. Không đủ căn cứ: cần cơ chế hiệu chỉnh, nguồn và quyền chọn dữ kiện.
5. Không có SLA trong đề. Chỉ có thể báo độ trễ quan sát so các mốc được xác nhận.
6. Có thể trong giới hạn nguồn và phạm vi mốc đã xác nhận, nhưng chưa tự biết nghĩa trạng thái.
7. Phù hợp như một câu hỏi/hướng phân tích; việc đổi trạng thái phụ thuộc quy tắc.

Không cần mọi phát biểu đúng/sai đơn giản. Điểm quan trọng là nêu điều kiện của kết luận và giữ phần chưa biết.

### Bài 2

| Mốc/phạm vi | Lần nhận | Cặp khóa duy nhất |
|---|---:|---:|
| C1 toàn tập | 3 | 2 |
| C1 riêng VD-01 | 2 | 1 |
| C2 toàn tập | 5 | 4 |
| C2 riêng VD-01 | 4 | 3 |

Tại C1, VD-01 chưa có E-A và E-C trong tập nhận so với nguồn đã xác nhận. E-B truyền lặp. VD-02/E-A là khóa khác.

E-A xảy ra 09:00 nhưng nhận 09:12, sau E-B xảy ra 09:05 và nhận 09:06. Đây là đảo thứ tự nhận so thứ tự xảy ra có căn cứ trong bài.

Độ trễ nhận đầu: E-A **12 phút**, E-B **1 phút**, E-C **7 phút**. Trung bình **20/3 ≈ 6,67 phút**. Lần E-B nhận lại không được dùng thay mốc nhận đầu.

Tại C2 đã có đủ ba cặp VD-01 của tập nguồn phát sinh đến C1. Chưa có căn cứ cho mọi sự kiện có thể phát sinh sau C1 hoặc trạng thái giao hàng cuối. Nguồn không bao phủ VD-02 nên chưa thể gọi nó dư/sai.

### Bài 3

Có thể phân tích thứ tự nhận, số lần xuất hiện theo cặp khóa và khác biệt nội dung nếu có. Chưa thể xác định thứ tự xảy ra hoặc độ trễ từ khi xảy ra chỉ từ dữ kiện hiện có.

Mã không có nghĩa thứ tự; ngày sửa bản ghi không tự là mốc nghiệp vụ. Cần nguồn mốc/quan hệ thứ tự, quy ước thời gian và mục đích tính. Nếu không có, báo giới hạn thay vì tạo số.

### Bài 4

Khóa đã có chỉ chứng minh một trạng thái nhận diện theo thiết kế, chưa chứng minh T hoàn tất. Cần biết đã nhận, đã kiểm tra, đã bắt đầu, đã tạo tác động và đã đối soát đến đâu.

Câu hỏi cần làm rõ gồm: kết quả trước có thể đã xảy ra không; bên nào biết; lần thử lại có thể tiếp tục bước còn thiếu mà không tạo thêm tác động không; phản hồi nào nói đúng nghĩa; quyền xử lý lại nằm ở đâu.

Kết luận phù hợp:

> Đã có bằng chứng I nhận diện sự kiện, nhưng chưa đủ bằng chứng hoàn tất bước T hoặc tác động nghiệp vụ. Việc bỏ lần gửi lại chỉ dựa trên khóa có thể làm phần còn thiếu không được tiếp tục; cần kiểm tra hợp đồng/trạng thái và bằng chứng trước khi chọn biện pháp.

Tự tạo mã mới có thể làm cùng sự kiện thành nghiệp vụ khác theo nhận diện. Chưa có nguồn cho phép cơ chế đó.

### Bài 5

Đây là cùng cặp khóa, khác nội dung. Không tự ghi đè bằng P-B2, không đếm thành sự kiện mới và không bỏ như lặp cùng dữ kiện.

Cần bản tin nguồn, ánh xạ/phiên bản, cơ chế hiệu chỉnh, bằng chứng thời điểm và kết quả đã dùng P-B. Chủ nguồn/quy tắc cần xác nhận nội dung và cách xử lý theo trách nhiệm thực tế.

Cùng khóa giúp liên hệ để đối soát; nó không làm hai nội dung khác nhau tự trở thành tương đương.

### Bài 6

Tổng duy nhất **500.000 đồng**, còn **400.000 đồng**. Khoản 200.000 chỉ bị truyền lại, không tạo khoản thứ ba.

Giá trị giống nhau chưa đủ nhận diện vì hai yêu cầu mới có thể cùng giá trị. Cần cơ chế/khóa thể hiện cùng ý định trong ca hoàn tiền; đề chưa cung cấp, không tự điền từ giao hàng.

### Bài 7

- Sai cấp lần đầu: **1/4 × 100% = 25%**.
- Chuyển đúng sau đó, dù sự kiện nhận trước hay sau, không xóa lỗi giao đầu đã được xác minh.
- Phiếu thiếu chứng từ đã chọn cấp báo riêng là vi phạm điều kiện định tuyến.
- Trung bình chờ hoàn tất: **(5 + 9)/2 = 7 phút**.
- Báo riêng một phiếu đang mở tuổi chờ 25 phút và một phiếu chưa xác định.
- Không gán 0 hoặc tự coi chưa xác minh là đang mở.

Nếu dữ kiện mới bổ sung bằng chứng, cần cập nhật kết luận trong đúng phạm vi và giữ lịch sử. Không lấy cấp cuối thay cấp đầu hoặc thời điểm nhận thay thời điểm sự kiện.

Không có SLA, mục tiêu hoặc kết quả duyệt cuối để kết luận đạt SLA, mọi phiếu đã xong hay giá trị đã cải thiện.

### Bài 8

Bên chưa chứng minh đủ điều kiện phải loại trước chấm điểm theo dữ kiện. “Có thể bổ sung” không phải “đã chứng minh đủ”.

Nếu cơ chế cho phép bổ sung, cần xác nhận cách tiếp nhận và hoàn tất xác minh trước khi chấm trong vòng/phạm vi tương ứng. Bài không có hạn nộp hoặc lịch đánh giá để tự đặt. Giữ hai CRM và ba hồ sơ nhà cung cấp độc lập.

## 18. Bảng kiểm phân tích sự kiện

- Khóa đối soát đầy đủ và phạm vi nhận diện đã rõ.
- Sự kiện nghiệp vụ khác với lần truyền và bước xử lý.
- Muộn được so với một mốc cụ thể.
- Thứ tự có nguồn, không suy từ mã hoặc thứ tự nhận.
- Mốc xảy ra, gửi, nhận, xử lý và chốt được phân biệt.
- Dữ liệu có cùng quy ước thời gian và nguồn đủ tin cậy trong phạm vi tính.
- Lặp cùng nội dung khác xung đột cùng khóa.
- Thiếu trong tập quan sát khác không xảy ra hoặc mất vĩnh viễn.
- Tập kỳ vọng có nguồn, phạm vi và mốc bao phủ.
- Lịch sử, trạng thái, tổng hợp và tác động được phân tích riêng.
- Nhận diện đã có không bị hiểu thành mọi bước đã xong.
- Thử lại/xử lý lại không tự tạo ý định mới.
- Kết quả sau mốc chốt có cách giải thích và lịch sử phù hợp.
- Ca kiểm chứng có trùng, muộn, sai thứ tự, thiếu và xung đột khi liên quan.
- Kết luận nêu rõ tập, phiên bản, bằng chứng và giới hạn.
- Không tự đặt SLA, thời gian bỏ dữ kiện, thứ tự trạng thái hoặc quyền hiệu chỉnh.

Phân tích tốt giữ được câu chuyện nghiệp vụ dù thông điệp đi theo đường không hoàn hảo. Nhóm cần biết điều gì đã xảy ra, điều gì mới chỉ được quan sát và điều gì vẫn chưa đủ căn cứ để quyết định.

## Tài liệu tham khảo

- [Apache Beam — Watermarks and late data](https://beam.apache.org/documentation/programming-guide/#watermarks-and-late-data): tham chiếu phân biệt thời gian sự kiện, xử lý và dữ liệu tới sau.
- [AWS — Making retries safe with idempotent APIs](https://aws.amazon.com/builders-library/making-retries-safe-with-idempotent-APIs/): tham chiếu nhận diện ý định khi thử lại và khác biệt tham số dưới cùng nhận diện.

Tập dữ liệu, các mốc C1/C2 và phương án xử lý trong bài là giả lập. Chúng không phải chính sách hoặc cam kết của một nền tảng tích hợp hay nhà vận chuyển thực tế.
