# Lập bảng ánh xạ dữ liệu nguồn và đích (data mapping)

Hai trường cùng tên chưa chắc cùng nghĩa; hai trường khác tên vẫn có thể biểu diễn cùng thông tin. Khi chuyển dữ liệu giữa hệ thống, nhập dữ liệu từ tệp hoặc tổng hợp báo cáo, BA cần mô tả rõ dữ liệu đích lấy từ đâu, biến đổi như thế nào và điều gì xảy ra khi không thể ánh xạ đúng.

Bài học thuộc chương **Mô hình thông tin** của module Business Analysis. Bạn sẽ lập bảng ánh xạ có thể dùng để trao đổi với nghiệp vụ, thiết kế tích hợp và viết ca nghiệm thu. Ví dụ chính là sự kiện API giao hàng; ví dụ bổ sung là phiếu đề nghị với kiểm tra số tiền, chứng từ và cấp duyệt.

## 1. Data mapping giải quyết vấn đề gì?

Data mapping mô tả sự tương ứng giữa phần tử dữ liệu nguồn và phần tử dữ liệu đích, kèm quy tắc chuyển đổi cần thiết. IBM đặt hoạt động ánh xạ trong quá trình biến đổi dữ liệu: xác định phần tử nguồn tương ứng với phần tử nào trong cấu trúc đích. Xem [IBM: Data Transformation](https://www.ibm.com/think/topics/data-transformation).

Một bảng chỉ có hai cột `tên nguồn → tên đích` thường chưa đủ. Cần giải thích cả nghĩa, kiểu, đơn vị, nhận diện bản ghi, điều kiện chọn, phép tính/tra cứu, dữ liệu thiếu, xung đột và bằng chứng kiểm tra.

Ví dụ:

| Ánh xạ sơ sài | Câu hỏi bị bỏ sót |
|---|---|
| `amount → amount` | Tiền gì, đơn vị gì, đã thanh toán hay đã hoàn, có được âm không? |
| `status → status` | Hai bộ mã có cùng nghĩa và cùng vòng đời không? |
| `created_at → event_time` | Lúc tạo bản ghi, lúc sự kiện xảy ra hay lúc hệ thống nhận? |
| `id → id` | Mã duy nhất trong hệ thống nào, có giữ số 0 đầu không? |

Đầu ra của BA là đặc tả ánh xạ có nghĩa nghiệp vụ và có thể kiểm tra. Nhóm triển khai có thể hiện thực bằng cấu hình, truy vấn, mã chương trình hoặc công cụ tích hợp; không mặc nhiên coi một công cụ tự ghép cột là đã xác nhận đúng nghĩa.

### 1.1. Mapping tên trường khác chuyển đổi kiểu và xử lý nghiệp vụ

Có ba lớp cần tách khi mô tả:

1. **Tương ứng trường:** dữ liệu nào của nguồn đi vào đâu ở đích.
2. **Biến đổi biểu diễn:** đổi kiểu, định dạng thời gian, đơn vị hoặc cấu trúc.
3. **Quy tắc nghiệp vụ và xử lý:** nhận diện trùng, chọn cấp, kiểm tra hạn mức, cập nhật trạng thái hợp lệ.

Tài liệu Microsoft về Copy Activity phân biệt schema mapping và data type mapping; ánh xạ tường minh có thể đổi tên hoặc chọn một phần dữ liệu, trong khi chuyển đổi kiểu là một phần riêng cần xét. Đây là ví dụ công cụ cho sự phân biệt trên, không yêu cầu bài phải dùng Azure. Xem [Microsoft Learn: Schema and data type mapping](https://learn.microsoft.com/en-us/azure/data-factory/copy-activity-schema-and-type-mapping).

Một cột mã trạng thái ánh xạ đúng chưa chứng minh hệ thống xử lý đúng sự kiện đến muộn. Một cột số tiền chuyển thành số nguyên thành công chưa chứng minh giá trị đó là số nguyên dương ngay từ đầu vào; làm tròn trước khi kiểm tra có thể che lỗi.

## 2. Chốt mức chi tiết của bản ghi trước khi ghép cột

### 2.1. “Một dòng là một cái gì?”

Mức chi tiết của bản ghi, thường gọi là grain, xác định một dòng đại diện cho sự vật hoặc sự kiện nào. Đây là câu hỏi đầu tiên trước khi lập mapping trường.

| Tập dữ liệu | Một dòng có thể đại diện cho | Rủi ro nếu hiểu sai |
|---|---|---|
| Đơn hàng | Một đơn | Ghép với nhiều dòng hàng có thể lặp tiền đơn |
| Chi tiết đơn | Một mặt hàng trong đơn | Không thể đếm số dòng như số đơn |
| Yêu cầu hoàn | Một yêu cầu nghiệp vụ | Nhầm bản gửi lại thành yêu cầu mới |
| Lần nhận thông điệp | Một lần tiếp nhận | Không đồng nghĩa mỗi dòng là sự kiện mới |
| Sự kiện giao hàng | Một sự kiện đã nhận diện | Cùng sự kiện có thể được gửi nhiều lần |
| Lượt chờ duyệt | Một khoảng chờ có mốc riêng | Gộp mọi lần chờ thành một mốc bị ghi đè |

Ghi mức chi tiết nguồn và đích trên đầu bảng. Nếu chúng khác nhau, cần mô tả quy tắc tách, gộp hoặc giữ liên kết. Không bắt buộc số dòng nguồn bằng số dòng đích, nhưng phải giải thích được chênh lệch.

### 2.2. Xác định khóa nhận diện và khóa ghép

Cần phân biệt:

- **Nhận diện nghiệp vụ:** làm sao biết hai bản ghi chỉ cùng đối tượng hoặc sự kiện.
- **Khóa ghép dữ liệu:** điều kiện nối nguồn với dữ liệu tham chiếu hoặc bảng khác.
- **Mã do đích sinh:** nhận diện một lần xử lý hoặc bản ghi mới ở đích, không tự chứng minh là nghiệp vụ mới.

Đề API yêu cầu đối soát theo mã vận đơn và mã sự kiện. Với một nguồn đã xác nhận phạm vi mã, cặp này giúp nhận diện sự kiện. Nếu nhiều nguồn dùng mã trùng nhau, cần thêm phạm vi nguồn theo hợp đồng trước khi dùng trên toàn hệ thống.

Không ghép hai người chỉ vì cùng tên, không ghép hai đơn chỉ vì cùng số tiền. Một phép ghép có thể trả 0, 1 hoặc nhiều kết quả; mapping cần ghi kết quả nào được phép và cách xử lý các trường hợp còn lại.

### 2.3. Thời điểm hiệu lực của dữ liệu tham chiếu

Ánh xạ `mã bên nguồn → mã chuẩn` có thể thay đổi. Ghi phiên bản bảng mã và cách chọn hiệu lực theo thời điểm phù hợp. Không dùng bảng mã mới nhất để âm thầm diễn giải lại toàn bộ lịch sử nếu nghiệp vụ chưa chấp thuận.

Cũng cần giữ liên kết đến phiên bản mapping đã xử lý bản ghi. Khi phát hiện lỗi, nhóm phân tích mới có thể xác định bản ghi nào chịu ảnh hưởng và ca kiểm tra nào phải chạy lại.

## 3. Cấu trúc bảng ánh xạ có thể bàn giao

### 3.1. Thông tin chung của bộ mapping

```text
Mã bộ mapping, phiên bản và trạng thái xác nhận:
Mục đích và phạm vi:
Hệ thống/tập dữ liệu nguồn, phiên bản schema:
Hệ thống/tập dữ liệu đích, phiên bản schema:
Mức chi tiết bản ghi nguồn và đích:
Nhận diện nghiệp vụ, điều kiện ghép, điều kiện chọn:
Cách chạy lần đầu/gửi lại/cập nhật, nếu có:
Bảng mã hoặc quy tắc tham chiếu và hiệu lực:
Cách phân loại bản ghi chưa xử lý được:
Bộ dữ liệu thử, người xác nhận và câu hỏi còn mở:
```

Đây là mẫu đề xuất cho hoạt động BA, không phải cấu trúc bắt buộc của một công cụ. Có thể chia thành bảng tổng quan, bảng trường và phụ lục quy tắc để dễ đọc.

### 3.2. Các cột cho từng dòng ánh xạ

| Nhóm cột | Nội dung cần ghi |
|---|---|
| Nhận diện dòng | Mã mapping để truy vết đến quy tắc và ca nghiệm thu |
| Nguồn | Hệ thống/tập dữ liệu, đường dẫn trường, nghĩa, kiểu và ví dụ |
| Đích | Tập dữ liệu, trường, nghĩa, kiểu, đơn vị và yêu cầu bắt buộc |
| Phép biến đổi | Sao chép, đổi kiểu, đổi đơn vị, tra mã, tính toán, tách hoặc gộp |
| Điều kiện | Khi nào áp dụng, lọc gì, ghép với dữ liệu nào |
| Chất lượng và ngoại lệ | Thiếu, null, rỗng, sai định dạng, trùng, không tra được hoặc tra nhiều kết quả |
| Truy vết | Nguồn quy tắc, phiên bản, người xác nhận, mã ca và bằng chứng |

Đường dẫn phải đủ cụ thể để tìm đúng trường. Với JSON, `shipment.number` và `customer.number` không được ghi chung là `number`. Với tệp không tiêu đề, cần chỉ rõ vị trí cột và phiên bản bố cục để tránh đổi thứ tự cột làm lệch dữ liệu.

### 3.3. Các dạng ánh xạ thường gặp

| Dạng | Ví dụ giả lập | Điều cần ghi thêm |
|---|---|---|
| Sao chép | Mã vận đơn nguồn sang mã vận đơn đích | Có giữ nguyên chữ hoa/thường, khoảng trắng và số 0 đầu không? |
| Đổi biểu diễn | Thời điểm có `+07:00` sang thời điểm UTC | Định dạng, múi giờ, độ chính xác và dữ liệu gốc |
| Tra bảng mã | `DLV` sang `DELIVERED` | Nghĩa, bảng mã, phiên bản, mã chưa biết |
| Giá trị từ ngữ cảnh | Tên nguồn tích hợp từ cấu hình kết nối | Nguồn nào có quyền xác định giá trị này? |
| Tính toán | Thời gian chờ từ hai mốc của cùng lượt | Điều kiện đủ dữ liệu và đơn vị kết quả |
| Tách/gộp cấu trúc | Tách từng sự kiện trong một mảng | Khóa cha, một phần tử sinh bao nhiêu dòng, mảng rỗng |
| Tổng hợp | Tổng hoàn đã xác nhận theo đơn | Mức chi tiết, trạng thái được tính, quy tắc loại bản trùng |

Khi làm phẳng một cấu trúc có mảng, phải chỉ ra mảng nào sinh dòng và thông tin cha nào được lặp. Tài liệu [Microsoft về ánh xạ nguồn phân cấp sang dạng bảng](https://learn.microsoft.com/en-us/azure/data-factory/copy-activity-schema-and-type-mapping#hierarchical-source-to-tabular-sink) minh họa việc một đối tượng nguồn có thể thành nhiều bản ghi đích. Kiểm tra ngữ nghĩa và số lượng vẫn là trách nhiệm của đặc tả nghiệp vụ.

## 4. Quy tắc dữ liệu thiếu và sai phải viết trước khi triển khai

Không dùng “mặc định” như cách làm dữ liệu có vẻ đầy đủ:

| Trường hợp | Cách phân biệt cần có trong mapping |
|---|---|
| Trường không có trong thông điệp | Thiếu trường theo schema; có thể khác giá trị null rõ ràng |
| Giá trị `null` | Nghĩa do hợp đồng quy định: chưa biết, không áp dụng hoặc chưa phát sinh |
| Chuỗi rỗng hoặc chỉ có khoảng trắng | Chỉ coi là thiếu sau khi có quy tắc chuẩn hóa phù hợp |
| Số 0 | Là giá trị số, không tự đồng nghĩa dữ liệu thiếu |
| Mã chưa biết | Không tự coi là trạng thái thành công |
| Không ghép được bản ghi tham chiếu | Không tự ghép theo tên gần giống hoặc chọn đại |
| Ghép được nhiều bản ghi | Xung đột tính duy nhất, cần đường xử lý rõ |
| Giá trị dài/quá miền kiểu đích | Không âm thầm cắt, tràn hoặc làm tròn làm đổi nghĩa |

Với mỗi lỗi, ghi phạm vi xử lý: một trường, một bản ghi hay cả lô; lưu bằng chứng gì; phản hồi gì; ai xử lý tiếp. Việc giữ bản nhận trong vùng chờ kiểm tra là một phương án có thể đề xuất, không mặc nhiên là hành vi của mọi hệ thống.

Đặc biệt, `occurred_at` thiếu không được thay bằng `received_at` mà vẫn gọi là thời điểm phát sinh. Hai mốc khác nghĩa; nếu có giá trị thay thế được chấp thuận, phải có dấu hiệu nguồn gốc và giới hạn sử dụng rõ.

## 5. Ví dụ chính: ánh xạ sự kiện API giao hàng

### 5.1. Dữ kiện và giả định cần tách

Dữ kiện bắt buộc của tình huống là đối soát sự kiện giao hàng sai thứ tự, gửi trùng hoặc thất lạc theo mã vận đơn và mã sự kiện.

Các chi tiết dưới đây là **hợp đồng và dữ liệu giả lập bổ sung cho bài học**, chưa phải API của một đối tác thật:

| Mục | Quy ước minh họa |
|---|---|
| Nguồn | Một kết nối đã nhận diện nguồn `SHIP-A`, schema `API-SHIP-v1` |
| Một thông điệp | Một lần gửi dữ liệu về một sự kiện; bản gửi lại vẫn có thể là cùng sự kiện |
| Nhận diện sự kiện | Trong nguồn này, cặp `trackingNo` và `eventId` nhận diện sự kiện |
| Nội dung so trùng | Mã vận đơn, mã sự kiện, mã trạng thái và thời điểm phát sinh; không gồm mốc tiếp nhận do đích tạo |
| Kiểu mã | Chuỗi giữ nguyên giá trị, bao gồm số 0 đầu; không tự đổi hoa/thường hoặc bỏ ký tự |
| Thời gian | Chuỗi có offset; thời điểm đích biểu diễn bằng UTC, giữ liên kết dữ liệu gốc |
| Bảng mã | `LKP-SHIP-v1`: `TRN → IN_TRANSIT`, `DLV → DELIVERED`; nghĩa đã được xác nhận cho ví dụ |
| Mapping | `MAP-SHIP-v1`, được ghi cùng dấu vết xử lý |

Nếu đối tác thêm trường nghiệp vụ ảnh hưởng nội dung sự kiện, phải xem lại quy tắc so trùng. Không mặc nhiên bỏ qua trường mới chỉ vì bảng mapping cũ chưa có nó.

### 5.2. Mẫu nguồn và ba mức thông tin đích

Thông điệp giả lập thứ nhất:

```json
{
  "trackingNo": "000123",
  "eventId": "E-02",
  "eventCode": "DLV",
  "happenedAt": "2026-04-15T10:00:00+07:00"
}
```

Ngữ cảnh tiếp nhận do đích ghi nhận, tách khỏi nội dung đối tác gửi:

```text
source_system = SHIP-A
received_at = 2026-04-15T10:01:00+07:00
mapping_version = MAP-SHIP-v1
```

Đề xuất tách ba loại dữ liệu đích:

| Tập dữ liệu logic | Một dòng đại diện cho | Quy tắc quan trọng |
|---|---|---|
| `received_message` | Một lần tiếp nhận | Có thể có nhiều dòng tham chiếu cùng sự kiện; giữ kết quả phân loại và căn cứ |
| `shipping_event` | Một sự kiện nghiệp vụ đã ánh xạ và nhận diện hợp lệ | Bản trùng không tạo thêm sự kiện; bản xung đột không ghi đè kết quả cũ |
| `current_shipment` | Trạng thái hiện tại của một vận đơn | Dựng từ lịch sử và quy tắc vòng đời, không sao chép đơn giản trạng thái của thông điệp nhận cuối |

Đây là cách tách thông tin logic, chưa yêu cầu tạo ba bảng vật lý. Bảng mapping trường ở mục tiếp theo chủ yếu tạo dữ liệu tiếp nhận và sự kiện chuẩn. Cập nhật trạng thái hiện tại cần đặc tả xử lý riêng ở mục 6.

### 5.3. Bảng mapping trường nguồn–đích

| Mã | Nguồn và nghĩa | Đích và nghĩa | Phép ánh xạ | Điều kiện/ngoại lệ |
|---|---|---|---|---|
| M01 | `trackingNo`: chuỗi mã vận đơn | `shipping_event.shipment_no`: chuỗi định danh vận đơn | Giữ nguyên theo hợp đồng | Thiếu/rỗng: chưa tạo sự kiện hợp lệ; không tự sinh mã thay thế |
| M02 | `eventId`: chuỗi mã sự kiện | `shipping_event.event_id`: chuỗi mã sự kiện nguồn | Giữ nguyên | Thiếu/rỗng: chưa thể nhận diện sự kiện; chuyển xử lý lỗi dữ liệu |
| M03 | `eventCode`: mã trạng thái nguồn | `shipping_event.status_code`: mã chuẩn | Tra đúng `LKP-SHIP-v1` trong phạm vi nguồn | Không tra được hoặc có nhiều kết quả: chưa tạo sự kiện chuẩn để áp dụng nghiệp vụ |
| M04 | `happenedAt`: thời điểm sự kiện có offset | `shipping_event.occurred_at_utc`: thời điểm phát sinh UTC | Đọc đúng offset và đổi cùng thời điểm sang UTC | Sai định dạng/thiếu offset theo hợp đồng ví dụ: giữ bằng chứng và chờ xử lý, không lấy giờ nhận thay |
| M05 | `source_system` từ ngữ cảnh kết nối | `shipping_event.source_system`: phạm vi nguồn | Gán `SHIP-A` từ cấu hình nguồn đã nhận diện | Không lấy giá trị do người gửi tùy ý khai báo để vượt phạm vi nhận diện |
| M06 | Mốc tiếp nhận do hệ thống đích ghi | `received_message.received_at_utc` | Đổi cùng thời điểm sang UTC | Không gán vào mốc phát sinh; không dùng bản gửi lại để sửa giờ phát sinh |
| M07 | Sự kiện tiếp nhận tại đích | `received_message.receipt_id`: mã lần nhận | Sinh mới theo quy ước nhận diện lần nhận | Có mã mới không có nghĩa sự kiện nghiệp vụ mới |
| M08 | Bộ mapping và bảng mã đã áp dụng | Dấu vết `mapping_version`, `lookup_version` | Ghi phiên bản `MAP-SHIP-v1`, `LKP-SHIP-v1` | Không mặc nhiên dùng phiên bản mới nhất để giải thích kết quả cũ |
| M09 | Nội dung nguồn đã nhận | Bằng chứng gốc liên kết lần nhận | Giữ thông tin cần đối soát theo cách lưu đã thống nhất | Không thay bằng duy nhất bản đã chuẩn hóa nếu cần kiểm tra sai lệch nguồn–đích |

Nhận diện sự kiện được xét theo cặp trường có cấu trúc trong phạm vi nguồn. Nếu thiết kế cần tạo một chuỗi khóa ghép, phải quy định cách mã hóa tránh va chạm; không nối tùy tiện các giá trị bằng ký tự có thể xuất hiện trong chính mã.

Trong phương án này, thiếu trường nhận diện hoặc không ánh xạ được mã không có nghĩa xóa dấu vết lần nhận. Giữ một lần nhận với lý do chưa xử lý được, nhưng chưa ghi sự kiện hợp lệ hoặc thay đổi trạng thái vận đơn. Mức lưu giữ, quyền xử lý và cách phản hồi là nội dung cần chốt khi dùng thực tế.

### 5.4. Kết quả kỳ vọng của thông điệp thứ nhất

Phần sự kiện chuẩn tương ứng:

```text
source_system: SHIP-A
shipment_no: 000123
event_id: E-02
status_code: DELIVERED
occurred_at_utc: 2026-04-15T03:00:00Z
```

Các dòng trên là giá trị minh họa, không phải schema nạp dữ liệu.

Phần tiếp nhận có một `receipt_id` mới, `received_at_utc = 2026-04-15T03:01:00Z` và liên kết sự kiện. Hai mốc chênh một phút nhưng có nghĩa khác nhau. Mã vận đơn đích vẫn là chuỗi `000123`, không trở thành số 123.

## 6. Mapping trường đi kèm quy tắc ghi dữ liệu

### 6.1. Phân loại trước khi tạo tác động mới

Sau khi đọc, kiểm tra và ánh xạ các trường cần thiết:

| Tình huống | Kết quả trong phương án minh họa |
|---|---|
| Chưa có cặp mã sự kiện trong phạm vi nguồn, nội dung hợp lệ | Ghi một sự kiện mới, liên kết lần nhận |
| Đã có cặp mã và cùng nội dung nghiệp vụ theo hợp đồng | Liên kết sự kiện/kết quả đã có; không tạo sự kiện hoặc tác động nghiệp vụ lần hai |
| Đã có cặp mã nhưng khác nội dung | Ghi dấu vết xung đột để kiểm tra; không ghi đè sự kiện cũ |
| Không ánh xạ/nhận diện được | Ghi kết quả chưa xử lý được và lý do; không áp dụng thay đổi nghiệp vụ từ dữ liệu đó |

“Cùng nội dung” không nhất thiết là so từng byte của JSON. Thứ tự trường hoặc khoảng trắng trình bày có thể khác mà giá trị nghiệp vụ vẫn giống nhau. Trong hợp đồng giả lập, so các giá trị nghiệp vụ đã định nghĩa bằng quy tắc được xác nhận; không đưa giờ nhận mới hoặc mã lần nhận mới vào tiêu chí để biến mọi lần gửi lại thành khác nội dung.

Tuy nhiên, chuẩn hóa cũng có thể làm mất khác biệt quan trọng. Ví dụ tự viết hoa mã hoặc bỏ ký tự trong định danh có thể làm hai mã khác nhau thành một. Chỉ chuẩn hóa khi hợp đồng đã xác nhận phép đổi đó giữ nguyên nghĩa.

### 6.2. Đến muộn không đồng nghĩa trạng thái mới hơn

`current_shipment.status` không được mapping trực tiếp từ `eventCode` của thông điệp nhận cuối. Nó là dữ liệu suy ra cần quy tắc dựng trạng thái từ lịch sử.

Để thực hành, giả sử nguồn đã xác nhận tuyến đơn giản `IN_TRANSIT → DELIVERED`, các mốc phát sinh đáng tin cậy và chưa có sự kiện điều chỉnh trong bộ dữ liệu này. Một sự kiện đang vận chuyển xảy ra trước nhưng nhận sau thông tin đã giao sẽ được thêm vào lịch sử, không tự làm lùi trạng thái đã giao.

Đối với hệ thống thật, cần khai thác số thứ tự/phiên bản nếu có, độ tin cậy của thời điểm nguồn, sự kiện sửa, giao lại hoặc hoàn hàng. Không tự áp một thứ hạng trạng thái chỉ tăng hoặc chỉ dựa thời điểm khi hợp đồng chưa đủ căn cứ.

### 6.3. Sáu lần nhận giả lập để kiểm chứng

Tất cả thời gian ở bảng sau cùng ngày 15/04/2026, cùng offset `+07:00`, cùng nguồn `SHIP-A` và mã vận đơn `000123`:

| Lần nhận | Mã sự kiện | Mã nguồn | Phát sinh | Hệ thống nhận | Đặc điểm |
|---|---|---|---|---|---|
| N1 | E-02 | DLV | 10:00 | 10:01 | Lần đầu biết sự kiện đã giao |
| N2 | E-01 | TRN | 09:00 | 10:03 | Sự kiện xảy ra trước, đến sau |
| N3 | E-02 | DLV | 10:00 | 10:05 | Cùng nội dung nghiệp vụ N1 |
| N4 | E-02 | TRN | 10:00 | 10:06 | Cùng mã nhưng khác trạng thái so với N1 |
| N5 | E-03 | NEW_CODE | 10:04 | 10:07 | Mã trạng thái chưa có trong bảng tra |
| N6 | Thiếu | TRN | 10:05 | 10:08 | Thiếu mã sự kiện |

N1–N6 là dữ liệu bổ sung cho bài mapping. Không giả định E-03 đã được xử lý chỉ vì có mã; N5 không ánh xạ được trạng thái theo bảng đã chốt. Không suy ra mất E-04 từ cách đặt tên các mã.

## 7. Ví dụ bổ sung: ánh xạ dữ liệu phiếu để giữ đúng quy tắc

### 7.1. Dữ kiện nghiệp vụ bắt buộc

1. Trước tiên kiểm tra số tiền là số nguyên dương.
2. Nếu hợp lệ nhưng thiếu chứng từ, trả lại bổ sung trước khi chọn cấp duyệt.
3. Với phiếu hợp lệ, đủ chứng từ: trưởng bộ phận duyệt dưới 20 triệu đồng; giám đốc duyệt từ 20 triệu đồng.
4. Đo thời gian chờ và tỷ lệ sai cấp.

Đây là bài toán độc lập với sự kiện giao hàng. Tên trường dưới đây là giả lập để minh họa, không phải schema bắt buộc.

### 7.2. Mapping không được tự “sửa” dữ liệu để lọt điều kiện

| Mã | Nguồn | Đích/giá trị cần dùng | Quy tắc ánh xạ và kiểm tra |
|---|---|---|---|
| P01a | `submission.form_id` | Mã phiếu | Giữ nhận diện phiếu, làm rõ phạm vi duy nhất |
| P01b | `submission.submission_id` | Mã lần gửi của phiếu | Giữ riêng với mã phiếu và liên kết đúng nội dung/kết quả; làm rõ mã khi truyền lại |
| P02 | `submission.amount` | `submitted_amount_vnd` | Giữ giá trị gốc; kiểm tra số nguyên dương trước khi cho qua bước tiếp theo; không làm tròn số lẻ |
| P03 | Chứng từ và kết quả đánh giá đủ/thiếu có nguồn | `document_assessment` của đúng lần gửi | Không suy đủ chứng từ chỉ từ số tệp; ghi căn cứ và thời điểm đánh giá |
| P04 | Số tiền hợp lệ và kết quả chứng từ đủ | `expected_approval_level` để đối chiếu | Dưới 20 triệu: trưởng bộ phận; từ 20 triệu: giám đốc; chưa đủ điều kiện thì chưa có cấp đúng để định tuyến |
| P05 | Lịch sử quyết định thực tế | `actual_first_approval_level` | Giữ cấp thực tế lần đầu; không thay bằng P04 hoặc cấp đã sửa |
| P06 | Mốc vào hàng và mốc bắt đầu của cùng lượt | `approval_wait_duration` | Chỉ tính khi đủ điều kiện đo; giữ nhận diện lượt và hai mốc gốc |

P04 mô tả giá trị đúng theo quy tắc cho tập đủ điều kiện, không tự quyết định rằng một phiếu đã được đưa vào hàng. Muốn định tuyến thật, đặc tả phải áp R1 rồi R2 rồi mới chọn cấp; lưu kết quả thực tế và xác nhận tạo hàng theo thiết kế được thống nhất.

Nếu số tiền 0, số âm hoặc có phần thập phân, không được dùng nhánh “dưới 20 triệu” để chọn trưởng bộ phận. Nếu 30 triệu đồng nhưng thiếu chứng từ, trả lại bổ sung và chưa chọn giám đốc. Tại đúng 20 triệu đồng, khi đủ điều kiện, cấp đúng là giám đốc.

“Giữ giá trị gốc” không có nghĩa phải đưa dữ liệu sai vào trường đích dành riêng cho giá trị hợp lệ. Có thể lưu bằng chứng đầu vào và lý do không xử lý trong phần tiếp nhận, còn phần nghiệp vụ hợp lệ chỉ nhận dữ liệu qua kiểm tra. Cách bố trí dữ liệu là quyết định thiết kế cần làm rõ.

### 7.3. Phụ thuộc giữa các dòng mapping

Các dòng bảng không tự mô tả thứ tự thực hiện. Ghi rõ phụ thuộc:

```text
Nhận và giữ căn cứ đầu vào
→ Kiểm tra số tiền nguyên dương
→ Chỉ khi hợp lệ, xác định tình trạng chứng từ
→ Nếu thiếu: trả lại bổ sung, chưa định tuyến
→ Nếu đủ: áp ngưỡng chọn cấp
→ Ghi quyết định thực tế và lượt chờ khi tạo thành công
```

Nếu tình trạng chứng từ chưa xác định, không tự thay null bằng `ĐỦ`. Cần khai thác đường xử lý và bên có trách nhiệm xác minh. Việc ánh xạ một giá trị Boolean hoặc mã trạng thái phải có nguồn nghĩa, không chỉ có kiểu tương thích.

## 8. Nghiệm thu mapping ở ba mức

### 8.1. Mức trường: đúng giá trị và đúng nghĩa

Với mỗi dòng mapping, chuẩn bị ít nhất một đầu vào và đầu ra kỳ vọng phù hợp, thêm ca thiếu/sai/biên khi có rủi ro:

| Mã ca | Mapping/quy tắc | Đầu vào/điều kiện | Bằng chứng chấp nhận |
|---|---|---|---|
| T01 | M01 | Mã vận đơn `000123` | Đích giữ chuỗi `000123`, không mất số 0 |
| T02 | M03 | `DLV`, bảng `LKP-SHIP-v1` | Mã chuẩn `DELIVERED`, có phiên bản tra cứu |
| T03 | M03 | `NEW_CODE` chưa có trong bảng mã | Có lý do chưa ánh xạ; không mặc định thành đã giao |
| T04 | M04, M06 | Phát sinh 10:00+07:00, nhận 10:01+07:00 | Hai mốc UTC lần lượt 03:00Z và 03:01Z, giữ đúng ý nghĩa |
| T05 | M02 | Thiếu mã sự kiện | Không tự sinh mã sự kiện nguồn để tạo bản nghiệp vụ mới |
| T06 | P02 | Số tiền 20.000.000,5 đồng | Không làm tròn thành số nguyên để cho qua kiểm tra |
| T07 | P03, P04 | 30 triệu đồng, chứng từ thiếu | Trả lại bổ sung, chưa chọn cấp duyệt |
| T08 | P04 | 20 triệu đồng, hợp lệ và đủ chứng từ | Cấp đúng là giám đốc |

Bằng chứng nên cho phép nối nội dung nguồn, phiên bản mapping, kết quả kiểm tra và dữ liệu đích của cùng trường hợp. Chỉ ảnh màn hình có cùng nhãn không chứng minh dữ liệu được ghi đúng nơi hoặc giữ đúng kiểu.

### 8.2. Mức bản ghi: đúng nhận diện và số lượng

Cần kiểm tra:

- Bản trùng cùng cặp mã và cùng nội dung không tạo thêm sự kiện/tác động nghiệp vụ.
- Cùng mã khác nội dung không ghi đè sự kiện đã có.
- Bản ghi không ghép được hoặc ghép nhiều kết quả được phân loại theo quy tắc đã chốt.
- Khi tách mảng, mỗi phần tử liên kết đúng khóa cha; mảng rỗng không bị hiểu thành một phần tử có dữ liệu.
- Khi tổng hợp, mức chi tiết và điều kiện chọn không làm nhân bản số tiền hoặc số đối tượng.

Ví dụ độc lập từ dữ liệu hoàn tiền: đơn 900.000 đồng có hai khoản hoàn 300.000 và 200.000 đồng, yêu cầu thứ hai gửi trùng. Nếu cả hai khoản hợp lệ đã hoàn thành và bản trùng không có tác động mới, mapping báo cáo phải cho tổng đã hoàn 500.000 đồng, còn lại 400.000 đồng. Đếm các lần nhận như các khoản tiền sẽ thành 700.000 đồng hoàn, là sai nhận diện. Số còn lại sau hoàn không phải lợi nhuận.

Đây là ví dụ kiểm tra mức chi tiết khi tổng hợp, không thêm giao dịch vào bộ dữ liệu API. Cần có bằng chứng hoàn thành và nhận diện bản trùng; không suy số đã hoàn từ riêng số yêu cầu đã tiếp nhận.

### 8.3. Mức tập dữ liệu: giải thích được mọi bản nhận

Với sáu lần nhận N1–N6, phương án minh họa có thể dùng các nhóm kết quả loại trừ nhau:

```text
Tổng số lần nhận trong phạm vi
= Số lần ghi sự kiện mới
  + Số bản trùng liên kết kết quả cũ
  + Số bản xung đột chờ kiểm tra
  + Số bản chưa ánh xạ/nhận diện được
```

Đây là phương trình đối soát ở mức **lần nhận**, không có nghĩa tất cả nhóm đều là sự kiện được lưu mới. Nếu một lần nhận có nhiều lỗi, cần quy tắc chọn nhóm chính và vẫn giữ chi tiết lỗi; tránh đếm một lần nhận vào hai nhóm của phương trình.

Nếu có lô còn xử lý, thêm nhóm đang xử lý với điều kiện rõ. Nếu một lần nhận có mảng nhiều sự kiện, phải chuyển phương trình sang mức phần tử hoặc lập hai lớp đối soát; không dùng nguyên công thức một thông điệp–một sự kiện mà bỏ qua mức chi tiết.

Với số tiền hoặc số lượng nghiệp vụ, đếm dòng chưa đủ. Cần đối chiếu tổng theo điều kiện đúng và các bất biến liên quan. Khi có bộ lọc hoặc loại lỗi, báo rõ phần không được đưa vào chỉ số.

## 9. Ánh xạ dữ liệu cho thời gian chờ và tỷ lệ sai cấp

Hai công thức sau là **đề xuất đo cần nghiệp vụ xác nhận**, không phải công thức mặc định cho mọi dự án.

### 9.1. Thời gian chờ của một lượt

```text
Thời gian chờ duyệt của một lượt
= Thời điểm bắt đầu xử lý − Thời điểm vào hàng chờ duyệt
```

Mapping phải ghép hai mốc theo cùng mã lượt và cùng nghĩa. Không thay mốc bắt đầu bằng thời điểm quyết định cuối cùng, không lấy lần gửi đầu của phiếu làm mốc vào hàng khi phiếu từng bị trả lại bổ sung.

Cần chốt thời gian liên tục hay giờ làm việc, múi giờ, lượt còn mở, lượt bị chuyển cấp và cách xử lý thiếu dữ liệu. Lượt chưa bắt đầu không có thời gian chờ hoàn tất bằng 0; có thể báo tuổi chờ tại thời điểm chốt theo định nghĩa đã chọn. Mốc đảo ngược cần được tách để kiểm tra trước khi tính tổng hợp.

### 9.2. Tỷ lệ sai cấp lần định tuyến đầu

```text
Tỷ lệ sai cấp lần định tuyến đầu
= Số phiếu hợp lệ, đủ chứng từ bị chọn sai cấp lần đầu
  / Tổng số phiếu hợp lệ, đủ chứng từ được định tuyến lần đầu
  × 100%
```

P04 cho căn cứ cấp đúng, P05 cho cấp thực tế đã chọn lần đầu. Giữ chúng riêng để so sánh. Nếu mapping luôn ghi cấp tính lại đúng vào cả hai trường, tỷ lệ có thể trông bằng 0 dù hệ thống từng chọn sai.

Phiếu chưa đủ điều kiện nhưng vẫn bị đưa vào hàng là vi phạm điều kiện tiếp nhận cần báo riêng theo định nghĩa trên. Mẫu số bằng 0 nghĩa là chưa có tập phiếu để đánh giá, không tự thay bằng 0%. Cần ghi kỳ đo, phạm vi, phiên bản quy tắc và các bản không đủ bằng chứng để tính lại được.

## 10. Quản lý thay đổi và trách nhiệm xác nhận

### 10.1. Thay đổi một cột có thể làm đổi nghĩa kết quả

Những thay đổi cần đánh giá ảnh hưởng gồm:

- Nguồn đổi tên, kiểu, vị trí trường hoặc cấu trúc mảng.
- Bảng mã bổ sung trạng thái; một mã cũ được dùng với nghĩa khác.
- Phạm vi duy nhất của mã thay đổi khi thêm nguồn tích hợp.
- Đích thu hẹp độ dài, thay đơn vị hoặc đổi ý nghĩa một mốc thời gian.
- Quy tắc nghiệp vụ, điều kiện lọc hoặc cách tính chỉ số thay đổi.

Không chỉ sửa tên trong bảng rồi coi mọi dữ liệu cũ đều tương thích. Xác định phiên bản mapping, thời điểm áp dụng, tập bản ghi chịu ảnh hưởng và ca nghiệm thu cần chạy. Nếu phải xử lý lại lịch sử, cần quyết định cụ thể về phạm vi và tác động; không để một lần chạy lại âm thầm tạo lại khoản tiền hoặc thông báo.

### 10.2. Mỗi bên xác nhận phần mình biết

| Bên tham gia | Nội dung cần cùng xác nhận |
|---|---|
| Chủ dữ liệu/nghiệp vụ nguồn | Nghĩa trường, phạm vi mã, trạng thái, chất lượng và ví dụ ngoại lệ |
| Bên sử dụng dữ liệu đích | Nghĩa cần có, mức chi tiết, điều kiện bắt buộc và cách dùng trong quyết định |
| BA | Bảng mapping, quy tắc, giả định, câu hỏi mở và truy vết đến ca nghiệm thu |
| Nhóm tích hợp/phát triển | Khả năng triển khai phép đổi, xử lý trùng/xung đột, giữ bằng chứng và ràng buộc kiểu |
| Người kiểm thử/nghiệm thu | Bộ dữ liệu có kỳ vọng rõ, kết quả thực tế và bằng chứng đối soát |

Một bảng được công cụ tạo từ schema chỉ là điểm bắt đầu. Người biết dữ liệu cần xác nhận nghĩa và quy tắc; người triển khai cần xác nhận cách thực hiện; kết quả cần được kiểm chứng bằng ca cụ thể.

## 11. Bài tập thực hành

Làm phần này trước khi đọc tự đối chiếu. Dùng đúng hợp đồng giả lập và bảng mã của bài; đánh dấu mọi giả định bổ sung.

### Bài 1. Hoàn thiện một dòng mapping

Một bản nháp chỉ ghi `happenedAt → occurred_at`. Viết lại đầy đủ nghĩa nguồn/đích, kiểu, múi giờ, phép đổi, điều kiện thiếu/sai và bằng chứng nghiệm thu. Giải thích vì sao không lấy thời điểm nhận để lấp chỗ trống mà vẫn giữ nhãn thời điểm phát sinh.

### Bài 2. Lập kết quả cho N1–N6

Với mỗi lần nhận ở mục 6, ghi:

1. Phân loại: sự kiện mới, bản trùng, xung đột hoặc chưa ánh xạ/nhận diện được.
2. Có ghi thêm sự kiện chuẩn không?
3. Trạng thái hiện tại có được thay đổi từ thông điệp đó không, theo giả định vòng đời của bài?
4. Bằng chứng nào cần giữ?

Tính tổng số lần nhận, số sự kiện chuẩn mới, số bản trùng, xung đột và chưa xử lý được. Không cộng các tập có mức chi tiết khác nhau.

### Bài 3. Phát hiện mapping làm mất nghĩa

Đánh giá các quy tắc đề xuất:

- Chuyển mã `000123` thành số để tiết kiệm chỗ.
- Không tìm thấy mã trạng thái thì gán `DELIVERED` để đủ trường bắt buộc.
- So toàn bộ nội dung gồm cả mã lần nhận mới để nhận diện trùng.
- Gửi lại cùng mã nhưng khác trạng thái thì cập nhật đè sự kiện cũ.
- Khi dữ liệu đích có ít dòng hơn nguồn, kết luận chắc chắn bị mất dữ liệu.

Với mỗi quy tắc sai hoặc chưa đủ căn cứ, nêu cách làm rõ/sửa.

### Bài 4. Kiểm tra mapping phiếu

Xác định kết quả xử lý cho: số tiền 0 thiếu chứng từ; 19.999.999 đồng thiếu chứng từ; 19.999.999 đồng đủ chứng từ; 20.000.000 đồng đủ chứng từ; 20.000.000,5 đồng đủ chứng từ. Nêu trường hợp được tạo cấp để định tuyến và trường hợp phải dừng trước đó.

Một nhóm đề xuất lấy số tệp lớn hơn 0 làm `document_assessment = ĐỦ`. Dữ kiện của bài có đủ để chấp nhận quy tắc này không?

### Bài 5. Đối soát chỉ số

Một lượt vào hàng lúc 09:20, bắt đầu xử lý đúng cấp lúc 09:50 cùng ngày. Trong kỳ có 4 phiếu đủ điều kiện được định tuyến lần đầu, 1 phiếu sai cấp rồi đã sửa; có thêm 2 phiếu thiếu chứng từ vẫn bị đẩy vào hàng.

Tính thời gian chờ liên tục và tỷ lệ sai cấp theo mục 9. Chỉ ra dữ liệu mapping cần giữ và cách báo hai phiếu còn lại. Nếu mẫu số tỷ lệ bằng 0 thì báo thế nào?

### Bài 6. Thiết kế đường xử lý thiếu sự kiện

Sau N1–N6, một người kết luận E-04 đã thất lạc. Bạn cần dữ liệu nguồn và điều kiện gì trước khi chấp nhận kết luận đó? Nếu sau này bảng mã bổ sung `NEW_CODE`, có được tự xử lý lại N5 và phát sinh mọi tác động mà không đánh giá ảnh hưởng không?

## 12. Tự đối chiếu

### Bài 1

Nguồn là thời điểm sự kiện phát sinh có offset theo schema; đích là cùng thời điểm biểu diễn UTC. Ví dụ `2026-04-15T10:00:00+07:00` thành `2026-04-15T03:00:00Z`. Giữ liên kết nội dung gốc, quy tắc đọc định dạng và phiên bản mapping. Nếu thiếu/sai theo hợp đồng, đưa vào đường xử lý đã xác nhận, không tự gán một mốc khác nghĩa.

Thời điểm tiếp nhận do hệ thống đích ghi là dữ liệu riêng. Dùng nó thay cho phát sinh có thể làm sai thứ tự sự kiện và các phép đo liên quan, kể cả khi giá trị vẫn hợp lệ về kiểu.

### Bài 2

| Lần nhận | Phân loại | Thêm sự kiện chuẩn? | Tác động trong ví dụ |
|---|---|---|---|
| N1 | Sự kiện mới | Có E-02, `DELIVERED`, phát sinh 03:00Z | Dựng trạng thái đã giao theo giả định |
| N2 | Sự kiện mới đến muộn | Có E-01, `IN_TRANSIT`, phát sinh 02:00Z | Thêm lịch sử, không tự lùi trạng thái đã giao |
| N3 | Bản trùng cùng nội dung | Không | Liên kết E-02/kết quả cũ, không có tác động mới |
| N4 | Xung đột cùng mã | Không | Chờ kiểm tra, không ghi đè E-02 |
| N5 | Chưa ánh xạ được mã | Không | Giữ lý do và dữ liệu gốc, chưa áp dụng nghiệp vụ |
| N6 | Chưa nhận diện được sự kiện | Không | Giữ lý do thiếu mã, không tự tạo mã nguồn |

Có 6 lần nhận, 2 sự kiện chuẩn mới, 1 bản trùng, 1 xung đột và 2 bản chưa ánh xạ/nhận diện được. Phương trình theo mức lần nhận là `6 = 2 + 1 + 1 + 2`. Không cộng 6 dòng lần nhận với 2 dòng sự kiện để diễn giải thành 8 yêu cầu nghiệp vụ.

Cần giữ nội dung/nhận diện lần nhận, mốc nhận, phiên bản mapping/bảng mã, kết quả phân loại và liên kết sự kiện nếu có. Với xung đột, giữ được nội dung cũ và mới; không chỉ giữ bản đã ghi đè.

### Bài 3

Mã là định danh chuỗi theo hợp đồng ví dụ, không được chuyển thành số làm mất số 0 đầu. Mã trạng thái chưa biết không được gán thành công để đủ trường; cần xử lý chưa ánh xạ được. Mã lần nhận và mốc nhận mới không nằm trong nội dung nghiệp vụ dùng so trùng, vì thay đổi ở mỗi lần tiếp nhận.

Cùng mã khác nội dung là xung đột, không ghi đè theo phương án đã chốt. Số dòng đích ít hơn nguồn có thể đúng khi loại bản trùng, lọc có căn cứ hoặc tổng hợp; phải đối soát theo mức chi tiết và quy tắc, chưa đủ căn cứ kết luận mất dữ liệu từ chênh lệch đơn thuần.

### Bài 4

| Dữ liệu | Kết quả |
|---|---|
| 0, thiếu chứng từ | Dừng ở kiểm tra tiền; chưa chọn cấp |
| 19.999.999 đồng, thiếu | Trả lại bổ sung; chưa chọn cấp |
| 19.999.999 đồng, đủ | Đủ điều kiện, chọn trưởng bộ phận |
| 20.000.000 đồng, đủ | Đủ điều kiện, chọn giám đốc |
| 20.000.000,5 đồng, đủ | Không là số nguyên; chưa chọn cấp, không làm tròn |

Có tệp không chứng minh đủ chứng từ. Cần định nghĩa bộ chứng từ hợp lệ và nguồn đánh giá; chưa đủ dữ kiện để chấp nhận quy tắc “số tệp > 0 là đủ”.

### Bài 5

Thời gian chờ là 30 phút. Tỷ lệ sai cấp lần đầu là `1/4 × 100% = 25%`. Việc đã sửa không xóa lỗi lần đầu. Hai phiếu thiếu chứng từ vẫn vào hàng được báo riêng là vi phạm điều kiện tiếp nhận, không thêm vào mẫu số 4.

Giữ mã lượt, hai mốc đúng nghĩa, mã phiếu/lần gửi, căn cứ đủ điều kiện, cấp thực tế lần đầu và cấp đúng theo phiên bản quy tắc. Mẫu số bằng 0 thì chưa có tập dữ liệu để đánh giá, không tự báo 0%.

### Bài 6

Không có căn cứ kết luận E-04 phải tồn tại chỉ từ tên mã. Cần biết sự kiện nào được kỳ vọng từ nguồn nào, quy tắc bắt buộc và điều kiện chờ/đối soát đã thỏa thuận; có thể cần API lịch sử hoặc tệp đối soát có phạm vi xác định.

Khi thêm mã vào bảng tra, cần xác nhận nghĩa, hiệu lực, phiên bản mapping và phạm vi xử lý lại. N5 đang có dấu vết chưa xử lý, nên có thể được xem xét lại theo quyết định cụ thể; không tự phát sinh tác động, gửi thông báo lặp hoặc dựng lại trạng thái ngoài quy tắc.

## 13. Bộ bàn giao và cách trình bày trong hồ sơ BA

Một bộ mapping có thể bàn giao gồm thông tin phạm vi/phiên bản, mức chi tiết và nhận diện, bảng ánh xạ trường, phụ lục bảng mã và ngoại lệ, bộ dữ liệu thử có kỳ vọng và bảng truy vết đến bằng chứng. Ghi rõ phần đã xác nhận, phần còn là giả định và bên cần trả lời câu hỏi mở.

Khi trình bày trong hồ sơ năng lực, có thể chọn một dòng khó như M04 về hai mốc thời gian hoặc N4 về cùng mã khác nội dung. Đi từ nghĩa nguồn, yêu cầu đích, phép đổi, rủi ro, ca nghiệm thu tới bằng chứng cần thu. Nêu dữ liệu là giả lập; không tuyên bố đã vận hành thành công một tích hợp thật chỉ từ bảng lời giải của bài.