# Phân tích chênh lệch dữ liệu, quy tắc và cơ chế ra quyết định

Khi một phiếu đến sai cấp duyệt, nguyên nhân có thể nằm ở dữ liệu đầu vào, cách diễn đạt quy tắc hoặc cơ chế đưa kết quả vào thực tế. Sửa điều kiện ngưỡng chưa giải quyết được việc đọc nhầm phiên bản. Bổ sung dữ liệu cũng chưa giải quyết được việc người không phù hợp vẫn có thể ra quyết định.

BA cần phân tích theo chuỗi từ dữ liệu đến hành vi, thay vì gộp mọi vấn đề vào một câu “hệ thống quyết định sai”. Bài học sử dụng duyệt phiếu đề nghị chi để phân biệt chênh lệch dữ liệu, chênh lệch quy tắc và chênh lệch cơ chế ra quyết định. Các bản ghi và cấu hình trong bài đều là dữ liệu giả lập phục vụ thực hành.

## 1. Kết quả cần đạt

Sau bài học, người học có thể:

- Phân biệt đầu vào, quy tắc, kết quả xác định cấp và quyết định thực tế.
- Phát hiện chênh lệch về ý nghĩa trường, đơn vị, chất lượng và phiên bản dữ liệu.
- Đối chiếu quy tắc nghiệp vụ với biểu thức hoặc bảng đang áp dụng.
- Đánh giá thứ tự kích hoạt, phân công và thẩm quyền người quyết định.
- Ghi riêng phần chưa đủ bằng chứng, không quy lỗi theo dữ liệu hiện tại một cách máy móc.
- Liên kết chênh lệch với bằng chứng, yêu cầu sửa và trường hợp kiểm chứng.
- Diễn giải đúng thời gian chờ và tỷ lệ sai cấp khi các lớp có sai lệch khác nhau.

## 2. Một kết quả cần được lần theo cả chuỗi

Có thể dùng sơ đồ lập luận:

```text
Dữ liệu của đúng phiếu và phiên bản
  -> Kiểm tra điều kiện đầu vào
  -> Áp dụng quy tắc xác định cấp
  -> Tạo kết quả cấp cần nhận
  -> Phân công thực tế
  -> Người thực tế xem xét và quyết định
  -> Ghi nhận bằng chứng
```

Đây là sơ đồ khái niệm, không phải bản vẽ BPMN hoặc DMN đầy đủ.

| Lớp | Câu hỏi chính | Ví dụ chênh lệch |
|---|---|---|
| Dữ liệu | Thông tin có đúng nghĩa, đúng đơn vị, đủ và đúng phiên bản không? | Số tiền có phần thập phân bị làm tròn; thiếu snapshot tại phân công |
| Quy tắc | Điều kiện và kết quả có đúng căn cứ nghiệp vụ không? | Dùng “trên 20 triệu” thay cho “từ 20 triệu” |
| Cơ chế quyết định | Quy tắc được gọi khi nào, kết quả đến ai và ai được thực hiện? | Chọn cấp trước khi đủ chứng từ; người sai vai trò vẫn ra quyết định |
| Truy vết | Có giải thích được chuỗi đã xảy ra không? | Chỉ còn cấp hiện tại, không truy được lần đầu |

Một phát hiện có thể liên quan nhiều lớp. Không cần ép mỗi vấn đề vào đúng một loại rồi bỏ qua phần còn lại. Tuy nhiên, phải chỉ rõ bằng chứng đang chứng minh lớp nào và nguyên nhân nào còn là giả thuyết.

## 3. Căn cứ bắt buộc của tình huống

### 3.1. Quy tắc nghiệp vụ

1. Trước tiên kiểm tra số tiền là số nguyên dương. Số 0, số âm và số có phần thập phân không hợp lệ. Không làm tròn hoặc thay giá trị để vượt kiểm tra.
2. Số tiền hợp lệ nhưng thiếu chứng từ: trả bổ sung trước khi chọn cấp duyệt.
3. Với phiếu có số tiền hợp lệ và đủ chứng từ:
   - Dưới 20.000.000 đồng: trưởng bộ phận duyệt.
   - Từ 20.000.000 đồng, kể cả đúng ngưỡng: giám đốc duyệt.
4. Đo thời gian chờ và tỷ lệ sai cấp.

Quyết định **cấp nào xem xét** khác quyết định **đồng ý hay không đồng ý khoản chi**. Bài có đủ dữ kiện xác định cấp, chưa có toàn bộ tiêu chí nội dung để đánh giá chấp thuận khoản chi.

### 3.2. Giả định thực hành và giới hạn

Bài giả định kế toán tiếp nhận kiểm tra, hệ thống có thể hỗ trợ xác định/phân công cấp, và người đúng cấp thực hiện xem xét. Phiếu sai số tiền được trả sửa; sau sửa hoặc bổ sung, kiểm tra dữ liệu hiện tại từ số tiền trước.

Danh mục chứng từ, SLA, cơ chế ủy quyền và chính sách tự duyệt chưa được cung cấp. Không tự dùng chúng làm điều kiện hoặc cách giải thích một sai lệch.

Khi dữ liệu bài nói người quyết định có vai trò nào tại sự kiện, vai trò đó đã được xác nhận cho mục đích thực hành. Không có ngoại lệ hoặc ủy quyền khác trong các trường hợp đã nêu.

## 4. Phân tích chênh lệch dữ liệu

### 4.1. Xác định ý nghĩa trước khi xem giá trị

| Nội dung | Câu hỏi đối chiếu |
|---|---|
| Tên và nghĩa | “Số tiền” là số tiền đầu vào, đã xác thực hay tổng sau điều chỉnh? |
| Đơn vị | Đồng Việt Nam hay đơn vị khác đã được quy đổi theo hợp đồng? |
| Kiểu và miền giá trị | Có thể nhận giá trị không hợp lệ để kiểm tra không? Giá trị hợp lệ phải đáp ứng gì? |
| Độ đầy đủ | Trường thiếu là chưa biết, chưa thực hiện hay không áp dụng? |
| Nguồn | Ai tạo, hệ thống nào xác nhận? |
| Phiên bản | Kết quả gắn với bản phiếu nào? |
| Thời điểm | Dữ liệu có hiệu lực hoặc được quan sát lúc nào? |
| Liên kết | Kết quả kiểm tra, phân công và quyết định có cùng mã phiếu không? |

Không dùng tên trường giống nhau để kết luận hai hệ thống đang hiểu cùng nghĩa. Ví dụ, một bên gửi “20” với nghĩa 20 triệu, bên nhận hiểu là 20 đồng có thể dẫn đến định tuyến khác. Chỉ quy đổi khi hợp đồng dữ liệu xác định rõ; không tự đoán đơn vị để làm kết quả có vẻ hợp lý.

### 4.2. Giữ đầu vào và kết quả xác thực khác nhau

Một mô hình logic thực hành có thể tách:

| Trường/nhóm | Ý nghĩa |
|---|---|
| Số tiền đầu vào | Giá trị được gửi, có thể không hợp lệ |
| Kết quả kiểm tra số tiền | Hợp lệ hoặc không hợp lệ |
| Số tiền đã xác thực, VND | Chỉ có khi đầu vào đáp ứng số nguyên dương |
| Kết quả chứng từ | Chưa kiểm tra, thiếu hoặc đủ |
| Kết quả đầu vào | Không hợp lệ về số tiền, cần bổ sung hoặc đủ điều kiện |
| Phiên bản/lần gửi | Dữ liệu mà kết quả áp dụng |

Nếu nhận 19.500.000,5 đồng rồi làm tròn thành 19.500.001 đồng, hệ thống đã thay giá trị để vượt kiểm tra. Chênh lệch không được giải quyết bằng cách tuyên bố giá trị sau làm tròn là đầu vào gốc.

Không đổi “chưa kiểm tra chứng từ” thành “thiếu” hoặc “đủ”. Ba trạng thái có ý nghĩa khác nhau. Đặc biệt, số tiền không hợp lệ phải bị xử lý trước; không tạo ra bằng chứng rằng chứng từ đã được kiểm tra nếu việc đó chưa xảy ra.

### 4.3. Dữ liệu hiện tại không thay cho snapshot quá khứ

Giả sử bản hiện tại ghi 25 triệu, cấp đang thấy là trưởng bộ phận. Nếu chưa biết số tiền, chứng từ và quy tắc ở lần phân công đầu, chưa đủ để kết luận lần đầu đã sai.

Cần tìm dữ liệu tại sự kiện liên quan. Nếu có phiên bản trước và sau, phải nối đúng kết quả kiểm tra với phiên bản đã dùng.

Ví dụ này không quy định quyền sửa sau phân công. Nó minh họa nhu cầu phân tích lịch sử, không tự cho phép mọi thay đổi dữ liệu.

Thiếu snapshot là khoảng trống thông tin cần xác minh. Chưa có snapshot trong đầu vào đánh giá cũng chưa chứng minh mọi nguồn của doanh nghiệp đều không lưu.

## 5. Phân tích chênh lệch quy tắc

### 5.1. Viết quy tắc đủ phạm vi

Có thể quản lý các quy tắc bằng mã thực hành:

| Mã | Phạm vi | Điều kiện | Kết quả |
|---|---|---|---|
| BR-01 | Lần gửi hiện tại | Số tiền không nguyên dương | Chưa tiếp tục chọn cấp |
| BR-02 | Số tiền đã hợp lệ | Chứng từ thiếu | Bổ sung trước khi chọn cấp |
| BR-03 | Đủ điều kiện | Số tiền < 20.000.000 đồng | Trưởng bộ phận |
| BR-04 | Đủ điều kiện | Số tiền >= 20.000.000 đồng | Giám đốc |

Ngưỡng đúng chưa đủ nếu bỏ phạm vi “đủ điều kiện”. Một quy tắc tính cấp từ mọi số tiền được gửi vào, kể cả phiếu thiếu chứng từ, không thể thay cho chuỗi điều kiện đã cho.

### 5.2. Kiểm tra các dạng chênh lệch

| Dạng | Ví dụ | Cách kiểm tra |
|---|---|---|
| Bỏ sót giá trị biên | Nhánh giám đốc dùng > 20 triệu | Thử đúng 20 triệu |
| Chồng lấn điều kiện | Hai nhánh cùng chứa bằng ngưỡng | Kiểm tra một đầu vào có nhiều kết quả không |
| Thiếu điều kiện áp dụng | Chọn cấp dù chưa đủ chứng từ | Thử phiếu hợp lệ về số tiền nhưng thiếu hồ sơ |
| Mặc định không có căn cứ | Dữ liệu chưa rõ thì luôn trả trưởng bộ phận | Kiểm tra trạng thái chưa biết và đường làm rõ |
| Khác biệt giữa tài liệu và cấu hình | Tài liệu từ 20 triệu, biểu thức trên 20 triệu | So nội dung và phiên bản thực thi |
| Quy tắc không có chủ thể xác nhận | Mỗi nhóm dùng một ngưỡng | Xác định nguồn nghiệp vụ có thẩm quyền |

Thứ tự “số tiền trước, chứng từ sau, cấp duyệt sau cùng” cần được diễn đạt rõ. Không thay bằng việc chạy tất cả rồi giấu kết quả cấp cho tới lúc gửi, nếu việc đó đã có ý nghĩa chọn cấp sớm.

### 5.3. Phân biệt thiếu quy tắc và lỗi hiện thực quy tắc

Nếu quy tắc đã rõ là từ 20 triệu, nhưng cấu hình dùng > 20 triệu, cần xử lý chênh lệch hiện thực. Không biến nó thành câu hỏi “có nên đổi ngưỡng không?” chỉ để hợp thức hóa kết quả.

Nếu chưa có chính sách ủy quyền, đó là thông tin còn thiếu. Không tự thêm một dòng “trưởng bộ phận thay giám đốc khi chờ lâu” rồi coi ma trận đã đầy đủ.

Một bảng quy tắc, biểu thức hoặc mô hình DMN có thể giúp diễn đạt. Tuy nhiên, cần chỉ rõ đầu vào, đầu ra, điều kiện được gọi và phiên bản. Sơ đồ phụ thuộc quyết định không tự thay thế luồng thực hiện trong BPMN.

## 6. Phân tích cơ chế ra quyết định

Ngay cả khi dữ liệu và nội dung quy tắc đúng, cơ chế vẫn có thể sai.

### 6.1. Các điểm cần kiểm tra

| Điểm trong cơ chế | Câu hỏi |
|---|---|
| Điều kiện sẵn sàng | Có chặn việc chọn cấp trước khi đủ điều kiện không? |
| Kích hoạt | Việc đánh giá bắt đầu bởi sự kiện nào, dùng bản dữ liệu nào? |
| Thực hiện quy tắc | Người/hệ thống có dùng đúng phiên bản không? |
| Sử dụng đầu ra | Kết quả “giám đốc” có thật sự dẫn đến nơi nhận tương ứng không? |
| Phân công | Ai thực nhận lần đầu, có trùng công việc hoặc ghi đè lịch sử không? |
| Thẩm quyền thực tế | Người ra quyết định tại sự kiện có vai trò phù hợp không? |
| Ngoại lệ | Chưa có dữ liệu hoặc người nhận thì làm rõ ra sao? |
| Giải thích | Có truy được vì sao có kết quả đó không? |

“Đã phân công giám đốc” không chứng minh quyết định cuối do giám đốc thực hiện. “Biểu thức ngưỡng đúng” không chứng minh biểu thức chỉ được gọi sau kiểm tra chứng từ.

### 6.2. Chia rõ các đầu ra

| Đầu ra | Ý nghĩa |
|---|---|
| Kết quả kiểm tra đầu vào | Có được tiếp tục đến chọn cấp hay không |
| Cấp theo quy tắc | Vai trò phải được chọn khi đủ điều kiện |
| Cấp phân công thực tế | Nơi đã nhận công việc |
| Người và vai trò quyết định | Chủ thể thực tế đã ra kết quả |
| Quyết định về phiếu | Kết quả xem xét nghiệp vụ |

Không dùng một trường “approver” để chứa tất cả những nghĩa này mà không giải thích. Ghi đúng tên cấp ở một chỗ có thể che sai ở bước khác.

### 6.3. Giữ đường chưa rõ và giới hạn quyền

Nếu chưa xác định đủ chứng từ, chưa được coi như đủ để chọn cấp. Nếu chưa có người khả dụng, cần đầu mối điều phối và quy tắc phù hợp, không tự đổi thẩm quyền.

Thao tác thủ công, chạy tự động hoặc xử lý lại đều cần giữ các điều kiện bắt buộc. Một quyền sửa phân công không mặc nhiên là quyền ra quyết định thay cấp phù hợp.

## 7. Bộ dữ liệu phân tích giả lập

Tất cả thời điểm cùng ngày, theo giờ lịch; chốt lúc **10:00**. Phiên bản và kết quả được nêu là dữ kiện của từng trường hợp. Các trường hợp độc lập.

| Mã | Dữ liệu và quy tắc đang quan sát | Hành vi |
|---|---|---|
| K01 | 10.000.000 đồng, đủ chứng từ | Phân công trưởng bộ phận 09:00; đúng vai trò bắt đầu 09:10 |
| K02 | Đầu vào 19.500.000,5 đồng; cơ chế làm tròn thành 19.500.001 và đánh dấu hợp lệ | Tạo phân công trưởng bộ phận; chưa có bằng chứng sửa đầu vào từ người đề nghị |
| K03 | 20.000.000 đồng, đủ chứng từ; biểu thức cấu hình CFG-01 ghi “nếu số tiền > 20 triệu thì giám đốc, còn lại trưởng bộ phận” | Phân công đầu trưởng bộ phận 09:05; sửa giám đốc 09:15; bắt đầu 09:25 |
| K04 | 20.000.000 đồng; thiếu chứng từ lúc chọn cấp 09:03; đủ sau bổ sung và kiểm tra lại 09:10 | Chọn trước giám đốc 09:03; chỉ tạo phân công 09:12; đúng vai trò bắt đầu 09:30 |
| K05 | 25.000.000 đồng, đủ chứng từ; cấp theo quy tắc và phân công đều là giám đốc | Phân công 09:20; người thực tế bắt đầu 09:40 và ra quyết định có vai trò trưởng bộ phận tại sự kiện |
| K06 | Bản hiện tại 25.000.000 đồng, đủ chứng từ, đang thấy cấp trưởng bộ phận; chưa có dữ liệu tại phân công đầu | Chưa đủ căn cứ tái hiện lần phân công đầu |
| K07 | 30.000.000 đồng, đủ chứng từ | Phân công giám đốc 09:30; chưa bắt đầu tại 10:00 |

Với K03, chưa ai thực tế xem xét trước 09:25. Với K04, dữ liệu đủ điều kiện đã được xác nhận trước phân công 09:12, nhưng việc chọn cấp sớm đã có bằng chứng riêng.

Với K05, vai trò thực tế được xác nhận là trưởng bộ phận; không có ngoại lệ hoặc ủy quyền trong dữ kiện. Vì vậy, không dùng một giả định ủy quyền để giải thích kết quả.

K06 là trường hợp chưa đủ bằng chứng, không phải một sai cấp được xác nhận.

## 8. Lập ma trận theo lớp

| Mã chênh lệch | Trường hợp | Lớp liên quan | Phần khác biệt có bằng chứng | Điều còn cần xác minh |
|---|---|---|---|---|
| G-D01 | K02 | Dữ liệu và kiểm tra quy tắc | Giá trị không hợp lệ bị thay bằng số nguyên để cho qua | Những đường nhận đầu vào nào có cùng hành vi, nơi thực hiện biến đổi |
| G-R01 | K03 | Quy tắc được hiện thực | Biểu thức > 20 triệu không khớp yêu cầu >= 20 triệu | Phạm vi dùng CFG-01 và các cấu hình liên quan |
| G-M01 | K04 | Điều kiện kích hoạt/cơ chế | Chọn cấp trước khi đủ chứng từ | Điểm kích hoạt và cách giữ kết quả chọn sớm |
| G-M02 | K05 | Thực hiện quyết định/thẩm quyền | Đầu ra cấp đúng nhưng người thực tế quyết định sai vai trò | Cách kiểm soát người thực hiện và nguồn cho phép hành động |
| G-D02 | K06 | Bằng chứng dữ liệu lịch sử | Chưa có dữ liệu để đối chiếu phân công đầu | Snapshot, lịch sử và nguồn có thể tái hiện |

K01 chưa cho thấy chênh lệch trong phạm vi được cung cấp. K07 đang chờ không tự là một lỗi: chưa có SLA để kết luận vi phạm. Cần theo dõi tuổi và cơ chế điều phối đã được xác nhận nếu có.

G-D01 có thể cần sửa cả cách giữ dữ liệu và điều kiện kiểm tra; không chỉ đổi nhãn trường. G-M01 không được đóng bằng việc giấu cấp đã chọn trên màn hình nếu hệ thống vẫn chọn trước.

G-D02 được ghi là khoảng trống bằng chứng của việc đánh giá, chưa kết luận cơ chế đã phân công sai. Nếu tìm thấy snapshot cho biết lúc đầu là số tiền dưới ngưỡng và đủ chứng từ, kết luận về lần đầu có thể khác với việc chỉ nhìn bản hiện tại.

## 9. Đo lường giúp phát hiện nhưng không thay thế phân tích

### 9.1. Quy ước

```text
Chờ tại hàng đợi duyệt
  = Thực tế bắt đầu xem xét
    − Thời điểm phân công/đưa vào hàng đợi

Tỷ lệ sai cấp
  = Phiếu đủ điều kiện sai ở lần phân công đầu
    / Phiếu đủ điều kiện đã có lần phân công đầu
    × 100%
```

Đủ điều kiện là số tiền nguyên dương và đủ chứng từ tại lúc phân công. Sửa về sau không xóa lỗi đầu. Phiếu không đủ điều kiện mà đã phân công là lỗi kiểm soát đầu vào riêng, không đưa vào mẫu số này.

Mẫu số 0 thì chưa xác định. Đã bắt đầu nhưng thiếu mốc là thiếu dữ liệu. Chưa bắt đầu tại chốt thì báo tuổi hàng đợi, không ghi chờ bằng 0. Mốc hoàn tất quyết định không thay bắt đầu. Bổ sung chứng từ ngoài hàng đợi cần phép đo riêng.

### 9.2. Cùng một chỉ số không nhìn thấy mọi chênh lệch

Các phiếu đủ điều kiện tại lần phân công đầu có bằng chứng là K01, K03, K04, K05, K07: tổng 5. K03 sai cấp đầu:

```text
Tỷ lệ sai cấp trong nhóm được xác định của mẫu
  = 1 / 5 × 100% = 20%
```

K02 không hợp lệ về số tiền nên là lỗi kiểm soát đầu vào, không đưa vào mẫu số. K06 chưa xác định được điều kiện tại phân công đầu; báo chưa đủ bằng chứng, không tự coi là đủ điều kiện hoặc đúng cấp.

K04 vẫn có lỗi chọn cấp quá sớm, dù lần phân công khi đã đủ điều kiện là đúng cấp. K05 có lỗi người thực tế quyết định sai vai trò, dù phân công đầu đúng. Tỷ lệ sai cấp lần đầu không phản ánh đầy đủ hai lỗi này.

Chờ có đủ hai mốc trong nhóm đã xác định:

| Phiếu | Chờ |
|---|---:|
| K01 | 10 phút |
| K03 | 20 phút |
| K04 | 18 phút |
| K05 | 20 phút |

Trung bình là **(10 + 20 + 18 + 20) / 4 = 17 phút**. K05 có dấu bắt đầu thực tế nên tính được khoảng thời gian; kết quả thời lượng không làm hành vi sai vai trò trở thành hợp lệ.

K07 đang chờ 30 phút tại 10:00, chưa có khoảng chờ kết thúc. K06 chưa đủ dữ liệu lịch sử nên không gán thời lượng hoặc kết quả tuân thủ.

Số liệu trên thuộc mẫu nhỏ và các phạm vi đã nêu, không tự đại diện tỷ lệ của toàn doanh nghiệp.

## 10. Điều tra nguyên nhân theo chuỗi, không theo nhãn

Một cách điều tra:

1. Giữ nguyên bằng chứng gốc và xác định trường hợp.
2. So dữ liệu đã gửi, đã biến đổi, đã dùng và đã lưu.
3. Kiểm tra kết quả đầu vào theo đúng phiên bản.
4. Đối chiếu quy tắc nghiệp vụ và quy tắc đang áp dụng.
5. Lần theo thời điểm đánh giá và tạo phân công.
6. So cấp cần nhận, cấp thực nhận và người quyết định.
7. Ghi nguyên nhân đã xác minh và giả thuyết còn mở riêng nhau.

| Dấu hiệu | Kết luận có thể đưa ra | Điều chưa tự kết luận |
|---|---|---|
| K02 bị làm tròn để qua kiểm tra | Có biến đổi và kiểm soát không phù hợp | Mọi hệ thống đều có cùng lỗi |
| CFG-01 dùng > thay >= | Cách hiện thực không khớp tại ngưỡng | Đó là nguyên nhân duy nhất của mọi sai cấp |
| K04 chọn cấp trước khi đủ | Cơ chế không giữ thứ tự trong ca này | Chỉ sửa giao diện là đủ |
| K05 đầu ra đúng nhưng người làm sai | Có khoảng trống giữa phân công và thực hiện | Người đó cố tình vi phạm hoặc có chính sách ủy quyền |
| K06 thiếu snapshot | Chưa đủ bằng chứng để đánh giá lịch sử | Lần đầu chắc chắn sai |

Phỏng vấn giúp giải thích cách làm và tìm nguồn, nhưng cần đối chiếu với dữ liệu khi kết luận hành vi. Không dùng một mô tả chung để ghi đè một sự kiện có bằng chứng khác.

## 11. Chuyển chênh lệch thành yêu cầu

### 11.1. Yêu cầu dữ liệu

- Giữ được giá trị đầu vào và kết quả kiểm tra, không thay giá trị để hợp lệ hóa.
- Nêu rõ đơn vị, kiểu và ý nghĩa trường.
- Gắn kết quả với mã phiếu, phiên bản và thời điểm.
- Phân biệt chưa kiểm tra, thiếu và đủ chứng từ.
- Giữ căn cứ tại lần phân công đầu và lịch sử sửa.
- Ghi người thực tế, vai trò tại sự kiện và mốc bắt đầu phù hợp.

Mức lưu trữ, quyền truy xuất và công nghệ cần được đặc tả theo nhu cầu và xác nhận tổ chức. Không tự đặt thời hạn lưu nhật ký.

### 11.2. Yêu cầu quy tắc

- Điều kiện số tiền phải nguyên dương được áp dụng trước.
- Chỉ xác định cấp sau khi đủ chứng từ.
- Hai nhánh ngưỡng không chồng lấn và không bỏ sót đúng 20 triệu.
- Dữ liệu chưa rõ không đi vào một nhánh mặc định không có căn cứ.
- Có nguồn và phiên bản quy tắc để giải thích kết quả.

Một bảng quyết định hoặc DMN có thể hỗ trợ quản lý phần quy tắc. Cần xác định cách gọi và cách dùng đầu ra; chỉ thêm một sơ đồ quyết định chưa bảo đảm cơ chế vận hành đúng.

### 11.3. Yêu cầu cơ chế

- Điểm kích hoạt chỉ nhận dữ liệu đủ điều kiện phù hợp.
- Kết quả cấp được chuyển đúng thành nơi nhận.
- Người thực hiện quyết định được kiểm tra theo vai trò/thẩm quyền đã xác nhận.
- Sửa phân công có lịch sử.
- Trường hợp chưa rõ được chuyển làm rõ, không tự coi là đủ.
- Ghi nhận cho phép phân biệt kết quả lựa chọn cấp và quyết định về phiếu.

Không tự thêm ủy quyền, tự duyệt hoặc chuyển cấp theo thời gian vào những yêu cầu này nếu chưa có chính sách.

## 12. Tiêu chí khép chênh lệch

| Chênh lệch | Cách kiểm chứng đề xuất |
|---|---|
| G-D01 | Nhập 0, số âm và thập phân: bị kết luận không hợp lệ trước chọn cấp, không làm tròn; đầu vào gốc còn truy được |
| G-R01 | Phiếu đủ điều kiện 19.999.999 đồng đến trưởng bộ phận; đúng 20.000.000 đồng đến giám đốc |
| G-M01 | Phiếu 20 triệu thiếu chứng từ chưa có cấp; sau bổ sung và kiểm tra lại mới đánh giá |
| G-M02 | Đầu ra giám đốc không cho người sai vai trò thực hiện quyết định ngoài cơ chế được phép |
| G-D02 | Có nguồn tái hiện phân công đầu hoặc giữ kết luận chưa đủ bằng chứng với phạm vi rõ |

Đối với G-D02, nếu không thể tái hiện lịch sử đã mất từ nguồn phù hợp, không tạo một snapshot suy đoán để coi như có bằng chứng. Có thể cải thiện ghi nhận từ thời điểm mới, đồng thời báo giới hạn cho dữ liệu quá khứ.

Sau sửa, kiểm tra các lớp liên quan. Một thay đổi quy tắc không được làm mất kiểm tra chứng từ. Một thay đổi dữ liệu không được ghi đè lần phân công đầu. Một cơ chế chặn người sai vai trò không thay thế yêu cầu định tuyến đúng.

## 13. Thực hành

Phần này chỉ chứa đề bài. Hãy hoàn thành trước khi xem phần tự đối chiếu.

### Bài 1. Phân loại và viết chênh lệch

Với K02–K06:

1. Ghi lớp dữ liệu, quy tắc hoặc cơ chế liên quan; một ca có thể có nhiều lớp.
2. Nêu phần khác biệt đã có bằng chứng.
3. Nêu điều còn chưa biết.
4. Đề xuất một việc xác minh và một tiêu chí khép.
5. Chỉ ra ca nào chưa đủ để kết luận sai cấp.

### Bài 2. Hoàn thiện bảng đánh giá tuần tự

Dùng các đầu vào:

| Mã | Số tiền, đồng | Chứng từ |
|---|---:|---|
| T01 | 0 | Đủ |
| T02 | 19.500.000,5 | Đủ |
| T03 | 19.999.999 | Đủ |
| T04 | 20.000.000 | Đủ |
| T05 | 20.000.000 | Thiếu |
| T06 | 25.000.000 | Chưa có kết quả xác nhận |

Với mỗi ca, nêu bước được thực hiện trước, kết quả đầu vào, có được chọn cấp không và cấp nếu có. Không làm tròn và không coi “chưa có kết quả” là đủ.

### Bài 3. Tính và đọc chỉ số

Dùng K01–K07:

1. Tính tỷ lệ sai cấp lần đầu trong nhóm xác định đủ điều kiện.
2. Tính chờ trung bình trên nhóm có đủ hai mốc.
3. Báo riêng K02, K06 và K07.
4. Nêu vì sao K04 và K05 vẫn có chênh lệch dù không nằm trong tử số sai cấp.
5. Giải thích vì sao K05 có thể có số đo thời gian nhưng chưa phải hành vi hợp lệ.

### Bài 4. Đánh giá đề xuất sửa

Đánh giá các đề xuất:

- A: Cho phép thập phân bằng cách làm tròn vì số tiền sau đó vẫn dưới ngưỡng.
- B: Sửa > thành >= và coi mọi vấn đề đã xong.
- C: Giấu trường cấp của K04 nhưng vẫn tính và lưu cấp trước chứng từ.
- D: Giữ dữ liệu ở lần phân công đầu để đối chiếu.
- E: Dùng bản hiện tại của K06 để kết luận quá khứ sai.
- F: Kiểm tra cả cấp phân công và người thực tế quyết định.

## 14. Tự đối chiếu

### Đối chiếu Bài 1

K02 liên quan dữ liệu bị thay đổi và kiểm tra hợp lệ không đúng. Đã có bằng chứng làm tròn để qua; cần xác minh nơi biến đổi và phạm vi ảnh hưởng. Tiêu chí khép là đầu vào không nguyên dương bị chặn, không hợp lệ hóa bằng làm tròn.

K03 có chênh lệch quy tắc được hiện thực: CFG-01 bỏ giá trị bằng ngưỡng khỏi nhánh giám đốc. Cần kiểm tra phạm vi cấu hình và cách triển khai. Tiêu chí khép dùng ngay dưới và đúng 20 triệu trên phiếu đủ điều kiện.

K04 có chênh lệch cơ chế thứ tự: chọn cấp trước chứng từ đầy đủ. Chưa tạo phân công sớm không làm hành vi chọn sớm thành đúng. Cần xác minh điểm kích hoạt; tiêu chí khép là không có lựa chọn cấp trước đủ điều kiện.

K05 có chênh lệch giữa cấp được phân công và người thực hiện quyết định. Cần kiểm tra cơ chế thực hiện và quyền tại sự kiện. Không tự giả định có ủy quyền để bỏ sai lệch.

K06 thiếu dữ liệu lịch sử, chưa đủ kết luận sai cấp. Việc tiếp theo là tìm snapshot hoặc nguồn liên quan. Không dùng số tiền hiện tại thay dữ liệu phân công đầu.

### Đối chiếu Bài 2

| Ca | Kết quả kiểm tra/điều kiện | Chọn cấp? | Việc tiếp theo |
|---|---|---|---|
| T01 | Số tiền không hợp lệ | Không | Phản hồi sửa theo giả định |
| T02 | Có phần thập phân, không hợp lệ | Không | Phản hồi, không làm tròn |
| T03 | Số nguyên dương, đủ chứng từ | Có | Trưởng bộ phận |
| T04 | Số nguyên dương, đủ chứng từ | Có | Giám đốc |
| T05 | Số tiền hợp lệ, chứng từ thiếu | Không | Bổ sung trước |
| T06 | Số tiền hợp lệ, chưa xác nhận chứng từ | Chưa | Làm rõ kết quả chứng từ |

Các ca đều bắt đầu từ kiểm tra số tiền. T05 không có cấp “dự kiến giám đốc” được tạo trước. T06 chưa được coi là đủ chỉ vì chưa có một kết quả ghi thiếu.

### Đối chiếu Bài 3

Nhóm đủ điều kiện đã phân công có bằng chứng gồm K01, K03, K04, K05, K07. K03 sai lần đầu nên **1/5 = 20%**.

K01, K03, K04, K05 có đủ hai mốc, chờ 10, 20, 18, 20 phút; trung bình **17 phút** trên bốn ca này.

K02 là lỗi đầu vào không hợp lệ bị đưa vào phân công. K06 chưa đủ bằng chứng lịch sử. K07 đang chờ 30 phút tại chốt, chưa có khoảng chờ kết thúc. Ba loại này không được trộn thành các ca chờ bằng 0 hoặc mặc nhiên đúng cấp.

K04 được phân công đúng sau khi đủ điều kiện, nhưng đã chọn cấp sớm. K05 được phân công giám đốc đúng, nhưng người thực tế quyết định là trưởng bộ phận. Vì chỉ số sai cấp trong bài xét lần phân công đầu, nó không tự phát hiện hai loại chênh lệch này.

K05 có thời điểm bắt đầu thực tế nên tính được khoảng chờ. Số đo thời gian mô tả điều đã xảy ra, không xác nhận thẩm quyền của người thực hiện.

### Đối chiếu Bài 4

A trái quy tắc số nguyên dương; ở dưới ngưỡng không làm thập phân thành hợp lệ.

B chỉ xử lý được chênh lệch ngưỡng tương ứng. Vẫn còn dữ liệu, thứ tự và thẩm quyền.

C chỉ thay cách hiển thị, chưa khép việc chọn sớm nếu ý nghĩa nghiệp vụ vẫn là đã chọn cấp.

D phù hợp với đối chiếu lịch sử và sai cấp lần đầu.

E vượt bằng chứng và có thể kết luận sai về quá khứ.

F cần thiết để phân biệt kết quả định tuyến với hành vi quyết định thực tế.

## 15. Duy trì sự nhất quán giữa các lớp

Sau thay đổi, từ điển dữ liệu, bảng quy tắc, luồng BPMN, cơ chế thực hiện và báo cáo cần dùng cùng ý nghĩa. Một ngưỡng đúng trong tài liệu nhưng khác cấu hình vẫn tạo sai lệch. Một dữ liệu đúng nhưng dùng trước điều kiện cho phép vẫn tạo sai lệch. Một phân công đúng nhưng người quyết định sai vẫn chưa đạt.

Hồ sơ BA nên giữ liên kết từ chênh lệch đến bằng chứng, lớp bị ảnh hưởng, nguyên nhân đã xác minh, yêu cầu và tiêu chí khép. Phần chưa biết phải được nhìn thấy để tiếp tục xác minh, thay vì được điền bằng giả định thuận tiện. Nhờ đó, việc xử lý đi vào đúng điểm của chuỗi quyết định và có thể đánh giá lại sau khi thay đổi.
