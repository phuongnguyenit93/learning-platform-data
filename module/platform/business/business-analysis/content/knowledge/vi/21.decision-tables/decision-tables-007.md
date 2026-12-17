# Thiết kế tổng hợp kết quả khi áp dụng chính sách Collect

Collect phù hợp khi nhiều quy tắc có thể cùng áp dụng và nghiệp vụ cần giữ các kết quả đó hoặc tổng hợp chúng. Điểm khó không chỉ là chọn C, C+ hay C#. BA cần biết mỗi kết quả đại diện cho gì, phần nào được cộng, có trùng ý nghĩa không và bên nhận cần một số hay một danh sách có thể giải thích.

Một phép tổng hợp đúng về số học vẫn có thể sai nghiệp vụ. Cộng ba bản nhận yêu cầu không đồng nghĩa có ba giao dịch duy nhất. Đếm ba phát hiện trên một lượt cũng không đồng nghĩa ba lượt sai. Thiết kế cần giữ đơn vị, định danh và căn cứ của từng phần đóng góp.

Bài học dùng ví dụ điểm trừu tượng, hoàn tiền và đối soát phiếu giả lập. Các ngữ cảnh độc lập, không cộng chung dữ liệu hoặc tạo chính sách mới cho nhau.

## 1. Xác định tập kết quả trước khi chọn phép tổng hợp

Trước Collect, hãy trả lời:

- Một lần đánh giá bảng đang xét đối tượng nào?
- Mỗi quy tắc khớp tạo một đóng góp có nghĩa gì?
- Cần giữ toàn bộ đóng góp hay chỉ một số tổng hợp?
- Hai đóng góp bằng giá trị có phải cùng một sự kiện/nguyên nhân không?
- Có đơn vị, dấu hoặc miền giá trị nào phải thống nhất?
- Không có dòng khớp nghĩa là không có phát hiện, thiếu dữ liệu hay ngoài miền?
- Bên sử dụng cần giải thích kết quả bằng những chi tiết nào?

Collect xét các quy tắc khớp trong một lần đánh giá. Nó không tự lặp qua mọi phần tử của một danh sách đầu vào, không tự nhóm tất cả phiếu của một kỳ và không tự nhận diện giao dịch nghiệp vụ duy nhất.

Nếu câu hỏi là chọn đúng một cấp theo hai miền loại trừ, Collect không phải cách thay cho Unique. Nếu câu hỏi là thu nhiều phát hiện cùng đúng, C có thể phù hợp.

## 2. Phân biệt C và các dạng tổng hợp

| Policy | Kết quả cần hiểu |
|---|---|
| C không toán tử | Danh sách các đầu ra khớp, không cam kết thứ tự |
| C+ | Tổng các đầu ra |
| C< | Giá trị nhỏ nhất |
| C> | Giá trị lớn nhất |
| C# | Số lượng đầu ra |

Đặc tả DMN mô tả các toán tử Collect và hạn chế tổng hợp với đầu ra nhiều cột. [OMG DMN, Collect operators](https://www.omg.org/spec/DMN/1.5/PDF#page=81).

Không lấy phần tử đầu của C làm kết quả ưu tiên. Nếu cần thứ tự theo quy tắc hoặc theo ưu tiên đầu ra, đó là ý nghĩa khác cần lựa chọn/đặc tả phù hợp.

Trong các ví dụ tổng hợp số của bài, đầu ra là các giá trị số cùng đơn vị. Không dùng C+ trực tiếp trên nhãn chữ hoặc một kết quả phức hợp rồi đoán trường nào sẽ được cộng.

C# đếm đầu ra, không tự đếm số giá trị khác nhau. Hai quy tắc cùng trả 2 có thể là hai đóng góp độc lập; không tự biến chúng thành một vì giá trị giống nhau.

## 3. Ví dụ số học đơn giản để kiểm tra hợp đồng

Giả sử ba cờ A/B/C là dữ kiện của một ví dụ trừu tượng. Các điểm chỉ để học tổng hợp, không phải thang rủi ro, tiêu chí nhà cung cấp hoặc chính sách duyệt.

| Quy tắc | Điều kiện | Đầu ra điểm |
|---|---|---:|
| R1 | Cờ A đúng | 1 |
| R2 | Cờ B đúng | 2 |
| R3 | Cờ C đúng | 2 |

Khi cả ba đúng:

| Cách lấy kết quả | Kết quả |
|---|---|
| C | Danh sách gồm 1, 2 và 2, không dùng thứ tự làm cam kết |
| C+ | 5 điểm |
| C< | 1 điểm |
| C> | 2 điểm |
| C# | 3 đầu ra |

Không phải tổng 3 điểm do chỉ giữ hai giá trị phân biệt 1 và 2. Nếu R2/R3 thật sự là hai đóng góp được phép cộng, cả hai giá trị 2 đều được tính. Ngược lại, nếu chúng thực chất mô tả cùng một nguyên nhân, vấn đề nằm ở thiết kế quy tắc/đơn vị đóng góp, không thể giải quyết chỉ bằng phép cộng.

Trung bình 5/3 có thể được tính ở một bước phù hợp sau khi xác định số phần tử và ý nghĩa phép chia, nhưng không phải một toán tử Collect trung bình được liệt kê trong bảng trên. Không thực hiện phép chia khi số phần tử/đầu ra không phù hợp hợp đồng.

## 4. Xác định đóng góp có được phép cộng không

Một đóng góp cần có đơn vị và căn cứ. Các trường hợp cần phân biệt:

| Tình huống | Có thể cộng ngay không? |
|---|---|
| Hai khoản độc lập, cùng đơn vị, cùng phạm vi đã xác nhận | Có cơ sở xem xét cộng theo yêu cầu nghiệp vụ |
| Hai quy tắc cùng phản ánh một tác động | Có nguy cơ cộng trùng; cần làm rõ |
| Một giá trị là phút, một giá trị là đồng | Không cộng thành một tổng có nghĩa |
| Hai mức ưu tiên 1/2/3 | Chưa có cơ sở coi tổng là mức nghiệp vụ |
| Một giá trị là tỷ lệ, một giá trị là số lượng | Không cộng như cùng đại lượng |
| Hai phép tính áp dụng trên nhóm giao nhau | Phải xác định phần giao trước tổng hợp |

Ví dụ hai cải tiến cùng hứa giảm đúng ba phút tìm dữ liệu trên cùng lượt không tự tạo sáu phút khi làm cả hai. Cần xác định phần độc lập và kiểm chứng tác động kết hợp.

Tương tự, một bảng thu các loại sai lệch có thể trả hai phát hiện cho một lượt. Tổng số phát hiện có ý nghĩa riêng; không gọi nó là số lượt có lỗi khi chưa nhóm theo lượt.

## 5. Khi cần cả tổng và lý do

Một con số tổng có thể khó giải thích. Nghiệp vụ có thể cần biết những quy tắc nào đóng góp, dữ kiện nào làm chúng khớp và phần nào đã được xử lý.

Có thể thiết kế C không toán tử trả cấu trúc gồm các thành phần như mã phát hiện và giá trị đóng góp. Ví dụ biểu diễn JSON minh họa, không phải cú pháp FEEL:

```json
[
  {"findingCode": "CHECK_A", "points": 1},
  {"findingCode": "CHECK_B", "points": 2},
  {"findingCode": "CHECK_C", "points": 2}
]
```

Đây là ví dụ danh sách kết quả phức hợp. Không đổi trực tiếp một bảng nhiều cột sang C+ rồi kỳ vọng engine chỉ cộng cột `points`. Cần tách một đầu ra số phù hợp hoặc thu danh sách rồi thiết kế bước tổng hợp/kiểm tra cấu trúc riêng theo yêu cầu.

Trong thiết kế thực tế, có thể cần thêm mã quy tắc/phiên bản và khóa đóng góp. Những trường đó phục vụ truy vết; không tự trở thành một trọng số hoặc quyền thao tác.

Giữ chi tiết giúp phát hiện cộng trùng và giải thích thay đổi. Nếu chỉ lưu tổng, hai kết quả có cùng số nhưng do các nguyên nhân khác nhau sẽ khó phân biệt.

## 6. Thiết kế rõ khi không có quy tắc khớp

Không mặc định Collect luôn trả danh sách rỗng hoặc C+ luôn trả 0 khi không có hit. Theo ngữ nghĩa được nêu trong DMN 1.5, không khớp dùng đầu ra mặc định nếu có, nếu không là `null`. [OMG DMN, decision table invocation](https://www.omg.org/spec/DMN/1.5/PDF#page=127).

Cần xác định trong hợp đồng:

- Không khớp có phải một kết quả hợp lệ trong miền không?
- Kết quả không có phát hiện được biểu diễn thế nào?
- Phân biệt không có phát hiện với thiếu dữ liệu/lỗi đánh giá ra sao?
- Bước sau có được phép đổi một trạng thái cụ thể sang danh sách rỗng/0 không, theo điều kiện nào?
- Công cụ/phiên bản thực thi đã được kiểm chứng đúng hợp đồng chưa?

Không đổi mọi `null` thành 0 rồi coi là đã kiểm tra và đạt. Một giá trị không có có thể cần được đối soát theo lý do, không chỉ theo hình dạng đầu ra.

Thêm một dòng luôn khớp trả 0 cũng không vô hại trong mọi policy. Nó có thể không đổi tổng C+ khi các đóng góp còn lại hợp lệ, nhưng tăng C# thêm một, làm C có phần tử 0 và có thể kéo C< về 0. Chỉ dùng một đóng góp trung tính khi ý nghĩa và tác động đã được thiết kế rõ.

## 7. Ví dụ hoàn tiền: chuẩn bị đúng tập nghiệp vụ trước phép cộng

### 7.1. Dữ kiện độc lập

Đơn hàng giả lập có giá trị 900.000 đồng. Có hai yêu cầu hoàn riêng 300.000 và 200.000 đồng; yêu cầu thứ hai được gửi trùng.

Đặt mã minh họa để phân biệt:

| Lần nhận | Mã yêu cầu nghiệp vụ | Số tiền yêu cầu | Ghi chú |
|---|---|---:|---|
| N1 | RF1 | 300.000 | Yêu cầu thứ nhất |
| N2 | RF2 | 200.000 | Yêu cầu thứ hai |
| N3 | RF2 | 200.000 | Gửi lại cùng yêu cầu thứ hai |

Mã lần nhận và mã yêu cầu là hai khái niệm khác nhau. Giả định RF1/RF2 đã thực hiện thành công đúng một lần, không có giao dịch khác.

### 7.2. Kết quả cần có

Tổng hoàn duy nhất là 300.000 + 200.000 = 500.000 đồng. Giá trị còn lại là 400.000 đồng. Nếu cộng thẳng ba lần nhận như ba khoản hoàn, tổng báo cáo thành 700.000 đồng và còn 200.000 đồng, sai dữ kiện nghiệp vụ.

Hit policy không tự biết N3 là bản gửi lại RF2. Cần xác định yêu cầu duy nhất/trạng thái thành công và dữ liệu thực tế được phép đưa vào tổng.

Một chuỗi xử lý khái niệm có thể là:

```text
Các lần nhận/yêu cầu
  → xác định đúng yêu cầu nghiệp vụ và dữ liệu bất nhất nếu có
  → đối chiếu kết quả thực hiện thành công theo yêu cầu
  → tạo tập khoản hoàn duy nhất thuộc phạm vi
  → tính tổng theo yêu cầu đã xác nhận
  → đối chiếu giá trị còn lại
```

Đây là mô tả phân tích, không phải quy định triển khai hoặc quyền phê duyệt hoàn tiền. Bài chưa cung cấp điều kiện cho phép một yêu cầu hoàn mới.

### 7.3. Điều Collect không tự làm

C+ cộng đầu ra của các quy tắc khớp, không tự duyệt qua danh sách giao dịch và khử trùng theo mã yêu cầu. Nếu bài toán tổng hợp một tập giao dịch động, cần mô hình hóa rõ cách chọn/tổng hợp tập đó; không biến mỗi giao dịch thành một dòng quy tắc cố định rồi coi là thiết kế tổng quát.

Không khử trùng theo số tiền: hai yêu cầu riêng có thể cùng số tiền. Không khử trùng toàn bộ theo mã đơn hàng: RF1/RF2 là hai lần hoàn riêng. Không xóa mọi event của cùng yêu cầu: một yêu cầu có thể có các mốc nhận/bắt đầu/hoàn tất hợp lệ.

Khóa nghiệp vụ và quy tắc tác động lặp cần được xác nhận; cùng khóa khác nội dung phải được đối soát thay vì âm thầm ghi đè.

## 8. Ví dụ Collect thu các nhận xét về phiếu

### 8.1. Giữ quy tắc của quy trình chính

Quy tắc giả lập:

1. Kiểm tra tiền là số nguyên dương trước tiên.
2. Tiền hợp lệ nhưng thiếu chứng từ: trả bổ sung trước chọn cấp.
3. Phiếu hợp lệ, đủ chứng từ dưới 20 triệu tới trưởng bộ phận; từ 20 triệu tới giám đốc.
4. Đo chờ và tỷ lệ sai cấp.

Chưa có danh mục chứng từ, SLA, quyền duyệt thay, người dùng cụ thể hoặc tiêu chí duyệt cuối cùng.

Bảng chọn cấp nên giữ hai miền loại trừ trong miền đủ điều kiện, không dùng Collect để trả cả hai cấp. Ví dụ C ở phần này là **đối soát dữ liệu thực tế**, không phải cách điều khiển phân luồng hoặc cho phép đi sai.

### 8.2. Các nhận xét có thể cùng xuất hiện

| Quy tắc đối soát giả lập | Điều kiện phải có bằng chứng | Mã nhận xét |
|---|---|---|
| F1 | Tiền hợp lệ, chứng từ đủ, có phân công đầu tiên và cấp thực tế khác cấp đúng theo ngưỡng | `WRONG_LEVEL` |
| F2 | Tiền hợp lệ, chứng từ thiếu, có bằng chứng chọn cấp trước khi trả bổ sung | `EARLY_SELECTION` |
| F3 | Có lần phân công còn hiệu lực trong phạm vi theo dõi, được xác nhận chưa bắt đầu tại mốc chốt | `WAITING_OPEN` |

F3 là nhận xét trạng thái, không tự là vi phạm SLA. Nó không đồng nghĩa người xử lý chậm hoặc có quyền chuyển cấp. Cần điều kiện dữ liệu để không nhầm một phân công đã kết thúc/đã bị thay bằng phân công khác là còn mở.

Một lượt vừa phân sai vừa đang chờ có thể tạo hai nhận xét. C không toán tử phù hợp khi cần giữ cả hai. Nếu chỉ cần số nhận xét, một thiết kế C# với một cột đầu ra phù hợp có thể đếm chúng; con số đó không tự là số lượt sai cấp.

Nếu hai dòng đối soát thực chất cùng phát hiện một lỗi, có thể tạo hai nhận xét trùng ý nghĩa. Cần sửa danh mục/khóa phát hiện hoặc thiết kế tổng hợp sau đó. Không tự xóa mọi mã giống nhau nếu chúng có thể thuộc các lần/đối tượng khác nhau.

## 9. Phân biệt số phát hiện, số lượt và tỷ lệ

Giả sử một lượt có hai nhận xét, một lượt khác có một. Tổng nhận xét là ba; số lượt có ít nhất một nhận xét là hai. Nếu trong đó chỉ một nhận xét là phân sai cấp, số lượt sai cấp có thể là một.

Không dùng tổng C# làm ngay tử số một tỷ lệ theo lượt. Cần nhóm theo đúng khóa, xác định loại phát hiện và điều kiện áp dụng.

Định nghĩa sai cấp lần đầu của bài:

> Số lượt hợp lệ, đủ chứng từ có lần phân công đầu tiên sai cấp / tổng lượt hợp lệ, đủ chứng từ có lần phân công đầu tiên.

Phiếu thiếu chứng từ bị chọn cấp sớm là vi phạm thứ tự riêng, không tự được đưa vào mẫu số trên. Phiếu chưa biết chứng từ tại lúc chọn cấp cũng không tự coi là đủ. Cần báo phần chưa đủ bằng chứng, không biến chúng thành không có phát hiện.

Việc khắc phục sau không xóa sai lần đầu của tập lịch sử. Bảng đối soát cần dữ liệu cấp đầu tiên, không chỉ cấp cuối sau sửa.

## 10. Ví dụ độc lập về API giao hàng

Sự kiện API có thể đến sai thứ tự, gửi trùng hoặc thất lạc. Trong tình huống giả lập này, đối soát theo mã vận đơn + mã sự kiện.

Khi tổng hợp số sự kiện hay số nhận xét chất lượng, cần phân biệt:

- Số lần nhận bản tin.
- Số cặp mã vận đơn + mã sự kiện duy nhất.
- Số sự kiện đã áp dụng tác động nghiệp vụ.
- Số bất nhất/phát hiện, có thể nhiều trên một bản tin hoặc sự kiện.

Cùng cặp khóa gửi lại không tạo thêm sự kiện duy nhất; khác vận đơn không gộp chỉ vì cùng mã sự kiện. Cùng cặp khóa khác nội dung cần đối soát. Một bản tin đến muộn không tự là trạng thái mới nhất, và số trong mã event không tự là thứ tự thời gian.

C# chỉ đếm đầu ra của các quy tắc khớp trong lần đánh giá, không thay những định nghĩa đếm trên. Thiếu bản tin chưa chứng minh hoạt động không xảy ra. Không dùng thứ tự của C để tạo thứ tự nghiệp vụ.

Ví dụ độc lập với hoàn tiền và phiếu; không cộng các đơn vị này thành một tổng hoạt động chung không có nghĩa.

## 11. Kiểm chứng phép tổng hợp bằng ca phù hợp

Một bộ ca nên kiểm tra:

| Ca | Điều cần chứng minh |
|---|---|
| Một quy tắc khớp | Giá trị/danh sách đúng kiểu và đơn vị |
| Nhiều quy tắc khớp khác giá trị | Tổng/min/max/count đúng ý nghĩa |
| Hai đầu ra bằng giá trị nhưng độc lập | Không khử trùng chỉ theo giá trị |
| Hai quy tắc cùng một nguyên nhân | Không cộng trùng ngoài mục tiêu |
| Không có hit | Hành vi theo hợp đồng, không tự coi `null` là đạt/0 |
| Thiếu dữ liệu hoặc sai kiểu | Không làm rơi thành “không có phát hiện” mà không có căn cứ |
| Kết quả phức hợp | Giữ đúng thành phần; không tổng hợp trực tiếp nhiều cột ngoài ngữ nghĩa hỗ trợ |
| Dữ liệu gửi lại | Không nhân đôi yêu cầu/giao dịch nghiệp vụ |

Khi triển khai, cần chạy trong công cụ/phiên bản được chọn với hợp đồng đầu ra đã chốt. C không có thứ tự bảo đảm thì phép kiểm chứng không nên thất bại chỉ vì danh sách đảo vị trí, trừ khi bài đã thiết kế một thứ tự ở bước khác.

Cũng cần giữ bằng chứng từng đóng góp khi mục đích yêu cầu giải thích. Một tổng đúng ở một ca chưa chứng minh các phần tử nguồn đã được chọn đúng.

## 12. Bài thực hành phần A: thiết kế tổng hợp

### Đề bài

Dùng ba cờ và đầu ra 1/2/2 tại phần 3. Hãy:

1. Tính C+, C<, C>, C# khi cả ba đúng.
2. Mô tả kết quả C không dựa thứ tự.
3. Giải thích vì sao khử trùng theo giá trị làm tổng sai nếu hai giá trị 2 là đóng góp độc lập.
4. Nếu hai quy tắc thực ra cùng một tác động, cần sửa gì trước tổng hợp?
5. Nếu cần mã lý do và điểm, chọn cách giữ chi tiết nào; có đổi thẳng bảng nhiều cột sang C+ được không?
6. Nêu hợp đồng cần có khi không có hit, và tác động của một dòng luôn khớp trả 0 tới C#/C<.
7. Với hoàn tiền RF1/RF2, tính tổng đúng và nêu vì sao phép cộng trên ba lần nhận sai phạm vi.

### Gợi ý tự đối chiếu

C+=5, C< cho 1, C> cho 2, C#=3. C chứa 1,2,2, không cam kết thứ tự. Khử giá trị trùng thành 1,2 cho tổng 3, mất một đóng góp độc lập. Nếu cùng một tác động, cần định nghĩa/khóa đóng góp hoặc sửa quy tắc, không cho phép cộng rồi giải thích sau.

C có thể giữ cấu trúc chi tiết theo thiết kế, sau đó tổng hợp phần cần với bước riêng; không mặc định C+ trên nhiều output sẽ chọn cột điểm. Không hit phải theo hợp đồng/engine đã kiểm chứng, không tự là []/0. Dòng luôn khớp 0 tăng số đầu ra và có thể làm min thành 0.

Hoàn RF1/RF2 thành công duy nhất là 500.000 đồng, còn 400.000. Ba lần nhận có một gửi lại RF2; cộng thành 700.000 là nhầm đơn vị bản nhận với khoản hoàn. C+ không tự giải quyết khóa nghiệp vụ hoặc duyệt danh sách động.

## 13. Bài thực hành phần B: Collect và chỉ số phiếu

### Đề bài

Có sáu lượt giả lập khác nhau. Số tiền có đơn vị đồng. Các thời điểm cùng ngày, cùng múi giờ; mốc chốt 10:00. Dữ liệu điều kiện/lần phân công đầu tiên và trạng thái còn mở được giả định đủ; dấu “—” không phải 0.

| Lượt | Tiền | Chứng từ/diễn biến | Cấp thực tế lần đầu | Phân công | Bắt đầu ở người nhận lần đầu |
|---|---:|---|---|---|---|
| E01 | 19.000.000 | Đủ | Trưởng bộ phận | 09:00 | 09:10 |
| E02 | 20.000.000 | Đủ; phân công này còn mở tại 10:00 | Trưởng bộ phận | 09:05 | — |
| E03 | 0 | Dừng trước chứng từ/chọn cấp | Chưa chọn | — | — |
| E04 | 25.000.000 | Thiếu; trả trước chọn cấp | Chưa chọn | — | — |
| E05 | 25.000.000 | Đủ | Giám đốc | 09:10 | 09:40 |
| E06 | 18.000.000 | Đủ; phân công này còn mở tại 10:00 | Trưởng bộ phận | 09:20 | — |

Áp dụng F1–F3 ở phần 8 trong phạm vi dữ liệu đã cho. Không có ca thiếu bằng chứng ở tập này; bảng chưa cung cấp ai đã duyệt cuối cùng.

Thực hiện:

- Liệt kê nhận xét của E02/E06, tổng số nhận xét và số lượt có nhận xét.
- Có được lấy ba nhận xét chia bốn lượt đủ điều kiện để gọi tỷ lệ sai cấp không?
- Tính sai cấp lần đầu theo định nghĩa tại phần 9.
- Tính chờ hoàn tất trung bình, tuổi chờ mở E02/E06 và giải thích vì sao F3 không tự là vi phạm thời hạn.
- Nêu vì sao các lượt không có nhận xét cần được diễn giải theo hợp đồng không-hit, không tự suy mọi kiểm soát của toàn hệ thống đã đạt.

### Gợi ý tự đối chiếu

E02 có `WRONG_LEVEL` và `WAITING_OPEN`; E06 có `WAITING_OPEN`. Tổng ba nhận xét trên hai lượt có nhận xét, nhưng chỉ một lượt sai cấp. E01/E03/E04/E05 không có nhận xét F1–F3 theo dữ kiện đã cho. Điều đó chỉ nói về các kiểm tra và phạm vi này.

Mẫu số sai cấp gồm E01/E02/E05/E06: bốn lượt hợp lệ, đủ chứng từ đã có phân công đầu tiên. E02 sai, tỷ lệ 1/4 = 25%, không phải 3/4. Hai trạng thái đang chờ không tự là lỗi cấp hoặc vi phạm SLA. E03/E04 không thuộc mẫu số này.

Chờ hoàn tất E01=10 phút, E05=30 phút, trung bình 20 phút. E02 có tuổi chờ mở 55 phút, E06 40 phút tại 10:00; báo riêng, không điền 0 hoặc đưa các tuổi chờ vào trung bình như đã bắt đầu. Chưa có SLA để kết luận vi phạm thời hạn. Bảng không có phê duyệt cuối cùng hoặc mốc ở đúng cấp sau khắc phục để kết luận thêm.

Các kết quả C không có thứ tự bảo đảm. Nếu không có hit, dùng hành vi được đặc tả/kiểm chứng; không biến mọi dữ liệu thiếu hoặc lỗi đánh giá thành danh sách rỗng không phát hiện.

## 14. Giữ khả năng giải thích sau tổng hợp

Một thiết kế đủ rõ nên giữ được:

- Đối tượng/lần đánh giá và miền áp dụng.
- Quy tắc nào đóng góp, giá trị gì và đơn vị nào.
- Lý do các đóng góp được phép cùng tồn tại/cộng.
- Khóa để phân biệt độc lập với trùng cùng nghiệp vụ.
- Policy/toán tử, kiểu đầu ra và hợp đồng không-hit.
- Nguồn/phiên bản dữ liệu và phần chưa xác minh.
- Cách nối tổng với chi tiết khi cần đối soát.

Khi thêm quy tắc, cần xem nó có giao với các đóng góp cũ không và tổng có còn cùng nghĩa. Khi đổi C thành C+/C# hoặc ngược lại, hợp đồng kết quả thay đổi; nơi sử dụng và ca kiểm chứng cần được xem lại.

Collect có ích khi nghiệp vụ thật sự cần nhiều kết quả cùng áp dụng. Tổng hợp đúng cần giữ ý nghĩa từng phần đóng góp, không chỉ chọn một toán tử cho ra một con số thuận tiện.