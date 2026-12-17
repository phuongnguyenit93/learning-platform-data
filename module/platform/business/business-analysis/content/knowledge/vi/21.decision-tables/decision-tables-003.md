# Diễn đạt đầu ra, chú thích và ví dụ minh họa cho từng quy tắc

Một dòng bảng quyết định có điều kiện rõ nhưng đầu ra mơ hồ vẫn khó sử dụng. Giá trị “đạt” là đạt điều kiện đầu vào hay đã chấp thuận khoản chi? Câu “bao gồm đúng 20 triệu” nằm trong chú thích có làm biểu thức `> 20000000` trở thành đúng không? Một ví dụ chỉ có số tiền có đủ để kiểm tra điều kiện chứng từ không?

BA cần diễn đạt ba phần theo đúng vai trò: **đầu ra tạo kết quả nghiệp vụ**, **chú thích giải thích dòng quy tắc**, còn **ví dụ cho phép đối chiếu điều kiện và kết quả**. Bài học sử dụng bảng chọn cấp duyệt cho phiếu đề nghị chi. Các mã vai trò, mã lý do và tên trường là quy ước thực hành, không phải chính sách hoặc cấu hình có sẵn của một doanh nghiệp.

## 1. Kết quả cần đạt

Sau bài học, người học có thể:

- Đặt tên và định nghĩa đầu ra đủ rõ để nơi sử dụng không phải đoán.
- Viết output entry phù hợp với kiểu dữ liệu và ý nghĩa của output clause.
- Phân biệt đầu ra phục vụ xử lý với annotation dành cho người đọc.
- Viết chú thích có nguồn, giải thích giá trị biên và không bổ sung chính sách ngầm.
- Xây ví dụ khớp, ca ngoài phạm vi và ca biên cho từng rule.
- Tách ví dụ minh họa với bằng chứng cho hành vi đã triển khai.
- Truy từ kết quả về rule, dữ liệu và phiên bản liên quan.

## 2. Chốt nghĩa quyết định trước khi viết đầu ra

Câu hỏi của bảng trong bài:

> Với phiếu đã đủ điều kiện, cấp nào phải xem xét?

Đầu ra phải chỉ ra **vai trò có trách nhiệm xem xét**, chưa phải người cụ thể và chưa phải quyết định chấp thuận khoản chi.

### 2.1. Dữ kiện bắt buộc

1. Trước tiên kiểm tra số tiền là số nguyên dương. Số 0, số âm và số có phần thập phân không hợp lệ. Không làm tròn hoặc thay giá trị để vượt kiểm tra.
2. Nếu số tiền hợp lệ nhưng phiếu thiếu chứng từ, trả bổ sung trước khi chọn cấp duyệt.
3. Với phiếu có số tiền hợp lệ và đủ chứng từ:
   - Dưới 20.000.000 đồng: trưởng bộ phận duyệt.
   - Từ 20.000.000 đồng, gồm đúng ngưỡng: giám đốc duyệt.
4. Đo thời gian chờ và tỷ lệ sai cấp.

Bài chưa cung cấp SLA, ủy quyền, chính sách tự duyệt hoặc danh mục chứng từ cụ thể. Không thêm chúng vào đầu ra hay chú thích như nội dung đã được xác nhận.

### 2.2. Phạm vi bảng

Bảng **DT-TIER** chỉ chọn cấp sau khi:

- Số tiền của lần gửi hiện tại đã được xác nhận nguyên dương.
- Chứng từ cùng lần gửi đã được xác nhận đủ.
- Dữ liệu và kết quả kiểm tra liên kết với đúng mã phiếu, phiên bản.

Người đề nghị sửa/bổ sung, kế toán tiếp nhận kiểm tra và hệ thống có thể hỗ trợ phân công là giả định tổ chức thực hành. Sau gửi lại, kiểm tra dữ liệu hiện tại từ số tiền trước.

Phiếu thiếu chứng từ chưa có cấp được chọn. Không tạo sẵn giám đốc từ số tiền rồi coi đó chỉ là thông tin tham khảo nếu ý nghĩa thực tế vẫn là đã chọn cấp.

## 3. Ba loại thông tin trên cùng một dòng

| Loại | Vai trò | Ví dụ | Có quyết định việc khớp rule không? |
|---|---|---|---|
| Input entry | Điều kiện của dòng đối với một đầu vào | `>= 20000000` | Có, theo điều kiện và cấu trúc bảng |
| Output entry | Biểu thức tạo giá trị khi dòng được áp dụng | `"GIAM_DOC"` | Không phải điều kiện khớp; nó tạo kết quả của dòng |
| Annotation entry | Giải thích hoặc tham chiếu cho người đọc | “Bao gồm đúng 20 triệu; chỉ áp dụng sau đủ điều kiện” | Không |

Một cột chú thích không tự trở thành output clause chỉ vì đặt ở bên phải bảng. Khi tài liệu có nhiều cột, cần phân biệt rõ cột đầu ra và cột ghi chú.

Chú thích cũng không thay đổi biểu thức. Nếu input entry là `> 20000000` nhưng annotation nói “từ 20 triệu”, nội dung đang mâu thuẫn. Phải sửa điều kiện theo căn cứ, không kỳ vọng người đọc hoặc công cụ tự hiểu lại.

Ví dụ minh họa thường được quản lý ngoài các dòng logic, liên kết bằng mã rule. Không chèn một ca cụ thể như thể nó là một điều kiện mới áp dụng cho mọi phiếu.

## 4. Diễn đạt output clause bằng ý nghĩa nghiệp vụ

### 4.1. Tên đầu ra phải nói nó chứa gì

| Tên còn mơ hồ | Vấn đề | Tên rõ hơn trong bài |
|---|---|---|
| `result` | Không biết kết quả loại nào | `approverRole` |
| `approved` | Dễ bị hiểu là đã chấp thuận | `approverRole` cho chọn cấp |
| `approver` | Chưa rõ vai trò, người hoặc tài khoản | `approverRole` nếu là vai trò |
| `status` | Có thể là trạng thái đầu vào, xử lý hoặc quyết định | Đặt tên theo kết quả cụ thể |
| `note` | Chưa rõ dữ liệu máy dùng hay ghi chú người đọc | Tách `reasonCode` và annotation khi cần |

Tên không thay định nghĩa. `approverRole` vẫn cần giải thích là vai trò được xác định theo ngưỡng cho phiếu đã đủ điều kiện, không phải quyền mới được cấp cho một tài khoản.

Nếu phía sử dụng cần người nhận cụ thể, cần một bước ánh xạ vai trò đến người theo dữ liệu tổ chức và quyền được xác nhận. Bài không tự tạo cơ chế ủy quyền để lấp khoảng trống đó.

### 4.2. Từ điển đầu ra minh họa

| Output clause | Kiểu | Giá trị dùng trong bài | Ý nghĩa |
|---|---|---|---|
| `approverRole` | Chuỗi | `TRUONG_BO_PHAN`, `GIAM_DOC` | Vai trò phải xem xét khi đủ điều kiện |
| `reasonCode` | Chuỗi | `BELOW_20M`, `FROM_20M` | Mã lý do định tuyến theo ngưỡng |

`reasonCode` là **đầu ra bổ sung được đề xuất để thực hành**, không phải một yêu cầu nghiệp vụ mới đã có. Nếu giải pháp không cần mã lý do để xử lý hoặc giải thích có cấu trúc, có thể chỉ giữ một đầu ra vai trò và dùng mã rule cho truy vết.

Nếu đã dùng mã lý do, phải định nghĩa nó. `FROM_20M` gồm bằng 20 triệu; không để mã nói một nghĩa còn điều kiện thực thi nói nghĩa khác.

## 5. Viết output entry đúng kiểu

Trong ví dụ biểu thức DMN/FEEL cơ bản:

| Nội dung cần trả | Cách viết minh họa |
|---|---|
| Mã vai trò là chuỗi | `"GIAM_DOC"` |
| Mã lý do là chuỗi | `"FROM_20M"` |
| Một giá trị số nếu đầu ra có nghĩa số | `20000000` |
| Một giá trị Boolean nếu đầu ra có nghĩa đúng/sai | `true` hoặc `false` |

Không dùng chuỗi `"true"` thay cho Boolean `true` mà không thay hợp đồng kiểu. Không dùng `GIAM_DOC` như một hằng chuỗi trong biểu thức khi thiếu dấu ngoặc kép; nó có thể mang nghĩa tham chiếu tên.

Bài không yêu cầu đầu ra Boolean chấp thuận. Bảng đang chọn cấp, nên không tự thêm `approved = true` cho mọi phiếu đủ điều kiện.

### 5.1. Giá trị rỗng cần có nghĩa được xác nhận

Một ô đầu ra trống có thể bị đọc khác nhau giữa tài liệu và công cụ. Không dùng nó để ngầm nói “chưa chọn”, “không có rule”, “bỏ qua” hoặc “đã thất bại”.

Trong thiết kế bài, phiếu chưa đủ điều kiện được xử lý trước bảng. Vì vậy, không cần một rule trả cấp rỗng cho phiếu thiếu chứng từ.

Nếu một hợp đồng rộng hơn cần trạng thái “chưa đánh giá cấp”, phải định nghĩa rõ trạng thái và trường vai trò chưa có. Không coi giá trị chưa có là một vai trò mặc định, cũng không tự trả giám đốc khi thiếu dữ liệu.

### 5.2. Nhiều output clause là một tập kết quả nhất quán

Một rule có thể trả nhiều đầu ra, chẳng hạn vai trò và mã lý do. Các output entry trong cùng dòng cùng mô tả kết quả của rule đó.

Chúng không có nghĩa “thực hiện từ cột trái sang cột phải”. Không đặt thao tác gửi email, tạo công việc hoặc duyệt chi vào các cột đầu ra rồi coi bảng đã tổ chức một chuỗi hoạt động.

Nếu cần hành động, quy trình sử dụng kết quả để thực hiện. Bảng trả vai trò; bước phân công đưa công việc đến vai trò đó.

## 6. Bảng minh họa có đầu ra và annotation

**Câu hỏi:** Cấp nào phải xem xét phiếu đã đủ điều kiện?

**Điều kiện trước:** Số tiền nguyên dương và chứng từ đủ của cùng lần gửi.

**Hit policy minh họa:** Unique — U; nhiều nhất một rule được khớp.

| Mã rule | Input: `amountVnd` | Output: `approverRole` | Output: `reasonCode` | Annotation — không phải đầu ra |
|---|---|---|---|---|
| R01 | `< 20000000` | `"TRUONG_BO_PHAN"` | `"BELOW_20M"` | Chỉ áp dụng sau đủ điều kiện. Không gồm đúng 20 triệu. |
| R02 | `>= 20000000` | `"GIAM_DOC"` | `"FROM_20M"` | Chỉ áp dụng sau đủ điều kiện. Bao gồm đúng 20 triệu. |

Bảng Markdown minh họa cấu trúc, chưa phải một tệp DMN hoàn chỉnh. Tên, kiểu, khai báo giá trị đầu ra và cách truy cập cần được đặc tả phù hợp khi triển khai.

### 6.1. Đọc cùng lúc điều kiện và đầu ra

Với phiếu 20.000.000 đồng đủ chứng từ:

- R01 không khớp.
- R02 khớp.
- Vai trò là `GIAM_DOC`.
- Mã lý do là `FROM_20M`.
- Annotation giúp người đọc hiểu giá trị bằng ngưỡng, không tham gia tính khớp.

Nếu hai rule cùng khớp trong bảng Unique, đó là vấn đề cần sửa dù chúng có thể trả cùng vai trò. Unique không phải cơ chế “chọn dòng trên trước”.

Unique cũng không tự bảo đảm mọi đầu vào đều được bao phủ. Bảng trên bao phủ miền số nguyên dương đã xác thực, nhưng điều kiện gọi vẫn phải được giữ.

### 6.2. Annotation không đủ làm hàng rào đầu vào

R01 dùng `< 20000000`, nên nếu bị gọi sai với 0 hoặc số thập phân dưới ngưỡng, phép so sánh vẫn có thể khớp. Câu “chỉ áp dụng sau đủ điều kiện” trong annotation không tự kiểm tra nguyên dương.

Cần luồng kiểm tra và hợp đồng bảo vệ phần chọn cấp. Không dùng annotation như một thay thế cho điều kiện thực thi.

## 7. Viết annotation có ích

Một annotation tốt trả lời điều người đọc cần biết để hiểu hoặc truy lại rule.

| Nội dung phù hợp | Ví dụ |
|---|---|
| Giải thích biên | “Giá trị bằng 20.000.000 đồng thuộc R02.” |
| Làm rõ phạm vi | “Dữ liệu phải thuộc cùng lần gửi đã đủ điều kiện.” |
| Tham chiếu nguồn | “Nguồn: CTX-01, nhóm quy tắc cấp duyệt của bài.” |
| Tham chiếu ví dụ | “Đối chiếu EX-R02-01 và EX-R02-02.” |
| Câu hỏi chưa chốt, có nhãn rõ | “Cần xác nhận: cách ánh xạ vai trò đến người cụ thể.” |

CTX-01 là mã đặt trong bài cho dữ kiện đã được giao, không phải tên một văn bản chính sách thật. Chưa có tên người ký hoặc ngày hiệu lực; không tự điền.

### 7.1. Nội dung không nên ẩn trong annotation

| Annotation chưa phù hợp | Vấn đề |
|---|---|
| “Giám đốc được ủy quyền khi bận.” | Tạo chính sách chưa được cung cấp |
| “Sau 30 phút chuyển cấp.” | Tạo thời hạn và cơ chế quyền chưa có |
| “Có thể làm tròn cho tiện.” | Trái điều kiện số nguyên dương |
| “Trừ các phiếu đặc biệt.” | Ngoại lệ không có phạm vi hoặc nguồn |
| “Gửi mail rồi tự duyệt.” | Trộn hành động và quyết định không được phép suy ra |
| “Các giá trị khác cứ chọn giám đốc.” | Dùng ghi chú để che đầu vào hoặc logic chưa đầy đủ |

Nếu một nội dung cần thay đổi kết quả, nó phải được xử lý thành quy tắc hoặc yêu cầu có nguồn phù hợp. Không chỉ thêm một câu chú thích rồi để bảng vẫn cho kết quả cũ.

### 7.2. Mã lý do và lời giải thích hiển thị khác nhau

`reasonCode = FROM_20M` có thể được hệ thống dùng để chọn thông báo hoặc báo cáo. Annotation là văn bản dành cho người đọc mô hình.

Nếu phần mềm cần một mã để xử lý, đừng buộc nó phân tích ngôn ngữ tự nhiên trong annotation. Nếu chỉ cần giải thích khi xem tài liệu, không cần biến mọi câu thành output clause.

Thông báo cho người dùng có thể được quản lý bằng một mẫu riêng, lấy vai trò và dữ liệu liên quan. Đây là lựa chọn thiết kế, không phải một chính sách mới.

Ví dụ thông báo: “Phiếu đủ điều kiện được chuyển giám đốc xem xét.” Không viết “Khoản chi đã được đồng ý” khi mới xác định cấp.

## 8. Viết ví dụ đầy đủ cho từng rule

Một ví dụ nên có:

- Mã ví dụ và rule mục tiêu.
- Điều kiện ban đầu.
- Dữ liệu đầu vào và đơn vị.
- Kết quả kiểm tra đầu vào.
- Đầu ra mong đợi theo từng output clause.
- Điều không được suy ra.
- Căn cứ để kiểm tra.

### 8.1. Ví dụ cho R01

| Mã ví dụ | Điều kiện và đầu vào | Đầu ra mong đợi |
|---|---|---|
| EX-R01-01 | Phiếu đã đủ điều kiện; `amountVnd = 19000000` | `approverRole = "TRUONG_BO_PHAN"`; `reasonCode = "BELOW_20M"` |
| EX-R01-02 | Phiếu đã đủ điều kiện; `amountVnd = 19999999` | Cùng tập đầu ra của R01 |

EX-R01-02 đặt ngay dưới ngưỡng để kiểm tra ranh giới. Cả hai ví dụ chỉ nói cấp xem xét, chưa nói người cụ thể hoặc khoản chi được chấp thuận.

Một giá trị 1 đồng, nếu đã được xác nhận nguyên dương và đủ chứng từ, cũng thuộc nhánh dưới ngưỡng. Bài không có một mức tối thiểu khác; không tự thêm 1.000 đồng hay một giá trị khác.

### 8.2. Ví dụ cho R02

| Mã ví dụ | Điều kiện và đầu vào | Đầu ra mong đợi |
|---|---|---|
| EX-R02-01 | Phiếu đã đủ điều kiện; `amountVnd = 20000000` | `approverRole = "GIAM_DOC"`; `reasonCode = "FROM_20M"` |
| EX-R02-02 | Phiếu đã đủ điều kiện; `amountVnd = 25000000` | Cùng tập đầu ra của R02 |

EX-R02-01 quan trọng vì phân biệt “từ” với “trên”. Chỉ thử 25 triệu sẽ không phát hiện biểu thức sai `> 20000000`.

### 8.3. Kiểm tra từng đầu ra, không chỉ vai trò

Nếu R02 trả `"GIAM_DOC"` nhưng `reasonCode = "BELOW_20M"`, vai trò có thể đúng nhưng tập kết quả không nhất quán. Thông báo hoặc báo cáo dùng mã lý do có thể sai.

Ví dụ phải ghi tất cả đầu ra cần kiểm chứng, không bỏ cột thứ hai vì coi nó chỉ là phần phụ.

Nếu mã lý do không được giải pháp sử dụng và không có nhu cầu giữ, có thể chọn bỏ output clause đó. Nhưng khi nó đã nằm trong hợp đồng, không coi giá trị sai là không ảnh hưởng mà chưa xác minh nơi dùng.

## 9. Thêm ca ngoài rule và ngoài phạm vi bảng

Ca không khớp một rule chưa đồng nghĩa là một dữ liệu không hợp lệ. Cần phân biệt:

| Ca | Quan hệ với R01/R02 | Kết quả mong đợi |
|---|---|---|
| 20 triệu, đủ điều kiện | Ngoài R01, thuộc R02 | Giám đốc |
| 19.999.999 đồng, đủ điều kiện | Thuộc R01, ngoài R02 | Trưởng bộ phận |
| 20 triệu, thiếu chứng từ | Chưa thuộc phạm vi gọi bảng | Bổ sung trước; chưa có cấp |
| 20 triệu, chứng từ chưa xác nhận | Chưa đủ căn cứ gọi bảng | Làm rõ; chưa có cấp |
| Số tiền 0 | Không hợp lệ từ bước đầu | Phản hồi sửa theo giả định, không chọn cấp |
| Số tiền -1.000 | Không hợp lệ từ bước đầu | Không chọn cấp |
| Số tiền 19.500.000,5 | Không nguyên dương | Không làm tròn, không chọn cấp |

Những ca ngoài phạm vi giúp kiểm tra nơi gọi và điều kiện bảo vệ. Không thêm một rule “tất cả trường hợp khác → giám đốc” để bảng trả kết quả cho mọi dữ liệu.

Nếu đề cung cấp một cờ chứng từ cho phiếu số tiền không hợp lệ, điều đó chưa có nghĩa quy trình đã được phép kiểm tra chứng từ trước. Thứ tự số tiền trước vẫn bắt buộc.

### 9.1. Ví dụ phải rõ “chưa có cấp”, không giấu một cấp đã tính

Với phiếu đúng 20 triệu nhưng thiếu chứng từ, kết quả là bổ sung và chưa được chọn cấp. Không diễn đạt ví dụ là “giám đốc, chờ hồ sơ” nếu cấp đã được tạo trước.

Sau khi bổ sung và kiểm tra lại đủ điều kiện, một lần đánh giá mới có thể cho giám đốc. Cần phân biệt hai thời điểm và hai tập dữ liệu.

### 9.2. Ví dụ không được tự thêm quyền

Không viết ví dụ “giám đốc vắng nên trưởng bộ phận duyệt thay” khi chưa có chính sách thay thế.

Có thể ghi đó là câu hỏi cần xác nhận để hoàn thiện vận hành. Câu hỏi chưa có đáp án khác với một rule ngoại lệ đã được phép sử dụng.

## 10. Tách ví dụ kỳ vọng với kết quả quan sát

Một hồ sơ kiểm chứng nên có cột riêng:

| Nội dung | Cách ghi |
|---|---|
| Dữ liệu và điều kiện | Phiếu 20 triệu, đủ chứng từ, đúng phiên bản |
| Mong đợi theo căn cứ | R02, giám đốc, FROM_20M |
| Quan sát | Bảng/phiên bản đang thử trả gì? |
| So sánh | Khớp, không khớp hoặc chưa kiểm chứng đủ |
| Bằng chứng | Đầu vào, đầu ra, rule/phiên bản và dấu vết liên quan |
| Giới hạn | Đang thử logic, prototype hay tích hợp thực tế? |

Không lấy đầu ra hiện có của hệ thống rồi chép sang cột mong đợi. Nếu hệ thống đang sai ngưỡng, cách làm đó sẽ biến lỗi thành đáp án.

Ví dụ mô phỏng có thể kiểm tra nội dung và cách giải thích. Để kết luận phần triển khai hoạt động đúng, cần bằng chứng thực thi. Một thông báo mẫu “chuyển giám đốc” chưa chứng minh công việc thật đã đến giám đốc.

### 10.1. Khi annotation, logic và ví dụ mâu thuẫn

Giả sử:

- Input entry R02 là `> 20000000`.
- Annotation ghi “bao gồm đúng 20 triệu”.
- Ví dụ 20 triệu mong đợi giám đốc.

Căn cứ bài là từ 20 triệu. Phần logic phải được sửa thành `>= 20000000`, rồi kiểm chứng ca đúng ngưỡng và các ca liên quan.

Không xóa ví dụ biên hoặc đổi annotation thành “trên 20 triệu” để hợp thức hóa logic sai. Cũng không cho rằng chú thích sẽ làm công cụ bỏ qua biểu thức.

### 10.2. Mã rule giúp truy vết, vị trí dòng không phải căn cứ

Có thể liên kết EX-R02-01 với R02 dù bảng được sắp lại. Nếu vị trí dòng thay đổi, mã và ý nghĩa vẫn cần được quản lý rõ.

Nếu nội dung rule được sửa, ví dụ liên quan phải được xem lại theo nguồn và phiên bản. Không dùng ví dụ của một bản khác mà không nói rõ.

Bài chưa có ngày hiệu lực hay chủ thể ban hành trong tổ chức. Khi triển khai thật, cần bổ sung thông tin quản trị phù hợp thay vì tự điền.

## 11. Nối đầu ra với dữ liệu đo lường

Đầu ra bảng cho biết cấp theo logic của lần đánh giá. Muốn tính sai cấp và thời gian chờ, cần thêm sự kiện phân công và xem xét.

Nên phân biệt:

- Cấp đúng theo căn cứ nghiệp vụ.
- Cấp do bảng thực tế trả.
- Cấp phân công lần đầu.
- Người/vai trò thực tế ra quyết định.

Bảng có thể trả đúng nhưng nơi phân công dùng sai. Bảng cũng có thể trả sai rồi quy trình chuyển đúng theo kết quả sai đó. Vì vậy, kiểm tra khớp giữa bảng và phân công chưa đủ chứng minh đúng nghiệp vụ.

### 11.1. Quy ước thực hành

```text
Chờ tại hàng đợi duyệt
  = Thực tế bắt đầu xem xét
    − Thời điểm phân công/đưa vào hàng đợi

Tỷ lệ sai cấp
  = Phiếu đủ điều kiện sai ở lần phân công đầu
    / Phiếu đủ điều kiện đã có lần phân công đầu
    × 100%
```

Đủ điều kiện là số tiền nguyên dương và chứng từ đủ tại lúc liên quan. Sửa cấp không xóa lỗi đầu. Phiếu chưa đủ điều kiện bị phân công là lỗi đầu vào riêng, không đưa vào mẫu số sai cấp. Mẫu số bằng 0 thì chưa xác định.

Chưa bắt đầu tại chốt báo tuổi hàng đợi, không gán chờ bằng 0. Đã bắt đầu nhưng thiếu mốc báo thiếu dữ liệu. Thời điểm hoàn tất quyết định không thay mốc bắt đầu. Chuẩn bị/bổ sung ngoài hàng đợi cần phép đo riêng.

### 11.2. Ví dụ báo cáo độc lập

Trong một mẫu giả lập:

- 5 phiếu đủ điều kiện đã phân công; 1 phiếu sai lần đầu rồi sửa.
- 3 phiếu có chờ 10, 20, 30 phút.
- 1 phiếu chưa bắt đầu, tuổi hàng đợi 40 phút.
- 1 phiếu đã bắt đầu nhưng thiếu mốc.
- Ngoài nhóm 5 có thêm 1 phiếu thiếu chứng từ bị phân công.

Kết quả: sai cấp **20%**, chờ trung bình **20 phút trên 3 phiếu đủ mốc**, một phiếu đang chờ và một trường hợp thiếu dữ liệu. Phiếu thiếu chứng từ bị phân công được báo lỗi đầu vào riêng.

Đây là ví dụ về cách diễn đạt kết quả và phạm vi. Không dùng một annotation “đã sửa cấp” để loại phiếu sai khỏi tử số.

## 12. Thực hành

Phần này chỉ chứa đề bài. Hãy hoàn thành trước khi xem phần tự đối chiếu.

### Bài 1. Định nghĩa đầu ra và chú thích

Dùng DT-TIER:

1. Viết câu hỏi quyết định.
2. Định nghĩa output clause vai trò, kiểu và tập giá trị.
3. Nêu có cần `reasonCode` trong phương án của bạn không, và vì sao.
4. Viết output entry của R01, R02.
5. Viết annotation cho mỗi rule, có nói rõ giá trị bằng ngưỡng.
6. Phân biệt vai trò, người cụ thể và chấp thuận khoản chi.

Không bổ sung chính sách thay thế hoặc tự duyệt.

### Bài 2. Sửa bảng mâu thuẫn

Bảng giả lập:

| Rule | `amountVnd` | `approverRole` | `reasonCode` | Annotation |
|---|---|---|---|---|
| R1 | `< 20000000` | `"TRUONG_BO_PHAN"` | `"FROM_20M"` | Phiếu nhỏ được chấp thuận ngay |
| R2 | `> 20000000` | `"GIAM_DOC"` | `"FROM_20M"` | Bao gồm đúng 20 triệu; thiếu chứng từ bổ sung sau |

Yêu cầu:

1. Nêu mâu thuẫn về điều kiện, mã lý do và ý nghĩa thông báo.
2. Viết lại hai rule theo căn cứ.
3. Nêu điều kiện gọi bảng.
4. Viết một ví dụ có thể phát hiện lỗi chỉ thử 25 triệu sẽ bỏ sót.
5. Giải thích vì sao annotation không sửa được biểu thức.

### Bài 3. Viết ví dụ cho từng rule

Yêu cầu:

1. Mỗi rule có một ca điển hình và một ca biên.
2. Ghi đầy đủ điều kiện đầu vào và mọi output entry cần kiểm chứng.
3. Thêm ca đúng 20 triệu thiếu chứng từ.
4. Thêm ca số tiền có phần thập phân.
5. Thêm ca chứng từ chưa xác nhận.
6. Ghi rõ những ca chưa thuộc phạm vi chọn cấp thay vì điền một vai trò mặc định.

### Bài 4. Phân biệt minh họa và bằng chứng

Các quan sát:

- A: Prototype hiển thị “chuyển giám đốc” cho phiếu đủ điều kiện đúng 20 triệu.
- B: Cùng phiếu đó, dữ liệu phần thực thi cho thấy công việc được tạo cho trưởng bộ phận.
- C: Annotation ghi thiếu chứng từ phải bổ sung trước, nhưng hệ thống đã tạo kết quả giám đốc lúc hồ sơ còn thiếu.
- D: Sau sửa, báo cáo chỉ còn cấp mới, không thấy lần đầu.
- E: Một rule trả giám đốc nhưng mã lý do là BELOW_20M.

Với mỗi quan sát, nêu phần có thể kết luận, bằng chứng cần thêm và tiêu chí sửa phù hợp.

### Bài 5. Kiểm tra cách báo kết quả

Dùng mẫu ở mục 11.2:

1. Tính sai cấp và chờ trung bình.
2. Giải thích vì sao mẫu số hai chỉ số khác nhau.
3. Nêu cách báo hai phiếu chưa có khoảng chờ tính được.
4. Phân loại phiếu thiếu chứng từ bị phân công.
5. Viết một câu kết quả có số lượng quan sát và giới hạn, không suy ra SLA.

## 13. Tự đối chiếu

### Đối chiếu Bài 1

Câu hỏi là cấp nào xem xét phiếu đã đủ điều kiện. `approverRole` là chuỗi nhận TRUONG_BO_PHAN hoặc GIAM_DOC; nó không nhận tên cá nhân hoặc giá trị “đã chấp thuận”.

R01 có `"TRUONG_BO_PHAN"`, R02 có `"GIAM_DOC"`. Nếu giữ `reasonCode`, mã phải cùng nghĩa với điều kiện, chẳng hạn BELOW_20M và FROM_20M.

Có thể bỏ mã lý do nếu không có nhu cầu xử lý/giải thích có cấu trúc, nhưng cần nêu lựa chọn. Không để phía sử dụng phân tích annotation như một đầu ra máy cần dùng.

Annotation R01 nêu không gồm đúng 20 triệu; R02 nêu bao gồm đúng ngưỡng. Cả hai có thể tham chiếu điều kiện đủ đầu vào và nguồn của bài.

### Đối chiếu Bài 2

R1 có mã lý do FROM_20M mâu thuẫn với nhánh dưới ngưỡng. Annotation “được chấp thuận ngay” vượt dữ kiện vì mới chọn cấp.

R2 dùng > nên bỏ giá trị bằng ngưỡng; annotation không làm nó thành >=. Việc cho bổ sung sau trái thứ tự.

Bảng đúng:

| Rule | Điều kiện | Vai trò | Mã lý do đề xuất |
|---|---|---|---|
| R01 | `< 20000000` | `"TRUONG_BO_PHAN"` | `"BELOW_20M"` |
| R02 | `>= 20000000` | `"GIAM_DOC"` | `"FROM_20M"` |

Chỉ dùng sau số tiền nguyên dương và chứng từ đủ cùng lần gửi. Ca đủ điều kiện đúng 20.000.000 đồng phải cho giám đốc; ca 25 triệu không phát hiện được sai khác giữa > và >= tại 20 triệu.

Annotation là thông tin giải thích, không đổi phép so sánh hoặc thời điểm được chọn cấp.

### Đối chiếu Bài 3

Một bộ phù hợp:

| Ví dụ | Dữ kiện | Kết quả mong đợi |
|---|---|---|
| R01 điển hình | 19.000.000 đồng, đã đủ điều kiện | Trưởng bộ phận, BELOW_20M |
| R01 sát biên | 19.999.999 đồng, đã đủ điều kiện | Trưởng bộ phận, BELOW_20M |
| R02 tại biên | 20.000.000 đồng, đã đủ điều kiện | Giám đốc, FROM_20M |
| R02 trên biên | 20.000.001 đồng, đã đủ điều kiện | Giám đốc, FROM_20M |
| Ngoài phạm vi do chứng từ | 20.000.000 đồng, chứng từ thiếu | Bổ sung trước, chưa có cấp |
| Ngoài phạm vi do số tiền | 19.500.000,5 đồng | Không hợp lệ, không làm tròn, chưa có cấp |
| Chưa đủ căn cứ | Số tiền hợp lệ, chứng từ chưa xác nhận | Làm rõ, chưa có cấp |

Các mã lý do chỉ được kỳ vọng nếu thiết kế giữ output clause đó. Các ca ngoài phạm vi không được điền sẵn giám đốc.

### Đối chiếu Bài 4

A chứng minh cách hiển thị/mô phỏng trong prototype. Chưa chứng minh công việc thật đến đúng nơi.

B là bằng chứng tác động phân công sai trong phần thực thi đã quan sát. Cần giữ đầu vào, đầu ra bảng, rule/phiên bản và ánh xạ để biết sai ở đâu. Tiêu chí sửa là kết quả đúng căn cứ và phân công đúng.

C cho thấy điều kiện chọn cấp không được giữ. Annotation đúng không làm hành vi đã chọn sớm trở thành đạt. Cần kiểm tra thời điểm chọn thật sự và cơ chế chặn.

D có khoảng trống truy xuất/ghi nhận phục vụ lần đầu. Cần xác minh nguồn lịch sử thay vì khẳng định mọi dữ liệu đã bị xóa. Chỉ có cấp mới không đủ tính sai cấp lần đầu.

E là tập đầu ra không nhất quán. Cần đối chiếu điều kiện đã khớp và mã lý do, đồng thời kiểm tra nơi dùng mã. Vai trò đúng không tự làm mã sai thành đúng.

### Đối chiếu Bài 5

Sai cấp là **1/5 = 20%**. Sửa về sau không xóa lỗi đầu.

Chờ trung bình trên ba phiếu đủ mốc là **(10 + 20 + 30)/3 = 20 phút**. Mẫu số khác vì một chỉ số xét phiếu đủ điều kiện đã phân công, chỉ số kia xét phiếu có khoảng chờ kết thúc tính được.

Báo một phiếu chưa bắt đầu với tuổi hàng đợi 40 phút và một phiếu đã bắt đầu thiếu mốc. Không gán bằng 0.

Phiếu thiếu chứng từ bị phân công là lỗi kiểm soát đầu vào riêng, không thuộc mẫu số sai cấp theo định nghĩa.

Một câu phù hợp:

> Trong mẫu, một trong năm phiếu đủ điều kiện sai cấp lần đầu; ba phiếu có đủ mốc chờ trung bình 20 phút, cùng một phiếu đang chờ tuổi 40 phút và một trường hợp thiếu mốc bắt đầu.

Chưa có SLA, nên không kết luận đạt hoặc vi phạm cam kết thời gian.

## 14. Hoàn thiện từng rule như một nội dung có thể kiểm tra

Mỗi rule nên có điều kiện, đầu ra được định nghĩa, annotation có ích và các ví dụ liên kết. Khi thay đổi, xem lại cả mã lý do, thông báo, ca biên và nơi sử dụng kết quả.

Không dùng chú thích để che một điều kiện sai, dùng ví dụ thuận lợi để bỏ trường hợp biên hoặc dùng kết quả hiển thị thay bằng chứng thực hiện. Ba phần cần nhất quán nhưng có chức năng riêng.

Cách tổ chức này giúp người nghiệp vụ hiểu nghĩa, nhóm triển khai biết hợp đồng đầu ra và người kiểm chứng có dữ liệu cụ thể để đối chiếu từng quy tắc.
