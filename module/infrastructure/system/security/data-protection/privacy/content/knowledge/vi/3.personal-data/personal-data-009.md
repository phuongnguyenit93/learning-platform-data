# Phân biệt dữ liệu cá nhân với dữ liệu phi cá nhân

Một hệ thống có thể lưu họ tên, mã tài khoản, địa chỉ IP, số lượt truy cập, tổng doanh thu hoặc chỉ số nhiệt độ máy chủ. Trong những trường này, đâu là **dữ liệu cá nhân** và đâu là **dữ liệu phi cá nhân**? Câu trả lời không chỉ phụ thuộc vào tên trường dữ liệu. Nó còn phụ thuộc vào khả năng một người có thể được xác định, trực tiếp hoặc gián tiếp, khi đặt dữ liệu vào bối cảnh xử lý thực tế.

Bài học thuộc chương **Dữ liệu cá nhân** của module **SECURITY_DATA_PROTECTION_PRIVACY**. Việc phân loại đúng là bước đầu để bảo vệ quyền riêng tư trên toàn bộ vòng đời dữ liệu: xác định mục đích, giảm thu thập, thông báo minh bạch, thực hiện quyền của chủ thể dữ liệu, thiết kế *Privacy by Design*, kiểm soát chia sẻ, lưu giữ, xóa dữ liệu và đánh giá tác động.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích sự khác biệt giữa dữ liệu cá nhân và dữ liệu phi cá nhân dựa trên **khả năng liên hệ đến một cá nhân có thể xác định**.
2. Nhận diện các dạng thông tin nhận diện trực tiếp, nhận diện gián tiếp, hành vi, suy luận và dữ liệu liên quan đến người.
3. Phân biệt **giả danh hóa**, **ẩn danh hóa** và **tổng hợp dữ liệu**; hiểu vì sao xóa tên chưa chắc đã loại bỏ tính cá nhân.
4. Đánh giá trường hợp ranh giới dựa trên ngữ cảnh, dữ liệu bổ trợ, khả năng tái nhận diện và bên đang nắm giữ dữ liệu.
5. Đề xuất cách quản lý dữ liệu phù hợp trong thiết kế sản phẩm, phân tích, chia sẻ cho đối tác và xóa dữ liệu.

## 2. Hai khái niệm cốt lõi

### 2.1. Dữ liệu cá nhân là gì?

Theo cách hiểu chung trong quản trị quyền riêng tư, **dữ liệu cá nhân** là thông tin liên quan đến một **cá nhân đã được xác định hoặc có thể được xác định**, trực tiếp hoặc gián tiếp. Một bản ghi có thể liên quan đến một người ngay cả khi bản ghi không chứa họ tên.

Khả năng nhận diện có thể đến từ nhiều nguồn:

- **Trực tiếp:** tên đi cùng thông tin định danh đủ để phân biệt một người, số định danh, địa chỉ email cá nhân.
- **Gián tiếp:** mã tài khoản, mã thiết bị, định danh cookie, địa chỉ IP, dữ liệu vị trí hoặc tổ hợp các thuộc tính.
- **Thông qua liên kết:** bảng mã người học có thể nối với danh sách nhân sự, hoặc một tập dữ liệu được kết hợp với dữ liệu công khai.
- **Thông qua suy luận:** hành vi có thể được dùng để ước đoán sở thích, hoàn cảnh, đặc điểm hoặc trạng thái của một cá nhân.

Chẳng hạn, dòng dữ liệu \`learner_481 | completed | 2026-11-30\` không chứa tên. Nhưng nếu nền tảng có bảng liên kết \`learner_481\` với tài khoản của một người học, đó vẫn là dữ liệu liên quan đến cá nhân có thể xác định.

> **Nguyên tắc thực hành:** Đừng chỉ hỏi “Dòng dữ liệu này có tên hoặc số điện thoại không?”. Hãy hỏi “Có thể xác định, liên hệ, phân biệt hoặc theo dõi một người từ dữ liệu này và những thông tin khác có thể được sử dụng hay không?”.

Các định nghĩa pháp lý chi tiết, nhóm dữ liệu đặc biệt/nhạy cảm và nghĩa vụ tương ứng phụ thuộc vào quốc gia, lĩnh vực, vai trò tổ chức và quy định áp dụng. Bài học cung cấp phương pháp nhận diện để hỗ trợ thiết kế và quản trị; khi áp dụng thực tế cần đối chiếu quy định hiện hành.

### 2.2. Dữ liệu phi cá nhân là gì?

**Dữ liệu phi cá nhân** là thông tin không liên quan đến một cá nhân đã xác định hoặc có thể xác định trong bối cảnh đánh giá. Ví dụ điển hình gồm nhiệt độ đo từ một thiết bị công nghiệp không gắn với người, số lượng tồn kho của một sản phẩm, hoặc dữ liệu đã được ẩn danh hiệu quả đến mức không còn khả năng nhận diện cá nhân bằng những phương tiện hợp lý trong ngữ cảnh liên quan.

Không nên suy luận rằng dữ liệu “không có tên” đương nhiên là phi cá nhân. Ngay cả dữ liệu thống kê cũng có thể làm lộ thông tin về người nếu nhóm quá nhỏ, có nhiều thuộc tính hiếm hoặc có thể kết hợp với nguồn khác.

### 2.3. Bảng phân biệt nhanh

| Tiêu chí | Dữ liệu cá nhân | Dữ liệu phi cá nhân |
| --- | --- | --- |
| Mối liên hệ với con người | Liên quan đến người đã xác định hoặc có thể xác định. | Không liên quan đến người có thể xác định trong ngữ cảnh đánh giá. |
| Nhận diện trực tiếp | Có thể có, nhưng không bắt buộc. | Không có cơ chế nhận diện cá nhân phù hợp. |
| Nhận diện gián tiếp | Có thể thông qua mã, dấu vết, kết hợp hoặc suy luận. | Không thể liên hệ đến cá nhân bằng phương tiện nhận diện hợp lý trong bối cảnh. |
| Ví dụ | Tài khoản học tập, lịch sử giao dịch gắn mã khách hàng. | Số lượng ghế còn trống của một phòng, thống kê được ẩn danh hiệu quả. |
| Yêu cầu thiết kế | Cần xem xét mục đích, căn cứ xử lý, minh bạch, quyền cá nhân, lưu giữ, chia sẻ và bảo vệ. | Vẫn có thể cần bảo mật, bảo vệ bí mật kinh doanh, chất lượng dữ liệu và các nghĩa vụ khác. |
| Khả năng thay đổi phân loại | Có thể trở thành dữ liệu phi cá nhân sau một quá trình ẩn danh đủ hiệu quả. | Có thể trở thành dữ liệu cá nhân khi được liên kết với thông tin mới. |

Một tập dữ liệu có thể **pha trộn** dữ liệu cá nhân và phi cá nhân. Chẳng hạn, bảng nhật ký kỹ thuật chứa CPU, bộ nhớ và một mã người dùng. Khi đó không thể coi toàn bộ bảng là phi cá nhân chỉ vì phần lớn cột mô tả hệ thống.

## 3. Những loại dữ liệu thường bị hiểu nhầm

### 3.1. Thông tin định danh trực tiếp

Họ tên, địa chỉ email cá nhân, số định danh và một số thông tin tài khoản là các dấu hiệu nhận diện quen thuộc. Tuy nhiên, tên riêng có thể trùng; để nhận diện chính xác một người thường cần kết hợp thêm ngữ cảnh. Khi phân loại, điều quan trọng là **khả năng xác định người cụ thể** trong tình huống thực tế, thay vì khẳng định một trường đơn lẻ luôn đủ hoặc luôn không đủ.

### 3.2. Mã giả, mã nội bộ và định danh trực tuyến

Mã nhân viên \`EMP-071\`, mã học viên \`L-1094\`, định danh thiết bị và cookie theo dõi có thể được dùng để liên kết các hoạt động của cùng một người. Chúng thường cần được xử lý như dữ liệu cá nhân khi có khả năng liên kết đến cá nhân hoặc theo dõi họ qua nhiều lần tương tác.

Một địa chỉ IP có thể được chia sẻ, cấp động hoặc thuộc một hệ thống dùng chung; nó không phải lúc nào cũng tự xác định được một người. Tuy vậy, địa chỉ IP kết hợp với thời điểm truy cập, nhật ký tài khoản hoặc thông tin khác có thể cho phép liên hệ đến cá nhân. Vì thế, cần đánh giá IP trong **bối cảnh hoạt động xử lý**, không kết luận chỉ từ hình thức của địa chỉ.

### 3.3. Dữ liệu hành vi, vị trí và thiết bị

Những chuỗi dữ liệu có tính lặp lại có thể tiết lộ nhiều hơn từng sự kiện riêng lẻ:

- Lịch sử truy cập bài học có thể thể hiện nhịp học và những chủ đề một người quan tâm.
- Lịch sử vị trí chi tiết có thể cho thấy nơi ở hoặc nơi làm việc.
- Dấu vân tay thiết bị (*device fingerprint*) có thể hỗ trợ nhận diện lại người dùng ngay cả khi không có tên.
- Thời điểm sử dụng ứng dụng có thể tiết lộ lịch sinh hoạt khi được phân tích lâu dài.

Đánh giá chỉ một dòng dữ liệu có thể bỏ sót **rủi ro từ chuỗi sự kiện và khả năng liên kết**.

### 3.4. Dữ liệu suy luận và điểm số

Nhận định “có nguy cơ bỏ học”, điểm tín nhiệm, nhóm sở thích hoặc dự đoán khả năng mua hàng có thể là dữ liệu cá nhân khi gắn với một người có thể xác định. Chúng vẫn có thể ảnh hưởng tới người đó dù được máy tạo ra và dù dự đoán chưa chính xác.

Không nên đồng nhất **dữ liệu do người cung cấp** với **toàn bộ dữ liệu cá nhân**. Dữ liệu được quan sát, kết hợp hoặc suy luận cũng có thể thuộc phạm vi này.

### 3.5. Dữ liệu công khai và dữ liệu liên quan đến công việc

Một địa chỉ email công việc theo dạng \`ten.ho@doanhnghiep.example\` vẫn có thể liên quan đến người cụ thể. Hồ sơ cá nhân xuất hiện công khai cũng không tự động trở thành dữ liệu phi cá nhân hay được phép dùng cho mọi mục đích.

Ngược lại, thông số máy móc, số liệu doanh thu tổng thể hoặc mã sản phẩm thường là dữ liệu phi cá nhân khi không có mối liên hệ khả dĩ đến cá nhân. Cần xét thêm ngữ cảnh, ví dụ **doanh thu của một hộ kinh doanh một người** có thể liên quan trực tiếp đến cá nhân đó.

### 3.6. Dữ liệu nhạy cảm và mức độ rủi ro

Trong dữ liệu cá nhân, có những loại dữ liệu có thể dẫn đến hậu quả nghiêm trọng hơn khi bị sử dụng hoặc tiết lộ sai cách, chẳng hạn dữ liệu sức khỏe, sinh trắc học hoặc thông tin rất riêng tư khác. Phạm vi nhóm dữ liệu được coi là “nhạy cảm” và nghĩa vụ tăng cường phụ thuộc vào pháp luật áp dụng.

**Mức độ nhạy cảm không phải tiêu chí duy nhất để xác định một dữ liệu có phải dữ liệu cá nhân hay không.** Lịch sử học tập thông thường cũng có thể là dữ liệu cá nhân dù không được xếp vào một nhóm nhạy cảm theo mọi khung pháp lý.

## 4. Phân loại phải dựa trên khả năng nhận diện trong bối cảnh

Phép thử quan trọng là khả năng **nhận diện hoặc liên kết đến cá nhân**. Khi đánh giá, cần xem xét những phương tiện hợp lý có thể được các bên liên quan sử dụng, bao gồm dữ liệu bổ trợ, chi phí, thời gian, công nghệ và phạm vi truy cập. Không phải mọi khả năng mang tính giả thuyết cực đoan đều có trọng lượng như nhau, nhưng cũng không được bỏ qua khả năng liên kết thực tế.

### 4.1. Năm câu hỏi phân loại

1. **Dữ liệu nói về ai hoặc điều gì?** Nó mô tả một thiết bị, một tổ chức hay hành vi, đặc điểm, quyết định liên quan đến con người?
2. **Có thể nhận diện trực tiếp không?** Có tên, tài khoản hoặc thông tin định danh gắn với một cá nhân không?
3. **Có thể nhận diện gián tiếp không?** Có thể dùng mã khóa, nhật ký, thuộc tính hiếm, dữ liệu công khai hoặc một nguồn khác để liên kết không?
4. **Ai có khả năng liên kết?** Nhóm xử lý, bộ phận khác, nhà cung cấp, bên nhận hoặc người khác có thể tiếp cận thông tin bổ trợ nào?
5. **Nếu bối cảnh thay đổi thì sao?** Việc chia sẻ, bổ sung nguồn dữ liệu, thay đổi công nghệ hoặc tăng độ chi tiết có làm thay đổi khả năng nhận diện không?

### 4.2. Sơ đồ quyết định sơ bộ

~~~mermaid
flowchart TD
    A["Xem xét một trường hoặc tập dữ liệu"] --> B{"Có liên quan đến cá nhân không?"}
    B -- "Không" --> C["Kiểm tra nguy cơ liên kết qua bối cảnh"]
    B -- "Có / Chưa rõ" --> D{"Có thể xác định người trực tiếp hoặc gián tiếp không?"}
    C --> E{"Có nguồn hoặc thuộc tính cho phép liên hệ đến người không?"}
    E -- "Có / Chưa chắc" --> D
    E -- "Không, theo đánh giá phù hợp" --> F["Có thể phân loại là phi cá nhân; ghi lại cơ sở"]
    D -- "Có / Chưa loại trừ rủi ro hợp lý" --> G["Quản lý theo yêu cầu đối với dữ liệu cá nhân"]
    D -- "Không, đã đánh giá khả năng nhận diện" --> F
    G --> H["Đánh giá lại khi mục đích, dữ liệu hoặc bên nhận thay đổi"]
    F --> H
~~~

Đây là **khung suy nghĩ**, không phải thuật toán thay thế phân tích pháp lý. Trường hợp chưa rõ nên giữ biện pháp bảo vệ phù hợp trong khi xác minh thêm, thay vì vội gắn nhãn “phi cá nhân”.

## 5. Giả danh hóa, ẩn danh hóa và tổng hợp dữ liệu

Ba kỹ thuật này thường bị gọi chung là “xóa thông tin cá nhân”, nhưng có kết quả khác nhau.

### 5.1. Giả danh hóa (*pseudonymization*)

Giả danh hóa thay thông tin nhận diện trực tiếp bằng một mã hoặc tách thông tin định danh ra khỏi tập dữ liệu nghiệp vụ. Ví dụ:

~~~text
Bảng tài khoản (giữ tách biệt, phân quyền chặt):
learner_id    full_name
L-842        Nguyễn A

Bảng tiến độ:
learner_id    lesson_id    completed
L-842        PD-009       true
~~~

Bảng tiến độ không còn tên nhưng vẫn nối được với bảng tài khoản. **Giả danh hóa giảm nguy cơ lộ danh tính; thông thường dữ liệu vẫn là dữ liệu cá nhân** nếu có thể liên kết lại.

Các hàm băm (*hash*) cũng không tự bảo đảm ẩn danh. Nếu băm email theo một cách có thể dò thử hoặc đối chiếu bằng cùng thuật toán, bên có dữ liệu bổ trợ có thể nhận diện lại. Hiệu quả phụ thuộc thiết kế kỹ thuật, quản lý khóa hoặc bí mật và khả năng tấn công trong thực tế.

### 5.2. Ẩn danh hóa (*anonymization*)

Ẩn danh hóa là quá trình xử lý để thông tin không còn có thể gắn với một cá nhân có thể xác định bằng những phương tiện hợp lý trong bối cảnh đánh giá. Việc đạt mức này cần đánh giá thận trọng: loại bỏ định danh trực tiếp, hạn chế thuộc tính hiếm, giảm khả năng nối nguồn và kiểm tra nguy cơ tái nhận diện.

Ví dụ, thay vì cung cấp lịch sử học của từng người, tổ chức có thể công bố tỷ lệ hoàn thành chung cho một khóa học với số người tham gia đủ lớn và không kèm các bộ lọc làm lộ từng cá nhân. Đây là **ứng viên dữ liệu ẩn danh**, không phải bảo đảm tuyệt đối chỉ vì nó được trình bày dưới dạng phần trăm.

Không tồn tại một ngưỡng số lượng nhóm cố định bảo đảm mọi dữ liệu đều ẩn danh. Rủi ro còn phụ thuộc phân bố dữ liệu, thuộc tính hiếm, thông tin bên ngoài và khả năng kết hợp nhiều truy vấn.

### 5.3. Tổng hợp dữ liệu (*aggregation*)

Tổng hợp là chuyển từ bản ghi chi tiết thành số đếm, trung bình, tổng hoặc tỷ lệ. Đây là **kỹ thuật xử lý**, không phải kết luận pháp lý về tính ẩn danh. Một thống kê “100% nhân viên của tổ chỉ có một người chưa hoàn thành bài học” vẫn có thể tiết lộ trạng thái của một cá nhân.

| Cách xử lý | Ví dụ | Kết luận thận trọng |
| --- | --- | --- |
| Xóa trường tên | Giữ mã người dùng và thời điểm truy cập | Có thể vẫn là dữ liệu cá nhân. |
| Thay tên bằng mã | Tách bảng ánh xạ định danh | Giả danh hóa; còn khả năng liên kết. |
| Băm email | Lưu \`hash(email)\` cố định | Có nguy cơ dò/đối chiếu; không mặc nhiên ẩn danh. |
| Gộp số liệu theo nhóm | Tỷ lệ hoàn thành theo đơn vị | Cần kiểm tra quy mô nhóm, thuộc tính hiếm và bộ lọc. |
| Ẩn danh đã đánh giá đầy đủ | Loại bỏ hoặc giảm thông tin nhận diện, kiểm tra rủi ro nối nguồn | Có thể là phi cá nhân theo bối cảnh đánh giá nếu mức ẩn danh đạt yêu cầu. |

### 5.4. Ví dụ: cùng một dữ liệu qua ba hình thức

Giả sử hệ thống ban đầu lưu:

~~~json
{
  "full_name": "Nguyen A",
  "learner_id": "L-842",
  "department": "Operations",
  "lesson": "Privacy",
  "completed": true
}
~~~

**Bản ghi gốc:** có thông tin liên quan đến một người cụ thể nên là dữ liệu cá nhân.

**Bản giả danh:** bỏ \`full_name\` nhưng giữ \`learner_id\`, còn bảng ánh xạ tại tổ chức nên vẫn có thể liên hệ đến cá nhân.

**Báo cáo tổng hợp:** “82% người học hoàn thành khóa” có thể giảm đáng kể khả năng nhận diện nếu dựa trên nhóm phù hợp và không thể truy ngược đến từng người bằng dữ liệu hoặc truy vấn kèm theo. Cần đánh giá trước khi coi báo cáo là phi cá nhân.

## 6. Các tình huống ranh giới trong công việc

| Tình huống | Phân tích khả năng nhận diện | Hướng xử lý |
| --- | --- | --- |
| Nhật ký \`user_id=123\` và thời gian đăng nhập | Hệ thống có thể nối \`user_id\` với một người. | Xem là dữ liệu cá nhân; giới hạn truy cập và thời hạn lưu. |
| Tệp chứa địa chỉ IP và thời điểm truy cập | Có thể kết hợp nhật ký hoặc dữ liệu bổ trợ để liên hệ đến người. | Đánh giá cụ thể; tránh mặc định phi cá nhân. |
| Thống kê CPU trung bình của máy chủ | Thông thường mô tả tài nguyên hệ thống. | Có thể là phi cá nhân nếu không kèm định danh/hoạt động người. |
| Điểm bài kiểm tra không có tên nhưng có mã nhân viên | Mã có thể nối về hồ sơ nhân sự. | Dữ liệu cá nhân; kiểm soát người nhận báo cáo. |
| Tổng số 500 lượt truy cập trong một ngày | Không nhất thiết xác định người nào. | Có thể phi cá nhân nếu không lưu dấu vết truy ngược liên quan. |
| Báo cáo kết quả lớp học chỉ có hai người | Chỉ cần thông tin bổ trợ đơn giản có thể suy ra từng người. | Đánh giá nguy cơ tiết lộ qua nhóm nhỏ; cân nhắc gộp nhóm hoặc ẩn bớt. |
| Email cá nhân được đăng công khai | Vẫn liên quan đến một người. | Đánh giá căn cứ, mục đích và giới hạn sử dụng. |
| Số lượng bán theo mã sản phẩm | Thông thường là dữ liệu nghiệp vụ. | Có thể phi cá nhân, nhưng cần xét ngữ cảnh cá nhân/hộ kinh doanh. |
| Điểm gợi ý do AI tạo cho từng tài khoản | Kết quả suy luận gắn với người có thể xác định. | Quản lý như dữ liệu cá nhân; kiểm tra tính chính xác và tác động. |
| Tập dữ liệu đã ẩn danh được ghép với dữ liệu vị trí mới | Ghép nguồn có thể tái nhận diện một số người. | Phân loại lại và đánh giá biện pháp bảo vệ. |

### Tình huống A: Khối phân tích muốn chia sẻ dữ liệu học tập

Nhóm dữ liệu chuẩn bị gửi cho nhà cung cấp một bảng có \`employee_code\`, \`lesson_code\`, \`score\` và \`completed_at\`. Họ đã xóa tên nên gọi bảng là phi cá nhân.

**Vấn đề:** \`employee_code\` có thể ánh xạ đến một nhân viên; lịch sử điểm theo thời gian cũng có thể làm một người trở nên khác biệt. Xóa tên chưa đủ để kết luận.

**Cách tiếp cận:** làm rõ mục đích bên nhận, xác định có thực sự cần dữ liệu cấp cá nhân không, giảm trường, phân quyền và áp dụng thỏa thuận bảo vệ phù hợp. Nếu chỉ cần so sánh hiệu quả khóa, có thể cân nhắc báo cáo tổng hợp với kiểm tra rủi ro tái nhận diện.

### Tình huống B: Báo cáo nhóm quá nhỏ

Bộ phận đào tạo đăng thống kê: “100% thành viên đội A (1 người) chưa hoàn thành khóa”. Dữ liệu trình bày dưới dạng tổng hợp, nhưng những người biết đội A gồm ai có thể xác định cá nhân bị nhắc tới.

**Bài học:** một bản ghi không cần chứa định danh để tiết lộ điều gì đó về cá nhân. Kích thước nhóm, độ hiếm và khả năng biết thành viên nhóm đều ảnh hưởng đến tính riêng tư.

### Tình huống C: Dữ liệu kỹ thuật có gắn tài khoản

Hệ thống lưu nhiệt độ thiết bị để phát hiện quá tải. Nếu dữ liệu chỉ liên quan đến thiết bị dùng chung, nó có thể là phi cá nhân. Nhưng khi một thiết bị được cấp cố định cho một nhân viên và nhật ký nhiệt độ đi kèm mã người sử dụng, tập dữ liệu có thể trở thành thông tin có khả năng liên hệ đến cá nhân trong bối cảnh đó.

**Bài học:** một loại dữ liệu mang tính kỹ thuật có thể thay đổi phân loại khi kết hợp với các thuộc tính khác.

## 7. Phân loại đúng giúp bảo vệ quyền riêng tư ở từng giai đoạn

Phân loại dữ liệu không phải nhãn dán làm một lần rồi giữ mãi. Nó là hoạt động quản trị gắn với **mục đích, luồng dữ liệu, bên xử lý và thời gian**.

| Giai đoạn vòng đời | Việc cần làm liên quan đến phân loại |
| --- | --- |
| **Xác định mục đích** | Liệt kê thông tin cần xử lý, người bị ảnh hưởng và lý do cần từng nhóm dữ liệu. |
| **Thu thập** | Tránh thu dữ liệu cá nhân không cần thiết; thiết kế biểu mẫu và thông báo minh bạch. |
| **Lưu trữ và sử dụng** | Gắn phân loại phù hợp, phân quyền, bảo vệ khóa liên kết và hạn chế dùng sai mục đích. |
| **Phân tích và suy luận** | Xem xét dữ liệu suy luận mới có gắn đến cá nhân không; đánh giá tác động từ kết luận phân tích. |
| **Tổng hợp hoặc ẩn danh** | Kiểm tra nguy cơ nhận diện, ghi lại phương pháp và đánh giá tính hiệu quả trước khi thay đổi phân loại. |
| **Chia sẻ** | Xác định bên nhận có thông tin bổ trợ nào; giới hạn dữ liệu, mục đích, quyền truy cập và nghĩa vụ liên quan. |
| **Lưu giữ và xóa** | Áp dụng thời hạn, quy trình xóa hoặc ẩn danh; xét bản sao, kho dữ liệu phân tích và bên nhận. |
| **Thay đổi bối cảnh** | Phân loại lại khi ghép nguồn, thêm trường, thay bên xử lý, đổi mục đích hoặc thay công nghệ. |

Đối với dữ liệu cá nhân, tổ chức cần đánh giá căn cứ xử lý, trách nhiệm thông báo và các quyền của chủ thể dữ liệu theo quy định áp dụng. Dữ liệu phi cá nhân không mặc nhiên “không cần bảo vệ”: nó vẫn có thể chứa bí mật thương mại, dữ liệu độc quyền hoặc thông tin quan trọng đối với an toàn vận hành.

## 8. Privacy by Design: thiết kế để cần ít dữ liệu cá nhân hơn

Một số lựa chọn thiết kế thường giúp giảm rủi ro:

1. **Thiết kế từ câu hỏi nghiệp vụ.** Nếu chỉ cần tỷ lệ hoàn thành khóa, hãy xem liệu có thể tính và xuất số liệu tổng hợp mà không chia sẻ bản ghi từng cá nhân.
2. **Giảm mức độ chi tiết.** Chỉ cần biết người học đã hoàn thành có thể không cần lưu mọi lần di chuyển chuột hoặc thời lượng từng giây.
3. **Tách định danh khỏi dữ liệu sử dụng.** Nếu phải xử lý bản ghi cấp người học, dùng mã phù hợp, kiểm soát chặt bảng ánh xạ và phân quyền.
4. **Hạn chế khả năng theo dõi xuyên ngữ cảnh.** Tránh sử dụng một định danh chung cho nhiều mục đích khi không cần thiết.
5. **Kiểm tra dữ liệu trước khi xuất.** Rà soát định danh trực tiếp, khóa nối, thuộc tính hiếm, nhóm nhỏ, siêu dữ liệu và khả năng người nhận có dữ liệu bổ trợ.
6. **Chọn hạn lưu và cơ chế xóa ngay từ đầu.** Không giữ bản ghi có thể nhận diện chỉ vì lưu trữ rẻ hoặc chưa biết có dùng sau này không.
7. **Đánh giá tác động khi rủi ro tăng.** Nếu dữ liệu được dùng để suy luận, chấm điểm, chia sẻ rộng hoặc đưa ra quyết định ảnh hưởng đến cá nhân, xem xét đánh giá tác động quyền riêng tư theo mức độ rủi ro và yêu cầu pháp luật.

Ví dụ, chức năng “gợi ý bài học tiếp theo” có thể hoạt động từ một tập đặc trưng hành vi tối thiểu trong tài khoản. Không nhất thiết phải sao chép toàn bộ lịch sử cá nhân vào mọi kho phân tích. Nếu cần theo dõi hiệu quả gợi ý ở cấp sản phẩm, báo cáo tổng hợp được đánh giá phù hợp có thể là lựa chọn tốt hơn việc xuất dữ liệu chi tiết.

## 9. Quy trình thực hành phân loại cho một tập dữ liệu

Giả sử bạn nhận bảng gồm:

~~~text
session_id | learner_id | course | minutes_watched | app_version
s01        | L-842      | PD009  | 18              | 5.2
s02        | L-151      | PD009  | 21              | 5.2
~~~

Hãy làm theo quy trình sau:

**Bước 1 — Mô tả mục đích.** Ví dụ: “Đo mức độ hoàn thành bài học nhằm hỗ trợ người học”. Nếu mục đích chỉ cần trạng thái hoàn thành, có thể không cần \`minutes_watched\`.

**Bước 2 — Tìm khả năng liên kết.** \`learner_id\` là khóa nối được đến tài khoản người học; \`session_id\` có thể liên kết với nhật ký phiên. Vì vậy, bảng đang có khả năng nhận diện gián tiếp.

**Bước 3 — Phân loại ở mức trường và tập dữ liệu.** \`app_version\` riêng lẻ có thể không liên quan đến cá nhân, nhưng xuất hiện trong bảng gắn \`learner_id\` thì bản ghi vẫn mang dữ liệu cá nhân. Không kết luận toàn bộ tập là phi cá nhân chỉ nhờ một số cột không định danh.

**Bước 4 — Chọn cách xử lý.** Với hoạt động cần bản ghi từng người, bảo vệ quyền truy cập và giữ đủ lâu theo mục đích. Với phân tích hiệu quả khóa ở mức tổng thể, có thể tạo báo cáo ít chi tiết hơn và kiểm tra nguy cơ nhận diện.

**Bước 5 — Đánh giá lại khi chia sẻ.** Trước khi gửi bảng cho đối tác, cần xem đối tác có thể nối \`session_id\` hoặc các thuộc tính hiếm với dữ liệu khác hay không. Việc gửi dữ liệu có thể làm thay đổi phạm vi rủi ro và trách nhiệm.

**Bước 6 — Lưu dấu quyết định.** Ghi lại người phụ trách, mục đích, cơ sở phân loại, dữ liệu bổ trợ đã xét, biện pháp bảo vệ và sự kiện cần đánh giá lại. Khi có thay đổi lớn hoặc không chắc chắn, chuyển để bộ phận phụ trách quyền riêng tư/pháp lý xem xét.

### Phiếu kiểm tra ngắn

| Câu hỏi | Câu trả lời cần có |
| --- | --- |
| Tập dữ liệu hỗ trợ mục đích nào? | Mục đích cụ thể, có thể kiểm chứng. |
| Trường nào gắn với cá nhân? | Trường trực tiếp, mã nối, thuộc tính hành vi/suy luận. |
| Có nguồn liên kết nào? | Khóa ánh xạ, nhật ký, dữ liệu khác và bên có thể truy cập. |
| Có thể giảm dữ liệu không? | Cột không cần, độ chi tiết, tần suất, thời hạn. |
| Khi xuất báo cáo có nguy cơ tái nhận diện? | Quy mô nhóm, tổ hợp hiếm, truy vấn lặp, dữ liệu bổ trợ. |
| Ai được nhận và dùng dữ liệu? | Vai trò, mục đích, phân quyền, yêu cầu bảo vệ. |
| Khi nào cần đánh giá lại? | Thay mục đích, ghép dữ liệu, chia sẻ mới, công nghệ mới. |

## 10. Những ngộ nhận thường gặp

| Ngộ nhận | Điều cần hiểu đúng |
| --- | --- |
| “Không có tên là dữ liệu phi cá nhân.” | Mã và tổ hợp thông tin vẫn có thể xác định một người. |
| “Mã băm hoặc ID ngẫu nhiên luôn là dữ liệu ẩn danh.” | Có thể có bảng ánh xạ, dò tìm hoặc khả năng liên kết. |
| “Dữ liệu công khai không cần bảo vệ quyền riêng tư.” | Dữ liệu công khai vẫn có thể là dữ liệu cá nhân; mục đích dùng phải được đánh giá. |
| “Dữ liệu tổng hợp luôn an toàn.” | Nhóm nhỏ, lọc chéo và thuộc tính hiếm có thể tiết lộ thông tin cá nhân. |
| “Chỉ thông tin nhạy cảm mới là dữ liệu cá nhân.” | Dữ liệu học tập, tài khoản, lịch sử hoạt động thông thường cũng có thể là dữ liệu cá nhân. |
| “Công ty sở hữu dữ liệu nên có thể dùng tùy ý.” | Tổ chức vẫn cần tuân thủ mục đích, căn cứ, trách nhiệm và quyền của cá nhân liên quan. |
| “Một khi đã là phi cá nhân thì mãi mãi như vậy.” | Việc có thêm dữ liệu hoặc công nghệ liên kết có thể thay đổi kết luận. |
| “Dữ liệu phi cá nhân không cần kiểm soát.” | Các yêu cầu bảo mật, thương mại, chất lượng và an toàn khác vẫn có thể áp dụng. |

## 11. Câu hỏi tự kiểm tra

**Câu 1.** Một bảng lưu \`user_id\` và lịch sử mua hàng, không lưu họ tên. Có chắc đây là dữ liệu phi cá nhân không?

**Gợi ý trả lời:** Không. Nếu \`user_id\` liên kết được tới một khách hàng hoặc cho phép theo dõi người đó, bảng có thể là dữ liệu cá nhân.

**Câu 2.** Vì sao băm địa chỉ email không đủ để kết luận dữ liệu đã ẩn danh?

**Gợi ý trả lời:** Có thể dò giá trị băm, đối chiếu với danh sách email hoặc dùng thông tin khác để liên kết lại. Phải đánh giá khả năng tái nhận diện thực tế.

**Câu 3.** Một báo cáo ghi “1 trong 1 thành viên phòng X chưa hoàn thành đào tạo”. Vì sao báo cáo tổng hợp này có thể gây rủi ro quyền riêng tư?

**Gợi ý trả lời:** Nhóm chỉ có một người nên thông tin tổng hợp vẫn có thể tiết lộ trạng thái của cá nhân đó.

**Câu 4.** Bạn cần phân tích tỷ lệ hoàn thành của 10.000 người học. Những lựa chọn thiết kế nào có thể giảm lượng dữ liệu cá nhân cần chia sẻ?

**Gợi ý trả lời:** Tính tỷ lệ trong hệ thống được phân quyền; chỉ xuất số liệu tổng hợp theo nhóm phù hợp; loại bỏ các cột và độ chi tiết không cần thiết; kiểm tra khả năng suy ra từng người.

**Câu 5.** Tập dữ liệu đã được đánh giá là ẩn danh trước đây. Sau đó tổ chức nhận được một kho dữ liệu bổ trợ rất chi tiết. Có cần xem xét lại không?

**Gợi ý trả lời:** Có. Khả năng liên kết và tái nhận diện có thể đã thay đổi; cần đánh giá lại và điều chỉnh phân loại hoặc biện pháp bảo vệ khi cần.

## 12. Tổng kết

Ranh giới giữa dữ liệu cá nhân và dữ liệu phi cá nhân nằm ở **mối liên hệ và khả năng nhận diện con người trong bối cảnh cụ thể**. Một bản ghi không tên vẫn có thể là dữ liệu cá nhân; một báo cáo tổng hợp vẫn có thể tiết lộ thông tin về người; và một tập dữ liệu có thể thay đổi phân loại khi được ghép với nguồn mới.

Đối với module **SECURITY_DATA_PROTECTION_PRIVACY**, phân loại đúng là nền tảng cho những quyết định kế tiếp: xác định mục đích và căn cứ xử lý, thu thập tối thiểu, thông báo minh bạch, hỗ trợ quyền của chủ thể dữ liệu, thiết kế *Privacy by Design*, quản lý chia sẻ, xác định thời hạn lưu giữ và xóa dữ liệu. Khi tác động hoặc rủi ro tăng, cần cân nhắc đánh giá tác động quyền riêng tư và ghi lại cơ sở quyết định.

**Hãy đánh giá khả năng nhận diện trước khi gắn nhãn “phi cá nhân”, và đánh giá lại mỗi khi dữ liệu hoặc bối cảnh xử lý thay đổi.**
