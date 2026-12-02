# Xử lý yêu cầu mơ hồ, thiếu thông tin và giả định chưa được xác nhận

Một yêu cầu như **“Người học phải đăng ký lớp nhanh, không bị trùng và chỉ đăng ký khi còn chỗ”** có vẻ đủ rõ để bắt đầu lập trình. Tuy nhiên, nó chưa cho biết thế nào là *nhanh*, một người đăng ký nhiều lần có bị xem là *trùng* hay không, chỗ trống được tính ở thời điểm nào, hay chuyện gì xảy ra khi hai người cùng giành chỗ cuối cùng.

Nếu tự điền những khoảng trống bằng suy đoán, người lập trình có thể tạo ra chương trình hoạt động đúng theo cách hiểu của mình nhưng **sai so với nhu cầu thực tế**. Đây là một rủi ro cơ bản của phát triển phần mềm: sai ngay từ phát biểu bài toán, trước cả khi thuật toán được viết.

Bài học thuộc chương **Bài toán và đặc tả** trong **COMPUTER_SCIENCE_FUNDAMENTALS**. Ta sẽ sử dụng tư duy tính toán, logic, biểu diễn thông tin, thuật toán và cấu trúc dữ liệu để nhận diện điểm chưa rõ, thu thập bằng chứng, quản lý giả định và chuyển yêu cầu thành đặc tả có thể kiểm chứng. Các ví dụ kết nối cách chương trình thực sự vận hành cùng hệ điều hành, mạng và cơ sở dữ liệu.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt yêu cầu **mơ hồ**, yêu cầu **thiếu thông tin**, yêu cầu **mâu thuẫn** và **giả định chưa xác nhận**.
2. Phân rã phát biểu tự nhiên thành những quy tắc, dữ liệu, tình huống và giới hạn cụ thể.
3. Đặt câu hỏi làm rõ đúng trọng tâm, xác định người có quyền quyết định và lưu lại trạng thái của câu trả lời.
4. Viết đặc tả chức năng và phi chức năng có điều kiện đầu vào, đầu ra, trường hợp lỗi và tiêu chí chấp nhận.
5. Phân biệt dữ liệu **chưa biết** với dữ liệu **sai**, sử dụng logic ba trạng thái khi cần.
6. Thiết kế ví dụ kiểm thử cho trường hợp bình thường, biên, dữ liệu thiếu và truy cập đồng thời.
7. Giữ tính nhất quán giữa yêu cầu, thuật toán, API, cơ sở dữ liệu và kiểm thử khi yêu cầu thay đổi.

## 2. Một yêu cầu có thể không rõ theo nhiều cách

### 2.1. Mơ hồ (ambiguity)

**Mơ hồ** nghĩa là cùng một câu có từ hai cách hiểu hợp lý trở lên. Vấn đề chưa chắc thiếu dữ kiện; chính câu chữ có nhiều nghĩa.

Ví dụ:

> “Người dùng có thể xem lịch sử giao dịch gần đây.”

“Gần đây” là 7 ngày, 30 ngày hay 10 giao dịch gần nhất? “Xem” là trong ứng dụng hay được tải tệp? “Người dùng” là chủ tài khoản hay nhân viên hỗ trợ cũng có quyền?

Cần **xác định nghĩa được chấp nhận**, thay vì chọn một diễn giải ngẫu nhiên.

### 2.2. Thiếu thông tin (incompleteness)

**Thiếu thông tin** xảy ra khi vấn đề có những phần chưa được cung cấp, dù các câu đã có có thể hoàn toàn dễ hiểu.

Ví dụ:

> “Khi còn chỗ, người học được đăng ký.”

Ta chưa biết cách xác định quyền học, thời hạn đăng ký, hệ thống phải làm gì khi mạng gián đoạn, hoặc xử lý số chỗ còn lại trong hai yêu cầu đến đồng thời. Những điều này không nhất thiết là ý nghĩa của từ “còn chỗ”, mà là **các tình huống nghiệp vụ và kỹ thuật bị bỏ trống**.

### 2.3. Mâu thuẫn (inconsistency)

**Mâu thuẫn** là khi hai quy tắc không thể đồng thời thỏa mãn trong cùng điều kiện.

Ví dụ:

- Quy tắc A: “Không cho phép hủy đăng ký sau khi lớp bắt đầu.”
- Quy tắc B: “Người học có thể hủy đăng ký vào bất cứ lúc nào.”

Nếu “bất cứ lúc nào” bao gồm sau khi lớp bắt đầu và không có ngoại lệ, hai quy tắc xung đột. Cần xác định phạm vi, mức ưu tiên hoặc sửa quy tắc với người có thẩm quyền.

### 2.4. Giả định chưa được xác nhận (unverified assumption)

**Giả định** là điều ta tạm xem là đúng để tiếp tục phân tích hoặc thiết kế, nhưng chưa có xác nhận tương ứng.

Ví dụ:

> “Chắc mỗi tài khoản chỉ được giữ một chỗ trong mỗi lớp.”

Điều này có thể hợp lý, nhưng chưa chắc phù hợp nghiệp vụ: có thể có đăng ký thay người khác, lớp có nhiều ca hoặc quy tắc giữ chỗ tạm thời.

Giả định có thể cần thiết khi chưa tiếp cận được người quyết định. Vấn đề nằm ở việc **ẩn giả định trong mã nguồn như thể đó là yêu cầu đã được phê duyệt**.

### 2.5. So sánh nhanh

| Loại vấn đề | Dấu hiệu | Việc cần thực hiện |
| --- | --- | --- |
| **Mơ hồ** | Một câu có nhiều cách diễn giải | Nêu rõ các cách hiểu, xin chọn nghĩa |
| **Thiếu thông tin** | Không có quy tắc cho một trường hợp cần xử lý | Đặt câu hỏi và bổ sung trường hợp còn thiếu |
| **Mâu thuẫn** | Hai quy tắc cùng áp dụng nhưng yêu cầu kết quả đối nghịch | Xác định nguồn, mức ưu tiên và thống nhất một quy tắc |
| **Giả định chưa xác nhận** | Nhóm tự suy ra điều chưa được quyết định | Ghi rõ giả định, rủi ro, người xác nhận, hạn xử lý |
| **Không thể kiểm thử** | Dùng từ cảm tính như “nhanh”, “dễ”, “ổn định” | Định nghĩa phép đo, môi trường, ngưỡng chấp nhận |

Một phát biểu có thể mắc **nhiều loại vấn đề cùng lúc**. Ví dụ “đăng ký tức thì cho tất cả mọi người” vừa mơ hồ về “tức thì”, vừa thiếu thông tin về điều kiện đăng ký, vừa có thể mâu thuẫn với sức chứa lớp.

## 3. Nguồn gốc của sự mơ hồ

Mơ hồ xuất hiện ở cả ngôn ngữ tự nhiên và ranh giới giữa phần mềm với môi trường vận hành.

| Nguồn | Ví dụ chưa rõ | Câu hỏi làm rõ |
| --- | --- | --- |
| **Đối tượng và vai trò** | “Người dùng được xem điểm” | Người học, giảng viên, quản trị viên hay phụ huynh? |
| **Từ định lượng** | “Hầu hết yêu cầu xử lý nhanh” | Bao nhiêu phần trăm yêu cầu; nhanh là dưới bao nhiêu mili giây? |
| **Phạm vi** | “Không ai được sửa dữ liệu” | Không ai, kể cả quản trị viên và tiến trình sửa lỗi? |
| **Thời gian** | “Đóng đăng ký lúc 17:00” | Ngày nào, múi giờ nào, chính xác lúc 17:00 còn được đăng ký không? |
| **Đơn vị và kiểu dữ liệu** | “Dung lượng dưới 20” | 20 byte, MB, MiB hay 20 bản ghi? |
| **Quy tắc mặc định** | “Nếu không nhập tuổi thì xem là đủ tuổi” | Thiếu dữ liệu có được coi là thỏa điều kiện hay phải xác minh? |
| **Ngoại lệ** | “Gửi thông báo khi hoàn tất” | Nếu gửi lỗi, giao dịch vẫn thành công hay bị hoàn tác? |
| **Trùng lặp** | “Chỉ lưu mỗi bản ghi một lần” | Trùng theo mã, theo nội dung hay theo sự kiện gốc? |
| **Truy cập đồng thời** | “Nếu còn một chỗ thì được nhận” | Hai yêu cầu đến đồng thời được xử lý thế nào? |
| **Hiệu năng** | “Hệ thống phục vụ nhiều người” | Bao nhiêu người dùng đồng thời, loại tải gì, trên phần cứng nào? |
| **Bảo mật và riêng tư** | “Chỉ người có quyền mới đọc được” | Ai cấp quyền, kiểm tra ở đâu, dữ liệu nào cần che? |
| **Tích hợp** | “Lấy điểm từ hệ thống khác” | Trả lời trễ, dữ liệu lỗi, ngắt mạng hoặc thay đổi API thì sao? |

Ngoài ra, một thuật ngữ có thể có ý nghĩa khác nhau giữa các nhóm: “khóa học” đối với người học là nội dung học, nhưng với cơ sở dữ liệu có thể là bản ghi chương trình, lớp mở theo kỳ hoặc lịch học cụ thể. Cần lập **bảng thuật ngữ** khi cách hiểu không thống nhất.

## 4. Tư duy tính toán giúp làm rõ yêu cầu như thế nào?

Tư duy tính toán không bắt đầu bằng cú pháp lập trình. Nó bắt đầu từ việc tìm cấu trúc trong một vấn đề chưa rõ.

### 4.1. Phân rã vấn đề (decomposition)

Tách một yêu cầu lớn thành các câu hỏi có thể quyết định độc lập.

Ví dụ: “Cho phép học viên đăng ký lớp.”

- **Đối tượng:** Ai được đăng ký? Tài khoản chưa xác thực có được dùng?
- **Dữ liệu đầu vào:** Mã học viên, mã lớp, quyền học, thời điểm.
- **Điều kiện:** Lớp còn mở, học viên đủ điều kiện, còn chỗ.
- **Kết quả:** Tạo bản ghi đăng ký và cập nhật chỗ còn lại.
- **Ngoại lệ:** Không tìm thấy lớp, hết chỗ, đăng ký lại, mất kết nối.
- **Yêu cầu hệ thống:** Tính nhất quán, giới hạn thời gian phản hồi, khả năng truy vết.

Đây là phân rã theo **quy tắc và trách nhiệm**, không chỉ chia thành các màn hình giao diện.

### 4.2. Nhận diện mẫu (pattern recognition)

Quan sát những câu hỏi lặp lại qua nhiều bài toán:

- Ai được phép thực hiện hành động?
- Đầu vào hợp lệ là gì?
- Trạng thái nào được phép chuyển sang trạng thái nào?
- Tác vụ có thể được gọi hai lần không?
- Khi có lỗi một phần, dữ liệu giữ trạng thái gì?
- Điều kiện biên được tính bao gồm hay không bao gồm?
- Hệ thống chứng minh kết quả đã xảy ra bằng cách nào?

Những mẫu này giúp dùng lại **danh sách câu hỏi kiểm tra**, không có nghĩa mọi hệ thống sẽ có cùng đáp án.

### 4.3. Trừu tượng hóa (abstraction)

Lựa chọn thông tin có liên quan đến quy tắc đang xét.

Ví dụ, để kiểm tra có thể đăng ký hay không, ban đầu ta có thể trừu tượng hóa lớp thành:

\[
L=(\text{trạng thái mở},\ \text{sức chứa},\ \text{số đã nhận},\ \text{thời hạn}).
\]

Người học được biểu diễn bằng mã định danh và tình trạng đủ điều kiện. Màu nút bấm, avatar hay khẩu hiệu khóa học không cần xuất hiện trong thuật toán xét chỗ.

Tuy vậy, **trừu tượng hóa không phải bỏ qua thông tin quan trọng**. Nếu việc đủ điều kiện phụ thuộc hình thức học hoặc loại tài khoản, những trường đó phải được bổ sung.

### 4.4. Thiết kế thuật toán và kiểm chứng

Khi quy tắc đủ rõ, ta mới xác định cách xử lý: đọc đầu vào, kiểm tra điều kiện, cập nhật trạng thái, trả kết quả và kiểm tra tính đúng.

Độ phức tạp của một phép so sánh đơn giản có thể là **O(1)**, nhưng thao tác thực trong cơ sở dữ liệu có thể cần truy vấn, khóa, ghi đĩa và truyền mạng. Vì vậy tiêu chí “phản hồi nhanh” vẫn phải **đo trong môi trường cụ thể**.

## 5. Quy trình từ yêu cầu thô đến đặc tả kiểm chứng được

~~~mermaid
flowchart TD
    A["Tiếp nhận phát biểu ban đầu"] --> B["Tách thành các yêu cầu nguyên tử"]
    B --> C["Đánh dấu mơ hồ, thiếu, mâu thuẫn và giả định"]
    C --> D["Đánh giá ảnh hưởng và đặt câu hỏi"]
    D --> E{"Đã có quyết định đủ thẩm quyền?"}
    E -->|Có| F["Ghi quyết định, nguồn và phiên bản"]
    E -->|Chưa| G["Theo dõi vấn đề mở và giới hạn triển khai"]
    G --> D
    F --> H["Viết đặc tả và tiêu chí chấp nhận"]
    H --> I["Đánh giá cùng các bên liên quan"]
    I --> J["Liên kết với thiết kế và kiểm thử"]
    J --> K["Theo dõi thay đổi trong triển khai"]
~~~

Các bước có thể lặp lại; không phải mọi câu hỏi đều được giải quyết theo một thứ tự cứng.

**Bước 1 — Ghi nhận nguyên văn.** Giữ lại câu phát biểu, nguồn, ngày và bối cảnh. Tránh viết lại theo cách hiểu của nhóm rồi đánh mất vấn đề gốc.

**Bước 2 — Phân tách.** Một yêu cầu nên mô tả một hành vi hoặc ràng buộc có thể kiểm chứng, thay vì ghép nhiều ý bằng “và”, “nhanh”, “phù hợp”.

**Bước 3 — Đánh dấu khoảng trống.** Dùng nhãn “mơ hồ”, “thiếu”, “mâu thuẫn”, “giả định” và nêu tác động nếu chọn sai.

**Bước 4 — Đặt câu hỏi có mục đích.** Ưu tiên những quyết định ảnh hưởng tính đúng đắn, bảo mật, tiền bạc, dữ liệu và giao diện hợp đồng API.

**Bước 5 — Xác nhận bằng nguồn phù hợp.** Có thể cần người sở hữu nghiệp vụ, người phụ trách vận hành, đội bảo mật hoặc tài liệu quy định hiện hành. Một người có kiến thức kỹ thuật không mặc nhiên được quyết định chính sách kinh doanh.

**Bước 6 — Viết lại thành hành vi kiểm thử được.** Nêu rõ điều kiện, dữ liệu, đầu ra, lỗi, phép đo và các bất biến phải giữ.

**Bước 7 — Rà soát và liên kết.** Mỗi yêu cầu quan trọng nên trỏ tới tiêu chí chấp nhận, ca kiểm thử, quyết định và phần thiết kế chịu trách nhiệm.

**Bước 8 — Quản lý thay đổi.** Nếu người có quyền quyết định sửa cách hiểu, cập nhật đặc tả và kiểm thử liên quan, đánh giá tác động tới dữ liệu đã lưu, API và người dùng hiện tại.

## 6. Cách đặt câu hỏi làm rõ hiệu quả

Một câu hỏi tốt giúp người có thẩm quyền đưa ra **quyết định cụ thể**, không chỉ cung cấp thêm mô tả chung chung.

Thay vì hỏi “Hệ thống cần nhanh đến mức nào?”, có thể hỏi:

> “Ở thao tác xác nhận đăng ký, mục tiêu phản hồi tính từ lúc máy chủ nhận yêu cầu đến khi gửi phản hồi là bao nhiêu mili giây ở phân vị p95, trong điều kiện bao nhiêu yêu cầu mỗi giây?”

Thay vì hỏi “Có cho đăng ký lại không?”, có thể hỏi:

> “Nếu cùng học viên đã được nhận vào cùng một lớp và gửi yêu cầu lần hai, hệ thống phải trả lại kết quả đăng ký cũ, từ chối, hay tạo một đăng ký mới? Có khác nhau giữa việc bấm lại và một yêu cầu độc lập không?”

### 6.1. Cấu trúc câu hỏi đề xuất

1. **Bối cảnh:** Nêu tình huống và quy tắc hiện có.
2. **Điểm chưa rõ:** Chỉ rõ chỗ có nhiều cách hiểu.
3. **Các lựa chọn:** Đưa ra phương án có hệ quả cụ thể, không mặc định một phương án đã được duyệt.
4. **Tác động:** Giải thích ảnh hưởng tới người dùng, dữ liệu, bảo mật hoặc chi phí.
5. **Người quyết định và hạn:** Xác định ai có quyền lựa chọn và khi nào cần câu trả lời.

Ví dụ:

> “Khi chỉ còn một chỗ mà có hai yêu cầu đăng ký đồng thời, hệ thống nên xác nhận đúng một yêu cầu và từ chối yêu cầu còn lại, hay cần hàng đợi chờ? Hai lựa chọn dẫn đến mô hình dữ liệu và trải nghiệm khác nhau. Chủ sở hữu nghiệp vụ vui lòng xác nhận trước khi chốt API.”

### 6.2. Phân biệt ba cách tìm câu trả lời

| Cách | Phù hợp khi | Giới hạn |
| --- | --- | --- |
| **Hỏi người có quyền quyết định** | Quy tắc nghiệp vụ, chính sách, mức rủi ro chấp nhận | Câu trả lời miệng cần được ghi lại để có thể đối chiếu |
| **Quan sát quy trình thực tế** | Quy tắc vận hành chưa được mô tả rõ | Quy trình hiện tại có thể là thói quen, không phải mục tiêu mong muốn |
| **Đo dữ liệu hoặc làm nguyên mẫu** | Hiệu năng, trải nghiệm, quy mô, khả năng kỹ thuật | Số liệu hỗ trợ lựa chọn nhưng không tự quyết định chính sách |

Đặc biệt, không nên lấy **hành vi đang có của phần mềm cũ** làm bằng chứng cuối cùng cho yêu cầu mới: hệ thống cũ có thể chứa lỗi hoặc quyết định đã lỗi thời.

## 7. Ví dụ xuyên suốt: dịch vụ đăng ký lớp học

### 7.1. Yêu cầu ban đầu

> “Người học đăng ký lớp bất cứ lúc nào nếu còn chỗ; đăng ký phải nhanh, không trùng và có thông báo xác nhận.”

Các câu hỏi phát sinh:

| Cụm từ | Cách hiểu có thể khác nhau | Điều cần xác nhận |
| --- | --- | --- |
| “Người học” | Tất cả tài khoản, chỉ tài khoản đã xác thực, chỉ người đủ điều kiện | Quyền truy cập và điều kiện học |
| “Bất cứ lúc nào” | 24/7 hoặc trong thời gian mở đăng ký | Mốc bắt đầu, kết thúc và múi giờ |
| “Còn chỗ” | Chỗ chưa có người giữ, chỗ đã xác nhận, chỗ đã thanh toán | Quy tắc tính sức chứa và trạng thái giữ chỗ |
| “Nhanh” | Không chờ cảm nhận được, dưới 200 ms, dưới 2 s | Chỉ số, giới hạn, tải và phần cứng đo |
| “Không trùng” | Một người/lớp; một yêu cầu/mã giao dịch | Khóa duy nhất và cách xử lý gửi lại |
| “Thông báo xác nhận” | Phản hồi trên màn hình, email, thông báo đẩy | Kênh, thời điểm, xử lý khi gửi thất bại |

Cần xem mỗi dòng là **một vấn đề cần quyết định**, không phải việc người lập trình được tự chọn phương án yêu thích.

### 7.2. Đề xuất đặc tả minh họa sau khi có quyết định

Để học cách viết đặc tả, ta **giả sử** nhóm phụ trách nghiệp vụ đã thống nhất các quy tắc dưới đây. Đây là **tình huống giả lập cho bài học**, không phải chính sách có sẵn của một nền tảng thực.

- **R-01 — Quyền:** Chỉ tài khoản đã xác thực và đã được đánh giá đủ điều kiện mới được xác nhận đăng ký.
- **R-02 — Cửa sổ thời gian:** Yêu cầu có thể được xác nhận trong khoảng từ **09:00 ngày mở** (bao gồm) đến **17:00 ngày đóng** (không bao gồm), theo múi giờ **Asia/Ho_Chi_Minh**.
- **R-03 — Sức chứa:** Số lượt đăng ký đã xác nhận không bao giờ vượt quá sức chứa lớp.
- **R-04 — Tính duy nhất:** Mỗi cặp **(mã học viên, mã lớp)** có tối đa một đăng ký đang có hiệu lực.
- **R-05 — Gửi lặp:** Nếu cùng mã yêu cầu được gửi lại với cùng nội dung, trả về kết quả đã lưu; nếu cùng mã nhưng nội dung khác, trả lỗi xung đột.
- **R-06 — Thiếu thông tin:** Nếu chưa xác định được trạng thái đủ điều kiện, không tạo bản ghi đăng ký thành công; trả trạng thái cần xác minh.
- **R-07 — Phản hồi:** Kết quả xác nhận trên API là nguồn thông tin về thành công của thao tác; việc gửi email thông báo được xử lý riêng và có thể gửi lại.
- **R-08 — Hiệu năng:** Trong môi trường đo được chỉ định, với **100 yêu cầu đăng ký/giây** và phân bố dữ liệu thử đã thống nhất, **p95 độ trễ API không vượt 500 ms**.

Trong sản phẩm thực, R-08 cần thêm cấu hình máy, phiên bản triển khai, vị trí mạng, thời gian duy trì tải, thời gian khởi động và phạm vi các phản hồi được đo. Các con số trong ví dụ chỉ minh họa **cách cụ thể hóa ngưỡng**, không đại diện cho chuẩn chung.

### 7.3. Cần giải thích các khái niệm trong đặc tả

Đặc tả không chỉ thay từ mơ hồ bằng số. Cần nhất quán về ý nghĩa:

- **Đã xác thực:** Cơ chế nào chứng minh danh tính, và phiên xác thực còn hiệu lực trong bao lâu?
- **Đủ điều kiện:** Kết quả của dịch vụ xét điều kiện có thể là **đúng, sai hoặc chưa biết**. Ai chịu trách nhiệm cập nhật kết quả?
- **Đăng ký đang có hiệu lực:** Bao gồm trạng thái giữ chỗ, đã xác nhận hoặc chờ thanh toán không? Cách tính sức chứa tùy vào quyết định này.
- **Thời điểm đăng ký:** Dùng thời điểm máy chủ nhận yêu cầu, bắt đầu giao dịch hay lúc ghi thành công? Phải chọn nhất quán khi sát hạn đóng.
- **Kết quả đã lưu:** Bao gồm lỗi cuối cùng hay chỉ kết quả thành công? Nếu lỗi tạm thời, chính sách gửi lại là gì?
- **Thông báo:** Email có thể gửi lặp hoặc đến muộn; gửi email thành công có phải điều kiện để đăng ký được xác nhận không?

Một điểm chưa quyết định phải được giữ trong **danh sách vấn đề mở**. Không thể viện dẫn R-01 đến R-08 làm bằng chứng đầy đủ nếu các thuật ngữ bên trong chúng vẫn còn hai nghĩa khác nhau.

## 8. Viết điều kiện trước, hậu điều kiện và bất biến

Đặc tả nên trả lời ba câu hỏi: **Trước khi chạy cần đúng gì? Khi thành công phải đúng gì? Điều gì luôn phải được giữ?**

### 8.1. Tiền điều kiện (precondition)

Để có thể *xác nhận* đăng ký trong mô hình minh họa:

- Yêu cầu có mã học viên và mã lớp hợp lệ.
- Người gửi được xác thực, có quyền đăng ký cho học viên đó.
- Lớp tồn tại, đang mở trong thời điểm được xác định.
- Học viên đủ điều kiện theo quy tắc đã duyệt.
- Còn chỗ theo số lượng được cập nhật an toàn trong giao dịch.

Nếu một tiền điều kiện **không đạt**, hệ thống cần trả kết quả phù hợp; nếu **chưa biết** vì dịch vụ khác mất kết nối, phải nêu chính sách chờ/xác minh hoặc lỗi tạm thời. Hai tình trạng không giống nhau.

### 8.2. Hậu điều kiện (postcondition)

Sau khi xác nhận thành công:

1. Có một bản ghi đăng ký hợp lệ cho học viên và lớp.
2. Số chỗ đã nhận tăng đúng một nếu đây là một đăng ký mới.
3. Không có đăng ký có hiệu lực trùng cho cùng cặp học viên/lớp.
4. Có thể trả hoặc truy xuất mã đăng ký đã xác nhận.
5. Nếu yêu cầu được phát lại theo chính sách idempotency, **không tạo tác dụng phụ lần thứ hai**.

Khi thất bại trước bước xác nhận, dữ liệu không được ở trạng thái “đã trừ chỗ nhưng không có đăng ký” hoặc ngược lại.

### 8.3. Bất biến (invariant)

Bất biến là điều kiện phải đúng trong mọi trạng thái hợp lệ được hệ thống công nhận. Ví dụ:

\[
\forall c:\quad 0\le \text{confirmed}(c)\le\text{capacity}(c).
\]

Với mỗi lớp **c** và học viên **u**:

\[
\text{activeRegistrations}(u,c)\le 1.
\]

Một bất biến cần được phản ánh ở **thiết kế cập nhật dữ liệu** chứ không chỉ ở thông báo giao diện. Ví dụ, kiểm tra số chỗ còn lại ở trình duyệt không ngăn được hai trình duyệt đồng thời xác nhận chỗ cuối cùng.

### 8.4. Logic biên và lượng từ

Các từ **“mọi”, “chỉ”, “ít nhất”, “không quá”, “trước”, “sau”** mang nghĩa logic chặt chẽ.

- “**Chỉ** học viên đủ điều kiện mới được đăng ký” là điều kiện cần: đăng ký thành công **suy ra** đủ điều kiện.
- “**Mọi** học viên đủ điều kiện đều được đăng ký thành công” là một cam kết mạnh hơn nhiều và có thể mâu thuẫn với sức chứa hữu hạn.
- “Trong khoảng 09:00–17:00” nên viết rõ **09:00 ≤ t < 17:00** nếu 17:00 là thời điểm đóng.

Viết tường minh giúp phát hiện mâu thuẫn trước khi chương trình chạy.

## 9. Xử lý dữ liệu thiếu: chưa biết không phải là sai

Trong hệ thống thực, nhiều giá trị có ba trạng thái: **đúng**, **sai** và **chưa xác định**. Nếu một dịch vụ xét điều kiện không trả lời, ta **không** có bằng chứng học viên đủ điều kiện, nhưng cũng không có bằng chứng họ không đủ điều kiện.

### 9.1. Bảng logic ba trạng thái cho điều kiện AND

Giả sử thao tác được phép nếu **A AND B**:

| A | B | Kết quả |
| --- | --- | --- |
| Đúng | Đúng | Đúng |
| Đúng | Sai | Sai |
| Đúng | Chưa biết | Chưa biết |
| Sai | Chưa biết | Sai |
| Chưa biết | Chưa biết | Chưa biết |

Một điều kiện **sai chắc chắn** đủ để bác bỏ phép AND, dù điều kiện khác chưa biết. Nhưng nếu không có điều kiện nào sai và vẫn còn giá trị chưa biết, ta **chưa thể xác nhận thành công**.

Đây là logic minh họa cho đánh giá điều kiện, không phải tuyên bố rằng mọi loại dữ liệu thiếu đều phải xử lý như nhau.

### 9.2. Ví dụ thuật toán Python

Hàm dưới đây xét **đủ điều kiện sơ bộ**, chưa ghi cơ sở dữ liệu. Giá trị **None** tượng trưng cho thông tin chưa biết. Phần kiểm tra kiểu dữ liệu giúp phát hiện giá trị sai biểu diễn.

~~~python
def danh_gia_so_bo(du_dieu_kien, dang_mo, so_cho_con):
    for gia_tri in (du_dieu_kien, dang_mo):
        if gia_tri is not None and type(gia_tri) is not bool:
            raise ValueError("Trang thai phai la True, False hoac None")

    if so_cho_con is not None:
        if type(so_cho_con) is not int or so_cho_con < 0:
            raise ValueError("So cho phai la so nguyen khong am")

    # Một điều kiện không đạt là đủ để từ chối.
    if du_dieu_kien is False or dang_mo is False or so_cho_con == 0:
        return "TU_CHOI"

    # Không có điều kiện sai, nhưng vẫn chưa đủ thông tin.
    if (du_dieu_kien is None
            or dang_mo is None
            or so_cho_con is None):
        return "CAN_XAC_MINH"

    return "DAT_DIEU_KIEN_SO_BO"


print(danh_gia_so_bo(True, True, 2))
# DAT_DIEU_KIEN_SO_BO

print(danh_gia_so_bo(None, True, 2))
# CAN_XAC_MINH

print(danh_gia_so_bo(None, True, 0))
# TU_CHOI
~~~

Hàm có một số nhánh cố định nên **O(1)** về thời gian và bộ nhớ mỗi lần gọi. Tuy nhiên, kết quả “ĐẠT ĐIỀU KIỆN SƠ BỘ” **không có nghĩa đã được giữ chỗ**: số chỗ đọc được có thể thay đổi trước khi ghi. Việc xác nhận cần thao tác cập nhật **nguyên tử**, phù hợp với cơ chế giao dịch và ràng buộc dữ liệu.

### 9.3. Phân biệt “không có”, “null”, “rỗng”, “không hợp lệ”

Trong JSON hoặc cơ sở dữ liệu, bốn trạng thái có thể khác nhau:

- **Không có trường:** Bên gửi chưa cung cấp giá trị; có thể do phiên bản API.
- **Giá trị null:** Bên gửi biểu diễn chủ ý một giá trị chưa có hoặc không áp dụng, tùy hợp đồng dữ liệu.
- **Chuỗi rỗng:** Một giá trị chuỗi tồn tại nhưng không chứa ký tự; chưa chắc hợp lệ.
- **Giá trị không hợp lệ:** Ví dụ số chỗ còn lại bằng −5 hoặc thời điểm sai định dạng.

Không nên âm thầm chuyển mọi trạng thái thành **0** hoặc **False**. Hợp đồng dữ liệu phải ghi rõ trường bắt buộc, giá trị cho phép, cách xác thực và phản hồi khi không đáp ứng.

## 10. Ràng buộc đồng thời: giả định dễ bị bỏ sót

Giả sử lớp còn **một chỗ**, hai yêu cầu A và B gần như đồng thời:

~~~text
Thời điểm       Yêu cầu A               Yêu cầu B
------------------------------------------------------
t1              Đọc: còn 1 chỗ
t2                                      Đọc: còn 1 chỗ
t3              Ghi đăng ký A
t4                                      Ghi đăng ký B
Kết quả         2 đăng ký cho 1 chỗ nếu cập nhật không an toàn
~~~

Thuật toán “đọc số chỗ → nếu dương thì ghi” có thể đúng khi chạy một luồng và **sai khi nhiều luồng cùng làm việc**. Hệ điều hành có thể chuyển lịch giữa các tiến trình; nhiều máy chủ có thể nhận yêu cầu cùng lúc; mạng có thể gửi lại yêu cầu sau khi mất phản hồi.

### 10.1. Đặc tả phải nói gì?

Với quy tắc **không vượt sức chứa**, tiêu chí có thể viết:

> “Khi lớp còn đúng một chỗ và có hai yêu cầu đăng ký hợp lệ đến đồng thời, tối đa một đăng ký mới được xác nhận; kết quả cuối cùng không vượt sức chứa.”

Từ “tối đa” có nghĩa cho phép trường hợp **không có** yêu cầu thành công nếu xảy ra lỗi hệ thống. Nếu nghiệp vụ yêu cầu **chính xác một** yêu cầu phải thành công khi mọi thành phần hoạt động bình thường, cần ghi thêm điều kiện này và thiết kế khả năng sẵn sàng phù hợp.

### 10.2. Cơ chế triển khai có thể xem xét

- **Giao dịch cơ sở dữ liệu:** Cập nhật số chỗ và chèn đăng ký trong một giao dịch, hoàn tác nếu một bước thất bại.
- **Điều kiện cập nhật nguyên tử:** Chỉ tăng số đã nhận nếu số đó còn nhỏ hơn sức chứa.
- **Ràng buộc duy nhất:** Ngăn một học viên có hai đăng ký có hiệu lực cho cùng lớp; thiết kế ràng buộc phải khớp mô hình trạng thái.
- **Idempotency key:** Phân biệt gửi lại **cùng một yêu cầu** với một thao tác mới; lưu và trả lại kết quả theo chính sách đã xác nhận.
- **Hàng đợi hoặc khóa:** Có thể giúp tuần tự hóa việc xử lý một tài nguyên khi phù hợp yêu cầu tải và khả năng lỗi.

Pseudocode mô tả **mục tiêu giao dịch**, không phải một chương trình SQL độc lập đã giải quyết mọi cuộc đua:

~~~text
begin transaction

  xác minh quyền và điều kiện từ nguồn tin cậy

  xác định xem idempotency key đã xử lý chưa
  nếu cùng key + cùng nội dung đã có kết quả:
      trả lại kết quả đã ghi theo hợp đồng API
  nếu cùng key + nội dung khác:
      báo xung đột

  tăng số đã nhận CHỈ NẾU số đã nhận < sức chứa
  nếu không cập nhật được:
      rollback; trả kết quả theo chính sách hết chỗ

  tạo đăng ký mới, bảo đảm khóa duy nhất phù hợp
  lưu kết quả gắn với idempotency key

commit transaction
~~~

Trong triển khai thật, việc tra cứu và tạo **idempotency key** phải chống được hai giao dịch cùng thấy “key chưa tồn tại”. Khóa duy nhất, mức cô lập giao dịch, cơ chế chờ/xung đột và cả cách xử lý rollback đều phải được xác định theo cơ sở dữ liệu cụ thể. Nếu gửi thông báo qua hệ thống bên ngoài sau commit, cần một cơ chế đáng tin cậy để không **mất thông báo** hoặc **gửi sai nhiều lần**; ví dụ lưu một sự kiện trong cùng giao dịch rồi xử lý gửi về sau.

Phân biệt **yêu cầu nghiệp vụ** (“không vượt sức chứa”) với **phương án kỹ thuật** (“dùng giao dịch và khóa”). Có thể tồn tại nhiều phương án đáp ứng cùng một yêu cầu.

## 11. Chuyển câu mô tả thành tiêu chí chấp nhận

Tiêu chí chấp nhận (acceptance criteria) xác định **điều quan sát được** để đánh giá yêu cầu đã được đáp ứng hay chưa.

Cấu trúc thường dùng là **Given – When – Then**: điều kiện ban đầu, hành động, kết quả. Nó hữu ích vì buộc ta chỉ rõ tình huống và kỳ vọng.

### 11.1. Ca bình thường

~~~gherkin
Tình huống: Đăng ký khi còn chỗ
  Cho một học viên đã xác thực và đủ điều kiện
  Và lớp đang mở, còn hai chỗ
  Và học viên chưa có đăng ký hiệu lực cho lớp
  Khi học viên gửi yêu cầu đăng ký hợp lệ
  Thì hệ thống xác nhận một đăng ký mới
  Và tổng đăng ký đã xác nhận tăng đúng một
  Và trả mã đăng ký có thể tra cứu lại
~~~

### 11.2. Ca biên và lỗi

~~~gherkin
Tình huống: Đăng ký đúng thời điểm đóng
  Cho lớp đóng đăng ký lúc 17:00 theo Asia/Ho_Chi_Minh
  Khi yêu cầu được đánh giá tại thời điểm đúng 17:00
  Thì hệ thống không xác nhận đăng ký mới

Tình huống: Thiếu kết quả xét điều kiện
  Cho hệ thống chưa xác định được học viên đủ điều kiện
  Khi học viên yêu cầu đăng ký
  Thì hệ thống trả trạng thái cần xác minh
  Và không tạo đăng ký thành công

Tình huống: Hai yêu cầu cùng tranh chỗ cuối
  Cho lớp còn đúng một chỗ
  Khi hai học viên đủ điều kiện gửi yêu cầu đồng thời
  Thì tối đa một đăng ký mới được xác nhận
  Và số đăng ký xác nhận không vượt sức chứa
~~~

Các ca trên dựa trên **đặc tả giả lập đã chọn ở Mục 7**. Nếu quy tắc thực tế về thời điểm chốt hoặc hàng chờ khác đi thì tiêu chí phải thay đổi theo quyết định đó.

### 11.3. Bảng kiểm thử từ yêu cầu

| ID | Đầu vào/trạng thái | Kết quả mong đợi | Yêu cầu liên quan |
| --- | --- | --- | --- |
| T-01 | Đủ điều kiện, lớp mở, còn 2 chỗ | Xác nhận đúng một đăng ký | R-01, R-03 |
| T-02 | Chưa đủ điều kiện | Không xác nhận | R-01 |
| T-03 | Chưa biết đủ điều kiện hay không | Cần xác minh, không ghi thành công | R-06 |
| T-04 | Thời điểm 16:59:59 giờ Việt Nam | Còn trong cửa sổ nếu điều kiện khác thỏa | R-02 |
| T-05 | Thời điểm đúng 17:00 | Từ chối theo quy tắc đóng | R-02 |
| T-06 | Một chỗ, hai yêu cầu đồng thời | Không vượt sức chứa | R-03 |
| T-07 | Gửi lại cùng mã yêu cầu, cùng nội dung | Không tạo đăng ký thứ hai | R-05 |
| T-08 | Cùng mã yêu cầu, nội dung khác | Phát hiện xung đột | R-05 |
| T-09 | Gửi email thất bại sau khi đăng ký đã commit | Đăng ký vẫn truy vấn được theo quy tắc R-07 | R-07 |
| T-10 | Tải kiểm thử theo cấu hình đã thống nhất | Đo p95 và so với ngưỡng | R-08 |

Một trường hợp có thể liên quan nhiều yêu cầu, và một yêu cầu có thể cần nhiều trường hợp. Ma trận này giúp nhận ra **yêu cầu chưa có phép thử** hoặc phép thử không có căn cứ.

## 12. Đặc tả yêu cầu phi chức năng

Một mô tả “hệ thống chạy tốt” không đủ để quyết định kiến trúc hoặc kiểm thử. Yêu cầu phi chức năng mô tả **chất lượng và ràng buộc của hệ thống**, ví dụ hiệu năng, bảo mật, độ tin cậy, khả năng quan sát hoặc khả năng mở rộng.

| Phát biểu mơ hồ | Ví dụ chuyển thành tiêu chí đo được | Điều kiện phải ghi rõ thêm |
| --- | --- | --- |
| “Phản hồi nhanh” | p95 phản hồi API ≤ 500 ms | Tải, phân bố yêu cầu, môi trường, phạm vi đo |
| “Chịu tải tốt” | Duy trì 100 yêu cầu/giây trong 30 phút | Số máy, kích thước dữ liệu, tỷ lệ lỗi cho phép |
| “Luôn hoạt động” | Mục tiêu sẵn sàng 99,9% trong kỳ tính đã chọn | Thành phần nằm trong phạm vi, thời gian bảo trì, cách đo |
| “Dữ liệu an toàn” | Người dùng chỉ đọc được đăng ký của mình nếu chưa được cấp quyền bổ sung | Mô hình phân quyền, trường nhạy cảm, kiểm thử truy cập trái phép |
| “Không mất đăng ký” | Đăng ký đã xác nhận vẫn tồn tại sau sự cố tiến trình theo kịch bản kiểm thử | Độ bền lưu trữ, sao lưu, điểm khôi phục, cách báo thành công |
| “Dễ tìm lỗi” | Mọi yêu cầu có mã truy vết và log trạng thái không chứa bí mật | Chính sách ghi log, quyền truy cập, thời gian lưu |

Các giá trị trong bảng là **ví dụ cách viết**, không tự động trở thành chuẩn hay yêu cầu được thông qua. Với yêu cầu sẵn sàng 99,9%, cần định nghĩa rõ **mẫu số thời gian và điều kiện được tính là sẵn sàng**; nếu không, các nhóm có thể báo số khác nhau nhưng đều cho là đúng.

### 12.1. Đo phân vị chính xác theo ngữ cảnh

**p95** là giá trị mà khoảng 95% quan sát trong tập đo không vượt qua (tùy quy ước tính phân vị). Nó không đảm bảo **mọi** yêu cầu đều dưới ngưỡng. Đặc tả cũng nên cân nhắc p99, độ trễ tối đa trong trường hợp an toàn, thời gian chờ và tỷ lệ lỗi.

Bản thân kết quả đo chịu ảnh hưởng của hệ điều hành, mạng, cơ sở dữ liệu, bộ nhớ đệm, trình điều khiển, thời gian khởi động và độ dài truy vấn. Nếu mục tiêu là trải nghiệm người dùng, đo chỉ thời gian xử lý máy chủ có thể bỏ qua độ trễ mạng và trình duyệt; cần định nghĩa mốc bắt đầu/kết thúc phù hợp.

### 12.2. Yêu cầu hệ thống cần hợp đồng lỗi

Tình huống mạng mất phản hồi có ít nhất hai khả năng khác nhau:

1. Máy chủ **chưa thực hiện** đăng ký.
2. Máy chủ **đã ghi thành công**, nhưng phản hồi không đến được người dùng.

Nếu giao diện luôn báo “thất bại” rồi tự gửi lại như một đăng ký mới, có nguy cơ tạo tác dụng phụ trùng. Đặc tả nên quy định mã yêu cầu, cách truy vấn trạng thái, cơ chế gửi lại và cách hiển thị **“chưa xác định kết quả”**.

Đây là lý do làm rõ yêu cầu nghiệp vụ phải đi cùng hiểu biết về **mạng, giao dịch và trạng thái chương trình**.

## 13. Quản lý giả định chưa được xác nhận

Khi thiếu câu trả lời, có thể tiếp tục một số bước **có thể đảo ngược** như phân tích, thiết kế sơ bộ hoặc tạo nguyên mẫu. Tuy nhiên, phải lưu mọi giả định có tác động trong một bảng theo dõi.

### 13.1. Mẫu bảng giả định

| ID | Giả định tạm thời | Tác động nếu sai | Người cần xác nhận | Trạng thái |
| --- | --- | --- | --- | --- |
| A-01 | Mỗi học viên có tối đa một đăng ký hiệu lực mỗi lớp | Cao: cấu trúc dữ liệu, ràng buộc duy nhất | Chủ sở hữu nghiệp vụ | Chờ xác nhận |
| A-02 | Giờ đóng được tính theo Asia/Ho_Chi_Minh | Cao: nhận hoặc từ chối sai thời điểm | Chủ sở hữu nghiệp vụ | Chờ xác nhận |
| A-03 | Không có hàng chờ khi hết chỗ | Trung bình: hành vi API và giao diện | Chủ sở hữu sản phẩm | Chờ xác nhận |
| A-04 | Email lỗi không làm hủy đăng ký đã xác nhận | Cao: tính nhất quán và trải nghiệm | Nghiệp vụ, vận hành | Chờ xác nhận |
| A-05 | Tập tải thử cho p95 là 100 yêu cầu/giây | Trung bình: tiêu chí nghiệm thu | Chủ sở hữu hiệu năng | Chờ xác nhận |

Các dòng trên là **ví dụ quản lý quyết định**; chưa được xem là chính sách đã duyệt. Trong dự án thật, cần thêm nguồn, ngày ghi, hạn xác nhận, người phụ trách theo dõi và liên kết tới yêu cầu chịu ảnh hưởng.

### 13.2. Độ ưu tiên xác nhận

Có thể đánh giá theo hai chiều:

- **Mức tác động nếu sai:** ảnh hưởng tới tiền, dữ liệu, quyền riêng tư, an toàn, kiến trúc, chi phí sửa đổi.
- **Mức bất định:** có bằng chứng nào ủng hộ, nguồn đáng tin cậy đến đâu và quyết định đã được ai xác nhận?

Giả định ảnh hưởng tới **quyền truy cập, dữ liệu cá nhân, thanh toán hoặc tính đúng của giao dịch** thường phải được giải quyết trước khi triển khai hành vi liên quan. Giả định về nhãn giao diện có thể thử bằng nguyên mẫu và điều chỉnh nhanh hơn.

Không có công thức điểm rủi ro nào tự thay thế được việc hiểu bối cảnh. Hãy ghi **lý do** ưu tiên, không chỉ nhãn cao/trung bình/thấp.

### 13.3. Trạng thái của giả định

Một vòng đời hữu ích:

~~~mermaid
stateDiagram-v2
    [*] --> OPEN
    OPEN --> PROPOSED: Có phương án
    PROPOSED --> CONFIRMED: Được xác nhận
    PROPOSED --> REJECTED: Bị bác bỏ
    PROPOSED --> OPEN: Cần thêm bằng chứng
    CONFIRMED --> REOPENED: Thay đổi bối cảnh
    REJECTED --> REOPENED: Có yêu cầu mới
    REOPENED --> PROPOSED
~~~

- **OPEN:** Đã ghi nhận câu hỏi, chưa có quyết định.
- **PROPOSED:** Có đề xuất và lý do, nhưng chưa xác nhận.
- **CONFIRMED:** Người có thẩm quyền đã chọn phương án; ghi ngày và phiên bản.
- **REJECTED:** Đề xuất bị bác bỏ; cần cập nhật đặc tả tương ứng.
- **REOPENED:** Bằng chứng hoặc nhu cầu thay đổi buộc xem xét lại.

Chỉ “đã hỏi trong cuộc họp” không đồng nghĩa với “đã xác nhận”. Nên ghi lại quyết định đủ rõ để người không dự họp vẫn hiểu được.

## 14. Truy vết từ yêu cầu tới mã nguồn và kiểm thử

Khi yêu cầu đổi, tác động có thể lan đến API, lược đồ dữ liệu, thuật toán, giao diện và test. **Truy vết (traceability)** là cách giữ liên kết giữa các tầng.

| Yêu cầu | Quyết định/nguồn | Thành phần chịu trách nhiệm | Kiểm thử |
| --- | --- | --- | --- |
| R-02: cửa sổ đăng ký | Quyết định nghiệp vụ về múi giờ và điểm đóng | Kiểm tra thời điểm phía máy chủ | T-04, T-05 |
| R-03: không vượt sức chứa | Quyết định nghiệp vụ về trạng thái giữ chỗ | Giao dịch và ràng buộc dữ liệu | T-06 |
| R-05: gửi lặp | Hợp đồng API, chính sách lưu kết quả | Lớp API và nơi lưu idempotency key | T-07, T-08 |
| R-06: thiếu kết quả xét điều kiện | Quyết định cách xử lý trạng thái chưa biết | Dịch vụ xác minh và hợp đồng phản hồi | T-03 |
| R-08: độ trễ | Mục tiêu đo đã duyệt | Toàn đường xử lý, công cụ tải | T-10 |

Nếu yêu cầu thay đổi thành “có hàng chờ khi hết chỗ”, cần xem lại R-03, dữ liệu giữ chỗ, thông điệp API, tính duy nhất, giao diện, kiểm thử và thuật toán xếp thứ tự. Một thay đổi nhỏ trên câu chữ có thể tạo **thay đổi lớn trong cấu trúc dữ liệu**.

### 14.1. Phiên bản hóa và nhật ký quyết định

Một bản ghi quyết định ngắn nên có:

- **ID và mô tả vấn đề:** Điều gì chưa rõ?
- **Các phương án:** Có những cách xử lý nào?
- **Phương án được chọn và lý do:** Dựa vào yêu cầu, dữ liệu hay đánh đổi nào?
- **Người xác nhận, thời điểm, trạng thái:** Ai có quyền và quyết định có hiệu lực khi nào?
- **Phạm vi tác động:** Những yêu cầu, API, bảng dữ liệu, test nào cần thay đổi?

Quản lý phiên bản tránh trường hợp nhóm phát triển làm theo cuộc họp tuần trước, nhóm kiểm thử theo tài liệu tuần này, trong khi người dùng kỳ vọng phương án mới nhất.

## 15. Phân biệt yêu cầu, thiết kế và giả thuyết

Ba câu này có vai trò khác nhau:

1. **Yêu cầu:** “Không có hai đăng ký có hiệu lực cho cùng một học viên và lớp.”
2. **Thiết kế:** “Dùng chỉ mục duy nhất và giao dịch để thực thi ràng buộc trong cơ sở dữ liệu được chọn.”
3. **Giả thuyết kỹ thuật:** “Thiết kế này đáp ứng p95 dưới 500 ms ở mức tải đã xác định.”

Yêu cầu trả lời **cần đạt điều gì**; thiết kế đề xuất **làm bằng cách nào**; giả thuyết đưa ra một điều **cần đo hoặc kiểm chứng**. Có thể phải thay đổi thiết kế nếu đo hiệu năng không đạt, mà không nhất thiết thay đổi yêu cầu nghiệp vụ.

### 15.1. Tại sao phân biệt này quan trọng?

Một nhóm có thể vội ghi “phải dùng Redis” vào tài liệu yêu cầu chỉ vì lo tốc độ. Nếu mục tiêu thực sự là p95, cần xác định nhu cầu và phép đo trước; Redis là một lựa chọn kiến trúc cần đánh giá, có thể có thêm chi phí nhất quán, vận hành và bảo mật.

Ngược lại, “không để hai người giành cùng một chỗ” là một yêu cầu đúng đắn quan trọng. Nếu coi đó là chi tiết triển khai tùy ý, chương trình có thể vi phạm bất biến khi tải cao.

## 16. Những sai lầm phổ biến và cách tránh

| Sai lầm | Hệ quả | Cách xử lý |
| --- | --- | --- |
| **Tự hiểu “nhanh” là đủ** | Test và người dùng đánh giá bằng các tiêu chuẩn khác nhau | Thỏa thuận chỉ số, ngưỡng, tải, cách đo |
| **Lấp chỗ trống bằng mặc định ẩn** | Mã chứa chính sách chưa được xác nhận | Ghi giả định và người xác nhận |
| **Xem trường thiếu như False** | Từ chối sai hoặc cho phép sai | Mô hình hóa giá trị chưa biết, xác thực dữ liệu |
| **Chỉ thử đường đi thành công** | Không phát hiện lỗi biên, gửi lại, kết nối, đồng thời | Lập ma trận tình huống bình thường, biên và lỗi |
| **Chỉ kiểm tra ở giao diện** | API hoặc yêu cầu đồng thời vượt qua ràng buộc | Thực thi bất biến ở tầng có khả năng kiểm soát trạng thái |
| **Ghép nhiều yêu cầu vào một câu** | Không biết phần nào đạt hoặc chưa đạt | Tách thành yêu cầu có ID riêng |
| **Xem “được họp bàn” là “đã được chốt”** | Các nhóm thực hiện theo những cách hiểu khác nhau | Ghi người xác nhận, trạng thái, ngày và phiên bản |
| **Viết test để hợp thức hóa mã đã có** | Kiểm thử chỉ chứng minh chương trình làm đúng điều người viết đoán | Dẫn test từ đặc tả được xác nhận |
| **Nhầm yêu cầu với công nghệ cụ thể** | Giới hạn sớm giải pháp và che mất mục tiêu thật | Tách yêu cầu chất lượng khỏi lựa chọn thiết kế |
| **Bỏ qua thay đổi nguồn dữ liệu** | Giao diện/API đúng nhưng dữ liệu lưu sai hoặc thiếu | Kiểm tra hợp đồng dữ liệu, lược đồ, quyền và giao dịch |

## 17. Bài tập vận dụng

### Bài 1 — Nhận diện loại vấn đề

Phân loại từng phát biểu dưới đây là **mơ hồ**, **thiếu thông tin**, **mâu thuẫn** hoặc **giả định chưa xác nhận**. Có thể có nhiều nhãn.

1. “Hệ thống phải tìm kiếm tài liệu thật nhanh.”
2. “Người chưa đăng nhập có thể xem danh sách khóa học”, nhưng một quy tắc khác ghi “mọi màn hình bắt buộc đăng nhập”.
3. “Khi giao dịch thanh toán thành công, gửi email”, nhưng chưa có hướng dẫn khi dịch vụ email ngừng hoạt động.
4. Lập trình viên tự quyết định giới hạn tải tệp là 20 MB dù chưa ai phê duyệt.

### Bài 2 — Viết lại yêu cầu phi chức năng

Chuyển yêu cầu “API phải ổn định khi có nhiều người dùng” thành **hai tiêu chí đo được**. Ghi rõ điều kiện đo cần bổ sung và những quyết định phải được xác nhận.

### Bài 3 — Điều kiện logic

Một lớp cho đăng ký khi:

\[
\text{đủ điều kiện} \land \text{đang mở} \land (\text{chỗ còn}>0).
\]

Hãy xác định trạng thái đánh giá sơ bộ:

- A: đủ điều kiện **đúng**, đang mở **đúng**, còn **3** chỗ.
- B: đủ điều kiện **chưa biết**, đang mở **đúng**, còn **3** chỗ.
- C: đủ điều kiện **chưa biết**, đang mở **sai**, còn **3** chỗ.
- D: đủ điều kiện **đúng**, đang mở **đúng**, số chỗ **chưa biết**.

Giải thích vì sao kết quả “đạt điều kiện sơ bộ” chưa phải đăng ký thành công.

### Bài 4 — Tìm ca biên và lỗi

Một chức năng xóa tài khoản được mô tả: “Người dùng có thể xóa tài khoản và toàn bộ dữ liệu sẽ biến mất ngay.” Hãy nêu ít nhất **sáu câu hỏi** cần làm rõ, gồm thời điểm, dữ liệu, quyền, kết nối lỗi và các hệ thống liên quan.

### Bài 5 — Mâu thuẫn khi đồng thời

Một hệ thống đặt vé có **một** ghế cuối cùng. Hai yêu cầu đều thấy ghế còn trống rồi cùng cố xác nhận. Hãy nêu:

- Bất biến cần giữ.
- Một tiêu chí chấp nhận về truy cập đồng thời.
- Lý do chỉ kiểm tra ở giao diện không đủ.
- Hai cơ chế kỹ thuật có thể hỗ trợ bảo vệ bất biến.

### Bài 6 — Theo dõi giả định

Một nhóm đề xuất mặc định lưu nhật ký truy cập trong 365 ngày, nhưng người sở hữu chính sách dữ liệu chưa phản hồi. Hãy viết một dòng bảng giả định gồm: **ID, nội dung, tác động, người cần xác nhận, trạng thái và hành động tiếp theo**. Có nên âm thầm triển khai chính sách lưu giữ đó ngay không? Vì sao?

## 18. Gợi ý lời giải

**Bài 1:** (1) mơ hồ về “thật nhanh” và thiếu tiêu chí đo. (2) mâu thuẫn nếu cùng áp dụng cho một màn hình và một vai trò; cần xác minh phạm vi ngoại lệ. (3) thiếu thông tin về xử lý lỗi và kết quả giao dịch. (4) giả định chưa xác nhận; cần hỏi thêm đơn vị và cách xử lý tệp vượt ngưỡng.

**Bài 2:** Ví dụ: dưới tải **100 yêu cầu/giây trong 30 phút**, p95 phản hồi không quá **500 ms**; tỷ lệ lỗi máy chủ dưới **0,5%** trong cùng điều kiện. Cần ghi môi trường, vùng mạng, tập yêu cầu, dữ liệu, phương pháp tạo tải, cách tính lỗi và loại trừ hay không loại trừ thời gian khởi động. Các giá trị chỉ là đề xuất cần duyệt.

**Bài 3:** A đạt điều kiện sơ bộ; B cần xác minh; C từ chối do lớp đóng; D cần xác minh. Phép kiểm tra riêng lẻ không giữ chỗ; số chỗ có thể bị yêu cầu khác cập nhật trước khi giao dịch thành công.

**Bài 4:** Cần xác nhận ai được xóa, có xác minh lại danh tính không, “ngay” là bao nhiêu thời gian, loại dữ liệu nào thuộc phạm vi, bản sao lưu và nhật ký xử lý thế nào, có nghĩa vụ lưu trữ nào, dữ liệu chia sẻ với bên khác ra sao, có thể khôi phục không, tình huống đang xử lý dở và mất mạng có được thử lại an toàn không, người dùng nhận bằng chứng xóa bằng cách nào. Không thể hứa xóa “toàn bộ” khi chưa biết phạm vi và nghĩa vụ liên quan.

**Bài 5:** Bất biến là số vé xác nhận cho mỗi ghế tối đa bằng một. Với hai yêu cầu đồng thời cùng chọn ghế, tối đa một yêu cầu được xác nhận và hệ thống không tạo hai vé cho một ghế. Giao diện chỉ thấy trạng thái tại thời điểm đọc, không bảo vệ được bước ghi. Có thể dùng ràng buộc duy nhất và giao dịch cập nhật có điều kiện/khóa phù hợp.

**Bài 6:** Ví dụ “A-06 | Lưu log truy cập 365 ngày | Cao: riêng tư, dung lượng, nghĩa vụ lưu giữ | Người chịu trách nhiệm chính sách dữ liệu | Chờ xác nhận | Xin quyết định về phạm vi và thời hạn”. Không nên triển khai giả định này như chính sách thật trước khi được quyết định, vì thời hạn lưu có tác động tới quyền riêng tư, chi phí và nghĩa vụ quản trị.

## 19. Danh sách tự kiểm tra trước khi coi yêu cầu là đủ rõ

Trước khi chuyển sang thiết kế hoặc lập trình phần hành vi liên quan, hãy tự hỏi:

- [ ] Đã xác định được **ai** thực hiện thao tác và với **đối tượng** nào?
- [ ] Đã định nghĩa **đầu vào, đầu ra, kiểu dữ liệu, đơn vị và trường bắt buộc**?
- [ ] Đã mô tả **quy tắc, điều kiện, phạm vi, ngoại lệ và điểm biên**?
- [ ] Các từ như “nhanh”, “phù hợp”, “đầy đủ”, “luôn” đã có **tiêu chí đo hoặc định nghĩa kiểm thử**?
- [ ] Đã xem xét **thiếu dữ liệu, dữ liệu sai, gửi lặp, timeout và yêu cầu đồng thời**?
- [ ] Các yêu cầu mâu thuẫn đã được giải quyết bởi **người có thẩm quyền**?
- [ ] Giả định chưa xác nhận đã có **trạng thái, tác động, người phụ trách và hành động tiếp theo**?
- [ ] Đã xác định các **bất biến** mà hệ thống không được vi phạm?
- [ ] Mỗi yêu cầu quan trọng có thể liên kết tới **ít nhất một phép kiểm chứng**?
- [ ] Các giới hạn về **bảo mật, quyền riêng tư, hiệu năng và tính nhất quán** đã được cân nhắc?
- [ ] Đã ghi lại **nguồn, quyết định, phiên bản và phạm vi áp dụng** của đặc tả?

Danh sách này là công cụ hỗ trợ phân tích, **không thay thế** xác nhận nghiệp vụ hay đánh giá chuyên môn đối với các hệ thống có rủi ro cao.

## 20. Tổng kết

**Yêu cầu mơ hồ** có nhiều cách hiểu; **yêu cầu thiếu thông tin** bỏ sót điều cần quyết định; **yêu cầu mâu thuẫn** không thể đồng thời thỏa mãn; **giả định chưa xác nhận** là suy đoán chưa đủ căn cứ để trở thành quy tắc chính thức. Cách xử lý là phân rã bài toán, đặt câu hỏi cụ thể, xác định nguồn quyết định, ghi lại giả định và viết lại thành điều kiện có thể kiểm chứng.

Trong khoa học máy tính, sự rõ ràng của đặc tả kết nối trực tiếp với **biểu diễn thông tin** (dữ liệu thiếu khác dữ liệu sai), **logic** (điều kiện và lượng từ), **thuật toán** (thứ tự kiểm tra và cập nhật), **cấu trúc dữ liệu** (khóa duy nhất và trạng thái), **độ phức tạp** (khả năng mở rộng), **hệ điều hành và mạng** (đồng thời, timeout, gửi lặp) và **cơ sở dữ liệu** (giao dịch, bất biến, tính nhất quán).

Một chương trình có thể chạy đúng từng dòng mà vẫn giải quyết **sai bài toán**. Đặc tả tốt giúp người xây dựng và người sử dụng đồng ý trước về điều hệ thống phải làm, cách nhận biết nó làm đúng và điều cần xảy ra khi thông tin chưa đủ để đưa ra quyết định.

