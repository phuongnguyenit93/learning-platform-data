# Xác định quy mô kết quả, kích thước dữ liệu và đặc điểm tải

## 1. Vì sao phải đo quy mô trước khi thiết kế hợp đồng API?

Khi hai hệ thống tích hợp qua API, câu hỏi “API trả về đơn hàng nào?” mới xác định **nội dung** trao đổi. Để hợp đồng thực sự triển khai được, cần biết thêm “**có bao nhiêu đơn hàng, một đơn hàng lớn đến đâu, các hệ thống gọi API với nhịp độ nào, và điều gì xảy ra khi nhu cầu tăng đột biến?**”.

Ví dụ, endpoint **GET /orders** trả về danh sách đơn hàng có thể hoạt động tốt trong môi trường kiểm thử với 20 bản ghi. Nhưng nếu hệ thống sản xuất lưu 8 triệu đơn hàng và client yêu cầu “lấy tất cả” trong một lần, cùng endpoint có thể khiến thời gian phản hồi kéo dài, tiêu thụ nhiều bộ nhớ, vượt giới hạn proxy, bị cắt kết nối hoặc làm ảnh hưởng các luồng nghiệp vụ khác. Ngược lại, API có khả năng xử lý hàng nghìn yêu cầu mỗi giây cũng không tự động phục vụ tốt một yêu cầu xuất báo cáo 10 GB.

Trong module **INTEGRATION_API_FUNDAMENTALS**, API được xem như **hợp đồng giao tiếp giữa các hệ thống**. Do đó, quy mô kết quả, kích thước dữ liệu và đặc điểm tải là một phần của việc **xác định nhu cầu tích hợp và phạm vi hợp đồng**, liên quan trực tiếp đến thiết kế request-response, HTTP, lỗi, khả năng tương thích, bảo mật, độ tin cậy và hiệu năng.

**Sau bài học, người học cần có thể:**

1. Phân biệt tổng khối lượng dữ liệu lưu trữ, số bản ghi khớp truy vấn và số bản ghi trả về trong một response.
2. Ước lượng kích thước request/response bằng đơn vị rõ ràng, xét cả trường hợp trung bình lẫn lớn nhất.
3. Chuyển nhu cầu kinh doanh thành RPS, tải đỉnh, số yêu cầu đang xử lý đồng thời, băng thông và tải nền.
4. Đề xuất phân trang, giới hạn payload, batch, xuất dữ liệu bất đồng bộ và cơ chế kiểm soát tải.
5. Ghi các giới hạn và hành vi khi vượt giới hạn thành những điều khoản API có thể đo và kiểm thử.

## 2. Ba nhóm câu hỏi không được gộp làm một

| Nhóm | Câu hỏi cần trả lời | Đại lượng tiêu biểu | Rủi ro nếu bỏ qua |
| --- | --- | --- | --- |
| **Quy mô kết quả** | Tổng dữ liệu có bao nhiêu? Một truy vấn khớp bao nhiêu bản ghi? Mỗi lần trả tối đa bao nhiêu? | Tổng bản ghi, bản ghi/truy vấn, bản ghi/trang, số trang, tăng trưởng | Trả danh sách không giới hạn, truy vấn chậm, duyệt thiếu hoặc trùng bản ghi |
| **Kích thước dữ liệu** | Mỗi bản ghi và request/response lớn bao nhiêu? Có mảng lồng nhau, tệp hoặc dữ liệu nén không? | Byte, KiB, MiB, độ dài trường, số phần tử, tỉ lệ nén | Vượt giới hạn body, tốn bộ nhớ, chậm đường truyền, tràn bộ đệm |
| **Đặc điểm tải** | Có bao nhiêu yêu cầu theo thời gian, từ ai, khi nào tập trung, có retry hoặc fan-out không? | Request/s, request/phút, concurrency, burst, tỉ lệ lỗi, độ trễ | Quá tải lúc cao điểm, tăng lỗi dây chuyền, chi phí hạ tầng thiếu dự phòng |

Một hệ thống có **nhiều dữ liệu** chưa chắc có **RPS cao**: kho dữ liệu lưu hàng tỷ bản ghi nhưng chỉ nhận vài yêu cầu báo cáo mỗi ngày. Ngược lại, API tra cứu một mã định danh trên bảng rất nhỏ vẫn có thể nhận hàng chục nghìn yêu cầu mỗi giây. Kích thước response cũng là chiều độc lập: 100 RPS với response 10 KiB khác rất xa 100 RPS với response 10 MiB.

Đừng chọn hạ tầng hoặc giới hạn API chỉ dựa vào một con số “số người dùng”.

## 3. Bắt đầu từ từng luồng tích hợp và người tiêu thụ API

Trước khi tính tải, cần thống nhất **đơn vị công việc**. Một thao tác kinh doanh không nhất thiết tương đương một HTTP request.

Ví dụ, khi hệ thống bán hàng đồng bộ đơn hàng sang kho, một đơn hàng mới có thể tạo ra một HTTP request đến gateway; gateway lại gọi dịch vụ tồn kho, bảng giá và phân quyền. Vì vậy có hai góc nhìn:

- **Tải đến API công khai:** số request thực sự từ bên tích hợp đến điểm vào HTTP.
- **Tải bên trong:** số truy vấn DB, lần gọi dịch vụ phụ thuộc, thông điệp hàng đợi và bản ghi được xử lý sau mỗi request.

Một request có thể tạo nhiều thao tác hậu trường. Nếu chỉ đo RPS ở gateway, hệ thống có thể bỏ sót nút cổ chai ở database hoặc dịch vụ phụ thuộc.

### 3.1. Phiếu khảo sát yêu cầu ban đầu

Với mỗi luồng tích hợp, thu thập các thông tin sau và ghi rõ nguồn số liệu: log đo thực tế, dự báo sản phẩm hay giả định để kiểm thử.

| Khía cạnh | Ví dụ câu hỏi khai thác |
| --- | --- |
| Tác nhân | Ai gọi API: web, mobile, đối tác, lịch đồng bộ, batch ETL? Có bao nhiêu tổ chức/tenant? |
| Mục tiêu | Đọc một bản ghi, tìm kiếm, cập nhật, đồng bộ thay đổi, xuất toàn bộ dữ liệu? |
| Tần suất | Mỗi ngày bao nhiêu giao dịch? Tập trung trong giờ nào? Có chạy theo lịch hoặc theo sự kiện? |
| Quy mô đầu vào | Một request gửi một đối tượng hay nhiều đối tượng? Mỗi đối tượng có mấy trường, mấy phần tử lồng nhau? |
| Quy mô đầu ra | Trả một tài nguyên, một trang kết quả, danh sách tổng hợp hay một tệp? |
| Mức tăng trưởng | Khối lượng tăng theo ngày/tháng/năm ra sao? Dự kiến mở thêm tenant, thị trường, kênh bán hàng? |
| Kỳ vọng thời gian | Người dùng cần kết quả ngay, chấp nhận chờ vài phút hay chỉ cần hoàn tất trong ngày? |
| Độ tin cậy | Có được gửi lặp lại không? Mất một bản ghi có chấp nhận được không? Có cần đối soát? |
| Bảo mật | Dữ liệu có nhạy cảm không? Có phân quyền theo tenant, giới hạn xuất và giới hạn số bản ghi không? |
| Điều kiện vận hành | Băng thông giữa các bên, quota upstream, thời gian bảo trì, cơ chế retry và timeout? |

Khi chưa có dữ liệu thực tế, phải đánh dấu **giả định** và đưa chúng vào danh sách cần xác nhận. Số “ước chừng 100 request/giây” không đủ làm một cam kết nếu chưa biết đo ở đâu, trong cửa sổ bao lâu và áp dụng cho nhóm client nào.

### 3.2. Lập danh mục thao tác

Một bảng khả dụng ngay khi họp làm rõ nhu cầu:

| Thao tác | Mục đích | Dạng trao đổi | Quy mô cần đo |
| --- | --- | --- | --- |
| **GET /orders/{id}** | Tra cứu một đơn | Đồng bộ, một đối tượng | Byte/đơn, request/giây |
| **GET /orders** | Xem và đồng bộ danh sách | Đồng bộ, phân trang | Tổng bản ghi khớp, số bản ghi/trang, số trang |
| **POST /orders** | Ghi nhận đơn mới | Đồng bộ, một đối tượng | Byte/request, RPS đỉnh, tỉ lệ retry |
| **POST /order-imports** | Nhập nhiều đơn | Lô hoặc bất đồng bộ | Bản ghi/lô, byte/lô, thời gian xử lý |
| **POST /order-exports** | Yêu cầu xuất dữ liệu lớn | Bất đồng bộ | Tổng byte, thời gian hoàn tất, lưu trữ tạm |

Các endpoint trên là **ví dụ thiết kế**, không phải API sẵn có. Giá trị trong hợp đồng phải phản ánh nhu cầu và khả năng của hệ thống cụ thể.

## 4. Xác định quy mô kết quả theo đúng các lớp

### 4.1. Tổng bản ghi không phải số bản ghi mỗi lần trả

Giả sử kho đơn hàng chứa **8.000.000 đơn**. Truy vấn “đơn trong 24 giờ qua của cửa hàng A” chỉ khớp **12.000 đơn**; trang đầu tiên có **100 đơn**.

~~~text
Kho dữ liệu:                8.000.000 đơn
  └─ Tập khớp bộ lọc:          12.000 đơn
       └─ Trang được trả:        100 đơn
~~~

Ba con số mô tả ba điều khác nhau:

- **Tổng bản ghi:** ảnh hưởng kích thước chỉ mục, lưu trữ và chi phí bảo trì.
- **Số bản ghi khớp truy vấn:** ảnh hưởng chi phí truy vấn và tổng số trang khi duyệt toàn bộ.
- **Số bản ghi trả một lần:** ảnh hưởng trực tiếp dung lượng response, thời gian serialize, bộ nhớ và tốc độ mạng của một request.

Nếu client cần đồng bộ 12.000 đơn và hợp đồng trả tối đa 100 đơn/trang, ước lượng sẽ cần **120 trang** khi tập dữ liệu ổn định và mỗi trang đủ 100 đơn. Không nên thay thế bằng endpoint trả toàn bộ 12.000 đơn chỉ để giảm số request mà không xem xét payload và thời gian xử lý.

### 4.2. Những giá trị cần khảo sát

Đối với mỗi thao tác lấy danh sách, ghi rõ:

1. **Số bản ghi điển hình** theo bộ lọc thường dùng.
2. **Phân vị cao** (ví dụ p95/p99 số bản ghi khớp), không chỉ giá trị trung bình.
3. **Trường hợp cực đại hợp lý**: tenant lớn nhất, dịp khuyến mại, ngày chốt sổ, truy vấn không có bộ lọc.
4. **Tốc độ tăng** bản ghi, chính sách lưu trữ/xóa/archival.
5. **Mức chi tiết:** một đơn gồm bao nhiêu dòng hàng, địa chỉ, trạng thái và lịch sử?
6. **Độ mới và nhất quán:** client có cần ảnh chụp cố định hay chấp nhận dữ liệu biến đổi giữa các trang?

Nhiều dữ liệu thường có phân bố lệch: phần lớn tenant nhỏ nhưng một số tenant rất lớn. Chỉ lấy trung bình giữa các tenant có thể che giấu tải của tenant lớn nhất.

### 4.3. Chọn cơ chế trả kết quả

| Nhu cầu | Hình thức thường phù hợp | Điều khoản hợp đồng cần nêu |
| --- | --- | --- |
| Đọc một tài nguyên | Response đối tượng đơn | Giới hạn tài nguyên, trạng thái không tìm thấy |
| Danh sách vừa và nhỏ | Phân trang | Mặc định/tối đa pageSize, bộ lọc, sort, cursor/offset |
| Danh sách thay đổi liên tục | Cursor theo thứ tự ổn định hoặc cơ chế snapshot | Khả năng lặp/thiếu bản ghi khi dữ liệu biến đổi, hiệu lực cursor |
| Đồng bộ thay đổi | Cursor sự kiện, watermark hoặc **updatedSince** có quy tắc | Độ trễ đồng bộ, xóa bản ghi, sự kiện đến muộn, thứ tự |
| Xuất hàng triệu bản ghi | Job xuất bất đồng bộ hoặc luồng dữ liệu chuyên dụng | Trạng thái job, thời hạn tệp, dung lượng, phân quyền tải |
| Gửi nhiều bản ghi một lần | Batch | Số phần tử tối đa, byte tối đa, xử lý từng phần hay nguyên tử |

Không có một kiểu phân trang tối ưu cho mọi hệ thống. **Offset pagination** có thể dễ dùng nhưng chi phí tăng ở độ lệch lớn và dễ lặp/thiếu bản ghi nếu danh sách đang thay đổi. **Cursor pagination** dùng thứ tự/điểm tiếp tục ổn định hơn cho đồng bộ, nhưng cursor phải được thiết kế rõ (thứ tự, hết hạn, ràng buộc bộ lọc, tính nhất quán).

### 4.4. Ví dụ phân trang có giới hạn

~~~http
GET /v1/orders?status=paid&pageSize=100 HTTP/1.1
Authorization: Bearer <access-token>
~~~

~~~json
{
  "items": [
    {
      "id": "ord_101",
      "status": "paid",
      "totalMinorUnits": "150000"
    },
    {
      "id": "ord_102",
      "status": "paid",
      "totalMinorUnits": "250000"
    }
  ],
  "nextCursor": "opaque-cursor-example",
  "hasMore": true
}
~~~

Đây là **payload minh họa đã rút ngắn**, không phải response chứa đủ 100 phần tử. Hợp đồng ví dụ có thể quy định **pageSize mặc định 50, tối đa 100**. Nếu client yêu cầu 1.000, server phải thực hiện chính sách rõ ràng: **từ chối với lỗi tham số**, hoặc **tự giới hạn về 100 và công bố cách giới hạn**. Không để mỗi phiên bản server xử lý khác nhau.

**Tổng số bản ghi** có thể đắt để tính cho các truy vấn lớn; hợp đồng không nhất thiết bắt buộc trả **totalCount**. Cần nói rõ khi nào tổng số là chính xác, ước lượng hoặc không được cung cấp.

## 5. Đo kích thước payload bằng byte

### 5.1. Ba kích thước phải phân biệt

1. **Kích thước dữ liệu logic:** số đối tượng, độ dài trường, số phần tử mảng; thường dùng để xác định miền và ràng buộc dữ liệu.
2. **Kích thước JSON không nén:** số byte của body sau serialize, thường tính theo **UTF-8**, bao gồm tên trường, dấu câu JSON, escape và dữ liệu.
3. **Kích thước truyền thực tế:** body sau nén (nếu có), cộng overhead HTTP, TLS, framing và các thành phần giao thức phù hợp.

Ví dụ chuỗi tiếng Việt có thể chiếm nhiều hơn một byte cho mỗi ký tự trong UTF-8. Bởi vậy đừng lấy **số ký tự** của một trường để mặc định thành **số byte trên đường truyền**.

### 5.2. Quy ước đơn vị rõ ràng

| Đơn vị | Giá trị |
| --- | --- |
| 1 byte (B) | 8 bit |
| 1 KiB | 1.024 byte |
| 1 MiB | 1.048.576 byte |
| 1 kB | 1.000 byte |
| 1 MB | 1.000.000 byte |
| 1 Mbit/s | 1.000.000 bit/giây |

Ghi **MiB** hoặc **MB** minh bạch khi đặt ngưỡng body, log và giám sát. Sai khác giữa MB và MiB có thể đáng kể ở giới hạn lớn.

### 5.3. Đo trên dữ liệu đại diện

Không nên ước lượng kích thước một bản ghi chỉ bằng cộng các trường cố định. Mỗi bản ghi có thể chứa mảng dòng hàng, mô tả dài, thuộc tính mở rộng, metadata, ký tự Unicode và trường tùy chọn.

Lấy mẫu theo cả **trung bình, p95, p99 và giá trị cực đại**. Ví dụ:

| Trường hợp | Kích thước JSON không nén/bản ghi (giả định) | Ý nghĩa |
| --- | ---: | --- |
| Đơn ít dòng hàng | 1 KiB | Nhiều đơn hàng thường gặp |
| Đơn điển hình | 3 KiB | Ước lượng payload phổ biến |
| Đơn tương đối lớn | 8 KiB | Cần xét khi chọn pageSize |
| Đơn cực lớn, nhiều dòng hàng | 24 KiB | Có thể cần giới hạn số dòng hoặc response tóm tắt |

Các số trên chỉ dùng để minh họa cách khảo sát, **không phải dữ liệu đo từ hệ thống thực**. Nếu một trang chứa 100 đơn điển hình, phần đối tượng đơn khoảng:

~~~text
100 đơn/trang × 3 KiB/đơn ≈ 300 KiB
~~~

Response thực tế còn có vỏ JSON, cursor và metadata. Nếu cả 100 đơn thuộc loại 24 KiB, riêng các đơn đã chiếm khoảng **2.400 KiB ≈ 2,34 MiB**. Do đó **giới hạn 100 bản ghi** không tự bảo đảm response dưới 1 MiB.

### 5.4. Giới hạn số phần tử và giới hạn byte là hai chính sách riêng

Một API nhập lô có thể đặt đồng thời:

- **Tối đa 100 đơn/lô**.
- **Tối đa 1 MiB body JSON không nén**.
- **Tối đa 100 dòng hàng/đơn**, mỗi trường mô tả có giới hạn độ dài phù hợp nghiệp vụ.

Yêu cầu có **20 đơn cực lớn** vẫn có thể vượt 1 MiB. Yêu cầu có **101 đơn rất nhỏ** vẫn vượt giới hạn 100 đơn. Client cần biết cả hai ngưỡng; server cần kiểm tra cả hai, ưu tiên chặn sớm trước khi dùng nhiều tài nguyên.

Nếu API nhận tệp, hãy xác định riêng **dung lượng tệp**, **dung lượng request**, **loại nội dung**, **số tệp**, quy tắc tải từng phần và cơ chế quét/xác thực cần thiết.

### 5.5. Nén giúp giảm byte truyền, không làm mất giới hạn giải nén

Với body JSON có nhiều tên trường lặp lại, nén bằng gzip hoặc thuật toán được hỗ trợ có thể giảm băng thông. Nhưng tỉ lệ nén phụ thuộc nội dung; không nên sử dụng một hệ số nén cố định làm cam kết dung lượng.

Một payload **2 MiB không nén** có thể truyền qua mạng với số byte thấp hơn; sau khi giải nén, server vẫn phải xử lý **2 MiB** dữ liệu. Hợp đồng và hạ tầng cần phân biệt giới hạn **compressed body** và **decompressed body**, cùng tỷ lệ giải nén tối đa hợp lý để tránh đầu vào gây cạn bộ nhớ/CPU.

## 6. Đọc đúng đặc điểm tải: trung bình, tải đỉnh và burst

### 6.1. Số lượng giao dịch/ngày không phải năng lực mỗi giây

Một ngày có 86.400 giây. Nếu dự báo **1.200.000 giao dịch API/ngày** và mỗi giao dịch phát đúng một request, trung bình trải đều 24 giờ là:

~~~text
RPS trung bình = 1.200.000 / 86.400
               ≈ 13,89 request/giây
~~~

Tuy nhiên, traffic hiếm khi phân bố đều. Đối tác có thể đồng bộ theo lịch mỗi giờ, hoặc mọi cửa hàng gửi giao dịch cùng lúc khi kết thúc ca. **13,89 RPS trung bình** không cho biết tải thực trong 5 giây đông nhất.

Cần đo ít nhất:

- **Average:** trung bình trên khoảng ngày/giờ đã xác định.
- **Peak sustained:** mức tải cao duy trì trong một khoảng, chẳng hạn 5 hoặc 15 phút.
- **Burst:** đợt tăng ngắn vài giây; khả năng hấp thụ có thể khác peak dài.
- **Seasonality:** đầu giờ, ngày chốt tháng, lễ, sự kiện khuyến mại, thời điểm triển khai client mới.
- **Growth:** tăng số tenant, cửa hàng, webhook consumer, bản ghi và tần suất polling.

Khi công bố “500 RPS”, phải ghi **cửa sổ thời gian**, **phạm vi đo** và **chính sách khi vượt ngưỡng**. Một burst 500 RPS trong 5 giây khác hẳn tải liên tục 500 RPS trong một giờ.

### 6.2. Đọc và ghi có chi phí khác nhau

Hai endpoint cùng 100 RPS chưa chắc tải tương đương:

- **GET /orders/{id}** tra cứu một đơn có thể dùng cache và chỉ trả vài KiB.
- **GET /orders** có lọc/sort phức tạp có thể phải truy vấn nhiều hàng, đọc chỉ mục và trả hàng trăm KiB.
- **POST /orders** có thể ghi transaction, gọi dịch vụ tồn kho và phát sự kiện.
- **POST /order-exports** có thể khởi tạo công việc quét hàng triệu bản ghi dù bản thân request HTTP nhỏ.

Nên đo **RPS theo endpoint và theo nhóm chi phí**, kết hợp số bản ghi DB đọc/ghi, thời gian CPU, số message sinh ra và mức độ sử dụng downstream.

### 6.3. Fan-out và retry khuếch đại tải

Ví dụ một request bên ngoài kích hoạt ba cuộc gọi nội bộ:

~~~text
Đối tác
   |
   | 100 request/giây
   v
API Gateway
   |
   +--> Dịch vụ đơn hàng   100 cuộc gọi/giây
   +--> Dịch vụ tồn kho    100 cuộc gọi/giây
   +--> Dịch vụ giá        100 cuộc gọi/giây
~~~

Nếu từng nhánh đều gọi một lần, **100 RPS bên ngoài có thể tương ứng 300 cuộc gọi nội bộ** trên ba nhánh cộng lại. Không nên cộng các nhánh rồi nói một backend duy nhất nhận 300 RPS; phải đo **theo thành phần**.

Retry cũng làm tăng tải. Nếu trong một đợt có **10% request được thử lại đúng một lần**, số lượt gọi thực tế sẽ khoảng **1,1 lần** số lượt gốc, chưa tính các tầng retry chồng nhau. Nếu gateway, SDK và service đều tự retry, mức tăng có thể lớn hơn nhiều.

### 6.4. Concurrency không bằng RPS

**RPS** là tốc độ request đến/được xử lý. **Concurrency** là số request còn đang xử lý ở một thời điểm.

Trong điều kiện hệ thống ổn định, Little's Law cho xấp xỉ:

~~~text
Số request đang xử lý trung bình
≈ Thông lượng (request/giây) × Thời gian xử lý trung bình (giây)
~~~

Ví dụ **200 RPS** với **thời gian trong hệ thống trung bình 0,25 giây** sẽ có khoảng **50 request đang xử lý trung bình**. Đây là ước lượng tại một phạm vi đo xác định, không phải số connection TCP, thread hay slot worker bắt buộc phải cấp phát.

**Không lấy p95 latency thay cho thời gian trung bình trong công thức** rồi gọi kết quả là concurrency trung bình. Phân vị p95 được dùng để đặt mục tiêu trải nghiệm và quan sát đuôi độ trễ, không thay thế giá trị kỳ vọng trong Little's Law.

## 7. Ví dụ tính tải xuyên suốt cho hệ thống đồng bộ đơn hàng

Giả sử bên A gửi đơn hàng mới tới API của bên B. Nhóm thống nhất các **giả định lập kế hoạch**, sau đó sẽ kiểm tra bằng log và load test.

| Đầu vào | Giả định |
| --- | ---: |
| Đơn hàng cần gửi mỗi ngày | 1.200.000 |
| Số request bên ngoài cho một đơn | 1 |
| Hệ số đỉnh so với RPS trung bình 24 giờ | 20 lần |
| Body request điển hình (không nén) | 2 KiB |
| Body response điển hình (không nén) | 4 KiB |
| Thời gian xử lý trung bình ở tải đỉnh | 0,20 giây |
| Tỉ lệ request phải retry đúng một lần trong tình huống lỗi giả định | 10% |

### 7.1. Bước 1 — RPS trung bình và đỉnh

~~~text
RPS trung bình = 1.200.000 / 86.400 ≈ 13,89
RPS đỉnh       = 13,89 × 20          ≈ 278
~~~

Đây là ước lượng **tải đỉnh 278 request/giây** từ lưu lượng gốc. Nếu dữ liệu thực cho thấy gần như toàn bộ đơn được đẩy trong hai giờ, cần tính lại theo **cửa sổ hoạt động**; hệ số 20 lần chỉ là giả định.

### 7.2. Bước 2 — Băng thông body hai chiều

Tại đỉnh, tổng kích thước body điển hình mỗi lượt là:

~~~text
2 KiB request + 4 KiB response = 6 KiB/lượt

278 lượt/giây × 6 KiB/lượt ≈ 1.668 KiB/giây
                               ≈ 1,63 MiB/giây
                               ≈ 13,7 Mbit/giây
~~~

Kết quả này **chỉ tính body không nén** theo kích thước điển hình, chưa tính header HTTP, TLS, framing, retransmission, nén, truy cập mạng giữa dịch vụ, các request nội bộ hoặc biến thiên payload. Đây là đầu vào để **ước lượng**, chưa phải cấu hình băng thông cuối cùng.

Nếu một luồng trả về **24 KiB response** thay vì 4 KiB, băng thông ở cùng RPS có thể tăng mạnh dù số request không đổi. Cần thử cả p95/p99 payload.

### 7.3. Bước 3 — Số request đồng thời

~~~text
Concurrency trung bình tại đỉnh
≈ 278 request/giây × 0,20 giây
≈ 55,6 request
~~~

Có thể coi **khoảng 56 request đang xử lý** là ước lượng điểm xuất phát. Khi hệ thống chậm đi, số request đang chờ có thể tăng; sizing phải tính cả tài nguyên backend, giới hạn kết nối và mức dự phòng theo đo đạc thực tế.

### 7.4. Bước 4 — Hiệu ứng retry

Nếu **10% request ban đầu được retry một lần**:

~~~text
Lượt request thực tại đỉnh
≈ 278 × (1 + 0,10)
≈ 306 lượt/giây
~~~

Lúc này một quota **300 RPS cố định** có thể khiến các request retry lại tiếp tục bị từ chối, tạo vòng phản hồi xấu. Cần cân nhắc dự phòng hợp lý, retry có **exponential backoff + jitter**, giới hạn số lần thử và cơ chế idempotency cho lệnh ghi.

Các giả định cũng phải nói rõ **10% là trên request gốc và chỉ một lần retry**. Với nhiều lần retry hoặc tỉ lệ lỗi thay đổi theo tải, không thể chỉ nhân 1,1.

### 7.5. Bước 5 — Đề xuất ban đầu để kiểm chứng

Từ các con số trên, nhóm có thể **đề xuất thử nghiệm**, ví dụ:

- Hỗ trợ **350 RPS duy trì** cho bên tích hợp này trong khoảng tải đã định nghĩa.
- Cho phép **burst ngắn 500 RPS trong tối đa 5 giây** nếu không vi phạm an toàn hệ thống.
- Đặt mục tiêu p95 latency **không quá 500 ms** cho request ghi một đơn, tại tải mục tiêu với payload theo phân bố thực.
- Kiểm thử đồng thời, truy vấn DB và downstream với retry 10% cùng một số kịch bản lỗi.
- Có giới hạn rõ ràng cho body và khả năng nạp batch, thay vì chỉ chọn RPS.

Các ngưỡng **350, 500, 500 ms** ở đây là **mục tiêu thiết kế giả định**, chưa được chứng minh là năng lực hạ tầng. Chúng chỉ trở thành một cam kết sau khi được đo, kiểm thử, thống nhất SLO và cấp đủ tài nguyên.

## 8. Chuyển yêu cầu thành các điều khoản hợp đồng API

Một hợp đồng API hữu ích cần định nghĩa **giới hạn**, **hành vi ở ranh giới** và **cách client phản ứng khi vượt giới hạn**, không chỉ mô tả endpoint thành công.

### 8.1. Ví dụ bảng giới hạn có thể công bố

Bảng sau là **mẫu hợp đồng giả định** để trao đổi với các bên tích hợp:

| Điều khoản | Quy ước ví dụ | Khi vượt giới hạn |
| --- | --- | --- |
| Trang danh sách | **pageSize** mặc định 50, tối đa 100 | Từ chối giá trị ngoài khoảng bằng lỗi tham số |
| Kích thước body request | Tối đa 1 MiB **sau giải nén** | HTTP **413 Content Too Large** |
| Dung lượng response danh sách | Mục tiêu ≤ 2 MiB không nén ở trang tối đa | Hạn chế số item/trường; dùng phân trang/luồng xuất theo quy tắc đã công bố |
| Lô tạo đơn | Tối đa 100 đơn/lô, đồng thời không vượt 1 MiB body | Báo lỗi số phần tử hoặc 413 khi body quá lớn |
| Tốc độ theo tenant | 350 RPS duy trì theo cửa sổ đo xác định | HTTP **429 Too Many Requests** khi vượt quota |
| Burst theo tenant | Tối đa 500 RPS trong 5 giây theo cơ chế quota công bố | HTTP 429; có thể kèm **Retry-After** |
| Thời gian xử lý đồng bộ | Mục tiêu p95 ≤ 500 ms cho thao tác một đơn trong điều kiện đã thống nhất | Khi chậm phải đo và xử lý theo SLO, timeout, retry policy |
| Tác vụ xuất lớn | Trả **202 Accepted** và **jobId** nếu chỉ nhận yêu cầu xử lý | Client tra trạng thái job; không giữ kết nối HTTP cho cả quá trình xuất |

**Lưu ý:** số byte tối đa trong response không được bảo đảm chỉ bằng **pageSize** nếu kích thước từng tài nguyên không bị giới hạn. Muốn cam kết hard cap, phải giới hạn/kiểm soát nội dung item, động tác chọn trường, hoặc đổi sang mô hình trả kết quả phù hợp; nếu không, chỉ nên gọi đó là **mục tiêu**, không phải quy tắc đảm bảo.

Đối với 350 RPS và 500 RPS, phải xác nhận cơ chế tính quota thực tế (ví dụ token bucket), cửa sổ tính toán, khóa phân nhóm theo tenant/API key, thời gian đặt lại, thông tin response và mức ưu tiên endpoint. “350 RPS duy trì” không tự xác định mọi chi tiết thuật toán thực thi.

### 8.2. Schema OpenAPI kiểm tra những gì?

Ví dụ rút gọn **OpenAPI 3.1** thể hiện giới hạn **pageSize** và số phần tử trong một lô:

~~~yaml
openapi: 3.1.0
info:
  title: Order Integration API
  version: 1.0.0
paths:
  /v1/orders:
    get:
      summary: Lấy danh sách đơn hàng theo trang
      parameters:
        - name: pageSize
          in: query
          required: false
          description: Mặc định 50, tối đa 100.
          schema:
            type: integer
            minimum: 1
            maximum: 100
            default: 50
        - name: cursor
          in: query
          required: false
          schema:
            type: string
      responses:
        "200":
          description: Một trang đơn hàng.
          content:
            application/json:
              schema:
                type: object
                required: [items, hasMore]
                properties:
                  items:
                    type: array
                    maxItems: 100
                    items:
                      type: object
                      required: [id]
                      properties:
                        id:
                          type: string
                  hasMore:
                    type: boolean
                  nextCursor:
                    type: string
        "400":
          description: Tham số yêu cầu không hợp lệ.
        "429":
          description: Vượt giới hạn tốc độ yêu cầu.
  /v1/order-imports:
    post:
      summary: Gửi một lô đơn hàng
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [orders]
              properties:
                orders:
                  type: array
                  minItems: 1
                  maxItems: 100
                  items:
                    type: object
                    required: [id]
                    properties:
                      id:
                        type: string
      responses:
        "202":
          description: Đã tiếp nhận để xử lý.
        "413":
          description: Body vượt giới hạn kích thước.
        "429":
          description: Vượt giới hạn tốc độ yêu cầu.
~~~

Ví dụ này chỉ là **trích đoạn hợp đồng**; sản phẩm thật còn phải hoàn thiện schema đơn hàng, xác thực, phân quyền, error body, tiến trình xử lý, và quy tắc cursor.

**Schema không tự xác minh kích thước byte body** vì số byte còn phụ thuộc serialize/encoding và mọi phần tử. Giới hạn **1 MiB sau giải nén**, quota RPS, timeout và SLO phải được công bố trong phần hành vi API, cấu hình gateway/backend tương ứng và kiểm thử vận hành.

### 8.3. Ví dụ phản hồi khi vượt quota

~~~http
HTTP/1.1 429 Too Many Requests
Content-Type: application/problem+json
Retry-After: 3

{
  "type": "https://api.example.com/problems/rate-limit",
  "title": "Vượt giới hạn tốc độ",
  "status": 429,
  "detail": "Đã vượt quota request của tenant; thử lại sau."
}
~~~

**Retry-After: 3** nghĩa là phía nhận được hướng dẫn chờ ít nhất khoảng 3 giây trước khi thử lại; client vẫn nên kết hợp chính sách backoff/jitter của mình, và không thực hiện retry vô hạn. Không phải mọi 429 đều có header này. Thông tin như quota còn lại hoặc thời điểm quota phục hồi chỉ nên công bố khi hệ thống thực sự đo và cung cấp đáng tin cậy.

### 8.4. Khi nào chọn 400, 413, 422, 429, 503?

| Tình huống | Trạng thái HTTP thường gặp | Lưu ý |
| --- | --- | --- |
| **pageSize** ngoài khoảng | **400 Bad Request** hoặc lỗi validation đã chuẩn hóa | Đưa ra path/trường và giới hạn hợp lệ |
| JSON hợp lệ nhưng danh sách có quá nhiều phần tử | **422 Unprocessable Content** hoặc 400 theo hợp đồng | Phân biệt lỗi cấu trúc/kiểu với lỗi quy tắc nghiệp vụ nếu cần |
| Body request quá lớn | **413 Content Too Large** | Server có thể đóng/ngắt đọc body sớm; không hứa luôn parse được chi tiết |
| Vượt quota/rate limit | **429 Too Many Requests** | Có thể có Retry-After |
| Tạm thời không thể xử lý do quá tải/bảo trì | **503 Service Unavailable** | Có thể có Retry-After, cần tránh retry dồn dập |
| Bên gateway hết thời gian chờ upstream | **504 Gateway Timeout** | Không suy ra upstream chắc chắn chưa thực hiện thao tác |

Trạng thái thực tế phụ thuộc vị trí phát hiện và hợp đồng lỗi của dịch vụ. Với lệnh ghi có nguy cơ đã hoàn tất dù client thấy timeout, phải dùng **idempotency** hoặc cơ chế tra cứu trạng thái trước khi retry.

## 9. Phân trang, đồng bộ tăng dần và xuất dữ liệu lớn

### 9.1. Phân trang giúp giới hạn từng request, nhưng phải giữ tính đúng đắn

Giả sử API hỗ trợ cursor:

~~~http
GET /v1/orders?pageSize=100&cursor=opaque-token HTTP/1.1
~~~

Hợp đồng cần chỉ rõ:

- Thứ tự duyệt ổn định theo trường nào, có khóa phân biệt khi giá trị bằng nhau không?
- Cursor gắn với bộ lọc, tenant và quyền truy cập nào? Có thời hạn hết hiệu lực không?
- Khi đơn hàng được thêm/sửa/xóa giữa hai trang, client có thể gặp trùng/thiếu không?
- Làm thế nào để xử lý cursor hết hạn, thử lại một trang, hoặc nối lại sau mất kết nối?
- Nếu yêu cầu snapshot nhất quán, server tạo snapshot hay client dùng một dấu mốc nhất quán nào?

Một trang 100 bản ghi giúp kiểm soát **kích thước mỗi response**, nhưng không tự giải quyết việc **duyệt không trùng và không bỏ sót** trong khi tập dữ liệu đang thay đổi.

### 9.2. Đồng bộ tăng dần thay vì tải lại toàn bộ

Nếu hệ thống chỉ cần những thay đổi kể từ lần trước, nên khảo sát:

- **updatedSince/watermark** có cách so sánh và ranh giới rõ.
- **Change feed** hoặc sự kiện mang thứ tự/sequence.
- Cách xử lý **bản ghi bị xóa** (tombstone hoặc sự kiện xóa).
- Sự kiện đến muộn, đồng hồ không đồng bộ và thay đổi trùng lặp.
- Khả năng chạy **backfill** lần đầu và cơ chế đối soát định kỳ.

Ví dụ nếu có 8 triệu bản ghi nhưng chỉ 20.000 bản ghi thay đổi mỗi ngày, tải dữ liệu tăng dần có thể giảm khối lượng đáng kể. Tuy nhiên, muốn đồng bộ chính xác, không được chỉ dựa vào so sánh timestamp không có quy tắc cận và xử lý thay đổi cùng thời điểm.

### 9.3. Xuất dữ liệu lớn bằng job bất đồng bộ

Với báo cáo xuất 5 triệu đơn, một HTTP request đồng bộ có thể kéo dài rất lâu. Mô hình bất đồng bộ minh họa:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as API
    participant Q as Job Worker
    C->>A: POST /v1/order-exports (bộ lọc)
    A-->>C: 202 Accepted + jobId
    A->>Q: Xếp job
    loop Theo nhịp kiểm tra được công bố
        C->>A: GET /v1/order-exports/{jobId}
        A-->>C: queued / running / completed / failed
    end
    Q-->>A: Kết quả + metadata
    C->>A: Yêu cầu đường tải kết quả
    A-->>C: Link tải có kiểm soát truy cập
~~~

Hợp đồng cần xác định **dung lượng tối đa**, định dạng tệp, phân đoạn nếu cần, thời gian lưu, cách hủy job, retry, checksum hoặc xác minh toàn vẹn, trạng thái lỗi và cơ chế phân quyền tải. **202 Accepted** chỉ xác nhận yêu cầu đã được tiếp nhận để xử lý, **không có nghĩa job đã hoàn tất**.

Nếu cần dữ liệu gần thời gian thực, export định kỳ có thể không đáp ứng; cần xem xét sự kiện hoặc change feed và chấp nhận độ trễ/độ phức tạp tương ứng.

## 10. Độ tin cậy khi tải tăng: timeout, retry và backpressure

### 10.1. Timeout cần tương ứng với loại công việc

Một truy vấn tra cứu đơn không nên dùng cùng timeout với quá trình xuất hàng triệu bản ghi. Phải phân biệt:

- **Connection timeout:** thời gian tối đa để thiết lập kết nối.
- **Request/response timeout:** giới hạn chờ dữ liệu/hoàn tất yêu cầu theo cách client và gateway định nghĩa.
- **Job deadline:** thời gian tối đa cho tác vụ bất đồng bộ.

Nếu client đặt timeout 2 giây trong khi p99 server là 5 giây, client có thể từ bỏ nhiều request dù backend vẫn xử lý. Ngược lại, timeout quá dài có thể giữ tài nguyên và làm hàng đợi tăng khi hệ thống chậm.

### 10.2. Retry có kiểm soát và tránh tác dụng phụ lặp lại

Chỉ retry khi điều kiện phù hợp. Với GET không có tác dụng phụ, retry có thể tương đối đơn giản; với POST tạo đơn, retry sau timeout có thể **tạo trùng đơn** nếu request trước đã thành công.

Một mẫu thường dùng là **Idempotency-Key** do client cung cấp và server xử lý nhất quán với phạm vi/tuổi thọ khóa đã công bố:

~~~http
POST /v1/orders HTTP/1.1
Content-Type: application/json
Idempotency-Key: 4c69894c-10a2-40d0-90cb-demo-001

{
  "externalOrderId": "partner-A-12345",
  "amountMinorUnits": "125000"
}
~~~

Đây là mẫu minh họa khóa; hợp đồng thực tế cần quy định **thời hạn giữ khóa, cách so sánh request cùng khóa, trạng thái trả lại và hành vi khi payload khác nhau**. Không chỉ thêm header vào request rồi mặc định server sẽ chống trùng.

Khi retry, dùng **giới hạn số lần**, **exponential backoff**, **jitter**, tôn trọng **Retry-After** nếu phù hợp, và **retry budget** để tránh khuếch đại quá tải.

### 10.3. Backpressure: hệ thống nhận phải có cách nói “đang đầy”

Nếu bên A gửi 500 đơn/giây nhưng bên B chỉ xử lý bền vững được 300 đơn/giây, hàng chờ sẽ tăng khoảng **200 đơn/giây** nếu không có ràng buộc khác. Giữ nhịp đó 10 phút sẽ tích lũy khoảng:

~~~text
(500 - 300) đơn/giây × 600 giây = 120.000 đơn chờ
~~~

Hàng đợi không tự làm tăng năng lực xử lý; nó giúp **tách nhịp gửi và nhịp xử lý**, cho thời gian hấp thụ tải tạm thời. Cần xác định giới hạn queue, thời gian tồn tại message, cảnh báo backlog, tốc độ worker, cách tạm dừng nhận và cơ chế phục hồi.

Ví dụ khác: backlog 50.000 bản ghi, sau đỉnh lượng vào giảm còn 300/giây, worker xử lý 450/giây. Tốc độ giảm backlog trung bình là **150/giây**, vậy thời gian tiêu hết backlog lý tưởng:

~~~text
50.000 / (450 - 300) ≈ 333 giây ≈ 5,6 phút
~~~

Đây là phép tính trong điều kiện ổn định, chưa tính retry, lỗi, giới hạn bên phụ thuộc hay độ biến thiên xử lý.

### 10.4. Phân bổ tải theo tenant và ưu tiên nghiệp vụ

Một đối tác chạy export dữ liệu lớn có thể chiếm tài nguyên khiến yêu cầu thanh toán trực tuyến chậm. Có thể cần quota theo tenant, nhóm endpoint, giới hạn đồng thời, queue tách riêng và ưu tiên tải quan trọng.

Chính sách này phải được công bố hợp lý: một rate limit duy nhất cho toàn hệ thống có thể cho phép tenant lớn chiếm quota của tenant nhỏ. Ngược lại, quota rất thấp cho mọi tenant có thể làm sai nhu cầu tích hợp chính đáng.

## 11. Bảo mật và hiệu năng có liên hệ trực tiếp với quy mô

Quy mô không chỉ là tối ưu tốc độ. Nó còn ảnh hưởng **mức dữ liệu mà một bên được phép truy cập và xuất ra**.

- **Phân quyền theo tài nguyên và tenant:** số lượng 100 bản ghi/trang không thay thế kiểm tra quyền với từng bản ghi. Không thể lấy dữ liệu tenant khác bằng việc đổi cursor hay bộ lọc.
- **Giới hạn xuất dữ liệu nhạy cảm:** luồng export hàng triệu bản ghi cần kiểm soát quyền, lịch sử truy cập, phạm vi dữ liệu, thời hạn link tải và thu hồi quyền khi phù hợp.
- **Chống request gây cạn tài nguyên:** giới hạn body, độ sâu đối tượng JSON, số phần tử mảng, độ dài trường, thời gian parse và mức giải nén.
- **Chống truy vấn quá đắt:** bộ lọc/sort trên trường không có chỉ mục, wildcard rộng hoặc phạm vi thời gian không giới hạn có thể tiêu tốn nhiều CPU/IO dù response nhỏ.
- **Không ghi đầy đủ payload lớn vào log:** vừa tăng chi phí lưu trữ vừa có thể lộ thông tin cá nhân và dữ liệu kinh doanh. Ghi metadata đã kiểm soát như số bản ghi, kích thước, latency, mã lỗi và requestId.
- **Không tiết lộ quy mô tenant khác:** trường **totalCount**, thông báo lỗi và thống kê cần tuân theo phân quyền; không để API trở thành kênh suy luận quy mô dữ liệu bí mật.

Nếu cần hỗ trợ nén, hãy kiểm thử cả payload có tính nén thấp và khả năng giải nén mở rộng bất thường. Đừng dựa vào kích thước body nén để bỏ qua kiểm tra tài nguyên sau giải nén.

## 12. Đo chất lượng bằng SLI/SLO phù hợp

### 12.1. SLI là đại lượng đo; SLO là mục tiêu đã thống nhất

Một API có thể chọn các chỉ số:

| SLI | Cách đọc | Vì sao cần |
| --- | --- | --- |
| **Throughput** | Request/giây hoặc giao dịch nghiệp vụ/giây thành công | Biết nhịp xử lý thực, phân biệt số nhận và số hoàn tất |
| **Latency p50/p95/p99** | Phân vị độ trễ trong tập yêu cầu được định nghĩa | Nhìn độ trễ thường gặp và đuôi chậm |
| **Success/error rate** | Tỉ lệ request hoàn tất theo trạng thái/nhóm lỗi | Theo dõi khả năng phục vụ, phân biệt 4xx do client với 5xx từ server |
| **Payload size p50/p95/p99** | Byte request/response không nén và có nén nếu hỗ trợ | Sizing mạng, proxy, memory |
| **Concurrent in-flight requests** | Số yêu cầu đang xử lý | Nhìn áp lực tài nguyên và hàng đợi |
| **Queue depth / age** | Số job chờ, tuổi job lâu nhất hoặc p95 | Phát hiện backlog ngay cả khi HTTP trả 202 nhanh |
| **DB/downstream latency** | Độ trễ và tỉ lệ lỗi thành phần phụ thuộc | Tìm nút cổ chai thật khi API chậm |
| **429 / 413 / timeout** | Số lượng và tỷ lệ vượt quota, body limit, hết thời gian | Phát hiện hợp đồng có đang thấp hơn nhu cầu thực |

Không gộp tất cả request thành một p95 duy nhất nếu endpoint có chi phí rất khác nhau. Một API đọc cache trong 5 ms có thể che khuất endpoint xuất dữ liệu chậm hơn nhiều. Nên tách theo **endpoint, method, tenant/group tải và kích thước payload** khi phù hợp, đồng thời tránh nhãn giám sát có cardinality quá cao như raw ID.

### 12.2. Ví dụ một SLO có điều kiện

> Trong mỗi cửa sổ đánh giá đã công bố, với request **POST /v1/orders** có body hợp lệ không quá 1 MiB, ở tải không vượt phạm vi hợp đồng, mục tiêu p95 độ trễ phía dịch vụ không quá 500 ms và tỷ lệ thành công tối thiểu 99,9%, sau khi xác định rõ cách tính lỗi do client/quota và thời gian bảo trì.

Câu này mới là **khung SLO**. Trước khi ký, phải cụ thể hóa:

- Đo **từ client hay gateway/server**? Bao gồm thời gian mạng không?
- Cửa sổ tính là phút, giờ hay 30 ngày? Trường hợp ít request tính thế nào?
- Cách phân loại 4xx, 429, timeout do client hủy, 503 và lỗi đối tác.
- Điều kiện workload áp dụng, payload phân bố nào và các phụ thuộc ở trạng thái nào.
- Khi vượt SLO, quy trình hỗ trợ/giảm tải và trách nhiệm mỗi bên ra sao.

Một con số “p95 < 500 ms” không có phạm vi đo và điều kiện tải thì rất khó kiểm chứng hoặc dùng làm cam kết.

## 13. Kế hoạch kiểm thử quy mô và tải trước khi công bố API

Hãy tạo dữ liệu thử **đúng phân bố** của môi trường thật: bản ghi trung bình, dài, nhiều mảng lồng nhau, nhiều tenant, truy vấn có kết quả rất lớn và trường hợp không có kết quả.

| Loại thử | Mục đích | Kỳ vọng cần xác nhận |
| --- | --- | --- |
| **Functional boundary** | pageSize 1, 50, 100, 101; batch 100/101; body ngay dưới/trên 1 MiB | Kết quả/ lỗi nhất quán theo hợp đồng |
| **Load test** | Tải duy trì mục tiêu với dữ liệu đại diện | RPS thành công, p95/p99, tài nguyên và error rate đạt mục tiêu |
| **Spike test** | Đẩy burst ngắn vượt nhịp bình thường | Hấp thụ hoặc từ chối có kiểm soát, không làm hỏng dữ liệu |
| **Stress test** | Tăng tải đến khi xuất hiện giới hạn | Xác định điểm nghẽn và hành vi quá tải |
| **Soak test** | Chạy hàng giờ/ngày trong phạm vi cho phép | Không rò rỉ tài nguyên, backlog không tăng vô hạn |
| **Large result test** | Duyệt toàn bộ tập qua cursor, thêm/xóa bản ghi trong lúc duyệt | Hành vi nhất quán, resume được, chính sách trùng/thiếu rõ |
| **Retry/failure test** | Timeout, 429, 503, upstream chậm, request lặp | Backoff hoạt động, tránh nhân tải, không tạo đơn trùng |
| **Security/abuse test** | Truy vấn rộng, payload giải nén lớn, đổi tenant/cursor | Giới hạn tài nguyên và phân quyền có hiệu lực |
| **Export/import test** | Hàng trăm nghìn đến hàng triệu bản ghi | Job theo dõi được, kết quả đủ, checksum/đối soát hợp lệ |

Khi chạy load test, cần ghi rõ **mô hình phát tải**: số client ảo cố định hay tốc độ request cố định. Với số client cố định, RPS có thể giảm khi server chậm; nếu chỉ nhìn RPS thấp, dễ kết luận sai rằng hệ thống chịu ít tải. Nên quan sát đồng thời tốc độ yêu cầu phát ra, số hoàn tất, hàng đợi và độ trễ.

### 13.1. Một số test biên cụ thể

~~~text
Danh sách:
- pageSize=1: trả đúng tối đa 1 item.
- pageSize=100: trả tối đa 100 item, cursor có thể dùng tiếp.
- pageSize=101: lỗi tham số theo hợp đồng.
- Truy vấn khớp 0 item: mảng items rỗng, không nhầm với lỗi.
- Truy vấn khớp 1.000.000 item: không tạo một response khổng lồ.

Body:
- 1 MiB trừ 1 byte: xử lý theo schema và giới hạn tương ứng.
- 1 MiB cộng 1 byte: phản hồi 413 theo quy tắc đo body đã định nghĩa.
- Body nén nhỏ nhưng giải nén vượt 1 MiB: vẫn bị từ chối.

Tải:
- 350 RPS duy trì ở workload hợp đồng: theo dõi latency, CPU, DB, 5xx.
- Burst 500 RPS trong 5 giây: quan sát quota, queue, hồi phục.
- 10% yêu cầu lỗi tạm thời có một retry: kiểm tra backoff và idempotency.
- Downstream giảm năng lực: API phải giới hạn tải, báo lỗi rõ hoặc xếp job.
~~~

Với test **gần giới hạn byte**, cần dựng body bằng bộ tạo payload đo **byte UTF-8 thực tế sau serialize**, không ước lượng bằng số ký tự. Hệ thống có thể trả 413 trước khi đọc hết body; test không nên đòi server luôn trả chi tiết JSON lỗi ở trường hợp này.

## 14. Bài tập tình huống: báo cáo yêu cầu tích hợp

**Bối cảnh:** Một đối tác bán lẻ muốn đồng bộ danh sách sản phẩm và đơn hàng với nền tảng tập trung. Họ có **2.000 cửa hàng**. Mỗi cửa hàng tạo trung bình **400 đơn/ngày**; hệ thống gửi đơn trong vòng 5 phút kể từ khi tạo. Mỗi đơn JSON khoảng **3 KiB**, nhưng đơn lớn có thể đạt **18 KiB**. Mỗi đêm đối tác muốn xuất toàn bộ danh mục **3 triệu sản phẩm**.

### 14.1. Xác định những số đầu tiên

~~~text
Đơn/ngày = 2.000 cửa hàng × 400 đơn
         = 800.000 đơn/ngày

Nếu một đơn tương ứng một HTTP request:
RPS trung bình 24 giờ ≈ 800.000 / 86.400
                       ≈ 9,26 RPS
~~~

**9,26 RPS** chỉ là trung bình. Chưa thể suy ra đỉnh vì thiếu dữ liệu phân bố theo giờ, thời điểm khuyến mại và cơ chế gom lô. Ràng buộc “gửi trong vòng 5 phút” là **độ trễ đồng bộ mong muốn**, không phải thông tin đủ để suy ra RPS tức thời.

Nếu một trang danh mục chứa 100 sản phẩm, toàn bộ 3 triệu sản phẩm lý tưởng cần:

~~~text
3.000.000 / 100 = 30.000 trang
~~~

30.000 request mỗi đêm có thể làm được hoặc không, tùy latency, giới hạn quota, tổng dung lượng và cửa sổ hoàn thành. Không thể quyết định chỉ từ số trang. Hợp đồng nên xem xét **xuất tệp bất đồng bộ** hoặc **đồng bộ tăng dần**, nhất là khi phần lớn sản phẩm không thay đổi mỗi ngày.

### 14.2. Đề bài cho người thiết kế

Hãy lập **bảng một trang** gồm quy mô kết quả, kích thước điển hình/p99, tải trung bình/đỉnh, tần suất đồng bộ, độ trễ mục tiêu, batch/pageSize, quota, retry, lỗi, xuất dữ liệu, phân quyền và tiêu chí kiểm thử. Trong bảng, **phân biệt số đã biết với số cần đo thêm**.

Một số câu hỏi phải trở lại hỏi nghiệp vụ và vận hành:

- 400 đơn/cửa hàng/ngày phân bố đều hay tập trung trong vài giờ?
- Có các đợt khuyến mại khiến một cửa hàng tăng gấp 50 lần đơn bình thường không?
- 18 KiB là giá trị cực đại được đảm bảo hay chỉ là mẫu lớn nhất từng thấy?
- Trong 3 triệu sản phẩm, bao nhiêu phần trăm thay đổi mỗi ngày?
- Đồng bộ 5 phút là từ lúc tạo đơn đến lúc **đối tác nhận HTTP 202**, hay đến lúc hệ thống đích **xử lý xong và truy vấn được**?
- Khi lỗi đường truyền, đối tác có cơ chế phát lại và đối soát để không mất/không trùng đơn không?

Những câu hỏi này ảnh hưởng trực tiếp tới độ tin cậy và phạm vi hợp đồng API. **Không nên chốt RPS, payload limit hay deadline công việc khi các số then chốt còn là giả định chưa xác nhận.**

## 15. Checklist chốt hợp đồng với bên tích hợp

Trước khi duyệt thiết kế một API, xác nhận lần lượt:

1. **Mỗi thao tác có đơn vị công việc rõ ràng:** request, bản ghi, sự kiện hay job.
2. **Có quy mô dữ liệu tổng và quy mô kết quả:** tổng bản ghi, dữ liệu khớp bộ lọc, số bản ghi tối đa mỗi response, tăng trưởng.
3. **Có giới hạn dữ liệu cụ thể:** byte request/response, số phần tử, độ dài trường, định dạng tệp, nén và giải nén.
4. **Có profile tải theo thời gian:** RPS trung bình, sustained peak, burst, thời điểm tập trung và phân bổ tenant.
5. **Có xét fan-out/retry:** số cuộc gọi downstream, khả năng ghi trùng, idempotency và retry budget.
6. **Có thiết kế cho tập lớn:** cursor, batch, đồng bộ tăng dần, export/import bất đồng bộ nếu cần.
7. **Có cách kiểm soát khi vượt năng lực:** 413, 429, 503, timeout, Retry-After, backpressure và giới hạn queue.
8. **Có chỉ tiêu đo và cửa sổ tính:** latency p50/p95/p99, throughput hoàn tất, lỗi, backlog và mục tiêu SLO.
9. **Có kiểm soát an toàn dữ liệu:** phân quyền theo tenant, giới hạn export, chống truy vấn nặng, log phù hợp.
10. **Có kế hoạch thử tải và vận hành:** dữ liệu đại diện, test ranh giới, spike/soak, sự cố downstream và theo dõi tăng trưởng.
11. **Có chủ sở hữu giả định:** ai chịu trách nhiệm cung cấp số liệu còn thiếu, khi nào xác nhận và điều kiện cần cập nhật hợp đồng.
12. **Có cơ chế thay đổi giới hạn:** thông báo, version/compatibility và hướng dẫn migration nếu pageSize, quota hoặc payload limit thay đổi.

## 16. Ghi nhớ

- **Quy mô kết quả, kích thước payload và đặc điểm tải là ba chiều độc lập**; phải đo và thỏa thuận cả ba.
- **Trung bình/ngày không đại diện cho tải đỉnh**; xét sustained peak, burst, tập trung theo tenant, fan-out và retry.
- **Phân trang chỉ giới hạn số bản ghi/lần**, còn kích thước response phụ thuộc kích thước từng bản ghi và metadata; vì vậy cần cả giới hạn phần tử lẫn giới hạn byte.
- **Số RPS chưa đủ để sizing**: kết hợp kích thước payload, latency trung bình, độ trễ đuôi, số request đồng thời, truy vấn database và các dịch vụ phụ thuộc.
- **Giới hạn phải trở thành điều khoản có thể kiểm thử**: pageSize/batch, body size, quota, hành vi khi vượt ngưỡng, timeout, SLO, retry và độ tin cậy dữ liệu.
- **Tập dữ liệu rất lớn** thường cần đồng bộ tăng dần, phân trang có khả năng tiếp tục hoặc job xuất bất đồng bộ thay cho một response vô hạn.
- **Bảo mật và hiệu năng đi cùng quy mô**: giới hạn truy vấn, phân quyền theo tenant, kiểm soát export và bảo vệ tài nguyên khi nhận payload lớn.

Thiết kế API phù hợp nhu cầu tích hợp bắt đầu từ việc **định lượng điều hệ thống phải trao đổi và nhịp mà nó phải chịu**, sau đó mới lựa chọn mô hình request-response, phân trang, giới hạn và cơ chế vận hành. Khi các giả định được ghi thành hợp đồng rõ ràng, các bên có thể kiểm chứng năng lực thực tế và phát triển API mà không bất ngờ phá vỡ khả năng tương thích.
