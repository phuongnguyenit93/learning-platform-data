# Bảo trì, tương thích ngược, nợ kỹ thuật và cải tiến từng bước

Một chương trình chạy đúng khi mới phát hành chưa chắc tiếp tục chạy đúng sau một năm. Dữ liệu tăng lên, yêu cầu sản phẩm đổi, hệ điều hành và thư viện được cập nhật, khách hàng vẫn sử dụng phiên bản ứng dụng cũ, trong khi người lập trình ban đầu có thể không còn làm việc với dự án. Vì vậy, **phát triển phần mềm bao gồm cả duy trì khả năng thay đổi an toàn theo thời gian**.

Trong nền tảng khoa học máy tính, tư duy về thuật toán, cấu trúc dữ liệu, biểu diễn thông tin, cơ sở dữ liệu, mạng và hệ điều hành giúp ta hiểu vì sao một thay đổi nhỏ ở mã nguồn đôi khi có ảnh hưởng lớn đến hành vi của cả hệ thống. Bài học này trình bày cách bảo trì có chủ đích, giữ hợp đồng tương thích, quản lý nợ kỹ thuật và chuyển đổi thiết kế qua các bước có thể kiểm tra.

## 1. Mục tiêu học tập

Sau khi học, bạn có thể:

1. Phân biệt các loại bảo trì phần mềm và nhận diện nguyên nhân làm chi phí thay đổi tăng.
2. Xác định **hợp đồng tương thích** ở API, dữ liệu, sự kiện, cấu hình và hành vi người dùng.
3. Giải thích **tương thích ngược** trong ngữ cảnh cụ thể, nhận biết thay đổi dễ gây lỗi dù cú pháp vẫn hợp lệ.
4. Phân biệt nợ kỹ thuật với mọi đoạn mã chưa hoàn hảo, đánh giá chi phí tích lũy và ưu tiên xử lý dựa trên tác động.
5. Thực hiện cải tiến từng bước bằng kiểm thử bảo vệ hành vi, thay đổi bổ sung, chuyển đổi dữ liệu và loại bỏ thành phần cũ sau khi xác minh.
6. Lập kế hoạch phát hành, theo dõi và khôi phục khi nhiều phiên bản cùng tồn tại.

## 2. Bảo trì phần mềm: công việc diễn ra sau và trong mỗi lần phát hành

**Bảo trì phần mềm (software maintenance)** là những thay đổi nhằm sửa sai, thích nghi với môi trường, cải thiện chất lượng hoặc ngăn ngừa rủi ro trong suốt vòng đời phần mềm. Bảo trì không đồng nghĩa chỉ với sửa lỗi và không bắt đầu sau khi “hoàn tất phát triển”; nó diễn ra liên tục giữa các đợt phát hành.

| Loại bảo trì | Mục đích | Ví dụ trong nền tảng học tập |
| --- | --- | --- |
| **Sửa lỗi (corrective)** | Khắc phục hành vi sai đã quan sát. | Sửa lỗi tính tỷ lệ hoàn thành khi một khóa học có bài bị ẩn. |
| **Thích nghi (adaptive)** | Giữ hệ thống hoạt động khi môi trường hoặc phụ thuộc đổi. | Cập nhật mã khi thư viện xác thực thay đổi API hoặc khi nền tảng cơ sở dữ liệu được nâng cấp. |
| **Hoàn thiện (perfective)** | Cải thiện hiệu năng, trải nghiệm hoặc khả năng mở rộng theo nhu cầu. | Tối ưu truy vấn danh sách bài khi số người học tăng. |
| **Phòng ngừa (preventive)** | Giảm khả năng hỏng hoặc chi phí sửa đổi về sau. | Tách logic chấm điểm khỏi bộ điều khiển HTTP và thêm kiểm thử. |

Một thay đổi có thể thuộc nhiều loại: nâng phiên bản thư viện để vá lỗ hổng vừa là thích nghi, vừa là phòng ngừa. Phân loại giúp giải thích mục đích, nhưng hiệu quả cuối cùng cần được đánh giá qua hành vi và rủi ro thực tế.

### 2.1. Vì sao bảo trì thường khó hơn viết mới?

- **Kiến thức ngầm:** lý do chọn thuật toán, ý nghĩa dữ liệu hoặc trường hợp đặc biệt không được ghi lại.
- **Phụ thuộc:** một hàm tưởng như cục bộ lại được nhiều mô-đun gọi; thay đổi dạng dữ liệu có thể chạm cả API, báo cáo và kho lưu trữ.
- **Trạng thái đã tồn tại:** dữ liệu cũ, phiên người dùng đang hoạt động, bản ghi lưu trong cache và các máy chủ chạy nhiều phiên bản.
- **Điều kiện thực tế:** tải và phân bố dữ liệu sản xuất khác dữ liệu thử nghiệm; có thời gian ngừng dịch vụ được phép hoặc không.
- **Rủi ro hồi quy:** sửa một hành vi có thể vô tình làm hỏng hành vi khác mà người dùng đang phụ thuộc.

Có thể hình dung chi phí của một thay đổi qua nhiều thành phần:

```text
Tổng chi phí thay đổi
  = thời gian hiểu hệ thống
  + thời gian sửa mã và dữ liệu
  + thời gian kiểm tra
  + thời gian phát hành, giám sát và xử lý sự cố
```

Đây là mô hình suy nghĩ, không phải công thức tài chính cố định. Thiết kế dễ bảo trì giảm chi phí hiểu và kiểm chứng; kiểm thử tự động làm thay đổi ít rủi ro hơn; quan sát vận hành giúp phát hiện sai sót trước khi lan rộng.

### 2.2. Những thuộc tính giúp bảo trì an toàn

**Tính mô-đun:** thành phần có trách nhiệm rõ ràng, phụ thuộc được khai báo và ít ảnh hưởng dây chuyền. **Tính dễ hiểu:** tên, kiểu dữ liệu, bất biến và lý do thiết kế phản ánh đúng hành vi. **Tính dễ kiểm thử:** phần tính toán có thể thử độc lập, ranh giới mạng và cơ sở dữ liệu được kiểm soát trong kiểm thử. **Tính quan sát được:** có log phù hợp, metric và tracing theo yêu cầu, nhưng không ghi lộ dữ liệu nhạy cảm. **Khả năng triển khai:** có thể phát hành một thay đổi nhỏ và biết cách quay lại hoặc tiến tới phiên bản sửa lỗi.

Các thuộc tính này liên quan đến kiến thức khoa học máy tính: độ phức tạp thuật toán ảnh hưởng tốc độ khi dữ liệu tăng; tính bất biến và hợp đồng kiểu dữ liệu giúp suy luận hành vi; giao dịch cơ sở dữ liệu quyết định điều gì được lưu bền vững; độ trễ và lỗi mạng giải thích vì sao nhiều phiên bản cùng hoạt động cần giao thức có tính tương thích.

## 3. Tương thích ngược là giữ lời hứa với người đang dùng phiên bản cũ

Trong một ngữ cảnh đã xác định, **tương thích ngược (backward compatibility)** nghĩa là thành phần hoặc phiên bản mới vẫn hỗ trợ các hành vi và định dạng mà bên sử dụng phiên bản cũ được quyền kỳ vọng theo hợp đồng đã công bố.

Ví dụ: máy chủ API mới có thể tiếp tục nhận yêu cầu từ ứng dụng di động cũ; lược đồ cơ sở dữ liệu mới vẫn cho phép dịch vụ cũ truy vấn trong khoảng thời gian chuyển đổi; định dạng dữ liệu mới vẫn có thể giải mã bản ghi được lưu trước đó.

Để tránh nhầm thuật ngữ, hãy luôn nói rõ **ai là bên cung cấp, ai là bên tiêu thụ, phiên bản nào và thao tác nào**. “Tương thích” không có nghĩa mọi tổ hợp phiên bản trong mọi hướng đều hoạt động. *Tương thích tiến (forward compatibility)* thường nói đến khả năng một thành phần cũ xử lý dữ liệu hoặc giao thức từ phiên bản mới trong giới hạn đã thiết kế, chẳng hạn bỏ qua trường mở rộng không nhận biết. Đây là khả năng khác và cần kiểm thử riêng.

### 3.1. Các lớp hợp đồng cần xem xét

| Lớp hợp đồng | Điều bên sử dụng dựa vào | Ví dụ thay đổi có thể phá vỡ |
| --- | --- | --- |
| **Cú pháp API** | URL, method, tên trường, kiểu dữ liệu, mã trạng thái HTTP. | Đổi `full_name` thành `display_name` và xóa trường cũ ngay. |
| **Ngữ nghĩa API** | Ý nghĩa của hành động, giá trị, thời điểm xác nhận thành công. | Trả `200` “đã lưu” khi thực tế chỉ mới đưa việc ghi vào hàng đợi. |
| **Dữ liệu lưu trữ** | Cấu trúc bảng, ràng buộc, định dạng file và khả năng đọc dữ liệu cũ. | Xóa cột đang được chương trình cũ truy vấn. |
| **Sự kiện/thông điệp** | Schema, khóa định danh, thứ tự và quy tắc xử lý trùng. | Thay `lessonId` từ số sang chuỗi mà consumer cũ không hỗ trợ. |
| **Cấu hình/giao thức** | Tên biến cấu hình, giá trị mặc định, cách xác thực và thời hạn phiên. | Đổi mặc định phân quyền hoặc buộc dùng phương thức xác thực chưa được client hỗ trợ. |
| **Hành vi quan sát được** | Thứ tự kết quả, quy tắc làm tròn, xử lý lỗi, phân trang và thời gian. | Thay thứ tự kết quả mà không quy định ổn định khiến trang tiếp theo bị trùng hoặc thiếu. |

Một thay đổi có thể giữ nguyên kiểu dữ liệu nhưng **vẫn phá vỡ hợp đồng ngữ nghĩa**. Ví dụ trước đây `status = "completed"` nghĩa là điểm đã được tính và lưu, sau này cùng giá trị lại chỉ có nghĩa “đã nhận bài nộp”; màn hình và tích hợp cũ sẽ diễn giải sai dù API vẫn trả về chuỗi.

### 3.2. Thay đổi bổ sung và thay đổi phá vỡ hợp đồng

| Thay đổi | Đánh giá ban đầu | Điều cần kiểm tra |
| --- | --- | --- |
| Thêm trường phản hồi *không bắt buộc* | Thường tương thích với client biết bỏ qua trường lạ. | Client cũ có trình giải mã nghiêm ngặt không? |
| Thêm tham số yêu cầu có giá trị mặc định giữ hành vi cũ | Thường tương thích. | Giá trị mặc định có thật sự bảo toàn ngữ nghĩa? |
| Đổi tên hoặc xóa trường hiện có | Thường phá vỡ. | Có client đang gửi hoặc đọc trường đó không? |
| Thêm trường **bắt buộc** trong yêu cầu | Thường phá vỡ client cũ. | Client cũ có thể gửi trường mới không? |
| Đổi từ số nguyên sang chuỗi | Có thể phá vỡ cả bộ phân tích và quy tắc so sánh. | Hợp đồng schema và các ngôn ngữ client hỗ trợ ra sao? |
| Thêm giá trị mới cho enum | Có thể phá vỡ client dùng `switch` liệt kê đầy đủ. | Client có nhánh xử lý giá trị không nhận biết không? |
| Tối ưu nội bộ mà giữ nguyên đầu ra và lỗi đã cam kết | Có khả năng tương thích. | Kiểm thử có bao phủ cạnh và dữ liệu thật không? |
| Đổi quy tắc tính toán mặc dù URL không đổi | Có thể phá vỡ ngữ nghĩa. | Người dùng và hệ thống khác đang dựa vào cách tính cũ không? |

Không có danh sách “thay đổi an toàn tuyệt đối”: đánh giá phụ thuộc hợp đồng thực tế, cách client được viết và chính sách hỗ trợ. **Trường mới là tùy chọn đối với máy chủ** vẫn có thể gây lỗi nếu một client cũ mặc định từ chối mọi trường JSON không biết.

### 3.3. Định dạng dữ liệu có khả năng mở rộng

Khi thiết kế API hoặc thông điệp, thường nên quy định cách xử lý trường không biết và giá trị enum không biết, tránh tái sử dụng một trường với ý nghĩa khác, và dùng tên/định dạng ổn định. Tuy nhiên, quy tắc “bỏ qua trường lạ” chỉ hợp lý khi trường đó thực sự không ảnh hưởng an toàn và đúng đắn. Không được âm thầm bỏ qua trường bắt buộc để xác thực, phân quyền hoặc bảo vệ giao dịch.

Ví dụ phản hồi cũ:

```json
{
  "lesson_id": 42,
  "completed": true
}
```

Một phản hồi mở rộng có thể là:

```json
{
  "lesson_id": 42,
  "completed": true,
  "completed_at": "2026-11-29T10:00:00Z"
}
```

Nếu hợp đồng cũ cho phép bỏ qua trường chưa biết, client chỉ đọc `lesson_id` và `completed` vẫn có thể hoạt động. Ngược lại, nếu đổi `completed` thành `progress_state` và bỏ trường cũ, client trước đây có thể hiểu trạng thái là chưa hoàn thành. Nếu cần ý nghĩa mới, việc thêm trường, giai đoạn chuyển đổi hoặc tạo phiên bản API mới cần được cân nhắc.

### 3.4. Phiên bản và chính sách ngừng hỗ trợ

Đánh số phiên bản giúp truyền đạt kỳ vọng thay đổi. Với sản phẩm công bố **Semantic Versioning** và tuân thủ đúng quy ước đó, phiên bản `MAJOR.MINOR.PATCH` thường diễn tả thay đổi không tương thích của API công khai, tính năng mới tương thích và sửa lỗi tương thích. Nhưng chỉ nhìn số phiên bản **không chứng minh** hệ thống tương thích: còn phải biết “API công khai” bao gồm gì, phiên bản nào được hỗ trợ, quy trình triển khai và hành vi thực tế.

Một chính sách hợp lý cần nói rõ:

- Phiên bản client/API nào được hỗ trợ, trong bao lâu, và cách phát hiện client còn hoạt động.
- Thay đổi nào cần thông báo trước; thời gian chuyển đổi; kênh và cách hướng dẫn nâng cấp.
- Khi nào đánh dấu `deprecated` (khuyến cáo ngừng dùng), khi nào thật sự `removed` (bị xóa).
- Trình tự chuyển đổi, chỉ số kiểm tra mức sử dụng cũ và cách xử lý client không cập nhật.

Ứng dụng di động có thể hoạt động ngoại tuyến hoặc không được người dùng cập nhật ngay. Vì vậy, **máy chủ triển khai xong** không chứng minh **mọi client đã chuyển đổi**.

## 4. Nợ kỹ thuật: lợi ích ngắn hạn và chi phí trả trong tương lai

**Nợ kỹ thuật (technical debt)** là những lựa chọn thiết kế hoặc triển khai tạo ra chi phí bổ sung khi phát triển, kiểm thử hoặc vận hành về sau, thường vì nhóm chấp nhận một giải pháp nhanh hoặc đơn giản trong bối cảnh trước mắt. Phép ẩn dụ “nợ” hữu ích khi phân biệt:

- **Khoản gốc:** công sức cần thiết để thay đổi thiết kế hoặc loại bỏ nguyên nhân gây cản trở.
- **Tiền lãi:** thời gian, rủi ro và công sức bổ sung liên tục phát sinh khi phải làm việc trên thiết kế đó.

Nợ kỹ thuật có thể **cố ý**: nhóm chọn tích hợp trực tiếp trong đợt thử nghiệm để kiểm chứng nhu cầu trước khi đầu tư vào kiến trúc linh hoạt. Nó cũng có thể **ngoài ý muốn**: thiếu hiểu biết, yêu cầu đổi hoặc sự tăng trưởng dữ liệu khiến một cách làm từng hợp lý không còn phù hợp.

**Không phải mọi đoạn mã chưa đẹp đều là nợ cần trả ngay.** Một hàm ngắn, ít thay đổi và dễ kiểm thử có thể chấp nhận được dù không hoàn hảo về phong cách. Ngược lại, một bảng dữ liệu thiếu ràng buộc quan trọng có thể là rủi ro lớn dù mã trông gọn.

### 4.1. Các biểu hiện phổ biến

| Biểu hiện | “Tiền lãi” thường gặp | Phương án trả nợ có thể xem xét |
| --- | --- | --- |
| Logic nghiệp vụ bị lặp ở nhiều nơi | Mỗi sửa lỗi phải cập nhật và kiểm thử nhiều bản. | Hợp nhất quy tắc sau khi xác minh chúng thực sự cùng ngữ nghĩa. |
| Mô-đun phụ thuộc chéo | Một thay đổi lan nhiều thư mục, khó kiểm thử độc lập. | Định nghĩa ranh giới rõ, đảo chiều phụ thuộc nơi thích hợp. |
| Thiếu kiểm thử cho đường xử lý quan trọng | Mỗi lần sửa phải kiểm thử thủ công nhiều và sợ hồi quy. | Thêm kiểm thử đặc trưng hành vi trước khi tái cấu trúc. |
| Thiếu chỉ mục cho truy vấn được dùng nhiều | Thời gian xử lý tăng theo lượng dữ liệu, giảm độ ổn định. | Đo kế hoạch thực thi, tạo chỉ mục đúng truy vấn và cân nhắc chi phí ghi. |
| Thư viện cũ hết hỗ trợ | Khó vá lỗi, khó tương thích hệ điều hành hoặc runtime mới. | Lập lộ trình nâng cấp theo từng phiên bản và xác minh tương thích. |
| Hợp đồng API không rõ ràng | Các nhóm hiểu khác nhau, nhiều lỗi tích hợp. | Ghi schema, ví dụ, kiểm thử hợp đồng và chính sách thay đổi. |

Một thành phần thường được sửa càng nhiều, “tiền lãi” do thiết kế khó hiểu càng có cơ hội tích lũy. Khi xem xét nợ, hỏi: **phần nào hay thay đổi, ảnh hưởng bao nhiêu người, lỗi gây hậu quả gì, và có thể cải thiện bằng bước nhỏ nào?**

### 4.2. Đánh giá ưu tiên bằng dữ liệu

Không cần quy đổi mọi rủi ro thành tiền. Nhưng nên thu thập chỉ dấu như: số giờ sửa/kiểm thử một thay đổi; số lỗi hồi quy; tần suất sự cố; thời gian khôi phục; độ trễ và tỷ lệ lỗi; phần trăm thay đổi chạm nhiều thành phần; thời gian nâng cấp phụ thuộc.

Ví dụ minh họa: vì logic tính tiến độ được sao chép, nhóm mất thêm khoảng **4 giờ mỗi tháng** để sửa và kiểm tra ở nhiều nơi. Nếu hợp nhất logic tốn **12 giờ** và thực sự loại bỏ khoản công việc lặp, thời gian hoàn vốn đơn giản là:

```text
12 giờ / (4 giờ mỗi tháng) = 3 tháng
```

Đây chỉ là **ước lượng để ra quyết định**, phụ thuộc giả định tần suất thay đổi không đổi, giải pháp mới không tạo chi phí mới và không có rủi ro triển khai. Không nên coi phép tính là bằng chứng chắc chắn; với rủi ro mất dữ liệu hoặc lỗ hổng bảo mật, mức độ nghiêm trọng có thể quan trọng hơn thời gian hoàn vốn.

Một danh sách quản lý nợ kỹ thuật nên có: vị trí, biểu hiện, tác động, bằng chứng, phương án trả, ước lượng chi phí, người phụ trách, điều kiện ưu tiên và ngày xem xét lại. Tránh ghi mơ hồ như “cần refactor toàn bộ hệ thống”; thay bằng việc cụ thể như “tách bộ quy tắc tính tiến độ và thêm 6 kiểm thử cho các trường hợp đang gặp lỗi”.

### 4.3. Khi nào nên trả nợ?

Nên ưu tiên khi nợ tạo lỗi hoặc rủi ro lớn, nằm trên đường phát triển sắp thay đổi thường xuyên, cản trở một yêu cầu có giá trị, hoặc có giải pháp nhỏ với chi phí hợp lý. Có thể trì hoãn có ý thức khi mã ổn định, tác động thấp, việc thay đổi rủi ro hơn giữ nguyên hoặc hệ thống sắp ngừng sử dụng. **Quyết định trì hoãn** cũng nên có lý do và thời điểm xem xét lại.

## 5. Cải tiến từng bước: thay đổi nhỏ để quản lý bất định

**Cải tiến từng bước (incremental improvement)** là chia một mục tiêu thay đổi lớn thành các bước nhỏ, mỗi bước có phạm vi rõ, có khả năng triển khai và kiểm chứng. Mục tiêu không chỉ là giảm kích thước commit; nó là giảm số giả định và nguyên nhân lỗi phải xử lý cùng lúc.

Trong tái cấu trúc mã (*refactoring*), ta thay đổi cấu trúc bên trong **mà giữ nguyên hành vi quan sát được theo hợp đồng hiện tại**. Thêm tính năng, đổi quy tắc nghiệp vụ và di chuyển dữ liệu có thể đi cùng quá trình cải tiến, nhưng cần nhận diện riêng vì không còn là tái cấu trúc thuần túy.

### 5.1. Một vòng cải tiến nhỏ

1. **Chọn điểm đau có bằng chứng:** lỗi, độ trễ, khó kiểm thử hoặc thay đổi kéo dài.
2. **Ghi lại hành vi cần giữ:** dữ liệu vào, dữ liệu ra, lỗi, trạng thái và ràng buộc bảo mật.
3. **Thêm lưới an toàn:** kiểm thử đơn vị cho logic, kiểm thử tích hợp cho dữ liệu, kiểm thử hợp đồng cho API.
4. **Thay đổi một phần nhỏ:** tách hàm, thêm trường tùy chọn, đổi một đường đọc/ghi hoặc thử tính năng qua cờ.
5. **Xác minh:** chạy kiểm thử liên quan, so sánh kết quả và quan sát tín hiệu vận hành.
6. **Phát hành có kiểm soát:** tăng dần phạm vi khi đủ bằng chứng; khôi phục hoặc tắt cờ nếu có dấu hiệu lỗi.
7. **Dọn phần cũ khi an toàn:** sau khi đã chứng minh không còn bên phụ thuộc và có kế hoạch xử lý dữ liệu cũ.

Không phải thay đổi nào cũng đảo ngược dễ dàng. Tắt cờ tính năng có thể khôi phục đường xử lý; xóa dữ liệu hoặc thay đổi cấu trúc phá hủy có thể không thể “rollback” nếu không có bản sao và kế hoạch phục hồi.

### 5.2. Ví dụ tái cấu trúc một quy tắc tính toán

Giả sử bộ điều khiển HTTP vừa xử lý xác thực, vừa tính tổng điểm. Ta muốn rút công thức tính điểm ra một hàm thuần để dễ kiểm thử, nhưng **không thay đổi quy tắc**: mỗi đáp án đúng nhận 10 điểm, tối đa 100 điểm.

Trước:

```javascript
function submitQuiz(req, res) {
  // Đã xác thực và kiểm tra quyền ở middleware.
  let score = 0;
  for (const answer of req.body.answers) {
    if (answer.correct === true) score += 10;
  }
  if (score > 100) score = 100;
  res.json({ score });
}
```

Sau bước tách nhỏ:

```javascript
function calculateQuizScore(answers) {
  let score = 0;
  for (const answer of answers) {
    if (answer.correct === true) score += 10;
  }
  return Math.min(score, 100);
}

function submitQuiz(req, res) {
  // Việc xác thực và kiểm tra quyền vẫn thuộc luồng HTTP.
  res.json({ score: calculateQuizScore(req.body.answers) });
}
```

Kiểm thử đặc trưng trước và sau có thể bao gồm: không có đáp án → 0; hai đáp án đúng → 20; mười lăm đáp án đúng → 100; giá trị `correct` khác boolean `true` không được tính. Ví dụ giả định dữ liệu đầu vào đã được kiểm tra ở tầng nhận yêu cầu; nếu chưa có kiểm tra schema, đó là việc riêng cần triển khai và đánh giá khả năng tương thích khi thay hành vi lỗi.

Sự thay đổi nhỏ này tạo **đường ranh giới** để sau đó tối ưu hoặc bổ sung quy tắc một cách có chủ đích. Nó không tự động chứng minh hàm đã đúng với mọi quy tắc sản phẩm; phải đối chiếu yêu cầu thực tế.

## 6. Ví dụ lớn: đổi tên trường dữ liệu khi nhiều phiên bản cùng chạy

Giả sử hệ thống có bảng `learners` chứa cột `full_name`. Một yêu cầu mới muốn đổi tên thành `display_name` để phản ánh tên người học chọn hiển thị. Nhiều ứng dụng cũ, dịch vụ báo cáo và các máy chủ trong lúc triển khai vẫn đọc/ghi `full_name`.

Đổi tên trực tiếp:

```sql
-- KHÔNG làm ngay nếu phiên bản cũ còn phụ thuộc full_name.
ALTER TABLE learners RENAME COLUMN full_name TO display_name;
```

có thể làm truy vấn ở phiên bản cũ lỗi ngay. Cách thay đổi an toàn hơn là **mở rộng → chuyển đổi → thu hẹp (expand → migrate → contract)**.

### 6.1. Giai đoạn 1 — Mở rộng schema

Thêm cột mới nhưng chưa xóa cột cũ. Ví dụ PostgreSQL:

```sql
ALTER TABLE learners
ADD COLUMN display_name TEXT;
```

Giai đoạn này `full_name` tiếp tục là **nguồn dữ liệu chuẩn**. Phiên bản cũ vẫn chỉ biết trường cũ; phiên bản mới, nếu cần ghi tên, ghi `full_name` và đồng thời cập nhật `display_name`. Mọi đường đọc quyết định ý nghĩa chính thức của tên tiếp tục đọc `full_name` khi máy chủ cũ còn có thể ghi vào đó.

Một phiên bản API mới có thể trả **cả hai trường**, với cùng một giá trị lấy từ nguồn chuẩn đang dùng:

```json
{
  "learner_id": 42,
  "full_name": "An Nguyen",
  "display_name": "An Nguyen"
}
```

Lúc này tên mới chỉ là **tên thay thế** cho cùng nội dung. Nếu về sau `display_name` được phép khác tên pháp lý hoặc tên đầy đủ, đó là **thay đổi ngữ nghĩa riêng** và cần xác định yêu cầu, quyền riêng tư cùng cách chuyển đổi trước khi thực hiện.

> **Cạm bẫy quan trọng:** Không thể chỉ “ghi cả hai trường ở phiên bản mới, đọc ưu tiên trường mới” rồi mặc định an toàn. Một máy chủ hoặc tiến trình cũ vẫn chỉ ghi `full_name`, khiến `display_name` trở thành giá trị cũ. Cần giữ một nguồn chuẩn trong giai đoạn hai phiên bản cùng tồn tại, hoặc thiết kế đồng bộ cập nhật ở nơi tất cả các đường ghi đều phải đi qua (ví dụ cơ chế đồng bộ tại CSDL, được kiểm tra cẩn thận).

### 6.2. Giai đoạn 2 — Chuyển đổi các đường ghi và kiểm tra dữ liệu

Thực hiện lần lượt:

1. Triển khai mã mới có khả năng đọc schema đã mở rộng; bảo đảm hệ thống cũ vẫn hoạt động.
2. Chuyển các dịch vụ, job định kỳ và tích hợp còn ghi `full_name` sang phiên bản mới.
3. Xác nhận **không còn đường ghi cũ** bằng log phiên bản, telemetry và kiểm tra danh sách thành phần sử dụng; không chỉ dựa vào việc ứng dụng chính đã triển khai.
4. Đồng bộ dữ liệu lịch sử từ `full_name` sang `display_name`, xử lý theo lô với giao dịch và giới hạn phù hợp lượng dữ liệu, rồi kiểm tra chênh lệch.
5. Khi dữ liệu đã đồng bộ và không còn người ghi cũ, cho phần mã mới đọc `display_name` như nguồn chuẩn; duy trì khả năng xuất `full_name` cho các client cũ đang được hỗ trợ.

Minh họa câu lệnh đồng bộ cho **bảng thử nghiệm nhỏ**:

```sql
UPDATE learners
SET display_name = full_name
WHERE display_name IS DISTINCT FROM full_name;
```

Trong hệ thống lớn, không nên chạy lệnh cập nhật toàn bảng một cách tùy tiện: cần chia lô bằng khóa chính, theo dõi khóa/IO/WAL, khả năng tiếp tục khi gián đoạn và kiểm tra kết quả. Việc đồng bộ này cũng không được ghi đè một `display_name` đã được phép khác `full_name` theo yêu cầu mới; trong ví dụ này, hai trường **vẫn có cùng ngữ nghĩa** cho đến khi chuyển đổi xong.

### 6.3. Giai đoạn 3 — Thu hẹp sau khi hết phụ thuộc

Chỉ xem xét loại bỏ `full_name` khi:

- Các máy chủ, job và tích hợp không còn đọc/ghi cột cũ.
- Phiên bản client sử dụng trường API cũ đã hết thời hạn hỗ trợ theo chính sách, hoặc vẫn được phục vụ qua lớp chuyển đổi phù hợp.
- Đã kiểm tra dữ liệu, sao lưu, phương án phục hồi và tác động lên báo cáo.
- Đã có chỉ số chứng minh đường xử lý mới hoạt động ổn định.

Lúc đó nhóm mới có thể loại bỏ đường ghi cũ, bỏ phản hồi API cũ theo kế hoạch và cuối cùng xóa cột sau đợt chuyển đổi. **Xóa cột là thay đổi có thể phá hủy dữ liệu**, cần quyết định riêng; rollback mã ứng dụng sẽ không tự tạo lại dữ liệu đã xóa.

### 6.4. Trình tự triển khai vì sao quan trọng?

| Tổ hợp trong lúc triển khai | Kỳ vọng | Cách bảo đảm |
| --- | --- | --- |
| Ứng dụng cũ + schema mới có cả hai cột | Chạy được | Giữ `full_name`, ràng buộc và ngữ nghĩa cũ. |
| Ứng dụng mới + schema đã mở rộng | Chạy được | Mã mới hiểu hai cột và vẫn dùng nguồn chuẩn trong giai đoạn chuyển đổi. |
| Ứng dụng mới + schema cũ chưa thêm cột | Có thể lỗi | Triển khai mở rộng schema trước khi phát hành mã yêu cầu cột mới. |
| Ứng dụng cũ + schema đã xóa `full_name` | Sẽ lỗi nếu vẫn truy vấn cột đó | Chỉ thu hẹp sau khi chứng minh các phiên bản cũ đã được rút khỏi đường phục vụ. |

Thứ tự **mở rộng trước, mã tương thích sau, chuyển dữ liệu tiếp, xóa cũ cuối** giúp giảm rủi ro ở hệ thống có triển khai cuốn chiếu (*rolling deployment*). Tình huống cụ thể còn phụ thuộc loại CSDL, cơ chế khóa, phiên bản schema, mạng và cách triển khai; hãy kiểm tra trên môi trường đại diện trước.

## 7. Các cơ chế hỗ trợ cải tiến từng bước

### 7.1. Feature flag và phát hành theo tỷ lệ

**Feature flag** cho phép bật/tắt đường xử lý mới theo môi trường, nhóm người dùng hoặc phần trăm truy cập. Một trình tự thường dùng là thử nội bộ → nhóm nhỏ → nhiều nhóm hơn → toàn bộ. Mỗi giai đoạn cần nhìn vào tỷ lệ lỗi, độ trễ, bất thường dữ liệu và phản hồi người dùng.

Nhưng cờ tính năng không thay thế kiểm thử. Hai nhánh lâu ngày có thể lệch nhau; tắt cờ không hoàn tác được dữ liệu đã ghi theo định dạng mới. Nên quy định chủ sở hữu, ngày xem xét và thời điểm xóa cờ sau khi hoàn tất chuyển đổi.

### 7.2. Strangler pattern: thay dần quanh ranh giới

Với hệ thống lớn, có thể tạo một ranh giới định tuyến hoặc giao diện ổn định rồi chuyển từng chức năng từ thành phần cũ sang thành phần mới. Chẳng hạn dịch vụ mới xử lý truy vấn gợi ý bài học, trong khi chức năng đăng nhập và ghi tiến độ vẫn do hệ thống cũ quản lý. Mỗi lần chuyển cần xác định nguồn dữ liệu, quyền truy cập, logic chung và xử lý lỗi mạng.

Đây là **một lựa chọn** khi ranh giới rõ và có thể chuyển lưu lượng từng phần; không phải lý do mặc định để tách hệ thống thành microservices. Nếu hai thành phần phải ghi chung dữ liệu với ràng buộc chặt, tách vội có thể làm độ phức tạp giao dịch tăng mạnh.

### 7.3. Kiểm thử hợp đồng (contract testing)

Hệ thống có nhiều consumer nên xác định những gì mỗi consumer thật sự cần từ provider: tên trường, kiểu, giá trị lỗi, phiên bản, yêu cầu xác thực và ngữ nghĩa. Kiểm thử hợp đồng cho thấy provider mới còn đáp ứng cam kết đã thống nhất với consumer cũ hay không.

Ví dụ, một consumer cũ chỉ cần:

```json
{
  "lesson_id": 42,
  "completed": true
}
```

Hợp đồng phải xác định `completed` có nghĩa gì và khi nào nó đổi giá trị; kiểm thử chỉ xác nhận trường tồn tại là chưa đủ. Các kiểm thử hợp đồng bổ sung, không thay thế kiểm thử tích hợp và hành vi đầu cuối cho dữ liệu và trường hợp lỗi.

### 7.4. Quan sát, kiểm soát và khôi phục

Trước khi chuyển đường xử lý, nên có **số liệu nền (baseline)**. Khi phát hành, theo dõi chỉ số theo phiên bản/nhóm người dùng: tỷ lệ lỗi HTTP, p95/p99, độ dài hàng đợi nếu có, lỗi ghi dữ liệu, tỷ lệ dùng API cũ và độ lệch kết quả giữa hai đường tính toán.

Định nghĩa trước **ngưỡng dừng hoặc đảo chiều**: ví dụ tỷ lệ lỗi tăng vượt giới hạn đã thỏa thuận trong một khoảng thời gian có đủ mẫu. Thông số cụ thể phải dựa trên mức bình thường và mục tiêu dịch vụ thực tế, không lấy một con số minh họa làm chuẩn chung.

Khôi phục có thể gồm tắt flag, chuyển định tuyến về đường cũ, khôi phục phiên bản mã hoặc phát hành bản sửa. Khi dữ liệu đã biến đổi, cần kế hoạch phục hồi hoặc chuyển đổi ngược được kiểm chứng; rollback mã đơn lẻ có thể khiến phiên bản cũ không đọc được dữ liệu mới.

## 8. Kiểm thử và điều kiện chứng minh tương thích

Một kế hoạch kiểm thử tốt nên bao gồm nhiều góc nhìn:

| Kiểm thử | Câu hỏi cần trả lời |
| --- | --- |
| **Đơn vị** | Quy tắc tính toán giữ đúng với biên và trường hợp đặc biệt không? |
| **Đặc trưng hành vi (characterization)** | Mã cũ hiện trả kết quả gì, kể cả các trường hợp đang được phụ thuộc? |
| **Tích hợp dữ liệu** | Phiên bản ứng dụng cũ và mới đọc/ghi được với schema chuyển tiếp không? |
| **Hợp đồng API/sự kiện** | Consumer cũ còn hiểu phản hồi, mã lỗi và ngữ nghĩa không? |
| **Đầu cuối** | Người dùng hoàn thành quy trình từ thao tác đến dữ liệu lưu và phản hồi không? |
| **Hiệu năng** | Dưới tải đại diện, p95/p99, thông lượng và tỷ lệ lỗi có đạt mục tiêu không? |
| **Khôi phục** | Khi tiến trình hoặc một bước chuyển đổi thất bại, hệ thống phục hồi theo quy trình dự kiến không? |
| **Bảo mật** | Thay đổi có giữ kiểm tra quyền, xác thực và giới hạn hiển thị dữ liệu không? |

Kiểm thử đặc trưng hành vi cần được xem xét: không phải mọi lỗi cũ đều đáng giữ. Nếu hiện tại hệ thống trả kết quả sai, nhóm phải phân biệt **hành vi cần bảo toàn** và **lỗi cần sửa có chủ đích**, thông báo thay đổi nếu lỗi đó đã trở thành phần mà consumer đang phụ thuộc.

### 8.1. Ma trận phiên bản và dữ liệu

Lập một ma trận tối thiểu:

1. **Client cũ → API mới:** các thao tác được hỗ trợ có còn hoạt động không?
2. **Client mới → API mới:** tính năng mới có đúng và không làm mất hành vi cũ không?
3. **Ứng dụng cũ → schema chuyển tiếp:** truy vấn/ghi hiện hành còn được chấp nhận không?
4. **Ứng dụng mới → schema chuyển tiếp:** không có đọc nhầm dữ liệu khi hai phiên bản cùng chạy?
5. **Bản ghi lịch sử → mã đọc mới:** dữ liệu cũ có được giải mã, chuyển đổi và kiểm tra toàn vẹn không?
6. **Lỗi một nửa quá trình:** nếu triển khai dừng giữa chừng, có thể tiếp tục hoặc khôi phục ra sao?

Chú ý trường hợp **retry**, gửi trùng, yêu cầu đến sai thứ tự và thời gian phản hồi chậm. Trong hệ phân tán, thông điệp có thể được giao lại; logic xử lý cần idempotency hoặc ràng buộc dữ liệu thích hợp, không được mặc định mọi yêu cầu chỉ xảy ra một lần.

## 9. Quyết định giữa sửa ngay, trả nợ và thay thế hệ thống

Khi gặp thành phần khó bảo trì, thường có bốn hướng: (1) giữ nguyên và theo dõi, (2) sửa lỗi ở phạm vi nhỏ, (3) tái cấu trúc theo từng bước, (4) thay thế thành phần. Để chọn, cần cân nhắc:

- **Tác động:** thành phần phục vụ bao nhiêu người, sai sót có làm mất dữ liệu hoặc vi phạm quyền truy cập không?
- **Tần suất thay đổi:** nhóm phải sửa phần này bao nhiêu lần mỗi quý và mất bao lâu?
- **Tính đúng đắn đã biết:** có kiểm thử, mô tả hợp đồng và dữ liệu đặc trưng để so sánh không?
- **Phạm vi phụ thuộc:** thay một hàm, một API, một bảng hay nhiều dịch vụ cùng lúc?
- **Khả năng chuyển đổi:** có thể chạy song song, đưa lưu lượng từng phần, giữ dữ liệu cũ và đo được kết quả không?
- **Chi phí vòng đời:** tính cả phát triển, kiểm thử, vận hành và hỗ trợ các client cũ.

Thay toàn bộ phần mềm đôi khi là lựa chọn hợp lý, chẳng hạn nền tảng cũ không còn được hỗ trợ và không thể đáp ứng yêu cầu an toàn cần thiết. Nhưng khi hệ thống đang vận hành ổn định, một dự án viết lại toàn bộ có thể tái tạo những lỗi đã từng được giải quyết, đồng thời phát sinh chênh lệch dữ liệu và chuyển đổi kéo dài. Cần so sánh bằng bằng chứng và phương án triển khai cụ thể.

### 9.1. Ghi quyết định có thể xem xét lại

Một bản ghi ngắn theo dạng ADR (*Architecture Decision Record*) có thể chứa:

```markdown
# ADR-012: Chuyển tên người học qua schema bổ sung

## Bối cảnh
Client cũ đọc full_name; các phiên bản ứng dụng được triển khai cuốn chiếu.

## Quyết định
Thêm display_name tùy chọn, giữ full_name là nguồn chuẩn
trong thời gian còn đường ghi cũ. Chuyển từng consumer, kiểm tra
dữ liệu rồi mới loại bỏ cột cũ sau thời hạn hỗ trợ.

## Đánh đổi
Tạm duy trì hai cột và mã chuyển tiếp, đổi lại các phiên bản cũ
vẫn hoạt động trong quá trình triển khai.

## Kiểm chứng
Theo dõi đường ghi cũ, kiểm tra sai lệch tên, lỗi API và thử
khôi phục trước khi thay đổi phá hủy.
```

ADR giúp người đến sau hiểu vì sao một đoạn mã “thừa” vẫn cần tồn tại. Khi điều kiện thay đổi, tạo quyết định mới hoặc cập nhật theo quy ước lịch sử của dự án; tránh xóa mất lý do của quyết định cũ.

## 10. Bài tập thực hành

**Bối cảnh:** API trả danh sách khóa học bằng tham số `page` và `size`. Hệ thống mới muốn chuyển sang phân trang bằng `cursor` vì dữ liệu tăng nhanh, nhưng ứng dụng cũ vẫn dùng phân trang bằng số trang.

1. Liệt kê ít nhất ba phần của **hợp đồng cũ** ngoài tên hai tham số: ví dụ thứ tự kết quả, mã lỗi và ngữ nghĩa trang.
2. Xây dựng phương án tương thích: hỗ trợ `page/size` trong giai đoạn chuyển đổi, thêm `cursor` theo quy tắc rõ ràng; xử lý nếu client gửi cả hai kiểu tham số thế nào?
3. Nêu một lợi ích và hai giới hạn của phân trang bằng offset khi dữ liệu thay đổi trong lúc người dùng lật trang.
4. Thiết kế kiểm thử cho client cũ, client mới, dữ liệu mới thêm và dữ liệu bị xóa giữa hai lần yêu cầu.
5. Đặt hai chỉ số chứng minh có thể ngừng hỗ trợ kiểu cũ và viết một ADR ngắn cho quyết định.

**Gợi ý:** Nếu truy vấn chỉ dùng `ORDER BY created_at` khi nhiều khóa học có cùng thời điểm tạo, thứ tự có thể không ổn định. Một cách phân trang cursor vững hơn là dùng thứ tự tổng quát như `(created_at, id)` cùng cursor chứa cả hai giá trị; khi thiết kế phải xác định chiều sắp xếp, filter và tính chất thay đổi dữ liệu. Chuyển sang cursor **không tự giải quyết tất cả vấn đề nhất quán**: bản ghi thay đổi hoặc bị xóa vẫn có thể làm tập kết quả biến động theo thời gian.

## 11. Danh sách kiểm tra trước khi bảo trì hoặc chuyển đổi

- [ ] Đã xác định loại bảo trì, vấn đề thực tế và mục tiêu đo được.
- [ ] Đã phân biệt lỗi cần sửa với hành vi cũ phải tiếp tục hỗ trợ.
- [ ] Đã liệt kê các consumer, phiên bản, định dạng dữ liệu và hợp đồng có liên quan.
- [ ] Đã có kiểm thử đặc trưng, kiểm thử hợp đồng và kiểm thử trường hợp lỗi quan trọng.
- [ ] Đã lượng hóa hoặc mô tả tác động của nợ kỹ thuật trước khi ưu tiên.
- [ ] Đã chia thay đổi lớn thành các giai đoạn có thể kiểm chứng.
- [ ] Đã xử lý đúng thứ tự mở rộng schema, triển khai mã, di chuyển dữ liệu và thu hẹp.
- [ ] Đã có cách nhận biết phiên bản cũ còn hoạt động và chính sách ngừng hỗ trợ.
- [ ] Đã xác định chỉ số giám sát, ngưỡng dừng, cách khôi phục và người phụ trách.
- [ ] Đã ghi quyết định, đánh đổi và điều kiện phải xem xét lại.

**Ghi nhớ:** Khả năng bảo trì không chỉ là mã nguồn dễ đọc. Đó là khả năng **thay đổi phần mềm mà vẫn giữ được các cam kết cần thiết với người dùng và thành phần khác**. Tương thích ngược giúp hệ thống sống qua nhiều phiên bản; quản lý nợ kỹ thuật giúp chi phí thay đổi không âm thầm tăng; cải tiến từng bước giúp nhóm học từ bằng chứng và giảm rủi ro qua mỗi lần phát hành.
