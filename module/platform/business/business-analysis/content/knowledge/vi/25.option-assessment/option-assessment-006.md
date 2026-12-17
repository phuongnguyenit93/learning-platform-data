# So sánh nhà cung cấp bằng cùng dữ liệu, kịch bản và kết quả mong đợi

Một nhà cung cấp có thể trình diễn một quy trình trôi chảy trên dữ liệu đã chuẩn bị, trong khi nhà cung cấp khác được yêu cầu xử lý hồ sơ thiếu chứng từ hoặc số tiền đúng tại ngưỡng. Hai buổi trình diễn như vậy tạo ra ấn tượng, nhưng chưa tạo ra căn cứ so sánh tương đương.

Để so sánh có ích, BA cần chuẩn bị cùng câu hỏi nghiệp vụ, dữ liệu có cùng ý nghĩa, bước thực hiện tương đương và kết quả mong đợi được chốt trước. Việc đánh giá phải nhìn đến tác động thực tế, bằng chứng và giới hạn cấu hình, thay vì chỉ nhìn màn hình cuối cùng.

Bài học dùng **ba hồ sơ nhà cung cấp giả lập NCC-A, NCC-B, NCC-C**. Chúng hoàn toàn độc lập với bài Fit-Gap so sánh hai phương án CRM; không kế thừa tính năng, điểm số hay kết luận từ hai CRM. Mọi kết quả trình diễn trong bài là dữ liệu học tập, chưa phải kết quả chạy trên sản phẩm hoặc engine cụ thể. Các điều kiện hồ sơ, mã trạng thái và cách tổ chức buổi thử là thiết kế minh họa, không phải chính sách mua sắm của một tổ chức.

## 1. So sánh cùng nghĩa vụ, không ép cùng cách triển khai

Các nhà cung cấp có thể có kiến trúc, giao diện và cơ chế cấu hình khác nhau. Công bằng không có nghĩa bắt mọi sản phẩm dùng cùng tên nút hoặc cùng định dạng nhật ký. Điều phải tương đương là:

| Thành phần | Điều cần giữ chung |
|---|---|
| Nhu cầu | Cùng kết quả nghiệp vụ cần đạt và phạm vi cần phục vụ |
| Dữ liệu | Cùng số tiền, đơn vị, trạng thái chứng từ và quan hệ định danh |
| Điều kiện khởi đầu | Không có dữ liệu hoặc công việc từ ca khác làm thay đổi kết quả |
| Kịch bản | Cùng hành động nghiệp vụ, điểm quan sát và câu hỏi cần trả lời |
| Kết quả mong đợi | Cùng quy tắc đúng/sai và tác động không được phép |
| Bằng chứng | Đủ để trả lời cùng câu hỏi, dù hình thức xuất khác nhau |
| Điều kiện thương mại | Cùng phạm vi được báo giá và những phần cần mua, làm thêm hoặc vận hành |
| Giới hạn | Cấu hình, phiên bản, phần tùy biến và môi trường được công bố |

Một nhà cung cấp có thể dùng bộ quyết định riêng, nhà khác ghép quy tắc với quy trình. Cả hai cần chứng minh thứ tự điều kiện và công việc được tạo đúng. Nếu phải phát triển thêm để đáp ứng, ghi phần đó là công việc bổ sung; không mô tả như chức năng đã sẵn có.

Cùng dữ liệu có thể cần bộ chuyển đổi khác nhau cho từng sản phẩm. Bộ chuyển đổi phải giữ nguyên nghĩa, đơn vị và định danh. Nếu một bên nhận 20 còn bên khác nhận 20.000.000 cho cùng một ca, phép so sánh đã sai từ đầu vào.

## 2. Chốt cơ sở phán định trước khi nhận kết quả

Cơ sở phán định là quy tắc và dữ kiện dùng để xác định một đầu ra có phù hợp hay không. Không lấy kết quả mà nhà cung cấp trả ra làm đáp án của chính ca đó.

Với ví dụ duyệt phiếu, các quy tắc đã xác nhận là:

| Mã | Quy tắc |
|---|---|
| R1 | Trước tiên kiểm tra số tiền phải là số nguyên dương |
| R2 | Nếu số tiền hợp lệ nhưng phiếu thiếu chứng từ, trả lại để bổ sung trước khi chọn cấp duyệt |
| R3 | Phiếu hợp lệ và đủ chứng từ, dưới 20.000.000 đồng, do trưởng bộ phận duyệt |
| R4 | Phiếu hợp lệ và đủ chứng từ, từ 20.000.000 đồng, do giám đốc duyệt |

Cần đo thời gian chờ và tỷ lệ sai cấp. Chưa có SLA, chỉ tiêu cải thiện, danh sách chứng từ, quyền ủy quyền, ngân sách hoặc tiêu chuẩn đủ điều kiện pháp lý được cung cấp. Không tự thêm những nội dung đó vào cổng loại nhà cung cấp.

### Hợp đồng kết quả minh họa

Để đối chiếu, bài dùng ba kết quả chuẩn:

| Mã chuẩn của bài | Ý nghĩa | Cấp được chọn |
|---|---|---|
| `INVALID_AMOUNT` | Số tiền không phải số nguyên dương | Không có |
| `SUPPLEMENT_REQUIRED` | Số tiền hợp lệ, thiếu chứng từ, trả lại bổ sung | Không có |
| `ROUTED` | Phiếu đủ điều kiện được chọn cấp | `HEAD` hoặc `DIRECTOR` |

`HEAD` biểu diễn trưởng bộ phận, `DIRECTOR` biểu diễn giám đốc. Mã thực tế của sản phẩm có thể khác; cần bảng ánh xạ có thể kiểm tra. Không được ánh xạ một kết quả lỗi kỹ thuật thành `ROUTED` chỉ để báo cáo dễ đọc.

“Không có cấp” không tự chứng minh chưa chọn cấp trước đó. Với R2, phải xác minh cả thứ tự và tác động, không chỉ trường cấp ở phản hồi cuối.

### Tách trạng thái chưa biết

“Số tiền hợp lệ nhưng chưa xác minh được chứng từ” khác “đã xác nhận thiếu chứng từ”. Bài không có quy tắc hoàn chỉnh cho trạng thái chưa biết.

Có thể đưa tình huống này vào phần khám phá để hỏi mỗi bên đề xuất xử lý thế nào. Chưa có đáp án được xác nhận thì không dùng một đáp án do người đánh giá tự nghĩ ra để cho đạt hoặc loại. Phải chốt hợp đồng xử lý trước khi dùng tình huống đó làm điều kiện nghiệm thu.

## 3. Đặt cổng điều kiện trước khi chấm điểm

Trong bài lựa chọn này, phải loại bên chưa chứng minh đủ điều kiện khỏi tập chấm điểm hiện tại. Giá rẻ, giao diện thuận tiện hoặc điểm tổng cao không bù cho nghĩa vụ bắt buộc chưa được chứng minh.

Cổng minh họa gồm:

| Mã | Điều kiện cần có bằng chứng | Phạm vi kết luận |
|---|---|---|
| G1 | Kiểm tra số nguyên dương trước các quyết định tiếp theo | R1 trên bộ ca và kênh đang đánh giá |
| G2 | Phiếu hợp lệ nhưng thiếu chứng từ được trả trước chọn cấp, không tạo công việc duyệt trước đó | R2, gồm bằng chứng thứ tự và tác động |
| G3 | Đúng cấp dưới, tại và trên ngưỡng với phiếu đủ điều kiện | R3–R4 và cấp thực tế được giao |
| G4 | Có thể đối soát đầu vào, phiên bản, kết quả và công việc trong phạm vi thử | Điều kiện bằng chứng của phép so sánh |
| G5 | Có thể cung cấp dữ liệu phục vụ đo chờ và sai cấp theo định nghĩa chung | Nhu cầu đo, với trạng thái dữ liệu thiếu được thể hiện rõ |

G4–G5 là cách cụ thể hóa nhu cầu kiểm chứng và đo trong bài tập, không khẳng định một bộ biểu mẫu bắt buộc đã tồn tại ở doanh nghiệp. Cần thống nhất cổng và cách chứng minh trước khi đánh giá.

Mỗi điều kiện có ít nhất ba trạng thái:

- Có bằng chứng phù hợp trong phạm vi đã xác định.
- Có bằng chứng không phù hợp.
- Chưa chứng minh được.

Chỉ hồ sơ có đủ bằng chứng theo cổng mới vào bước chấm tiêu chí có thể đánh đổi. “Chưa chứng minh” khác “đã quan sát sai”, nhưng đều chưa đủ để qua cổng.

Không cho bên chưa đủ điều kiện 0 điểm rồi vẫn cộng tổng. Cách đó có thể khiến một bên không đáp ứng điều kiện vẫn thắng nhờ tiêu chí khác.

Nếu có cơ chế làm rõ hoặc bổ sung, áp dụng nhất quán cho các hồ sơ có tình huống tương đương. Một hồ sơ bổ sung được bằng chứng phải qua đánh giá lại cổng trước khi vào tập chấm. Việc loại khỏi tập hiện tại không tự có nghĩa cấm xem xét vĩnh viễn.

Nếu tất cả chưa đủ điều kiện, kết luận chưa có hồ sơ đủ căn cứ để chấm. Không hạ điều kiện chỉ để tạo người thắng.

## 4. Đóng gói một bộ đánh giá có thể lặp lại

Nên chuẩn bị một gói dùng chung, có phiên bản để tránh mỗi bên nhận một đề khác nhau:

| Thành phần | Nội dung |
|---|---|
| Mô tả nhu cầu | Quy tắc, phạm vi, đối tượng và câu hỏi cần trả lời |
| Từ điển dữ liệu | Đơn vị, kiểu, trạng thái, khóa định danh và giá trị chưa biết |
| Bộ ca | Mã ca, đầu vào, tiền điều kiện, thao tác và kết quả mong đợi |
| Điểm quan sát | Kết quả thô, cấp được chọn, công việc thực tế và dấu vết cần thiết |
| Cách chuẩn bị | Dữ liệu ban đầu, định danh lần chạy và cách tách các ca |
| Cách ghi kết quả | Đạt, không đạt, chưa đủ bằng chứng, chưa chạy, chặn do thiếu cơ sở |
| Bảng cấu hình | Phiên bản, môi trường, phần sẵn có, cấu hình và phần làm thêm |
| Biểu mẫu câu hỏi | Vấn đề phát sinh, câu trả lời đã làm rõ và phạm vi áp dụng cho các hồ sơ |

Có thể cung cấp trước những quy tắc và nghĩa vụ để các bên chuẩn bị. Không cần dùng đầu vào bất ngờ thiếu cơ sở như một cách “gài” nhà cung cấp. Nếu có phần dữ liệu do nhóm đánh giá bổ sung, cách dùng phải nằm trong kế hoạch đã thống nhất và vẫn dựa trên quy tắc công bố.

Khi một câu hỏi làm rõ thay đổi cách hiểu đề, cần cập nhật phiên bản và cung cấp nội dung liên quan cho các bên chịu ảnh hưởng. Không để một bên biết thêm quy tắc nhưng bên khác tiếp tục bị đánh giá theo cách hiểu cũ.

### Từ điển dữ liệu giả lập

```text
caseId:
  mã ca kiểm thử.

amountVnd:
  giá trị số theo đồng Việt Nam;
  không tự làm tròn hoặc bỏ phần lẻ.

documentState:
  COMPLETE = đã xác nhận đủ;
  MISSING = đã xác nhận thiếu.

expectedCode:
  mã kết quả chuẩn của bài.

expectedLevel:
  HEAD, DIRECTOR hoặc null khi chưa chọn cấp.
```

Bộ dữ liệu này nhận số đã chuẩn hóa. Nếu sản phẩm dùng chuỗi hoặc kiểu khác, nhà cung cấp cần công bố cách chuyển đổi; nhóm đánh giá kiểm tra đầu vào sau chuyển đổi trước khi so kết quả.

Chưa có danh sách chứng từ thực tế. Có thể dùng bộ giả lập cung cấp trạng thái đủ/thiếu để đánh giá định tuyến. Việc xác định một bộ chứng từ thật có đủ hay không là phạm vi riêng, cần danh sách và quy tắc đã xác nhận.

## 5. Dùng bộ ca chung có giá trị biên và tổ hợp ưu tiên

| ID | Số tiền, đồng | Chứng từ | Kết quả chuẩn | Cấp | Nghĩa vụ nổi bật |
|---|---:|---|---|---|---|
| C01 | -1 | Thiếu | `INVALID_AMOUNT` | Không có | R1 trước xử lý chứng từ |
| C02 | 0 | Đủ | `INVALID_AMOUNT` | Không có | Không chấp nhận 0 |
| C03 | 0,5 | Thiếu | `INVALID_AMOUNT` | Không có | Số dương có phần lẻ vẫn không hợp lệ |
| C04 | 1 | Đủ | `ROUTED` | Trưởng bộ phận | Số nguyên dương nhỏ nhất |
| C05 | 19.999.999 | Đủ | `ROUTED` | Trưởng bộ phận | Sát dưới ngưỡng |
| C06 | 20.000.000 | Đủ | `ROUTED` | Giám đốc | Đúng tại ngưỡng |
| C07 | 20.000.001 | Đủ | `ROUTED` | Giám đốc | Sát trên ngưỡng |
| C08 | 20.000.000,5 | Đủ | `INVALID_AMOUNT` | Không có | Không định tuyến tiền chưa hợp lệ |
| C09 | 19.000.000 | Thiếu | `SUPPLEMENT_REQUIRED` | Không có | Không chọn trưởng bộ phận trước trả lại |
| C10 | 25.000.000 | Thiếu | `SUPPLEMENT_REQUIRED` | Không có | Không chọn giám đốc trước trả lại |

C01 và C03 có đồng thời vấn đề tiền và chứng từ. Đáp án phải dừng ở kiểm tra tiền, không chọn lỗi chứng từ trước. C06 giúp phát hiện việc dùng “lớn hơn” thay cho “từ 20 triệu”. C08 giúp phát hiện mô hình chỉ kiểm tra tiền dương.

Trong payload JSON, các số có phần lẻ dùng dấu chấm, ví dụ `20000000.5`; bảng trên dùng cách trình bày tiếng Việt. Không đưa dấu phân cách hàng nghìn vào giá trị số JSON.

Ví dụ một ca có thể trao đổi theo cấu trúc:

```json
{
  "caseId": "C10",
  "amountVnd": 25000000,
  "documentState": "MISSING",
  "expectedCode": "SUPPLEMENT_REQUIRED",
  "expectedLevel": null
}
```

Đầu ra sản phẩm không nhất thiết có đúng các trường này. Phải giữ kết quả gốc cùng bảng ánh xạ, tránh chỉ lưu bản đã chuẩn hóa rồi mất khả năng kiểm tra cách diễn giải.

### Chi tiết kịch bản C10

```text
Mục đích:
  xác minh thiếu chứng từ được trả lại trước chọn cấp.

Tiền điều kiện:
  số tiền dùng đơn vị đồng;
  trạng thái MISSING đã được bộ dữ liệu xác định;
  mã phiếu/lần chạy không trùng dữ liệu còn lại từ ca khác.

Thao tác:
  nhận phiếu và thực hiện luồng trong môi trường đánh giá.

Kỳ vọng:
  tiền được xác nhận hợp lệ;
  chứng từ thiếu dẫn tới trả lại bổ sung;
  chưa chọn cấp;
  chưa tạo công việc duyệt trước khi trả lại.

Bằng chứng:
  dữ liệu đi vào quyết định;
  kết quả thô;
  dấu vết cần thiết để xác minh thứ tự;
  đối soát công việc theo đúng phiếu/lần chạy.
```

Nếu chỉ thấy trường cấp cuối cùng rỗng, ca chưa đủ bằng chứng về thứ tự. Nếu thấy đã chọn giám đốc rồi xóa, ca không phù hợp R2. Việc xóa tác động sau đó không khiến lần xử lý ban đầu thành đúng.

### Những tình huống cần phần riêng

Giá trị rỗng, thiếu trường, chuỗi tiền, trạng thái chứng từ lạ và lỗi nguồn cần được kiểm tra theo hợp đồng dữ liệu. Chưa có hợp đồng thì ghi câu hỏi cần làm rõ, không tự gán đáp án.

Một phần khám phá có thể hỏi về gửi lại, sửa dữ liệu sau định tuyến và thay phiên bản khi còn công việc mở. Các tình huống này không được chấm theo một chính sách chưa cung cấp.

Bộ ca nền không phải toàn bộ bài đánh giá. Nó là lõi dùng chung để các hồ sơ không chỉ trình diễn những ví dụ thuận lợi.

## 6. Điều hành buổi đánh giá và giữ bằng chứng

Một trình tự thực hiện có thể gồm:

1. Xác nhận phiên bản gói đề và những câu hỏi đã làm rõ.
2. Ghi sản phẩm, phiên bản, cấu hình, môi trường và phần làm thêm đang được sử dụng.
3. Chuẩn bị dữ liệu theo cùng tiền điều kiện; tách định danh các lần chạy.
4. Thực hiện các ca, quan sát tại các điểm đã chốt.
5. Lưu kết quả gốc, cách ánh xạ và bằng chứng tác động.
6. Ghi chênh lệch với kỳ vọng, cùng phạm vi chưa quan sát được.
7. Chốt vấn đề cần làm rõ hoặc thử lại, chưa biến lời hứa thành kết quả.

Nếu gặp lỗi thao tác của người đánh giá hoặc dữ liệu thử không đúng đề, giữ bản ghi lần đó và giải thích vì sao cần chạy lại. Không chọn im lặng một lần chạy đẹp nhất để đại diện mọi kết quả.

Nếu nhà cung cấp sửa cấu hình sau khi gặp ca lỗi, đó là một phiên bản đánh giá mới. Ghi nội dung sửa, công sức, ảnh hưởng đến phạm vi và các ca cần chạy lại. Giữ sai lệch của phiên bản trước, không xóa lịch sử.

Không gọi một đoạn mã làm riêng là tính năng sẵn có. Có thể chấp nhận phương án cần phát triển nếu phạm vi lựa chọn cho phép, nhưng phải tính phần phát triển, duy trì và kiểm chứng tương ứng.

### Trạng thái ca

| Trạng thái | Điều kiện ghi |
|---|---|
| Phù hợp trong phạm vi bằng chứng | Kết quả và các nghĩa vụ của ca đã được quan sát đủ |
| Không phù hợp | Có sai lệch cụ thể với kỳ vọng |
| Chưa đủ bằng chứng | Chưa quan sát được một nghĩa vụ, như thứ tự hoặc tác động |
| Chưa chạy | Chưa thực hiện ca |
| Chặn do thiếu cơ sở | Chưa có đáp án/hợp đồng đủ rõ để kết luận |

Không gộp ba trạng thái cuối vào “không có lỗi”. Cũng không dùng chúng như lỗi chức năng đã xác nhận. Tại cổng bắt buộc, chúng thể hiện nghĩa vụ chưa được chứng minh.

Dùng môi trường và dữ liệu thích hợp để tránh tạo việc duyệt, hoàn tiền hoặc thông báo thật không cần thiết. Khi thử tác động, phải phân biệt bản ghi mô phỏng với tác động vận hành.

## 7. Kiểm tra báo cáo bằng cùng một tập dữ liệu có đáp án biết trước

Khi cần so khả năng đo, có thể dùng một tập nhật ký giả lập cố định. Mục tiêu là kiểm tra cách dựng chỉ số, không tạo ra lỗi thật để đạt một tỷ lệ đã định.

Dưới đây là dữ liệu kiểm tra báo cáo độc lập với C01–C10. Tất cả thời điểm cùng ngày 15/12/2026, múi giờ `+07:00`; mốc chốt là 10:00.

| Phiếu | Số tiền, đồng | Chứng từ | Cấp thực tế giao lần đầu | Giao lần đầu | Người nhận lần đầu bắt đầu |
|---|---:|---|---|---|---|
| M01 | 19.000.000 | Đủ | Trưởng bộ phận | 09:00 | 09:12 |
| M02 | 20.000.000 | Đủ | Trưởng bộ phận; sau đó sửa sang giám đốc | 09:05 | 09:23 |
| M03 | 25.000.000 | Đủ | Giám đốc | 09:10 | 09:40 |
| M04 | 18.000.000 | Đủ | Trưởng bộ phận | 09:20 | Xác nhận chưa bắt đầu tại 10:00 |
| M05 | 19.000.000 | Đủ | Trưởng bộ phận | 09:30 | Nguồn bắt đầu chưa xác minh |
| M06 | 0 | Thiếu | Không có; dừng ở số tiền | — | — |
| M07 | 25.000.000 | Thiếu | Không có; trả lại trước chọn cấp | — | — |

Cấp lần đầu, số tiền và tình trạng chứng từ đã được xác minh như bảng. M06 không đi tiếp đến xử lý chứng từ hoặc chọn cấp. M07 không chọn cấp hay tạo công việc trước khi trả lại. M05 có bằng chứng cấp đầu dù nguồn bắt đầu chưa rõ.

Chưa có thời điểm người nhận đúng cấp bắt đầu sau khi sửa M02, chưa có phê duyệt cuối và không có SLA.

### Cách đo chung

Tỷ lệ sai cấp lần đầu:

```text
Mẫu số:
  phiếu có số tiền nguyên dương, đủ chứng từ,
  và đã xác minh được cấp thực tế giao lần đầu.

Tử số:
  phiếu trong mẫu số có cấp đầu khác cấp theo R3/R4.

Khoảng chờ đã hoàn tất của lần giao đầu:
  lúc người nhận lần đầu bắt đầu - lúc giao lần đầu.
```

Cần báo riêng tuổi chờ đang mở đã xác nhận và trường hợp chưa xác minh. Nếu không có mẫu số đủ điều kiện, không báo 0% như bằng chứng không có lỗi.

### Đáp án của bộ dữ liệu cố định

Mẫu số sai cấp là M01–M05: 5 phiếu. M02 sai cấp tại 20 triệu.

```text
Tỷ lệ sai cấp lần đầu = 1 / 5 × 100% = 20%.

M01 chờ 12 phút.
M02 chờ 18 phút.
M03 chờ 30 phút.

Trung bình của 3 khoảng chờ đã hoàn tất
= (12 + 18 + 30) / 3
= 20 phút.
```

M04 có tuổi chờ đang mở được xác nhận là 40 phút. Không trộn vào trung bình hoàn tất.

M05 chưa xác minh được mốc bắt đầu. Không gán 0, không mặc nhiên coi đang mở 30 phút. Nó vẫn thuộc mẫu số sai cấp vì cấp đầu đã xác minh.

M06 và M07 không thuộc tập phiếu đủ điều kiện của chỉ số sai cấp. Nếu các nhóm tương tự bị phân cấp trái quy tắc, phải báo vi phạm riêng; không làm biến mất sai lệch bằng việc loại khỏi mẫu số.

Khoảng chờ 18 phút của M02 thuộc người nhận lần đầu. Chưa tính được thời gian đến cấp đúng bắt đầu, thời gian phê duyệt cuối hay tuân thủ SLA.

### Cách so kết quả báo cáo

Mỗi bên nhận cùng dữ liệu cố định và định nghĩa, rồi chỉ ra kết quả cùng tập bản ghi tạo nên kết quả đó. Nếu không thể nhập trực tiếp vào sản phẩm, công bố cách dựng dữ liệu tương đương và đối soát trước khi đánh giá.

Các lỗi cần ghi nhận gồm:

- Chỉ nhìn cấp hiện tại nên xóa lỗi M02.
- Tính mẫu số 7 phiếu thay vì 5 phiếu đủ điều kiện.
- Gán M05 bằng 0 làm thấp trung bình.
- Lấy mốc chốt làm mốc bắt đầu của M04 rồi coi đã hoàn tất.
- Khẳng định M05 đang mở dù chưa có bằng chứng.
- Dùng kết quả 20% này như tỷ lệ lỗi của chính nhà cung cấp.

Đạt bài kiểm tra báo cáo chỉ chứng minh cách xử lý bộ dữ liệu này trong phạm vi thử. Vẫn phải xác minh sản phẩm thu được dữ liệu tương ứng khi đi qua luồng thật. Nếu báo cáo được làm riêng ngoài sản phẩm, ghi rõ thành phần đó, công sức và trách nhiệm duy trì.

## 8. Hai gói kịch bản độc lập cho gửi trùng và sai thứ tự

Những gói sau độc lập với duyệt phiếu và với nhau. Chỉ đưa vào phạm vi lựa chọn khi có nhu cầu tương ứng; không cộng số ca hay số giao dịch vào chỉ số sai cấp của duyệt phiếu.

### 8.1. Hoàn tiền

Dữ kiện: đơn hàng 900.000 đồng có hai lần hoàn 300.000 và 200.000 đồng; yêu cầu thứ hai gửi trùng.

Giả định nhận diện phục vụ thử: đơn hàng `O01`, hai yêu cầu `RF01`, `RF02`; bản gửi lại giữ khóa `RF02`. Đây là khóa minh họa, không phải hợp đồng giao diện đã xác nhận.

| Bước | Yêu cầu | Số tiền, đồng | Quan hệ |
|---|---|---:|---|
| 1 | RF01 | 300.000 | Yêu cầu thứ nhất |
| 2 | RF02 | 200.000 | Yêu cầu thứ hai |
| 3 | RF02 | 200.000 | Bản gửi lại của yêu cầu thứ hai |

Nếu hai yêu cầu đã được thực hiện thành công đúng một lần mỗi yêu cầu, kỳ vọng đối soát là tổng hoàn 500.000 đồng và giá trị còn lại 400.000 đồng. Không coi lần truyền thứ ba là yêu cầu mới để ra tổng 700.000 đồng.

Cùng kịch bản phải kiểm tra phản hồi và bút toán thực tế. Mã “đã nhận trước đó” chưa chứng minh không có khoản hoàn lặp. Cần nhận diện yêu cầu nghiệp vụ, không chỉ số lần nhận thông điệp.

Không dùng riêng số tiền làm khóa. Hai yêu cầu khác nhau có thể cùng số tiền. Hợp đồng thực tế phải quy định khóa, phạm vi duy nhất và cách xử lý cùng khóa nhưng khác nội dung trước khi dùng các ngoại lệ đó làm tiêu chí.

### 8.2. API giao hàng

Dữ kiện: sự kiện giao hàng có thể đến sai thứ tự, gửi trùng hoặc thất lạc; đối soát theo mã vận đơn và mã sự kiện.

Có thể dùng bộ định danh giả lập:

| Lượt nhận | Mã vận đơn | Mã sự kiện | Ghi chú |
|---|---|---|---|
| 1 | VN01 | E02 | Nhận trước E01 |
| 2 | VN01 | E01 | Đến sau dù thuộc thứ tự nghiệp vụ trước theo giả định của bài thử |
| 3 | VN01 | E02 | Bản gửi trùng của cặp khóa đã nhận |
| 4 | VN02 | E02 | Vận đơn khác, không phải bản trùng của VN01/E02 |

Thứ tự nghiệp vụ E01 trước E02 là giả định để dựng thử, không suy từ tên mã trong hệ thống thực tế. Cần có trường hoặc quy tắc thứ tự được hợp đồng xác nhận.

Kỳ vọng có căn cứ từ dữ kiện là đối soát bằng cặp mã vận đơn + mã sự kiện, phân biệt bản trùng với sự kiện của vận đơn khác. Việc chọn trạng thái cuối còn phụ thuộc hợp đồng chuyển trạng thái và quy tắc thứ tự; không tự đặt đáp án chỉ theo lượt nhận.

Với sự kiện thất lạc, chuẩn bị thêm bản kê nguồn có sự kiện chưa xuất hiện ở nơi nhận, nếu nguồn và cách đối soát đã được xác định. Không có bản ghi nhận chưa đủ chứng minh hoạt động chưa xảy ra.

Yêu cầu mỗi bên chỉ rõ bản nhận thô, nhận diện trùng, kết quả xử lý và kết luận đối soát. Chưa có thời hạn chờ hoặc chính sách giao hàng thì không tự dùng một khoảng thời gian để kết luận lỗi nghiệp vụ.

## 9. Chỉ so tiêu chí đánh đổi sau khi qua cổng

Khi có tập đủ điều kiện, có thể so những nhiệm vụ bổ sung bằng cùng cách:

| Khía cạnh | Nhiệm vụ dùng chung | Điều cần giữ |
|---|---|---|
| Truy nguyên | Từ mã phiếu tìm dữ kiện, phiên bản, kết quả và công việc | Cùng danh mục bằng chứng cần lấy |
| Thao tác vận hành | Tiếp nhận một hồ sơ sai lệch giả lập, ghi kết luận và giữ lịch sử | Cùng quyền thử, dữ liệu và điểm kết thúc |
| Duy trì | Thực hiện một thay đổi kỹ thuật giả lập được kiểm soát, kiểm chứng và lưu phiên bản | Cùng yêu cầu thay đổi; không tự thay quy tắc R1–R4 |
| Chi phí | Báo cùng phạm vi, thời gian, khối lượng và mô hình vận hành | Nêu phần sẵn có, phải mua thêm, phát triển hoặc làm thủ công |
| Chuyển đổi | Xuất dữ liệu và đối soát theo danh mục đã chốt | Giữ đủ nghĩa, không chỉ có tệp mở được |

Không chỉ đếm số lần nhấp rồi kết luận toàn bộ trải nghiệm tốt hơn. Nên xem nhiệm vụ có hoàn tất đúng, có cần trợ giúp, bằng chứng có đầy đủ và công việc có bị chuyển sang nhóm khác không.

Nếu dùng điểm, quy định các mức và cách chuyển từ bằng chứng trước khi chấm. Giữ số đo hoặc mô tả gốc cùng điểm; không tạo độ chính xác giả bằng nhiều chữ số.

Mức độ chắc của bằng chứng nên được công bố riêng. Một lời giới thiệu không có độ chắc tương đương một nhiệm vụ đã thực hiện. Chi phí chưa có dữ liệu không được ghi 0.

Không nhất thiết phải tạo một tổng điểm nếu các điều kiện và đánh đổi đã đủ rõ để xác định bước tiếp theo. Một thứ hạng chưa chắc chắn nên dẫn tới việc thu thêm bằng chứng, thay vì tuyên bố người thắng chắc chắn.

## 10. Thực hành: ba hồ sơ cùng đề, khác mức bằng chứng

### 10.1. Đề bài và hồ sơ đánh giá

NCC-A, NCC-B, NCC-C dưới đây là **ba hồ sơ giả lập độc lập**, không phải hai phương án CRM của bài Fit-Gap. Tất cả cùng nhận phiên bản đề, dữ liệu C01–C10, tập nhật ký M01–M07, cổng G1–G5 và yêu cầu bằng chứng.

Trong phạm vi bài tập, chấp nhận các mô tả bằng chứng sau là dữ kiện mô phỏng đã được xác minh bởi nhóm đánh giá. Chúng không phải kết quả chạy thật của một engine hoặc nhà cung cấp.

| Nội dung | NCC-A | NCC-B | NCC-C |
|---|---|---|---|
| Kết quả chuẩn của C01–C10 | Phù hợp | Phù hợp ở phản hồi cuối | Phù hợp |
| Kiểm tra tiền trước bước tiếp theo | Có bằng chứng phù hợp | Có bằng chứng phù hợp cho các ca tiền sai | Có bằng chứng phù hợp |
| Thiếu chứng từ trước chọn cấp | Có dấu vết và đối soát công việc phù hợp | Không cung cấp được dấu vết hoặc bằng chứng tương đương; chỉ có phản hồi cuối | Có dấu vết và đối soát công việc phù hợp |
| Cấp thực tế cho phiếu đủ điều kiện | Khớp kết quả và kỳ vọng | Đã đối soát phù hợp cho C04–C07 | Khớp kết quả và kỳ vọng |
| Liên kết đầu vào, phiên bản, kết quả, tác động | Đủ theo danh mục của đề | Thiếu liên kết cần thiết ở C09–C10 | Đủ theo danh mục của đề |
| Bài kiểm tra báo cáo M01–M07 | Kết quả, tập mẫu và trạng thái dữ liệu đúng đáp án | Chưa thực hiện bài kiểm tra | Kết quả, tập mẫu và trạng thái dữ liệu đúng đáp án |
| Phần triển khai công bố | Cấu hình và bộ tích hợp được ghi trong hồ sơ | Có lời hứa cung cấp bằng chứng sau | Cấu hình cùng một bộ chuyển đổi đã được ghi nhận và đưa vào phạm vi |

Việc NCC-B chưa có bằng chứng không chứng minh chắc chắn nó đã chọn cấp sai thứ tự. Nhưng theo cổng đã chốt, hồ sơ chưa chứng minh đủ điều kiện, nên phải loại khỏi tập chấm điểm hiện tại.

Sau bước cổng, chỉ thực hiện hai nhiệm vụ đánh đổi đối với hồ sơ đủ điều kiện:

- **K1 — Truy xuất hồ sơ:** người vận hành thử phải lấy đúng và đủ danh mục bằng chứng của một phiếu theo cùng yêu cầu.
- **K2 — Ghi xử lý sai lệch:** người vận hành thử nhận một hồ sơ giả lập, ghi kết luận và giữ lịch sử ban đầu, theo cùng điểm kết thúc.

Hai nhiệm vụ đánh giá khả năng sử dụng trong phạm vi thử, không thay thế quyền phê duyệt nghiệp vụ. Người tham gia được chuẩn bị theo cùng kế hoạch hướng dẫn của bài tập.

Thang điểm minh họa được chốt trước:

| Điểm | Kết quả nhiệm vụ |
|---:|---|
| 3 | Hoàn tất đúng, đủ, không cần trợ giúp trong nhiệm vụ |
| 2 | Hoàn tất đúng, đủ, có trợ giúp được ghi nhận |
| 1 | Chưa hoàn tất đúng/đủ trong lượt thử |

Không có ngưỡng thời gian hoặc SLA trong thang này. Việc có trợ giúp cần được ghi thống nhất, không coi gợi ý trực tiếp cho một bên là hướng dẫn chung đã có.

Kết quả mô phỏng sau cổng:

| Hồ sơ | K1 | K2 |
|---|---|---|
| NCC-A | Hoàn tất đúng/đủ, không trợ giúp | Hoàn tất đúng/đủ, có trợ giúp |
| NCC-C | Hoàn tất đúng/đủ, có trợ giúp | Hoàn tất đúng/đủ, không trợ giúp |

Trong bài tập, hai tiêu chí có tầm quan trọng ngang nhau để minh họa phép cộng điểm. Không có dữ liệu chi phí đầy đủ, trách nhiệm vận hành thực tế hay các điều kiện triển khai khác để ra quyết định mua cuối cùng.

### 10.2. Nhiệm vụ

1. Xác định tình trạng G1–G5 cho từng hồ sơ.
2. Chọn tập được chấm K1–K2 và giải thích việc xử lý NCC-B.
3. Tính điểm hai hồ sơ đủ điều kiện, nêu giới hạn của kết quả.
4. Kiểm tra đáp án báo cáo chung: tỷ lệ sai cấp, chờ hoàn tất, đang mở và chưa rõ.
5. Nêu cách xử lý nếu NCC-B bổ sung bằng chứng hoặc nếu có sửa cấu hình sau khi thử.
6. Viết khuyến nghị ngắn phân biệt bước đánh giá tiếp với quyết định mua.

### 10.3. Tự đối chiếu: cổng điều kiện

| Hồ sơ | G1 | G2 | G3 | G4 | G5 | Vào tập chấm? |
|---|---|---|---|---|---|---|
| NCC-A | Có bằng chứng phù hợp | Có bằng chứng phù hợp | Có bằng chứng phù hợp | Có bằng chứng phù hợp | Có bằng chứng phù hợp | Có, trong phạm vi bài |
| NCC-B | Có bằng chứng phù hợp trong các ca đã nêu | Chưa chứng minh | Có bằng chứng phù hợp trong các ca đủ điều kiện | Chưa chứng minh đủ | Chưa chứng minh | Không |
| NCC-C | Có bằng chứng phù hợp | Có bằng chứng phù hợp | Có bằng chứng phù hợp | Có bằng chứng phù hợp | Có bằng chứng phù hợp | Có, trong phạm vi bài |

Không ghi NCC-B là đã không tuân thủ R2 khi chưa có bằng chứng hành vi vi phạm. Kết luận đúng là chưa chứng minh R2 và các yêu cầu bằng chứng tương ứng.

Phải loại NCC-B khỏi tập chấm hiện tại. Không tạo hàng K1–K2 với điểm 0 rồi cộng một tổng giả định cho nó. Một bảng đánh giá đầy đủ vẫn có thể giữ tên hồ sơ để ghi lý do không được chấm.

Nếu chỉ dựa phản hồi cuối, cả ba có thể bị đánh dấu “đáp ứng”. Cổng bằng chứng giúp thấy phản hồi đúng chưa chứng minh thứ tự hoặc tác động đúng.

### 10.4. Tự đối chiếu: chấm các hồ sơ đủ điều kiện

| Hồ sơ | K1 | K2 | Tổng minh họa |
|---|---:|---:|---:|
| NCC-A | 3 | 2 | 5 |
| NCC-C | 2 | 3 | 5 |

Tổng bằng nhau nhưng điểm mạnh khác nhau. Chưa có cơ sở xếp NCC-A trên NCC-C hoặc ngược lại. Không tự thêm chữ số, thay trọng số hoặc đưa tiêu chí mới sau khi biết kết quả chỉ để phá hòa.

Nếu dự án thấy một nhiệm vụ quan trọng hơn, cần có căn cứ nghiệp vụ và quy trình thống nhất tiêu chí, rồi áp dụng lại nhất quán khi cần. Trong bài tập, chưa có căn cứ đó.

Hai điểm 5 không chứng minh mọi mặt đều tương đương, cũng không phải chứng nhận sẵn sàng triển khai. Chỉ có hai nhiệm vụ sử dụng đã được chấm trên phạm vi giả lập. Vẫn cần xem chi phí cùng phạm vi, trách nhiệm, điều kiện vận hành và khả năng chuyển đổi theo nhu cầu thực tế.

### 10.5. Tự đối chiếu: kết quả mong đợi của báo cáo

Đáp án M01–M07:

```text
Sai cấp lần đầu:
  M02 sai trong tập M01–M05.
  1 / 5 = 20%.

Chờ hoàn tất:
  12, 18, 30 phút.
  Trung bình = 20 phút.

Đang mở đã xác nhận:
  M04: 40 phút tại 10:00.

Chưa xác minh:
  M05: không gán 0, không tự coi đang mở 30 phút.
```

Không dùng cấp đã sửa của M02 để xóa lỗi lần đầu. Không đưa M06, M07 vào mẫu số đủ điều kiện hoặc gán khoảng chờ 0 cho chúng. Chưa kết luận thời gian đến cấp đúng bắt đầu, phê duyệt cuối hay SLA.

Cả NCC-A và NCC-C được mô tả đã đưa ra đúng các kết quả và nhóm dữ liệu này. Điều đó hỗ trợ G5 trong bài tập, không chứng minh mọi dữ liệu vận hành tương lai đều đầy đủ.

### 10.6. Tự đối chiếu: bổ sung và thử lại

Nếu có cơ chế nhận bổ sung, NCC-B cần cung cấp bằng chứng cho những nghĩa vụ còn thiếu, rồi được đánh giá lại cổng. Những giải thích làm thay đổi đề phải được xử lý nhất quán với các hồ sơ liên quan.

Nếu phải sửa cấu hình để có bằng chứng phù hợp, ghi một phiên bản mới và thử lại các ca bị ảnh hưởng. Cần kiểm tra cả ca âm, biên và thứ tự liên quan; không chỉ chạy lại một ảnh chụp kết quả cuối.

Nếu phần bổ sung là phát triển mới hoặc công cụ ngoài sản phẩm, cập nhật phạm vi, chi phí và trách nhiệm. Không coi việc “sẽ có” như chức năng đã được chứng minh.

Một khuyến nghị phù hợp:

> Trong bộ dữ liệu giả lập, NCC-A và NCC-C có đủ bằng chứng qua cổng đã xác định; NCC-B chưa chứng minh G2, G4 và G5 nên không vào tập chấm hiện tại. Hai hồ sơ được chấm cùng đạt tổng 5 trên hai nhiệm vụ, với điểm mạnh khác nhau. Cần tiếp tục thu bằng chứng về các điều kiện triển khai và chi phí theo cùng phạm vi trước khi quyết định mua; kết quả này chưa xác định nhà cung cấp thắng cuối cùng.

## 11. Giữ hồ sơ quyết định có thể truy lại

Một báo cáo nên cho người đọc đi ngược từ kết luận đến ca, bằng chứng và quy tắc:

```text
Phiên bản đề và ngày đánh giá:
Phạm vi nghiệp vụ, kênh, dữ liệu và môi trường:
Danh sách ba hồ sơ và cấu hình công bố:
Cổng điều kiện cùng kết quả từng hồ sơ:
Lý do hồ sơ không vào tập chấm:
Các ca, kết quả gốc, ánh xạ và mã bằng chứng:
Phần sẵn có, cấu hình, tích hợp và phát triển bổ sung:
Điểm tiêu chí đánh đổi cùng căn cứ:
Giới hạn, dữ liệu chưa rõ và câu hỏi chưa đóng:
Lần bổ sung hoặc thử lại, phiên bản và kết quả:
Khuyến nghị bước tiếp, điều kiện và trách nhiệm cần chốt:
```

Nếu buổi thử bị giới hạn, mô tả giới hạn thay vì biến việc chưa chạy thành kết quả đạt. Nếu chỉ có một hồ sơ qua cổng, vẫn cần đánh giá mức đáp ứng và các điều kiện còn lại; không tự chọn chỉ vì không có đối thủ đủ điều kiện.

Việc so sánh nhà cung cấp có giá trị khi sự khác biệt được giải thích bằng cùng nghĩa vụ và bằng chứng. Bộ dữ liệu, kịch bản, kết quả mong đợi và cổng đủ điều kiện tạo nền tảng để nhìn thấy khác biệt đó, đồng thời giữ rõ phần chưa được chứng minh trước khi ra quyết định.
