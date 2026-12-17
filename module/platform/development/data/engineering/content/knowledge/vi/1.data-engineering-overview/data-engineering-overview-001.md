# Vai trò của Data Engineer trong vòng đời và chuỗi giá trị dữ liệu

Một báo cáo doanh thu chỉ hữu ích khi người sử dụng hiểu con số đo điều gì, dữ liệu được cập nhật đến đâu và có thể tin vào kết quả. Một mô hình dự báo chỉ vận hành ổn định khi đặc trưng đầu vào được cung cấp đúng cách trong cả quá trình huấn luyện lẫn sử dụng. Data Engineer xây dựng và vận hành phần nền tảng giúp những điều đó trở thành khả thi.

Trong phạm vi **Data Engineering — kỹ thuật dữ liệu**, công việc này bao gồm thiết kế kho dữ liệu và kiến trúc lakehouse; xây dựng luồng thu thập, lưu trữ, biến đổi dữ liệu theo lô hoặc thời gian thực; điều phối tác vụ; kiểm tra chất lượng; theo dõi nguồn gốc và vận hành hệ thống. dbt, Spark và các thực hành DataOps là những phương tiện thực hiện công việc. Giá trị cuối cùng nằm ở việc tạo ra dữ liệu phù hợp với nhu cầu sử dụng và duy trì khả năng phục vụ đó theo thời gian.

## 1. Kết quả cần đạt sau bài học

Sau khi học, bạn có thể:

- Giải thích vị trí của Data Engineer trong vòng đời dữ liệu và trong quá trình biến dữ liệu thành giá trị.
- Phân biệt trách nhiệm kỹ thuật dữ liệu với trách nhiệm của người sở hữu nghiệp vụ, Data Analyst, Data Scientist và nhóm nền tảng.
- Mô tả một luồng dữ liệu từ hệ thống nguồn đến sản phẩm phân tích, bao gồm các điều kiện để vận hành đáng tin cậy.
- Chọn hướng xử lý phù hợp khi nguồn thay đổi, dữ liệu đến trễ, tác vụ thất bại hoặc chỉ số bị hiểu khác nhau.
- Đánh giá công việc kỹ thuật dữ liệu bằng kết quả phục vụ người dùng, cùng các giới hạn về chất lượng, chi phí và thời gian.

## 2. Hai góc nhìn: vòng đời dữ liệu và chuỗi giá trị dữ liệu

### 2.1. Vòng đời mô tả dữ liệu được quản lý như thế nào

Một bản ghi thường đi qua nhiều hoạt động: được tạo tại nguồn, được thu thập, được lưu trữ, được biến đổi, được cung cấp cho người dùng hoặc ứng dụng, rồi được lưu trữ dài hạn hay xóa theo chính sách. Trong thực tế, đây không phải dây chuyền chỉ chạy một lần. Dữ liệu có thể được sửa, đọc lại, tái tính toán và chuyển qua nhiều sản phẩm.

```mermaid
flowchart LR
    A[Phát sinh tại nguồn] --> B[Thu thập]
    B --> C[Lưu trữ]
    C --> D[Biến đổi và kiểm tra]
    D --> E[Cung cấp dữ liệu]
    E --> F[Phân tích, mô hình, ứng dụng]
    F --> G[Quyết định và hành động]
    G -. phản hồi yêu cầu .-> B
    E --> H[Lưu giữ hoặc xóa theo chính sách]
```

Quyền truy cập, chất lượng, metadata, nguồn gốc dữ liệu và giám sát phải được xem xét trong toàn bộ quá trình. Không nên đợi đến lúc xuất báo cáo mới kiểm tra các yếu tố này.

### 2.2. Chuỗi giá trị giải thích vì sao dữ liệu đáng được xử lý

Cùng một dữ liệu nguồn có thể không tạo ra giá trị nếu người dùng không tìm được, không hiểu hoặc không tin vào nó. Một chuỗi giá trị điển hình là:

**Dữ liệu phát sinh → dữ liệu sử dụng được → thông tin có ý nghĩa → quyết định → hành động → kết quả được đo lường.**

Ví dụ, sự kiện đơn hàng được ghi trong hệ thống giao dịch chưa tự trả lời được câu hỏi “kênh bán hàng nào đang tạo ra tăng trưởng?”. Cần xác định trạng thái đơn hàng, thời điểm ghi nhận, cách xử lý hủy hoặc hoàn tiền, liên kết với kênh bán hàng và thống nhất định nghĩa chỉ số. Sau đó, người phụ trách kinh doanh mới có cơ sở để thay đổi chiến dịch hoặc phân bổ ngân sách.

Data Engineer chủ yếu chịu trách nhiệm tạo ra dữ liệu sử dụng được và duy trì đường đi đáng tin cậy từ nguồn đến nơi tiêu thụ. Họ cũng cần hiểu quyết định cuối cùng để thiết kế đúng dữ liệu. Việc lựa chọn hành động kinh doanh và chịu trách nhiệm về kết quả thường thuộc người sở hữu nghiệp vụ; đó không phải trách nhiệm riêng của Data Engineer.

### 2.3. Một pipeline chạy thành công chưa chứng minh đã tạo giá trị

Hãy phân biệt ba mức kết quả:

| Mức | Câu hỏi cần trả lời | Ví dụ bằng chứng |
|---|---|---|
| Hoạt động kỹ thuật | Tác vụ có thực thi và tạo đầu ra không? | Job hoàn tất, bảng đích được cập nhật |
| Khả năng phục vụ dữ liệu | Đầu ra có đúng, đủ, kịp thời và hiểu được không? | Đạt kiểm tra chất lượng, có thời điểm chốt dữ liệu và định nghĩa trường |
| Kết quả sử dụng | Người dùng có dùng dữ liệu để cải thiện công việc không? | Báo cáo được dùng trong cuộc họp điều hành, giảm thời gian đối soát |

Data Engineer cần theo dõi cả ba mức nhưng không nên quy toàn bộ kết quả kinh doanh cho một pipeline. Nhiều yếu tố khác như chất lượng quyết định, cách triển khai hành động và điều kiện thị trường cũng tác động đến kết quả.

## 3. Trách nhiệm của Data Engineer trong từng giai đoạn

| Giai đoạn | Công việc điển hình | Đầu ra cần có | Rủi ro cần nhận diện |
|---|---|---|---|
| Hiểu nhu cầu | Làm rõ người dùng, quyết định, độ trễ, lịch sử và mức chính xác cần thiết | Yêu cầu dữ liệu, định nghĩa chỉ số, mức dịch vụ dự kiến | Xây dữ liệu không có người dùng hoặc dùng sai nghĩa |
| Khảo sát nguồn | Hiểu schema, khóa, sự kiện nghiệp vụ, cập nhật và xóa | Mô tả nguồn, hợp đồng dữ liệu, chủ sở hữu liên hệ | Hiểu nhầm trường thời gian, bỏ sót thay đổi trạng thái |
| Thu thập | Thiết kế nạp theo lô, CDC hoặc nhận sự kiện | Luồng nạp có cơ chế tiếp tục, đo lường và xử lý lỗi | Mất bản ghi, trùng dữ liệu, gây quá tải nguồn |
| Lưu trữ | Chọn cách tổ chức dữ liệu, phân vùng và thời hạn lưu giữ | Dữ liệu có cấu trúc truy cập và bảo vệ phù hợp | Chi phí tăng, truy vấn chậm, quyền truy cập quá rộng |
| Biến đổi | Chuẩn hóa, liên kết, xử lý lịch sử và tạo mô hình phân tích | Bảng hoặc tập dữ liệu có mức chi tiết rõ ràng | Nhân bản số liệu khi join, ghi đè sai lịch sử |
| Cung cấp | Tối ưu phục vụ BI, phân tích, mô hình hoặc ứng dụng | Giao diện dữ liệu ổn định, tài liệu và quyền truy cập | Người dùng phụ thuộc bảng tạm hoặc hiểu sai cột |
| Vận hành | Điều phối, theo dõi, cảnh báo, khắc phục và nạp bù | Dịch vụ dữ liệu có thể quan sát và phục hồi | Pipeline xanh nhưng dữ liệu cũ, sửa lỗi không tái lập |
| Kết thúc vòng đời | Thực thi lưu giữ, lưu trữ dài hạn, xóa và ngừng sản phẩm | Dữ liệu được xử lý theo chính sách đã thống nhất | Dữ liệu dư thừa, bản sao bị bỏ quên, làm hỏng phụ thuộc |

Một người không nhất thiết làm tất cả các phần. Trong một tổ chức lớn, trách nhiệm có thể chia giữa nhóm nền tảng dữ liệu, nhóm dữ liệu theo miền nghiệp vụ và nhóm phân tích. Điều cần thiết là mỗi tập dữ liệu và mỗi vấn đề vận hành đều có người chịu trách nhiệm rõ ràng.

## 4. Bắt đầu từ nhu cầu sử dụng, sau đó mới chọn công nghệ

Giả sử phòng kinh doanh yêu cầu: “Cần dữ liệu đơn hàng gần thời gian thực”. Đây mới là điểm bắt đầu của trao đổi. Data Engineer cần chuyển yêu cầu thành các câu hỏi có thể thiết kế và kiểm chứng:

1. Ai sử dụng dữ liệu và để ra quyết định nào?
2. Một bản ghi đại diện cho đơn hàng, dòng hàng hay một lần đổi trạng thái?
3. Cần dữ liệu sau vài giây, vài phút hay trước một thời điểm cố định mỗi sáng?
4. Nếu dữ liệu đến trễ hoặc thiếu tạm thời, người dùng có thể tiếp tục làm việc không?
5. Cần giữ lịch sử bao lâu và có cần tái hiện kết quả tại một thời điểm trong quá khứ không?
6. Ai thống nhất nghĩa của các trạng thái, chỉ số và quy tắc loại trừ?
7. Những trường nào bị giới hạn quyền truy cập?
8. Khối lượng và tốc độ tăng trưởng dự kiến là bao nhiêu?

Nếu báo cáo chỉ được xem lúc 08:00 mỗi sáng, một luồng nạp theo lô hoàn thành trước giờ đó có thể đáp ứng tốt. Nếu hệ thống cần phát hiện gian lận ngay khi giao dịch xảy ra, thiết kế nhận sự kiện và xử lý liên tục có thể cần thiết. Độ trễ thấp phải đi cùng một nhu cầu sử dụng cụ thể vì nó thường làm tăng yêu cầu về vận hành, xử lý trạng thái và giám sát.

Các lựa chọn công nghệ chỉ có ý nghĩa sau khi xác định những ràng buộc này. Spark không tự giải quyết định nghĩa sai của chỉ số; một kho dữ liệu mạnh không tự bảo đảm nguồn đã gửi đủ dữ liệu; dbt không thay thế thỏa thuận về nghĩa của bảng.

## 5. Phân định trách nhiệm và cách phối hợp

### 5.1. Data Engineer và những vai trò liên quan

| Vai trò | Trọng tâm thường gặp | Điểm phối hợp với Data Engineer |
|---|---|---|
| Chủ sở hữu nghiệp vụ hoặc miền dữ liệu | Ý nghĩa dữ liệu, quy tắc nghiệp vụ, ưu tiên và quyền sử dụng | Phê duyệt định nghĩa chỉ số, xác nhận trường hợp ngoại lệ |
| Software Engineer tại hệ thống nguồn | Hành vi ứng dụng, giao dịch và cấu trúc dữ liệu vận hành | Công bố thay đổi schema, cung cấp khóa và tín hiệu thay đổi đáng tin cậy |
| Data Analyst | Khám phá, phân tích và trình bày thông tin | Làm rõ mức chi tiết, nhu cầu truy vấn và kiểm chứng chỉ số |
| Analytics Engineer | Mô hình hóa dữ liệu phân tích, kiểm thử và tài liệu trong lớp biến đổi | Phối hợp thiết kế mô hình, lịch chạy và giao diện giữa các lớp |
| Data Scientist hoặc ML Engineer | Thực nghiệm, mô hình, đặc trưng và triển khai suy luận | Thống nhất dữ liệu lịch sử, thời điểm sẵn có và đường cung cấp đặc trưng |
| Platform Engineer hoặc SRE | Hạ tầng dùng chung, triển khai, độ tin cậy và khả năng quan sát | Cùng xác định nguồn lực, cảnh báo, phục hồi và quy trình xử lý sự cố |
| Nhóm bảo mật hoặc quản trị dữ liệu | Chính sách truy cập, phân loại, lưu giữ và kiểm soát | Chuyển chính sách thành quyền, nhật ký và cơ chế thực thi |

Ranh giới chức danh thay đổi giữa các tổ chức. Ở một nhóm nhỏ, Data Engineer có thể kiêm mô hình phân tích và vận hành hạ tầng. Ở một nhóm lớn, những nhiệm vụ đó có thể do các đội riêng đảm nhiệm. Cần thống nhất ai quyết định, ai triển khai và ai được báo khi có lỗi thay vì suy từ chức danh.

### 5.2. Hợp đồng dữ liệu tạo điểm phối hợp rõ ràng

Hợp đồng dữ liệu là thỏa thuận về giao diện và kỳ vọng của một nguồn hoặc một sản phẩm dữ liệu. Nội dung có thể bao gồm:

- Schema, kiểu dữ liệu và trường bắt buộc.
- Khóa định danh, mức chi tiết và nghĩa của bản ghi.
- Nghĩa của timestamp, múi giờ và cách biểu diễn cập nhật hoặc xóa.
- Quy tắc chất lượng, tần suất cung cấp và độ trễ dự kiến.
- Chính sách thay đổi, người sở hữu và cách liên hệ khi có sự cố.

Ví dụ, hệ thống đơn hàng đổi cột `amount` từ đơn vị đồng sang nghìn đồng mà vẫn giữ kiểu số. Pipeline có thể tiếp tục chạy thành công nhưng báo cáo sai 1.000 lần. Kiểm tra schema đơn thuần không phát hiện được thay đổi ngữ nghĩa đó. Hợp đồng cần mô tả đơn vị và quy trình thông báo thay đổi; kiểm tra dữ liệu cần bổ sung tín hiệu bất thường phù hợp.

## 6. Ví dụ xuyên suốt: dữ liệu đơn hàng cho báo cáo buổi sáng

### 6.1. Yêu cầu phục vụ

Một doanh nghiệp bán lẻ cần báo cáo ngày trước đó sẵn sàng trước 08:00 theo múi giờ `Asia/Ho_Chi_Minh`. Người dùng muốn biết số đơn không bị hủy và tổng giá trị đặt hàng của các đơn đó, phân theo ngày đặt và kênh bán.

Để tránh nhầm với doanh thu kế toán, tên chỉ số ở đây là **giá trị đặt hàng của đơn không bị hủy tại thời điểm chốt**. Chỉ số chưa xử lý hoàn tiền, thời điểm giao hàng hoặc các quy tắc ghi nhận kế toán.

Các quy tắc được thống nhất:

- `order_id` định danh duy nhất một đơn hàng.
- `created_at` là thời điểm đơn được tạo; `updated_at` là thời điểm trạng thái hoặc giá trị đơn được cập nhật.
- Ngày báo cáo được xác định từ `created_at` sau khi quy đổi về múi giờ đã chọn.
- Một đơn có thể có nhiều phiên bản. Phải chọn phiên bản mới nhất trong phạm vi dữ liệu đã chốt; khi timestamp bằng nhau cần quy tắc phân xử xác định, chẳng hạn số thứ tự thay đổi do nguồn cung cấp.
- Giá trị tiền được lưu bằng số nguyên theo đơn vị VND trong ví dụ này.
- Đầu ra cho người dùng phải cho biết thời điểm chốt và tình trạng hoàn tất dữ liệu.

Việc chỉ ghi “lấy bản ghi cuối cùng” là chưa đủ. Cần xác định thứ tự dựa trên trường nào, xử lý trường hợp bằng nhau ra sao và “cuối cùng” tính đến thời điểm nào.

### 6.2. Đường đi của dữ liệu

```mermaid
flowchart LR
    A[CSDL đơn hàng] --> B[Nạp thay đổi]
    B --> C[Lớp dữ liệu gốc]
    C --> D[Chuẩn hóa và chọn phiên bản]
    D --> E[Bảng đơn hàng dùng cho phân tích]
    E --> F[Tổng hợp theo ngày và kênh]
    F --> G[Dashboard buổi sáng]
```

**Tại nguồn:** Data Engineer phối hợp với nhóm ứng dụng để hiểu khóa đơn hàng, giao dịch cập nhật và cách lấy thay đổi. Nếu dùng CDC, cần biết nguồn biểu diễn thao tác thêm, sửa, xóa và thứ tự thay đổi như thế nào.

**Tại lớp dữ liệu gốc:** Luồng nạp lưu thông tin cần thiết để truy vết và tái xử lý trong thời hạn lưu giữ được phép. Metadata như thời điểm nhận, nguồn, mã lần nạp và vị trí đọc có thể giúp điều tra thiếu hoặc trùng. Lưu dữ liệu gốc vẫn phải tuân theo phân loại dữ liệu và quyền truy cập; không phải mọi trường đều cần được sao chép.

**Tại lớp chuẩn hóa:** Hệ thống kiểm tra kiểu, chuẩn hóa thời gian và tiền tệ, phát hiện bản ghi lỗi, loại bản sao do gửi lại và chọn phiên bản cần thiết. Dòng bị cách ly phải có lý do và quy trình xử lý; bỏ dòng lỗi mà không theo dõi sẽ làm chỉ số đẹp hơn nhưng thiếu dữ liệu.

**Tại lớp phục vụ:** Mô hình công bố rõ một dòng đại diện cho một đơn. Bảng tổng hợp theo ngày và kênh được tính từ mô hình đó. Việc liên kết đơn hàng với dòng hàng hoặc nhiều sự kiện trạng thái cần được kiểm soát để không nhân giá trị của một đơn lên nhiều lần.

**Tại dashboard:** Báo cáo hiển thị dữ liệu được chốt đến đâu. Nếu nguồn chưa hoàn tất, hệ thống cần thể hiện trạng thái tạm thời hoặc trì hoãn công bố theo thỏa thuận, thay vì trình bày số liệu thiếu như kết quả hoàn chỉnh.

### 6.3. Kho dữ liệu và lakehouse nằm ở đâu?

Kho dữ liệu thường cung cấp môi trường quản lý bảng và truy vấn phân tích. Lakehouse kết hợp lưu trữ trên nền hồ dữ liệu với những khả năng quản lý bảng và phục vụ phân tích, tùy theo nền tảng và định dạng bảng được sử dụng. Cả hai hướng đều có thể xuất hiện trong đường đi vừa mô tả.

Các lớp thường được gọi là raw/bronze, cleaned/silver và curated/gold là một cách tổ chức mức độ xử lý. Tên gọi không tự bảo đảm chất lượng. Nếu có ba lớp nhưng không có khóa, kiểm tra, chủ sở hữu và quy tắc cập nhật, dữ liệu vẫn có thể sai ở cả ba.

Data Engineer cần lựa chọn kiến trúc theo nhu cầu truy cập, quy mô, dạng dữ liệu, thời gian đáp ứng, năng lực vận hành và chi phí. Một bài toán nhỏ không nhất thiết cần nhiều tầng hay nhiều công cụ. Một kiến trúc dùng chung cho nhiều miền có thể cần giao diện và cơ chế quản trị rõ ràng hơn.

### 6.4. dbt, Spark và bộ điều phối đóng vai trò gì?

- **dbt:** thường được dùng để quản lý các phép biến đổi SQL, phụ thuộc giữa mô hình, kiểm thử và tài liệu trên nền tảng hỗ trợ. Nó phù hợp với nhiều công việc xây dựng lớp dữ liệu phân tích.
- **Spark:** cung cấp khả năng xử lý dữ liệu phân tán, có thể phục vụ các phép biến đổi lớn hoặc xử lý luồng tùy thiết kế và cách vận hành.
- **Bộ điều phối:** quản lý lịch chạy, thứ tự phụ thuộc, lần thử lại và trạng thái của các tác vụ. Nó cần phản ánh đúng điều kiện sẵn sàng của dữ liệu.
- **Thực hành DataOps:** đưa quản lý phiên bản, kiểm thử, triển khai, quan sát và phản hồi vào quá trình phát triển và vận hành dữ liệu.

Không có quy tắc bắt buộc một pipeline phải dùng tất cả các thành phần này. Có thể biến đổi hoàn toàn trong kho dữ liệu; có thể dùng Spark cho một bước nặng rồi phục vụ kết quả qua công cụ khác. Thiết kế cần giải thích được vì sao mỗi thành phần tồn tại.

## 7. Độ tin cậy đòi hỏi xử lý cả lỗi kỹ thuật và lỗi dữ liệu

### 7.1. Thiết kế cho việc chạy lại

Mạng có thể gián đoạn sau khi nguồn đã gửi dữ liệu nhưng trước khi bên nhận xác nhận. Nếu bên gửi thử lại, cùng một sự kiện có thể đến nhiều lần. Data Engineer cần thiết kế thao tác chạy lại không tạo ra kết quả sai do cộng lặp.

Ví dụ, nạp lại một phân vùng có thể thay thế có kiểm soát hoặc thực hiện `upsert` theo khóa phù hợp. Chỉ dùng `INSERT` nối tiếp vào bảng đích sẽ dễ tạo bản sao nếu không có cơ chế chống trùng.

**Idempotency** là tính chất mà việc áp dụng cùng một thao tác nhiều lần có hiệu ứng kết quả tương đương áp dụng một lần, trong các điều kiện thiết kế đã nêu. Cần xác định cụ thể khóa, phạm vi dữ liệu và trạng thái liên quan. Một tùy chọn “exactly once” trong một thành phần không tự bảo đảm mọi tác động từ nguồn đến hệ thống đích chỉ xảy ra một lần.

### 7.2. Phân biệt thời điểm sự kiện và thời điểm nhận

Một đơn được tạo lúc 23:58 hôm trước có thể đến nền tảng lúc 00:05 hôm sau. Nếu báo cáo theo ngày đặt đơn, phải dùng thời điểm tạo sau khi áp dụng quy tắc múi giờ, thay vì mặc định dùng ngày nhận.

Dữ liệu đến sau thời điểm chốt đặt ra câu hỏi nghiệp vụ: sửa lại kỳ trước, phát hành phiên bản báo cáo điều chỉnh hay ghi vào kỳ điều chỉnh riêng? Data Engineer triển khai phương án đã thống nhất và giữ khả năng giải thích ảnh hưởng. Không nên tự quyết định cách ghi nhận chỉ từ sự thuận tiện của pipeline.

### 7.3. Nạp bù cần kiểm soát phạm vi và phụ thuộc

Khi sửa lỗi tính toán hoặc nhận lại dữ liệu thiếu, nhóm có thể thực hiện **backfill**, tức xử lý lại một phạm vi lịch sử. Trước khi làm cần biết:

- Khoảng dữ liệu phải tính lại và nguồn có còn đủ lịch sử không.
- Các bảng, báo cáo và ứng dụng nào phụ thuộc vào đầu ra.
- Cách tránh chạy trùng với lịch thường kỳ hoặc ghi đè kết quả mới hơn.
- Cách kiểm chứng và thông báo nếu kết quả đã công bố thay đổi.
- Giới hạn tài nguyên để không ảnh hưởng dịch vụ đang hoạt động.

Khả năng nạp bù là một phần của thiết kế phục hồi, không nên chỉ xuất hiện khi sự cố đã xảy ra.

### 7.4. Theo dõi dữ liệu bên cạnh theo dõi job

Một job có thể chạy trong 30 giây và trả mã thành công dù nguồn không gửi thêm bản ghi nào. Vì vậy cần theo dõi cả thời gian thực thi lẫn nội dung hoặc trạng thái dữ liệu.

Các tín hiệu hữu ích gồm thời điểm dữ liệu mới nhất, tiến độ đọc nguồn, số bản ghi theo khoảng thời gian, số dòng bị loại, tỷ lệ khóa thiếu và chênh lệch khi đối soát. Ngưỡng cảnh báo cần xét lịch nghỉ, tính mùa vụ và biến động nghiệp vụ; một mức giảm khối lượng chưa chắc là sự cố.

Khi có lỗi, lineage — thông tin nguồn gốc và quan hệ phụ thuộc — giúp xác định dữ liệu nào tạo ra bảng lỗi và sản phẩm nào có thể bị ảnh hưởng. Lineage hỗ trợ điều tra, nhưng không thay thế kiểm tra tính đúng của giá trị.

## 8. Đo lường công việc Data Engineer như thế nào?

Chỉ đếm số pipeline, số bảng hoặc số dòng xử lý sẽ tạo ra một bức tranh thiếu. Nên kết hợp chỉ số phục vụ với chỉ số vận hành và chi phí.

| Khía cạnh | Ví dụ chỉ số | Cần làm rõ trước khi đo |
|---|---|---|
| Tính kịp thời | Tỷ lệ ngày báo cáo sẵn sàng trước 08:00 | “Sẵn sàng” có bao gồm kiểm tra chất lượng và công bố không? |
| Độ mới | Khoảng cách giữa hiện tại và thời điểm dữ liệu đã được xác nhận xử lý đến | Dùng thời điểm sự kiện, tiến độ nguồn hay thời điểm nhận? |
| Độ đầy đủ | Tỷ lệ đơn đã nạp so với tổng đơn được nguồn xác nhận | Có mẫu số đáng tin và cùng phạm vi chốt không? |
| Tính hợp lệ | Tỷ lệ bản ghi đạt quy tắc kiểu, miền giá trị và trường bắt buộc | Những quy tắc này kiểm tra cấu trúc hay ý nghĩa nào? |
| Tính đúng nghiệp vụ | Mức chênh giữa chỉ số với nguồn đối soát đã thống nhất | Hai phía có cùng định nghĩa, thời điểm và phạm vi không? |
| Khả năng phục hồi | Thời gian từ phát hiện đến khôi phục đầu ra đáp ứng yêu cầu | Đã phục hồi tiến trình hay đã phục hồi dữ liệu đúng? |
| Hiệu quả | Chi phí cho phạm vi dữ liệu hoặc dịch vụ cụ thể | Đã tính chi phí lưu trữ, xử lý và vận hành liên quan chưa? |
| Khả năng sử dụng | Thời gian để người dùng tìm, hiểu và dùng một tập dữ liệu | Nhóm người dùng và tác vụ đánh giá là gì? |

Một mục tiêu mức dịch vụ có thể là: “Trong 30 ngày theo dõi, ít nhất 29 ngày bảng báo cáo ngày trước đó hoàn tất nạp, đạt các kiểm tra đã thống nhất và sẵn sàng trước 08:00”. Đây là ví dụ học tập; mục tiêu thực tế phải xuất phát từ nhu cầu và khả năng của hệ thống.

Cần thỏa thuận thêm cách xử lý ngày nguồn không hoạt động, lịch bảo trì và dữ liệu đến sau giờ chốt. Nếu định nghĩa thay đổi sau khi xảy ra lỗi, số đo sẽ khó dùng để cải thiện dịch vụ.

## 9. Những tình huống thể hiện đúng vai trò của Data Engineer

### Tình huống 1: dashboard sai nhưng pipeline vẫn xanh

Bảng đơn hàng được join với bảng dòng hàng, khiến giá trị đơn xuất hiện một lần cho mỗi dòng hàng. Data Engineer cần kiểm tra mức chi tiết, khóa liên kết và cách tổng hợp; phối hợp với người dùng xác định báo cáo bị ảnh hưởng; sửa mô hình và tính lại phạm vi cần thiết. Chạy lại nguyên pipeline khi logic chưa được sửa sẽ lặp lại kết quả sai.

### Tình huống 2: nguồn đổi schema

Một trường bắt buộc bị đổi tên. Phản ứng phù hợp là phát hiện thay đổi, xác định phạm vi ảnh hưởng, phối hợp với chủ sở hữu nguồn và triển khai tương thích hoặc chuyển đổi có kiểm soát. Tự động điền giá trị mặc định chỉ hợp lý khi giá trị đó có nghĩa nghiệp vụ được chấp nhận; việc làm cho job tiếp tục chạy không phải tiêu chuẩn đủ.

### Tình huống 3: người dùng yêu cầu thời gian thực

Nhóm cần làm rõ quyết định có thực sự thay đổi theo từng phút không. Nếu có, phải thiết kế cả thu thập, biến đổi, phục vụ và hiển thị đáp ứng độ trễ, đồng thời xử lý cập nhật và dữ liệu trễ. Một nguồn gửi sự kiện nhanh nhưng dashboard chỉ làm mới mỗi giờ vẫn không đáp ứng yêu cầu đầu cuối.

### Tình huống 4: có yêu cầu xóa dữ liệu theo chính sách

Data Engineer cần xác định bản sao và tập dữ liệu dẫn xuất trong phạm vi yêu cầu, phối hợp với các chủ sở hữu liên quan và thực thi quy trình xóa hoặc xử lý đã được phê duyệt. Cần xem cả cơ chế nạp lại để tránh dữ liệu vừa xóa bị đưa trở lại. Các ngoại lệ lưu giữ phải được xử lý theo chính sách áp dụng, không do người viết pipeline tự đặt ra.

## 10. Bài tập thực hành: đánh giá một luồng báo cáo

### 10.1. Dữ kiện

Một báo cáo sử dụng dữ liệu đơn hàng cho ngày 14/05 trong một tình huống giả định. Tất cả mốc giờ dưới đây dùng múi giờ `Asia/Ho_Chi_Minh`.

- Báo cáo phải sẵn sàng trước 08:00 ngày 15/05.
- Quy tắc báo cáo là đếm đơn được tạo trong ngày 14/05, dùng trạng thái mới nhất tính đến 07:30 ngày 15/05, rồi loại đơn bị hủy.
- Nguồn xác nhận có **12.000 `order_id` khác nhau** thuộc ngày 14/05.
- Gói dữ liệu nạp chứa **12.300 bản ghi**: 12.000 bản ghi ban đầu, 250 bản sao gửi lại giống hệt bản ghi đã có và 50 bản cập nhật trạng thái của 50 đơn khác nhau trong số 12.000 đơn.
- Mỗi bản cập nhật có số thứ tự lớn hơn bản ban đầu của chính đơn đó; nguồn xác nhận gói dữ liệu đã bao gồm đầy đủ các thay đổi tính đến 07:30.
- Sau khi chọn phiên bản mới nhất, **400 đơn** có trạng thái hủy.
- Nguồn và bảng đích có thể đối soát theo tập `order_id`, cùng phạm vi và cùng thời điểm chốt.
- Job hoàn tất lúc 07:50. Một kiểm tra chất lượng phát hiện 20 đơn có `channel_id` rỗng. Chưa có quy tắc được thống nhất về việc đưa các đơn này vào báo cáo theo kênh.

Không có dữ liệu giá trị tiền trong đề. Bài tập chỉ yêu cầu tính số đơn và đánh giá điều kiện phục vụ.

### 10.2. Yêu cầu tự làm

1. Tính số đơn duy nhất sau khi xử lý bản sao và bản cập nhật; tính số đơn không bị hủy.
2. Giải thích vì sao `COUNT(*)` trên gói dữ liệu nạp không phải số đơn.
3. Chỉ dựa vào giờ job hoàn tất, có thể khẳng định báo cáo đã đáp ứng yêu cầu không?
4. Đề xuất cách phối hợp để giải quyết 20 đơn thiếu kênh và nêu ít nhất ba thông tin cần theo dõi ở những lần chạy sau.
5. Nêu công việc nào thuộc Data Engineer và quyết định nào cần người sở hữu nghiệp vụ tham gia.

Hãy hoàn thành câu trả lời trước khi đọc phần đối chiếu.

### 10.3. Phần tự đối chiếu

**Câu 1.** Số đơn duy nhất vẫn là 12.000. Có 250 bản sao không tạo đơn mới và 50 bản cập nhật thay thế trạng thái của các đơn đã tồn tại. Sau khi chọn trạng thái mới nhất và loại 400 đơn hủy, số đơn không bị hủy là:

```text
12.300 - 250 - 50 = 12.000 đơn duy nhất
12.000 - 400 = 11.600 đơn không bị hủy
```

Phép trừ 50 trong ví dụ dựa trên dữ kiện mỗi bản cập nhật thuộc một đơn đã có. Trong hệ thống thực tế cần chọn phiên bản theo khóa và thứ tự thay đổi, không lấy tổng bản ghi trừ một con số ước lượng.

**Câu 2.** Mức chi tiết của dữ liệu nạp là bản ghi hoặc phiên bản nhận được; mức chi tiết cần báo cáo là một đơn hàng. `COUNT(*) = 12.300` trộn đơn ban đầu, bản sao và phiên bản cập nhật. Việc chọn đúng mức chi tiết phải xảy ra trước khi tổng hợp.

**Câu 3.** Job kết thúc trước 08:00 mới xác nhận điều kiện thời gian thực thi. Chưa thể kết luận báo cáo theo kênh sẵn sàng vì 20 đơn thiếu kênh chưa có cách xử lý được chấp thuận. Ngoài ra còn cần xác nhận kiểm tra đầy đủ, chọn phiên bản và đối soát đã đạt. Đề đã cho nguồn xác nhận đủ thay đổi đến 07:30; trong vận hành, xác nhận đó cũng phải có bằng chứng hoặc cơ chế kiểm tra.

**Câu 4.** Data Engineer cần xác định 20 đơn có nằm trong nhóm không bị hủy hay không, kiểm tra nguyên nhân thiếu kênh và báo phạm vi ảnh hưởng. Người sở hữu nghiệp vụ có thể thống nhất cho phép nhóm “chưa xác định”, bổ sung kênh hoặc tạm dừng công bố phần phân kênh. Không đủ dữ kiện để tự loại 20 đơn hoặc tự gán một kênh cụ thể. Nên theo dõi tỷ lệ thiếu kênh, đối soát tập khóa, tiến độ dữ liệu nguồn, số bản sao, số bản cập nhật và thời điểm công bố.

**Câu 5.** Data Engineer triển khai nạp, chọn phiên bản, kiểm tra, truy vết, đối soát và cung cấp thông tin sự cố. Người sở hữu nghiệp vụ tham gia quyết định cách thể hiện thiếu kênh, định nghĩa chỉ số và mức chấp nhận chất lượng. Hai bên cùng thống nhất điều kiện báo cáo được công bố.

## 11. Câu hỏi tự kiểm tra

- Một bảng có đủ cột và đúng kiểu dữ liệu có thể vẫn sai nghĩa theo những cách nào?
- Vì sao kiểm tra độ mới chỉ bằng thời điểm bản ghi lớn nhất có thể bỏ sót các khoảng dữ liệu bị thiếu?
- Nếu một pipeline được chạy lại ba lần, điều gì phải đúng để đầu ra không bị cộng lặp?
- Trong ví dụ đơn hàng, ai quyết định xử lý một đơn cập nhật sau thời điểm chốt, và Data Engineer cần triển khai điều gì?
- Những metadata nào giúp xác định một số liệu trong dashboard đã được tạo từ nguồn và lần chạy nào?
- Khi một yêu cầu có thể đáp ứng bằng nạp theo lô, yếu tố nào có thể khiến nhóm vẫn chọn xử lý liên tục?

Vai trò của Data Engineer được thể hiện ở khả năng nối nhu cầu sử dụng với một hệ thống dữ liệu có thể vận hành: hiểu đúng nguồn và ngữ nghĩa, thiết kế đường đi của dữ liệu, chứng minh điều kiện phục vụ và xử lý thay đổi trong suốt vòng đời. Công nghệ là phương tiện; trách nhiệm cốt lõi là duy trì dữ liệu mà người khác có thể hiểu, kiểm chứng và sử dụng cho công việc của họ.