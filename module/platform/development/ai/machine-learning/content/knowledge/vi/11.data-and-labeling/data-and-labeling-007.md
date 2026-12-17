# Kiểm tra dữ liệu trùng, thực thể trùng và quan hệ giữa các bản ghi

## Vì sao phải kiểm tra quan hệ giữa bản ghi trước khi học máy?

Trong **AI_MACHINE_LEARNING**, chúng ta chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; sau đó chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh các mô hình học máy cổ điển, phân tích sai số và khả năng khái quát hóa. Một bước tưởng đơn giản nhưng ảnh hưởng trực tiếp đến mọi giai đoạn sau là xác định: **hai hàng dữ liệu có phải hai sự kiện khác nhau, hai cách ghi của cùng một sự kiện, hay hai bản ghi nói về cùng một thực thể?**

Ví dụ, một khách hàng xuất hiện trong hệ thống CRM là “Nguyễn An”, trong hệ thống chăm sóc là “NGUYỄN AN” và trong dữ liệu giao hàng là “Nguyen An”. Nếu coi cả ba là ba người độc lập, ta có thể đếm sai lượng khách, gán nhãn sai, đánh giá sai mô hình và vô tình đưa cùng một người vào cả tập train lẫn test. Ngược lại, nếu gộp hai người chỉ vì tên giống nhau, hệ thống có thể gán nhầm giao dịch hoặc chia sẻ nhầm thông tin.

Bài học này hướng dẫn cách **phân loại trùng lặp**, **đối soát thực thể** (*entity resolution/record linkage*), kiểm tra **quan hệ giữa bản ghi** và biến kết quả kiểm tra thành dữ liệu đáng tin cậy cho quy trình gán nhãn và huấn luyện.

**Sau bài học, bạn có thể:**

1. Phân biệt bản ghi trùng hoàn toàn, bản ghi gần trùng, thực thể trùng và các sự kiện khác nhau của cùng một thực thể.
2. Thiết kế khóa nghiệp vụ, quy tắc chuẩn hóa và quy trình tìm **cặp ứng viên** trước khi quyết định gộp.
3. Giải thích lý do không nên gộp thực thể chỉ bằng một ngưỡng tương đồng tên hoặc một chuỗi liên kết bắc cầu.
4. Kiểm tra khóa ngoại, quan hệ một–nhiều/nhiều–nhiều, tính nhất quán theo thời gian và xung đột nhãn.
5. Xây quy trình làm sạch có thể truy vết, tránh rò rỉ dữ liệu giữa train, validation và test.
6. Sử dụng Python để kiểm tra một tập dữ liệu minh họa và thiết kế chỉ số đánh giá chất lượng đối soát.

## 1. Xác định đúng ba cấp độ: hàng dữ liệu, sự kiện và thực thể

Ba khái niệm thường bị nhầm:

| Cấp độ | Câu hỏi nhận diện | Ví dụ |
|---|---|---|
| **Bản ghi / hàng** (*record*) | Đây có phải hai lần lưu cùng dữ liệu không? | Hai hàng xuất từ CRM có cùng các trường nghiệp vụ |
| **Sự kiện** (*event/transaction*) | Hai hàng có mô tả **cùng một lần xảy ra** không? | Hai lần nhập cùng đơn hàng có mã gốc W88 |
| **Thực thể** (*entity*) | Hai bản ghi có nói về **cùng đối tượng ngoài đời** không? | Hồ sơ CRM và hồ sơ hỗ trợ thuộc cùng khách hàng |

Một khách hàng có thể có **nhiều đơn hàng hợp lệ**. Hai đơn hàng khác nhau **không phải dữ liệu trùng** dù cùng khách, cùng số tiền và cùng sản phẩm. Một đơn hàng có thể có hai **bản ghi nhập liệu trùng** nếu cùng sự kiện được đồng bộ hai lần. Hai hồ sơ khách hàng có thể mô tả cùng người mà vẫn chứa các thông tin **khác nhau, bổ sung cho nhau**.

### 1.1. Các tình huống thường gặp

| Tình huống | Phân loại sơ bộ | Xử lý thích hợp |
|---|---|---|
| Cùng một tệp được nhập hai lần, nội dung nghiệp vụ từng hàng giống nhau | Bản ghi trùng hoàn toàn | Xác minh nguồn và giữ một bản đại diện khi tổng hợp |
| Cùng mã đơn hàng gốc nhưng có hai hàng do hệ thống gửi lại sự kiện | Trùng sự kiện | Dùng khóa sự kiện có ngữ cảnh, loại việc đếm hai lần |
| Hai hồ sơ có cùng email và số điện thoại đã xác minh | Ứng viên thực thể trùng mạnh | Đối chiếu điều kiện nghiệp vụ và có thể liên kết về một mã thực thể |
| Hai người cùng tên và ngày sinh | Chưa đủ kết luận | Bổ sung bằng chứng; không tự động gộp |
| Một khách hàng mua hai lần với cùng số tiền | Hai sự kiện khác nhau | Giữ cả hai, cùng liên kết đến một khách hàng |
| Một hồ sơ khách đổi số điện thoại | Có thể là cùng thực thể qua thời gian | Lưu lịch sử thay đổi và xác minh nguồn, không coi số mới là người mới |
| Hóa đơn bị hủy rồi phát hành lại | Sự kiện có quan hệ phiên bản/thay thế | Giữ dấu vết hủy/thay thế, tránh đếm doanh thu hai lần |

**Định nghĩa “trùng” phải phụ thuộc mục tiêu.** Với bài toán đếm giao dịch, đơn vị cần khử trùng là **sự kiện thanh toán**. Với dự đoán khách hàng rời bỏ, đơn vị là **khách hàng tại thời điểm dự đoán**. Với phát hiện gian lận theo giao dịch, nhiều giao dịch của cùng người vẫn là **nhiều mẫu cần giữ**; chỉ cần quản lý quan hệ của chúng.

### 1.2. Khóa kỹ thuật không đồng nghĩa khóa nghiệp vụ

- **Khóa dòng** `record_id` xác định một hàng trong một hệ thống; hai hàng khác ID vẫn có thể trùng.
- **Khóa nguồn** `(source_system, source_record_id)` hỗ trợ chống nạp lặp cùng bản ghi nguồn.
- **Khóa nghiệp vụ** (*business key*) có thể xác định một sự kiện hoặc thực thể theo quy định, ví dụ `(source_system, external_order_id)` nếu hệ thống nguồn cam kết mã đơn duy nhất.
- **Khóa thực thể chuẩn** `canonical_entity_id` liên kết các hồ sơ được xác nhận cùng thực thể; không nên tự suy ra nó chỉ từ tên hiển thị.

Nếu mã đơn hàng có thể tái sử dụng theo năm hoặc chi nhánh, khóa phải bao gồm **năm/chi nhánh** tương ứng. Nếu hai hệ thống nguồn cùng sinh mã “W88”, hai mã này không tự động đại diện cùng đơn hàng. Một khóa có ích phải được chứng minh là **ổn định, đủ duy nhất trong phạm vi cần thiết và không bị tái sử dụng sai**.

## 2. Bốn hình thức trùng lặp phải kiểm tra riêng

### 2.1. Trùng hoàn toàn (*exact duplicate*)

Hai hàng giống nhau trên toàn bộ **các trường được chọn để đối chiếu**, sau khi xác định rõ quy tắc xử lý kiểu dữ liệu, khoảng trắng và giá trị thiếu.

Ví dụ:

```text
row_id=17, source="web", order_id="W88", amount=350000
row_id=42, source="web", order_id="W88", amount=350000
```

Hai hàng này không giống nhau ở `row_id`, nhưng trùng trên **bộ trường nghiệp vụ** `(source, order_id, amount)`. Đây là **dấu hiệu** trùng; kết luận chính thức còn phụ thuộc việc mã đơn W88 có được dùng một lần duy nhất trong nguồn web hay không.

Không so sánh các trường mang tính kỹ thuật như thời điểm nạp hoặc ID dòng rồi bỏ qua thực tế rằng một sự kiện đã được ghi hai lần. Ngược lại, không bỏ `event_time` hoặc `version` nếu chúng phân biệt hai sự kiện hoặc hai trạng thái lịch sử hợp lệ.

### 2.2. Gần trùng (*near duplicate*)

Các hàng mô tả nội dung rất giống nhau nhưng khác do viết tắt, dấu tiếng Việt, lỗi gõ, thứ tự từ hoặc định dạng:

- “Nguyễn Văn An” và “Nguyen Van An”.
- “12 Đường Số 5” và “12, Đ. số 5”.
- “090 123 4567” và “0901234567”.

**Giống cách viết chưa đủ để khẳng định cùng thực thể.** Tên, địa chỉ và số điện thoại có thể được chia sẻ; số điện thoại cũng có thể được tái sử dụng hoặc thay đổi. Cần xem bằng chứng trong **ngữ cảnh thời gian và nguồn dữ liệu**.

### 2.3. Thực thể trùng (*entity duplication*)

Hai bản ghi có ID khác nhau nhưng cùng mô tả một người, doanh nghiệp, thiết bị hoặc địa điểm. Bài toán tìm những liên kết này là **record linkage** (liên kết bản ghi), còn **entity resolution** thường bao gồm cả bước tạo các nhóm bản ghi tương ứng với từng thực thể và gán mã chuẩn.

Ví dụ hai hồ sơ có tên hiển thị khác nhau nhưng cùng mã khách hàng được nguồn có thẩm quyền xác nhận. Đây có thể là một thực thể dù không phải bản ghi trùng hoàn toàn. Sau khi gộp **quan hệ định danh**, các bản ghi nguồn vẫn có thể cần được giữ nguyên để truy vết.

### 2.4. Bản ghi có quan hệ nhưng **không trùng**

Nhiều quan hệ cần giữ là **khác loại** với “cùng thực thể”:

- Khách hàng **đặt** đơn hàng: một–nhiều.
- Một đơn hàng **chứa** nhiều dòng sản phẩm: một–nhiều.
- Nhân viên **tham gia** nhiều dự án, dự án có nhiều nhân viên: nhiều–nhiều.
- Hóa đơn B **thay thế** hóa đơn A: quan hệ phiên bản/cập nhật.
- Hai thiết bị **cùng thuộc** một nhà máy: có liên hệ và tương quan dữ liệu, nhưng **không phải cùng thiết bị**.

Nếu biến mọi quan hệ này thành liên kết “trùng thực thể”, ta sẽ làm hỏng cả dữ liệu lẫn nhãn.

## 3. Chuẩn hóa trước đối soát nhưng không làm mất bằng chứng

Chuẩn hóa (*normalization*) giúp so sánh các cách viết khác nhau. Tuy nhiên, **giá trị chuẩn hóa chỉ là đặc trưng đối soát**, không nhất thiết là định danh đáng tin cậy.

| Trường | Bước chuẩn hóa gợi ý | Điều cần tránh |
|---|---|---|
| Tên người | Unicode chuẩn, chuẩn hóa khoảng trắng, so sánh không phân biệt hoa/thường | Xóa dấu rồi coi mọi tên trùng nhau; tự động đổi thứ tự họ tên |
| Email | Loại khoảng trắng ngoài, chuẩn hóa miền theo quy tắc email | Gộp mọi hộp thư có dấu chấm/dấu cộng bằng quy tắc riêng của một nhà cung cấp |
| Số điện thoại | Phân tích theo quốc gia, tạo dạng quốc tế nhất quán khi có đủ vùng | Chỉ so vài chữ số cuối; giả định mọi số đều cùng mã quốc gia |
| Địa chỉ | Chuẩn hóa mã vùng, cấu trúc số nhà/đường/phường và các viết tắt có kiểm chứng | Gộp các căn hộ khác nhau chung một địa chỉ tòa nhà |
| Ngày, giờ | Phân biệt múi giờ, chuẩn thời điểm và định dạng | Coi cùng ngày nhưng khác múi giờ là cùng một thời điểm |
| Mã định danh | Loại ký tự định dạng không có ý nghĩa nếu có quy tắc rõ | Làm mất chữ số 0 ở đầu, dấu kiểm tra hoặc phạm vi phát hành |

**Không ghi đè dữ liệu gốc.** Lưu riêng `raw_value`, `normalized_value`, phiên bản quy tắc chuẩn hóa, nguồn và thời điểm nạp. Một thay đổi trong quy tắc sau này có thể làm kết quả ghép khác đi; dữ liệu gốc giúp giải thích và tái lập.

Với tiếng Việt, không nên mặc nhiên xóa toàn bộ dấu: “An” và “Ân” có thể là hai người khác nhau. Có thể tạo một **khóa tìm ứng viên ít dấu** như một tín hiệu phụ, nhưng khi quyết định gộp cần bằng chứng khác.

**Giá trị thiếu không phải một giá trị chung để ghép.** Hai bản ghi đều thiếu email không có nghĩa có cùng email; không tạo nhóm “thực thể trùng” từ `NULL = NULL` theo nghĩa định danh.

### 3.1. Dữ liệu định danh cần kiểm soát quyền truy cập

Email, số điện thoại, địa chỉ và các mã nhận diện cá nhân có thể là dữ liệu nhạy cảm. Chỉ truy cập các trường cần thiết, ghi nhật ký quyết định mà không sao chép thông tin nhận dạng thô vào log rộng quyền. Một chuỗi băm thông thường của email/số điện thoại **không bảo đảm ẩn danh**, vì miền giá trị dễ đoán có thể bị dò. Nếu đối soát bảo mật cần dùng thiết kế được phê duyệt, chẳng hạn HMAC với khóa được quản lý, hạn chế quyền truy cập và quy tắc lưu giữ rõ ràng.

## 4. Quy trình entity resolution: ứng viên → bằng chứng → quyết định

Đối soát thực thể thường có năm bước:

1. **Xác định thực thể đích:** khách hàng, pháp nhân, sản phẩm hay thiết bị? Những thuộc tính nào có thể thay đổi theo thời gian?
2. **Chuẩn hóa và kiểm tra chất lượng:** kiểu dữ liệu, trường trống, mã bất hợp lệ, ID trùng trong một nguồn.
3. **Tạo cặp ứng viên** (*candidate generation/blocking*): chỉ so các bản ghi có chung tín hiệu đáng cân nhắc.
4. **Chấm bằng chứng và ra quyết định:** kết hợp nhiều tín hiệu phù hợp để phân loại `match / non-match / review`.
5. **Liên kết nhóm, lưu lịch sử và đánh giá:** tạo mã thực thể chuẩn có thể truy vết, theo dõi quyết định gộp/tách và ảnh hưởng đến dữ liệu downstream.

### 4.1. Blocking: giảm số cặp phải so

Nếu có \(n\) bản ghi, so mọi cặp cần \(\binom n2=n(n-1)/2\) phép so sánh. Với 100.000 bản ghi, đó là gần **5 tỷ cặp**, thường không thực tế.

**Blocking** tạo các nhóm ứng viên theo tín hiệu: email đã chuẩn hóa, số điện thoại đáng tin cậy, mã tổ chức, tổ hợp tên gần đúng và tỉnh/thành, v.v. Chỉ các cặp trong cùng block được so kỹ.

| Cách tạo ứng viên | Ưu điểm | Rủi ro |
|---|---|---|
| Trùng email không rỗng | Giảm mạnh số cặp; dễ giải thích | Email dùng chung, tài khoản gia đình, địa chỉ thay đổi |
| Trùng số điện thoại đã chuẩn hóa | Hữu ích với dữ liệu CRM | Số được tái sử dụng, số công ty/tổng đài |
| Cùng mã pháp nhân được xác minh | Thường là tín hiệu mạnh | Cần kiểm tra phạm vi và độ tin cậy của mã |
| Cùng khu vực và tên gần đúng | Tìm được bản ghi thiếu email/điện thoại | Bỏ sót người chuyển nơi ở; sinh nhiều cặp cùng tên |
| Nhiều chiến lược blocking song song | Tăng cơ hội tìm đủ cặp thật | Phải khử trùng các cặp ứng viên |

Một cách dùng là lấy **hợp** các cặp đến từ nhiều block. Tuy nhiên, nếu hai bản ghi thật sự cùng người mà không chia sẻ bất kỳ khóa blocking nào, cặp ấy bị **bỏ sót từ đầu**. Vì vậy cần đánh giá **candidate recall**: bao nhiêu liên kết thật được bước tạo ứng viên giữ lại.

### 4.2. So sánh nhiều tín hiệu

Với cặp hồ sơ \(r_i,r_j\), có thể tạo vector đặc trưng:

\[
f(r_i,r_j)=
(\text{email\_equal},\text{phone\_equal},
\text{name\_similarity},\text{address\_similarity},
\text{verified\_id\_conflict},\ldots).
\]

Một số phép đo hay dùng:

- **So khớp chính xác** sau chuẩn hóa cho mã được xác minh.
- **Khoảng cách chỉnh sửa** (*edit distance*) hoặc điểm giống chuỗi tên/địa chỉ; phù hợp để tìm **ứng viên**, không tự chứng minh danh tính.
- **Jaccard similarity** trên tập token: \(J(A,B)=|A\cap B|/|A\cup B|\) khi hợp không rỗng.
- **Tín hiệu thời gian:** hai hồ sơ có thể cùng người qua hai thời kỳ nhưng thuộc tính đã thay đổi.
- **Bằng chứng xung đột:** hai mã định danh duy nhất đã xác minh khác nhau có thể là dấu hiệu *cannot-link*, tùy chính sách dữ liệu.

Có thể dùng quy tắc nghiệp vụ, mô hình phân loại theo cặp hoặc record-linkage xác suất để tính điểm. Ví dụ minh họa:

```text
match:      Hai định danh độc lập đã xác minh trùng, không có xung đột cứng.
review:     Có một tín hiệu mạnh nhưng trường khác thiếu/khác/không tin cậy.
non-match:  Có bằng chứng phủ định đáng tin hoặc không có tín hiệu đủ mạnh.
```

Đây là **mẫu chính sách minh họa**, không phải quy tắc áp dụng chung. Ngưỡng và điều kiện phải dựa trên chất lượng nguồn, chi phí gộp nhầm và dữ liệu đối chiếu được gán nhãn.

### 4.3. False merge và false split

| Loại lỗi | Điều xảy ra | Hậu quả |
|---|---|---|
| **False merge** (*gộp nhầm*) | Hai người/thiết bị khác nhau bị gộp làm một | Lộ dữ liệu, gán sai nhãn, sai tổng tiền, sai quyết định |
| **False split** (*tách nhầm*) | Một thực thể bị giữ thành nhiều ID độc lập | Đếm dư khách, thiếu lịch sử, rò rỉ train–test, đo sai hiệu quả |

Trong một số hệ thống, **false merge có chi phí rất cao** (ví dụ hồ sơ cá nhân). Khi đó nên chọn ngưỡng gộp tự động nghiêm ngặt, chuyển trường hợp không rõ vào hàng chờ xác minh và ưu tiên khả năng hoàn tác gộp.

### 4.4. Điểm ghép cặp không luôn có tính bắc cầu

Giả sử:

- A rất giống B vì cùng số điện thoại.
- B rất giống C vì cùng tên và địa chỉ.
- A và C có **hai mã định danh đã xác minh khác nhau**.

Nếu ta nối mọi cặp có điểm trên ngưỡng rồi lấy **thành phần liên thông**, A–B và B–C sẽ làm A/B/C bị gộp thành **một thực thể**, dù A và C có bằng chứng mâu thuẫn. Đây là hiệu ứng **chain merge**.

Quan hệ “là cùng thực thể” về mặt logic phải **tương đương** (phản xạ, đối xứng, bắc cầu); nhưng **bằng chứng ghép cặp dự đoán** có thể sai và không có tính bắc cầu. Vì vậy không được thay một phép suy luận định danh đúng bằng việc đóng bắc cầu mù quáng các dự đoán cặp.

Khi tạo cụm thực thể, cần áp dụng các quy tắc **cannot-link**, kiểm tra mức độ nhất quán của cụm, ưu tiên nguồn được xác minh và có thể yêu cầu người kiểm tra. Một thay đổi ghép hoặc tách phải cập nhật bảng liên kết và dữ liệu tổng hợp theo quy trình có phiên bản.

## 5. Ví dụ nghiệp vụ: hồ sơ khách hàng và đơn hàng

Giả sử hệ thống thương mại điện tử có các hồ sơ **minh họa** sau. Tên miền `example.org` và số điện thoại được dùng chỉ để học tập, không phải thông tin khách hàng thật.

| Hồ sơ | Tên hiển thị | Email | Số điện thoại |
|---|---|---|---|
| R101 | Nguyễn An | an.nguyen@example.org | 090 123 4567 |
| R102 | NGUYỄN AN | AN.NGUYEN@example.org | 0901234567 |
| R103 | Nguyen An | *(thiếu)* | 0901234567 |
| R104 | Nguyễn Ân | an2@example.org | 0909999999 |
| R105 | Nguyễn An | an.nguyen@example.org | 0912345678 |

**Phân tích bước đầu:**

- R101–R102 có email và điện thoại giống nhau sau chuẩn hóa. Đây là **ứng viên ghép rất mạnh**, nhưng muốn xác nhận danh tính còn cần biết các trường đã được xác minh và có bị dùng chung hay không.
- R103 cùng số điện thoại với R101/R102 nhưng thiếu email; tên bỏ dấu cũng gần giống. Đây là **trường hợp cần kiểm tra thêm**, không tự gộp.
- R104 có tên gần giống nhưng email và số điện thoại khác; **không có bằng chứng đủ mạnh để gộp**.
- R105 cùng email với R101 nhưng điện thoại khác. Có thể là khách đổi số, hồ sơ thiếu cập nhật hoặc email dùng chung; cần xem lịch sử và nguồn. **Không tự coi khác số điện thoại là chắc chắn khác người.**

Đến đây ta mới có **cặp ứng viên và mức tin cậy**, chưa mặc nhiên có bảng định danh cuối cùng. Nếu một nhân viên xác minh R101=R102 theo quy trình, hai mã nguồn được liên kết với một `canonical_customer_id`, nhưng vẫn giữ hai hồ sơ gốc để audit.

### 5.1. Trùng sự kiện khác trùng khách hàng

Cho ba bản ghi đơn hàng:

| Hàng sự kiện | Nguồn | Mã đơn từ nguồn | Khách hàng nguồn | Số tiền (VND) |
|---|---|---|---|---:|
| E1 | web | W88 | R101 | 350.000 |
| E2 | web | W88 | R102 | 350.000 |
| E3 | web | W89 | R102 | 350.000 |

Giả sử hệ thống `web` cam kết `external_order_id` là duy nhất cho **mỗi đơn hàng**, và E1/E2 mô tả cùng lần phát hành đơn W88 do đồng bộ trùng:

- **E1 và E2** là hai bản ghi của **cùng một sự kiện đơn W88**; sau kiểm tra có thể chỉ đếm **một lần**.
- **E3** là **đơn W89 khác**; phải giữ dù có cùng khách hàng và cùng số tiền.
- Chỉ khi **R101 và R102 đã được xác minh cùng thực thể**, ta mới có căn cứ liên kết các hồ sơ khách đến một ID chuẩn.

Không nên xóa vật lý E2 khỏi dữ liệu nguồn; thường nên ghi `duplicate_of=E1`, lý do, thời điểm, phiên bản quy tắc và kết quả hợp nhất theo chính sách. Nếu có hai sự kiện **cập nhật trạng thái** khác nhau của cùng đơn hàng, chúng có thể là **hai event hợp lệ**; lúc đó phải dùng `event_type/event_id/version`, không khử bằng mã đơn đơn thuần.

## 6. Kiểm tra quan hệ giữa các bản ghi

Một tập dữ liệu có thể **không trùng** nhưng vẫn sai do liên kết thiếu, xung đột hoặc không nhất quán.

### 6.1. Khóa ngoại và tính toàn vẹn tham chiếu

Nếu bảng `orders.customer_record_id` tham chiếu `customers.record_id`, mỗi giá trị không rỗng phải tồn tại trong bảng khách theo quy tắc nghiệp vụ.

\[
\forall o\in Orders,\quad
o.customer\_record\_id\in CustomerIDs
\quad\text{(nếu cột bắt buộc)}.
\]

Kiểm tra:

- **Orphan record:** đơn hàng trỏ tới mã khách không tồn tại.
- **Khóa không duy nhất:** cùng ID khách kỹ thuật xuất hiện nhiều dòng được cho là trạng thái hiện tại.
- **Quan hệ sai bội số:** một đơn hàng có nhiều “chủ sở hữu chính” dù quy tắc chỉ cho phép một.
- **Tham chiếu vòng sai ngữ nghĩa:** A thay thế B, B thay thế A, trong khi quan hệ thay thế phải không có chu trình.
- **Sai phạm vi nguồn:** ID `42` của nguồn CRM và ID `42` của nguồn web không nhất thiết là cùng người.

### 6.2. Bội số quan hệ và lỗi nhân bản sau join

Giả sử một khách hàng có 2 đơn, mỗi đơn có 3 dòng sản phẩm. Nếu nối:

```text
customers 1 --- n orders 1 --- n order_items
```

bảng kết quả có **6 hàng dòng sản phẩm**, không phải 6 khách hàng hay 6 đơn hàng. Nếu cộng tổng `orders.amount` sau khi join sang `order_items` mà không xử lý hạt dữ liệu, mỗi đơn có thể bị **đếm lặp 3 lần**.

Trước mỗi phép join, hãy ghi rõ **grain** (đơn vị một hàng) của cả hai bảng và khóa nối:

| Bảng | Một hàng biểu diễn | Khóa hợp lý |
|---|---|---|
| `customers` | Một hồ sơ khách tại một phiên bản hoặc snapshot được chỉ rõ | `(source, record_id, version)` hoặc khóa hiện hành duy nhất |
| `orders` | Một đơn hàng | `(source, order_id)` trong phạm vi đã xác minh |
| `order_items` | Một dòng hàng trong một đơn | `(source, order_id, line_id)` |
| `customer_entity_links` | Một liên kết hồ sơ–thực thể theo hiệu lực | `(source, record_id, valid_from)` |

Nếu muốn đếm **khách duy nhất**, hãy đếm mã thực thể đã xác minh theo phạm vi thời điểm. Nếu muốn đếm **đơn hợp lệ**, phải khử trùng theo định danh sự kiện. Không dùng `drop_duplicates()` tùy ý trên bảng join rồi hy vọng có đúng chỉ số.

### 6.3. Quan hệ và tính nhất quán theo thời gian

Thực thể thay đổi: khách đổi địa chỉ, thiết bị chuyển nhà máy, đơn đổi trạng thái. Có thể cần biểu diễn:

```text
record_id | canonical_entity_id | valid_from | valid_to | source
R101      | C001                | 2026-01-01 | 2026-06-01 | crm
R102      | C001                | 2026-06-01 | null       | support
```

Đây là ví dụ **khoảng hiệu lực nửa mở** `[valid_from, valid_to)`: một liên kết đúng từ đầu khoảng nhưng không còn hiệu lực tại thời điểm bằng `valid_to`. Cần thống nhất ý nghĩa ngày, múi giờ và liệu một quan hệ có được phép có nhiều phiên bản hiệu lực đồng thời.

Kiểm tra thêm:

- Thời điểm kết thúc phải **sau** thời điểm bắt đầu với khoảng không rỗng.
- Những phiên bản được quy định **không chồng lấp** thì không được cùng có hiệu lực.
- Sự kiện đặt hàng phải liên kết đúng **phiên bản nhận dạng có hiệu lực tại thời điểm giao dịch**, nếu bài toán yêu cầu quan hệ lịch sử.
- Không sử dụng một liên kết được xác minh **sau thời điểm dự đoán** như thể nó đã được biết từ trước khi tạo đặc trưng lịch sử.

Trong bài toán dự đoán, mỗi thuộc tính còn có thể cần hai mốc: **thời điểm hiệu lực ngoài đời** và **thời điểm hệ thống biết được thông tin** (*available_at*). Một liên kết đúng về mặt lịch sử nhưng chỉ được xác minh ở tương lai có thể gây **temporal leakage** nếu đưa vào dữ liệu tại thời điểm quá khứ.

## 7. Dữ liệu trùng làm sai gán nhãn và đánh giá mô hình như thế nào?

### 7.1. Nhãn phải gắn với đúng đơn vị dự đoán

Ví dụ muốn dự đoán “khách hàng có mua thêm trong 30 ngày tiếp theo không” tại thời điểm \(t\):

- **Một mẫu:** `(canonical_customer_id, prediction_at=t)`, theo quy tắc nhận dạng có sẵn tại t.
- **Đặc trưng:** hành vi và thông tin **đã có trước/đến t** theo thời điểm khả dụng.
- **Nhãn:** khách có ít nhất một giao dịch hợp lệ trong khoảng `(t,t+30 ngày]` theo định nghĩa nghiệp vụ.
- **Đơn vị đếm sự kiện:** đơn hàng **duy nhất**, không phải số hàng đồng bộ.

Nếu E1 và E2 là trùng sự kiện, đếm cả hai có thể làm tổng số đơn và doanh thu bị thổi phồng. Nếu R101/R102 cùng khách mà bị tách, hai hồ sơ có thể nhận nhãn mâu thuẫn (một hồ sơ có đơn, hồ sơ kia không) dù bài toán yêu cầu nhãn **cấp khách hàng**.

### 7.2. Xung đột nhãn: không sửa bằng bỏ phiếu mù quáng

Giả sử cùng một sự kiện được gán hai nhãn:

```text
event_id=W88, label="gian_lận", source=reviewer_A, labeled_at=2026-05-10
event_id=W88, label="không_gian_lận", source=reviewer_B, labeled_at=2026-05-11
```

Đây là **xung đột cần điều tra**, không phải bằng chứng tự động rằng bản ghi mới hơn đúng. Có thể cần kiểm tra hướng dẫn gán nhãn, bằng chứng, trình độ người gán, nguồn quyết định cuối cùng và khả năng nhãn thay đổi theo thời gian.

Các chính sách có thể áp dụng, tùy miền:

1. **Adjudication:** chuyên gia/nhóm thứ ba xem xét theo hướng dẫn và bằng chứng.
2. **Nguồn có thẩm quyền:** ưu tiên nhãn được xác minh qua quy trình nghiệp vụ được quy định trước.
3. **Mức độ tin cậy và trạng thái chưa chắc chắn:** giữ nhãn `unknown/review` nếu chưa đủ bằng chứng, thay vì ép thành 0 hoặc 1.
4. **Quản lý phiên bản nhãn:** lưu `label_definition_version`, `label_source`, `labeled_at` và kết luận sau cùng.

Đừng gộp nhãn “đã hủy”, “đã hoàn tiền” và “không mua” nếu chúng là các trạng thái nghiệp vụ khác nhau; phải mô tả đúng **biến mục tiêu** trước khi làm sạch.

### 7.3. Rò rỉ giữa train, validation và test

Một lỗi phổ biến:

```text
train: hồ sơ R101 của khách C001
test:  hồ sơ R102 của chính khách C001
```

Nếu các đặc trưng/nhãn của hai hồ sơ tương quan mạnh, mô hình có thể trông như **khái quát hóa tốt** dù thực chất đã thấy thông tin gần giống trong train. Trường hợp tương tự xuất hiện với ảnh trùng/near-duplicate, nhiều bản ghi từ cùng người bệnh, thiết bị hoặc một tài liệu có các bản sao.

Chọn chiến lược chia tập theo mục tiêu:

- **Khái quát sang thực thể mới:** dùng chia nhóm theo `canonical_entity_id`; toàn bộ bản ghi của một thực thể trong cùng một fold.
- **Dự đoán tương lai cho thực thể đã biết:** thường dùng chia theo **thời gian** và xây đặc trưng point-in-time; có thể có cùng thực thể ở các giai đoạn khác nhau nếu đúng tình huống triển khai.
- **Đánh giá trên vùng/nhà máy/tổ chức mới:** có thể cần chia nhóm ở **cấp cụm cao hơn**, vì nhiều thực thể khác nhau vẫn chia sẻ môi trường.
- **Học nhãn cấp sự kiện:** không để các bản ghi đồng bộ trùng sự kiện xuất hiện ở hai phía train/test.

**Thứ tự thao tác quan trọng:** xác định nhóm quan hệ và trùng lặp trước khi chia, nhưng không sử dụng thông tin **chỉ có sau thời điểm dự đoán** để tạo đặc trưng. Việc đối chiếu nhãn và thông tin tương lai trong quá trình kiểm tra chất lượng phải được tách khỏi thông tin mà mô hình sẽ được phép sử dụng khi triển khai.

## 8. Mã Python minh họa quy trình kiểm tra nhỏ

Đoạn mã dùng **thư viện chuẩn** và dữ liệu giả lập. Nó thực hiện:

1. Chuẩn hóa email, tên và số điện thoại ở mức đơn giản để tạo tín hiệu đối soát.
2. Dùng **blocking** theo email và số điện thoại không rỗng để lấy các cặp ứng viên.
3. Phân loại cặp bằng quy tắc minh họa: cùng email **và** số điện thoại là **ứng viên mạnh**, chỉ trùng một là **cần xem xét**.
4. Kiểm tra hai bản ghi của cùng một sự kiện dựa trên khóa nghiệp vụ được giả định có cam kết duy nhất.
5. Kiểm tra đơn hàng không có tham chiếu khách hàng hợp lệ.

**Quan trọng:** không tự động gộp thực thể từ kết quả của mã. Các giá trị chuẩn hóa minh họa **không thay thế** thư viện xử lý số điện thoại chuẩn quốc tế hoặc quy trình xác minh danh tính.

```python
from collections import defaultdict
from itertools import combinations
import re
import unicodedata


customers = [
    {"id": "R101", "name": "Nguyễn An",
     "email": "an.nguyen@example.org", "phone": "090 123 4567"},
    {"id": "R102", "name": "NGUYỄN AN",
     "email": "AN.NGUYEN@example.org", "phone": "0901234567"},
    {"id": "R103", "name": "Nguyen An",
     "email": "", "phone": "0901234567"},
    {"id": "R104", "name": "Nguyễn Ân",
     "email": "an2@example.org", "phone": "0909999999"},
    {"id": "R105", "name": "Nguyễn An",
     "email": "an.nguyen@example.org", "phone": "0912345678"},
]

orders = [
    {"row_id": "E1", "source": "web", "order_id": "W88",
     "customer_id": "R101", "amount": 350000},
    {"row_id": "E2", "source": "web", "order_id": "W88",
     "customer_id": "R102", "amount": 350000},
    {"row_id": "E3", "source": "web", "order_id": "W89",
     "customer_id": "R102", "amount": 350000},
]


def norm_name(value):
    # Giữ dấu tiếng Việt để không nhập nhằng An và Ân.
    return " ".join(
        unicodedata.normalize("NFKC", value or "").casefold().split()
    )


def norm_email(value):
    # Demo blocking: casefold toàn chuỗi là HEURISTIC, không là luật
    # đồng nhất mọi mailbox ngoài đời (email local-part có ngoại lệ).
    return (value or "").strip().casefold()


def norm_phone(value):
    # Chỉ đủ cho ví dụ cùng định dạng số nội địa; không thay E.164.
    return re.sub(r"\D", "", value or "")


by_id = {row["id"]: row for row in customers}
assert len(by_id) == len(customers), "Trùng record ID nguồn"

by_email = defaultdict(list)
by_phone = defaultdict(list)
for row in customers:
    email = norm_email(row["email"])
    phone = norm_phone(row["phone"])
    if email:
        by_email[email].append(row["id"])
    if phone:
        by_phone[phone].append(row["id"])

# Hợp các cặp có cùng email hoặc cùng điện thoại; không tạo
# block cho chuỗi rỗng, không sinh lại cặp đến từ hai block.
candidates = set()
for index in (by_email, by_phone):
    for group in index.values():
        candidates.update(combinations(sorted(group), 2))


def classify_pair(a, b):
    x, y = by_id[a], by_id[b]
    ex, ey = norm_email(x["email"]), norm_email(y["email"])
    px, py = norm_phone(x["phone"]), norm_phone(y["phone"])
    same_email = bool(ex and ey and ex == ey)
    same_phone = bool(px and py and px == py)

    if same_email and same_phone:
        return "strong_candidate"  # CHƯA là quyết định merge
    if same_email or same_phone:
        return "review"
    return "insufficient_evidence"


pair_results = {
    (a, b): classify_pair(a, b)
    for a, b in sorted(candidates)
}
assert pair_results[("R101", "R102")] == "strong_candidate"
assert pair_results[("R101", "R103")] == "review"
assert pair_results[("R101", "R105")] == "review"
assert norm_name("Nguyễn An") != norm_name("Nguyễn Ân")

# Giả định: trong nguồn web, order_id là khóa DUY NHẤT của một đơn.
by_order_key = defaultdict(list)
for row in orders:
    by_order_key[(row["source"], row["order_id"])].append(row)

repeated_events = {
    key: [row["row_id"] for row in group]
    for key, group in by_order_key.items()
    if len(group) > 1
}
assert repeated_events == {("web", "W88"): ["E1", "E2"]}
assert ("web", "W89") not in repeated_events  # Đơn khác vẫn được giữ

orphan_orders = [
    row["row_id"] for row in orders
    if row["customer_id"] not in by_id
]
assert orphan_orders == []

print("Cặp ứng viên và trạng thái đối soát:")
for pair, status in pair_results.items():
    print(pair, "=>", status)
print("Sự kiện có nhiều bản ghi:", repeated_events)
print("Đơn không có hồ sơ khách tham chiếu:", orphan_orders)
```

### 8.1. Những gì mã làm được và chưa làm được

Mã **không** kiểm tra được:

- Email/số điện thoại đã được xác minh, có bị dùng chung hoặc tái sử dụng không.
- Tên viết không dấu có phải cùng người hay không.
- Một cặp có đủ bằng chứng nghiệp vụ để **xác nhận định danh** không.
- Quan hệ giữa mã nguồn và mã thực thể chuẩn theo thời gian.
- Nhãn và thông tin nào có thể sử dụng **tại thời điểm dự đoán**.

Đây là lý do một kết quả `strong_candidate` chưa được tự biến thành `canonical_entity_id`. Quy trình thực tế phải bổ sung kiểm chứng, theo dõi quyết định và đánh giá trên các cặp đã được xác minh.

## 9. Thiết kế bảng liên kết và khả năng truy vết

Một hệ thống có thể lưu dữ liệu theo **nhiều lớp**:

1. **Raw:** bản ghi nguồn bất biến với `source_system`, `source_record_id`, `ingested_at`.
2. **Normalized:** các trường chuẩn hóa, chất lượng trường, phiên bản chuẩn hóa.
3. **Candidate pairs:** cặp ứng viên, tín hiệu ghép, mô hình/quy tắc, điểm và phiên bản.
4. **Decisions:** quyết định `match / non_match / review`, lý do, nguồn xác minh, người hoặc hệ thống đưa quyết định, thời điểm.
5. **Entity links:** hồ sơ thuộc thực thể nào, khoảng hiệu lực và trạng thái xác nhận.
6. **Curated / modeling:** bảng mẫu cho từng mục tiêu học máy; có chỉ rõ grain, nhãn, thời điểm và phiên bản dữ liệu.

Một sơ đồ quan hệ đơn giản:

```mermaid
flowchart LR
    R["Bản ghi nguồn"] --> N["Chuẩn hóa và kiểm tra"]
    N --> P["Cặp ứng viên"]
    P --> D["Quyết định có bằng chứng"]
    D --> L["Bảng liên kết hồ sơ–thực thể"]
    L --> M["Mẫu gán nhãn / dữ liệu mô hình"]
    R --> M
```

Ví dụ dữ liệu quyết định:

```text
left_id | right_id | decision | reason             | verified_at
R101    | R102     | match    | verified_two_keys  | 2026-05-01
R101    | R103     | review   | phone_only         | 2026-05-02
R101    | R105     | review   | email_phone_conflict| 2026-05-02
```

Trong ứng dụng thực tế, nên bổ sung `rule_version`, `source_version`, `effective_from/to` và trạng thái phê duyệt. Các trường quyết định ở ví dụ là **giả định để minh họa cấu trúc**, không được coi là kết quả kiểm chứng của khách hàng thật.

**Đừng cập nhật bằng cách xóa dấu vết:** khi tách một cụm gộp nhầm, phải biết những hồ sơ nào đã gộp, quyết định nào gây ra việc gộp, những bảng dẫn xuất nào đã bị ảnh hưởng và cần tính lại.

## 10. Đo lường chất lượng đối soát và kiểm tra dữ liệu

### 10.1. Các chỉ số riêng cho từng giai đoạn

| Giai đoạn | Chỉ số | Ý nghĩa |
|---|---|---|
| Nạp dữ liệu | Tỷ lệ `(source, source_record_id)` trùng | Có nạp lại cùng một hàng nguồn không? |
| Chất lượng khóa | Tỷ lệ thiếu email/phone/mã xác minh | Khả năng tìm liên kết bằng từng tín hiệu |
| Blocking | **Candidate recall** | Bao nhiêu cặp cùng thực thể thật được giữ trong tập ứng viên? |
| Pair matching | Precision, recall, F1 trên cặp đã gán nhãn | Bộ phân loại ghép cặp sai ở đâu? |
| Clustering | Đánh giá cụm theo cặp hoặc các chỉ số cụm thích hợp | Các nhóm hồ sơ có bị gộp/tách nhầm? |
| Sự kiện | Tỷ lệ bản ghi sự kiện trùng được xác minh | Doanh thu, tần suất, nhãn có bị đếm dư? |
| Quan hệ | Tỷ lệ khóa ngoại mồ côi / phiên bản chồng lấp | Liên kết bản ghi có toàn vẹn không? |
| Downstream | Chênh lệch chỉ số train/test và theo nhóm | Đối soát ảnh hưởng chất lượng mô hình thế nào? |

Trên tập cặp có nhãn thật, đặt:

\[
\mathrm{Precision}=\frac{TP}{TP+FP},\qquad
\mathrm{Recall}=\frac{TP}{TP+FN},\qquad
F_1=\frac{2PR}{P+R}.
\]

Trong đó:

- `TP`: cặp cùng thực thể được dự đoán cùng.
- `FP`: cặp khác thực thể bị dự đoán cùng (**false merge ở cấp cặp**).
- `FN`: cặp cùng thực thể bị dự đoán khác (**false split ở cấp cặp**).

**Ví dụ:** bộ đánh giá có 40 cặp cùng thực thể và 60 cặp khác. Hệ thống xác nhận 35 cặp đúng nhưng gộp nhầm 5 cặp khác, bỏ sót 5 cặp thật:

\[
P=\frac{35}{35+5}=87{,}5\%,\quad
R=\frac{35}{35+5}=87{,}5\%,\quad
F_1=87{,}5\%.
\]

Chỉ số này chỉ đúng với **tập cặp được đánh giá**. Nếu tập được chọn từ những cặp “dễ” do blocking đề xuất, precision/recall có thể **không đại diện** cho toàn bộ quần thể các cặp. Cần đánh giá riêng khả năng blocking bỏ sót liên kết thật, các nhóm khó, những trường hợp thiếu thông tin và **sai số ở cấp cụm**.

### 10.2. Đánh giá nên có những phân nhóm nào?

- Khác nguồn / cùng nguồn.
- Có thông tin định danh xác minh / chỉ có trường tự khai.
- Tên có dấu, không dấu, tên phổ biến, tên đổi theo thời gian.
- Email/số điện thoại thiếu, thay đổi hoặc dùng chung.
- Thực thể mới, dữ liệu ngoài giai đoạn huấn luyện.
- Cụm có nhiều bản ghi, liên kết yếu và xung đột không thể gộp.

Nên có một **bộ nhãn chuẩn độc lập** (*gold set*) được adjudicate và tách khỏi dữ liệu dùng chỉnh quy tắc/huấn luyện mô hình ghép. Nếu cùng tập được dùng chọn ngưỡng và báo chất lượng cuối, kết quả có thể quá lạc quan.

### 10.3. Quy trình kiểm tra trước khi đưa dữ liệu vào mô hình

1. Chốt **đơn vị mỗi hàng** và các khóa cần duy nhất.
2. Đếm trùng nguồn, trùng khóa nghiệp vụ, tỷ lệ thiếu và giá trị bất hợp lệ.
3. Kiểm tra tính nhất quán của các **quan hệ** và các phiên bản theo thời gian.
4. Tạo cặp ứng viên; đo khả năng bao phủ và tỷ lệ cần duyệt thủ công.
5. Xác nhận việc gộp/tách theo chính sách và ghi vết có thể hoàn tác.
6. Tính lại nhãn và đặc trưng dựa trên **định danh/sự kiện đã được xác nhận**.
7. Chia train/validation/test phù hợp đơn vị khái quát hóa và thời gian; phát hiện bản sao xuyên tập.
8. Kiểm tra chỉ số dự đoán, phân bố lớp, nhóm hiếm và các thay đổi do đối soát gây ra.

## 11. Bài tập thực hành

**Bài 1 — Phân biệt cấp độ.** Một khách hàng đặt hai đơn khác mã nhưng cùng tổng tiền 500.000 VND trong cùng ngày. Một hệ thống khác đồng bộ lại một trong hai đơn tạo thêm một hàng. Có bao nhiêu **đơn hàng thật** và bao nhiêu **bản ghi đơn hàng**, nếu chỉ một đơn bị nạp thêm đúng một bản sao? Vì sao không được khử theo `(customer_id, amount, date)`?

**Bài 2 — Đối soát hồ sơ.** Với R101–R105 ở mục 5, hãy liệt kê các cặp có chung email không rỗng và các cặp có chung điện thoại không rỗng sau chuẩn hóa. Cặp nào là ứng viên mạnh theo quy tắc minh họa của mã? Cặp nào cần xem xét thêm?

**Bài 3 — Trùng khóa và thời gian.** Nguồn A cam kết mã đơn `order_id` duy nhất **trong từng năm**. Hai hàng có cùng mã 778 nhưng phát sinh năm 2025 và 2026. Có nên gộp không? Hãy đề xuất khóa sự kiện đầy đủ hơn.

**Bài 4 — Chain merge.** Mô hình báo A–B là match và B–C là match, nhưng A và C có hai mã định danh độc lập, đã xác minh, được chính sách xác định là không thể cùng một người. Vì sao lấy thành phần liên thông của đồ thị match có thể sai? Hướng xử lý an toàn là gì?

**Bài 5 — Join và bội số.** Bảng `orders` có 2 đơn, mỗi đơn có 3 dòng sản phẩm. Mỗi đơn có tổng tiền 200.000 VND. Sau khi join với `order_items`, nếu cộng `orders.amount` trực tiếp trên 6 hàng, bạn nhận bao nhiêu? Tổng tiền đơn đúng là bao nhiêu?

**Bài 6 — Kiểm tra rò rỉ.** Train chứa hồ sơ R101, test chứa hồ sơ R102 được xác minh cùng khách hàng. Nếu mục tiêu đánh giá là **khái quát sang khách hàng mới**, cần thay đổi cách chia như thế nào? Nếu mục tiêu là dự báo hành vi trong tháng tiếp theo cho **khách hàng cũ**, có nhất thiết phải cấm cùng khách xuất hiện ở hai giai đoạn không?

**Bài 7 — Xung đột nhãn.** Hai người gán nhãn cùng đơn W88 khác nhau. Hãy đề xuất tối thiểu bốn trường metadata cần lưu để điều tra, và một quy trình kết luận không làm mất bằng chứng.

**Bài 8 — Chỉ số matching.** Trên một tập cặp đã được adjudicate, hệ thống phát hiện đúng 72 cặp cùng người, gộp sai 8 cặp khác người và bỏ sót 18 cặp cùng người. Tính precision, recall và F1 của quyết định match. Vì sao kết quả vẫn chưa đủ để kết luận hệ thống tốt trên toàn bộ dữ liệu?

**Bài 9 — Quyết định theo thời điểm.** Một hồ sơ thiếu email tại ngày dự đoán 01/05; ngày 10/05 mới được xác minh trùng với hồ sơ khác. Nếu đang đánh giá dự báo cần mô phỏng chính xác thông tin khả dụng ngày 01/05, có thể dùng liên kết xác minh ngày 10/05 làm đặc trưng tại ngày 01/05 không?

<details>
<summary>Gợi ý đáp án — mở sau khi tự giải</summary>

1. Có **2 đơn thật** và **3 bản ghi sự kiện**. Khách hàng có thể mua hai lần cùng số tiền và ngày; gộp theo bộ ba này sẽ xóa nhầm một đơn hợp lệ. Cần khóa sự kiện đúng nghiệp vụ.
2. Email chung: R101–R102, R101–R105 và R102–R105. Điện thoại chung: R101–R102, R101–R103 và R102–R103. Cặp R101–R102 cùng cả hai tín hiệu nên là `strong_candidate`; các cặp chỉ chung một tín hiệu cần `review`. R104 không được tạo ứng viên bằng các khóa này.
3. Không gộp chỉ vì cùng mã 778 khi năm khác nhau. Khóa có thể là `(source_system, order_year, order_id)` nếu tính duy nhất theo năm là quy tắc chính thức; bổ sung chi nhánh nếu mã được cấp riêng theo chi nhánh.
4. Dự đoán match ở cấp cặp có thể sai; đóng bắc cầu sẽ gộp A/B/C và vi phạm `cannot-link(A,C)`. Cần kiểm tra xung đột toàn cụm, xác minh liên kết yếu và không tự động gộp khi chưa giải quyết mâu thuẫn.
5. Tổng sau join bị nhân ba: \(2\times3\times200.000=1.200.000\) VND. Tổng đúng ở cấp **đơn** là \(2\times200.000=400.000\) VND. Phải tổng hợp theo grain phù hợp.
6. Muốn kiểm tra trên khách hàng mới, dùng **group split** theo mã khách đã xác minh để R101 và R102 cùng một phía. Muốn dự đoán tương lai cho khách cũ, có thể chia theo **thời gian**, cho cùng khách xuất hiện ở các giai đoạn khác nhau nhưng phải bảo đảm đặc trưng/nhãn chỉ dùng thông tin được phép tại mỗi thời điểm.
7. Ví dụ `label_value`, `label_source/reviewer_id`, `label_definition_version`, `labeled_at`, bằng chứng và trạng thái adjudication. Giữ cả hai nhãn nguồn, chuyển ca xung đột tới người xác minh và chỉ công bố nhãn cuối có lý do/phiên bản.
8. \(P=72/(72+8)=0{,}90\); \(R=72/(72+18)=0{,}80\); \(F_1=2(0{,}9)(0{,}8)/(0{,}9+0{,}8)\approx0{,}8471\) hay **84,7%**. Cần xem cách lấy mẫu cặp, candidate recall, các nhóm khó và mức gộp sai ở **cấp cụm**.
9. **Không.** Nếu liên kết chỉ khả dụng từ 10/05, dùng nó để tạo đặc trưng cho dự đoán 01/05 là rò rỉ thời gian. Có thể dùng thông tin xác minh sau đó cho một số mục đích kiểm toán/đối chiếu nhãn, nhưng phải tách khỏi đặc trưng có sẵn ở 01/05.

</details>

## 12. Tổng kết

**Kiểm tra dữ liệu trùng không chỉ là xóa những hàng giống nhau.** Ta cần phân biệt **bản ghi**, **sự kiện** và **thực thể**, rồi xác định quan hệ đúng giữa chúng. Khử trùng sự kiện phục vụ việc đếm và tạo nhãn đúng; entity resolution phục vụ định danh đối tượng; kiểm tra khóa ngoại, bội số và hiệu lực thời gian bảo đảm quan hệ giữa các bảng có ý nghĩa.

Một quy trình tin cậy gồm chuẩn hóa có truy vết, tạo cặp ứng viên, kết hợp bằng chứng, xác minh các trường hợp khó, tránh gộp bắc cầu sai, giữ dữ liệu nguồn và quản lý phiên bản quyết định. Sau đó phải đánh giá chất lượng đối soát bằng cả **precision/recall ở cấp cặp, chất lượng cụm và tác động downstream**.

Đối với học máy, điều quan trọng nhất là **đơn vị dự đoán, quan hệ thực thể, thời điểm thông tin khả dụng và cách chia dữ liệu** phải phù hợp với tình huống triển khai. Một mô hình học tốt từ dữ liệu bị trùng, gộp nhầm hoặc rò rỉ giữa các tập vẫn có thể có chỉ số test đẹp nhưng khái quát hóa kém ngoài thực tế.
