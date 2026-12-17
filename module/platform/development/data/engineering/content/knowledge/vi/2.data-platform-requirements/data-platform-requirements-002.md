# Xác định khối lượng, tốc độ phát sinh và đặc điểm dữ liệu nguồn

Trước khi chọn kho dữ liệu, lakehouse, cơ chế nạp theo lô hay xử lý thời gian thực, Data Engineer cần biết hệ thống sẽ nhận loại dữ liệu nào, bao nhiêu và theo nhịp nào. Câu “nguồn có 100 triệu dòng” chưa đủ để thiết kế: các dòng có thể rất nhỏ hoặc rất lớn, chỉ đọc một lần hoặc liên tục thay đổi, phân bố đều hoặc dồn vào vài phút cao điểm.

Việc khảo sát nguồn biến những mô tả chung thành dữ kiện thiết kế. Kết quả được dùng để chọn cách thu thập, tổ chức lưu trữ, điều phối, kiểm tra chất lượng và vận hành. Các công cụ như dbt hay Spark chỉ được lựa chọn hợp lý khi đầu vào, quy mô và đặc tính thay đổi đã được làm rõ.

## 1. Kết quả cần đạt sau bài học

Sau bài học, bạn có thể:

- Phân biệt kích thước dữ liệu đang tồn tại, lượng dữ liệu phát sinh và lượng công việc thực tế phải xử lý.
- Quy đổi giữa bản ghi/ngày, bản ghi/giây và byte/giây với đơn vị nhất quán.
- Mô tả tốc độ trung bình, đỉnh, thời gian duy trì đỉnh và mức tồn đọng.
- Nhận diện ảnh hưởng của schema, khóa, phân bố, cập nhật, xóa và thời gian sự kiện.
- Lập một hồ sơ nguồn dữ liệu có số liệu, giả định và điểm còn chưa biết.
- Dùng hồ sơ đó làm đầu vào cho ước lượng năng lực, thay vì coi ước lượng là cam kết hiệu năng.

## 2. Đặt ranh giới đo trước khi thu thập con số

### 2.1. Một dữ liệu có nhiều kích thước khác nhau

Một đơn hàng có thể tồn tại dưới dạng dòng trong cơ sở dữ liệu, thông điệp CDC, JSON gửi qua mạng, dữ liệu nén trong lớp gốc và nhiều dòng ở bảng phân tích. Các kích thước này không bằng nhau.

| Ranh giới | Đại lượng cần biết | Ví dụ yếu tố làm thay đổi kích thước |
|---|---|---|
| Hệ thống vận hành | Số dòng, dung lượng bảng và chỉ mục | Cấu trúc lưu trữ, chỉ mục, lịch sử phiên bản |
| Giao diện xuất hoặc API | Dữ liệu thực sự được trả về | Trường bao bọc, phân trang, định dạng chữ |
| Luồng thay đổi | Số sự kiện và số byte sự kiện | Ảnh trước/sau, khóa, metadata và thao tác xóa |
| Đường truyền | Byte truyền và tốc độ truyền | Định dạng, nén, thông tin giao thức |
| Lớp lưu trữ nền tảng | Dữ liệu lưu theo thời hạn quy định | Nén, số bản sao, lịch sử, metadata |
| Lớp xử lý | Dữ liệu đọc, ghi và trao đổi giữa tác vụ | Phép join, shuffle, sort và trạng thái |
| Lớp phục vụ | Số bảng, kích thước và nhu cầu truy vấn | Mô hình dữ liệu, tổng hợp, lịch sử và chỉ mục |

Một số đo cần đi kèm đối tượng, đơn vị, ranh giới và thời điểm. Chẳng hạn: “Trong 7 ngày quan sát, lớp sự kiện đã giải mã nhận trung bình 24 triệu sự kiện/ngày, kích thước payload trung bình 900 byte/sự kiện”. Phát biểu này rõ hơn “nguồn tạo 24 GB/ngày”.

### 2.2. Không dùng số thực thể thay cho số thay đổi

Một bảng có 10 triệu đơn hàng đang tồn tại có thể phát sinh hàng chục triệu sự kiện cập nhật trong ngày. Một đơn đi qua các trạng thái đặt, thanh toán, giao và hủy có thể tạo nhiều thay đổi. Nếu nguồn phát lại hoặc gửi bản sao, số thông điệp nhận còn lớn hơn số thay đổi nghiệp vụ duy nhất.

Cần tách ít nhất:

- Số thực thể hoặc khóa khác nhau đang tồn tại.
- Số thao tác thêm, cập nhật và xóa trong một khoảng thời gian.
- Số sự kiện gửi ra và số sự kiện thực tế nhận được.
- Số sự kiện duy nhất sau chống trùng.
- Số dòng đầu ra sau biến đổi.

Không thể lấy số đơn hàng mới mỗi ngày để ước lượng lưu lượng CDC nếu chưa biết tỷ lệ cập nhật và cách nguồn biểu diễn mỗi thay đổi.

## 3. Xác định khối lượng dữ liệu

### 3.1. Tách dữ liệu lịch sử khỏi dữ liệu phát sinh

**Dữ liệu lịch sử ban đầu** là phạm vi cần nạp khi triển khai hoặc khi xây lại hệ thống. **Dữ liệu tăng thêm** là lượng cần tiếp nhận sau đó. Hai bài toán có thể cần cách đọc và tài nguyên khác nhau.

Ví dụ, một nguồn có 4 TB dữ liệu lịch sử nhưng chỉ tăng 8 GB/ngày. Một pipeline đáp ứng tốt 8 GB/ngày chưa chắc nạp được 4 TB trong thời hạn triển khai. Ngược lại, cấu hình lớn dành cho nạp ban đầu có thể dư thừa cho vận hành thường ngày.

Cần ghi rõ:

1. Lịch sử cần lấy từ thời điểm nào và có còn truy cập được không?
2. Nạp ban đầu có thể chạy trong bao lâu và ở khung giờ nào?
3. Trong lúc đọc lịch sử, thay đổi mới có tiếp tục phát sinh không?
4. Làm thế nào để kết nối ảnh chụp ban đầu với tiến độ thay đổi mà không bỏ sót hoặc cộng lặp?
5. Có cần nạp lại toàn bộ khi nguồn thay đổi cấu trúc không?

### 3.2. Kích thước bản ghi cần xem cả phân bố

Kích thước trung bình hữu ích để tính tổng, nhưng không đủ để cấu hình giới hạn thông điệp, bộ nhớ hoặc xử lý lỗi. Cần xem các phân vị và giá trị lớn bất thường.

Ví dụ, phần lớn sự kiện nhỏ nhưng một số sự kiện chứa danh sách hàng nghìn sản phẩm. Một giới hạn thông điệp chỉ dựa trên trung bình có thể làm các sự kiện lớn bị từ chối. Nếu phần bị từ chối chỉ chiếm ít số lượng nhưng nhiều giá trị nghiệp vụ, tỷ lệ thành công theo số dòng còn có thể gây hiểu lầm.

Khi ước lượng tổng dung lượng, cần dùng trung bình có trọng số phù hợp hoặc đo trực tiếp tổng byte trên một tập đại diện. Không lấy P95 của kích thước rồi gọi đó là kích thước trung bình.

### 3.3. Công thức cơ bản và đơn vị

Với một khoảng thời gian có `N` sự kiện và kích thước trung bình `s` byte/sự kiện:

```text
Dung lượng logic xấp xỉ = N × s
```

Các đơn vị thường gặp:

- `1 GB = 1.000.000.000 byte` theo hệ thập phân.
- `1 GiB = 1.073.741.824 byte` theo hệ nhị phân.
- `1 byte = 8 bit`.
- `MB/s` và `Mb/s` khác nhau: chữ `B` là byte, chữ `b` là bit.

Trong bài này, GB và MB dùng hệ thập phân. Nếu một công cụ hiển thị đơn vị nhị phân, phải quy đổi trước khi so sánh. Không nên coi chênh lệch do đơn vị là dữ liệu bị mất hoặc phép nén đã thay đổi.

### 3.4. Dung lượng lưu giữ phụ thuộc nhiều hơn dữ liệu một ngày

Một mô hình ước lượng đơn giản cho dữ liệu thêm nối tiếp, có tốc độ ổn định:

```text
Dung lượng payload được giữ
≈ byte payload/ngày
  × số ngày lưu
  × hệ số kích thước sau nén
  × số bản sao đầy đủ
```

Hệ số kích thước sau nén bằng 0,4 nghĩa là dữ liệu sau nén có kích thước bằng 40% trước nén. Cần nói rõ quy ước này vì cụm “tỷ lệ nén 2,5 lần” có cách biểu diễn khác.

Công thức chưa tự bao gồm metadata, chỉ mục, log, checkpoint, bản sao lưu, dữ liệu trung gian, lịch sử phiên bản hay vùng trống dự phòng. Với bảng cập nhật tại chỗ hoặc có lịch sử phiên bản, phải dùng mô hình phù hợp hơn thay vì nhân đơn giản số byte tăng thêm với thời hạn lưu.

Tỷ lệ nén cần được đo trên dữ liệu và định dạng đại diện. Dữ liệu chữ lặp lại, dữ liệu đã nén và dữ liệu mã hóa có thể cho kết quả khác nhau.

## 4. Xác định tốc độ phát sinh và nhịp đến

### 4.1. Tốc độ trung bình chỉ là một phần

Với `N` sự kiện trong `T` giây:

```text
Tốc độ trung bình = N / T          sự kiện/giây
Tốc độ byte trung bình = tổng byte / T
```

Một ngày có 86.400 giây. Nguồn tạo 24 triệu sự kiện/ngày có tốc độ trung bình:

```text
24.000.000 / 86.400 ≈ 277,78 sự kiện/giây
```

Tuy nhiên, cùng tổng ngày đó có thể đến đều, tập trung trong giờ làm việc hoặc bùng lên vào vài đợt chiến dịch. Thiết kế chỉ theo trung bình có thể bị tồn đọng ngay lúc người dùng cần dữ liệu nhất.

### 4.2. Đỉnh phải đi kèm cửa sổ và thời gian duy trì

“Đỉnh 3.000 sự kiện/giây” cần được làm rõ:

- Đo trong cửa sổ 1 giây, 1 phút hay 5 phút?
- Mức đó xuất hiện một lần hay lặp lại thường xuyên?
- Duy trì trong 2 giây hay 10 phút?
- Có đi kèm tăng kích thước sự kiện không?
- Được đo tại nơi phát sinh hay tại nơi nền tảng nhận dữ liệu?

Đỉnh đo trong cửa sổ dài có thể che mất các đợt dồn ngắn hơn. Trung bình 3.000 sự kiện/giây trong một phút không có nghĩa mỗi giây đều là 3.000. Hàng đợi và đích ghi phải chịu được nhịp đến thực tế trong giới hạn đã thiết kế.

### 4.3. Tốc độ nguồn và tốc độ nhận có thể khác nhau

Nguồn có thể phát sinh đều nhưng gom gửi mỗi 5 phút. Khi mạng phục hồi, một lượng dữ liệu đã tồn đọng có thể được đẩy nhanh hơn nhiều so với tốc độ phát sinh bình thường. API phân trang cũng có thể trả dữ liệu thành từng đợt.

Cần quan sát cả hai:

```mermaid
flowchart LR
    A[Phát sinh nghiệp vụ] --> B[Bộ đệm hoặc lịch xuất nguồn]
    B --> C[Đường truyền]
    C --> D[Nền tảng tiếp nhận]
    D --> E[Xử lý và phục vụ]
```

Nếu chỉ đo tốc độ nhận, có thể nhầm một đợt phát lại thành tăng trưởng nghiệp vụ. Nếu chỉ đo tốc độ phát sinh, có thể bỏ qua áp lực khi nhận dữ liệu dồn.

### 4.4. Tốc độ phục vụ cần tính khả năng bắt kịp

Gọi `λ` là tốc độ đến và `μ` là tốc độ xử lý hiệu dụng, cùng đơn vị sự kiện/giây. Trong mô hình đơn giản với các tốc độ không đổi:

```text
Nếu λ > μ:
  Mức tăng tồn đọng mỗi giây = λ - μ

Nếu μ > λ và đang có B sự kiện tồn đọng:
  Thời gian bắt kịp ≈ B / (μ - λ)
```

Mẫu số khi bắt kịp là năng lực còn lại sau khi phục vụ dữ liệu mới, không phải toàn bộ `μ`. Dữ liệu mới vẫn đến trong lúc hệ thống đang xử lý tồn đọng.

Đây là mô hình xấp xỉ. Tốc độ thực có thể thay đổi theo kích thước sự kiện, loại phép tính, phân bố khóa, giới hạn đích ghi hoặc thời gian commit. Nếu `μ ≤ λ` trong thời gian dài, tồn đọng không tự được giải quyết bằng cách đợi thêm.

### 4.5. Tốc độ sự kiện không thay thế được tốc độ byte

Hai nguồn cùng 1.000 sự kiện/giây nhưng kích thước trung bình 500 byte và 50.000 byte tạo ra lượng byte khác nhau 100 lần. Ngược lại, cùng số MB/s, nguồn có rất nhiều bản ghi nhỏ có thể chịu chi phí xử lý theo bản ghi lớn hơn.

Vì vậy nên theo dõi đồng thời số sự kiện/giây, byte/giây, kích thước phân bố và tốc độ xử lý hiệu dụng. Khi có phép join hoặc tổng hợp nặng, lượng CPU và trạng thái có thể không tỷ lệ tuyến tính với byte đầu vào.

## 5. Những đặc điểm dữ liệu quyết định thiết kế

### 5.1. Cấu trúc và schema

Cần xác định dữ liệu là bảng có schema rõ, JSON lồng nhau, nhật ký chữ, tệp nhị phân hay kết hợp nhiều dạng. Với mỗi dạng, cần biết kiểu dữ liệu, cấu trúc lồng, trường có thể vắng mặt, cách biểu diễn null và quy tắc phiên bản.

Một cột chứa số dưới dạng chữ có thể có dấu phân tách, đơn vị và ký hiệu không thống nhất. Hai trường đều có kiểu số nhưng dùng đồng và nghìn đồng cũng không tương đương. Schema mô tả cấu trúc cần đi cùng định nghĩa ngữ nghĩa.

Các thay đổi cần khảo sát gồm thêm hoặc xóa trường, đổi kiểu, đổi tên, thay đơn vị, thay ý nghĩa hoặc đổi cách biểu diễn trạng thái. Chỉ kiểm tra tên và kiểu trường sẽ không phát hiện hết thay đổi nghiệp vụ.

### 5.2. Khóa, mức chi tiết và tính duy nhất

Cần trả lời một bản ghi đại diện cho điều gì: khách hàng, đơn hàng, dòng hàng, phiên bản đơn hay một sự kiện thay đổi? Sau đó xác định khóa và phạm vi duy nhất.

Ví dụ, `order_id` có thể chỉ duy nhất trong từng cửa hàng. Nếu nền tảng gộp nhiều cửa hàng, khóa thực tế có thể là `(store_id, order_id)`. Nếu mỗi đơn có nhiều phiên bản, cần thêm số thứ tự hoặc thông tin đủ để xác định phiên bản.

Khóa không đầy đủ có thể gây ghi đè dữ liệu; thiếu kiểm tra mức chi tiết có thể làm join nhân số lượng và giá trị. Đây là vấn đề thiết kế mô hình, không phải lỗi có thể giải quyết chỉ bằng tăng tài nguyên.

### 5.3. Thêm, sửa, xóa và khả năng truy xuất lịch sử

Một nguồn chỉ thêm mới dễ xử lý khác với nguồn sửa và xóa thường xuyên. Cần biết:

- Thay đổi có được cung cấp qua CDC hoặc nhật ký không?
- Có trường `updated_at` đáng tin và được đánh chỉ mục phù hợp không?
- Có cập nhật nào không làm thay đổi trường mốc đó không?
- Thao tác xóa có tín hiệu riêng, cờ xóa hay chỉ biến mất khỏi ảnh chụp?
- Có thể truy xuất phiên bản trước hay chỉ thấy giá trị hiện tại?
- Nhật ký hoặc API giữ lịch sử bao lâu và có thể đọc lại từ mốc nào?

Dùng `updated_at > mốc_đã_đọc` có thể bỏ sót khi nhiều dòng cùng timestamp hoặc thời điểm được cập nhật không phản ánh thứ tự commit. Cần xem xét cơ chế tiến độ phù hợp, vùng đọc chồng có chống trùng, khóa bổ sung hoặc giao diện thay đổi của nguồn. Không nên mặc định một công thức truy vấn áp dụng đúng cho mọi hệ quản trị.

Một ảnh chụp mới không chứa một dòng chưa tự chứng minh dòng đó đã bị xóa nếu ảnh chụp bị thiếu. Cần phân biệt xóa thật với xuất dữ liệu không hoàn chỉnh.

### 5.4. Phân bố khóa, cardinality và điểm nóng

**Cardinality** là số giá trị khác nhau của một thuộc tính trong phạm vi xét. **Skew — lệch phân bố** là tình trạng một số giá trị xuất hiện nhiều hơn đáng kể các giá trị khác.

Nếu 40% sự kiện thuộc một tài khoản lớn, chia xử lý theo `account_id` có thể tạo một phân vùng rất nặng. Tăng số worker không tự chia nhỏ công việc của khóa nóng nếu phép tính yêu cầu xử lý cùng khóa ở một nơi.

Ngược lại, tạo một phân vùng lưu trữ riêng cho mỗi định danh có cardinality rất cao có thể làm phát sinh nhiều phân vùng hoặc tệp nhỏ. Cần khảo sát phân bố, cách truy vấn và giới hạn nền tảng trước khi chọn khóa phân vùng, khóa liên kết hay chiến lược xử lý trạng thái.

### 5.5. Các mốc thời gian

Ít nhất nên phân biệt:

- Thời điểm nghiệp vụ xảy ra.
- Thời điểm nguồn ghi nhận hoặc commit, nếu được cung cấp.
- Thời điểm bản ghi được xuất hoặc phát ra.
- Thời điểm nền tảng nhận được.
- Thời điểm kết quả được công bố.

Cần ghi múi giờ, độ chính xác, khả năng lệch đồng hồ và quy tắc chuyển ngày. Thời gian sự kiện có thể đến không theo thứ tự. Một timestamp mới nhất cũng có thể đến từ đồng hồ sai, nên không được dùng tùy tiện như bằng chứng nguồn đã đầy đủ.

Độ trễ đến nguồn cần được xem theo phân bố và các đợt bất thường. Dữ liệu đến trễ ảnh hưởng khoảng đọc lại, cách chốt báo cáo và thời gian giữ trạng thái trong xử lý luồng.

### 5.6. Chất lượng và mức nhạy cảm

Khảo sát các tỷ lệ thiếu trường, trùng khóa, sai kiểu, vi phạm miền giá trị và không khớp khi đối soát. Các tỷ lệ cần đi kèm phạm vi thời gian và mẫu số. Dữ liệu lỗi theo mùa vụ hoặc theo một nhóm khách hàng có thể bị che trong tỷ lệ toàn cục.

Đồng thời cần phân loại dữ liệu để quyết định trường nào được thu thập, ai được đọc và giữ trong bao lâu. Hồ sơ nguồn không cần sao chép dữ liệu cá nhân thật để minh họa. Có thể dùng thống kê, định danh giả hoặc mẫu đã được xử lý phù hợp theo chính sách của tổ chức.

Việc cần giữ dữ liệu để nạp bù phải được cân đối với giới hạn lưu giữ và quyền sử dụng. Không nên mặc định lưu mọi bản sao vô thời hạn để thuận tiện điều tra.

### 5.7. Giới hạn giao diện và ảnh hưởng tới nguồn

Một nguồn có thể giới hạn số yêu cầu API, số bản ghi mỗi trang, khoảng truy vấn, số kết nối hoặc mức tải được phép. Tốc độ mà hệ thống đích xử lý được không có nghĩa nguồn có thể cung cấp ở tốc độ đó.

Với cơ sở dữ liệu vận hành, một truy vấn đếm toàn bảng hoặc quét nhiều cột có thể ảnh hưởng ứng dụng. Nên thống nhất cách khảo sát với chủ sở hữu nguồn, ưu tiên thống kê sẵn có, metric, bản sao đọc hoặc mẫu đại diện khi phù hợp. Các nguồn phải ghi giới hạn và cửa sổ được phép truy cập rõ ràng.

## 6. Thu thập bằng chứng thay vì dựa vào một mẫu thuận tiện

### 6.1. Kết hợp nhiều nguồn số liệu

Có thể sử dụng thống kê của hệ thống nguồn, metric vận hành, tổng byte của tệp, metadata của luồng sự kiện, báo cáo nghiệp vụ và phép đo trên mẫu. Mỗi nguồn có giới hạn:

| Bằng chứng | Hữu ích cho | Giới hạn cần ghi |
|---|---|---|
| Thống kê bảng | Quy mô hiện tại và phân bố cơ bản | Có thể là ước lượng hoặc chưa được cập nhật |
| Metric xuất/nhận | Nhịp đến, lưu lượng, lỗi | Chỉ phản ánh ranh giới được đo |
| Tệp đã giao | Dung lượng và cấu trúc thực tế | Có thể đã nén hoặc chứa phần dữ liệu được chọn |
| Mẫu bản ghi | Kích thước, schema, null và trường hợp lỗi | Dễ bỏ sót đuôi phân bố và khóa nóng |
| Số đối soát nghiệp vụ | Tính đầy đủ theo phạm vi | Phải cùng định nghĩa, thời điểm và tập đối tượng |

Không được so số dòng nguồn tại 12:00 với bảng đích chốt 11:00 rồi kết luận thiếu dữ liệu mà chưa xét chênh lệch thời điểm.

### 6.2. Khoảng quan sát phải bao phủ nhịp nghiệp vụ

Một ngày làm việc bình thường có thể không đại diện cho cuối tháng, ngày nghỉ hoặc chiến dịch lớn. Khoảng quan sát cần dựa trên chu kỳ của nguồn. Nếu chưa có dữ liệu cao điểm, cần ghi đó là khoảng trống và xây kịch bản tải có lý do.

Mẫu ngẫu nhiên hữu ích nhưng chưa đủ cho mọi câu hỏi. Có thể cần thêm mẫu theo nhóm, theo giờ, theo loại sự kiện và các trường hợp kích thước lớn. Khi dùng mẫu không đồng đều để ước lượng tổng, phải biết cách áp trọng số; không lấy trung bình các nhóm có quy mô khác nhau một cách tùy tiện.

### 6.3. Phân loại mức chắc chắn

Một hồ sơ nguồn nên phân biệt:

- **Đã đo:** có vị trí đo, kỳ quan sát và cách tính.
- **Được chủ sở hữu xác nhận:** có người và phạm vi xác nhận nhưng có thể chưa đo độc lập.
- **Ước lượng:** suy từ mẫu hoặc công thức, có giả định.
- **Chưa biết:** cần khảo sát hoặc kiểm chứng thêm.

Ví dụ, “đỉnh 5.000 sự kiện/giây do chủ nguồn dự báo cho chiến dịch” có vai trò khác “đã đo 5.000 sự kiện/giây liên tục 10 phút”. Cả hai đều hữu ích nếu được ghi đúng bản chất.

## 7. Chuyển hồ sơ nguồn thành yêu cầu nền tảng

Các dữ kiện cần dẫn tới hệ quả thiết kế cụ thể:

| Dữ kiện nguồn | Hệ quả cần đánh giá |
|---|---|
| Lịch sử lớn, dữ liệu mới ít | Tách kế hoạch nạp ban đầu khỏi cấu hình thường xuyên |
| Đỉnh cao nhưng ngắn | Khả năng đệm, giới hạn tồn đọng và thời gian bắt kịp |
| Đỉnh kéo dài gần năng lực xử lý | Năng lực bền vững, mở rộng và mức phục vụ trong cao điểm |
| Nhiều cập nhật hoặc xóa | Cơ chế hợp nhất, lịch sử, tín hiệu xóa và tái xử lý |
| Sự kiện lớn hoặc schema lồng sâu | Giới hạn thông điệp, bộ nhớ và cách chuẩn hóa |
| Khóa lệch mạnh | Phân vùng xử lý, chia tải và chiến lược với khóa nóng |
| Dữ liệu đến trễ | Khoảng đọc lại, trạng thái, watermark hoặc chính sách điều chỉnh |
| Nguồn có thời hạn log ngắn | Tần suất nạp, cảnh báo tiến độ và kế hoạch khi vượt thời hạn |
| Giới hạn truy cập nguồn chặt | Tối ưu đọc tăng dần và điều phối với chủ nguồn |
| Dữ liệu nhạy cảm | Giảm trường thu thập, quyền truy cập và thực thi lưu giữ |

Không có hệ số dự phòng chung phù hợp mọi nguồn. Khoảng dự phòng phải dựa trên tăng trưởng, biến động, mục tiêu phục hồi và khả năng mở rộng. Tăng tài nguyên không thay thế việc giải quyết khóa nóng hoặc một đích ghi có giới hạn cố định.

## 8. Bài tập định lượng: hồ sơ một nguồn sự kiện

### 8.1. Dữ kiện

Một nguồn phát sự kiện thay đổi đơn hàng trong một tình huống học tập giả định. Không có dữ liệu cá nhân thật trong đề.

- Tổng lượng: **24.000.000 sự kiện/ngày**.
- Payload đã giải mã có kích thước trung bình **900 byte/sự kiện**.
- Để ước lượng đường truyền, giả sử tổng byte ở ranh giới đo trung bình là **1.000 byte/sự kiện**, gồm payload và phần thông tin bổ sung được tính trong mô hình này.
- Tốc độ đỉnh: **3.000 sự kiện/giây**, duy trì **10 phút**.
- Trong khoảng đỉnh, năng lực xử lý hiệu dụng không đổi là **2.000 sự kiện/giây**. Trước đỉnh không có tồn đọng.
- Sau đỉnh, tốc độ đến giữ ở **500 sự kiện/giây** đủ lâu để hệ thống bắt kịp; năng lực xử lý vẫn là 2.000 sự kiện/giây.
- Lớp dữ liệu gốc giữ payload của mọi sự kiện theo kiểu thêm nối tiếp trong **14 ngày**. Giả sử khối lượng mỗi ngày như nhau.
- Hệ số kích thước payload sau nén là **0,4**. Có **3 bản sao đầy đủ** với cùng mức nén.
- Ước lượng lưu trữ trong đề chỉ tính payload, chưa gồm metadata, chỉ mục, checkpoint, log, bản sao lưu và vùng trống dự phòng.
- Khi dự báo tăng 50% số sự kiện, giả sử kích thước và hình dạng phân bố tốc độ theo thời gian giữ nguyên. Đây là giả định để tính, chưa phải dự báo đã kiểm chứng.

Khối lượng ngày mô tả tổng ngày. Dữ kiện đỉnh và sau đỉnh chỉ mô tả các khoảng liên quan trong ngày đó; không giả định cả ngày đều duy trì tốc độ 500 sự kiện/giây.

### 8.2. Yêu cầu tự làm

1. Tính tốc độ sự kiện trung bình ngày.
2. Tính dung lượng payload/ngày và dung lượng tại ranh giới đường truyền/ngày.
3. Tính tốc độ byte đường truyền ở mức đỉnh, theo MB/s và Mb/s.
4. Tính số sự kiện tồn đọng cuối đỉnh và thời gian bắt kịp sau đỉnh.
5. Tính dung lượng payload lưu giữ theo giả định nén và ba bản sao.
6. Khi số sự kiện tăng 50%, tính tốc độ trung bình và đỉnh theo giả định của đề. Năng lực 2.000 sự kiện/giây có còn đủ theo kịp ngay trong đỉnh không?
7. Nêu ít nhất bốn điều còn thiếu trước khi dùng các kết quả để chọn cấu hình sản xuất.

Hãy hoàn thành phép tính và ghi đơn vị trước khi đọc phần đối chiếu.

### 8.3. Phần tự đối chiếu

**1. Tốc độ trung bình ngày:**

```text
24.000.000 / 86.400 ≈ 277,78 sự kiện/giây
```

Không được dùng 277,78 làm đại diện cho đỉnh 3.000 sự kiện/giây.

**2. Dung lượng ngày:**

```text
Payload = 24.000.000 × 900
        = 21.600.000.000 byte
        = 21,6 GB/ngày

Tại ranh giới đường truyền = 24.000.000 × 1.000
                          = 24 GB/ngày
```

Hai kết quả đo ở hai ranh giới khác nhau. Chênh lệch không phải dữ liệu bị mất.

**3. Tốc độ byte ở đỉnh:**

```text
3.000 × 1.000 = 3.000.000 byte/giây = 3 MB/s
3 MB/s × 8 = 24 Mb/s
```

Con số này thuộc mô hình ranh giới đo của đề, không phải dung lượng đường truyền cần mua. Còn phải xét biến động, những luồng khác, giới hạn thực tế và dự phòng phù hợp.

**4. Tồn đọng và bắt kịp:**

```text
10 phút = 600 giây
Tồn đọng cuối đỉnh = (3.000 - 2.000) × 600
                  = 600.000 sự kiện

Năng lực còn lại sau đỉnh = 2.000 - 500
                          = 1.500 sự kiện/giây

Thời gian bắt kịp = 600.000 / 1.500
                  = 400 giây
                  = 6 phút 40 giây
```

Lấy `600.000 / 2.000 = 300 giây` sẽ bỏ quên dữ liệu mới vẫn đến. Chưa thể kết luận độ trễ người dùng từ phép tính này nếu chưa biết cách lập lịch, thứ tự xử lý, ghi và phục vụ đầu ra.

**5. Dung lượng payload lưu giữ:**

```text
21,6 × 14 × 0,4 × 3 = 362,88 GB
```

Đây là phần payload theo đúng giả định đề bài. Không được gọi 362,88 GB là tổng dung lượng hạ tầng cần cấp.

**6. Kịch bản tăng 50%:**

```text
Sự kiện/ngày = 24.000.000 × 1,5 = 36.000.000
Trung bình = 36.000.000 / 86.400 ≈ 416,67 sự kiện/giây
Đỉnh = 3.000 × 1,5 = 4.500 sự kiện/giây
```

Năng lực 2.000 sự kiện/giây không đủ theo kịp ngay trong đỉnh 4.500. Tuy nhiên, điều đó chưa tự kết luận hệ thống không đáp ứng nhu cầu: cần biết giới hạn đệm, độ trễ cho phép và khả năng bắt kịp sau đỉnh. Nếu người dùng yêu cầu gần như không có tồn đọng trong đỉnh, năng lực này không đáp ứng điều kiện đó theo mô hình.

**7. Những điểm còn thiếu:**

- Kích thước lớn nhất, phân vị kích thước và mức nén đo trên định dạng thực tế.
- Loại phép biến đổi, chi phí join, phân bố khóa và kích thước trạng thái.
- Cách nhận biết bản sao, cập nhật, xóa và thứ tự phiên bản.
- Độ trễ dữ liệu, mức phục vụ và thời gian phục hồi cần thiết.
- Giới hạn nguồn, đích ghi, thời hạn nhật ký và khả năng đọc lại.
- Các khoản dung lượng ngoài payload và mức dự phòng có cơ sở.
- Kết quả thử tải với trường hợp dữ liệu và sự cố đại diện.

## 9. Mẫu hồ sơ nguồn để bàn giao yêu cầu

Mẫu dưới đây giúp người thiết kế kiến trúc nhìn thấy dữ kiện và khoảng trống. Chỉ ghi các thông tin đã được phép thu thập.

| Mục | Nội dung cần ghi |
|---|---|
| Định danh nguồn và chủ sở hữu | Hệ thống, miền nghiệp vụ, người phối hợp và trách nhiệm |
| Phạm vi dữ liệu | Thực thể, trường cần thu thập và phần bị loại |
| Ranh giới đo | Bảng, payload, thông điệp, tệp hoặc lớp lưu trữ |
| Khối lượng hiện tại | Dòng, thực thể, byte, thời điểm đo và mức ước lượng |
| Lịch sử cần nạp | Khoảng thời gian, dung lượng, thời hạn hoàn tất |
| Phát sinh thường xuyên | Sự kiện và byte theo ngày, giờ hoặc chu kỳ phù hợp |
| Nhịp cao điểm | Cửa sổ đo, mức đỉnh, thời gian duy trì và tần suất |
| Kích thước bản ghi | Trung bình, phân vị, giá trị lớn và cách lấy mẫu |
| Cấu trúc và nghĩa | Schema, đơn vị, mức chi tiết, null và các phiên bản |
| Khóa và phân bố | Khóa duy nhất, cardinality, nhóm nóng hoặc lệch |
| Thay đổi và xóa | Thêm, sửa, xóa, CDC, lịch sử và cơ chế tiến độ |
| Thời gian | Các timestamp, múi giờ, độ chính xác và dữ liệu trễ |
| Giới hạn truy cập | API, kết nối, thời gian đọc, tải nguồn và giới hạn tệp |
| Chất lượng | Kiểm tra, tỷ lệ lỗi, phạm vi đối soát và ngoại lệ |
| Phân loại và lưu giữ | Trường nhạy cảm, quyền, thời hạn và cơ chế thực thi |
| Tăng trưởng | Kịch bản, căn cứ và những giả định có thể thay đổi |
| Bằng chứng | Kỳ quan sát, cách đo, mức chắc chắn và điểm chưa biết |

Hồ sơ cần được cập nhật khi nguồn đổi cấu trúc, có chiến dịch lớn hoặc tốc độ thực khác dự báo. Metric vận hành và lineage giúp kiểm tra dữ liệu nhận được có còn phù hợp với hồ sơ ban đầu hay không. Khi triển khai DataOps, các thay đổi quan trọng của hồ sơ nên đi cùng thay đổi mã, cấu hình hoặc kiểm tra liên quan.

## 10. Câu hỏi tự kiểm tra

- Vì sao số dòng hiện tại trong bảng không cho biết lưu lượng CDC mỗi ngày?
- Nếu đỉnh đo theo cửa sổ 5 phút, điều gì có thể xảy ra trong một giây mà số đo đó không thể hiện?
- Vì sao thời gian bắt kịp phải trừ tốc độ dữ liệu mới đến?
- Tại sao timestamp lớn nhất chưa đủ chứng minh dữ liệu đã đầy đủ?
- Một khóa nóng có thể gây nghẽn dù hệ thống còn nhiều worker như thế nào?
- Những giả định nào cần thay đổi khi từ nguồn chỉ thêm mới chuyển sang nguồn cập nhật và xóa?

Khảo sát nguồn có giá trị khi nối được số liệu với quyết định thiết kế. Một hồ sơ rõ về ranh giới đo, đơn vị, phân bố và mức chắc chắn giúp Data Engineer ước lượng có cơ sở, xây thử đúng kịch bản và phát hiện sớm những điều cần làm rõ trước khi cam kết mức phục vụ.