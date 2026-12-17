# Viết tiêu chí chấp nhận bằng ví dụ Given–When–Then

Một yêu cầu như “phân phiếu đến đúng cấp” vẫn có thể được hiểu khác ở đúng ngưỡng tiền hoặc khi thiếu chứng từ. Ví dụ cụ thể giúp người nghiệp vụ, người thực hiện và người kiểm tra nhìn cùng một tình huống, cùng một sự kiện và cùng kết quả cần giữ.

Given–When–Then là cách tổ chức ví dụ theo **bối cảnh ban đầu**, **sự kiện xảy ra** và **kết quả mong đợi**. Giá trị của cách viết nằm ở việc làm rõ hành vi có ý nghĩa nghiệp vụ. Chỉ đặt ba từ khóa vào một đoạn văn chưa làm tiêu chí trở nên đúng, đầy đủ hoặc có thể tự động kiểm tra.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Viết tiêu chí chấp nhận với bối cảnh, sự kiện và kết quả rõ ràng.
- Chọn ví dụ ở luồng thuận lợi, điều kiện biên, đầu vào không hợp lệ và ngoại lệ.
- Dùng bảng ví dụ để giảm lặp mà vẫn giữ ý nghĩa từng trường hợp.
- Đặc tả điều không được phát sinh, thứ tự ưu tiên và dữ liệu cần đối chiếu.
- Phân biệt tiêu chí chấp nhận, ca kiểm thử, điều kiện hoàn thành chung và kết quả sau vận hành.

## 1. Ba phần trả lời ba câu hỏi

| Từ khóa | Ý nghĩa | Câu hỏi |
|---|---|---|
| Given | Bối cảnh, trạng thái và dữ kiện trước sự kiện chính. | Điều gì đã có, đối tượng nào và trong điều kiện nào? |
| When | Sự kiện hoặc hành động đang được kiểm tra. | Điều gì xảy ra để kích hoạt hành vi? |
| Then | Kết quả phải quan sát hoặc đối chiếu được. | Sau đó điều gì phải đúng, được tạo, được giữ hoặc bị ngăn? |

`And` hoặc `But` có thể nối thêm nội dung cùng vai trò với bước trước. Dùng để đọc rõ, không để giấu nhiều hành vi không liên quan trong một kịch bản dài.

```gherkin
Scenario: Phân phiếu đủ điều kiện dưới ngưỡng
  Given một phiếu có số tiền 19999999 đồng
  And phiếu có đủ chứng từ
  When giải pháp tiếp nhận yêu cầu gửi phiếu để kiểm tra và phân cấp
  Then phiếu được phân đến trưởng bộ phận
```

Ví dụ giữ một sự kiện chính: tiếp nhận để kiểm tra và phân cấp. Không cần mô tả từng cú nhấp nếu điều cần kiểm tra là hành vi nghiệp vụ. Cách gọi từ màn hình, API hoặc công cụ kiểm tra có thể được cụ thể hóa ở ca kiểm thử theo phạm vi.

### Given không nên giả định mất chính điều cần kiểm tra

Nếu đang kiểm tra tiền không hợp lệ, đừng viết `Given phiếu hợp lệ`. Nếu đang kiểm tra điều kiện chứng từ, đừng mặc định mọi phiếu đã đủ chứng từ. Bối cảnh phải cho phép nhánh đang cần được kiểm tra xuất hiện.

Cũng không nên viết kết quả vào Given rồi lặp lại ở Then. `Given phiếu đã được phân đúng` không giúp kiểm tra việc phân đúng khi When chỉ là mở màn hình.

### When nên chỉ rõ điểm đang kiểm tra

Một kịch bản chứa gửi phiếu, sửa tiền, bổ sung, phân công lại và duyệt chi có nhiều chuyển trạng thái. Khi thất bại, khó biết tiêu chí nào không đạt. Nên tách theo hành vi hoặc trạng thái phù hợp, giữ liên kết nếu chúng thuộc cùng luồng.

Không cần cứng nhắc mỗi kịch bản chỉ có đúng một dòng When. Điều quan trọng là có một hành vi trọng tâm rõ; các bước chuẩn bị không được che lấp sự kiện đang kiểm tra.

### Then phải có ý nghĩa đối chiếu

`Then xử lý đúng` không đủ rõ. `Then trưởng bộ phận nhận phân công` có thể kiểm tra được khi đã có dữ liệu và căn cứ. `Then không phát sinh phân công` là kết quả âm quan trọng, cần nguồn bằng chứng phù hợp; chỉ thấy thông báo lỗi chưa chứng minh không có xử lý phía sau.

Không dùng câu “người dùng hài lòng” làm kết quả của một thao tác nếu chưa có cách đánh giá phù hợp. Chất lượng sử dụng hoặc kết quả vận hành cần tiêu chí, phương pháp và phạm vi riêng.

## 2. Tiêu chí chấp nhận nằm ở đâu trong bộ yêu cầu?

| Nội dung | Vai trò | Ví dụ |
|---|---|---|
| Quy tắc nghiệp vụ | Căn cứ điều kiện/hành vi phải giữ. | Từ 20 triệu đồng thuộc giám đốc khi phiếu đủ điều kiện. |
| Yêu cầu giải pháp | Hành vi hoặc chất lượng được giao cho giải pháp. | Chọn cấp theo ngưỡng sau kiểm tra tiền và chứng từ. |
| Tiêu chí chấp nhận | Điều kiện/ví dụ giúp cùng đánh giá yêu cầu được đáp ứng trong phạm vi. | Đúng 20 triệu đủ chứng từ phải phân giám đốc. |
| Ca kiểm thử cụ thể | Cách thực hiện và ghi bằng chứng trên bản, môi trường, dữ liệu xác định. | Gửi phiếu qua kênh K1 trên B07, đối chiếu phân công và nhật ký. |
| Điều kiện hoàn thành chung | Những yêu cầu chất lượng chung mà nhóm/tổ chức áp dụng cho phần bàn giao. | Các kiểm tra và cập nhật liên quan được hoàn thành theo quy ước thực có. |
| Kết quả sau sử dụng | Mức thay đổi thực tế trong hoạt động. | Thời gian chờ và sai cấp cải thiện trong kỳ đo. |

Given–When–Then có thể được dùng trong nhiều tài liệu hoặc công cụ, nhưng không tự thay tất cả các cấp trên. Một ví dụ được chấp nhận trong cuộc họp chưa chứng minh mã hoặc cấu hình đã chạy đúng. Một ca chạy đúng cũng chưa chứng minh toàn bộ mục tiêu nghiệp vụ đã đạt.

Không phải mọi tiêu chí đều cần Given–When–Then. Bảng quyết định, điều kiện chất lượng có cấu trúc hoặc ví dụ tính toán có thể rõ hơn với một số câu hỏi. Chọn cách giúp người đọc hiểu đúng và kiểm tra được.

## 3. Chuẩn bị ví dụ từ quy tắc và rủi ro

Một tập ví dụ nên xét:

- Luồng thuận lợi cho từng kết quả nghiệp vụ khác nhau.
- Giá trị sát và đúng ranh giới.
- Đầu vào không hợp lệ, thiếu điều kiện hoặc không có quyền khi liên quan.
- Hai điều kiện cùng không đạt để kiểm tra thứ tự ưu tiên.
- Gửi lại, trạng thái chưa rõ hoặc dữ liệu xung đột trong luồng tương ứng.
- Dữ liệu và dấu vết cần giữ để đối chiếu hành vi hoặc đo kết quả.

Không cần lấy tất cả tổ hợp nếu nhiều tổ hợp không thêm giá trị kiểm tra. Cần giải thích phạm vi và bảo đảm các điều kiện quan trọng không bị bỏ. Nếu hành vi dùng chung nhiều kênh, một ví dụ nghiệp vụ có thể được kiểm tra qua các kênh theo kế hoạch phù hợp.

### Chọn số liệu giúp lộ sai khác

Nếu ngưỡng là 20 triệu, hai ví dụ 10 và 30 triệu không phát hiện được lỗi dùng “trên” thay vì “từ”. Cần đúng 20 triệu. Nếu có quy tắc số nguyên dương, cần 0, âm và phần lẻ; không chỉ một số dương nhỏ.

### Tách câu hỏi mở khỏi đáp án

Khi chưa có căn cứ về ủy quyền, danh mục chứng từ hoặc sửa tiền sau phân công, ghi câu hỏi cùng người xác nhận. Không tạo một Then tùy ý như “chọn người đang rảnh” chỉ để hoàn thành kịch bản. Ví dụ giả định cần được nhận diện là đề xuất, chưa phải tiêu chí đã được xác nhận.

## 4. Căn cứ cho các ví dụ duyệt phiếu

Dữ liệu giả lập của mô-đun, số tiền tính bằng đồng Việt Nam. Thứ tự bắt buộc:

1. Trước tiên số tiền phải là **số nguyên dương**.
2. Nếu hợp lệ nhưng phiếu thiếu chứng từ, trả lại để bổ sung **trước khi chọn cấp duyệt**.
3. Hợp lệ, đủ chứng từ, **dưới 20.000.000 đồng**: trưởng bộ phận duyệt.
4. Hợp lệ, đủ chứng từ, **từ 20.000.000 đồng**: giám đốc duyệt.
5. Đo thời gian chờ và tỷ lệ sai cấp.

Không tự làm tròn phần lẻ hoặc thay 0 thành một số dương. Phiếu 25 triệu thiếu chứng từ chưa được phân giám đốc. Phiếu đúng 20 triệu đủ chứng từ phải đến giám đốc. Phân công duyệt chưa có nghĩa khoản chi đã được chấp thuận.

Các ví dụ dưới đây diễn đạt hành vi cần có, không khẳng định một phần mềm cụ thể đã đáp ứng. Khi kiểm tra thật, cần đúng phiên bản giải pháp, môi trường, kênh, dữ liệu và bằng chứng.

## 5. Viết từng nhánh bằng Given–When–Then

### 5.1. Đầu vào không hợp lệ

```gherkin
Scenario: Chặn số tiền có phần lẻ
  Given một phiếu có số tiền 1000.5 đồng
  And phiếu có đủ chứng từ
  When giải pháp tiếp nhận yêu cầu gửi phiếu để kiểm tra và phân cấp
  Then kết quả cho biết số tiền không phải số nguyên dương
  And giá trị không được tự làm tròn để tiếp tục phân cấp
  And không phát sinh phân công cho cấp duyệt
```

Dấu chấm trong `1000.5` là phần thập phân. Ví dụ dùng giá trị số, chưa quyết định cách phân tích văn bản nhập có dấu phân cách theo từng giao diện. Nếu đó là phạm vi cần xử lý, phải đặc tả bổ sung.

### 5.2. Kiểm tra thứ tự khi cùng thiếu hai điều kiện

```gherkin
Scenario: Kiểm tra tiền trước khi xử lý thiếu chứng từ
  Given một phiếu có số tiền 0 đồng
  And phiếu thiếu chứng từ
  When giải pháp tiếp nhận yêu cầu gửi phiếu để kiểm tra và phân cấp
  Then phiếu được xác định không hợp lệ ở bước kiểm tra số tiền trước
  And không phát sinh phân công cho cấp duyệt
```

Kết quả không chỉ là “có lỗi”. Nó giữ nguyên ưu tiên kiểm tra tiền. Cách chứng minh thứ tự có thể cần nhật ký hoặc kiểm tra ở mức phù hợp, không chỉ suy từ một thông báo chung trên màn hình.

### 5.3. Tiền hợp lệ nhưng thiếu chứng từ

```gherkin
Scenario: Trả bổ sung trước khi chọn cấp
  Given một phiếu có số tiền 25000000 đồng
  And phiếu thiếu chứng từ
  When giải pháp tiếp nhận yêu cầu gửi phiếu để kiểm tra và phân cấp
  Then phiếu được trả lại để bổ sung chứng từ
  And chưa chọn cấp duyệt
  And không phát sinh phân công cho giám đốc hoặc trưởng bộ phận
```

Không viết “giám đốc trả lại” nếu quy tắc yêu cầu trả trước khi chọn cấp. Một hành vi chuyển trước rồi trả sau có kết quả cuối trông giống nhưng đã vi phạm thứ tự.

### 5.4. Đúng ngưỡng

```gherkin
Scenario: Phân giám đốc tại đúng 20 triệu đồng
  Given một phiếu có số tiền 20000000 đồng
  And phiếu có đủ chứng từ
  When giải pháp tiếp nhận yêu cầu gửi phiếu để kiểm tra và phân cấp
  Then phiếu được phân đến giám đốc
  And không được phân đến trưởng bộ phận thay cho giám đốc
```

Dòng cuối làm rõ sai khác dễ xảy ra. Không cần lặp mọi kết quả âm trong mọi ví dụ nếu không thêm ý nghĩa, nhưng phải bảo vệ những hành vi sai quan trọng.

## 6. Dùng Scenario Outline khi các ví dụ cùng cấu trúc

`Scenario Outline` cho phép viết một cấu trúc cùng bảng dữ liệu. Mỗi dòng Examples là một ví dụ của kịch bản, không phải các bước liên tiếp của cùng một phiếu.

```gherkin
Scenario Outline: Chặn số tiền không nguyên dương
  Given một phiếu có số tiền <so_tien> đồng
  And phiếu có đủ chứng từ
  When giải pháp tiếp nhận yêu cầu gửi phiếu để kiểm tra và phân cấp
  Then kết quả cho biết số tiền không hợp lệ
  And giá trị không được tự đổi để vượt kiểm tra
  And không phát sinh phân công cho cấp duyệt

  Examples:
    | so_tien  |
    | 0        |
    | -1000000 |
    | 1000.5   |
```

```gherkin
Scenario Outline: Chọn cấp khi phiếu đủ điều kiện
  Given một phiếu có số tiền <so_tien> đồng
  And phiếu có đủ chứng từ
  When giải pháp tiếp nhận yêu cầu gửi phiếu để kiểm tra và phân cấp
  Then phiếu được phân đến <cap_duyet>

  Examples:
    | so_tien  | cap_duyet       |
    | 1        | trưởng bộ phận  |
    | 19999999 | trưởng bộ phận  |
    | 20000000 | giám đốc        |
    | 25000000 | giám đốc        |
```

Một đồng là số nguyên dương dưới ngưỡng trong dữ kiện bài; chưa có mức tối thiểu khác. Không tự loại nó vì cảm thấy giá trị nhỏ.

Hai outline tách hành vi không hợp lệ và phân cấp đủ điều kiện để kết quả đọc rõ. Có thể dùng một bảng quyết định tổng hợp riêng, không nhất thiết ép mọi nhánh vào một outline có nhiều kết quả và nhiều ô không áp dụng.

Các đoạn trên là ví dụ đặc tả bằng ký pháp Gherkin. Để chạy tự động cần công cụ, định nghĩa bước, dữ liệu và môi trường phù hợp; việc có từ khóa không tự tạo một bài kiểm tra thực thi.

## 7. Viết tiêu chí cho dữ liệu và phép đo

Đo kết quả cần định nghĩa trước, không chỉ viết `Then có báo cáo`. Trong bài:

```text
Thời gian chờ = Bắt đầu xem xét − Được giao vào hàng đợi duyệt

Tỷ lệ sai cấp (%) =
  Số phiếu đủ điều kiện được phân lần đầu sai cấp
  / Tổng số phiếu đủ điều kiện đã được phân cấp lần đầu
  × 100
```

Đủ điều kiện là số tiền nguyên dương và đủ chứng từ. Mỗi phiếu tính theo lần phân đầu; sửa lại không xóa sai trước đó. Mẫu số bằng 0 thì tỷ lệ chưa xác định. Phiếu chưa đủ điều kiện lọt vào hàng duyệt báo riêng.

Phiếu chưa bắt đầu xem xét cần báo số lượng cùng tuổi hàng chờ tại thời điểm chốt, không gán chờ bằng 0. Phiếu đã bắt đầu nhưng thiếu mốc là khoảng trống dữ liệu khác. Thời điểm có quyết định còn gồm xử lý, không thay cho bắt đầu xem xét.

```gherkin
Scenario: Tính chờ từ hai mốc đúng nghĩa
  Given phiếu P01 được giao vào hàng đợi lúc 09:00 ngày D1
  And người duyệt bắt đầu xem xét P01 lúc 09:30 cùng ngày
  And hai mốc đã được xác nhận đúng ý nghĩa và cùng múi giờ
  When tính thời gian chờ của P01
  Then thời gian chờ là 30 phút
```

```gherkin
Scenario: Không làm mất lỗi phân cấp ban đầu
  Given phiếu P02 có số tiền 20000000 đồng và đủ chứng từ
  And lần phân cấp đầu tiên của P02 là trưởng bộ phận
  And sau đó P02 được chuyển lại giám đốc
  When đối chiếu lần phân cấp đầu để tính tỷ lệ sai cấp
  Then P02 vẫn được tính là một phiếu sai cấp trong tử số
  And P02 chỉ được tính một lần trong mẫu số đủ điều kiện
```

Kịch bản thứ hai kiểm tra cách báo cáo phản ánh lịch sử, không cho phép giải pháp chủ động phân sai trước. Dữ liệu sai được cố ý đưa vào để kiểm tra khả năng đối chiếu.

Thời gian chuẩn bị hoặc bổ sung nằm ngoài phép đo hàng đợi. Nếu mục tiêu là tổng hành trình người đề nghị, cần chỉ số cùng mốc riêng. Một ca tính 30 phút đúng chưa chứng minh thời gian chờ vận hành đã giảm; cần dữ liệu sau sử dụng, số phiếu, kỳ cùng các yếu tố ảnh hưởng.

## 8. Ví dụ độc lập: hoàn tiền không thực hiện trùng

Đơn hàng giả lập 900.000 đồng có hai yêu cầu hoàn R01 300.000 đồng và R02 200.000 đồng; yêu cầu thứ hai gửi trùng. Giả sử cả hai yêu cầu độc lập đã thành công một lần, bản gửi lại không tạo khoản hoàn mới.

```gherkin
Scenario: Gửi lại cùng yêu cầu hoàn đã thành công
  Given đơn hàng O01 có giá trị 900000 đồng
  And R01 hoàn 300000 đồng đã thành công một lần
  And R02 hoàn 200000 đồng đã thành công một lần
  When nhận lại bản gửi được xác định vẫn là cùng yêu cầu R02
  Then không phát sinh khoản hoàn mới cho R02
  And tổng hoàn thành công của O01 vẫn là 500000 đồng
  And phần giá trị đơn hàng chưa hoàn là 400000 đồng
```

Không đếm ba bản gửi thành ba khoản hoàn, cũng không khử trùng chỉ theo số tiền. Yêu cầu cần đặc tả thêm phạm vi duy nhất của mã, gửi đồng thời, cùng mã khác nội dung và nguồn tra cứu khi kết quả chưa rõ. Không dùng Given “đã thành công” để thay thế ca cần kiểm tra tình trạng chưa rõ; đó là một nhánh khác cần dữ kiện cùng kỳ vọng được xác nhận.

Với API giao hàng, dữ kiện yêu cầu đối soát theo mã vận đơn và mã sự kiện khi thông báo đến sai thứ tự, trùng hoặc thiếu. Ví dụ có thể kiểm tra không đếm cặp mã lặp thành sự kiện mới; thứ tự nhận khác thứ tự xảy ra không tự làm lùi trạng thái. Muốn kiểm tra sự kiện thiếu cần nguồn tham chiếu, không tạo Then dựa vào một sự kiện được phỏng đoán cho đủ luồng.

Các bối cảnh này độc lập với duyệt phiếu. Có thể dùng cùng cấu trúc Given–When–Then, nhưng giữ riêng quy tắc, mã và dữ liệu.

## 9. Những lỗi thường gặp khi viết ví dụ

| Lỗi | Hệ quả | Cách chỉnh |
|---|---|---|
| Given đã bao gồm kết quả cần kiểm tra. | Kịch bản không kiểm tra hành vi chính. | Đặt trạng thái trước và sự kiện tạo kết quả. |
| When chứa cả một hành trình dài. | Khó hiểu phạm vi và điểm không đạt. | Tách hành vi hoặc chuyển phần đã có sang bối cảnh thích hợp. |
| Then chỉ ghi “thành công/đúng”. | Không biết đối chiếu gì. | Nêu cấp, trạng thái, tiền, dữ liệu hoặc điều không phát sinh. |
| Dùng UI quá chi tiết không cần thiết. | Mất ý nghĩa nghiệp vụ, dễ lỗi khi giao diện đổi. | Giữ hành vi nghiệp vụ, đưa bước thao tác vào ca kiểm thử khi cần. |
| Chỉ có ví dụ thuận lợi. | Bỏ ngưỡng, thiếu chứng từ và đầu vào lỗi. | Thêm biến thể theo quy tắc và rủi ro. |
| Gộp mọi nhánh vào một outline phức tạp. | Người đọc khó hiểu kết quả từng dòng. | Tách cấu trúc theo hành vi rõ; dùng bảng quyết định bổ sung. |
| Viết đáp án cho câu hỏi chưa được xác nhận. | Tự ban hành chính sách. | Ghi vấn đề mở, nguồn và người có quyền. |
| Đánh dấu đạt chỉ bằng thảo luận. | Nhầm hiểu biết với bằng chứng thực thi. | Giữ riêng rà soát tiêu chí, chạy giải pháp và đánh giá sau sử dụng. |

Rà ví dụ với người nghiệp vụ, thực hiện và kiểm tra theo phạm vi. Khi phát hiện bất đồng, tìm nguồn, định nghĩa và giả định; không chọn một Then theo biểu quyết nếu có quy tắc bắt buộc.

## 10. Bài thực hành: Given–When–Then nhưng vẫn sai

### Đề bài

Dùng nguyên quy tắc mục 4. Bốn kịch bản nháp:

```gherkin
Scenario: Duyệt phiếu
  Given mọi phiếu đều hợp lệ
  When người dùng bấm gửi
  Then hệ thống xử lý đúng

Scenario: Thiếu chứng từ
  Given phiếu 25000000 đồng thiếu chứng từ
  When hệ thống chọn giám đốc
  Then giám đốc yêu cầu bổ sung

Scenario: Đúng ngưỡng
  Given phiếu 20000000 đồng đủ chứng từ
  When gửi phiếu
  Then trưởng bộ phận chấp thuận

Scenario: Nhập tiền lẻ
  Given phiếu 1000.5 đồng đủ chứng từ
  When gửi phiếu
  Then số tiền được làm tròn và phân trưởng bộ phận
```

Các ca cần được bao phủ trong bài sửa:

| Ca | Số tiền (đồng) | Chứng từ |
|---|---:|---|
| T1 | `0` | Thiếu |
| T2 | `-1` | Đủ |
| T3 | `1000.5` | Đủ |
| T4 | `25000000` | Thiếu |
| T5 | `19999999` | Đủ |
| T6 | `20000000` | Đủ |
| T7 | `1` | Đủ |

Dữ liệu độc lập để kiểm tra báo cáo: có bốn phiếu đủ điều kiện đã phân lần đầu, một phiếu phân sai rồi được sửa; hai phiếu có số tiền không hợp lệ và một phiếu thiếu chứng từ cũng đã lọt vào hàng duyệt. Không có dữ liệu khác về thời gian chờ hoặc toàn bộ hoạt động.

Thực hiện:

1. Chỉ ra lỗi ở bốn kịch bản và viết lại các ví dụ cần thiết để bao phủ T1–T7.
2. Dùng ít nhất một Scenario Outline cho những ca cùng cấu trúc; giữ ca kiểm tra thứ tự ở nơi dễ đọc.
3. Nêu kết quả đúng của từng ca, gồm điều không được phát sinh khi không đủ điều kiện.
4. Viết một kịch bản kiểm tra tỷ lệ sai cấp từ dữ liệu báo cáo, tách lỗi lọt đầu vào.
5. Viết một kịch bản tính chờ 09:00–09:30, ghi đúng ý nghĩa và điều kiện thời gian; giải thích chưa có dữ liệu để tính chờ cho bộ báo cáo độc lập.
6. Nêu thông tin còn thiếu trước khi biến các ví dụ thành ca kiểm thử chạy trên giải pháp, cùng câu hỏi về hành vi chưa được quy định.

Hãy tự viết trước khi đọc phần đối chiếu.

### Tự đối chiếu

**1. Các lỗi chính**

Kịch bản đầu giả định mọi phiếu hợp lệ và kết quả không thể đối chiếu. Kịch bản thiếu chứng từ chọn giám đốc trước, trái điều kiện phải trả bổ sung trước chọn cấp. Kịch bản đúng ngưỡng sai cấp và thêm chấp thuận chưa được giao. Kịch bản tiền lẻ tự làm tròn để vượt kiểm tra.

Các ví dụ ở mục 5–6 là cách sửa có thể dùng. Cần đổi Given thành dữ liệu cụ thể, When thành tiếp nhận để kiểm tra/phân cấp, Then thành kết quả theo căn cứ. Không cần sao chép toàn bộ một bộ ví dụ cho mọi yêu cầu nếu có liên kết rõ.

**2. Kết quả T1–T7**

T1 tiền 0 được xác định không hợp lệ ở bước tiền trước, chưa phân cấp dù cũng thiếu chứng từ. T2 âm và T3 phần lẻ đều không hợp lệ, không tự đổi/làm tròn và chưa phân cấp. T4 tiền nguyên dương nhưng thiếu chứng từ nên trả bổ sung trước chọn cấp. T5 dưới ngưỡng đến trưởng bộ phận; T6 đúng ngưỡng đến giám đốc; T7 một đồng dưới ngưỡng đến trưởng bộ phận.

Có thể gom T2, T3 cùng các ca tiền không hợp lệ trong một outline với bối cảnh đủ chứng từ. Giữ T1 riêng để kiểm tra thứ tự khi hai điều kiện cùng không đạt. Một outline về đủ điều kiện có thể bao gồm T5–T7.

**3. Kịch bản tỷ lệ và lỗi đầu vào**

```gherkin
Scenario: Không che lỗi phân đầu bằng việc sửa lại
  Given bốn phiếu đủ điều kiện đã được phân cấp lần đầu trong phạm vi đo
  And một trong bốn phiếu đã phân sai lần đầu rồi được sửa đúng
  And hai phiếu tiền không hợp lệ và một phiếu thiếu chứng từ lọt vào hàng duyệt
  When tổng hợp chỉ số theo định nghĩa đã xác nhận
  Then tỷ lệ sai cấp là 1 trên 4, tương ứng 25 phần trăm
  And ba phiếu chưa đủ điều kiện không được thêm vào mẫu số sai cấp
  And báo riêng hai lỗi tiền và một lỗi chứng từ lọt vào hàng duyệt
```

Dữ liệu cố ý có lỗi để kiểm tra báo cáo, không cho phép tạo các lỗi đó trong luồng phân cấp. Không chia một cho bảy hoặc xóa lỗi ban đầu vì đã sửa. Kết quả chỉ thuộc phạm vi dữ liệu bài, chưa là tỷ lệ toàn tổ chức.

**4. Tính chờ và phạm vi dữ liệu**

Kịch bản ở mục 7 dùng được cho ca riêng P01: hai mốc cùng ngày/múi giờ đã đúng nghĩa, kết quả 30 phút. Bộ dữ liệu báo cáo độc lập chưa có hai mốc của từng phiếu, nên không tính được thời gian chờ cho cả bộ; không dùng con số 30 phút từ ví dụ riêng để gán vào các phiếu khác.

Nếu phiếu chưa bắt đầu xem xét, báo số lượng và tuổi chờ tại mốc chốt. Nếu đã bắt đầu nhưng thiếu dữ liệu, ghi khoảng trống và tìm nguồn, không gán 0. Các tiêu chí phải giữ khác biệt này.

**5. Chuyển sang kiểm tra giải pháp**

Cần xác định phiên bản yêu cầu, bản giải pháp, môi trường, kênh, vai trò/quyền, dữ liệu thử cùng cách tạo/khôi phục trạng thái phù hợp, nguồn đối chiếu kết quả và cách lưu bằng chứng. Nếu tự động hóa, cần định nghĩa các bước và kiểm tra việc chúng thực sự đối chiếu đúng ý nghĩa, không chỉ khớp câu chữ.

Các câu hỏi chưa có dữ kiện có thể gồm danh mục chứng từ cụ thể, ủy quyền khi vắng, gửi lại sau bổ sung, sửa tiền sau phân, phản hồi khi lỗi kỹ thuật. Chuyển đến chủ quy trình, chủ dữ liệu hoặc nhóm hệ thống theo câu hỏi và quyền được giao; không tự viết Then cho một chính sách chưa có.

Tiêu chí chấp nhận đạt mục đích khi các bên cùng hiểu kết quả đúng trong tình huống cụ thể và biết bằng chứng cần có. Viết rõ ví dụ, giữ nguồn cùng giới hạn và kiểm tra các biến thể quan trọng có ích hơn việc mọi yêu cầu đều mang đủ ba từ khóa nhưng không nói rõ hành vi.