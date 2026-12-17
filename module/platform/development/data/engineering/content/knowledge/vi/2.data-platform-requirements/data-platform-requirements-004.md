# Xác định lịch sử cần lưu, thời gian lưu giữ và nhu cầu tái xử lý

Một nền tảng dữ liệu có thể lưu nhiều năm báo cáo nhưng chỉ giữ vài tháng dữ liệu đầu vào. Khi cần sửa quy tắc chuẩn hóa, nhóm mới phát hiện không còn dữ liệu để chạy lại. Ở chiều ngược lại, giữ mọi phiên bản vô thời hạn làm tăng chi phí, phạm vi truy cập và công việc quản trị mà chưa chắc tạo thêm giá trị sử dụng.

Vì vậy, yêu cầu lịch sử và lưu giữ phải xuất phát từ những câu hỏi cụ thể: người dùng cần xem điều gì trong quá khứ, cần tái tạo loại kết quả nào, cần phục hồi đến mức nào và dữ liệu được phép tồn tại trong bao lâu. Các câu trả lời này ảnh hưởng trực tiếp đến thiết kế kho dữ liệu, lakehouse, thu thập thay đổi, mô hình dbt, xử lý Spark và quy trình vận hành DataOps.

Sau bài học, bạn có thể:

- Phân biệt lịch sử nghiệp vụ, lịch sử phiên bản, snapshot, bản sao lưu và dữ liệu phục vụ chạy lại.
- Xác định khoảng lịch sử và mốc thời gian dùng để tính thời hạn lưu.
- Đánh giá khả năng tái xử lý từ từng lớp dữ liệu.
- Nhận diện những phụ thuộc cần giữ để tái tạo kết quả.
- Viết yêu cầu và tiêu chí kiểm tra cho chính sách lưu giữ cùng quy trình tái xử lý.

## 1. Ba câu hỏi cần trả lời riêng

Ba nhu cầu dưới đây liên quan chặt chẽ nhưng không thay thế nhau:

| Nhu cầu | Câu hỏi | Ví dụ |
| --- | --- | --- |
| Lịch sử để sử dụng | Người dùng cần xem hoặc so sánh quá khứ nào? | So sánh số đơn trong 24 tháng gần nhất |
| Thời gian lưu giữ | Mỗi loại dữ liệu được giữ bao lâu và tính từ mốc nào? | Giữ bản ghi tiếp nhận 90 ngày kể từ lúc nhận |
| Khả năng tái xử lý | Cần tính lại kết quả nào, từ đầu vào nào, trong phạm vi nào? | Sửa chỉ số 12 tháng từ bảng đơn hàng chuẩn hóa |

Một bảng tổng hợp 24 tháng đáp ứng được nhu cầu xem lịch sử, nhưng không nhất thiết đủ để tính lại chỉ số theo công thức mới. Nếu bảng chỉ lưu tổng theo ngày, không thể tự phục hồi từng đơn hàng hay từng dòng sản phẩm từ các tổng đó.

Tương tự, một bản sao lưu có thể giúp khôi phục trạng thái hệ thống khi hỏng nhưng chưa chắc là nguồn thuận tiện hoặc phù hợp để chạy lại mô hình nghiệp vụ. Cần mô tả riêng những khả năng được cam kết.

## 2. Xác định loại lịch sử cần giữ

“Lưu lịch sử” có nhiều cách hiểu. Cần gắn yêu cầu với đối tượng, kiểu thay đổi và câu hỏi người dùng muốn trả lời.

### 2.1. Lịch sử sự kiện và trạng thái hiện hành

Một đơn hàng có thể trải qua các trạng thái `CREATED`, `PAID` và `CANCELLED`.

- **Bảng trạng thái hiện hành** cho biết trạng thái mới nhất của mỗi đơn.
- **Lịch sử thay đổi** cho biết những thay đổi đã được ghi nhận và thứ tự hoặc thời điểm của chúng.
- **Snapshot định kỳ** cho biết trạng thái được chụp tại những thời điểm xác định.

Nếu chỉ giữ trạng thái hiện hành, câu hỏi “đơn đang ở trạng thái nào?” có thể được trả lời, nhưng câu hỏi “đơn đã ở trạng thái thanh toán trong bao lâu?” thường cần lịch sử thay đổi. Nếu chỉ có snapshot hằng ngày, các thay đổi xảy ra rồi bị thay thế trong cùng ngày có thể không xuất hiện.

Thu thập CDC hoặc sự kiện có thể cung cấp lịch sử thay đổi, nhưng phải xác minh nguồn bắt đầu lưu từ khi nào và giữ thông tin gì. Bắt đầu thu thập hôm nay không tự tạo ra lịch sử trước hôm nay.

### 2.2. Lịch sử thuộc tính và quan hệ

Các thuộc tính như nhóm khách hàng, vùng quản lý của cửa hàng hoặc danh mục sản phẩm có thể thay đổi. Cần hỏi người dùng muốn:

- Phân tích dữ liệu quá khứ theo phân loại hiện tại.
- Phân tích theo phân loại có hiệu lực tại thời điểm giao dịch.
- Xem cả hai cách theo mục đích khác nhau.

Ví dụ, cửa hàng S01 thuộc vùng Bắc đến hết tháng 6 và thuộc vùng Trung từ tháng 7. Khi xem đơn tháng 5, một báo cáo có thể muốn tính vào vùng Bắc, trong khi báo cáo tổ chức hiện tại có thể muốn quy toàn bộ lịch sử về vùng Trung. Hai cách đều có thể hữu ích nhưng cần tên gọi và quy tắc riêng.

Nếu chỉ ghi đè vùng hiện tại, khả năng phân tích theo quan hệ lịch sử sẽ bị mất trừ khi có nguồn khác để khôi phục.

### 2.3. Lịch sử kết quả đã công bố

Có hai câu hỏi khác nhau:

1. Với dữ liệu và quy tắc đã biết hôm nay, kết quả của tháng trước là bao nhiêu?
2. Tại lần công bố tháng trước, người dùng đã nhìn thấy kết quả nào?

Câu hỏi thứ nhất là cách nhìn được điều chỉnh theo thông tin mới. Câu hỏi thứ hai cần tái hiện lần công bố cũ, có thể đòi hỏi lưu phiên bản đầu ra hoặc đủ trạng thái đầu vào và logic tại lần công bố đó.

Một bảng thường xuyên bị ghi đè bằng kết quả mới không tự đáp ứng câu hỏi thứ hai. Nếu yêu cầu có cả hai cách nhìn, nên phân biệt rõ giao diện, thời điểm chốt và phiên bản sản phẩm.

## 3. Phân biệt các cơ chế thường bị nhầm lẫn

| Cơ chế | Vai trò chính | Không nên mặc định rằng |
| --- | --- | --- |
| Lịch sử nghiệp vụ | Giữ thông tin có ý nghĩa theo thời gian của thực thể hoặc sự kiện | Mọi thay đổi kỹ thuật đều đã được ghi đủ |
| Snapshot dữ liệu | Giữ trạng thái tại một thời điểm xác định | Có thể thấy mọi thay đổi xảy ra giữa hai snapshot |
| Phiên bản bảng hoặc time travel | Truy cập một số trạng thái trước của bảng theo khả năng nền tảng | Tự đáp ứng lịch sử nghiệp vụ nhiều năm hoặc lưu giữ không giới hạn |
| Nhật ký nguồn hoặc luồng sự kiện | Hỗ trợ theo dõi thay đổi, tiếp tục đọc hoặc phát lại trong phạm vi được giữ | Luôn còn dữ liệu cho mọi checkpoint cũ |
| Bản sao lưu | Hỗ trợ phục hồi theo thiết kế sao lưu và khôi phục | Dễ dùng để tính lại một phần mô hình hoặc bảo đảm cùng quyền truy cập |
| Bản sao phục vụ đọc | Tách tải hoặc tăng khả năng sẵn sàng tùy thiết kế | Là bản sao lưu độc lập hay giữ được lịch sử đã xóa |

Tính năng phiên bản bảng phụ thuộc nền tảng, cấu hình lưu giữ và việc dọn tệp liên quan. Không nên dựa vào tên tính năng để hứa rằng người dùng có thể truy vấn quá khứ sau khi các tệp cần thiết đã bị xóa.

## 4. Xác định trục thời gian cho dữ liệu

Một bản ghi có thể có nhiều thời điểm:

- **Thời gian nghiệp vụ có hiệu lực:** thay đổi được xem là có hiệu lực từ khi nào trong miền nghiệp vụ.
- **Thời gian nguồn ghi nhận hoặc cam kết:** nguồn lưu thay đổi lúc nào.
- **Thời gian tiếp nhận:** nền tảng nhận bản ghi lúc nào.
- **Thời gian xử lý:** tác vụ biến đổi chạy lúc nào.
- **Thời gian công bố:** đầu ra được đưa đến người dùng lúc nào.

Ví dụ, một điều chỉnh có hiệu lực từ ngày 01/08 nhưng được nhập vào nguồn ngày 10/08 và nhận vào nền tảng ngày 11/08. Nếu chỉ giữ một cột thời gian, người dùng có thể không phân biệt được “đúng theo hiệu lực nghiệp vụ” với “đã biết tại thời điểm đó”.

Khi cần trả lời cả hai câu hỏi, có thể phải thiết kế dữ liệu theo hai chiều thời gian: thời gian có hiệu lực và thời gian hệ thống ghi nhận. Không phải mọi bảng đều cần mô hình này, nhưng nhu cầu phải được nhận diện trước khi dữ liệu bị ghi đè.

### 4.1. Thời hạn lưu phải có mốc tính rõ ràng

Các chính sách sau có ý nghĩa khác nhau:

- Giữ 90 ngày tính từ `ingested_at`.
- Giữ dữ liệu có ngày nghiệp vụ trong 90 ngày gần nhất.
- Giữ mọi phiên bản trong 90 ngày sau khi bị thay thế.
- Giữ snapshot trong 90 ngày kể từ lúc tạo snapshot.

Một bản ghi có ngày nghiệp vụ từ sáu tháng trước nhưng mới được nhận hôm nay sẽ được xử lý rất khác giữa hai chính sách đầu tiên. Nếu xóa theo ngày nghiệp vụ mà không có quy tắc dữ liệu đến muộn, hệ thống có thể vừa nhận xong đã loại bản ghi cần dùng để điều chỉnh.

Cần ghi rõ cả múi giờ, đơn vị ngày hoặc tháng, quy ước biên và thời điểm chạy dọn dữ liệu. “24 tháng” theo tháng lịch cũng không đồng nhất với một số ngày cố định trong mọi trường hợp.

## 5. Khảo sát nhu cầu lịch sử theo người sử dụng

| Người sử dụng hoặc tình huống | Câu hỏi cần hỏi | Hệ quả thiết kế có thể có |
| --- | --- | --- |
| Phân tích kinh doanh | Cần so sánh bao nhiêu kỳ, dùng phân loại hiện tại hay lịch sử? | Giữ sự kiện và thuộc tính lịch sử tương ứng |
| Người xem báo cáo đã công bố | Cần xem số hiện đã điều chỉnh hay số đã xem trước đây? | Giữ phiên bản đầu ra hoặc khả năng tái tạo lần chốt |
| Nhóm vận hành | Thường phát hiện và sửa lỗi sau bao lâu? | Cửa sổ đầu vào phục vụ chạy lại |
| Nhóm mô hình học máy | Cần biết thông tin nào đã có tại thời điểm dự đoán? | Giữ lịch sử có hiệu lực và tránh sử dụng thông tin tương lai |
| Người điều tra chất lượng | Cần truy về bản ghi nguồn đến mức nào? | Metadata, dữ liệu gốc, lineage và lịch sử lần chạy |
| Nhóm quản trị | Dữ liệu được phép giữ bao lâu và ở phạm vi nào? | Chính sách vòng đời, xóa, hạn chế truy cập |

Không nên mặc định mọi nhóm cần cùng thời hạn. Bảng chi tiết chứa thông tin định danh có thể có chính sách khác bảng tổng hợp, nhưng việc tổng hợp không tự bảo đảm dữ liệu đã không còn nhạy cảm. Phạm vi sử dụng phải được đánh giá theo nội dung thực tế.

## 6. Tái xử lý có nhiều điểm xuất phát

Tái xử lý là thực hiện lại một phần xử lý để sửa, bổ sung hoặc tạo lại kết quả. Trong bài này, các thuật ngữ sau được dùng theo ý nghĩa thực hành:

- **Chạy lại tác vụ:** thực hiện lại một lần xử lý hoặc phạm vi đã định.
- **Backfill:** bổ sung hoặc tính lại dữ liệu cho một giai đoạn quá khứ.
- **Phát lại từ nguồn:** đọc lại dữ liệu hoặc thay đổi được nguồn còn giữ.
- **Tái tạo đầu ra:** xây lại sản phẩm từ lớp dữ liệu đủ điều kiện được chọn.

Nhóm cần thống nhất cách gọi và phạm vi, vì các công cụ có thể dùng những thuật ngữ này khác nhau.

```mermaid
flowchart LR
    A[Nguồn còn khả năng đọc lại] --> B[Dữ liệu tiếp nhận gốc]
    B --> C[Dữ liệu chuẩn hóa]
    C --> D[Mô hình nghiệp vụ]
    D --> E[Tổng hợp và sản phẩm cung cấp]
    B -. Sửa cách đọc hoặc chuẩn hóa .-> C
    C -. Sửa mô hình .-> D
    D -. Sửa công thức tổng hợp .-> E
```

Điểm xuất phát quyết định những lỗi có thể sửa. Nếu bảng chuẩn hóa đã làm mất một trường của bản ghi gốc, chạy lại từ bảng chuẩn hóa không thể sửa một quy tắc cần trường đã mất đó.

### 6.1. Phân loại nhu cầu tái xử lý

| Tình huống | Điểm xuất phát cần xem xét | Phụ thuộc cần giữ |
| --- | --- | --- |
| Tác vụ tổng hợp thất bại | Bảng nghiệp vụ hoặc bảng chuẩn hóa | Phạm vi đầu vào, logic và cấu hình ghi |
| Công thức chỉ số sai | Mô hình nghiệp vụ đủ chi tiết | Trường cần tính, định nghĩa, phiên bản logic |
| Chuẩn hóa sai múi giờ | Dữ liệu có thời gian gốc và thông tin múi giờ cần thiết | Biểu diễn gốc, quy tắc chuyển đổi |
| Đọc sai cấu trúc bản ghi | Dữ liệu tiếp nhận gốc | Payload, schema hoặc bộ giải mã phù hợp |
| Bỏ sót thay đổi tại nguồn | Nguồn còn đọc lại được hoặc bản sao đầy đủ | Snapshot nền, nhật ký thay đổi, vị trí đọc |
| Thêm thuộc tính chưa từng thu thập | Nguồn hoặc nguồn bổ sung có lịch sử | Giá trị lịch sử thực sự tồn tại |

Nếu dữ liệu chưa từng được tạo hoặc lưu ở bất kỳ nơi nào có thể truy cập, không thể bảo đảm khôi phục lịch sử chỉ bằng việc triển khai một pipeline mới.

## 7. Muốn tái tạo kết quả phải giữ cả những phụ thuộc cần thiết

Dữ liệu gốc là một điều kiện quan trọng nhưng không phải điều kiện duy nhất. Tùy mức tái tạo được yêu cầu, còn cần:

- Phiên bản mã biến đổi và cấu hình có ảnh hưởng đến kết quả.
- Lược đồ, cách giải mã, đơn vị và quy ước thời gian của dữ liệu.
- Bảng tham chiếu, danh mục và lịch sử thuộc tính cần để kết hợp.
- Thời điểm chốt, tập đầu vào hoặc snapshot đã được sử dụng.
- Quy tắc xử lý trùng, thứ tự phiên bản và bản ghi xóa.
- Thông tin về lần chạy, phạm vi và trạng thái công bố.
- Môi trường thực thi hoặc các phụ thuộc phần mềm cần thiết khi yêu cầu tái tạo đòi hỏi điều đó.

Có thể phân biệt hai mức cam kết:

1. **Tính lại theo quy tắc hiện hành:** dùng dữ liệu quá khứ để tạo kết quả theo logic đang được chấp nhận hôm nay.
2. **Tái hiện lần công bố cũ:** tạo lại hoặc truy xuất kết quả mà người dùng đã nhận tại một thời điểm trước đó.

Mức thứ hai thường cần kiểm soát phiên bản chặt hơn. Ngay cả khi dữ liệu và mã còn đủ, kết quả có thể khác nếu phép tính phụ thuộc vào thời gian chạy hiện tại, nguồn tham chiếu luôn thay đổi hoặc thao tác không xác định thứ tự ổn định. Những yếu tố này cần được xác định và kiểm soát theo yêu cầu sản phẩm.

### 7.1. Lưu thay đổi cần có trạng thái nền

Để xây lại trạng thái hiện hành từ CDC, thường cần một trạng thái nền phù hợp cùng những thay đổi sau trạng thái nền đó. Nếu xóa toàn bộ thay đổi cũ mà không giữ snapshot hoặc trạng thái nền đủ dùng, một thực thể không thay đổi trong thời gian dài có thể biến mất khỏi quá trình tái tạo.

Tương tự, không được xóa thông tin về bản ghi đã bị loại mà không hiểu cơ chế phát lại. Trong một số thiết kế, mất dấu xóa có thể khiến dữ liệu cũ xuất hiện trở lại khi đọc lại hoặc kết hợp với trạng thái không còn đồng bộ.

Thời hạn giữ checkpoint, metadata và trạng thái phục hồi phải được xem cùng thời hạn giữ dữ liệu nguồn. Một checkpoint hợp lệ về mặt định dạng vẫn không giúp tiếp tục đọc nếu nguồn đã xóa đoạn nhật ký tương ứng.

## 8. Tính thời gian lưu từ cửa sổ tái xử lý

Không nên lấy thời gian lưu bằng đúng số ngày người dùng muốn sửa. Một tác vụ có thể cần dữ liệu tham chiếu cũ hơn giai đoạn đầu ra, có thời gian chờ và mất nhiều ngày để hoàn tất.

Với một tình huống đơn giản, có thể ước lượng:

```text
Thời gian đầu vào phải còn khả dụng
    >= tuổi lớn nhất của giai đoạn cần sửa khi yêu cầu được tạo
       + khoảng nhìn lùi bổ sung của logic
       + thời gian chờ thực hiện
       + thời gian thực hiện
       + biên dự phòng
```

Công thức chỉ có ý nghĩa khi các đại lượng cùng được quy về một trục thời gian phù hợp và thời điểm xóa được xác định rõ. Nếu dữ liệu được khóa hoặc chụp riêng cho lần chạy, cần mô tả cơ chế đó thay vì giả định tác vụ sẽ luôn đọc được tệp trong lúc chúng bị dọn.

### 8.1. Ví dụ ước lượng có giả định rõ ràng

Giả sử một sản phẩm cần:

- Cho phép yêu cầu sửa một ngày đầu ra có tuổi tối đa 30 ngày tại lúc tạo yêu cầu.
- Logic cần dữ liệu từ 7 ngày trước ngày đầu ra sớm nhất cần sửa.
- Thời gian chờ tối đa 1 ngày.
- Thời gian chạy tối đa 2 ngày.
- Biên dự phòng 3 ngày.

Với giả định dữ liệu được ghi nhận cùng ngày nghiệp vụ, thời hạn tính theo tuổi dữ liệu trên cùng trục ngày và cơ chế xóa có thể ảnh hưởng trong lúc chạy, khoảng khả dụng tối thiểu theo mô hình đơn giản này là:

```text
30 + 7 + 1 + 2 + 3 = 43 ngày
```

43 ngày chưa phải chính sách cuối cùng. Nhóm còn phải kiểm tra độ trễ nguồn, mốc tính thời hạn, giờ dọn, phụ thuộc danh mục và những yêu cầu khác. Nếu một nhu cầu độc lập đòi tái tạo từ cùng lớp dữ liệu cho 90 ngày, nhu cầu dài hơn đó cũng phải được đáp ứng hoặc được giới hạn rõ.

## 9. Ví dụ: giữ báo cáo 24 tháng nhưng dữ liệu gốc 90 ngày

Tình huống sau là giả định học tập. Một nhóm thiết kế chính sách dự kiến:

| Tập dữ liệu | Phạm vi dự kiến | Mục đích |
| --- | --- | --- |
| Bản ghi tiếp nhận gốc | 90 ngày từ thời điểm nhận | Điều tra lỗi đọc, chuẩn hóa lại trong phạm vi còn dữ liệu |
| Chi tiết đơn hàng chuẩn hóa | 25 tháng theo ngày nghiệp vụ | Tái tính mô hình và tổng hợp trong phạm vi được hỗ trợ |
| Lịch sử danh mục cần cho phép nối | Bao phủ đầy đủ các ngày của dữ liệu chi tiết cần phân tích | Phân tích theo thuộc tính có hiệu lực |
| Bảng tổng hợp phục vụ | 24 tháng theo ngày nghiệp vụ | Báo cáo so sánh |
| Dữ liệu nguồn có thể phát lại | 7 ngày theo khả năng nguồn trong tình huống | Phục hồi một số gián đoạn thu thập |
| Phiên bản đầu ra đã công bố | Chưa quyết định | Cần khảo sát nhu cầu xem lại số cũ |

25 tháng chi tiết là một lựa chọn minh họa, không tự bảo đảm đủ cho mọi phép tính 24 tháng. Một chỉ số cần nhìn lùi thêm 12 tháng hoặc phép nối với lịch sử xa hơn có thể yêu cầu khoảng đầu vào lớn hơn.

### 9.1. Nhu cầu A: sửa công thức tổng hợp cho 18 tháng

Nếu bảng chi tiết chuẩn hóa còn đầy đủ các trường cần thiết, lịch sử tham chiếu còn đủ và quy tắc tính mới được chấp nhận, có thể tái tính từ lớp chuẩn hóa. Không nhất thiết phải đọc lại bản ghi gốc.

Tuy nhiên, cần xác minh rằng lỗi không nằm trong chính lớp chuẩn hóa. Nếu số tiền đã bị chuẩn hóa sai và biểu diễn gốc đã bị loại, dữ liệu chuẩn hóa không phải đầu vào đủ tin cậy cho việc sửa đó.

### 9.2. Nhu cầu B: sửa cách đọc một trường trong payload của 120 ngày trước

Dữ liệu gốc chỉ giữ 90 ngày từ lúc nhận; nguồn chỉ có khả năng đọc lại 7 ngày. Nếu payload đó đã hết thời hạn ở cả hai nơi và không có bản sao phù hợp khác, hệ thống không thể cam kết chạy lại từ payload cho toàn bộ phạm vi 120 ngày.

Giữ bảng tổng hợp 24 tháng không giải quyết khoảng trống này. Nhóm phải làm rõ khả năng lấy lại từ nguồn khác, mức sửa có thể thực hiện từ dữ liệu còn lại hoặc giới hạn không thể khôi phục. Không nên tạo dữ liệu giả để làm cho lịch sử trông như đã được tái tạo đầy đủ.

### 9.3. Nhu cầu C: xem đúng báo cáo đã công bố sáu tháng trước

Bảng tổng hợp hiện tại có thể đã được cập nhật nhiều lần theo dữ liệu mới. Nếu chưa giữ phiên bản công bố hoặc đủ trạng thái để tái hiện, yêu cầu này chưa được đáp ứng dù dữ liệu sáu tháng trước vẫn hiện diện.

Cần quyết định có giữ snapshot đầu ra, metadata lần công bố hay một cơ chế phiên bản khác. Quyết định phải gắn với phạm vi dữ liệu, thời hạn và chi phí phù hợp.

### 9.4. Nhu cầu D: thêm thuộc tính chưa từng thu thập

Nếu người dùng muốn phân tích lịch sử theo một thuộc tính mới mà nguồn trước đây không ghi hoặc không còn giữ, việc bổ sung cột hôm nay không tự điền đúng giá trị cho 24 tháng trước.

Các lựa chọn có thể là tìm nguồn lịch sử đáng tin, giới hạn phân tích từ thời điểm bắt đầu thu thập hoặc thể hiện rõ phần chưa biết. Không nên dùng giá trị hiện tại để thay thế lịch sử mà không công bố giả định và được chủ sở hữu chấp nhận.

## 10. Thiết kế chính sách theo từng lớp dữ liệu

Một ma trận lưu giữ nên bao gồm cả nội dung được giữ và hành vi khi hết hạn:

| Thuộc tính chính sách | Nội dung cần ghi |
| --- | --- |
| Phạm vi | Tập dữ liệu, trường, bảng, tệp hoặc phiên bản nào chịu chính sách |
| Mục đích | Phân tích, điều tra, tái xử lý, phục hồi hay tái hiện công bố |
| Mốc tính | Ngày nghiệp vụ, thời điểm nhận, thời điểm tạo phiên bản hoặc mốc khác |
| Thời hạn | Khoảng thời gian và quy ước biên |
| Ngoại lệ | Dữ liệu đến muộn, yêu cầu giữ riêng, lần chạy đang dùng đầu vào |
| Cách thực thi | Tác vụ dọn, cơ chế vòng đời, xóa phiên bản hoặc lưu trữ khác |
| Phụ thuộc | Tệp nền, snapshot, bảng tham chiếu, metadata và dữ liệu dẫn xuất |
| Chủ sở hữu | Người chấp nhận chính sách và người vận hành |
| Bằng chứng | Nhật ký thực thi, kiểm tra còn dữ liệu cần giữ và kiểm tra đã dọn |

### 10.1. Dữ liệu hiện hành có thể tồn tại lâu hơn cửa sổ thay đổi

Một khách hàng được tạo hai năm trước nhưng vẫn đang hoạt động có thể vẫn cần nằm trong bảng khách hàng hiện hành, dù nhật ký thay đổi chỉ giữ 90 ngày. Không nên xóa thực thể hiện hành chỉ vì thời điểm cập nhật cuối đã cũ hơn thời hạn giữ nhật ký.

Chính sách phải phân biệt bản ghi đại diện cho trạng thái đang dùng với các phiên bản cũ hoặc bản ghi thay đổi đã hết mục đích. Điều này đặc biệt quan trọng khi cùng một trường thời gian đang được dùng cho cả xử lý tăng dần và dọn dữ liệu.

### 10.2. Dữ liệu dẫn xuất và bản sao cũng thuộc phạm vi quản lý

Xóa dữ liệu ở vùng gốc không tự xóa nó khỏi bảng chuẩn hóa, bảng phục vụ, bản xuất, bộ nhớ đệm, snapshot hoặc bản sao lưu. Cần xác định đường đi của dữ liệu và chính sách tương ứng cho từng bản sao có liên quan.

Nếu dữ liệu đã được loại khỏi hệ thống phục vụ, quy trình phục hồi hoặc phát lại phải tránh đưa nó trở lại ngoài ý muốn. Tùy yêu cầu quản trị, có thể cần áp dụng lại các quyết định loại bỏ trong lúc phục hồi.

Các yêu cầu cụ thể về lưu giữ và xóa phải được người có thẩm quyền trong tổ chức xác định. Không nên tự suy ra một thời hạn chung từ loại công nghệ hoặc từ ví dụ học tập.

## 11. Tái xử lý an toàn là một yêu cầu vận hành

Có đủ đầu vào chưa có nghĩa là nên chạy lại trực tiếp trên bảng người dùng đang đọc. Cần thiết kế cả cách tính và cách công bố.

Một quy trình tham khảo:

1. Xác định lỗi hoặc thay đổi, phạm vi thời gian và sản phẩm bị ảnh hưởng.
2. Chọn điểm bắt đầu tái xử lý và xác minh đầu vào còn đầy đủ.
3. Ghi nhận phiên bản logic, cấu hình, dữ liệu tham chiếu và điều kiện chốt.
4. Bảo vệ tập đầu vào cần dùng khỏi cơ chế dọn trong thời gian thực hiện, theo cơ chế được phép.
5. Tính lại trong phạm vi kiểm soát, có thể dùng vùng tạm hoặc phiên bản đầu ra riêng.
6. Kiểm tra grain, khóa, quy tắc và đối soát khác biệt.
7. Công bố kết quả theo cách tránh để người dùng nhìn thấy trạng thái dở dang, trong khả năng nền tảng hỗ trợ.
8. Cập nhật metadata, trạng thái lần chạy và thông tin cho người dùng liên quan.
9. Kết thúc những ngoại lệ giữ dữ liệu tạm khi không còn cần thiết.

Trong một hệ thống dùng dbt, phần mô hình và phụ thuộc có thể được quản lý trong mã; một tác vụ Spark có thể thực hiện xử lý dữ liệu lớn. Công cụ điều phối quản lý thứ tự và trạng thái chạy. Các cơ chế này phải đi cùng hợp đồng đầu vào, quyền, giới hạn tài nguyên và quy tắc công bố.

### 11.1. Tránh ghi trùng và xung đột với luồng đang chạy

Chạy lại cùng đầu vào không nên làm tăng tổng chỉ vì nạp thêm lần nữa. Cần cơ chế phù hợp như cập nhật theo khóa, ghi đè phạm vi xác định hoặc công bố một phiên bản đầu ra đã kiểm tra.

Nếu luồng liên tục và backfill cùng ghi vào một bảng, phải xử lý xung đột, thứ tự cập nhật và việc chọn phiên bản dữ liệu. Một backfill dùng trạng thái cũ không được ghi đè một trạng thái mới hơn mà không có quy tắc rõ ràng.

Cũng cần phân biệt ngày dùng để chọn phạm vi chạy lại với ngày bản ghi được tiếp nhận. Một lần chạy theo phân vùng tiếp nhận hôm nay có thể tác động đến nhiều ngày nghiệp vụ trong quá khứ.

## 12. Viết yêu cầu có thể kiểm tra

Các yêu cầu dưới đây minh họa cách diễn đạt; con số là giả định, cần được thay bằng thỏa thuận của sản phẩm thực tế.

| Mã | Yêu cầu | Bằng chứng kiểm tra |
| --- | --- | --- |
| H01 | Sản phẩm phục vụ cho phép truy vấn 24 tháng nghiệp vụ gần nhất theo quy ước tháng đã ghi rõ | Truy vấn tại các mốc biên, kiểm tra ngày cũ nhất được hỗ trợ |
| H02 | Chi tiết cần cho phép nối lịch sử được giữ đủ cùng dữ liệu tham chiếu có hiệu lực tương ứng | Kịch bản thay đổi thuộc tính và đối soát lịch sử |
| R01 | Payload tiếp nhận được giữ 90 ngày từ `ingested_at` theo quy ước dọn đã công bố | Kiểm tra bản ghi đến muộn và bản ghi tại biên thời hạn |
| P01 | Có thể tái tính chỉ số 18 tháng từ lớp chuẩn hóa khi các trường đầu vào cần thiết còn đủ | Thực hiện một lần tái tính đại diện, kiểm tra kết quả và thời gian |
| P02 | Chạy lại cùng phạm vi, đầu vào và logic không tạo trùng | So sánh sau hai lần thực hiện |
| P03 | Lần chạy lại không công bố một phần kết quả như sản phẩm hoàn tất | Kiểm tra tình huống thất bại giữa quá trình |
| G01 | Hết thời hạn, dữ liệu được dọn theo chính sách và không bị phục hồi ngoài quy tắc đã thống nhất | Nhật ký dọn và kịch bản phục hồi liên quan |

Nên có cả kiểm tra “dữ liệu cần giữ vẫn còn” lẫn “dữ liệu cần dọn đã được xử lý”. Chỉ kiểm tra dung lượng giảm không chứng minh chính sách đúng; dung lượng có thể giảm vì đã xóa cả đầu vào của một lần tái xử lý còn cần thiết.

## 13. Những lỗi thiết kế thường gặp

| Lỗi | Hệ quả | Cách phòng tránh |
| --- | --- | --- |
| Dùng một thời hạn chung cho mọi lớp | Không đủ khả năng sửa lỗi hoặc lưu quá nhiều dữ liệu không cần thiết | Xác định mục đích và điểm tái xử lý cho từng lớp |
| Đồng nhất lịch sử báo cáo với lịch sử đầu vào | Có số quá khứ nhưng không tính lại được | Lập ma trận khả năng tái tạo theo từng loại thay đổi |
| Chỉ giữ dữ liệu mà bỏ logic và tham chiếu | Không tái hiện đúng kết quả | Quản lý phiên bản và phụ thuộc cần thiết |
| Xóa nhật ký mà không giữ trạng thái nền | Không xây lại được thực thể lâu không thay đổi | Thiết kế snapshot nền và chuỗi thay đổi phù hợp |
| Dọn theo ngày nghiệp vụ mà bỏ qua dữ liệu đến muộn | Mất bản ghi vừa nhận cần để điều chỉnh | Ghi rõ mốc tính và ngoại lệ |
| Tin rằng time travel tồn tại mãi | Không đọc được phiên bản sau khi dữ liệu liên quan bị dọn | Kiểm tra cửa sổ và cơ chế dọn của nền tảng |
| Chạy backfill trực tiếp không kiểm soát | Trùng, xung đột hoặc công bố kết quả dở dang | Kiểm soát phạm vi, phiên bản, ghi và công bố |
| Giữ dữ liệu nhưng không từng thử khôi phục | Cam kết không được kiểm chứng | Thực hiện kịch bản phục hồi và tái xử lý đại diện |

## 14. Bài tập tự đánh giá

Một nền tảng giữ bảng tổng hợp 36 tháng, bảng chi tiết chuẩn hóa 13 tháng và payload gốc 60 ngày từ lúc nhận. Nguồn chỉ có thể phát lại 10 ngày. Bảng danh mục sản phẩm chỉ giữ phân loại hiện tại. Người dùng đưa ra ba yêu cầu:

1. Sửa công thức tổng hợp cho 12 tháng gần nhất; công thức mới chỉ dùng các trường vẫn còn trong bảng chi tiết và không cần lịch sử danh mục.
2. Sửa cách giải mã payload cho dữ liệu được nhận 100 ngày trước.
3. Phân tích toàn bộ 36 tháng theo nhóm sản phẩm có hiệu lực tại thời điểm bán.

Hãy xác định yêu cầu nào có cơ sở thực hiện từ dữ liệu hiện có, yêu cầu nào thiếu đầu vào và cần hỏi thêm điều gì. Sau đó đề xuất hai thay đổi cho hồ sơ yêu cầu lưu giữ, không mặc định phải tăng mọi thời hạn.

**Gợi ý tự đối chiếu:**

- Yêu cầu 1 có cơ sở thực hiện từ bảng chi tiết 13 tháng, nhưng vẫn cần xác minh phạm vi ngày, độ đầy đủ, phụ thuộc, nguồn gốc lỗi và thời gian chạy. Chỉ giữ đủ khoảng dữ liệu chưa tự chứng minh tác vụ sẽ hoàn tất trong mục tiêu vận hành.
- Yêu cầu 2 không được bảo đảm bởi chính sách đã nêu: payload nhận 100 ngày trước đã ngoài 60 ngày và nguồn chỉ phát lại 10 ngày. Cần kiểm tra có nguồn hoặc bản sao phù hợp khác không; bảng tổng hợp 36 tháng không thay thế payload.
- Yêu cầu 3 chưa được đáp ứng bởi dữ liệu đã mô tả. Chi tiết chỉ còn 13 tháng, bảng tổng hợp có thể không giữ đủ chiều cần phân tích lại và danh mục không có lịch sử hiệu lực. Không thể mặc định phân loại hiện tại chính là phân loại lịch sử.
- Những thay đổi hợp lý có thể là phân biệt rõ cam kết tái tính từ từng lớp, bổ sung lịch sử danh mục cho nhu cầu đã được chấp nhận hoặc giới hạn phạm vi sản phẩm. Nếu mở rộng lưu giữ, cần gắn với mục đích, chi phí, quyền và chính sách quản trị, thay vì chỉ tăng số ngày cho tất cả dữ liệu.
