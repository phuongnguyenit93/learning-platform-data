# Phân biệt validation sản phẩm với kiểm tra hợp lệ dữ liệu đầu vào

Một ứng dụng đặt lịch tư vấn có biểu mẫu rất chặt chẽ: email đúng định dạng, giờ hẹn không nằm trong quá khứ, thời lượng nằm trong danh sách cho phép. Mọi trường hợp sai đều được báo rõ ràng. Tuy nhiên, ứng dụng chỉ cho đặt lịch từ 9:00 đến 17:00 trong khi nhóm người dùng mục tiêu thường làm ca ngày và cần gặp tư vấn viên sau 18:00. **Việc kiểm tra dữ liệu đầu vào có thể hoàn toàn đúng, nhưng sản phẩm vẫn chưa đáp ứng nhu cầu thực tế.**

Hai hoạt động thường cùng được gọi là “validation” trong giao tiếp kỹ thuật:

- **Product validation (xác nhận sản phẩm):** đánh giá sản phẩm có đáp ứng **nhu cầu và mục đích sử dụng dự kiến** trong bối cảnh thực tế hay không.
- **Input validation (kiểm tra tính hợp lệ của dữ liệu đầu vào):** kiểm tra dữ liệu nhận vào có đáp ứng **quy tắc được phép** về kiểu, cấu trúc, miền giá trị, quan hệ giữa các trường và điều kiện nghiệp vụ hay không.

Đây là hai phạm vi khác nhau. Trong mô-đun **VALIDATION_TESTING_FUNDAMENTALS**, hiểu đúng sự khác biệt giúp người học không nhầm giữa việc **xây dựng đúng sản phẩm cần thiết** với việc **lọc đúng dữ liệu của một trường**, từ đó biết chọn phương pháp kiểm thử, test case, dữ liệu và mức bao phủ phù hợp với rủi ro.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Định nghĩa product validation, input validation và chỉ ra đối tượng, căn cứ, phương pháp, bằng chứng của từng hoạt động.
2. Phân biệt hai cách dùng từ “validation” với **verification** (xác minh theo đặc tả) mà không đánh đồng chức danh, cấp độ hay kỹ thuật kiểm thử.
3. Nhận ra một hệ thống có thể **kiểm tra đầu vào đúng** nhưng **không phù hợp nhu cầu sử dụng**; hoặc có ý tưởng sản phẩm phù hợp nhưng **xử lý đầu vào không an toàn/không đúng**.
4. Viết quy tắc kiểm tra dữ liệu có thể kiểm thử, phân tích lớp hợp lệ/không hợp lệ và giá trị biên.
5. Thiết kế hoạt động xác nhận sản phẩm bằng tác vụ thực tế, người dùng đại diện và bằng chứng định tính/định lượng.
6. Phân loại kết quả kiểm thử và rủi ro khi dữ liệu bị từ chối, lỗi nghiệp vụ xảy ra hoặc người dùng không đạt mục tiêu.

## 2. Ba câu hỏi dễ bị trộn lẫn

Trước hết, hãy tách ba câu hỏi:

| Khái niệm | Câu hỏi cốt lõi | Đối tượng cần đánh giá | Ví dụ với ứng dụng đặt lịch |
|---|---|---|---|
| **Verification – xác minh** | “Chúng ta đã làm đúng theo yêu cầu được chỉ định chưa?” | Tài liệu, thiết kế, mã, chức năng, thuộc tính sản phẩm đối chiếu với đặc tả | Đặc tả quy định chỉ cho đặt lịch tối đa 90 ngày tới; hệ thống có thực hiện đúng không? |
| **Product validation – xác nhận sản phẩm** | “Giải pháp có đáp ứng nhu cầu sử dụng dự kiến trong bối cảnh thực tế không?” | Sản phẩm/giải pháp và kết quả người dùng đạt được | Khách hàng làm ca ngày có thể đặt được lịch tư vấn phù hợp cuộc sống của họ không? |
| **Input validation – kiểm tra đầu vào** | “Giá trị nhận vào có thỏa các điều kiện được phép không?” | Dữ liệu của một request, biểu mẫu, tệp, sự kiện hay thông điệp | Trường thời gian có định dạng hợp lệ, có múi giờ và không nằm trong quá khứ không? |

**Verification và product validation** là hai mục đích đánh giá chất lượng ở cấp sản phẩm hoặc sản phẩm công việc. **Input validation** thường là một chức năng/quy tắc cần triển khai trong phần mềm; bản thân chức năng này có thể được **verification** thông qua test. Sản phẩm có input validation tốt cũng góp phần vào trải nghiệm và an toàn, nhưng **không tự đủ** để kết luận product validation đạt.

Từ “validate” trong API, biểu mẫu, tên hàm hay log thường ám chỉ **kiểm tra dữ liệu đầu vào**. Từ “validation” trong yêu cầu sản phẩm, thiết kế nghiên cứu người dùng hoặc quá trình xác nhận nhu cầu thường ám chỉ **product validation**. Muốn hiểu chính xác, hãy hỏi: **đang đánh giá cái gì, dựa trên tiêu chí nào, với bằng chứng gì?**

## 3. Product validation: sản phẩm có phục vụ đúng nhu cầu?

### 3.1. Định nghĩa và phạm vi

**Product validation** là hoạt động xác nhận, bằng bằng chứng phù hợp, rằng sản phẩm đáp ứng **nhu cầu sử dụng dự kiến** trong bối cảnh được xác định. Nó thường xem xét cả:

- **Đúng vấn đề:** nhu cầu người dùng có thực sự tồn tại và quan trọng?
- **Đúng đối tượng:** sản phẩm có phục vụ nhóm người dùng mục tiêu, bao gồm người có điều kiện sử dụng đặc thù?
- **Đúng bối cảnh:** có hoạt động tốt trên thiết bị, thời gian, môi trường, năng lực và quy trình làm việc thực tế?
- **Đạt kết quả:** người dùng có hoàn thành tác vụ, hiểu kết quả, tránh rủi ro và đạt mục tiêu mong muốn?
- **Phù hợp về tổng thể:** sự kết hợp giữa chức năng, khả dụng, hiệu năng, an toàn, độ tin cậy và chi phí sử dụng có chấp nhận được?

Một nhóm có thể triển khai chính xác tất cả yêu cầu đã viết nhưng vẫn xây dựng **một giải pháp không giải quyết đúng nhu cầu**. Khi đó, verification theo đặc tả có thể thành công, trong khi product validation chưa đạt.

### 3.2. Căn cứ và bằng chứng

Product validation cần xác định **nhu cầu, đối tượng và bối cảnh** trước khi kết luận. Các nguồn bằng chứng thường dùng:

1. **Khảo sát bối cảnh:** phỏng vấn, quan sát quy trình thực tế, phân tích những trở ngại người dùng gặp phải.
2. **Thử nguyên mẫu (prototype):** cho người dùng mục tiêu hoàn thành tác vụ với mô hình giao diện/quy trình trước khi phát triển đầy đủ.
3. **Usability testing:** quan sát người dùng thực hiện tác vụ, đo tỷ lệ hoàn thành, số lỗi thao tác, thời gian, mức độ cần trợ giúp.
4. **Thử nghiệm thực địa/pilot:** triển khai giới hạn cho nhóm đại diện, thu phản hồi và số liệu sử dụng thực tế.
5. **Kiểm thử chấp nhận theo nhu cầu sử dụng:** các tình huống nghiệp vụ thực tế do người có thẩm quyền/người dùng đại diện đánh giá.
6. **Quan sát sau phát hành:** mức hoàn thành tác vụ, tỷ lệ bỏ dở, sự cố, phản hồi hỗ trợ và hiệu quả sử dụng lâu dài.

Tùy loại sản phẩm, validation có thể cần chứng cứ chuyên ngành, kiểm thử ngoài hiện trường hoặc người đại diện nghiệp vụ. Một lần người dùng nói “giao diện đẹp” **không đủ** để chứng minh đáp ứng nhu cầu; ngược lại, một chỉ số cao cũng phải được giải thích dựa trên mẫu người tham gia và điều kiện đo.

### 3.3. Tiêu chí sản phẩm phải gắn với kết quả người dùng

Ví dụ nhóm phát triển ứng dụng đặt lịch cho người làm ca ngày có giả thuyết: “Người dùng có thể tự đặt lịch tư vấn ngoài giờ làm việc mà không cần gọi điện”.

Có thể xây dựng **tiêu chí nghiên cứu minh họa**:

| Mã | Nhu cầu dự kiến | Bằng chứng product validation | Ví dụ tiêu chí được nhóm thống nhất trước khi thử |
|---|---|---|---|
| PV-01 | Tìm được giờ tư vấn ngoài giờ hành chính | Người tham gia mục tiêu tìm và chọn lịch 19:00–21:00 | Ít nhất 8/10 người tham gia trong đợt thử hoàn thành tác vụ mà không cần trợ giúp |
| PV-02 | Hiểu rõ múi giờ và giờ hẹn | Quan sát người dùng ở hai múi giờ, hỏi lại thời điểm hẹn | Không có sai lệch giờ hẹn nghiêm trọng trong các tác vụ thử |
| PV-03 | Biết chắc đã đặt lịch thành công | Quan sát màn hình xác nhận, email/thông báo và khả năng xem lại lịch | Người tham gia nêu đúng ngày, giờ, kênh gặp và trạng thái đặt lịch |
| PV-04 | Đổi/hủy lịch khi ca làm thay đổi | Cho người dùng thực hiện yêu cầu đổi/hủy trong tình huống thực tế | Tác vụ hoàn thành đúng chính sách, không cần quy trình thủ công bất hợp lý |

**Các ngưỡng trên chỉ là ví dụ do nhóm đặt để ra quyết định trong một cuộc thử nghiệm nhỏ**, không phải chuẩn thống kê hoặc tiêu chuẩn bắt buộc. Kết quả 8/10 không chứng minh tỷ lệ thành công 80% cho toàn bộ thị trường. Cần đánh giá tính đại diện của mẫu, mức độ nghiêm trọng của thất bại và lặp lại kiểm chứng khi cần.

## 4. Input validation: dữ liệu có thỏa quy tắc được phép?

### 4.1. Định nghĩa và mục đích

**Input validation** kiểm tra dữ liệu đầu vào **trước khi hệ thống sử dụng dữ liệu đó theo cách có thể gây tác động**. Mục đích là phát hiện trường hợp sai kiểu, sai cấu trúc, ngoài giới hạn, thiếu thông tin hoặc vi phạm ràng buộc liên quan.

Đối tượng của input validation có thể là:

- Giá trị người dùng nhập trên form web/mobile.
- JSON body, query string, header hoặc tham số URL của API.
- Dòng dữ liệu đọc từ CSV/Excel, dữ liệu import hoặc thông điệp từ hàng đợi.
- Webhook từ đối tác, bản ghi đồng bộ hoặc dữ liệu trả về từ dịch vụ khác.
- Dữ liệu đưa vào xử lý theo lô, kể cả dữ liệu đã tồn tại nhưng chuyển sang quy trình mới.

**Mọi đầu vào đến từ ranh giới tin cậy đều cần được xử lý thận trọng.** Việc có form kiểm tra trên trình duyệt không có nghĩa backend được phép tin dữ liệu, vì client có thể bỏ qua kiểm tra hoặc gửi request trực tiếp.

### 4.2. Những nhóm điều kiện thường gặp

| Nhóm kiểm tra | Câu hỏi | Ví dụ |
|---|---|---|
| **Hiện diện** | Trường bắt buộc có giá trị chưa? | Email không được thiếu hoặc chỉ có khoảng trắng |
| **Kiểu dữ liệu** | Đúng kiểu mong đợi không? | Thời lượng là số nguyên, không phải chuỗi “30 phút” hoặc giá trị boolean |
| **Cấu trúc/cú pháp** | Chuỗi có thể phân tích theo định dạng quy định không? | Timestamp ISO 8601/RFC 3339 có thông tin múi giờ |
| **Độ dài/kích thước** | Có vượt giới hạn cho phép không? | Nội dung ghi chú không dài quá 500 ký tự theo đặc tả |
| **Miền giá trị** | Giá trị trong khoảng/tập hợp cho phép không? | Thời lượng chỉ được 30 hoặc 60 phút |
| **Quan hệ giữa các trường** | Các trường có nhất quán không? | Thời điểm kết thúc phải sau thời điểm bắt đầu |
| **Quy tắc nghiệp vụ** | Trạng thái hiện tại có cho phép thao tác không? | Không thể đặt giờ đã kín hoặc thuộc dịch vụ không hỗ trợ |
| **Tính toàn vẹn tham chiếu** | ID có tồn tại và có thể dùng trong ngữ cảnh này không? | Mã chuyên viên phải tham chiếu đến chuyên viên có lịch khả dụng |

Cần phân biệt **cú pháp hợp lệ** với **ý nghĩa hợp lệ**: chuỗi **2027-02-15T19:00:00+07:00** có thể là timestamp hợp lệ, nhưng khung 19:00 chưa chắc được dịch vụ cung cấp. Ngược lại, một lịch 19:00 **cần thiết với người dùng** nhưng chưa có trong sản phẩm là vấn đề của product validation, không tự động là “đầu vào sai”.

### 4.3. Input validation liên quan nhưng khác các cơ chế khác

- **Parsing (phân tích cú pháp):** chuyển dữ liệu thô thành cấu trúc. Parse thành công **chưa đủ** để kết luận giá trị hợp lệ về miền hoặc nghiệp vụ.
- **Normalization (chuẩn hóa):** xử lý biểu diễn theo chính sách, ví dụ bỏ khoảng trắng đầu/cuối email. Không tự ý biến đổi dữ liệu có thể làm đổi ý nghĩa như tên riêng hoặc mã định danh phân biệt hoa/thường.
- **Sanitization/encoding:** xử lý hoặc mã hóa dữ liệu cho ngữ cảnh sử dụng/hiển thị. Input validation **không thay thế** mã hóa đầu ra chống XSS hay truy vấn tham số hóa chống SQL injection.
- **Authentication/authorization:** xác nhận danh tính và quyền thực hiện thao tác. Một **appointment_id** đúng cú pháp chưa có nghĩa người gửi được xem/sửa lịch đó.
- **Kiểm soát đồng thời và tính nhất quán giao dịch:** giờ hẹn hợp lệ tại lúc kiểm tra vẫn có thể bị người khác đặt trước lúc ghi. Cần ràng buộc và cập nhật nguyên tử/transaction, không chỉ kiểm tra đầu vào.
- **Error handling:** trả lỗi có cấu trúc và thông báo hữu ích khi dữ liệu không hợp lệ; không lộ chi tiết nội bộ hoặc dữ liệu nhạy cảm.

Input validation là một lớp bảo vệ **cần thiết**, nhưng không phải lời bảo đảm an toàn tổng thể.

## 5. Bảng so sánh trọng tâm

| Tiêu chí | Product validation | Input validation |
|---|---|---|
| Mục tiêu | Xác nhận sản phẩm giải quyết nhu cầu sử dụng dự kiến | Đảm bảo dữ liệu được phép đưa vào xử lý thỏa các ràng buộc |
| Cấp độ | Sản phẩm, dịch vụ, hành trình sử dụng, kết quả nghiệp vụ | Trường, thông điệp, request, tệp, sự kiện, quy tắc liên trường |
| Căn cứ | Người dùng mục tiêu, tác vụ, bối cảnh, kết quả mong muốn | Schema, hợp đồng API, quy tắc miền và nghiệp vụ đã duyệt |
| Câu hỏi | “Người dùng có làm được điều họ cần không?” | “Giá trị này có thuộc tập hợp được chấp nhận không?” |
| Thời điểm | Khi tìm hiểu nhu cầu, làm prototype, pilot, vận hành | Mỗi lần dữ liệu vào các ranh giới/luồng xử lý cần kiểm soát |
| Phương pháp | Nghiên cứu người dùng, thử tác vụ, khảo sát, quan sát, pilot, số liệu sử dụng | Validation rules, parser, schema, unit/API test, phân lớp và giá trị biên |
| Bằng chứng | Kết quả tác vụ, quan sát người dùng, phản hồi, chỉ số sử dụng, báo cáo hiện trường | Accepted/rejected input, lỗi trường, trạng thái API, log và kết quả test |
| Dấu hiệu thất bại | Sản phẩm không đáp ứng tác vụ hoặc nhu cầu quan trọng | Dữ liệu sai được chấp nhận, dữ liệu đúng bị từ chối hoặc báo lỗi không phù hợp |
| Người tham gia | Product, UX, BA, chuyên gia nghiệp vụ, người dùng đại diện, QA/tester | Developer, tester, backend/API owner, chuyên gia bảo mật, BA |
| Điều **không** thể tự chứng minh | Mọi test code đều pass hoặc mọi quy tắc đầu vào đều đúng | Sản phẩm là lựa chọn phù hợp nhất với người dùng |

**Ví dụ đối chứng:** “Email người dùng đúng định dạng” là input validation; “Người dùng nhận và hiểu được xác nhận lịch hẹn trong điều kiện sử dụng của họ” là product validation. Cả hai đều quan trọng, nhưng tiêu chí và bằng chứng khác nhau.

## 6. Tình huống xuyên suốt: ứng dụng đặt lịch tư vấn

### 6.1. Bối cảnh và đặc tả thử nghiệm

Giả sử nhóm dự định phục vụ người làm ca ngày và người ở nhiều múi giờ. Phạm vi minh họa có các quy tắc kỹ thuật:

| ID | Quy tắc của API đặt lịch | Phạm vi |
|---|---|---|
| **IV-01** | Email là chuỗi có định dạng tối thiểu chấp nhận được theo chính sách của hệ thống, không rỗng | Input validation |
| **IV-02** | Thời gian bắt đầu là timestamp có offset múi giờ rõ ràng | Input validation |
| **IV-03** | Thời gian bắt đầu phải lớn hơn thời điểm hiện tại và không xa quá 90 ngày | Input validation |
| **IV-04** | Thời lượng chỉ được 30 hoặc 60 phút, phải có kiểu số nguyên | Input validation |
| **BR-01** | Khung giờ đặt phải còn trống, chuyên viên được chọn phải cung cấp dịch vụ này | Quy tắc nghiệp vụ và tính nhất quán khi ghi |
| **PV-01** | Người làm ca ngày có thể hoàn tất đặt lịch phù hợp ngoài giờ làm việc | Product validation |
| **PV-02** | Người dùng hiểu giờ hẹn và múi giờ, biết cách sửa/hủy khi cần | Product validation |

IV-01…IV-04 là yêu cầu kỹ thuật **giả định cho bài học**; một hệ thống thực cần đặc tả email chặt chẽ hơn, chính sách giờ hẹn, bảo mật dữ liệu, chống đặt trùng và quy định lưu trữ thông tin. **BR-01** được tách ra vì kiểm tra giờ còn trống thường phải kết hợp trạng thái dữ liệu và cơ chế đặt chỗ nguyên tử. **PV-01/PV-02** là nhu cầu được đánh giá với người dùng, không phải hai lệnh kiểm tra cú pháp.

### 6.2. Bốn bước có mục đích khác nhau

~~~text
Người dùng cần đặt được lịch phù hợp ca làm
                    |
           [PRODUCT VALIDATION]
   Nghiên cứu nhu cầu, thử tác vụ,
     đánh giá kết quả sử dụng
                    |
         Sản phẩm nhận request
                    |
           [INPUT VALIDATION]
   Kiểm tra kiểu, định dạng, giới hạn
                    |
       [BUSINESS RULE + AUTH]
  Quyền truy cập, giờ trống, trạng thái
                    |
        Ghi lịch bằng giao dịch an toàn
                    |
              [VERIFICATION]
 Đối chiếu hành vi với yêu cầu đã duyệt
~~~

Sơ đồ thể hiện **mối liên hệ logic**, không có nghĩa các hoạt động luôn xảy ra đúng thứ tự như một dây chuyền một chiều. Product validation cũng có thể diễn ra **trước** khi xây ứng dụng, **trong** thử nghiệm và **sau** khi triển khai; verification có thể bắt đầu từ tài liệu thiết kế.

### 6.3. Dữ liệu có cú pháp hợp lệ nhưng không đáp ứng nhu cầu

Giả sử API chấp nhận timestamp **2027-02-15T19:00:00+07:00** vì đúng định dạng, có múi giờ và nằm trong cửa sổ đặt lịch. Sau đó bộ kiểm tra khả dụng từ chối với thông điệp “chỉ phục vụ 9:00–17:00”.

Kết luận đúng ở từng góc nhìn:

- **Input validation:** dữ liệu thời gian có thể **hợp lệ**; không được gán lỗi “định dạng ngày sai”.
- **Business rule:** yêu cầu đặt giờ 19:00 có thể **không được phép theo chính sách hiện hành**.
- **Verification:** nếu đặc tả quy định chỉ 9:00–17:00 và phần mềm từ chối đúng, việc đối chiếu theo đặc tả **có thể đạt**.
- **Product validation:** nếu nhóm người dùng mục tiêu không thể đặt lịch phù hợp vì chỉ rảnh 19:00–21:00, **sản phẩm chưa đáp ứng nhu cầu quan trọng**.

Nhóm phải quyết định thay đổi chính sách, đối tượng phục vụ, cách đặt lịch hoặc giải pháp sản phẩm. Việc “nới validation” trên API **không giải quyết được** nếu không có chuyên viên thật sự phục vụ lúc 19:00.

### 6.4. Dữ liệu sai được chấp nhận, dù tính năng được người dùng thích

Ngược lại, ứng dụng có nhiều ca tối, giao diện thuận tiện, nhưng API chấp nhận thời lượng **-30 phút** hoặc timestamp không có múi giờ rồi tự đoán theo máy chủ. Ý tưởng sản phẩm có thể phù hợp với người dùng, nhưng **input validation đang có khiếm khuyết** và có nguy cơ làm sai lịch. Cần sửa quy tắc đầu vào và kiểm thử lại; không thể viện dẫn “người dùng thích ứng dụng” để coi yêu cầu kỹ thuật đã đạt.

## 7. Ví dụ triển khai input validation phía máy chủ

Đoạn mã dưới đây dùng Python tiêu chuẩn để minh họa **một tầng kiểm tra dữ liệu của request**. Nó tách dữ liệu hợp lệ khỏi thông báo lỗi theo trường, dùng thời điểm hiện tại được truyền từ ngoài để test có thể lặp lại và từ chối timestamp thiếu múi giờ.

~~~python
from datetime import datetime, timedelta


def validate_booking_input(payload: object, *, now: datetime):
    """Trả về (data_đã_chuẩn_hóa, errors).

    Ví dụ giáo dục, không phải thư viện xác minh email
    hoặc hệ thống đặt lịch hoàn chỉnh.
    """
    if now.tzinfo is None or now.utcoffset() is None:
        raise ValueError("now phải có múi giờ")

    if not isinstance(payload, dict):
        return None, {"body": "Dữ liệu phải là đối tượng JSON"}

    errors = {}

    email_raw = payload.get("email")
    if not isinstance(email_raw, str):
        errors["email"] = "Email là trường bắt buộc dạng chuỗi"
        email = None
    else:
        email = email_raw.strip()
        # Điều kiện cú pháp tối thiểu minh họa, không kiểm tra email có thật.
        if (
            not email
            or len(email) > 254
            or any(ch.isspace() for ch in email)
            or email.count("@") != 1
            or "." not in email.split("@", 1)[1]
        ):
            errors["email"] = "Email không đúng quy tắc đầu vào"

    duration = payload.get("duration_minutes")
    if type(duration) is not int or duration not in (30, 60):
        errors["duration_minutes"] = "Thời lượng phải là 30 hoặc 60 phút"

    start_raw = payload.get("start_at")
    start_at = None
    if not isinstance(start_raw, str):
        errors["start_at"] = "Giờ bắt đầu phải là chuỗi timestamp"
    else:
        try:
            start_at = datetime.fromisoformat(
                start_raw.replace("Z", "+00:00")
            )
        except ValueError:
            errors["start_at"] = "Timestamp không phân tích được"
        else:
            if start_at.tzinfo is None or start_at.utcoffset() is None:
                errors["start_at"] = "Timestamp phải có múi giờ"
            elif not now < start_at <= now + timedelta(days=90):
                errors["start_at"] = "Giờ hẹn phải trong 90 ngày tới"

    if errors:
        return None, errors

    return {
        "email": email,
        "duration_minutes": duration,
        "start_at": start_at,
    }, {}
~~~

**Giới hạn cố ý của ví dụ:** đây là bộ kiểm tra tối thiểu về kiểu, định dạng và miền giá trị. Cách kiểm tra email chỉ minh họa ràng buộc chấp nhận dữ liệu và **không thay thế** parser email chuẩn, xác minh hộp thư, giới hạn độ dài theo hệ thống hoặc chính sách chống lạm dụng. Để có chuẩn timestamp nghiêm ngặt (ví dụ bắt buộc RFC 3339 và không chấp nhận định dạng rút gọn), cần kiểm tra thêm cú pháp thô bằng parser/schema phù hợp. Phần kiểm tra **quyền, lịch trống, chuyên viên, giới hạn đặt lịch theo người dùng, rate limiting và transaction chống đặt trùng** thuộc các tầng khác.

Khi triển khai thực tế, phản hồi API có thể dùng HTTP **400/422** cho trường hợp input không hợp lệ tùy contract của tổ chức; **409 Conflict** có thể phù hợp cho xung đột trạng thái như khung giờ vừa được đặt. Không có một quy tắc trả mã lỗi duy nhất áp dụng cho mọi API; quan trọng là **nhất quán với hợp đồng** và đủ thông tin cho người dùng xử lý.

### 7.1. Kiểm tra minh họa bằng assertion

Để ca thử không phụ thuộc đồng hồ thực, dùng thời điểm cố định:

~~~python
from datetime import datetime

FIXED_NOW = datetime.fromisoformat("2027-01-10T10:00:00+07:00")

valid = {
    "email": "an@example.com",
    "start_at": "2027-01-10T19:00:00+07:00",
    "duration_minutes": 30,
}

data, errors = validate_booking_input(valid, now=FIXED_NOW)
assert errors == {}
assert data is not None

wrong_duration = {**valid, "duration_minutes": -30}
_, errors = validate_booking_input(wrong_duration, now=FIXED_NOW)
assert "duration_minutes" in errors

# Python coi bool là kiểu con của int, nên kiểm tra type(...) is int.
bool_duration = {**valid, "duration_minutes": True}
_, errors = validate_booking_input(bool_duration, now=FIXED_NOW)
assert "duration_minutes" in errors

missing_offset = {
    **valid,
    "start_at": "2027-01-10T19:00:00",
}
_, errors = validate_booking_input(missing_offset, now=FIXED_NOW)
assert "start_at" in errors

past_time = {**valid, "start_at": "2027-01-09T19:00:00+07:00"}
_, errors = validate_booking_input(past_time, now=FIXED_NOW)
assert "start_at" in errors
~~~

Ở đây, câu **“valid passed” chỉ khẳng định các kiểm tra đầu vào IV-01…IV-04 đã đạt trong ca chạy**. Nó không khẳng định khung 19:00 còn trống, người dùng có quyền đặt, hệ thống có thể ghi giao dịch hay sản phẩm đáp ứng nhu cầu.

## 8. Thiết kế test case: hai mục tiêu, hai bộ bằng chứng

### 8.1. Test input validation với lớp tương đương và giá trị biên

Với cùng dữ liệu được neo tại **2027-01-10 10:00 UTC+07**, có thể lập bộ ca thử:

| Test ID | Thay đổi dữ liệu so với request hợp lệ | Expected result | Ràng buộc |
|---|---|---|---|
| IV-T01 | Email **an@example.com**, giờ **2027-01-10 19:00+07**, thời lượng 30 | Chấp nhận ở tầng input validation | IV-01…IV-04 |
| IV-T02 | Thiếu email | Từ chối, báo lỗi trường email | IV-01 |
| IV-T03 | Email chỉ có khoảng trắng | Từ chối, báo lỗi trường email | IV-01 |
| IV-T04 | Thời lượng **-30** | Từ chối, báo lỗi thời lượng | IV-04 |
| IV-T05 | Thời lượng **True** (JSON boolean) | Từ chối vì sai kiểu/sai tập giá trị | IV-04 |
| IV-T06 | Timestamp **2027-01-10T19:00:00** không offset | Từ chối vì thiếu múi giờ | IV-02 |
| IV-T07 | Giờ bắt đầu **bằng** FIXED_NOW | Từ chối vì không ở tương lai | IV-03 |
| IV-T08 | Giờ bắt đầu ngay trước FIXED_NOW | Từ chối vì quá khứ | IV-03 |
| IV-T09 | Giờ bắt đầu đúng **90 ngày sau** FIXED_NOW | Chấp nhận nếu các trường khác hợp lệ | IV-03 tại biên trên |
| IV-T10 | Giờ bắt đầu **90 ngày + 1 giây** sau FIXED_NOW | Từ chối vì vượt giới hạn | IV-03 ngoài biên |
| IV-T11 | Body là một mảng JSON, không phải đối tượng | Từ chối, báo lỗi body | Kiểu cấu trúc |
| IV-T12 | Email vượt giới hạn 254 ký tự | Từ chối, báo lỗi độ dài email | IV-01 |

Khi kiểm thử API thực tế, phải ghi rõ request, response, mã HTTP, schema thông báo lỗi, phiên bản build và trạng thái dữ liệu. **Một test bị từ chối đúng như mong đợi là test PASS**, không phải một failure của phần mềm.

Để tăng chất lượng bao phủ, cần thêm test fuzzing có kiểm soát, dữ liệu Unicode, ký tự đặc biệt, chuỗi rất dài, dữ liệu lồng sâu và các kiểu JSON ngoài dự kiến; đồng thời giới hạn kích thước body ở tầng hạ tầng để tránh cạn tài nguyên.

### 8.2. Test quy tắc nghiệp vụ và tính nhất quán

Một request có thể vượt qua **toàn bộ input validation** nhưng vẫn phải bị từ chối đúng vì vi phạm trạng thái nghiệp vụ:

| Test ID | Tình huống | Expected result |
|---|---|---|
| BR-T01 | Giờ hẹn đúng cú pháp, nhưng chuyên viên không làm việc tại giờ đó | Không tạo lịch; thông báo “giờ này chưa được cung cấp” hoặc gợi ý giờ khác theo đặc tả |
| BR-T02 | Giờ hẹn đúng cú pháp, nhưng vừa có người đặt trước | Không tạo hai lịch trùng; phản hồi xung đột và gợi ý thay thế |
| BR-T03 | Người A gửi yêu cầu sửa lịch thuộc người B | Từ chối theo phân quyền, không tiết lộ thông tin lịch của B |
| BR-T04 | Cùng yêu cầu được gửi lại sau timeout | Xử lý lặp đúng chính sách idempotency, không đặt hai lần ngoài ý muốn |

Các test này không nên bị gom tất cả vào nhãn “email/date validation”. Chúng kiểm tra **nghiệp vụ, authorization và tính nhất quán giao dịch**. Nếu API cho phép đặt trùng, việc sửa regex ngày tháng không giải quyết lỗi.

### 8.3. Thiết kế hoạt động product validation

Đối với PV-01/PV-02, không thể chỉ gửi request giả lập rồi kiểm tra mã HTTP. Cần kiểm tra **tác vụ hoàn chỉnh** với người đại diện.

**Nghiên cứu minh họa:** mời 10 người thật thuộc nhóm làm ca ngày (ví dụ mẫu nghiên cứu nhỏ), cung cấp mô tả tình huống “Bạn muốn gặp tư vấn viên lúc 19:30 ngày đã chọn, hãy tự đặt lịch và xác nhận giờ hẹn”. Người điều phối quan sát mà không dẫn đường.

| Quan sát cần thu | Ví dụ câu hỏi đánh giá | Bằng chứng |
|---|---|---|
| Khám phá lịch phù hợp | Người tham gia có tìm thấy khung 19:30 không? | Số người tìm thấy, bước thao tác, trở ngại |
| Hoàn thành tác vụ | Có đặt xong và hiểu đã thành công không? | Tỷ lệ hoàn thành, thời gian, video/ghi chú có sự đồng ý |
| Nhận thức về thời gian | Có hiểu đúng giờ địa phương và múi giờ không? | Người tham gia diễn đạt lại giờ hẹn |
| Sửa sai và phục hồi | Nếu chọn nhầm giờ, có đổi/hủy được không? | Bước phục hồi, tỷ lệ phải nhờ hỗ trợ |
| Mức phù hợp đời sống | Lịch cung cấp có phù hợp ca làm và điều kiện liên lạc không? | Phỏng vấn sau tác vụ, chủ đề phản hồi |

Trước khi thử, nhóm đặt ra tiêu chí và xác định điều gì khiến kết quả **không chấp nhận được** (ví dụ người dùng xác nhận sai giờ, không có ca tư vấn ngoài giờ). Sau thử, phân tích **nguyên nhân người dùng không đạt tác vụ** và đề xuất thay đổi sản phẩm.

**Điều kiện diễn giải:** 10 người là quy mô nghiên cứu minh họa để tìm vấn đề, không tạo suy luận thống kê chắc chắn cho mọi người dùng. Người tham gia cần đại diện cho phân khúc mục tiêu; kết quả phụ thuộc phiên bản prototype, mức hỗ trợ, môi trường và bối cảnh. Có thể phải lặp lại với mẫu lớn hơn hoặc trong pilot thật.

### 8.4. Ma trận bằng chứng mẫu

| Mục tiêu/yêu cầu | Phương pháp | Bằng chứng cần có | Trạng thái minh họa |
|---|---|---|---|
| IV-01…IV-04 | Unit/API test IV-T01…IV-T12 | Test run, request/response, báo lỗi theo trường | Chưa chạy |
| BR-01 | Test tích hợp và chạy đồng thời BR-T01…BR-T04 | Trạng thái lưu lịch, log giao dịch, kết quả quyền truy cập | Chưa chạy |
| PV-01 | Usability test với người làm ca ngày | Tác vụ thực hiện, khả năng đặt lịch ngoài giờ, phản hồi | Chưa nghiên cứu |
| PV-02 | Thử hiểu múi giờ và đổi/hủy lịch | Thời gian người dùng hiểu, tỷ lệ thành công và vấn đề quan sát | Chưa nghiên cứu |

Các trạng thái trên **không phải kết quả đo thực tế**. Chúng cho thấy cần hai loại bằng chứng khác nhau. Một báo cáo “IV-T01…IV-T12 pass” không thể thay thế bằng chứng PV-01/PV-02.

## 9. Bốn tình huống để tránh suy luận nhầm

Hãy hình dung hai trục độc lập: **quy tắc đầu vào được triển khai đúng hay sai** và **sản phẩm có đáp ứng nhu cầu dự kiến hay không**.

| | Product validation: đáp ứng nhu cầu | Product validation: chưa đáp ứng nhu cầu |
|---|---|---|
| **Input validation đúng** | Người dùng đặt được lịch tối; thời gian và dữ liệu được kiểm soát đúng | Form từ chối dữ liệu sai đúng quy định nhưng không có lịch tối để người làm ca ngày sử dụng |
| **Input validation sai** | Người dùng có thể tìm lịch phù hợp, nhưng API vẫn nhận thời lượng âm hoặc giờ thiếu múi giờ | Không có lịch phù hợp và API vẫn có lỗi kiểm tra đầu vào |

Bảng này thể hiện **khả năng đồng thời tồn tại** của hai kết quả; để kết luận từng ô cho một sản phẩm thật, vẫn phải có dữ liệu và bằng chứng tương ứng.

Các ví dụ dễ nhầm:

1. **“API từ chối email không có @ nên validation sản phẩm đạt.”** Sai suy luận: chỉ có bằng chứng input validation đối với một quy tắc.
2. **“Người dùng không đặt được lịch 19:00 nên input validation bị lỗi.”** Chưa chắc: dữ liệu có thể hợp lệ nhưng chính sách sản phẩm thiếu khung giờ cần thiết.
3. **“Một test gửi thời lượng -30 bị trả HTTP 422, vậy test failed.”** Sai nếu expected là từ chối hợp lệ: đây là test PASS.
4. **“Người dùng thích prototype nên hệ thống an toàn.”** Không đủ: vẫn phải xác minh quyền, dữ liệu, độ tin cậy và bảo mật theo yêu cầu.
5. **“Chúng tôi đã triển khai chính xác đặc tả, vậy không cần hỏi người dùng.”** Không đúng: đặc tả có thể bỏ sót nhu cầu thực hoặc bối cảnh sử dụng.

## 10. Liên hệ error, defect, failure và ghi nhận lỗi

Giả sử ở tầng backend, lập trình viên kiểm tra **duration_minutes** bằng điều kiện “có phải số nguyên” nhưng quên giới hạn 30/60:

- **Error:** con người bỏ sót quy tắc tập giá trị cho phép.
- **Defect:** bộ kiểm tra trong mã nguồn không có điều kiện thành viên của tập {30, 60}.
- **Failure:** khi gửi thời lượng -30, API chấp nhận request dù IV-04 quy định phải từ chối.

Trong ví dụ product validation, sản phẩm không có lịch tối dù người dùng mục tiêu cần lịch tối. Không nhất thiết phải có **defect trong code**: có thể phần mềm làm đúng đặc tả 9:00–17:00, nhưng yêu cầu sản phẩm chưa phản ánh nhu cầu. Cần xác định đó là **khoảng trống yêu cầu/thiết kế giải pháp** hay một defect so với yêu cầu đã cam kết, rồi quyết định thay đổi thích hợp.

### 10.1. Báo cáo lỗi kỹ thuật về input validation

| Trường | Nội dung minh họa |
|---|---|
| Title | API đặt lịch chấp nhận duration_minutes = -30 trái IV-04 |
| Căn cứ | IV-04: thời lượng chỉ nhận số nguyên 30 hoặc 60 |
| Tiền điều kiện | Người dùng đủ quyền đặt lịch; dữ liệu các trường khác hợp lệ |
| Steps | Gửi request tạo lịch với duration_minutes = -30; ghi response và trạng thái lưu |
| Expected | Từ chối giá trị, không tạo lịch, phản hồi lỗi trường thời lượng theo API contract |
| Actual | Ghi **đúng response/HTTP status và bản ghi thực tế quan sát**; không tự suy đoán |
| Bằng chứng | Request/response đã ẩn dữ liệu nhạy cảm, ID build, timestamp, log và trạng thái cơ sở dữ liệu |
| Tác động | Nguy cơ tạo lịch vô nghĩa, sai tính toán thời gian và ảnh hưởng dữ liệu |
| Trạng thái | Chờ xác minh/ưu tiên theo quy trình xử lý defect |

**Không đưa token, mật khẩu, thông tin cá nhân thô hoặc dữ liệu nhạy cảm vào bug report.** Khi mới quan sát failure, nguyên nhân có thể ở schema, chuyển đổi kiểu, API gateway hoặc nghiệp vụ; chỉ khẳng định vị trí defect sau khi có chứng cứ.

### 10.2. Ghi nhận khoảng trống product validation

Với phát hiện “8/10 người dùng làm ca ngày không đặt được lịch phù hợp vì không có khung sau 18:00”, một báo cáo nghiên cứu nên có:

- Nhóm người tham gia và tiêu chí chọn mẫu.
- Kịch bản tác vụ, phiên bản sản phẩm, điều kiện thử và cách quan sát.
- Số người hoàn thành/không hoàn thành, những hành vi cụ thể và câu nói tiêu biểu có sự đồng ý.
- Nguyên nhân được xác nhận hoặc giả thuyết cần kiểm tra tiếp.
- Tác động đến nhu cầu mục tiêu và đề xuất thử nghiệm thay đổi (mở lịch tối, đổi luồng đặt, cung cấp hình thức tư vấn khác).

Kết luận phù hợp có thể là **“giải pháp hiện tại chưa được xác nhận phù hợp với nhu cầu đặt lịch ngoài giờ của nhóm nghiên cứu”**. Đây là phát hiện về sản phẩm và nhu cầu, có thể dẫn đến thay đổi yêu cầu, thay đổi trải nghiệm hoặc thay đổi vận hành; chưa mặc định là bug lập trình.

## 11. Ưu tiên và bao phủ dựa trên rủi ro

Hai phạm vi validation có rủi ro khác nhau, nên cần kế hoạch kiểm tra riêng nhưng phối hợp.

| Rủi ro | Nếu chỉ kiểm tra đầu vào | Nếu chỉ xác nhận nhu cầu sản phẩm | Bằng chứng nên bổ sung |
|---|---|---|---|
| Người dùng không có lịch phù hợp | Dữ liệu hợp lệ vẫn không giải quyết vấn đề | Có thể phát hiện qua thử tác vụ | Nghiên cứu nhóm dùng thật, phân tích khung giờ và tỷ lệ bỏ dở |
| Lịch sai múi giờ | Kiểm tra có offset vẫn chưa đủ đảm bảo người dùng hiểu giờ hiển thị | Người dùng có thể phát hiện bất thường nhưng không bao phủ hết biên kỹ thuật | Test ISO timestamp, timezone, DST khi áp dụng, UI/notification và thử hiểu giờ |
| Thời lượng âm hoặc dữ liệu quá lớn | Nếu input test tốt có thể phát hiện | Pilot nhỏ có thể không gặp dữ liệu cực đoan | Unit/API test miền và biên, giới hạn kích thước, ghi dữ liệu có kiểm soát |
| Đặt lịch trùng khi retry | Kiểm tra kiểu/trường không giải quyết xung đột trạng thái | Người dùng chỉ thấy lỗi khi trường hợp hiếm xảy ra | Integration/concurrency test và kiểm tra tính nguyên tử dữ liệu |
| Rò rỉ dữ liệu người dùng | Input validation một mình không bảo đảm quyền truy cập | Người dùng không thể tự phát hiện đầy đủ | Authorization test, threat modeling, kiểm thử bảo mật |
| Quy trình đổi/hủy bất tiện | Trường hợp dữ liệu hợp lệ vẫn có thể gây khó dùng | Usability test và pilot có thể chỉ ra trở ngại | Kịch bản đổi/hủy, đo tỷ lệ hoàn thành và hỗ trợ |

Đánh giá độ ưu tiên dựa trên **khả năng xảy ra, mức tác động và hậu quả nếu bỏ sót**. Lỗi đầu vào dẫn đến lộ dữ liệu hoặc mất tiền cần được ưu tiên cao kể cả khó tái hiện. Nhu cầu quan trọng không được đáp ứng có thể khiến toàn bộ sản phẩm thất bại dù các test kỹ thuật đều pass.

### 11.1. Các chỉ số không được đánh đồng

- **Input rejection correctness:** tỷ lệ trường hợp hợp lệ/không hợp lệ được chấp nhận hoặc từ chối đúng theo bộ dữ liệu thử, nêu rõ phạm vi và oracle.
- **Code/test coverage:** mức thực thi hoặc bao phủ điều kiện kiểm thử; không tự chứng minh ràng buộc đúng hoặc không có defect.
- **Task success rate:** tỷ lệ người tham gia hoàn thành tác vụ trong nghiên cứu, đi kèm số mẫu và tiêu chí thành công.
- **Conversion/retention:** mức sử dụng và hành vi sau triển khai; có thể bị ảnh hưởng bởi giá, marketing, mẫu người dùng và nhiều yếu tố ngoài chất lượng sản phẩm.

Đừng lấy **100% unit test pass** thay cho product validation, hay lấy **tỷ lệ hoàn thành tác vụ cao** thay cho kiểm tra các trường hợp đầu vào sai và bảo mật.

## 12. Luyện tập và lời giải gợi ý

### Bài 1 – Phân loại khái niệm

Cho biết mục tiêu chính của từng hoạt động:

1. Backend trả lỗi trường **email** khi dữ liệu là chuỗi trống.
2. Người dùng làm ca ngày thử đặt lịch lúc 19:30 nhưng ứng dụng không có giờ phù hợp.
3. Tester so sánh response lỗi của API với hợp đồng đã duyệt.
4. Nhà nghiên cứu quan sát người lớn tuổi hoàn thành tác vụ đặt lịch trên điện thoại.
5. API kiểm tra người dùng có được sửa lịch này không trước khi cập nhật.
6. Reviewer nhận ra thiết kế thiếu quy tắc múi giờ được ghi trong đặc tả.

**Đáp án:** (1) input validation; (2) phát hiện liên quan product validation; (3) verification bằng kiểm thử động đối với chức năng kiểm tra đầu vào; (4) product validation qua usability test; (5) authorization, khác với kiểm tra cú pháp/định dạng; (6) verification thiết kế, phát hiện sai lệch giữa thiết kế và đặc tả.

### Bài 2 – Thiết kế test biên

Đặc tả: “thời lượng tư vấn chỉ được 30 hoặc 60 phút; giờ hẹn không được ở quá khứ, tối đa 90 ngày tính từ thời điểm kiểm tra”. Hãy nêu:

- Hai test hợp lệ.
- Ba test không hợp lệ.
- Hai test tại ranh giới thời gian.

**Gợi ý:** Hợp lệ: 30 và 60 với giờ trong khoảng. Không hợp lệ: 29, 61, chuỗi “30” hoặc boolean **true** ở trường thời lượng. Thời gian: **bằng thời điểm hiện tại** phải bị từ chối; **đúng 90 ngày sau** phải được chấp nhận nếu các trường khác hợp lệ; **90 ngày + 1 giây** phải bị từ chối. Luôn cố định đồng hồ trong test và dùng timestamp có múi giờ.

### Bài 3 – Phân tích hai kết quả trái chiều

Một dịch vụ đặt lịch chỉ có giờ hành chính. Tất cả API test kiểm tra kiểu, timestamp và thời lượng đều pass; 9/10 người tham gia mục tiêu không thể đặt lịch do đi làm ban ngày.

**Câu hỏi:** Kết luận gì? Hướng xử lý nào hợp lý?

**Gợi ý:** Bằng chứng cho thấy các quy tắc input validation **trong phạm vi test** có thể đạt; product validation cho nhu cầu đặt lịch ngoài giờ **chưa đạt**. Nhóm cần làm rõ phân khúc mục tiêu và khả năng vận hành ngoài giờ, thử giải pháp cung cấp giờ tối hoặc hình thức tư vấn khác rồi kiểm chứng lại. Viết thêm test regex sẽ không giải quyết khoảng trống này.

### Bài 4 – Phân biệt test fail và dữ liệu bị từ chối

Một test gửi **duration_minutes = -30**, API trả lỗi theo hợp đồng và không tạo lịch. Framework ghi test **PASS**.

**Giải thích:** Dữ liệu bị từ chối là **hành vi đúng** theo IV-04, nên test kiểm tra việc từ chối phải pass. Test chỉ fail khi actual khác expected: API chấp nhận giá trị sai, trả sai mã/schema theo đặc tả hoặc vẫn tạo lịch.

### Bài 5 – Đề xuất một kế hoạch kiểm thử kết hợp

Bạn làm ứng dụng đặt lịch cho người dùng ở hai quốc gia. Hãy đề xuất:

1. Hai quy tắc input validation cho timestamp.
2. Hai test tích hợp về giờ hẹn.
3. Một hoạt động product validation với người dùng thực tế.
4. Một rủi ro mà cả input validation và nghiên cứu người dùng đơn lẻ đều khó phát hiện đầy đủ.

**Lời giải tham khảo:** Timestamp phải có offset rõ ràng và nằm trong cửa sổ đặt lịch; integration test xác minh cùng thời điểm hiển thị đúng theo hai múi giờ và không tạo hai lịch trùng khi retry; tổ chức usability test có người dùng đại diện ở hai địa điểm để đo việc hiểu giờ và hoàn tất tác vụ; rủi ro đồng thời/đặt trùng cần kiểm thử kỹ thuật chuyên biệt, không thể dựa vào việc form đúng định dạng hoặc vài lượt người dùng thao tác.

## 13. Checklist áp dụng khi xây và kiểm thử tính năng mới

### Product validation

- [ ] Đã xác định rõ **người dùng mục tiêu**, nhu cầu, hoàn cảnh và tác vụ quan trọng.
- [ ] Có giả thuyết giá trị và tiêu chí đánh giá kết quả sử dụng, được xác định trước khi thử.
- [ ] Phương pháp thu bằng chứng phù hợp: phỏng vấn, prototype, usability test, pilot hoặc dữ liệu vận hành.
- [ ] Người tham gia hoặc dữ liệu đủ liên quan tới phân khúc mục tiêu; đã ghi các hạn chế mẫu và môi trường.
- [ ] Đã phân tích nguyên nhân người dùng không hoàn thành tác vụ và có quyết định cải tiến sản phẩm.

### Input validation và kiểm thử kỹ thuật

- [ ] Có contract/schema rõ về trường bắt buộc, kiểu, định dạng, độ dài, miền và điều kiện liên trường.
- [ ] Các quy tắc được kiểm tra tại **phía máy chủ/ranh giới tin cậy**, không chỉ trên UI.
- [ ] Có test cho lớp hợp lệ, không hợp lệ, rỗng, sai kiểu, giá trị biên, dữ liệu lớn và thời gian/múi giờ.
- [ ] Có thông báo lỗi theo trường và trạng thái API phù hợp, không lộ bí mật; request sai không gây ghi dữ liệu trái mong đợi.
- [ ] Không nhầm input validation với authorization, encoding đầu ra, truy vấn tham số hóa hoặc kiểm soát giao dịch.
- [ ] Đã xác minh quy tắc nghiệp vụ, quyền truy cập, xung đột trạng thái và retry ở lớp phù hợp.
- [ ] Có bằng chứng actual/expected, phiên bản, môi trường và truy vết test tới yêu cầu đã duyệt.
- [ ] Kết luận phân biệt rõ **kiểm tra đầu vào đạt** với **sản phẩm đã được xác nhận phù hợp nhu cầu sử dụng**.

## 14. Ghi nhớ

**Product validation** hỏi: **“Sản phẩm có đáp ứng nhu cầu sử dụng thực tế của nhóm người dùng mục tiêu không?”** Nó cần bằng chứng từ bối cảnh, tác vụ, phản hồi và kết quả sử dụng. **Input validation** hỏi: **“Dữ liệu đưa vào hệ thống có đúng kiểu, định dạng, giới hạn và quy tắc cho phép không?”** Nó cần schema, quy tắc rõ ràng và các phép kiểm tra đầu vào có thể lặp lại.

**Verification** đối chiếu đầu ra với đặc tả: ta có thể xác minh rằng input validation đã được triển khai đúng, nhưng kết quả đó **không thay thế** việc xác nhận sản phẩm có phù hợp nhu cầu. Ngược lại, sản phẩm hữu ích với người dùng vẫn phải xử lý dữ liệu hợp lệ, quyền truy cập, trạng thái và bảo mật đúng cách.

Khi một nhóm nói “đã validation xong”, hãy yêu cầu họ nói rõ: **validation của cái gì, theo tiêu chí nào, ở cấp độ nào và có bằng chứng gì?** Phân biệt được hai nghĩa này giúp tránh kết luận quá mức, thiết kế test case chính xác và ưu tiên các rủi ro ảnh hưởng trực tiếp đến chất lượng phần mềm.
