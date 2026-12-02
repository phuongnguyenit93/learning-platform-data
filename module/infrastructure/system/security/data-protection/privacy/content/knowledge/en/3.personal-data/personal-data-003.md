# Dữ liệu định danh gián tiếp

Trong sản phẩm số, một bản ghi không có họ tên, email hoặc số điện thoại vẫn có thể cho biết bản ghi đó thuộc về **một cá nhân cụ thể**. Chẳng hạn, một bộ dữ liệu chỉ chứa mã thiết bị, thời gian truy cập, vị trí gần đúng và hoạt động học tập có thể trở nên nhận diện được khi kết hợp với lịch học hoặc dữ liệu ở nguồn khác. Vì vậy, việc “bỏ tên” chưa đủ để kết luận dữ liệu đã trở thành dữ liệu ẩn danh.

Bài thuộc chương **Dữ liệu cá nhân** của module **SECURITY_DATA_PROTECTION_PRIVACY**, nhằm giúp người học nhận biết dữ liệu có khả năng **định danh gián tiếp**, đánh giá rủi ro liên kết và tái định danh, đồng thời vận dụng *Privacy by Design* vào việc xác định mục đích, giảm thu thập, thông báo minh bạch, quản lý chia sẻ, thời hạn lưu giữ, xóa dữ liệu và đánh giá tác động quyền riêng tư.

> **Ý chính:** Một thuộc tính có thể vô hại nếu đứng riêng nhưng trở thành dữ liệu có khả năng định danh khi được kết hợp với các thuộc tính khác hoặc với dữ liệu mà bên xử lý có khả năng tiếp cận một cách hợp lý. Hãy đánh giá **ngữ cảnh, khả năng liên kết và mục đích sử dụng**, thay vì chỉ tìm xem bản ghi có trường `name` hay `email` không.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích dữ liệu định danh gián tiếp và phân biệt với dữ liệu định danh trực tiếp trong bối cảnh xử lý thực tế.
2. Nhận ra các dạng **quasi-identifier** (thuộc tính có thể kết hợp để nhận diện), mã định danh bền vững, dấu vết hành vi và thông tin định vị.
3. Mô tả cách liên kết nhiều tập dữ liệu có thể nhận diện một người, ngay cả khi từng tập riêng lẻ không chứa tên.
4. Phân biệt **giả danh hóa**, **ẩn danh hóa**, **mã hóa**, **băm**, **tổng hợp dữ liệu** và giới hạn của từng biện pháp.
5. Đề xuất cách bảo vệ quyền riêng tư trong thu thập, phân tích, chia sẻ, phân quyền, lưu giữ và xóa dữ liệu gián tiếp định danh.
6. Thiết kế các tiêu chí kiểm thử để kiểm chứng việc giảm rủi ro nhận diện và truy cập dữ liệu trái mục đích.

## 2. Định danh trực tiếp và định danh gián tiếp

### 2.1. Định danh trực tiếp

**Định danh trực tiếp** là việc nhận ra cá nhân từ một thuộc tính mang tính định danh rõ ràng trong bối cảnh cụ thể. Những ví dụ thường gặp gồm số định danh cá nhân, số hộ chiếu, email cá nhân đã xác thực, số tài khoản gắn với một chủ thể hoặc họ tên đi kèm ngữ cảnh đủ rõ.

Tuy nhiên, không nên coi mọi trường có tên “ID” đều luôn định danh trực tiếp, hoặc mọi họ tên đều duy nhất. Mức độ trực tiếp phụ thuộc vào hệ thống và thông tin mà người xử lý có.

### 2.2. Định danh gián tiếp

**Định danh gián tiếp** xảy ra khi một người có thể được nhận biết bằng cách **liên kết hoặc suy luận** từ một hay nhiều thông tin khác, có thể là thông tin trong cùng hệ thống hoặc từ nguồn bên ngoài.

Ví dụ:

- Một ID học viên dạng `stu_8f3a` không chứa tên, nhưng quản trị viên có bảng ánh xạ `student_id → tài khoản`.
- Tổ hợp **khoảng tuổi, khu vực nhỏ, lịch học và thời điểm hoạt động** chỉ xuất hiện ở một người.
- Một cookie hoặc mã thiết bị được lặp lại qua nhiều phiên, cho phép nối các hành động về cùng một người dùng.
- Dữ liệu vị trí và thời gian đi lại lặp lại có thể gợi ra nơi ở, nơi làm việc hoặc danh tính khi đối chiếu nguồn khác.
- Một chuỗi hành vi học rất đặc thù có thể được ghép với thông tin đăng công khai về việc hoàn thành khóa học.

Các trường trên không nhất thiết xác định danh tính “chỉ bằng một cái nhìn”. Vấn đề nằm ở **khả năng xác định, phân biệt hoặc liên kết lại với một người bằng những phương tiện hợp lý có thể sử dụng** trong hoàn cảnh đó.

### 2.3. Vì sao việc phân loại phụ thuộc ngữ cảnh?

| Trường dữ liệu | Khi đứng riêng | Khi kết hợp hoặc có bảng ánh xạ |
| --- | --- | --- |
| Mã học viên ngẫu nhiên | Không bộc lộ tên bằng hình thức | Nối được với hồ sơ đăng ký và lịch sử học |
| IP công cộng | Có thể chỉ đến mạng chia sẻ, NAT hoặc thuê bao; không nhất thiết một người | Kết hợp thời điểm, log đăng nhập và thông tin khác có thể làm rõ chủ thể |
| Ngày sinh | Nhiều người có thể trùng | Kết hợp khu vực nhỏ, giới tính hoặc hoạt động hiếm làm tập người phù hợp rất nhỏ |
| Tọa độ đã làm tròn | Có thể còn nhiều người trong một khu vực | Nhiều tọa độ theo thời gian có thể mô tả quỹ đạo riêng |
| Mã cookie | Không hiển thị họ tên | Nối được các phiên, thiết bị, tài khoản hoặc dữ liệu phân tích |
| Nhóm kết quả học tập | Không nhất thiết chỉ một người | Nếu nhóm chỉ có một hoặc hai thành viên, có thể suy ra điểm của cá nhân |

**Lưu ý pháp lý:** “Định danh trực tiếp/gián tiếp” là cách hiểu hữu ích để nhận diện rủi ro; cách xác định dữ liệu cá nhân và các nhóm dữ liệu chịu bảo vệ cụ thể phụ thuộc vào pháp luật và bối cảnh áp dụng. Đây cũng không phải cùng một phép phân loại với “dữ liệu cá nhân cơ bản/nhạy cảm”: một dữ liệu có khả năng định danh gián tiếp vẫn có thể đặc biệt nhạy cảm.

## 3. Bốn cơ chế khiến dữ liệu trở nên định danh được

Có thể nhìn vấn đề qua bốn cơ chế, thường xuất hiện đồng thời:

| Cơ chế | Ý nghĩa | Minh họa trong nền tảng học tập |
| --- | --- | --- |
| **Phân biệt cá nhân** (*singling out*) | Một chuỗi dữ liệu tách biệt một người khỏi số đông dù chưa biết tên | Một mã thiết bị duy nhất có toàn bộ lịch sử tương tác |
| **Liên kết** (*linkability*) | Hai hay nhiều bản ghi được ghép thành lịch sử của cùng một người | Mã phiên học nối với mã học viên qua log API |
| **Suy luận** (*inference*) | Rút ra thuộc tính mới từ quan sát sẵn có | Dự đoán thời gian làm việc từ lịch đăng nhập học |
| **Tái định danh** (*re-identification*) | Gắn lại dữ liệu đã loại định danh rõ ràng với một người cụ thể | Nối bảng bài làm “không có tên” với danh sách công khai của một lớp nhỏ |

Bốn cơ chế này cho thấy rủi ro không dừng ở việc lộ danh tính. Ngay cả khi chưa tìm được tên thật, khả năng **theo dõi nhất quán một người**, xây hồ sơ hành vi hoặc suy ra thông tin cá nhân vẫn có thể gây ảnh hưởng quyền riêng tư.

### 3.1. Quasi-identifier: từng cột không duy nhất, tổ hợp lại có thể duy nhất

*Quasi-identifier* là thuộc tính mà bản thân nó thường không chỉ định một cá nhân duy nhất nhưng có thể giúp xác định cá nhân khi kết hợp với thuộc tính khác.

Ví dụ:

- Nhóm tuổi 25–29 có rất nhiều người.
- Quận cư trú có rất nhiều người.
- Một ca học lúc 6:30 sáng có nhiều người.
- Nhưng tổ hợp **nhóm tuổi 25–29 + quận cụ thể + ca học hiếm + một khóa học chuyên biệt** có thể chỉ còn một người.

Không có danh sách quasi-identifier đúng cho mọi trường hợp: cùng một thuộc tính có thể ít rủi ro trong dữ liệu toàn quốc nhưng rủi ro rất cao trong lớp học 12 người.

### 3.2. Mã định danh bền vững

Mã ngẫu nhiên như UUID, cookie ID, ID quảng cáo hoặc ID người dùng có vẻ “không đọc được”. Tuy nhiên, nếu mã được giữ nguyên qua nhiều sự kiện, nó cho phép ghép các hành động thành hồ sơ cá nhân.

Đặc điểm cần quan sát gồm:

- Mã có **duy nhất** hay không?
- Mã có **tồn tại lâu** và dùng lại qua nhiều phiên không?
- Mã có được **chia sẻ qua nhiều mục đích/hệ thống** không?
- Có nơi nào lưu **bảng ánh xạ** sang tài khoản, email hoặc thiết bị không?
- Bên nhận có thể nối mã đó với nguồn dữ liệu của họ không?

Không hiển thị tên và không thể đọc ngược một mã bằng mắt thường **không có nghĩa** mã đó vô danh.

### 3.3. Dấu vết hành vi và vị trí

Các mẫu tương tác cũng có khả năng nhận diện: thời điểm lên mạng, tuyến di chuyển, tần suất làm bài, thứ tự truy cập, cài đặt trình duyệt và đặc tính thiết bị. Phân tích dấu vết hành vi có thể liên quan đến *fingerprinting* (tạo dấu vân tay thiết bị/trình duyệt), kể cả khi sản phẩm không cấp một user ID rõ ràng.

Một dòng sự kiện ít thông tin có thể không đáng chú ý, trong khi một **chuỗi sự kiện dài và chính xác** có thể tạo dấu hiệu gần như độc nhất.

## 4. Ví dụ liên kết hai tập dữ liệu

Giả sử nền tảng học tập tạo báo cáo phân tích để theo dõi mức độ hoàn thành khóa học. Báo cáo đã bỏ tên và email:

**Tập A — dữ liệu phân tích**

| Mã phân tích | Nhóm tuổi | Khu vực | Ca học | Khóa học | Mức hoàn thành |
| --- | --- | --- | --- | --- | --- |
| a91 | 25–29 | Khu vực Bắc | 06:30 | Bảo vệ dữ liệu | 100% |
| b24 | 30–34 | Khu vực Bắc | 20:00 | Bảo vệ dữ liệu | 70% |
| c08 | 25–29 | Khu vực Nam | 20:00 | Bảo vệ dữ liệu | 85% |
| d67 | 25–29 | Khu vực Bắc | 20:00 | Bảo vệ dữ liệu | 65% |

Bên ngoài, một học viên đăng công khai: “Mình 27 tuổi, sống tại khu vực Bắc, học buổi 6:30 và vừa hoàn thành toàn bộ khóa Bảo vệ dữ liệu.”

**Điểm liên kết:** Tổ hợp nhóm tuổi, khu vực, ca học và khóa học trong ví dụ chỉ khớp với bản ghi `a91`. Người xem có thể suy ra mức hoàn thành và những thuộc tính khác có trong báo cáo, dù báo cáo không chứa tên.

Trường hợp này chỉ là mô phỏng. Trong thực tế, sự phù hợp về thuộc tính có thể dẫn đến **phán đoán có xác suất**, không phải lúc nào cũng chứng minh chắc chắn danh tính. Tuy vậy, nếu dữ liệu được phát hành ở độ chi tiết cao, nhiều bản ghi có thể bị liên kết mạnh hơn khi xuất hiện thêm thông tin mới.

### 4.1. Vì sao bỏ một cột đôi khi vẫn không đủ?

- Bỏ `Mã phân tích`: tổ hợp ca học và khóa vẫn có thể gần như duy nhất.
- Bỏ `Khu vực`: người biết lịch hoạt động và tuổi vẫn có thể thu hẹp nhóm.
- Đổi tên `a91` thành giá trị băm: các thuộc tính còn lại không đổi; mã băm bền vững vẫn giúp liên kết các bản ghi.
- Chỉ cung cấp tổng số hoàn thành: giảm rủi ro, nhưng nếu lọc đến nhóm một người hoặc cho so sánh hai truy vấn chênh nhau một người, có thể suy ra thông tin của cá nhân.

Điều cần bảo vệ là **khả năng nhận diện**, không chỉ một cột dữ liệu.

## 5. Những loại dữ liệu thường có khả năng định danh gián tiếp

| Nhóm | Ví dụ | Rủi ro điển hình | Kiểm soát nên cân nhắc |
| --- | --- | --- | --- |
| Định danh kỹ thuật | Cookie ID, session ID, device ID, pseudonymous user ID | Liên kết nhiều phiên hoặc nhiều hệ thống | Giới hạn thời hạn, tách ID theo mục đích, phân quyền |
| Dữ liệu mạng | IP, dấu vết truy cập, user-agent và cấu hình thiết bị | Kết hợp thành dấu vân tay hoặc nối với log | Hạn chế trường, giảm độ chi tiết, rút ngắn lưu giữ khi phù hợp |
| Vị trí | Tọa độ, tuyến di chuyển, vùng kết nối thường dùng | Suy ra nơi ở, nơi làm việc và lịch trình | Chỉ thu khi cần; làm thô vị trí; hạn chế chuỗi vị trí |
| Thời gian | Mốc đăng nhập, thời điểm bài làm, thời gian di chuyển | Phối hợp thời gian công khai để khoanh vùng cá nhân | Gom khoảng thời gian, bỏ dấu thời gian không cần thiết |
| Nhân khẩu học | Nhóm tuổi, khu vực, nghề nghiệp, trình độ | Tổ hợp hiếm trong tập nhỏ | Nhóm độ tuổi/khu vực, giới hạn xuất dữ liệu |
| Hành vi | Clickstream, thời lượng học, chuỗi tìm kiếm | Hồ sơ cá nhân, suy đoán sở thích hoặc tình trạng riêng | Giảm thu thập, tách mục đích, tổng hợp hợp lý |
| Văn bản tự do | Câu trả lời mở, phản hồi lớp học, nội dung hỗ trợ | Người dùng tự ghi tên, mã liên hệ, nơi làm việc | Lọc và rà soát trước khi chia sẻ/xuất |
| Kết quả học tập | Điểm, tốc độ học, lịch nộp bài | Nhận diện trong nhóm nhỏ hoặc suy luận đặc điểm cá nhân | Giới hạn quyền, kiểm soát báo cáo nhóm nhỏ |
| Dữ liệu đã biến đổi | Hash email, token, embedding có thể liên kết | Khôi phục theo từ điển, dò ghép, suy luận | Đánh giá khả năng đảo/liên kết, quản lý khóa và quyền |

**Không nên tự động khẳng định** một địa chỉ IP, một timestamp hoặc một điểm số luôn xác định được một người duy nhất. Nhưng cũng không nên cho rằng chúng vô hại chỉ vì không có họ tên. Mức rủi ro phụ thuộc dữ liệu kết hợp, mục đích, quyền truy cập, môi trường và nguồn bên ngoài có thể sử dụng.

## 6. Giả danh hóa, ẩn danh hóa và các kỹ thuật liên quan

Các khái niệm này thường bị nhầm lẫn trong tài liệu yêu cầu và review mã nguồn.

| Biện pháp | Thực hiện gì? | Còn liên kết với cá nhân được không? | Kết luận cần nhớ |
| --- | --- | --- | --- |
| **Loại định danh trực tiếp** | Bỏ tên, email, số điện thoại trong bảng | Có thể, qua các cột còn lại hoặc nguồn khác | Chưa đủ chứng minh đã ẩn danh |
| **Giả danh hóa** (*pseudonymization*) | Thay định danh bằng token/mã; bảo vệ thông tin ánh xạ | Có thể, nhất là nếu còn bảng ánh xạ | Thường vẫn cần đối xử như dữ liệu cá nhân |
| **Mã hóa** (*encryption*) | Chuyển dữ liệu thành dạng cần khóa để đọc | Có, khi giải mã hoặc dùng metadata | Là biện pháp bảo mật, không đồng nghĩa ẩn danh |
| **Băm** (*hashing*) | Tạo dấu đại diện bằng hàm băm | Có thể dò giá trị phổ biến và nối chuỗi cùng giá trị | Hash đơn thuần không bảo đảm ẩn danh |
| **Tổng hợp** (*aggregation*) | Gom số liệu từ nhiều người | Tùy kích thước nhóm và khả năng truy vấn chênh lệch | Nhóm quá nhỏ vẫn có thể tiết lộ dữ liệu |
| **Ẩn danh hóa** (*anonymization*) | Biến đổi dữ liệu sao cho cá nhân không còn nhận diện được theo tiêu chí và hoàn cảnh đánh giá áp dụng | Mục tiêu là giảm khả năng nhận diện đến mức không còn hợp lý để thực hiện | Cần đánh giá rủi ro tái định danh, không chỉ xóa tên |
| **Quyền riêng tư vi sai** (*differential privacy*) | Dùng cơ chế ngẫu nhiên được hiệu chỉnh để giới hạn sự ảnh hưởng của từng cá nhân trong kết quả thống kê | Có bảo đảm thống kê với điều kiện và tham số xác định | Cần thiết kế, quản lý ngân sách riêng tư và đánh giá độ chính xác |

Khái niệm **ẩn danh hóa** đòi hỏi đánh giá bối cảnh: độ chi tiết, quy mô tập, nguồn bên ngoài, khả năng liên kết, năng lực bên nhận và sự thay đổi của công nghệ theo thời gian. Không có một thao tác duy nhất bảo đảm mọi tập dữ liệu đều ẩn danh trong mọi trường hợp.

### 6.1. Vì sao `SHA256(email)` chưa phải ẩn danh hóa?

Nếu hệ thống tính cùng một mã băm cho cùng một email:

```text
email                  ->  SHA-256(email)
user@example.test      ->  giá trị băm ổn định X
user@example.test      ->  giá trị băm ổn định X
```

thì hai bản ghi vẫn liên kết được với nhau. Nếu đối thủ có danh sách email khả dĩ, họ có thể băm danh sách đó và so sánh để dò khớp. Băm thuần túy không xóa đi vấn đề dự đoán giá trị hoặc tương quan liên hệ.

Nếu nghiệp vụ cần một **mã giả danh có thể đối chiếu nội bộ**, có thể cân nhắc HMAC với khóa bí mật quản lý an toàn và **khóa tách theo mục đích**. Đây là biện pháp giảm rủi ro, không phải bằng chứng rằng đầu ra đã ẩn danh.

Ví dụ minh họa trong TypeScript (Node.js):

```ts
import { createHmac } from "node:crypto";

// Chỉ minh họa: khóa lấy từ kho quản lý bí mật,
// không hard-code trong mã nguồn hay ghi vào log.
function pseudonymForAnalytics(
  internalUserId: string,
  analyticsSecretKey: Buffer,
): string {
  return createHmac("sha256", analyticsSecretKey)
    .update("learning-analytics:v1:")
    .update(internalUserId, "utf8")
    .digest("hex");
}
```

Lưu ý khi triển khai:

1. Quản lý khóa trong hệ thống bí mật/khóa chuyên dụng; giới hạn và kiểm toán quyền sử dụng.
2. Không dùng chung cùng một khóa và định danh cho những mục đích không cần liên kết nhau.
3. Xem xét luân chuyển phiên bản khóa và thay đổi ID, cân bằng với nghiệp vụ cần đối chiếu.
4. Không xuất bảng ánh xạ hoặc khóa cho đối tác nếu không có lý do hợp lệ, kiểm soát phù hợp.
5. Vẫn bảo vệ các quasi-identifier đi kèm; chỉ đổi `user_id` không giải quyết được tập quá chi tiết.
6. Đánh giá khả năng liên kết đầu ra với cùng một cá nhân và coi kết quả là dữ liệu có khả năng định danh khi điều kiện đó tồn tại.

### 6.2. Ngụy danh không đồng nghĩa cho phép dùng ở mục đích khác

Ví dụ, việc chuyển email thành mã HMAC để phân tích tiến độ học **không tự động cho phép** dùng cùng hồ sơ để nhắm quảng cáo. Cần tách mục đích, phạm vi truy cập và bên nhận; rà soát căn cứ xử lý cùng thông báo hoặc lựa chọn phù hợp. Công nghệ biến đổi định danh giảm một số rủi ro, nhưng không thay thế quản trị mục đích.

## 7. Phân tích dữ liệu nhóm: khi con số tổng hợp vẫn tiết lộ cá nhân

Giả sử dashboard hiển thị: “Trong 1 học viên của lớp C đang học môn X, tỷ lệ hoàn thành là 100%.” Mặc dù chỉ có thống kê, người biết học viên duy nhất có thể biết kết quả của họ.

### 7.1. Giảm độ chi tiết và nhóm có kích thước tối thiểu

Biện pháp thực hành thường gồm:

- Gom tuổi thành nhóm độ tuổi thay vì tuổi chính xác khi phân tích không cần độ chi tiết đó.
- Gom vị trí theo khu vực đủ rộng; tránh kết hợp quá nhiều chiều lọc nhỏ.
- Làm tròn hoặc gom mốc thời gian để giảm khả năng nối với sự kiện ngoài hệ thống.
- Chỉ công bố số liệu cho nhóm có đủ số cá nhân phân biệt; ngưỡng phải do đánh giá rủi ro xác định.
- Kiểm soát **lọc lặp, trừ hai kết quả, truy vấn tuần tự** và việc thêm điều kiện để cô lập một cá nhân.
- Ưu tiên tính toán tổng hợp ở phía máy chủ, trả về số liệu cần thiết thay vì bản ghi chi tiết.

Ví dụ SQL minh họa một kiểm soát tối thiểu:

```sql
SELECT
    course_id,
    cohort_group,
    COUNT(DISTINCT student_id) AS learner_count,
    ROUND(AVG(completion_percent), 1) AS avg_completion
FROM learning_progress
WHERE report_month = :report_month
GROUP BY course_id, cohort_group
HAVING COUNT(DISTINCT student_id) >= :minimum_group_size;
```

`:minimum_group_size` là ngưỡng **minh họa do tổ chức đánh giá và quyết định**, không có một giá trị an toàn cho mọi ứng dụng. Lệnh `HAVING` chỉ chặn nhóm nhỏ trong một truy vấn; **không bảo đảm ẩn danh** nếu người dùng có thể so sánh các báo cáo chênh lệch, truy cập dữ liệu khác hoặc kết hợp những thuộc tính hiếm. Cần thiết kế quyền truy vấn, ngân sách truy vấn, hạn chế xuất và đánh giá rủi ro suy luận phù hợp.

### 7.2. K-anonymity có ích nhưng có giới hạn

*K-anonymity* là ý tưởng tổ hợp thuộc tính quasi-identifier của mỗi bản ghi trong một tập công bố phải giống với ít nhất `k-1` bản ghi khác. Mục tiêu là tránh một người nổi bật duy nhất theo chính tập thuộc tính đã xét.

Tuy nhiên:

- K-anonymity phụ thuộc vào **tập quasi-identifier đã chọn**; thiếu thuộc tính quan trọng làm đánh giá sai.
- Các bản ghi trong một nhóm có thể cùng chứa một giá trị nhạy cảm, khiến người quan sát suy ra giá trị đó dù chưa biết bản ghi nào thuộc ai.
- Dữ liệu bên ngoài, phát hành nhiều lần hoặc thay đổi theo thời gian có thể làm tăng khả năng liên kết.
- Một tập đạt k-anonymity theo cấu hình cụ thể vẫn không đồng nghĩa được ẩn danh theo mọi tiêu chí.

Vì vậy, đây là một kỹ thuật phân tích rủi ro/phát hành dữ liệu, không phải chứng nhận tuyệt đối rằng dữ liệu an toàn.

## 8. Luồng dữ liệu trong nền tảng học tập: nhận diện ở các điểm nào?

Xem luồng phân tích việc học sau:

```mermaid
flowchart TD
    U["Học viên đăng nhập"] --> APP["Ứng dụng học"]
    APP --> API["API tiến độ"]
    API --> DB[("Dữ liệu tài khoản và tiến độ")]
    API --> E["Sự kiện tương tác"]
    E --> P["Bộ lọc trường và tách mục đích"]
    P --> A[("Kho phân tích có mã giả danh")]
    A --> S["Tổng hợp đủ kích thước nhóm"]
    S --> D["Dashboard được phân quyền"]
    DB -. "Ánh xạ ID có kiểm soát" .-> A
    A --> R["Quy trình lưu giữ và xóa"]
    DB --> R
```

Để đọc sơ đồ theo hướng bảo vệ quyền riêng tư, hãy trả lời:

1. **Trên đường APP → API:** có thật sự cần thu IP, device fingerprint và định vị chính xác cho tính năng đang xét không?
2. **Trên đường API → Event:** sự kiện có truyền cả đối tượng tài khoản, email hay văn bản tự do không? Các trường có được allowlist không?
3. **Tại kho phân tích:** mã giả danh có ổn định qua quá nhiều mục đích? Có bảng ánh xạ và ai được dùng?
4. **Tại Dashboard:** người xem có thể lọc xuống một lớp rất nhỏ hoặc xuất toàn bộ bản ghi không?
5. **Tại quy trình xóa:** dữ liệu có ở log, cache, queue, bản sao lưu, công cụ hỗ trợ hoặc bên nhận khác không?
6. **Tại đối tác phân tích:** họ có nguồn dữ liệu riêng để nối ID thiết bị hoặc lịch truy cập thành hồ sơ không?

Điểm cần kiểm soát không chỉ là **cơ sở dữ liệu tài khoản**. Bất kỳ bản sao nào cho phép theo dõi một cá nhân qua thời gian cũng cần được đánh giá.

## 9. Privacy by Design: kiểm soát từ lúc xác định mục đích

### 9.1. Đặt câu hỏi trước khi thu thập

Với mỗi trường mới, hãy ghi lại:

| Câu hỏi | Ví dụ đối với dữ liệu học tập |
| --- | --- |
| Mục đích cụ thể nào cần trường này? | Tính mức hoàn thành khóa học |
| Cần dữ liệu ở cấp cá nhân hay số liệu nhóm đã đủ? | Dashboard giảng viên thường cần tổng hợp nhóm; hoạt động hỗ trợ người học có thể cần bản ghi cá nhân |
| Có cần giữ mã bền vững qua nhiều phiên không? | Có thể chỉ cần mã riêng cho một khóa học |
| Cần độ chính xác thời gian/vị trí đến đâu? | Báo cáo theo tuần có thể không cần timestamp đến mili giây |
| Ai có thể liên kết dữ liệu với hồ sơ danh tính? | Chỉ dịch vụ hoặc nhân sự được ủy quyền |
| Sẽ giữ bao lâu và xóa ở những đâu? | Kho chính, kho phân tích, event, export và log liên quan |
| Bên nhận có thể nhận diện lại không? | Đánh giá nguồn dữ liệu bên nhận có thể sẵn có |

Mỗi trường “thu thêm cho tiện sau này” đều mở rộng bề mặt liên kết và tăng khối lượng dữ liệu phải bảo vệ, quản lý và xóa.

### 9.2. Thiết kế mặc định hạn chế

- Thu **ít trường nhất** đáp ứng mục đích; ưu tiên thống kê hoặc dữ liệu được gom nhóm khi có thể.
- Chỉ tạo ID bền vững khi thật sự cần, tách namespace/khóa theo mục đích.
- Không dùng dữ liệu phân tích học tập cho tiếp thị hoặc đánh giá cá nhân ngoài phạm vi đã xác định nếu chưa đánh giá riêng.
- Giới hạn tính năng truy vấn, tải xuống, bộ lọc và xem bản ghi thô.
- Đánh giá quyền riêng tư tại thời điểm thiết kế, khi bổ sung sự kiện/trường dữ liệu, khi thay đổi bên nhận và khi kết hợp nguồn dữ liệu mới.

### 9.3. Thông báo minh bạch và lựa chọn phù hợp

Người dùng cần được giải thích theo quy định áp dụng về **danh mục dữ liệu xử lý**, mục đích, bên nhận, thời hạn hoặc tiêu chí lưu giữ, quyền và kênh liên hệ; nội dung phải phản ánh hoạt động thực tế. Không nên mô tả “không thu thập thông tin cá nhân” nếu hệ thống đang lưu mã cookie bền vững và lịch sử sự kiện có thể gắn với tài khoản.

Không phải mọi việc xử lý đều dựa trên cùng một căn cứ pháp lý. Tùy ngữ cảnh, cần xác định cơ sở xử lý phù hợp và cơ chế lựa chọn/đồng ý nếu áp dụng; không dùng nút “Đồng ý” như một cách hợp thức hóa mọi mục đích mở rộng.

## 10. Bảo vệ dữ liệu gián tiếp định danh trong từng giai đoạn vòng đời

| Giai đoạn | Rủi ro | Biện pháp nên áp dụng | Bằng chứng kiểm chứng |
| --- | --- | --- | --- |
| Xác định mục đích | Thu nhiều hơn cần thiết | Liệt kê trường, nguồn, mục đích và phương án ít dữ liệu hơn | Đặc tả, quyết định duyệt phạm vi |
| Thu thập | Thu fingerprint, log toàn bộ request, vị trí chi tiết | Chọn trường rõ ràng, giới hạn SDK, che/loại trường không cần | Schema API, cấu hình SDK, test log |
| Lưu trữ | Ghép ID, bảng ánh xạ và hồ sơ hành vi không giới hạn | Tách kho/khóa/nhóm quyền, mã hóa phù hợp, phân quyền tối thiểu | Sơ đồ dữ liệu, ma trận quyền, kiểm toán truy cập |
| Sử dụng và phân tích | Lọc nhóm nhỏ hoặc nối nguồn khác | Giới hạn truy vấn, tổng hợp, đánh giá rủi ro suy luận | Kiểm thử dashboard, quản trị truy vấn |
| Chia sẻ | Bên nhận có khả năng nối với nguồn khác | Đánh giá bên nhận, giới hạn trường và mục đích, ràng buộc sử dụng | Danh mục bên nhận, hợp đồng, contract test |
| Lưu giữ | Dữ liệu hành vi tích lũy thành hồ sơ quá chi tiết | Thời hạn và cơ chế hết hạn phù hợp; giới hạn bản sao | Chính sách hạn lưu, báo cáo job xóa |
| Xóa và đáp ứng quyền | Xóa hồ sơ chính nhưng giữ ID, event hoặc export liên kết được | Tra cứu theo các mã liên quan, xử lý từng kho, xác minh yêu cầu | Audit trail, kết quả xóa và rà soát ngoại lệ |
| Vận hành | Quyền quá rộng, log xuất dữ liệu thô, job bị lỗi | Rà soát định kỳ, cảnh báo bất thường, xử lý sự cố | Báo cáo kiểm tra, nhật ký truy cập đã tối thiểu hóa |

### 10.1. Phân quyền theo cả danh tính và mục đích

Cấp quyền cho một nhà phân tích được xem dashboard không đồng nghĩa cho phép họ truy vấn bảng `user_id → email` hoặc xuất mọi sự kiện. Nên tách các vai trò:

- Người làm báo cáo thông thường: chỉ xem số liệu nhóm đã được bảo vệ.
- Nhân sự phân tích được ủy quyền: có thể truy cập dữ liệu chi tiết phù hợp với một mục đích được duyệt và trong môi trường kiểm soát.
- Dịch vụ ánh xạ danh tính: quyền hạn hẹp, ghi nhận truy cập, hạn chế cấp cho người/ứng dụng không cần.
- Người quản trị hạ tầng: quyền vận hành không mặc nhiên bao gồm quyền khai thác dữ liệu cho mục đích khác.

Kiểm tra quyền cần diễn ra ở backend và tầng dữ liệu, không phụ thuộc việc ẩn nút “Xuất CSV” trên frontend.

### 10.2. Chia sẻ và chuyển dữ liệu cho bên thứ ba

Đánh giá trước khi chia sẻ:

1. Bên nhận có cần dữ liệu ở mức từng cá nhân hay chỉ cần số liệu tổng hợp?
2. Có thể loại bỏ dấu thời gian chính xác, thông tin vị trí, IP hoặc mã bền vững không?
3. Bên nhận có thể kết hợp với dữ liệu của họ để tái định danh không?
4. Họ có được dùng dữ liệu cho mục đích riêng, giữ lại hoặc chuyển tiếp cho bên khác không?
5. Ai chịu trách nhiệm khi có yêu cầu phù hợp về chỉnh sửa/xóa, sự cố hoặc thay đổi phạm vi?
6. Có yêu cầu pháp lý, hợp đồng và đánh giá tác động nào cần thực hiện trước khi chuyển/chia sẻ không?

Nếu mục đích thay đổi, phải đánh giá lại phạm vi trước khi cho phép hệ thống chuyển dữ liệu. Tên cột đã được thay bằng mã giả danh không xóa nhu cầu đánh giá này.

### 10.3. Lưu giữ và xóa dữ liệu có khả năng liên kết

Định danh gián tiếp thường tồn tại trên nhiều kho dưới nhiều mã. Khi một yêu cầu hợp lệ phải được xử lý hoặc dữ liệu hết thời hạn, quy trình cần:

1. Xác định **đầu mối định danh** và bảng ánh xạ cần thiết để tìm các bản ghi liên quan, với quyền truy cập chặt chẽ.
2. Tìm bản ghi ở kho chính, phân tích, event, search index, cache, log, export, dịch vụ bên thứ ba và các bản sao khác theo chính sách áp dụng.
3. Thực thi xóa, giảm định danh hoặc giới hạn xử lý theo yêu cầu hợp lệ; quản lý ngoại lệ giữ lại có căn cứ.
4. Xử lý trường hợp mã giả danh thay đổi qua phiên bản để tránh bỏ sót bản ghi cũ.
5. Ghi nhận kết quả, thất bại, việc thử lại và quy tắc xử lý bản sao lưu.
6. Xác minh trạng thái cuối và phản hồi theo quy trình.

**Điểm khó:** Nếu phá hủy bảng ánh xạ quá sớm, hệ thống có thể không tìm được toàn bộ sự kiện cần xử lý. Nếu giữ bảng ánh xạ vô hạn, nguy cơ nhận diện tiếp tục tồn tại. Cần thiết kế vòng đời và thứ tự xử lý ngay từ đầu.

## 11. Đánh giá khả năng tái định danh theo bối cảnh

Không có một công thức duy nhất cho mọi sản phẩm. Một mô hình đánh giá thực hành là đặt câu hỏi theo năm khía cạnh:

| Khía cạnh | Câu hỏi trọng tâm | Tín hiệu rủi ro tăng |
| --- | --- | --- |
| **Tính duy nhất** | Có bao nhiêu người cùng chia sẻ một tổ hợp thuộc tính? | Tập nhỏ, tổ hợp hiếm, thông tin rất chính xác |
| **Khả năng liên kết** | Có khóa/mã bền vững hoặc dữ liệu chung giữa các kho không? | ID dùng chung, timestamps chính xác, cùng token nhiều bên |
| **Nguồn bổ trợ** | Bên xử lý/bên nhận có dữ liệu nào khác? | Danh sách công khai, dữ liệu tài khoản, dữ liệu đối tác |
| **Khả năng truy cập** | Ai có thể đọc, tải, ghép và truy vấn lặp? | Quyền quá rộng, CSV thô, truy vấn tùy ý |
| **Thời gian và quy mô** | Dữ liệu dài hạn, nhiều phiên hoặc nhiều lĩnh vực đến mức nào? | Lịch sử liên tục, nhiều năm, nhiều điểm tiếp xúc |

Quy trình đơn giản:

```mermaid
flowchart TD
    A["Liệt kê dữ liệu và mục đích"] --> B["Xác định định danh trực tiếp, ID bền vững, quasi-identifier"]
    B --> C["Vẽ luồng và các nguồn dữ liệu có thể liên kết"]
    C --> D["Đánh giá tính duy nhất và khả năng suy luận"]
    D --> E{"Rủi ro có chấp nhận được?"}
    E -->|Chưa| F["Giảm trường/độ chính xác, gom nhóm, tách mục đích, hạn chế quyền"]
    F --> C
    E -->|Có điều kiện| G["Ghi nhận biện pháp, chủ sở hữu, kiểm thử và ngày xem lại"]
```

Một điểm đáng chú ý là **rủi ro thay đổi theo thời gian**: bản ghi từng khó nhận diện có thể dễ liên kết hơn khi xuất hiện nguồn công khai mới, hệ thống được tích hợp hoặc dữ liệu tích lũy đủ dài. Vì vậy, đánh giá không nên chỉ thực hiện một lần khi phát hành.

### 11.1. Khi nào cần đánh giá tác động quyền riêng tư?

Nên cân nhắc đánh giá tác động quyền riêng tư (PIA) hoặc quy trình đánh giá tương ứng theo quy định và mức rủi ro khi:

- Định kết hợp nhiều nguồn dữ liệu để theo dõi hoạt động hoặc tạo hồ sơ hành vi của người dùng.
- Sử dụng vị trí/thiết bị chi tiết, thông tin nhạy cảm hoặc tập dữ liệu có thể suy ra đặc điểm nhạy cảm.
- Chia sẻ dữ liệu cấp bản ghi cho một bên nhận mới, nhất là khi họ có khả năng liên kết với dữ liệu khác.
- Thêm tính năng xuất dữ liệu, tìm kiếm cá nhân hoặc dashboard nhiều bộ lọc.
- Thay đổi mục đích xử lý, thời hạn lưu giữ hay phạm vi người có thể truy cập.

PIA cần mô tả mục đích, tính cần thiết, luồng dữ liệu, nguồn bổ trợ, rủi ro đối với cá nhân, biện pháp giảm thiểu, rủi ro còn lại và trách nhiệm phê duyệt/giám sát.

## 12. Tình huống thực hành: báo cáo tiến độ học viên theo chi nhánh

Một tổ chức vận hành nền tảng học tập có 20 chi nhánh. Nhóm đào tạo muốn chia sẻ báo cáo tiến độ theo chi nhánh và nhóm tuổi cho các quản lý. Một số chi nhánh chỉ có 3–4 học viên trong khóa, và các quản lý có danh sách người tham gia.

**Đề xuất ban đầu:** xuất CSV có `anonymous_student_id`, tuổi chính xác, chi nhánh, thời điểm từng bài học và điểm kiểm tra.

Dù tên cột là `anonymous_student_id`, đây vẫn là dữ liệu có rủi ro định danh cao vì người quản lý biết danh sách học viên; dấu thời gian và điểm tạo khác biệt rõ trong nhóm nhỏ. Tên gọi “anonymous” không thay đổi bản chất khả năng liên kết.

**Thiết kế đề xuất sau khi rà soát:**

| Quyết định | Lý do |
| --- | --- |
| Xác định báo cáo cần so sánh tỷ lệ hoàn thành và hỗ trợ nhóm, không cần phân tích từng cá nhân trong xuất dữ liệu mặc định | Giảm phạm vi xử lý từ đầu |
| Hiển thị thống kê theo nhóm tuổi rộng và vùng/chi nhánh đủ số học viên | Giảm tổ hợp hiếm |
| Không gửi ID học viên hoặc lịch sử sự kiện chi tiết trong báo cáo phổ thông | Giảm khả năng liên kết |
| Đặt điều kiện nhóm tối thiểu và hạn chế truy vấn chênh lệch nhiều lần | Giảm suy luận từ nhóm nhỏ |
| Nếu nghiệp vụ thực sự cần xem học viên cụ thể, mở luồng riêng có phân quyền và mục đích rõ ràng | Tách xử lý cá nhân khỏi báo cáo tổng hợp |
| Giới hạn xuất, ghi nhận truy cập thích hợp và quy định lưu giữ | Kiểm soát phát tán bản sao |
| Kiểm thử với chi nhánh nhỏ nhất và các tổ hợp lọc hiếm | Kiểm chứng tình huống rủi ro thực tế |

### 12.1. Tiêu chí chấp nhận để triển khai

- [ ] Tài liệu thiết kế nêu mục đích từng trường trong báo cáo; trường thừa được loại bỏ.
- [ ] Người xem thường không truy cập bản ghi thô chỉ bằng thay đổi URL hoặc tham số API.
- [ ] Không thể lọc xuống số liệu nhóm nhỏ ngoài ngưỡng kiểm soát đã duyệt.
- [ ] Các truy vấn lặp hoặc chênh lệch kết quả đã được xem xét rủi ro suy luận.
- [ ] Export không có mã liên kết bền vững và dấu thời gian chi tiết nếu mục đích không cần.
- [ ] Người cần hỗ trợ từng học viên dùng luồng có phân quyền riêng.
- [ ] Nguồn dữ liệu của người nhận và khả năng nhận diện lại đã được đánh giá.
- [ ] Đã có hạn lưu, chủ sở hữu, cách xử lý bản sao và cơ chế thay đổi mục đích.

## 13. Phản mẫu và cách khắc phục

| Phản mẫu | Vì sao không đủ | Điều chỉnh thực tế |
| --- | --- | --- |
| “Đã xóa tên, vậy là ẩn danh” | Các trường khác vẫn có thể liên kết lại | Đánh giá quasi-identifier và nguồn bổ trợ |
| “UUID ngẫu nhiên thì không phải dữ liệu cá nhân” | ID bền vững vẫn theo dõi cùng người | Giảm thời hạn, tách mục đích, giới hạn ánh xạ |
| “Hash email không thể đảo nên an toàn” | Email dễ đoán và băm ổn định có thể dò/ghép | Cân nhắc HMAC nếu cần giả danh; tiếp tục kiểm soát dữ liệu |
| “IP không phải tên người nên luôn vô hại” | Có thể kết hợp log, thời điểm, tài khoản và nguồn khác | Đánh giá trường theo ngữ cảnh và mục đích |
| “Bảng chỉ có tổng số nên không thể lộ cá nhân” | Nhóm quá nhỏ và truy vấn chênh lệch có thể làm lộ giá trị | Kiểm soát kích thước nhóm, bộ lọc, truy vấn |
| “Mã hóa là ẩn danh hóa” | Bên có khóa vẫn đọc được, metadata còn tồn tại | Kiểm soát khóa và quyền; đánh giá khả năng nhận diện |
| “Đối tác chỉ nhận dữ liệu giả danh nên không cần kiểm soát” | Đối tác có thể nối nguồn riêng hoặc chia sẻ tiếp | Đánh giá khả năng nhận diện và ràng buộc bên nhận |
| “Đã xóa tài khoản là không còn dữ liệu cá nhân” | Log, event, các ID và bản sao vẫn có thể gắn với người | Thiết kế hành trình xóa trên toàn bộ vòng đời |
| “Đánh giá rủi ro một lần là đủ” | Nguồn dữ liệu mới và tích lũy hành vi thay đổi rủi ro | Đánh giá lại khi tích hợp, thay đổi schema hoặc phát hành dữ liệu |

## 14. Bảng truy vết từ yêu cầu đến kiểm chứng

| Mã | Yêu cầu quyền riêng tư | Điểm kiểm soát | Bằng chứng |
| --- | --- | --- | --- |
| IDR-01 | Sự kiện phân tích chỉ dùng trường thiết yếu | Event schema, allowlist API/SDK | Contract test không chứa email, vị trí thừa |
| IDR-02 | Không dùng mã bền vững chung cho các mục đích không cần liên kết | Dịch vụ cấp mã và quản lý khóa | Review cấu hình, test khả năng tách namespace |
| IDR-03 | Người xem dashboard không nhận diện học viên từ nhóm nhỏ | Backend tổng hợp và bộ lọc | Kiểm thử bộ lọc, thử suy luận từ truy vấn chênh lệch |
| IDR-04 | Quyền xem dữ liệu chi tiết theo nghiệp vụ cụ thể | Middleware phân quyền, truy vấn dữ liệu | Test truy cập trái quyền, audit phù hợp |
| IDR-05 | Hết hạn hoặc yêu cầu hợp lệ được xử lý trên các bản ghi liên kết | Catalog, bảng ánh xạ, tác vụ xóa | Đối soát kết quả xóa qua các kho |
| IDR-06 | Chia sẻ dữ liệu được đánh giá trước khi mở luồng mới | Quy trình review tích hợp | Danh mục bên nhận, hồ sơ đánh giá và phê duyệt |

Bảng truy vết hữu ích nhất khi có **người chịu trách nhiệm**, ngày kiểm tra và kết quả thực tế. Nếu thiếu bằng chứng ở một điểm, yêu cầu vẫn có nguy cơ chỉ tồn tại trên tài liệu.

## 15. Câu hỏi tự kiểm tra

1. Một sự kiện chỉ gồm `anonymous_id`, timestamp và mã bài học. Trong những điều kiện nào nó vẫn có thể là dữ liệu liên quan đến một cá nhân có thể nhận diện?
2. Vì sao tổ hợp “nhóm tuổi + ca học + chi nhánh” có thể nguy hiểm hơn từng cột riêng lẻ?
3. Một tập dữ liệu đã được băm email bằng SHA-256. Có thể kết luận đã ẩn danh không? Hãy giải thích rủi ro liên kết và dò từ điển.
4. Dashboard không hiển thị học viên, nhưng có thể lọc từng chi nhánh, ca học và nhóm tuổi. Bạn sẽ thử những kịch bản nào để đánh giá nguy cơ suy luận?
5. Nếu đối tác nhận dữ liệu có mã giả danh, tại sao vẫn cần biết đối tác sở hữu những tập dữ liệu bổ trợ nào?
6. Vì sao phải lên kế hoạch xử lý bảng ánh xạ trước khi xóa hoặc phá hủy khóa liên kết?
7. Khi thêm một trường `device_id` vào event phân tích, bạn cần cập nhật những phần nào của đặc tả, luồng dữ liệu, kiểm thử và đánh giá quyền riêng tư?

### Bài tập áp dụng

Chọn một bộ dữ liệu giả lập của nền tảng học tập gồm `user_id`, `course_id`, `login_time`, `district`, `age_group` và `completion_percent`. Không sử dụng dữ liệu học viên thật để thực hành.

Thực hiện bốn bước:

1. Phân loại thuộc tính nào định danh rõ ràng trong ngữ cảnh, thuộc tính nào có thể trở thành quasi-identifier; chỉ ra ít nhất hai cách liên kết.
2. Mô tả một bên nhận cụ thể, quyền họ có và các nguồn dữ liệu họ có thể kết hợp.
3. Thiết kế bộ dữ liệu mới phục vụ mục tiêu “so sánh tỷ lệ hoàn thành theo khóa mỗi tháng”, chỉ giữ độ chi tiết cần thiết.
4. Viết ba kiểm thử có kết quả pass/fail rõ ràng, bao gồm một kiểm thử nhóm nhỏ và một kiểm thử quyền xuất dữ liệu.

**Tiêu chí đánh giá:** Phương án tốt phải chứng minh được **dữ liệu nào là cần thiết, rủi ro liên kết xuất hiện ở đâu, kiểm soát nào chặn rủi ro và bằng chứng kiểm tra nào xác nhận điều đó**.

## 16. Ghi nhớ

- **Không có tên chưa chắc đã vô danh.** Một cá nhân vẫn có thể được nhận diện qua tổ hợp thuộc tính, mã bền vững, dữ liệu hành vi, vị trí và nguồn bổ trợ.
- **Đánh giá theo bối cảnh.** Khả năng liên kết và tái định danh phụ thuộc quy mô nhóm, thời gian, độ chi tiết, bên nhận và dữ liệu họ có.
- **Giả danh hóa giúp giảm rủi ro nhưng thường vẫn có khả năng liên kết.** Băm, mã hóa và đổi tên cột không tự biến dữ liệu thành ẩn danh.
- **Áp dụng Privacy by Design suốt vòng đời.** Thu thập tối thiểu, tách mục đích, bảo vệ bảng ánh xạ, phân quyền, hạn chế xuất, kiểm soát bên nhận và xây cơ chế lưu giữ/xóa có thể kiểm chứng.
- **Theo dõi rủi ro khi hệ thống thay đổi.** Thêm trường, nguồn dữ liệu, đối tác hoặc bộ lọc dashboard có thể khiến dữ liệu cũ trở nên nhận diện được nhiều hơn.

Trong mọi thiết kế xử lý dữ liệu cá nhân, hãy hỏi: **“Một người có thể bị phân biệt, theo dõi, liên kết hoặc nhận diện lại bằng các thông tin này không; ai có khả năng thực hiện và chúng ta có thật sự cần độ chi tiết đó không?”**
