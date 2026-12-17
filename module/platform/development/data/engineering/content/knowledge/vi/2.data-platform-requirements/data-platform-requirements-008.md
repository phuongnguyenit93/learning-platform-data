# Ghi nhận giả định, phụ thuộc và ràng buộc của nguồn dữ liệu

Một pipeline có thể đúng với dữ liệu thử nhưng thất bại trong vận hành vì nhóm đã dựa vào những điều chưa được xác nhận: tưởng rằng API có đủ lịch sử, tưởng rằng mọi cập nhật đều đổi `updated_at`, hoặc tưởng rằng hạn mức truy cập dành riêng cho pipeline. Khi những điều này chỉ nằm trong trao đổi miệng hoặc trong suy nghĩ người triển khai, rủi ro sẽ xuất hiện muộn và khó truy nguyên.

Trong Data Engineering, khảo sát nguồn không chỉ là liệt kê cột và khối lượng. Data Engineer cần ghi rõ điều đã biết, điều đang giả định, hệ thống hoặc nhóm nào phải phối hợp và giới hạn nào thiết kế phải tôn trọng. Các thông tin này ảnh hưởng trực tiếp tới kho dữ liệu, lakehouse, cơ chế nạp theo lô hoặc thời gian thực, biến đổi với dbt hay Spark, điều phối, kiểm tra chất lượng, lineage và vận hành DataOps.

## 1. Kết quả cần đạt sau bài học

Sau bài học, bạn có thể:

- Phân biệt bằng chứng đã quan sát, giả định, phụ thuộc, ràng buộc và rủi ro.
- Viết một giả định theo cách có thể xác minh hoặc bác bỏ.
- Ghi nhận phụ thuộc với giao diện, chủ sở hữu, mức phục vụ và phương án khi không sẵn sàng.
- Chuyển ràng buộc của nguồn thành hệ quả thiết kế cụ thể.
- Quản lý việc xác minh và thay đổi trong suốt vòng đời pipeline.
- Nhận biết khi nào thiếu thông tin là điều kiện phải dừng một quyết định, thay vì tự điền một giá trị thuận tiện.

## 2. Phân biệt các loại thông tin

| Loại | Ý nghĩa | Ví dụ |
|---|---|---|
| Dữ kiện có bằng chứng | Điều đã quan sát hoặc được xác nhận trong phạm vi cụ thể | Trong kỳ đo 7 ngày, API trả tối đa 500 dòng/trang theo cấu hình hiện tại |
| Giả định | Mệnh đề được dùng để thiết kế nhưng chưa đủ bằng chứng | Mọi cập nhật đơn hàng đều làm thay đổi `updated_at` |
| Phụ thuộc | Năng lực, giao diện, dữ liệu hoặc sự phối hợp cần có từ thành phần khác | Pipeline cần nhóm nguồn cấp tài khoản đọc và duy trì API xuất dữ liệu |
| Ràng buộc | Giới hạn mà phương án phải đáp ứng trong phạm vi hiện tại | Không truy vấn trực tiếp cơ sở dữ liệu chính trong giờ cao điểm |
| Rủi ro | Khả năng xảy ra sự kiện ảnh hưởng mục tiêu | Nếu mất kết nối lâu hơn thời hạn nhật ký, không thể đọc lại đủ thay đổi |
| Vấn đề đang tồn tại | Điều đã xảy ra và cần xử lý | API hiện không trả tín hiệu xóa dù yêu cầu đích cần phản ánh xóa |
| Yêu cầu | Kết quả cần đạt từ góc nhìn sử dụng hoặc quản lý | Bảng đơn hàng phải phản ánh cập nhật trong vòng 5 phút |
| Quyết định | Phương án đã được chọn cùng lý do | Dùng luồng thay đổi thay cho truy vấn toàn bảng theo lịch |

Các loại có quan hệ với nhau nhưng không nên bị gộp thành một danh sách “ghi chú”. Ví dụ:

- “API giữ lịch sử tối thiểu 72 giờ” là ràng buộc hoặc cam kết giao diện nếu có căn cứ đủ rõ.
- “API chắc chắn giữ đủ 72 giờ ngay cả khi dữ liệu tăng đột biến” vẫn là giả định nếu chưa được xác nhận.
- “Pipeline phụ thuộc API lịch sử” mô tả quan hệ cần thiết.
- “Gián đoạn quá lâu có thể vượt thời hạn đọc lại” là rủi ro phát sinh từ quan hệ đó.

Một quan sát trong tuần trước không tự trở thành bảo đảm cho mọi thời điểm tương lai. Cần giữ kỳ quan sát và mức chắc chắn trong hồ sơ.

## 3. Vì sao cần ghi nhận trước khi chốt thiết kế?

### 3.1. Giả định thường bị biến thành mã mà không được nhìn thấy

Đoạn truy vấn sau ẩn nhiều giả định:

```sql
SELECT *
FROM orders
WHERE updated_at > :last_watermark;
```

Nó có thể đang dựa vào các điều kiện chưa được nói ra:

- Mọi thay đổi cần thu thập đều cập nhật trường `updated_at`.
- Trường thời gian đủ chính xác và có cách xử lý khi nhiều dòng bằng nhau.
- Thứ tự của trường thời gian phù hợp với cơ chế đọc tiến độ.
- Có thể nhìn thấy mọi thay đổi đã thuộc phạm vi truy vấn.
- Các dòng bị xóa vẫn có một tín hiệu để lấy.
- Việc phân trang hoặc đọc nhiều phần không bỏ sót khi nguồn đồng thời thay đổi.

Không phải điều kiện nào cũng đúng với mọi cơ sở dữ liệu hay API. Nếu một dòng được commit muộn với timestamp nhỏ hơn mốc đã chốt, cách đọc trên có thể bỏ sót. Nếu một dòng bị xóa hẳn và không có nhật ký, truy vấn không thấy thao tác xóa.

Cần khảo sát semantics của nguồn rồi chọn cơ chế tiến độ phù hợp. Vùng đọc chồng có chống trùng, khóa thứ tự bổ sung, snapshot nhất quán hoặc CDC có thể là phương án trong những điều kiện cụ thể; không có một bản sửa SQL đơn giản bảo đảm đúng cho mọi nguồn.

### 3.2. Thiếu thông tin có thể làm kiến trúc không khả thi

Nếu yêu cầu là tái hiện mọi thay đổi lịch sử nhưng nguồn chỉ trả trạng thái hiện tại, không thể tự suy ra các phiên bản đã mất. Spark xử lý nhanh hơn hay dbt có thêm mô hình cũng không tạo lại thông tin chưa từng được lưu.

Nhóm phải làm rõ nhu cầu, xin một giao diện khác, bắt đầu lưu lịch sử từ một mốc được thống nhất hoặc điều chỉnh phạm vi. Khoảng trống bắt buộc cần được ghi thành vấn đề với chủ sở hữu, thay vì được che bằng một giả định không kiểm chứng.

## 4. Ghi nhận giả định để có thể quản lý

### 4.1. Viết thành mệnh đề cụ thể

“Dữ liệu nguồn tốt” không phải giả định có thể kiểm chứng. Những phát biểu rõ hơn là:

- Mỗi sự kiện có `event_id` duy nhất trong phạm vi nguồn và không bị tái sử dụng trong thời hạn lưu giữ.
- Mọi thay đổi trạng thái đơn hàng đều xuất hiện trong luồng thay đổi.
- API phân trang bằng cursor ổn định cho một phạm vi chốt đã chỉ định.
- Tốc độ đỉnh không vượt mức dự báo trong kịch bản kế hoạch đã thống nhất.

Mỗi giả định nên đề cập một điều chính. Nếu gộp “khóa duy nhất, timestamp đúng và dữ liệu đầy đủ” thành một dòng, việc xác minh một phần dễ bị hiểu nhầm là đã xác minh tất cả.

### 4.2. Những trường cần có

| Trường | Mục đích |
|---|---|
| Mã định danh | Liên kết giả định với thiết kế, kiểm tra và quyết định |
| Mệnh đề | Nêu rõ điều đang được tin là đúng |
| Phạm vi | Nguồn, phiên bản, miền dữ liệu và khoảng thời gian áp dụng |
| Lý do sử dụng | Quyết định nào đang cần dựa vào giả định |
| Bằng chứng hiện có | Tài liệu, xác nhận hoặc số đo cùng giới hạn |
| Cách xác minh | Thử nghiệm hoặc xác nhận nào có thể kết luận |
| Người chịu trách nhiệm | Người điều phối việc làm rõ, không chỉ người ghi tài liệu |
| Hạn xác minh | Mốc phải có kết quả trước một quyết định liên quan |
| Ảnh hưởng nếu sai | Mất dữ liệu, trùng, sai số liệu, tăng chi phí hay chậm phục vụ |
| Phương án khi sai | Đổi thiết kế, giảm phạm vi, chặn công bố hoặc cơ chế khác |
| Trạng thái | Chưa xác minh, đã xác minh trong phạm vi, bị bác bỏ hoặc được thay thế |
| Điều kiện xem xét lại | Nguồn đổi phiên bản, tăng tải hoặc phát hiện bằng chứng mới |

Mã giả định có thể được dùng trong bản ghi quyết định hoặc mô tả kiểm tra. Không cần đưa những mã nội bộ này vào giao diện sản phẩm dành cho người dùng cuối nếu chúng không giúp người dùng quyết định.

### 4.3. Xác minh không chỉ là tìm ví dụ phù hợp

Nếu thử 100 dòng và tất cả có `updated_at`, nhóm mới chứng minh được 100 dòng đó có trường thời gian. Chưa chứng minh mọi đường cập nhật đều sửa trường này.

Một cách xác minh tốt hơn kết hợp:

1. Chủ sở hữu nguồn xác nhận nghĩa và các đường ghi dữ liệu.
2. Kiểm tra những thao tác liên quan: thêm, sửa từ ứng dụng, sửa từ công cụ vận hành, xử lý hàng loạt và xóa.
3. Đối chiếu với giao diện hoặc tài liệu phiên bản hiện hành mà nhóm được phép sử dụng.
4. Theo dõi vi phạm trong vận hành nếu còn khả năng sai lệch.

Không phải lúc nào cũng đạt được bằng chứng tuyệt đối. Khi đó cần ghi mức chắc chắn, phần chưa biết và giới hạn được chấp nhận. Một giả định có hậu quả nghiêm trọng có thể cần được xác minh trước khi chốt thiết kế, dù chưa có sự cố nào xuất hiện.

## 5. Ghi nhận phụ thuộc dưới dạng có thể hành động

### 5.1. Phụ thuộc có nhiều dạng

| Dạng phụ thuộc | Ví dụ | Điều cần làm rõ |
|---|---|---|
| Dữ liệu | Bảng ánh xạ mã sản phẩm | Ai cập nhật, mốc hiệu lực và cách xử lý thiếu mã |
| Giao diện | API hoặc luồng CDC | Schema, phiên bản, hạn mức và quyền đọc lại |
| Hạ tầng | Mạng, kho bí mật, dịch vụ định danh | Khả năng truy cập, vòng đời thông tin xác thực và phục hồi |
| Quy trình | Nguồn xác nhận tệp đã hoàn tất | Dấu hiệu hoàn tất, giờ giao và xử lý bản sửa |
| Con người hoặc nhóm | Nhóm nguồn duyệt thay đổi schema | Người thay thế, thời gian phản hồi và kênh xử lý sự cố |
| Lịch sử | Nhật ký thay đổi cần cho nạp bù | Thời hạn giữ, mốc đọc cũ nhất và cách khôi phục khi vượt hạn |

Một phụ thuộc không có chủ sở hữu hoặc giao diện rõ ràng thường trở thành công việc thủ công. Ví dụ, “nhờ một người gửi tệp mỗi ngày” cần có cách xử lý khi người đó vắng mặt, thay vì coi việc gửi luôn xảy ra.

### 5.2. Mô tả cả điều kiện sẵn sàng và cách thất bại

Với mỗi phụ thuộc quan trọng, nên nêu:

- Cần nhận gì và qua giao diện nào?
- Khi nào được coi là sẵn sàng?
- Mức phục vụ hoặc thời gian phản hồi đã thống nhất là gì?
- Làm sao phát hiện nó không sẵn sàng hoặc dữ liệu không hợp lệ?
- Ảnh hưởng lan tới đầu ra nào?
- Khi đó chờ, thử lại, dùng bản cũ, chuyển cơ chế hay dừng công bố?
- Ai chịu trách nhiệm xử lý và ai cần được thông báo?

Không nên mặc định dùng bản cũ là phương án an toàn. Nó có thể phù hợp với bảng tham chiếu ít thay đổi nhưng không đáp ứng một sản phẩm cần dữ liệu mới trong vài phút. Nếu dùng bản cũ, phải ghi rõ thời hạn chấp nhận và cách thể hiện trạng thái.

### 5.3. Sơ đồ phụ thuộc bổ sung cho danh sách

```mermaid
flowchart LR
    A[API đơn hàng] --> D[Thu thập]
    B[Dịch vụ định danh] --> D
    C[Nhật ký để đọc lại] --> D
    D --> E[Chuẩn hóa]
    F[Bảng ánh xạ kênh bán] --> E
    E --> G[Kiểm tra và công bố]
    G --> H[Bảng phục vụ]
```

Sơ đồ chỉ ra đường ảnh hưởng: API hoạt động nhưng dịch vụ định danh lỗi vẫn có thể khiến luồng nạp dừng. Bảng ánh xạ thiếu có thể khiến biến đổi chạy nhưng không đủ điều kiện công bố.

Lineage giúp mô tả quan hệ dữ liệu được tạo từ đâu. Hồ sơ phụ thuộc cần bao gồm cả các dịch vụ hoặc quy trình không xuất hiện như một bảng trong lineage.

## 6. Ghi nhận ràng buộc cùng hệ quả thiết kế

### 6.1. Những nhóm ràng buộc thường gặp

| Nhóm | Ví dụ ràng buộc nguồn | Hệ quả cần đánh giá |
|---|---|---|
| Truy cập | Chỉ được dùng API, không đọc trực tiếp cơ sở dữ liệu | Cách phân trang, hạn mức, độ đầy đủ và lịch sử |
| Tải nguồn | Chỉ được chạy xuất lớn trong khung giờ quy định | Cửa sổ nạp, thời gian bắt kịp và lịch điều phối |
| Hạn mức | Tài khoản có giới hạn yêu cầu chung | Phân bổ cho pipeline, giới hạn đồng thời và thử lại |
| Lịch sử | Nhật ký chỉ giữ trong một khoảng hữu hạn | Cảnh báo tiến độ và phương án khi vượt khả năng đọc lại |
| Cấu trúc | Một số trường chỉ có trong phiên bản mới | Mốc bắt đầu, xử lý lịch sử thiếu và hợp nhất schema |
| Nhận dạng | Khóa chỉ duy nhất theo từng chi nhánh | Khóa ghép ở nền tảng và quy tắc join |
| Thời gian | Timestamp không có múi giờ hoặc có độ chính xác hạn chế | Quy tắc chuẩn hóa và xác định thứ tự |
| Bảo vệ dữ liệu | Một số trường không được sao chép sang môi trường phân tích | Giảm trường, xử lý trước nạp và quyền truy cập |
| Cung cấp | Tệp ngày chỉ được giao sau giờ chốt nguồn | Giới hạn độ mới mà đầu cuối có thể đạt |

Một ràng buộc có thể thay đổi sau thỏa thuận, nhưng nhóm không được tự giả định nó đã được thay đổi. Cần ghi người có thể xác nhận và bằng chứng của phiên bản đang áp dụng.

### 6.2. Ràng buộc của nguồn có thể xung đột với yêu cầu đích

Nguồn chỉ xuất mỗi ngày nhưng người dùng muốn dữ liệu trong 2 phút là xung đột cần đưa ra quyết định. Xử lý tệp rất nhanh sau khi nhận không đáp ứng độ mới 2 phút tính từ lúc nghiệp vụ xảy ra.

Những hướng xử lý có thể là có giao diện phát sinh nhanh hơn, thay đổi nhu cầu, xây sản phẩm riêng với nguồn khác hoặc chấp nhận phạm vi tạm thời được công bố rõ. Không nên chỉ đổi cách đo để làm mục tiêu có vẻ đạt.

### 6.3. Hạn mức dùng chung cần được phân bổ

Giả sử một API có hạn mức 300 yêu cầu/phút cho toàn bộ tài khoản. Pipeline không thể mặc định dùng cả 300 nếu tài khoản còn phục vụ ứng dụng và các luồng khác.

Nếu được phân bổ 60 yêu cầu/phút và một lần nạp cần 600 yêu cầu, lượng công việc tương đương 10 phút hạn mức. Đây chưa phải thời gian hoàn tất được bảo đảm: còn có độ trễ mỗi yêu cầu, cách áp hạn mức, giới hạn đồng thời, lỗi, thử lại và sự thay đổi trong phân trang.

Cần biết hạn mức tính theo cửa sổ cố định, cửa sổ trượt hay cơ chế khác; ở cấp tài khoản, token, IP hay tài nguyên. Các thông tin này ảnh hưởng cách điều tiết tốc độ. Phương án phải tôn trọng phân bổ đã thống nhất thay vì tăng đồng thời cho đến khi nguồn từ chối.

## 7. Quản lý các thông tin này trong vòng đời pipeline

### 7.1. Khi khảo sát và thiết kế

Tạo danh sách ban đầu, phân loại và liên kết với quyết định. Ưu tiên xác minh những điều vừa thiếu bằng chứng, vừa có hậu quả lớn nếu sai.

Không cần gán một điểm số rủi ro giả chính xác khi chưa có dữ kiện. Có thể dùng mức định tính cùng lập luận: “Nếu sai sẽ mất lịch sử không thể phục hồi; cần xác minh trước thiết kế nạp ban đầu”.

### 7.2. Khi triển khai và nghiệm thu

Chuyển những điều đã xác nhận thành cơ chế thực thi khi phù hợp:

- Khóa và mức chi tiết thành kiểm tra tính duy nhất.
- Hạn mức thành điều tiết tốc độ có giới hạn thử lại.
- Thời hạn log thành theo dõi tiến độ đọc và cảnh báo.
- Quy tắc schema thành kiểm tra tương thích.
- Giờ giao tệp và dấu hoàn tất thành điều kiện điều phối.
- Quy tắc thiếu bảng tham chiếu thành kiểm tra hoặc chặn công bố.

Một kiểm tra chỉ chứng minh điều nó thực sự đo. Kiểm tra khóa không rỗng không chứng minh khóa duy nhất; kiểm tra tổng dòng không chứng minh đúng phiên bản. Nghiệm thu cần đối chiếu lại giả định quan trọng và bằng chứng đã có.

### 7.3. Khi vận hành

Metric và cảnh báo giúp nhận ra khi nguồn thực tế khác hồ sơ. Những sự kiện cần xem xét lại gồm:

- Thay phiên bản ứng dụng hoặc API.
- Thay cách phát sự kiện, timestamp hoặc tín hiệu xóa.
- Khối lượng, phân bố khóa hoặc kích thước tăng khác dự báo.
- Thay chính sách lưu giữ hoặc quyền truy cập.
- Thay nhóm sở hữu hoặc quy trình giao dữ liệu.
- Sự cố cho thấy cơ chế phục hồi không hoạt động như đã tin.

Khi một giả định bị bác bỏ, cần xác định đầu ra nào đã chịu ảnh hưởng, thời điểm bắt đầu và có cần tính lại hay không. Chỉ sửa tài liệu cho tương lai có thể để lại dữ liệu lịch sử sai.

### 7.4. Khi thay đổi được đề xuất

Một luồng quản lý thay đổi có thể là:

```text
Phát hiện thay đổi
→ xác định điều khoản hoặc giả định liên quan
→ đánh giá ảnh hưởng dữ liệu và sản phẩm
→ thống nhất phương án, người chịu trách nhiệm và thời điểm
→ kiểm chứng và triển khai
→ cập nhật hồ sơ, kiểm tra và hướng dẫn vận hành
```

DataOps giúp giữ mã, cấu hình, kiểm tra và tài liệu cùng phiên bản. Bản ghi quyết định cho biết vì sao phương án được chọn. Hồ sơ giả định cho biết điều kiện nào khiến quyết định đó còn phù hợp.

## 8. Ví dụ xuyên suốt: nguồn đơn hàng có API và tệp đối soát

### 8.1. Bối cảnh

Một nhóm muốn cung cấp bảng đơn hàng cho phân tích. Nguồn có API trả trạng thái hiện tại và tệp đối soát hằng ngày. Nhóm được giao yêu cầu cập nhật trong 5 phút và cần phản ánh đơn bị hủy hoặc xóa theo semantics đã thống nhất.

Trong khảo sát ban đầu:

- API có trường `updated_at` và `order_id`.
- Tài liệu giao diện hiện tại nêu tối đa 500 dòng/trang.
- Hạn mức tài khoản là dùng chung; chưa có phần phân bổ cho pipeline.
- Chưa có bằng chứng rằng API trả tín hiệu khi một dòng bị xóa hẳn.
- Tệp đối soát ngày được giao sau 02:00, nhưng dấu hiệu “đã hoàn tất” chưa được thống nhất.
- Nhóm nguồn xác nhận `order_id` chỉ duy nhất trong từng chi nhánh.

### 8.2. Hồ sơ ghi nhận mẫu

| Mã | Loại | Nội dung | Hành động tiếp theo |
|---|---|---|---|
| A-01 | Giả định | Mọi cập nhật liên quan đều làm đổi `updated_at` | Chủ nguồn xác nhận các đường cập nhật và thử trường hợp biên |
| A-02 | Giả định | Cursor hoặc cách phân trang không bỏ sót khi dữ liệu thay đổi | Xác minh cơ chế snapshot hoặc thay đổi thiết kế đọc |
| D-01 | Phụ thuộc | API và cơ chế xác thực cần hoạt động để nạp tăng dần | Xác định chủ sở hữu, cảnh báo và quy trình phục hồi |
| D-02 | Phụ thuộc | Tệp đối soát được dùng để kiểm tra phạm vi ngày | Thống nhất dấu hoàn tất, bản sửa và phạm vi chốt |
| C-01 | Ràng buộc | `order_id` chỉ duy nhất theo chi nhánh | Dùng khóa nghiệp vụ ghép phù hợp, kiểm tra ở lớp phục vụ |
| C-02 | Ràng buộc | Hạn mức API dùng chung | Xin phân bổ và đánh giá năng lực trong cao điểm |
| U-01 | Chưa biết | Nguồn biểu diễn xóa hẳn thế nào | Làm rõ trước khi khẳng định đích phản ánh xóa |
| R-01 | Rủi ro | Giả định sai về tiến độ đọc có thể gây bỏ sót cập nhật | Đánh giá cơ chế đọc lại, chống trùng hoặc giao diện khác |

Bảng trên là bản tóm tắt để thảo luận. Hồ sơ đầy đủ vẫn cần người chịu trách nhiệm, hạn làm rõ, bằng chứng và ảnh hưởng tới quyết định. Một mục “chưa biết” có thể được chuyển thành giả định nếu nhóm quyết định tạm dựa vào nó, nhưng phải nói rõ mệnh đề và phạm vi chấp nhận.

### 8.3. Những điều không được suy diễn

Có trường `updated_at` không chứng minh nó đầy đủ cho nạp tăng dần. Có tệp đối soát ngày không chứng minh mọi thay đổi được phản ánh trong 5 phút. Có 500 dòng/trang không chứng minh mỗi trang luôn đầy hoặc phân trang ổn định.

Không thấy một đơn trong tệp mới cũng chưa đủ kết luận đơn đã bị xóa nếu chưa biết tệp là ảnh chụp đầy đủ hay tập tăng thêm. Cần thống nhất nghĩa của dữ liệu trước khi triển khai hợp nhất và xóa ở kho dữ liệu hoặc lakehouse.

### 8.4. Liên kết tới thiết kế và vận hành

Sau khi làm rõ, nhóm có thể xác định một cơ chế tiến độ phù hợp, khóa ghép và cách xử lý xóa. Các quy tắc này đi vào mô hình biến đổi; các kiểm tra có thể chạy trong dbt hoặc bước xử lý phù hợp. Nếu cần xử lý phân tán, Spark cũng phải dùng cùng ngữ nghĩa khóa và thứ tự phiên bản.

Bộ điều phối chỉ chạy bước đối soát sau khi có bằng chứng tệp hoàn tất. Giám sát theo dõi tiến độ API, tỷ lệ lỗi và tình trạng dữ liệu công bố. Lineage cùng metadata giúp xác định phiên bản nguồn và lần chạy đã tạo ra đầu ra.

Không có thành phần nào tự bù cho một thông tin nguồn chưa được xác minh. Thiết kế cần phản ánh kết quả khảo sát, không dùng công cụ như lý do để bỏ qua khảo sát.

## 9. Bài tập: rà soát một hồ sơ trước triển khai

### 9.1. Đề bài

Một pipeline dự kiến đọc sự kiện đơn hàng và cập nhật bảng phân tích. Các dữ kiện dưới đây thuộc cùng một tình huống giả định:

1. Chủ nguồn xác nhận `order_id` chỉ duy nhất trong từng `region_id`.
2. Kỹ sư dự kiến dùng riêng `order_id` làm khóa hợp nhất vì “hiện mẫu chưa thấy trùng”.
3. Giao diện giới hạn 200 yêu cầu/phút cho tài khoản dùng chung. Nhóm pipeline mới được phân bổ 50 yêu cầu/phút.
4. Một đợt đọc cần 1.000 yêu cầu thành công nếu mỗi trang có đủ dữ liệu như mẫu. Chưa đo tỷ lệ lỗi và thời gian phản hồi ở cao điểm.
5. Nguồn hiện cam kết giữ nhật ký ít nhất 72 giờ theo phạm vi thỏa thuận hiện tại. Phương án phục hồi dùng mô hình bảo thủ: 8 giờ tiến độ bị chậm có sẵn, 36 giờ gián đoạn và tối đa 20 giờ xử lý khôi phục. Nhóm muốn mốc tiến độ cũ vẫn còn đọc được đến khi hoàn tất phục hồi.
6. Một thành viên nói “schema sẽ không đổi trong năm tới”; chưa có xác nhận của chủ nguồn hay cơ chế quản lý thay đổi.
7. Chưa xác định hành vi khi một đơn bị xóa hẳn, nhưng yêu cầu của bảng đích có bao gồm xóa.

Hãy trả lời:

- Phân loại các thông tin; chỉ ra đâu là giả định, phụ thuộc, ràng buộc và vấn đề cần làm rõ.
- Khóa dự kiến có phù hợp không? Vì sao mẫu không trùng chưa đủ?
- Đợt đọc tương đương bao nhiêu phút hạn mức được phân bổ? Có thể dùng đó làm thời gian hoàn tất được bảo đảm không?
- Theo mô hình bảo thủ, tuổi mốc tiến độ cuối quá trình phục hồi là bao nhiêu và còn khoảng cách bao nhiêu tới 72 giờ?
- Những điều nào cần được xác minh hoặc xử lý trước khi khẳng định thiết kế đáp ứng yêu cầu?

### 9.2. Phần tự đối chiếu

**Phân loại:** Phạm vi duy nhất của khóa và phần hạn mức được phân bổ là các ràng buộc có xác nhận trong đề. Pipeline phụ thuộc giao diện sự kiện, quyền truy cập và khả năng đọc lại nhật ký. “Mẫu chưa trùng nên dùng riêng `order_id`” là suy luận không phù hợp với phạm vi khóa đã biết. “Schema không đổi trong năm” là giả định chưa có bằng chứng. Hành vi xóa là khoảng trống bắt buộc vì đã có yêu cầu phản ánh xóa; không được coi như không cần xử lý.

**Khóa:** Cần dùng khóa phù hợp với phạm vi duy nhất, trong đề là kết hợp `region_id` và `order_id`, cùng quy tắc phiên bản nếu có nhiều thay đổi. Mẫu không trùng không bác bỏ xác nhận rằng mã đơn có thể trùng giữa các vùng. Khóa sai có thể làm hai đơn ghi đè nhau.

**Hạn mức:**

```text
1.000 yêu cầu / 50 yêu cầu mỗi phút = 20 phút hạn mức
```

Đây là lượng công việc tương đương theo phân bổ danh nghĩa, chưa bảo đảm đợt đọc hoàn tất trong 20 phút. Phải xét cách áp hạn mức, dữ liệu mỗi trang, thời gian đáp ứng, đồng thời, lỗi và thử lại. Không được dùng 200 yêu cầu/phút để ước lượng khi pipeline chỉ được phân bổ 50.

**Phục hồi:** Theo đúng mô hình bảo thủ của đề:

```text
Tuổi mốc tại cuối phục hồi = 8 + 36 + 20 = 64 giờ
Khoảng cách tới thời hạn = 72 - 64 = 8 giờ
```

Tính toán cho thấy còn 8 giờ theo những giả định đã nêu. Nó chưa chứng minh an toàn cho mọi sự cố. Cần kiểm chứng thời gian phục hồi 20 giờ, cách giữ hoặc xác nhận tiến độ, khả năng nguồn cung cấp lại dữ liệu và việc cam kết 72 giờ còn áp dụng khi tải thay đổi. Trong triển khai đọc và xác nhận tiến độ dần, mô hình có thể khác; phải dùng semantics thực tế thay vì áp công thức một cách máy móc.

**Việc cần làm trước khi khẳng định đáp ứng:** Sửa khóa hợp nhất; xác minh khả năng đọc lại và phục hồi; làm rõ tín hiệu xóa; xác định cơ chế thay đổi schema; đo giao diện với hạn mức được phân bổ và bộ tải đại diện. Nếu không có thông tin bắt buộc về xóa, cần ghi rõ thiết kế chưa đáp ứng phần yêu cầu đó, cùng người làm rõ và hạn xử lý.

## 10. Mẫu kiểm tra trước khi bàn giao yêu cầu

Một hồ sơ sẵn sàng cho bước thiết kế tiếp theo nên trả lời được:

- Mỗi con số hoặc nhận định quan trọng có nguồn bằng chứng và phạm vi không?
- Những giả định ảnh hưởng lớn có người chịu trách nhiệm và hạn xác minh không?
- Các phụ thuộc đã có giao diện, chủ sở hữu và hành vi khi không sẵn sàng chưa?
- Ràng buộc có được chuyển thành giới hạn hoặc điều kiện thiết kế cụ thể không?
- Những xung đột với nhu cầu đầu ra đã được nêu và có người quyết định chưa?
- Các điểm chưa biết bắt buộc có đang bị che thành một giá trị mặc định không?
- Khi nguồn thay đổi, nhóm có biết tài liệu, mã và kiểm tra nào phải được cập nhật không?
- Quyết định nào cần được xem xét lại nếu một giả định bị bác bỏ?

Mục đích của hồ sơ là giúp quyết định có cơ sở và phối hợp rõ ràng. Tài liệu cần đủ để người khác hiểu điều kiện thiết kế, nhưng không nên trở thành kho ghi chú không có chủ sở hữu hoặc không bao giờ được cập nhật.

## 11. Câu hỏi tự kiểm tra

- Vì sao một quan sát đúng trong 7 ngày chưa đủ để cam kết nó luôn đúng?
- Điểm khác nhau giữa “nguồn không hỗ trợ xóa” và “chưa biết nguồn biểu diễn xóa thế nào” là gì?
- Khi một giả định bị bác bỏ, vì sao phải xem xét cả dữ liệu đã công bố?
- Phụ thuộc vào dịch vụ định danh khác phụ thuộc vào bảng tham chiếu như thế nào khi thiết kế phục hồi?
- Khi nào một khoảng trống thông tin phải được làm rõ trước khi chọn kiến trúc?
- Các metric, kiểm tra và lineage hỗ trợ duy trì hồ sơ nguồn theo thời gian như thế nào?

Ghi nhận giả định, phụ thuộc và ràng buộc giúp nhìn thấy những điều thiết kế đang dựa vào. Khi mỗi mục có phạm vi, bằng chứng, chủ sở hữu và hệ quả rõ ràng, Data Engineer có thể xử lý bất định trước khi nó trở thành lỗi dữ liệu, đồng thời biết chính xác cần đánh giá lại điều gì khi nguồn thay đổi.