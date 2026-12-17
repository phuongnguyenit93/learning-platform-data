# Xác định thời hạn trả tiền và việc hết hạn của đơn chờ thanh toán

> **Trọng tâm bài học:** Xác định hạn trả tiền điều khiển quyết định mua, quyền giữ hàng và ưu đãi nào, rồi kiểm chứng tác động khi tiền hoặc tác vụ hết hạn đến muộn. **Nguyên tắc cốt lõi:** Hết hiệu lực đề nghị không xóa khoản thu thật; mỗi quyết định nhận, dừng, nhả quyền và hoàn tiền phải có phạm vi cùng bằng chứng riêng.

## Mục tiêu học tập

- Phân biệt hạn đề nghị, hạn trả, hạn phiên thanh toán, hạn giữ hàng và hạn giữ ưu đãi bằng đối tượng và tác động của từng hạn.
- Đặc tả cửa hoàn thành nghĩa vụ, nguồn thời gian, quy tắc đúng mốc hạn và bằng chứng chấp nhận của một lần mua.
- Phân xử cạnh tranh giữa nhận đơn, hết hạn và gia hạn mà không bán vượt tồn hoặc nhả quyền đã chuyển sang đơn.
- Tính số đã thu, nghĩa vụ hoàn và thu ròng khi thu thiếu, tiền đến muộn hoặc khách chỉ trả một phần đơn.
- Viết tiêu chí nghiệm thu cho thông báo lặp, tác vụ cũ và kết quả chưa rõ, đồng thời giữ thông điệp khách hàng đúng sự thật.

## 1. Hết một bộ đếm chưa có nghĩa một đơn hàng đã kết thúc

Khách mở màn hình thanh toán, thấy còn hai phút và thực hiện chuyển tiền. Màn hình báo lỗi, phiên trả tiền đóng lại, nhưng nhà bán chưa biết tiền có được thu hay không. Trong lúc đó, tác vụ hết hạn muốn trả hàng về số tồn có thể bán. Nếu chỉ dựa vào chữ “hết hạn”, hệ thống có thể vừa bán chiếc cuối cho người khác vừa thông báo xác nhận đơn cho khách cũ khi kết quả tiền đến muộn.

Bài toán cần đặc tả không phải chỉ là “đơn chờ thanh toán được tồn tại bao lâu”. Cần xác định **hạn nào điều khiển quyền nào, ai xác nhận hạn, quyết định nào được phép chốt và nghĩa vụ nào còn tồn tại sau quyết định đó**.

Trong bài này, thời hạn được xem dưới góc độ phân tích nghiệp vụ thương mại điện tử. Các con số và chính sách tình huống là giả định để người học kiểm chứng, không phải thời hạn mặc định của thẻ, chuyển khoản, ví hay nhà cung cấp thanh toán. Mỗi triển khai phải chốt chính sách với bên bán và xác minh hợp đồng thực tế của nguồn tiền, nguồn tồn, ưu đãi.

Một bản đặc tả dùng được phải trả lời tối thiểu những câu hỏi sau:

- Khách được thông báo cần hoàn thành hành vi nào trước hạn: mở phiên, chấp thuận trả, tạo quyền thu hay thu thành công?
- “Đơn chờ thanh toán” là yêu cầu mua chưa được chấp nhận hay là đơn đã có cam kết bán nhưng còn nợ tiền?
- Đến hạn, dừng quyền trả theo đề nghị cũ, chấm dứt giữ hàng, hủy cam kết và hoàn tiền có phải cùng một quyết định không?
- Nếu đã nhận một phần tiền hoặc đã gửi lệnh thu nhưng chưa rõ kết quả, phần nghĩa vụ còn lại được xử lý ra sao?
- Một kết quả tiền hợp lệ đến muộn có làm sống lại đơn hay phải được xử lý trên hồ sơ đã hết hạn?
- Khi khách gửi lại, làm sao không tạo thêm đơn, thu thêm tiền, kéo dài hạn hoặc giải phóng hàng lần hai?

Không nên trả lời mọi câu hỏi bằng một trường `expires_at` và một nhãn `EXPIRED`. Đó có thể là thông tin hiển thị tốt, nhưng chưa đủ để điều khiển các quyền và tác động khác nhau.

## 2. Phân biệt các thời hạn thường bị gộp làm một

### 2.1. Danh mục thời hạn theo đối tượng

| Loại hạn | Đối tượng chịu hạn | Hết hạn có thể nói lên điều gì? | Không tự chứng minh điều gì? |
|---|---|---|---|
| Hạn hiệu lực báo giá | Bản giá của lần xác nhận mua | Không còn được nhận cam kết mới theo đề nghị cũ | Tiền đã thu phải bị xóa hoặc đơn đã chấp nhận phải tính lại giá |
| Hạn hoàn thành nghĩa vụ trả | Phần phải trả trước một cửa nghiệp vụ | Nhà bán được xem xét dừng hoặc hủy theo chính sách đã công bố | Mọi lần thử trả đều thất bại |
| Hạn phiên hoặc đường dẫn thanh toán | Phiên thao tác ở nguồn thanh toán | Phiên đó không còn cho thực hiện thêm hành vi đã quy định | Không có giao dịch tiền đang xử lý hoặc đã thu trước đó |
| Hạn quyền thu chưa sử dụng | Quyền cho phép thu theo điều kiện của phương thức | Không còn quyền sử dụng phần hạn mức đó nếu nguồn xác nhận hết hiệu lực | Một khoản đã thu trước đó biến thành chưa thu |
| Hạn giữ hàng tạm | Quyền bảo vệ số lượng ở nguồn hàng | Phần quyền tạm có thể được kết thúc theo luật giữ hàng | Được phép nhả quyền đã chuyển thành cam kết của đơn |
| Hạn giữ ưu đãi | Quyền sử dụng lượt, ngân sách hoặc suất khuyến mãi | Phải kiểm tra quyền còn đủ để chấp nhận đề nghị | Giá của đơn đã chấp nhận được tự động đổi |
| Hạn cung cấp hoặc đối chiếu bằng chứng | Hồ sơ cần xác minh thêm | Cần chuyển cấp hoặc xử lý theo phương án đã định | Có thể tự đặt kết quả chưa rõ thành thất bại |
| Hạn xử lý hoàn sau khi dừng | Nghĩa vụ hoàn tiền | Phải theo dõi tiến độ và xử lý quá hạn | Khách đã nhận tiền chỉ vì đã tạo yêu cầu hoàn |

Hai hạn có thể được thiết lập bằng nhau để đơn giản hóa trải nghiệm, nhưng vẫn thuộc hai đối tượng khác nhau. Khi một trong hai thay đổi, bản đặc tả phải nói rõ hạn còn lại có đổi theo không.

### 2.2. Thời hạn trả tiền khác thời gian hiển thị bộ đếm

Giả sử nguồn có thẩm quyền quy định hạn trả là 10:15. Trình duyệt hiển thị còn 15 phút từ lúc nhận phản hồi lúc 10:00. Khách đổi giờ máy hoặc mở lại tab lúc 10:05 không được tạo thêm 15 phút. Trang cần nhận lại hạn tuyệt đối có hiệu lực của cùng lần mua, thay vì tự tính hạn mới từ lúc tải trang.

Khi bộ đếm về 0, giao diện có thể ngừng cho bấm “trả ngay” và chuyển sang thông báo đang kiểm tra. Nó không được tự khẳng định “đơn đã hủy và tiền chưa thu” nếu quyết định tại nguồn chưa có kết quả.

Ngược lại, tác vụ nền chạy chậm không có nghĩa hạn nghiệp vụ tự được kéo dài. Một yêu cầu mới đến lúc 10:16 có thể bị từ chối theo chính sách dù tác vụ dọn chỉ chạy lúc 10:18. **Hiệu lực hạn và thời điểm hoàn tất dọn tài nguyên là hai mốc riêng**.

### 2.3. Hạn trả không phải hạn giao hoặc hạn thanh toán của mọi phương thức

Đối với COD, nếu nhà bán đã nhận đơn với thỏa thuận thu khi giao, chưa có tiền trước khi xuất không phải lỗi quá hạn trả trước. Có thể tồn tại hạn xác nhận liên hệ hoặc hạn chuẩn bị, nhưng không được gắn ngầm bộ đếm trả trước để hủy một đơn COD hợp lệ.

Với trả sau đã được chấp nhận, ngày đến hạn của khoản nợ cần luồng thu nợ riêng theo thỏa thuận. Nhãn “đơn chờ thanh toán” không đủ để áp dụng máy móc chính sách của giỏ trả ngay. Phạm vi bài này tập trung vào cửa trả tiền liên quan đến tiếp nhận, chấp nhận và thực hiện đơn; không suy rộng thành quy tắc tín dụng hay kế toán cho mọi mô hình trả sau.

## 3. Chốt ý nghĩa của “đơn chờ thanh toán” trước khi chốt thời lượng

### 3.1. Hai mô hình cần tách rõ

**Mô hình A: yêu cầu mua tạm chờ đủ điều kiện để được chấp nhận.**

Nhà bán đã cấp mã theo dõi nhưng chưa hứa thực hiện toàn bộ đơn. Có thể giữ hàng và giữ ưu đãi tạm trong thời gian khách trả. Đến hạn, nếu chưa đạt cửa trả, yêu cầu mua có thể bị kết thúc mà không hình thành cam kết bán. Vẫn phải giữ lịch sử, đối chiếu tiền và thực hiện nghĩa vụ hoàn nếu có khoản thu.

**Mô hình B: đơn đã được chấp nhận, được phép trả sau trong một khoảng.**

Cam kết bán đã hình thành cùng điều kiện trả trước một mốc. Không trả đúng hạn có thể là căn cứ hủy theo chính sách, nhưng hủy là một quyết định trên đơn đã chấp nhận. Phải xét phần đã thực hiện, phần còn được hủy, tiền đã thu, quyền ưu đãi và các điều kiện cần sự đồng ý của khách.

| Câu hỏi | Mô hình A | Mô hình B |
|---|---|---|
| Mã theo dõi có chứng minh đã được nhận bán? | Không | Chỉ khi có quyết định chấp nhận liên kết |
| Giá được bảo đảm tới đâu? | Trong hiệu lực đề nghị và các quyền đã nêu | Theo cam kết của phiên bản đơn được chấp nhận |
| Quyền hàng thường mang tính chất gì? | Tạm thời để hoàn thành cửa mua | Quyền phục vụ nghĩa vụ đã nhận, có thể có điều kiện |
| Quyết định khi không trả đúng hạn | Dừng yêu cầu chưa được chấp nhận | Xem xét hủy phần cam kết được phép hủy |
| Nếu đã thu tiền nhưng phải dừng | Ghi nghĩa vụ hoàn theo nguồn thu | Đối chiếu nghĩa vụ sau hủy và chính sách áp dụng |

Một nhà bán có thể dùng cả hai mô hình theo phương thức, mặt hàng hoặc kênh. Bản đặc tả cần điều kiện chọn mô hình ở từng lần mua, không để mỗi màn hình hiểu khác nhau.

### 3.2. Đừng để nhãn hết hạn bao trùm mọi kết quả

Một hồ sơ sau hạn có thể đồng thời là:

- Yêu cầu mua đã dừng, không có nghĩa vụ giao.
- Quyền giữ áo đã nhả, quyền giữ bình chưa rõ kết quả nhả.
- Một khoản thu đã thành công, đang phải hoàn.
- Lệnh hoàn đang xử lý, chưa được báo khách đã nhận lại tiền.

Gọi toàn bộ là “đã xử lý xong” sẽ che mất nghĩa vụ còn lại. Nên giữ kết quả quyết định mua riêng với tiến độ hàng, ưu đãi và tiền. Có thể hiển thị ngắn “Yêu cầu mua đã hết hiệu lực; khoản tiền đang được hoàn”, kèm tham chiếu và thông tin hỗ trợ phù hợp.

### 3.3. Hết hạn một phần không được suy thành hết hạn toàn bộ

Nếu chính sách cho phép trả và thực hiện theo phần đơn, hạn có thể gắn một nhóm hoặc một phần nghĩa vụ. Phải chỉ ra phần nào được bảo vệ, phần nào còn chờ và liệu ưu đãi trọn đơn còn đủ điều kiện hay không.

Nếu chính sách không cho nhận từng phần, một nguồn hàng hoặc một khoản trả thiếu có thể làm toàn yêu cầu không đạt cửa chấp nhận. Điều đó vẫn không có nghĩa được nhả quyền không thuộc lần mua này hoặc hoàn vượt số thật đã thu.

## 4. Thiết kế hợp đồng thời hạn có thể kiểm chứng

### 4.1. Từ quy tắc ngắn sang dữ kiện đầy đủ

Câu “khách có 15 phút trả tiền” cần được mở rộng thành hợp đồng có các thành phần sau:

| Nhóm dữ kiện | Cần xác định | Câu hỏi kiểm chứng |
|---|---|---|
| Đối tượng | Lần xác nhận mua, phiên bản đề nghị, phần phải trả | Hạn này áp dụng cho đúng lần mua nào? |
| Cửa hoàn thành | Sự kiện có bằng chứng được coi là đạt | Mở phiên hay thu thành công mới đủ? |
| Mốc bắt đầu | Sự kiện và thời điểm nguồn có thẩm quyền | Tạo giỏ, xác nhận mua hay cấp quyền giữ? |
| Hạn tuyệt đối | Mốc có múi giờ và độ chính xác thống nhất | 10:15 được so theo nguồn nào? |
| Quy tắc biên | Trước hạn hay bao gồm đúng mốc hạn | Sự kiện đúng 10:15:00 thuộc nhánh nào? |
| Số tiền và tiền tệ | Tổng, đã thu, còn thiếu, phần được gán | Thu đủ ở nguồn khác có được tính không? |
| Quyền liên quan | Mã giữ hàng, quyền mã, các hạn tương ứng | Các quyền còn hiệu lực khi chấp nhận không? |
| Phiên chính sách | Quy tắc khách đã được thông báo | Chính sách đổi hôm nay có áp cho yêu cầu cũ không? |
| Quyết định hiệu lực | Người hoặc nguồn chốt cùng căn cứ | Ai có quyền dừng, gia hạn hay nhận đơn? |
| Luồng sau hạn | Dừng, đối chiếu, nhả, hủy, hoàn, chuyển cấp | Mỗi tác động cần bằng chứng nào? |
| Thông điệp | Đã công bố và phải gửi khi đổi kết quả | Khách đã được hứa gì và cần biết gì mới? |

Thời lượng chỉ là một đầu vào của hợp đồng. Khi không có quy tắc tại biên và nguồn đồng hồ, hai đội có thể cùng thực hiện đúng câu “15 phút” nhưng cho kết quả ngược nhau.

### 4.2. Mẫu quy tắc nghiệp vụ

Giả định một kênh bán áp dụng mô hình A:

> Một lần xác nhận mua hợp lệ được giữ đề nghị và quyền nguồn tới hạn đã cấp. Cửa trả yêu cầu có tổng khoản thu thành công được xác minh, gán đúng lần mua, đủ tổng phải trả. Quyết định chấp nhận phải được chốt trước hạn của đề nghị và khi quyền hàng, quyền ưu đãi còn hợp lệ. Từ đúng hạn trở đi, không nhận cam kết mới theo quyền cũ. Tiền thành công đến sau hoặc được phát hiện sau khi đã dừng được đối chiếu và xử lý riêng, không tự khôi phục yêu cầu mua.

Quy tắc này chọn **thời điểm chốt chấp nhận**, không chọn thời điểm khách bấm hay thời điểm tiền phát sinh ở bên ngoài làm bảo đảm hồi tố. Một nhà bán chọn cách công nhận bằng chứng tiền phát sinh trước hạn dù truyền tới sau phải thiết kế thêm thời gian bảo vệ nguồn, cơ chế đối chiếu và quyền xử lý khi nguồn không còn. Không được vừa chọn bảo đảm hồi tố vừa bán lại vô điều kiện toàn bộ nguồn tại hạn cũ.

### 4.3. Không sử dụng khoảng chờ như một giả định ngầm

Nếu có “khoảng đệm đối chiếu”, cần phân biệt:

- Khách có được mở hành vi trả mới trong khoảng đó không?
- Nguồn hàng và ưu đãi còn được bảo vệ tới đâu?
- Chỉ bằng chứng đã phát sinh trước hạn nào mới đủ điều kiện?
- Ai được kết thúc khoảng chờ nếu nguồn tiền không phản hồi?

Khoảng đệm không có nghĩa là chắc chắn không còn khoản thu muộn sau khi nó kết thúc. Hợp đồng vẫn cần một luồng xử lý tiền xuất hiện sau quyết định cuối, thay vì coi đó là điều không thể xảy ra.

## 5. Luồng quyết định tại hạn và xử lý cạnh tranh

### 5.1. Luồng tham chiếu

```mermaid
flowchart TD
    A["Tới cửa đánh giá hoặc nhận bằng chứng tiền"] --> B["Nhận diện lần mua, phiên đề nghị và quyết định hiệu lực"]
    B --> C{"Đã có quyết định cuối?"}
    C -->|Có| D["Giữ quyết định; bổ sung sự thật mới mà không chốt mua lần hai"]
    C -->|Chưa| E["Đọc hạn có thẩm quyền, tiền và quyền hàng, ưu đãi"]
    E --> F{"Còn trong hạn theo quy tắc biên?"}
    F -->|Không| G["Chốt dừng đúng mô hình và phạm vi"]
    F -->|Có| H{"Đủ cửa tiền và các quyền bắt buộc?"}
    H -->|Có| I["Chốt chấp nhận; chuyển quyền tạm sang đơn đúng một lần"]
    H -->|Chưa đủ hoặc chưa rõ| J["Chờ hoặc đối chiếu có phạm vi, hạn kiểm tra và người phụ trách"]
    J -->|Có bằng chứng mới hoặc tới cửa kế tiếp| B
    G --> K["Theo dõi nhả đúng quyền chưa chuyển và xử lý tiền thật"]
    D --> L["Đối chiếu tác vụ cũ, thu muộn, nghĩa vụ hoàn và kết quả thực hiện"]
    I --> L
    K --> L
```

Sơ đồ áp dụng cửa **chốt nhận trước hạn** của quy tắc mẫu ở mục 4.2; điều kiện khác cần một hợp đồng tương ứng. Nhánh đối chiếu không tự gia hạn quyền hàng hoặc mã, không cho trả thêm vô kiểm soát, và không ngăn quyết định dừng khi đã tới hạn theo hợp đồng.

Luồng mô tả điều kiện nghiệp vụ, không áp đặt một công nghệ khóa hay hàng đợi. Yêu cầu đối với triển khai là cùng một phạm vi không thể có hai quyết định hiệu lực trái nhau.

### 5.2. Trạng thái tối thiểu của quyết định mua

| Trạng thái | Ý nghĩa | Thao tác tiếp có thể hợp lệ |
|---|---|---|
| Chờ hoàn thành cửa trả | Chưa đủ điều kiện tiền hoặc chưa có bằng chứng | Tiếp tục đúng lần mua, tra cứu, yêu cầu dừng nếu chính sách cho phép |
| Đang đối chiếu kết quả | Chưa biết chắc tác động đã xảy ra | Tra nguồn, tiếp nhận bằng chứng, kiểm soát quyền chưa được quyết định |
| Được chấp nhận | Đã có cam kết hiệu lực | Thực hiện đơn, xử lý hủy/trả theo luồng riêng |
| Đã dừng trước chấp nhận | Không được tạo cam kết theo yêu cầu này nữa | Hoàn tác quyền còn thuộc yêu cầu, xử lý tiền đến muộn, mua mới có xác nhận |
| Đã hủy phần cam kết | Quyết định hợp lệ trên đơn đã chấp nhận | Hoàn tất nghĩa vụ hàng/tiền liên quan và giữ lịch sử |

“Đang đối chiếu” phải có lý do, phạm vi, thời điểm cần kiểm tra lại và người phụ trách. Nó không phải cách giữ hàng vô hạn mà không thông báo cho khách. Hết thời gian xử lý nội bộ thì chuyển cấp hoặc thực hiện phương án đã công bố; không được bịa ra trạng thái thành công hay thất bại để đóng hồ sơ.

### 5.3. Cạnh tranh nhận đơn với hết hạn

Giả sử hai thao tác cùng muốn xử lý lần mua PI-8:

- D1 muốn chấp nhận dựa trên khoản thu vừa xác minh.
- D2 muốn kết thúc vì đã tới hạn.

Chỉ một quyết định hiệu lực được chốt theo cùng hợp đồng và cùng phiên nguồn. Nếu D1 chốt hợp lệ trước, D2 sau đó phải nhìn thấy quyền đã chuyển sang đơn, không nhả theo bản giữ cũ. Nếu D2 chốt trước theo chính sách, D1 không được lấy việc tiền thành công làm lý do lật ngược quyết định và giành lại sản phẩm đã cấp người khác.

Không nên nghiệm thu bằng việc hai tác vụ đều báo “thành công”. Phải kiểm tra kết quả cuối và lịch sử từng tác động: số lần chấp nhận, quyền hàng đang hiệu lực, lượt ưu đãi đã dùng, số thật đã thu và số cần hoàn.

### 5.4. Quyết định cuối không cấm tiếp nhận sự thật mới

Sau khi dừng, một khoản thu mới được xác minh vẫn phải ghi nhận. Cấm hồi sinh đơn khác với cấm ghi nhận tiền. Đưa khoản tiền vào nghĩa vụ hoàn hoặc đối chiếu theo chính sách phù hợp, có liên kết về lần mua đã dừng.

Tương tự, một sự kiện cũ báo phiên thanh toán đóng không được làm lùi đơn đã chấp nhận. Lịch sử của phiên vẫn có thể được bổ sung nhưng không thay thế quyết định nhận đơn đã có bằng chứng.

## 6. Tác động của hết hạn lên hàng, ưu đãi và tiền

### 6.1. Nhả đúng quyền, không tăng tồn bằng số lượng đặt

Hết hạn không phải chứng từ nhập hàng. Nếu một dòng đặt hai áo nhưng chỉ còn quyền tạm giữ một áo, không được cộng hai vào khả dụng. Cần truy về đoạn quyền, nguồn, số lượng còn hiệu lực và các tác động đã có.

Một bất biến đơn giản cho từng đoạn quyền là:

```text
Số đã cấp của đoạn quyền
  = số còn giữ hợp lệ
  + số đã giải phóng
  + số đã dùng hoặc chuyển sang quyền khác theo mô hình không chồng lấn
```

Nếu quyền tạm được chuyển nguyên nghĩa sang quyền theo đơn, phải nhận diện việc chuyển để không trừ nguồn lần hai và không nhả cả hai mã. Nếu triển khai dùng phân bổ cha/con, tổng con chỉ thể hiện chi tiết của cùng quyền, không phải thêm lượng được giải phóng.

### 6.2. Quyền ưu đãi có vòng đời riêng

Có thể tồn tại giữ lượt mã, giữ ngân sách và ghi nhận lượt đã sử dụng. Dừng trước chấp nhận thường cần kết thúc phần giữ chưa dùng. Hủy sau chấp nhận có thể trả hoặc không trả lượt tùy chính sách đã công bố; không được dùng thao tác “hết hạn” để bỏ qua quy tắc đó.

Nếu khách mua mới sau khi lần cũ hết hạn, họ phải được báo giá và kiểm điều kiện lại. Không lấy bản giảm giá của yêu cầu cũ làm bảo đảm vĩnh viễn, cũng không tự đổi giá của đơn đã chấp nhận trước đó.

### 6.3. Đóng phiên trả không thay cho đối chiếu tiền

Khi đã gửi lệnh thu, một phản hồi hết thời gian chờ của kênh tích hợp không chứng minh tiền chưa thu. Mở lần thử mới chỉ để “chắc ăn” có thể tạo khoản thu thật thứ hai. Phải giữ danh tính lệnh, nguồn giao dịch và kết quả chưa rõ để đối chiếu trước khi cho phép tác động mới theo chính sách.

| Bằng chứng tiền khi chốt dừng | Xử lý cần đặc tả | Điều không được làm |
|---|---|---|
| Chưa phát sinh quyền thu hay khoản thu | Dừng phần thao tác chưa thực hiện, đóng khả năng dùng đề nghị cũ | Báo có hoàn tiền dù chưa có tiền |
| Có quyền thu, chưa thu | Yêu cầu giải tỏa hoặc ngừng dùng phần quyền theo khả năng của phương thức | Ghi một khoản hoàn bằng giá trị quyền thu |
| Có khoản thu thành công | Ghi nghĩa vụ hoàn hoặc phương án xử lý được phép, bám khoản thu gốc | Xóa khoản thu để làm số đã trả về 0 |
| Lệnh thu đang xử lý hoặc chưa rõ | Đối chiếu và ngăn khởi tạo nghĩa vụ hoặc lần thử trùng | Tự đánh dấu thất bại và cho thu lại không kiểm soát |
| Nhiều khoản thu cùng gán lần mua | Đối chiếu tổng, nguồn và tiền thừa; xử lý từng giao dịch thật | Gộp hai khoản thật thành một thông báo trùng |
| Có hoàn đang chờ | Duy trì hạn mức và tiến độ hoàn | Tạo thêm hoàn độc lập cho cùng số tiền chưa rõ kết quả |

Thông điệp “đơn đã hết hạn” chỉ mô tả phần mua. Khi có tiền đang đối chiếu hoặc đang hoàn, phải truyền đạt thêm tình trạng đó, không mặc nhiên khẳng định tiền đã về tài khoản khách.

## 7. Trả một phần, nhiều lần thử và thay đổi thời hạn

### 7.1. Hạn gắn nghĩa vụ còn thiếu, không gắn riêng mỗi lần thử

Một lần mua phải trả 750.000 đồng, đã có khoản thu hợp lệ 200.000 đồng. Nếu chính sách yêu cầu đủ tiền trước hạn để chấp nhận, phần còn thiếu là 550.000 đồng. Mở lần thử mới cho phần thiếu không tự cấp lại toàn bộ thời gian trả.

Nếu đến hạn chỉ có 200.000 đồng và không cho nhận từng phần, yêu cầu mua dừng; nghĩa vụ hoàn phát sinh từ 200.000 đã thu, không phải từ 750.000 chưa thu đủ. Nếu sau đó khoản 550.000 cũng được xác minh là thật đã thu, tổng tiền cần xử lý mới tăng tương ứng. Cùng một thông báo nhận lại của khoản 200.000 không làm tăng tổng.

Tiền khách tự chuyển ngoài luồng nhưng chưa gán được về lần mua không được tự cộng vào số đã hoàn thành cửa trả. Cần một hồ sơ đối chiếu và bằng chứng gán hợp lệ; đồng thời không được bỏ quên nghĩa vụ với khoản tiền thật đã nhận.

### 7.2. Gia hạn cần quyết định rõ ràng

Muốn gia hạn từ 10:15 sang 10:25, cần kiểm tra:

1. Lần mua chưa có quyết định dừng hoặc chấp nhận làm yêu cầu gia hạn không còn phù hợp.
2. Quyền hàng và ưu đãi có thể kéo dài đủ tới hạn mới; không chỉ sửa đồng hồ trả tiền.
3. Quyền hoặc lần thử tiền còn dùng được, hoặc có phương án cấp phiên khác mà không tạo lệnh thu trùng.
4. Tổng tuổi, số lượt gia hạn và các giới hạn được chốt theo chính sách.
5. Khách và các bên liên quan nhận được hạn mới có hiệu lực, không phải hạn dự kiến.

Hai tab cùng xin cùng hạn mới không được cộng thêm thời gian hai lần. Cùng một yêu cầu gửi lại phải trả lại kết quả đã chốt. Nếu mỗi yêu cầu dựa trên một phiên cũ khác nhau, phải có kết quả xung đột rõ ràng để không ghi đè quyết định mới.

### 7.3. Đổi phương thức không được xóa lịch sử hoặc tạo hai lần mua

Khách đang chờ chuyển khoản rồi chọn thẻ. Phải xét phần đã thu, phần chưa rõ, khả năng đóng nguồn cũ và số tiền còn được yêu cầu thu. Không thể kết luận chuyển khoản không tới chỉ vì khách đã chọn thẻ.

Nếu chính sách cho phép đổi, giữ quan hệ giữa phiên bản nghĩa vụ, nguồn cũ và nguồn mới. Một khoản đến muộn của nguồn cũ có thể tạo tiền thừa cần xử lý. Không lấy tiền thừa làm căn cứ tự giao thêm hàng, tạo đơn mới hoặc kéo dài quyền nguồn đã hết.

### 7.4. Thay đổi giỏ cần bản xác nhận mới khi ý nghĩa mua thay đổi

Cùng một khóa yêu cầu mà giảm số lượng, bỏ hàng, đổi phương thức làm thay nghĩa vụ hoặc đổi ưu đãi không còn là bản gửi lại tương đương. Quy tắc xử lý phải trả xung đột hoặc đưa qua luồng thay đổi có quyền, không âm thầm sửa đề nghị cũ rồi tính lại hạn.

Một lần mua mới thật sự phải được khách xác nhận, lấy giá và nguồn hiện tại. Có thể cho giao diện điền lại thông tin thuận tiện nhưng không được gọi đó là phục hồi nguyên trạng một đơn đã dừng.

## 8. Ví dụ hoàn chỉnh: một lần mua, một hạn và hai kết quả phải tách riêng

### 8.1. Dữ kiện và chính sách của ca

Nhà bán áp dụng mô hình A. Lần mua `PI-2408` có đề nghị `Q1`, tạo lúc 10:00 và hạn tuyệt đối 10:15. Quy tắc biên: chỉ chấp nhận nếu quyết định nhận được chốt **trước** 10:15; từ đúng 10:15 trở đi không chấp nhận theo đề nghị cũ. Khách được thông báo phải hoàn thành trả để nhà bán xác nhận trong thời gian hiệu lực.

Các quyền tạm về hàng và ưu đãi cùng hạn 10:15. Tại cửa nhận, nguồn có thẩm quyền phải xác nhận chúng còn đủ. Không có khoảng đệm bảo đảm hồi tố trong ca này. Hệ thống vẫn tiếp nhận, đối chiếu và hoàn tiền phát hiện sau khi yêu cầu đã dừng.

| Dòng | Số lượng | Đơn giá | Trước giảm | Phân bổ giảm đã chốt | Giá trị sau giảm |
|---|---:|---:|---:|---:|---:|
| L1: áo | 2 | 300.000 | 600.000 | 60.000 | 540.000 |
| L2: bình | 1 | 200.000 | 200.000 | 20.000 | 180.000 |
| Tổng hàng | 3 | Không áp dụng | 800.000 | 80.000 | 720.000 |

Phí giao 30.000 đồng cho toàn đơn. Tổng phải trả 750.000 đồng. Mỗi áo có quyền tiền sau giảm 270.000 đồng. Chính sách ca: trả một áo đủ điều kiện được hoàn 270.000, không hoàn phí giao và không tính lại ưu đãi của phần giữ.

Tồn vật lý đầu: 5 áo đủ chất lượng và 1 bình. Quyền tạm `H-A` giữ 2 áo, `H-B` giữ 1 bình; không có quyền giữ nào khác. Khả dụng sau giữ là 3 áo, 0 bình. Một quyền mã `V1` giữ một lượt LAST80. Mã `PAY1` nhận diện luồng trả cho `PI-2408/Q1`.

### 8.2. Nhánh A: chấp nhận được chốt hợp lệ trước hạn

| Mốc | Bằng chứng hoặc quyết định | Kết quả phải giữ |
|---|---|---|
| 10:00 | Cấp Q1, H-A, H-B, V1 và PAY1 | Cùng một lần mua, chưa có cam kết thực hiện |
| 10:12 | Nguồn xác nhận CHG1 thu thành công 750.000 | Ghi một khoản thu, gán Q1, không chỉ dựa trang chuyển hướng |
| 10:13 | Quyết định D-ACCEPT chốt khi đủ quyền và còn hạn | Tạo O-2408 một lần; chuyển quyền tạm sang quyền theo đơn |
| 10:15 | Tác vụ hết hạn dựa bản Q1 cũ chạy | Nhận diện đã được chấp nhận, không nhả H-A/H-B lần nữa |
| Sau đó | Giao S1 gồm 1 áo và bình, S2 gồm 1 áo | Tiêu dùng đúng ba đơn vị, không nhân phí giao |
| Hậu mãi | Trả một áo của S1, đủ điều kiện; hoàn RF1 thành công | Hoàn 270.000 một lần, không sửa tổng gốc 750.000 |

Đối chiếu cuối nhánh A:

- Thu thành công: 750.000 đồng; hoàn thành công: 270.000 đồng; thu ròng: 480.000 đồng.
- Hàng khách giữ: một áo 270.000 và một bình 180.000; cộng phí 30.000 bằng 480.000 đồng.
- Áo đã giao lũy kế 2; nhận trả 1. Khi kiểm tra trả đạt và nhập lại hoàn tất, áo vật lý/khả dụng cuối là 4. Nếu áo trả chưa đạt kiểm tra thì chưa được đưa chiếc đó vào khả dụng.
- Bình đã xuất 1, vật lý còn 0. Tác vụ hết hạn không tạo thêm bình.
- Cùng thông báo CHG1 hoặc RF1 đến lại không tăng thu/hoàn; cùng yêu cầu tạo O-2408 gửi lại không tạo quyền giữ hoặc lượt mã thứ hai.

### 8.3. Nhánh B độc lập: hết hạn được chốt trước khi biết kết quả tiền

Nhánh này bắt đầu từ dữ kiện 10:00, **không tiếp nối các giao hàng và hoàn 270.000 của nhánh A**.

| Mốc | Bằng chứng hoặc quyết định | Kết quả phải giữ |
|---|---|---|
| 10:00 | Cấp Q1 và các quyền tạm như trên | Chưa có đơn được chấp nhận |
| 10:14 | Khách thao tác trả, phía bán chưa có kết quả xác minh | Không suy từ lời khách thành thu thành công hoặc nhận đơn |
| 10:15 | D-STOP chốt dừng theo chính sách đã nêu | Không nhận O-2408 theo Q1 nữa; tạo tác động nhả đúng quyền còn hiệu lực |
| 10:15:20 | Hai nguồn xác nhận đã nhả xong 2 áo, 1 bình và quyền mã | Khả dụng về 5 áo, 1 bình; số lịch sử vẫn giữ |
| 10:15:30 | Khách khác được cấp quyền bình duy nhất | Bình khả dụng về 0, quyền mới không thuộc PI-2408 |
| 10:16 | Xác minh CHG1 thực tế thu 750.000; thời điểm nguồn có thể sớm hơn | Ghi tiền thật, liên kết PI-2408 đã dừng; không cướp quyền bình của khách khác |
| Sau đối chiếu | Phê duyệt nghĩa vụ hoàn 750.000; RF-LATE được gửi | Chỉ báo đang hoàn khi chưa có kết quả cuối |
| Sau nữa | RF-LATE thành công; thông báo thành công được gửi lại | Hoàn lũy kế vẫn 750.000, thu ròng 0 |

Bản ghi bàn giao ngắn của nhánh B có thể là:

```json
{
  "purchase_intent": "PI-2408",
  "quote_version": "Q1",
  "payment_due_at": "2027-01-10T10:15:00+07:00",
  "cutoff_rule": "acceptance_decision_before_due_at",
  "purchase_decision": "STOPPED_BEFORE_ACCEPTANCE",
  "decision_ref": "D-STOP",
  "accepted_order": null,
  "released_rights": ["H-A", "H-B", "V1"],
  "successful_charge": {"ref": "CHG1", "amount_vnd": 750000},
  "refund_obligation_vnd": 750000,
  "successful_refund": {"ref": "RF-LATE", "amount_vnd": 750000},
  "net_collected_vnd": 0,
  "later_bottle_right": "BELONGS_TO_ANOTHER_PURCHASE"
}
```

Ngày cụ thể trong JSON là ngày giả định của bộ dữ kiện. Điểm quan trọng là dùng cùng mốc tuyệt đối và cùng quy tắc, không trộn 10:15 từ máy khách với 10:15 của nguồn quyết định.

### 8.4. Tại sao chọn cách thiết kế này?

1. **Chốt mô hình A ngay đầu:** mã theo dõi không bị hiểu thành cam kết giao; việc dừng trước nhận và hủy sau nhận không lẫn nhau.
2. **Dùng quyết định nhận trước hạn làm cửa của ca:** không hứa bảo đảm hồi tố dựa vào một thông báo có thể tới sau khi đã bán lại hàng. Chính sách khác phải bảo vệ nguồn tương ứng.
3. **Chuyển quyền hàng khi nhận đơn:** tránh tác vụ hết hạn bản tạm xóa quyền đã phục vụ O-2408 hoặc trừ nguồn hai lần.
4. **Giữ tiền và nghĩa vụ hoàn sau dừng:** quyết định mua không xóa sự thật thu; lệnh hoàn có tiến độ riêng và không bị phát lại thành nghĩa vụ mới.
5. **Giữ phân bổ tiền sau nhận:** việc đến hạn không còn là lý do tính lại đơn cũ; trả một áo dùng 270.000 đã chốt, không dùng giá 300.000 hoặc bảng ưu đãi hôm nay.

## 9. Những ngoại lệ cần đặc tả trước khi triển khai

### 9.1. Lệnh nhả chưa rõ kết quả nhưng màn hình đã hết hạn

Phần mua có thể đã dừng nhưng nguồn chưa xác nhận nhả. Không cho giao diện bán tiếp dựa vào số lượng “sắp nhả” như thể đã khả dụng. Đối chiếu bằng mã quyền và tác động nguồn; gửi lại đúng tác động, không cộng thêm một lần nhả.

Nếu nguồn xác nhận đã nhả nhưng phản hồi mất, kết quả gửi lại phải cho biết lượng đã nhả của cùng quyền. Khi quyền mới của khách khác đã hình thành, truy vấn theo quyền cũ không được trả lời bằng cách trừ hoặc xóa quyền mới.

### 9.2. Đã giao một phần mà tác vụ hạn trả toàn đơn tới sau

Đây có thể là tác vụ cũ hoặc một mô hình cho thực hiện trước trả đủ. Không được nhả lại lượng đã xuất và không được đặt toàn đơn thành chưa từng hình thành. Xác định phần nghĩa vụ chưa trả, phần còn được dừng và chính sách xử lý phần đã thực hiện.

Một quy tắc hết hạn không thể vượt quyền sửa lịch sử thực tế: hàng đã bàn giao vẫn đã bàn giao, dù hệ thống phát hiện luồng giao sai điều kiện tiền. Mở ngoại lệ và xử lý trách nhiệm, thay vì xóa sự kiện để làm mô hình đẹp hơn.

### 9.3. Bằng chứng từ nguồn tiền mâu thuẫn

Có bản tin báo thành công và bản tin báo thất bại cho cùng lần thử chưa chắc là cùng một giao dịch cuối. Cần định danh nguồn, thời điểm, phiên kết quả và quy trình xác minh. Không dùng “bản tin nào tới sau thắng” cho mọi đối tượng.

Nếu khoản thu thật đã thành công nhưng thông báo thất bại của một lần thử cũ đến sau, không được giảm số đã thu. Nếu có đính chính có thẩm quyền, giữ lịch sử và quyết định điều chỉnh, không coi mọi thông tin đến muộn đều là trùng.

### 9.4. Gia hạn trả được đồng ý nhưng quyền mã không gia hạn được

Không báo “đã gia hạn thành công toàn bộ” khi chỉ hạn tiền được kéo dài. Có thể phải giữ nguyên hạn cũ, đề nghị phương án mới hoặc xử lý theo chính sách không còn mã. Thay tổng phải trả cần khách xác nhận nếu làm đổi cam kết mua, không tự trừ thêm khi họ tưởng vẫn đang trả Q1.

### 9.5. Khách chuyển tiền theo thông tin của lần mua đã dừng

Thông tin chuyển khoản cũ có thể vẫn được khách sử dụng. Đóng giao diện không bảo đảm tiền không đến. Khi tiền được nhận, phải có cách nhận diện và giải quyết, không tạo đơn ngầm hoặc thông báo “không liên quan” chỉ vì hết thời hạn thao tác.

Khi cần đề nghị mua mới, nói rõ đó là lần xác nhận mới theo giá và nguồn hiện tại. Nếu sử dụng tiền đã nhận cho lần mua mới được phép, cần bằng chứng đồng ý và quan hệ chuyển/gán nghĩa vụ rõ ràng, không vừa giữ nghĩa vụ hoàn toàn bộ vừa dùng cùng tiền để trả đơn mới.

## 10. Màn hình, thông báo và hồ sơ hỗ trợ cần giữ đúng sự thật

### 10.1. Bốn thông điệp không nên dùng thay nhau

| Tình trạng xác minh | Thông điệp có thể dùng | Thông điệp dễ gây hiểu sai |
|---|---|---|
| Còn hạn và chưa gửi tiền | “Đề nghị có hiệu lực tới 10:15; số còn phải trả 750.000 đồng” | “Hàng chắc chắn của bạn” nếu mới giữ tạm có điều kiện |
| Màn hình hết bộ đếm, đang đối chiếu | “Đang kiểm tra kết quả của lần trả này; đừng tạo lại yêu cầu” | “Thanh toán thất bại” khi chưa có bằng chứng |
| Đã dừng, chưa xác minh có thu | “Yêu cầu mua đã dừng; khoản trả đang được đối chiếu” | “Bạn chưa bị trừ tiền” nếu chỉ biết phiên đã đóng |
| Đã dừng và có hoàn đang xử lý | “Yêu cầu mua đã dừng; 750.000 đồng đang được hoàn theo hồ sơ hoàn tiền” | “Đã hoàn tiền” khi mới gửi lệnh |

Thông điệp thực tế cần phù hợp ngôn ngữ và kênh, nhưng phải giữ phân biệt giữa quyết định mua và kết quả tiền. Không đưa bí mật thanh toán hoặc toàn bộ thông tin cá nhân vào thông báo sự cố.

### 10.2. Trang quay lại không được mở một lần mua mới mà không báo

Khách quay lại cùng liên kết cần thấy kết quả hiện tại của đúng lần mua: còn hạn, đang đối chiếu, đã nhận hay đã dừng. Nếu cho nút mua lại, phải phân biệt hành động đó với “kiểm tra kết quả”.

Một phản hồi phát lại có thể trả quyết định gốc và liên kết xem tình trạng hiện tại. Không biến phát lại thành báo giá lại, cấp quyền giữ mới hoặc thử thu lại chỉ vì khách mở trang từ thư cũ.

### 10.3. Bộ hồ sơ tối thiểu cho hỗ trợ và đối chiếu

- Lần mua, chủ thể, phiên đề nghị và nội dung khách đã xác nhận.
- Mô hình chấp nhận, chính sách hạn và thông điệp đã công bố.
- Mốc tạo, hạn có hiệu lực, các lần gia hạn và quyết định nền.
- Mỗi lần thử tiền cùng nguồn giao dịch, số tiền, tiền tệ và bằng chứng trạng thái.
- Quyền nguồn hàng/ưu đãi trước và sau quyết định, tác động nhả hoặc chuyển quyền.
- Quyết định nhận/dừng/hủy với phạm vi và căn cứ.
- Nghĩa vụ hoàn, các lần thử, khoản đang xử lý và kết quả cuối.
- Lịch sử thông báo cho khách, kết quả gửi và người chịu trách nhiệm xử lý ngoại lệ.

Mục tiêu là giải thích được “vì sao đơn dừng nhưng vẫn có tiền” hoặc “vì sao bộ đếm hết mà đơn vẫn được nhận”, không chỉ chỉ ra một nhãn ở đầu đơn.

## 11. Tiêu chí nghiệm thu dựa trên lượng, tiền và quyền

Các tiêu chí dưới đây minh họa hợp đồng giả định của ca. Khi mô hình thay đổi, sửa điều kiện một cách nhất quán, không coi đây là quy tắc chung cho mọi nhà bán.

| Mã | Cho trước | Khi | Kết quả cần chứng minh |
|---|---|---|---|
| AC01 | Q1 có hạn tuyệt đối và phiên chính sách | Khách tải lại trang hoặc đổi giờ máy | Hạn không được cấp lại từ lúc tải; nguồn quyết định không dùng giờ máy khách |
| AC02 | Cửa ca yêu cầu chốt nhận trước 10:15 | Quyết định nhận được đề nghị đúng 10:15 | Không được chấp nhận theo Q1; xử lý tiền theo bằng chứng riêng |
| AC03 | Đủ tiền và quyền, quyết định nhận chốt lúc 10:13 | Tác vụ hết hạn cũ tới lúc 10:15 | Không dừng đơn đã nhận hoặc nhả quyền đã chuyển |
| AC04 | D-STOP đã chốt, nguồn đã nhả bình | Thông báo tiền CHG1 đến muộn | Không tự nhận đơn hoặc giành bình; ghi tiền và nghĩa vụ cần xử lý |
| AC05 | CHG1 thành công 750.000 | Nhận lại cùng thông báo hoặc thông báo khác cùng giao dịch | Số đã thu chỉ 750.000, không tạo nghĩa vụ hoàn lần hai |
| AC06 | Nhả quyền H-A đã thực hiện 2 áo | Tác vụ hết hạn gửi lại cùng hoặc mã khác trên cùng căn cứ | Không tăng khả dụng thêm 2; có bằng chứng tác động đã có |
| AC07 | Yêu cầu mua thiếu 550.000 sau thu 200.000 | Hạn tới, không cho nhận từng phần | Dừng đúng phạm vi, nghĩa vụ hoàn ban đầu là 200.000, không phải 750.000 |
| AC08 | Đã gửi lệnh thu, chưa rõ kết quả | Thời gian chờ tích hợp hết | Không tự coi chưa thu hoặc cho một lệnh mới không kiểm soát |
| AC09 | Gia hạn hợp lệ chốt sang 10:25 | Tác vụ dùng hạn cũ 10:15 chạy | Không nhả quyền dựa trên phiên cũ; cùng yêu cầu gia hạn không cộng thời gian lần hai |
| AC10 | Tiền có thể gia hạn nhưng lượt mã không đủ hiệu lực | Đề nghị kéo dài đề nghị cũ | Không báo gia hạn toàn bộ khi điều kiện nguồn chưa đạt |
| AC11 | Đã có một khoản thu và một quyền thu chưa sử dụng | Quyết định dừng chốt | Tách hoàn khoản thật đã thu khỏi giải tỏa phần quyền chưa thu |
| AC12 | Nghĩa vụ hoàn 750.000 đang có RF-LATE chờ | Hỗ trợ nhận yêu cầu hoàn lại | Không tạo thêm tác động vượt nghĩa vụ; giữ tiến độ và tham chiếu đã có |
| AC13 | Một áo được trả sau đơn hợp lệ | Xác định quyền hoàn | Dùng 270.000 đã phân bổ; không lấy 300.000 hay tính lại Q1 vì đồng hồ cũ hết |
| AC14 | Đơn COD được nhận theo chính sách thu khi giao | Chưa có tiền trả trước sau 15 phút | Không áp hạn trả trước không thuộc hợp đồng COD để hủy |
| AC15 | Cùng khóa mua nhưng giỏ đã thay đổi | Khách gửi lại | Không âm thầm đổi nội dung và cấp hạn mới; trả xung đột hoặc luồng thay đổi có quyền |
| AC16 | Dừng đã chốt nhưng nhả một nguồn chưa rõ | Khách khác hỏi mua | Không bán trên phần chưa chứng minh đã trở lại khả dụng; ngoại lệ có người phụ trách |

Nên kiểm tra mỗi tiêu chí tại các điểm trước và sau quyết định, không chỉ kiểm một tổng cuối. Đặc biệt, tổng tồn cuối có thể trông đúng sau một lần điều chỉnh bù dù từng có hai khách cùng được hứa chiếc cuối.

## 12. Lỗi thường gặp và cách sửa

| Cách làm sai hoặc biểu hiện | Hệ quả thực tế | Hướng sửa cụ thể |
|---|---|---|
| Một `expires_at` dùng cho cả đề nghị, phiên tiền và quyền hàng | Gia hạn màn hình làm đội vận hành tưởng mọi quyền đều được kéo dài | Gắn hạn theo đối tượng, chỉ ra quan hệ đồng bộ và kết quả từng nguồn |
| Mã đơn được tạo là coi đã chấp nhận | Không phân biệt dừng đề nghị với hủy cam kết | Lưu sự kiện/quyết định chấp nhận và mô hình áp dụng |
| Giờ máy khách quyết định còn hạn | Đổi giờ hoặc mở tab tạo thêm cơ hội mua không có nguồn bảo vệ | Dùng mốc có thẩm quyền và hạn tuyệt đối; bộ đếm chỉ phản ánh |
| Phiên đóng nghĩa là không thu | Mất khoản tiền tới muộn, thu lại trùng hoặc báo sai cho khách | Tách phiên thao tác khỏi lệnh và giao dịch tiền |
| Tiền thành công luôn hồi sinh đơn | Lấy quyền đã cấp khách khác, tạo bán vượt tồn hoặc ưu đãi | Giữ quyết định cuối; phục hồi chỉ qua kiểm nguồn, chính sách và xác nhận phù hợp |
| Hết hạn cộng lại số lượng đặt | Tăng tồn ảo khi một phần đã nhả, chuyển quyền hoặc xuất | Nhả theo đoạn quyền còn hiệu lực và căn cứ chưa được thực hiện |
| Sửa hạn tiền mà không kiểm hàng và mã | Khách trả đủ theo đề nghị đã không còn khả năng thực hiện | Quyết định gia hạn cần đủ các quyền bắt buộc hoặc đưa ra đề nghị mới |
| Mở lần thử trả mới là được thêm 15 phút | Khách giữ nguồn vô hạn hoặc hai lần thu cùng chạy | Hạn bám nghĩa vụ/lần mua; lần thử có danh tính và hạn riêng |
| Có thu một phần vẫn hoàn toàn bộ tổng đơn khi dừng | Hoàn vượt tiền thật hoặc nghĩa vụ được duyệt | Đối chiếu số thật đã thu và hạn mức hoàn theo từng nguồn |
| Gửi lệnh hoàn là đánh dấu đã hoàn | Người hỗ trợ đóng hồ sơ khi tiền chưa trả xong | Giữ nghĩa vụ, lần thử và kết quả giao dịch riêng |
| Dùng cùng tác vụ hết hạn trả trước cho COD | Hủy sai đơn có thỏa thuận thu khi giao | Chọn chính sách hạn theo hợp đồng phương thức, không theo nhãn chung |
| Nhận bản tin tới sau là ghi đè trạng thái trước | Tác vụ cũ làm lùi đơn đã nhận hoặc khoản thu đã xác minh | Xét đối tượng, phiên, quyết định và quyền đính chính thay vì thứ tự tới |

Các lỗi thường đi thành chuỗi. Ví dụ, coi phiên đóng là chưa thu dẫn tới mở lần thử mới, rồi coi tiền thành công là hồi sinh đơn. Sửa một dòng hiển thị sẽ không bảo vệ được hàng và tiền nếu hợp đồng quyết định còn mâu thuẫn.

## 13. Bài thực hành

Mỗi bài dưới đây là một tình huống độc lập. Không mang tiền, tồn hoặc quyết định từ ví dụ chính sang nếu đề không nói rõ.

### Bài 1. Khách đã bấm trả trước hạn, nguồn xác minh tới sau

Lần mua PI-A áp dụng đúng mô hình A và cửa chốt nhận trước hạn 14:10. Quyền nguồn hết cùng hạn. Khách bấm lúc 14:09:40. Tới 14:10, phía bán chưa có bằng chứng thu, quyết định dừng được chốt hợp lệ. Nguồn xác nhận nhả bình cuối lúc 14:10:05; khách khác được cấp bình lúc 14:10:08. Lúc 14:10:20, nguồn tiền xác minh thu thành công 420.000 đồng của PI-A; mốc nguồn tiền ghi là 14:09:55.

Yêu cầu:

1. Có tự nhận đơn theo PI-A hoặc lấy bình khỏi khách khác không? Dẫn đúng điều kiện của hợp đồng.
2. Liệt kê ba hồ sơ hoặc kết quả phải giữ riêng sau 14:10:20.
3. Viết hai tiêu chí kiểm chứng cho thông báo thu được gửi lại và cho hoàn đang chờ.

<details>
<summary>Tự đối chiếu bài 1</summary>

Không tự nhận theo PI-A và không lấy lại quyền bình của khách khác. Cửa ca là quyết định chấp nhận được chốt trước 14:10, không phải bấm trước hoặc tiền phát sinh trước ở nguồn ngoài. Dừng đã chốt hợp lệ và bình đã được cấp mới. Nếu muốn bảo đảm hồi tố, chính sách ban đầu phải có cách bảo vệ nguồn tương ứng; không được tự thêm giả định đó vào ca này.

Ba phần tối thiểu: quyết định dừng PI-A và lịch sử quyền đã nhả; khoản thu thật 420.000 đã gán PI-A; nghĩa vụ hoàn cùng lần thử và kết quả. Có thể bổ sung hồ sơ ngoại lệ và thông báo nhưng không gộp ba phần thành nhãn “đã hủy xong”.

- Cho trước khoản thu CHG-A đã được ghi 420.000, khi nguồn gửi lại bằng chứng của cùng giao dịch, thì tổng thu và nghĩa vụ hoàn không tăng thêm vì đó không phải khoản thu thứ hai.
- Cho trước nghĩa vụ 420.000 đã có RF-A đang xử lý, khi nhận yêu cầu hoàn lại, thì trả tham chiếu RF-A và không tạo thêm khoản hoàn độc lập; chỉ báo hoàn thành khi nguồn xác nhận kết quả cuối.

</details>

### Bài 2. Thu một phần và mở lần thử mới ngay trước hạn

Đề nghị Q-B phải trả 900.000 đồng, hạn 09:30, không cho nhận từng phần. Nguồn đã xác minh thu C1 = 250.000 đồng. Lúc 09:29 khách mở lần thử A2 cho phần thiếu 650.000; việc mở không gia hạn Q-B. Đúng 09:30 chưa có kết quả A2, quyết định dừng được chốt hợp lệ. C1 được gửi lại hai bản tin. Sau đó A2 có kết quả cuối thất bại, không thu thêm. Lệnh hoàn C1 thành công.

Yêu cầu: tính phần thiếu lúc 09:29, số thật đã thu, nghĩa vụ hoàn và thu ròng cuối; xác định liệu A2 còn cho phép chấp nhận theo Q-B không; nêu kết quả khác nếu A2 thực tế thu thành công sau quyết định dừng.

<details>
<summary>Tự đối chiếu bài 2</summary>

Phần thiếu là 900.000 − 250.000 = 650.000 đồng. Mở A2 không đổi hạn. Khi đã dừng, không được chấp nhận theo Q-B chỉ vì A2 còn hiển thị đang xử lý.

C1 là một khoản thu 250.000, dù có ba lần nhận thông báo. A2 thất bại cuối không có khoản thu mới, nên tổng thu là 250.000, nghĩa vụ hoàn là 250.000, hoàn thành công 250.000 và thu ròng cuối bằng 0. Không hoàn 900.000 đồng chưa từng thu đủ.

Nếu A2 được xác minh thật thu thành công sau dừng, phải ghi thêm khoản thu 650.000. Khi không có phương án khác được chấp thuận, tổng nghĩa vụ hoàn cho hai khoản là 900.000; phần đã hoàn C1 vẫn giữ, chỉ phần còn lại được xử lý. Không tạo thêm hoàn 900.000 ngoài khoản 250.000 đã hoàn, và không hồi sinh Q-B hoặc giữ nguồn bằng quyền cũ.

</details>

### Bài 3. Gia hạn tiền nhưng lượt mã không đi theo

Q-C tổng 630.000 đồng sau mã, hạn 16:20. Nguồn hàng cho phép giữ tới 16:30, nhưng quyền lượt mã hết lúc 16:20 và chưa có phương án gia hạn hợp lệ. Khách xin kéo hạn trả tới 16:30; chính sách không cho nhận đơn nếu không còn quyền mã của đề nghị đang xác nhận. Hai tab gửi cùng yêu cầu gia hạn R-C dựa trên phiên v1. Chưa có tiền được thu và chưa có cam kết bán.

Yêu cầu: xác định có được báo gia hạn Q-C thành công không; đề xuất hai kết quả nghiệp vụ rõ ràng; nêu điều không được tự làm với tổng tiền và với hai tab.

<details>
<summary>Tự đối chiếu bài 3</summary>

Không được báo gia hạn toàn bộ Q-C thành công khi quyền mã bắt buộc chưa thể kéo dài. Gia hạn hàng riêng không bảo đảm điều kiện giá/ưu đãi của Q-C.

Hai kết quả rõ ràng có thể là: từ chối gia hạn Q-C và giữ nguyên hạn 16:20; hoặc đề nghị khách xác nhận một báo giá mới theo nguồn/ưu đãi hiện tại nếu chính sách cho phép, với hạn và các quyền mới được xác lập. Nếu sau đó nguồn mã thực sự cho gia hạn, có thể chốt gia hạn đồng bộ theo một phiên mới, nhưng không giả định điều đó đã xảy ra.

Không tự đổi 630.000 thành giá không mã rồi thu thêm khi khách tưởng đang trả Q-C. Cùng R-C từ hai tab phải dẫn về một kết quả; không cộng hai lần thời gian, không cấp hai quyền hàng hoặc hai lượt mã. Phản hồi phải chỉ rõ kết quả chính thức, không dùng “đang xin” như “đã gia hạn”.

</details>

### Bài 4. Bàn giao ba phạm vi hạn và một đơn đã nhận

PI-D có tổng phải trả 600.000 đồng; mô hình A, cửa chốt nhận trước 11:10. Lúc 11:08 nguồn xác minh thu đủ C-D = 600.000 và lúc 11:09 nhà bán chốt nhận O-D với quyền hàng còn đủ. Phiên giao diện trả tiền đóng lúc 11:12. Tác vụ dùng hạn giữ tạm 11:10 tới lúc 11:13. Sau khi giao, khách trả một món có quyền hoàn đã chốt 160.000; RF-D đang xử lý. Chính sách không hoàn phí giao và số 160.000 đã bao gồm mọi khoản được hoàn của món đó.

Yêu cầu:

1. Lập bảng bốn sự kiện 11:09, 11:10, 11:12, 11:13 và kết quả đối với cam kết/hàng/tiền.
2. Tính thu ròng thực tế khi RF-D đang chờ và khi thành công.
3. Viết bốn tiêu chí Given–When–Then cho tác vụ cũ, phiên đóng, thông báo thu lặp và hoàn lặp.
4. Nêu dữ liệu tối thiểu để hỗ trợ giải thích tại sao đơn không bị hủy dù mọi bộ đếm cũ đã kết thúc.

<details>
<summary>Tự đối chiếu bài 4</summary>

| Mốc | Kết quả |
|---|---|
| 11:09 | O-D được chấp nhận hợp lệ; quyền tạm chuyển sang quyền phục vụ đơn, khoản thu C-D vẫn 600.000 |
| 11:10 | Mốc hạn đề nghị cũ không tự làm mất cam kết đã nhận; không phát sinh nhả quyền đã chuyển |
| 11:12 | Đóng phiên giao diện không đảo khoản thu hoặc quyết định nhận |
| 11:13 | Tác vụ giữ tạm cũ phải phát hiện quyết định và quan hệ chuyển quyền; không cộng hàng vào khả dụng lần nữa |

Khi RF-D đang chờ, số hoàn thành công chưa tăng, nên thu ròng thực tế theo số tiền thành công vẫn 600.000. Đồng thời còn nghĩa vụ hoàn 160.000 đang xử lý và số dự kiến sau hoàn là 440.000. Khi RF-D thành công, tổng hoàn thành công 160.000 và thu ròng thực tế 440.000. Không trình bày 440.000 là tiền ròng đã xảy ra khi kết quả còn chờ.

- Given O-D đã nhận với quyền chuyển hợp lệ, When tác vụ hạn giữ tạm cũ tới, Then không hủy O-D và không nhả phần đã chuyển, vì căn cứ cũ không còn điều khiển quyền này.
- Given C-D đã thu thành công và O-D đã nhận, When phiên giao diện đóng, Then giữ nguyên khoản thu và cam kết, vì vòng đời phiên không thay thế vòng đời đơn.
- Given C-D đã ghi 600.000, When thông báo cùng giao dịch được gửi lại, Then tổng thu vẫn 600.000 và không tạo lần mua mới.
- Given RF-D 160.000 đang xử lý, When hỗ trợ gửi lại yêu cầu cho cùng nghĩa vụ, Then không phát sinh thêm hoàn độc lập; kết quả thành công lặp cũng chỉ tính 160.000 một lần.

Hồ sơ tối thiểu gồm phiên đề nghị và hạn, quy tắc biên, bằng chứng thu C-D, quyết định nhận lúc 11:09, các mã quyền tạm và quan hệ chuyển sang O-D, phiên nguồn của tác vụ 11:13, khoản hoàn gắn dòng/nguồn và tiến độ thật. Các dữ kiện đó giải thích vì sao “hết hạn của đề nghị cũ” khác “hủy một cam kết đã được nhận”.

</details>

## 14. Câu hỏi tự kiểm tra

1. Vì sao hai hạn cùng hiển thị 10:15 vẫn cần hai đối tượng và hai kết quả thực hiện riêng?
2. Một khoản tiền phát sinh trước hạn nhưng được xác minh sau hạn có luôn tạo quyền nhận đơn hồi tố không? Điều gì quyết định câu trả lời?
3. “Đang đối chiếu” khác gia hạn quyền giữ hàng ở điểm nào?
4. Vì sao tác vụ hết hạn phải nhận diện quan hệ chuyển quyền tạm sang đơn thay vì chỉ nhìn số lượng đặt?
5. Vì sao chưa nhận được phản hồi của lệnh thu không đủ để mở một lệnh thu mới cho toàn bộ tổng đơn?
6. Khi yêu cầu mua đã dừng nhưng hoàn tiền chưa thành công, có thể coi hồ sơ đã hoàn tất toàn bộ không? Cần giữ riêng những kết quả nào?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra 1–6</summary>

1. Hạn đề nghị, phiên tiền hoặc quyền hàng thuộc các nguồn và điều kiện khác nhau. Cùng mốc chỉ là lựa chọn đồng bộ; gia hạn một bên không chứng minh bên kia đã đổi, nên cần bằng chứng cho từng quyền để tránh hứa điều không còn nguồn thực hiện.
2. Không luôn. Phải theo cửa đã công bố: ca của bài yêu cầu quyết định nhận chốt trước hạn, nên tiền có mốc sớm hơn không đảo quyết định dừng. Muốn bảo đảm hồi tố theo mốc tiền, chính sách ban đầu phải quy định cách xác minh và bảo vệ nguồn trong thời gian chờ.
3. Đối chiếu là công việc làm rõ bằng chứng và trách nhiệm, không phải cấp thêm thời gian mua. Chỉ quyết định gia hạn hợp lệ, có đủ quyền hàng và mã cùng hạn mới được thông báo, mới thay đổi thời hạn; trạng thái nội bộ không tự bảo vệ tồn vô hạn.
4. Sau khi chuyển, cùng lượng hàng phục vụ cam kết đã nhận chứ không còn chịu tác vụ nhả tạm cũ. Cộng số lượng đặt vào khả dụng có thể cấp chiếc cuối cho khách khác dù đơn đang cần nó; phải nhả đúng đoạn quyền còn hiệu lực và chưa nhả/chuyển/xuất.
5. Không có phản hồi chỉ chứng minh phía bán chưa biết kết quả, không chứng minh chưa thu. Lệnh cũ có thể thành công, vì vậy cần tra cứu cùng danh tính và tính đúng phần còn thiếu hoặc chưa rõ trước khi cho một tác động mới theo chính sách, tránh hai khoản thu thật.
6. Không. Quyết định dừng mua chỉ kết thúc quyền tạo cam kết theo đề nghị; vẫn phải giữ khoản thu thật, nghĩa vụ hoàn, các lần thử và kết quả hoàn cùng tiến độ nhả quyền. Chỉ nói “đã hoàn” khi có bằng chứng hoàn thành, không khi mới gửi lệnh.

</details>

## 15. Checklist nghiệm thu

- [ ] Mỗi hạn có đối tượng, nguồn thời gian, múi giờ, độ chính xác và quy tắc tại đúng mốc hạn; tải lại trang không cấp hạn mới.
- [ ] Mô hình yêu cầu mua tạm hoặc đơn đã nhận được xác định; có bằng chứng chấp nhận chứ không chỉ một mã theo dõi.
- [ ] Cửa trả nêu rõ cần hành vi hoặc bằng chứng nào, số tiền/tiền tệ nào và quyết định nào phải hoàn thành trước hạn.
- [ ] Các nhánh nhận thắng và dừng thắng có đúng một quyết định hiệu lực; tác vụ cũ không đảo cam kết hoặc nhả quyền đã chuyển.
- [ ] Nhả hàng theo đúng mã, nguồn và lượng quyền còn hiệu lực; lặp tác vụ không tăng khả dụng thêm hoặc xóa quyền của khách khác.
- [ ] Gia hạn chỉ được xác nhận khi đủ quyền hàng, ưu đãi và điều kiện phương thức; cùng yêu cầu ở hai tab không cộng hạn hai lần.
- [ ] Tiền đến muộn sau dừng vẫn được ghi nhận và đối chiếu; không tự nhận đơn, tạo đơn mới hoặc giành lại sản phẩm cuối.
- [ ] Thu thiếu và nhiều khoản thu được cộng theo giao dịch thật; nghĩa vụ hoàn không vượt phần đã thu và quyền hoàn đã xác định.
- [ ] Hoàn đang chờ, thất bại hoặc được gửi lại không bị ghi thành hoàn thành hoặc tạo thêm hoàn độc lập cho cùng nghĩa vụ.
- [ ] Hạn trả trước không được áp nhầm cho COD hoặc nghĩa vụ trả sau; đóng phiên giao diện không xóa sự thật tiền.
- [ ] Ca trả một phần dùng phân bổ tiền đã chốt và phí đúng chính sách; tác vụ hạn cũ không tính lại đơn đã nhận.
- [ ] Thông báo tách dừng mua, tiền đang đối chiếu và tiền đang hoàn; hồ sơ ngoại lệ có người phụ trách cùng cửa kiểm tra tiếp theo.

## 16. Cách chốt một bản đặc tả thời hạn trước khi bàn giao

Thay vì bàn giao một giá trị phút, hãy bàn giao một gói quyết định có phạm vi rõ:

1. **Bảng hạn theo đối tượng:** đề nghị, nghĩa vụ trả, phiên thao tác, quyền thu, hàng, mã, đối chiếu và hoàn; chỉ rõ hạn nào đồng bộ, hạn nào độc lập.
2. **Hợp đồng cửa nhận:** mô hình A/B, hành vi phải hoàn thành, bằng chứng nguồn, mốc quyết định và quy tắc tại đúng hạn.
3. **Ma trận cạnh tranh:** nhận thắng, dừng thắng, gia hạn thắng, lệnh tiền chưa rõ; mỗi nhánh có một kết quả mua và các nghĩa vụ hàng/tiền riêng.
4. **Sổ đối chiếu:** quyền giữ–nhả–chuyển–xuất, lượt/ngân sách ưu đãi, số đã thu–đang hoàn–hoàn thành công; không cộng trùng lịch sử.
5. **Thông điệp và quyền thao tác:** khách thấy gì khi quay lại, lúc nào được trả tiếp, lúc nào chỉ được tra cứu và lúc nào phải xác nhận mua mới.
6. **Ca kiểm chứng:** sản phẩm cuối, thu thiếu, tiền muộn, tác vụ cũ, thông báo lặp, hoàn chưa rõ và phương thức không áp trả trước.

Một chính sách thời hạn tốt không bảo đảm mọi hệ thống ngoài sẽ phản hồi đúng lúc. Nó bảo đảm rằng khi chúng phản hồi chậm, mâu thuẫn hoặc gửi lại, nhà bán vẫn giữ được một lời hứa nhất quán với khách và có thể đối chiếu từng đơn vị hàng, từng quyền ưu đãi và từng khoản tiền còn phải giải quyết.

## 17. Tài liệu tham khảo

Các tài liệu dưới đây là ví dụ hợp đồng của một nhà cung cấp, dùng để đặt câu hỏi và đối chiếu khả năng nguồn; không biến thời lượng hoặc tên trạng thái của nhà cung cấp thành quy tắc chung cho mọi cửa hàng. Hạn 15 phút trong bài là chính sách nghiệp vụ giả định, không phải khẳng định về tham số hết hạn mặc định của Stripe.

1. [Stripe Docs — Manage limited inventory](https://docs.stripe.com/payments/checkout/managing-limited-inventory): Tra cứu hết hạn phiên thanh toán thủ công/theo mốc và sự kiện hết hạn liên quan đến xử lý hàng đang được giữ; đối chiếu với hợp đồng quyền hàng của bên bán.
2. [Stripe Docs — Fulfill orders](https://docs.stripe.com/checkout/fulfillment): Tra cứu phân biệt hoàn tất thao tác thanh toán với kết quả tiền của phương thức chậm, cũng như yêu cầu không thực hiện lặp khi cùng phiên được xử lý nhiều lần.
3. [Stripe Docs — Receive Stripe events in your webhook endpoint](https://docs.stripe.com/webhooks): Tra cứu việc xác minh thông báo, nhận lại sự kiện và thứ tự không được bảo đảm; dùng khi nghiệm thu tiền đến muộn hoặc tác vụ cũ mà không lấy thứ tự tới làm quyết định mua.
