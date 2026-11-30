# Phân biệt ingestion, indexing, retention và khả năng truy vấn

Một đội vận hành nói “đã gửi log lên Datadog”, nhưng người trực không tìm thấy giao dịch cần điều tra. Một đội khác giảm số log xuất hiện trong Log Explorer rồi kết luận lượng ingestion cũng đã giảm. Cả hai tình huống đều xuất phát từ việc gộp nhiều quyết định dữ liệu thành một khái niệm “lưu telemetry”.

Trong chương **Chi phí và quản trị**, bài học này giúp người dùng Datadog phân biệt bốn chiều: dữ liệu nào được nhận vào, dữ liệu nào được chuẩn bị cho tìm kiếm, dữ liệu tồn tại trong bao lâu và người dùng có thể hỏi điều gì trên dữ liệu đó. Đây là cơ sở để quản lý chi phí metrics, logs và APM mà vẫn giữ được bằng chứng cần thiết khi điều tra lỗi hoặc độ trễ.

Các số liệu, tên dịch vụ và chính sách trong tình huống thực hành dưới đây đều là **giả định phục vụ học tập**. Chúng không phải cấu hình mặc định, đơn giá, cam kết retention hoặc khuyến nghị áp dụng nguyên xi cho một tổ chức.

## 1. Bốn câu hỏi cần trả lời độc lập

| Khái niệm | Câu hỏi chính | Bằng chứng nên tìm |
|---|---|---|
| Ingestion | Nguồn nào và lượng dữ liệu nào đã đi vào hệ thống nhận? | Số liệu nhận dữ liệu, phản hồi gửi, lỗi hoặc tình trạng nguồn |
| Indexing | Phần dữ liệu hoặc chiều phân tích nào được chọn để truy vấn theo cơ chế của sản phẩm? | Cấu hình index, retention filter, cấu hình tag và lượng indexed tương ứng |
| Retention | Bản dữ liệu nào còn tồn tại trong bao lâu, ở tầng lưu trữ nào? | Chính sách thời hạn lưu, mốc thời gian dữ liệu, trạng thái archive hoặc historical view |
| Khả năng truy vấn | Người nào có thể tìm, lọc, tổng hợp hoặc liên kết dữ liệu nào, qua giao diện nào? | Kết quả truy vấn có phạm vi rõ ràng, quyền truy cập, độ trễ và tính năng hỗ trợ |

Bốn chiều có liên quan nhưng không thay thế nhau. Ingestion thành công không đủ để chứng minh một log sẽ xuất hiện trong mọi màn hình. Có một bản lưu lâu dài cũng chưa đủ để bảo đảm dashboard có thể dùng bản đó ngay.

Có thể ghi một yêu cầu vận hành thành câu đầy đủ:

> Đội checkout cần tìm log lỗi theo mã giao dịch trong cửa sổ điều tra gần đây, đồng thời có đường lấy lại dữ liệu cũ khi phát sinh khiếu nại.

Câu này có ít nhất hai nhu cầu truy vấn. Một nhu cầu ưu tiên tốc độ trong sự cố; nhu cầu còn lại ưu tiên thời gian lưu dài. Nếu chỉ viết “giữ log lâu hơn”, người thiết kế chưa biết phải chọn cơ chế nào và người duyệt chưa biết lợi ích nào được mua thêm.

Với từng loại telemetry, hãy hoàn thành cả bốn câu hỏi trước khi thảo luận phương án giảm chi phí.

## 2. Ingestion là ranh giới nhận dữ liệu, không phải toàn bộ vòng đời

Để đọc đúng một biểu đồ ingestion, trước hết cần xác định nó đo tại đâu. “Ứng dụng tạo ra”, “Agent đã đọc”, “collector đã nhận” và “Datadog đã nhận” là các mốc khác nhau. Trong một đường truyền có nhiều bộ đệm và bộ lọc, số liệu ở các mốc có thể khác nhau một cách hợp lệ.

Sơ đồ sau là mô hình tư duy cho việc điều tra, không phải sơ đồ triển khai bắt buộc của Datadog:

```mermaid
flowchart LR
    A[Ứng dụng tạo telemetry] --> B[SDK hoặc Agent]
    B --> C[Bộ thu thập hoặc xử lý trung gian]
    C --> D[Điểm nhận của nền tảng]
    D --> E[Chọn đường lưu và truy vấn]
    B --> F[Dữ liệu bị bỏ trước khi gửi]
    C --> F
```

Nếu bộ lọc ở phía ứng dụng loại bỏ một bản ghi trước khi gửi, bản ghi đó không thể được một index ở phía sau giữ lại. Ngược lại, một thay đổi ở bước chọn dữ liệu tìm kiếm có thể không thay đổi lượng đã đi qua điểm nhận.

Khi một con số ingestion giảm, cần xét ít nhất ba cách giải thích:

- Lưu lượng nghiệp vụ thực sự giảm.
- Chính sách thu thập thay đổi theo chủ đích.
- Nguồn hoặc đường truyền đang hỏng.

Chỉ cách thứ hai mới trực tiếp cho thấy một thay đổi thu thập đã đạt mục đích, và vẫn cần kiểm tra lượng bằng chứng còn lại. Một sự cố collector có thể tạo ra biểu đồ “tiết kiệm” rất đẹp trong khi đội trực đang mất quan sát.

Ví dụ giả định: checkout xử lý 200.000 yêu cầu trong hai giờ trước và sau một thay đổi. Sau thay đổi, lượng log nhận chỉ còn một nửa nhưng tỷ lệ lỗi ứng dụng tăng. Cần kiểm tra nguồn lỗi có còn gửi được hay không; không thể dùng riêng mức giảm ingestion làm tiêu chí thành công.

Một ghi chú ingestion hữu ích nên có cấu trúc: **nguồn, môi trường, khoảng thời gian, điểm đo, đơn vị, cơ chế lọc và người chịu trách nhiệm**.

## 3. Indexing là quyết định về đường tìm kiếm

Từ “index” xuất hiện ở nhiều sản phẩm, nhưng không nên hiểu mọi index là cùng một loại đối tượng. Với log, đội vận hành thường quan tâm tập bản ghi nằm trong đường tìm kiếm. Với custom metrics, vấn đề có thể là những tổ hợp tag nào còn dùng để truy vấn. Với APM, lựa chọn giữ spans phục vụ tìm kiếm có ngữ nghĩa riêng.

Đối với Logs, Datadog phân log vào **index đầu tiên có bộ lọc phù hợp**. Exclusion filter loại log khỏi index; log bị loại ở đây vẫn có thể đi qua Live Tail, được dùng tạo log-based metrics và được archive theo cấu hình tương ứng. Vì vậy, giảm indexed logs không đồng nghĩa giảm lượng log đã ingest. [Tài liệu Log Indexes](https://docs.datadoghq.com/logs/log_configuration/indexes/).

Từ cơ chế đó, có thể xây dựng tình huống giả định:

| Nhóm log đã nhận | Chính sách tìm kiếm được đề xuất | Nhu cầu cần bảo vệ |
|---|---|---|
| Lỗi thanh toán | Giữ bằng chứng tìm kiếm phù hợp cho điều tra | Xác định giao dịch lỗi và nguyên nhân |
| Health check thành công lặp lại | Giảm phần giữ trong đường tìm kiếm thường dùng | Vẫn biết dịch vụ có hoạt động và phát hiện trạng thái bất thường |
| Sự kiện thay đổi cấu hình | Chọn đường tìm lại được theo thời gian cần đối soát | Dựng lịch sử thay đổi khi điều tra |
| Debug tạm thời | Giới hạn phạm vi và thời gian bật | Có ngữ cảnh cho lỗi đang xử lý |

Bảng này là bài toán thiết kế, chưa phải bản khai cấu hình. Đội cần kiểm tra nội dung từng nhóm, bộ lọc thực tế và bằng chứng thay thế trước khi thực hiện.

Đặc biệt, một quy tắc rộng như “mọi log thành công” có thể chứa cả sự kiện nghiệp vụ hiếm, cần đối soát. Cùng một giá trị status không có nghĩa cùng giá trị điều tra. Phân nhóm theo mục đích sử dụng thường giúp đánh giá thay đổi rõ hơn so với chỉ phân nhóm theo mức log.

Nếu thay đổi thứ tự index hoặc bộ lọc, hãy xem đó là thay đổi đường dữ liệu. Câu hỏi nghiệm thu là “nhóm nào đi vào đâu sau thay đổi”, không chỉ là “biểu đồ tổng có nhỏ hơn”.

## 4. Retention cần đi cùng tên tầng lưu và mốc thời gian

Một phát biểu retention thiếu đối tượng rất dễ gây hiểu nhầm:

> Telemetry được giữ trong 30 ngày.

Để sử dụng được trong vận hành, cần làm rõ:

1. Đây là logs, spans, metrics hay bản xuất nào?
2. Bản dữ liệu nằm ở tầng nào?
3. Khoảng thời gian được xác định theo cơ chế nào của sản phẩm?
4. Có thể dùng giao diện nào trong khoảng thời gian đó?
5. Sau khi rời tầng này, còn bản nào ở tầng khác hay không?

Ví dụ giả định, một đội tự đề xuất hai lớp cho nhóm log nghiệp vụ: cửa sổ gần phục vụ điều tra thường ngày và bản lưu dài hơn để đối soát. Hai lớp có thể có thời hạn khác nhau. Khi lớp thứ nhất hết hạn, không thể kết luận tất cả bản dữ liệu đã biến mất; cũng không thể kết luận lớp thứ hai tự xuất hiện trong cùng màn hình tìm kiếm.

Cần phân biệt **retention của dữ liệu gốc** và **retention của sản phẩm dẫn xuất**. Một chuỗi số tổng hợp giữ được xu hướng có thể không còn nội dung chi tiết của từng sự kiện. Nó trả lời được “lỗi tăng lúc nào” nhưng có thể không trả lời được “giao dịch nào phát sinh nội dung lỗi cụ thể”.

Tương tự, một bảng kết quả được xuất hôm nay là một bản dữ liệu với vòng đời riêng. Không nên để chính sách retention chỉ tồn tại ở nền tảng chính trong khi các bản sao điều tra tiếp tục tồn tại không có chủ sở hữu.

Khi duyệt retention, hãy viết thời hạn kèm mục đích: “đủ để giải quyết khiếu nại thường đến sau bao lâu”, “đủ để so sánh hai đợt triển khai” hoặc “đủ để phát hiện xu hướng định kỳ”. Mục đích giúp người duyệt đánh giá giá trị và giúp đội trực hiểu giới hạn của bằng chứng.

## 5. Khả năng truy vấn là một tập điều kiện

Một bản dữ liệu có thể tồn tại nhưng một truy vấn cụ thể vẫn không trả kết quả. Có thể biểu diễn yêu cầu tìm kiếm như sau:

```text
Câu hỏi điều tra
+ loại dữ liệu
+ khoảng thời gian
+ tầng dữ liệu được chọn
+ trường hoặc tag còn dùng được
+ quyền của người truy vấn
+ trạng thái xử lý và giới hạn của truy vấn
= phạm vi bằng chứng thực sự có thể xem
```

Công thức trên là cách kiểm tra vận hành, không phải phép tính số lượng dữ liệu.

Giả sử người trực tìm một giao dịch và thấy 0 kết quả. Trước khi kết luận giao dịch không có lỗi, họ cần phân biệt:

| Điều có thể đã xảy ra | Bước làm rõ |
|---|---|
| Sự kiện không được tạo | Đối chiếu luồng ứng dụng và nguồn sự kiện |
| Sự kiện bị bỏ trước khi gửi | Xem cấu hình thu thập tại nguồn và trung gian |
| Dữ liệu đã nhận nhưng không thuộc tập tìm kiếm đang chọn | Xem chính sách và tầng dữ liệu |
| Khoảng thời gian hoặc múi giờ lệch | Xác định mốc thời gian tuyệt đối |
| Trường tìm kiếm không tồn tại hoặc đã đổi dạng | Kiểm tra cấu trúc một bản ghi mẫu hợp lệ |
| Người truy vấn không có quyền xem | Nhờ người có thẩm quyền kiểm tra phạm vi truy cập |
| Truy vấn chưa hoàn tất hoặc chạm giới hạn | Xem trạng thái và thu hẹp phạm vi |

Kết quả rỗng chỉ mô tả kết quả của một truy vấn trong một phạm vi. Nó không tự chứng minh sự kiện chưa từng xảy ra.

Đội cũng cần thống nhất “truy vấn được” nghĩa là gì. Đọc nội dung một log, tính tổng theo dịch vụ, dựng biểu đồ, dùng trong monitor và mở trace liên quan là những khả năng khác nhau. Một cơ chế đáp ứng nhu cầu đọc riêng lẻ chưa chắc đáp ứng nhu cầu cảnh báo liên tục.

## 6. Đọc một luồng Logs theo bốn chiều

Hãy dùng một bản đồ có tên từng điểm quyết định:

```text
Nguồn phát
  -> chính sách trước khi gửi
  -> lượng Logs Datadog nhận
  -> đường tìm kiếm thường dùng / đường lưu khác
  -> thời hạn của từng đường
  -> giao diện và quyền truy vấn tương ứng
```

Không cần vẽ mọi thành phần kỹ thuật ngay từ đầu. Với mỗi mũi tên, ghi rõ dữ liệu có thể bị bỏ, biến đổi, chọn lọc hoặc chuyển hướng tại đó hay không.

Một bản đồ giả định cho checkout có thể được ghi như sau:

| Điểm quyết định | Câu hỏi đội checkout phải trả lời |
|---|---|
| Nguồn | Có log ứng dụng, proxy và worker thanh toán nào? |
| Trước khi gửi | Debug nào bị tắt? Có nhóm nào bị lọc hoặc lấy mẫu? |
| Nhận dữ liệu | Đang đo bytes, events hay một đơn vị khác? |
| Chọn tìm kiếm | Sự kiện lỗi và thành công có được xử lý khác nhau không? |
| Giữ dữ liệu | Tầng gần và bản lưu dài có thời hạn nào? |
| Truy vấn | Đội trực, đội hỗ trợ và đội đối soát dùng đường nào? |

Một thay đổi cần được gắn với một dòng cụ thể. Nếu mục tiêu là giảm dữ liệu gửi ra từ môi trường, phải đánh giá điểm trước hoặc tại đường gửi. Nếu mục tiêu là giảm phần log tìm kiếm thường dùng, cần đánh giá đường indexing. Nếu mục tiêu là tìm lại được log cũ, cần đánh giá cả lưu trữ và đường truy cập.

Đừng dùng “đã bật archive” làm bằng chứng duy nhất cho khả năng khôi phục. Bằng chứng vận hành là đã tìm lại được một tập mẫu có mốc thời gian và nội dung biết trước, bằng đúng đường mà đội sẽ dùng khi cần.

## 7. Standard Indexing và Flex Logs phục vụ các kiểu sử dụng khác nhau

Datadog mô tả Standard Indexing cho log cần truy vấn thường xuyên; Flex Logs cho nhu cầu lưu dài và truy vấn khi cần. Flex tách storage và compute, nhưng mô hình gói có khác biệt: Starter có cách tính gộp storage và compute. Theo tài liệu hiện hành, Flex hỗ trợ dashboard nhưng không hỗ trợ monitors và Watchdog; truy vấn dashboard cũng cần được tính khi chọn compute. Không nên chuyển một nhóm log sang Flex rồi mặc định monitor dựa trên nhóm đó vẫn hoạt động như trước. [Tài liệu Flex Logs](https://docs.datadoghq.com/logs/log_configuration/flex_logs/).

Với bài toán giả định của checkout, đội có thể lập bảng yêu cầu trước khi chọn tầng:

| Nhu cầu | Câu hỏi đánh giá |
|---|---|
| Người trực mở nhiều lần mỗi giờ | Độ trễ và khả năng chịu truy vấn đồng thời có đáp ứng ca trực không? |
| Đối soát ít khi phát sinh nhưng cần dữ liệu dài | Thời gian chuẩn bị và phạm vi tìm kiếm có đáp ứng hạn xử lý không? |
| Dashboard tự làm mới | Tần suất, khoảng thời gian và số người xem tạo ra mức tải nào? |
| Cảnh báo dựa trên log | Cơ chế được chọn có hỗ trợ cách cảnh báo đang sử dụng không? |
| Điều tra đột xuất trên cửa sổ rộng | Có thể giới hạn phạm vi và kiểm soát tài nguyên truy vấn như thế nào? |

Đây là bảng câu hỏi của người thiết kế. Phần trả lời phải dựa trên tính năng thực tế, cấu hình tổ chức và thử nghiệm có phạm vi phù hợp.

Cần tính cả hoạt động tự động. Một nhóm dữ liệu được mô tả là “ít khi có người xem” nhưng lại nằm trong dashboard được mở trên màn hình chung cả ngày sẽ có hình thái sử dụng khác với nhóm chỉ được mở khi có phiếu điều tra.

Vì vậy, hãy mô tả tải truy vấn bằng hoạt động cụ thể: ai chạy, chạy bao lâu một lần, quét khoảng thời gian nào, có bao nhiêu truy vấn cùng lúc và cần kết quả trong bao lâu. “Lưu lâu” chỉ là một phần của quyết định.

## 8. Archive là bản lưu với đường truy cập riêng

Log Archives cho phép chuyển log đã ingest, gồm cả log indexed và không indexed, sang cloud storage do tổ chức quản lý theo cấu hình archive. Dữ liệu lưu ở đó có thể được truy cập qua các cơ chế như Archive Search hoặc Rehydration. Cần phân biệt archive nhận dữ liệu từ Datadog với đường archive trực tiếp từ môi trường qua Observability Pipelines. [Tài liệu Log Archives](https://docs.datadoghq.com/logs/log_configuration/archives/).

Một bản lưu có ích khi đi kèm bốn bằng chứng độc lập:

- **Có dữ liệu:** một tập mẫu biết trước thực sự xuất hiện ở đích.
- **Đúng nội dung:** các trường cần điều tra vẫn còn và có thể nhận diện.
- **Còn tồn tại:** vòng đời storage đáp ứng thời gian cần giữ.
- **Lấy lại được:** người có trách nhiệm có đường truy cập đã được kiểm chứng.

Đối với ví dụ checkout, không cần thử khôi phục toàn bộ lịch sử để học nguyên lý. Có thể chọn một khoảng nhỏ có các mã giao dịch giả định, ghi thời gian, số bản ghi dự kiến và nơi cần kiểm tra. Mục tiêu là chứng minh đường dữ liệu chứ không phải tạo thêm một bản sao lớn.

Đội cũng cần có chủ sở hữu cho chi phí ngoài nền tảng: lưu object, yêu cầu đọc, xử lý dữ liệu, truyền dữ liệu và công sức điều tra. Có thể ghi những khoản này là các dòng cần xác nhận với hệ thống và hợp đồng thực tế, thay vì giả định tất cả nằm trong cùng một dòng tiền Datadog.

Một phương án archive không đáp ứng thời hạn xử lý của đội hỗ trợ vẫn có thể phù hợp với nhu cầu khác. Điều cần làm là ghi rõ giới hạn đó để không giao cho nó trách nhiệm mà nó chưa chứng minh được.

## 9. Archive Search và Rehydration không phải cùng một trải nghiệm

Archive Search hiện cho phép tìm trực tiếp trên archive mà không cần rehydrate trước. Ở chế độ Search, kết quả nằm trên trang riêng với thời gian lưu tạm; khả năng analytics và sử dụng xuyên các sản phẩm khác bị giới hạn. Muốn dùng kết quả rộng hơn trong nền tảng hoặc giữ lâu hơn, cần xem chế độ Search & Rehydration và các lựa chọn tương ứng. [Tài liệu Archive Search](https://docs.datadoghq.com/logs/explorer/archive_search/).

Rehydration đưa một tập log từ archive trở lại đường phân tích của Datadog. Historical view có phạm vi thời gian, query, giới hạn lượng log và thời hạn lưu được chọn; cần archive hợp lệ cùng quyền đọc thích hợp. Vì thế, “archive còn dữ liệu” và “historical view đã sẵn sàng để truy vấn” là hai trạng thái khác nhau. [Tài liệu Rehydrating from Archives](https://docs.datadoghq.com/logs/log_configuration/rehydrating/).

Hãy đặt ra hai yêu cầu giả định:

| Yêu cầu | Điểm cần nghiệm thu |
|---|---|
| Đọc một số log của giao dịch cũ | Tìm đúng nội dung trong đường truy cập được chọn, trong thời gian xử lý cho phép |
| Phân tích một đợt lỗi cũ theo nhiều nhóm | Đường truy cập có hỗ trợ phép phân tích cần dùng, với đủ dữ liệu và thời gian lưu kết quả |

Nếu yêu cầu thứ hai cần tổng hợp, không thể nghiệm thu chỉ bằng ảnh chụp một log ở yêu cầu thứ nhất.

Để kiểm soát một lần điều tra dữ liệu cũ, có thể viết phiếu ngắn:

```text
Mục tiêu: xác định các lần retry của giao dịch giả định TX-LAB-042
Thời gian cần tìm: khoảng UTC đã được xác minh
Nguồn hoặc archive: tên đích được chủ sở hữu xác nhận
Điều kiện tìm: mã giao dịch và dịch vụ liên quan
Kết quả cần có: nội dung sự kiện và trình tự thời gian
Ngân sách thao tác: phạm vi quét hoặc khôi phục đã thống nhất
Điểm dừng: đã đủ bằng chứng hoặc cần duyệt mở rộng phạm vi
```

Một điều kiện tìm rất hẹp có thể giảm số kết quả, nhưng không nên tự kết luận lượng dữ liệu phải đọc giảm theo đúng cùng tỷ lệ. Cần quan sát số liệu thực tế của đường truy vấn đang dùng.

## 10. APM có ingestion và retention filters riêng

Trong APM, retention filters áp dụng sau ingestion để chọn spans được indexed; thay đổi chúng không thay đổi traces mà Agent thu thập và gửi vào Datadog. Tài liệu cũng phân biệt filter ở mức span và mức trace: loại thứ nhất chọn spans phù hợp, loại thứ hai có thể index toàn bộ traces chứa spans phù hợp. Vì vậy, “giữ lỗi” cần xác định đang giữ bằng chứng ở cấp nào và dùng cách tìm kiếm nào. [Tài liệu Trace Retention](https://docs.datadoghq.com/tracing/trace_pipeline/trace_retention/).

Không nên lấy tỷ lệ phần trăm hiển thị ở một retention filter và coi đó là tỷ lệ cuối cùng của mọi yêu cầu ứng dụng. Trước đó có thể đã có các quyết định thu thập hoặc sampling khác. Cần lần theo đường dữ liệu thực tế.

Ví dụ toán học hoàn toàn giả định:

```text
Ứng dụng tạo ra:                   100.000 spans trong một cửa sổ
Tập đã vào bước xét giữ giả định:   40.000 spans
Tỷ lệ chọn trong ví dụ:                 25%
Tập được chọn trong ví dụ:          10.000 spans
```

Phép tính 40.000 × 25% cho ra 10.000. Nó không chứng minh tổ chức giữ 25% của 100.000 spans ban đầu. Ví dụ này chỉ minh họa mẫu số; nó không mô phỏng toàn bộ thuật toán retention của Datadog.

Cũng không thể thay từ “spans” bằng “requests” tùy ý. Một yêu cầu có thể tạo nhiều spans, và các nhóm yêu cầu có độ phức tạp khác nhau. Đếm spans phục vụ quản lý một khối lượng dữ liệu; đếm requests phục vụ một câu hỏi nghiệp vụ khác.

Khi giảm indexed spans, đội cần giữ một số câu hỏi nghiệm thu:

- Còn tìm được lỗi thuộc dịch vụ quan trọng không?
- Còn đủ ngữ cảnh để xác định phụ thuộc gây chậm không?
- Có nhóm endpoint hoặc môi trường nào mất đại diện không?
- Có đang kiểm chứng trên dữ liệu sau thời điểm thay đổi không?
- Số liệu ingestion và indexing được quan sát riêng chưa?

Đây là tiêu chí thiết kế cho bài tập, không phải bảo đảm rằng một bộ lọc cụ thể sẽ đáp ứng tất cả yêu cầu.

## 11. Với custom metrics, indexing gắn với các chiều truy vấn

Metrics without Limits tách ingestion và indexing của custom metrics bằng cấu hình các tag còn queryable. Tag bị loại khỏi tập truy vấn không còn dùng được trên những truy vấn phụ thuộc tag đó. Cách hiển thị và tính usage còn tùy mô hình giá của tổ chức, nên cần kiểm tra mô hình đang áp dụng. Không nên lấy một quy tắc của custom metrics để suy ra cách tính Logs hoặc APM. [Tài liệu Metrics without Limits](https://docs.datadoghq.com/metrics/metrics-without-limits/).

Ví dụ giả định cho metric `checkout.payment.attempts`:

| Chiều dữ liệu | Giá trị sử dụng mà đội cần đánh giá |
|---|---|
| `env` | Tách production khỏi môi trường thử nghiệm |
| `service` | Xác định dịch vụ phát số liệu |
| `region` | So sánh hành vi giữa các vùng |
| `outcome` | Phân biệt kết quả thanh toán |
| `request_id` | Nhận diện từng yêu cầu; có thể tạo rất nhiều giá trị |

Trong bài tập này, đội muốn biết tỷ lệ lỗi theo vùng nhưng không dùng metric để tìm từng giao dịch. Họ có thể đề xuất giữ các chiều phục vụ tổng hợp, đồng thời bảo đảm có đường logs hoặc traces phù hợp cho việc tìm giao dịch.

Đề xuất đó cần được kiểm tra trên các tài sản đang dùng metric. Nếu một monitor lọc theo một tag sắp không còn queryable, biểu đồ tổng vẫn có thể trông bình thường trong khi monitor mất ý nghĩa phân nhóm. Vì vậy, kiểm tra “metric vẫn có dữ liệu” là chưa đủ.

Một phép tính mô hình đơn giản giúp hình dung sự khác biệt: nếu mỗi tổ hợp của ba chiều độc lập đều xuất hiện, có 2 môi trường × 3 vùng × 4 kết quả, thì mô hình có 24 tổ hợp. Thêm một chiều có rất nhiều giá trị có thể làm số tổ hợp tăng mạnh. Đây là mô hình tổ hợp giả định, không phải công thức hóa đơn hoặc cách đếm thực tế cho mọi loại metric.

Retained tag phục vụ được câu hỏi nào là quyết định quan sát. Giảm số chiều mà không biết các câu hỏi đang dùng sẽ làm tiết kiệm khó đánh giá và rủi ro khó phát hiện.

## 12. Dữ liệu dẫn xuất không thay thế mọi bằng chứng chi tiết

Một đội có thể quyết định giữ một chỉ số tổng hợp thay cho nhiều bản ghi lặp lại. Quyết định này chỉ có ý nghĩa khi biết nó giữ lại và mất đi những gì.

Hãy xét một tập sự kiện giả định:

```text
10:00:01  checkout  region-a  success  TX-LAB-001
10:00:02  checkout  region-a  failed   TX-LAB-002
10:00:03  checkout  region-b  success  TX-LAB-003
```

Một bảng tổng hợp theo vùng và kết quả có thể biểu diễn:

| Vùng | Thành công | Thất bại |
|---|---:|---:|
| region-a | 1 | 1 |
| region-b | 1 | 0 |

Bảng này vẫn giúp trả lời số lượng trong tập ví dụ. Nó không chứa nguyên nhân của TX-LAB-002, nội dung lỗi hay thứ tự các bước gọi phụ thuộc. Không có phép tăng retention nào cho bảng tổng hợp tự tạo lại các chi tiết vốn không được giữ trong bảng.

Có thể phân loại nhu cầu bằng câu hỏi:

| Câu hỏi | Dạng bằng chứng có thể cần |
|---|---|
| Tỷ lệ lỗi có tăng không? | Số đếm hoặc chuỗi tổng hợp có mẫu số rõ ràng |
| Giao dịch cụ thể đã gặp điều gì? | Sự kiện chi tiết hoặc đường truy vết có mã liên kết |
| Bước nào chiếm thời gian? | Dữ liệu thời gian theo bước hoặc span phù hợp |
| Ai thay đổi cấu hình? | Sự kiện thay đổi có chủ thể và thời điểm |
| Sau nhiều tuần còn điều tra được không? | Đường lưu và truy cập đáp ứng câu hỏi đã nêu |

Bảng là gợi ý lựa chọn bằng chứng, không yêu cầu thu tất cả mọi loại dữ liệu cho mọi câu hỏi.

Trong quản trị chi phí, đây là cách thảo luận có ích hơn câu “đã có metrics nên không cần logs”. Hãy hỏi phần thông tin nào metrics đã đáp ứng, phần nào cần chi tiết, và nhóm nào có thể giảm vì không đóng góp cho câu hỏi còn lại.

## 13. Tách đơn vị sử dụng trước khi so sánh chi phí

Không cộng trực tiếp một số GB log với một số spans hoặc một số custom metrics. Ngay trong một sản phẩm, bytes đã nhận, số events được giữ, dung lượng lưu và tài nguyên truy vấn cũng là các thước đo khác nhau.

Một bảng theo dõi nên ghi đơn vị trong tên cột:

| Chỉ tiêu trong báo cáo giả định | Cần ghi thêm |
|---|---|
| Log bytes nhận trong ngày | Nguồn đo, cách tổng hợp và phạm vi môi trường |
| Log events indexed trong ngày | Nhóm dữ liệu và đường indexing được đo |
| Spans nhận trong ngày | Dịch vụ, môi trường và điểm đo |
| Spans được indexed | Chính sách áp dụng và cửa sổ dữ liệu |
| Custom metrics usage | Mô hình usage và cấu hình tag liên quan |
| Dữ liệu đọc cho điều tra cũ | Đường truy vấn, khoảng thời gian và mức hoàn tất |
| Chi phí storage ngoài nền tảng | Đích lưu, kỳ tính và chủ sở hữu |

Đây là khung báo cáo; tên đo cụ thể phải được lấy từ nguồn usage của tổ chức, không tự tạo tên metric rồi coi như có sẵn.

Datadog phân biệt finalized usage và estimated usage metrics. Finalized usage là usage đã xử lý, phản ánh giá trị dùng tính phí; estimated usage phục vụ quan sát gần thời gian thực và phát hiện biến động sớm. Không nên dùng một điểm estimated usage làm số tiền cuối cùng cần thanh toán. [Tài liệu Usage Metrics](https://docs.datadoghq.com/account_management/billing/usage_metrics/).

Một thay đổi có thể cần hai lần đánh giá:

1. **Đánh giá vận hành sớm:** dữ liệu còn đến, truy vấn thiết yếu còn hoạt động, xu hướng usage có đi đúng chiều không?
2. **Đối chiếu sau khi số liệu ổn định:** usage hoàn tất và các khoản liên quan có phù hợp với kỳ vọng không?

Để đưa usage thành ước tính tiền, còn cần đơn giá, cam kết, khoản bao gồm, cách tổng hợp và điều kiện hợp đồng thực tế. Bài học này không giả định chúng cố định theo thời gian hoặc giống nhau giữa các tổ chức.

Khi báo “giảm 40%”, hãy nêu rõ giảm 40% của cái gì, so với giai đoạn nào và trong phạm vi nào. Một tỷ lệ không có mẫu số dễ bị dùng sai trong cả báo cáo chi phí lẫn đánh giá chất lượng quan sát.

## 14. Chọn đúng điểm điều khiển cho đúng mục tiêu

Bảng dưới là cách suy luận từ vị trí can thiệp, không phải danh sách thao tác áp dụng tự động:

| Mục tiêu | Điểm cần đánh giá | Khả năng cần kiểm chứng |
|---|---|---|
| Giảm dữ liệu thừa rời nguồn | Cấu hình phát và thu thập trước khi gửi | Bằng chứng quan trọng còn được tạo và gửi |
| Giảm tập log tìm kiếm thường dùng | Đường indexing của Logs | Truy vấn sự cố và các tài sản phụ thuộc còn đáp ứng yêu cầu |
| Giảm tập spans phục vụ tìm kiếm | Chính sách giữ của APM | Còn đủ ngữ cảnh cho nhóm lỗi và độ trễ cần điều tra |
| Giảm chiều custom metrics không dùng | Các tag còn queryable | Dashboard, monitor và phân tích cần thiết còn dùng đúng chiều |
| Giữ dữ liệu lâu hơn | Chính sách lưu ở tầng được chọn | Đường truy cập dữ liệu cũ có thể hoàn thành công việc cần làm |
| Hạn chế tài nguyên khi điều tra | Phạm vi quét, đồng thời và cách dùng truy vấn | Kết quả đủ bằng chứng trong hạn xử lý |
| Hạn chế bùng nổ debug | Phạm vi bật và thời điểm kết thúc | Người xử lý lỗi có đủ ngữ cảnh cần thiết |

Điểm quan trọng là ghi cả **phần usage kỳ vọng thay đổi** và **phần thông tin có nguy cơ mất**. Hai thông tin này làm đề xuất có thể được đánh giá.

Một phiếu thay đổi quá mơ hồ sẽ viết: “Giảm log không cần thiết”.

Một phiếu có thể xét duyệt trong ví dụ giả định sẽ viết:

> Giảm phần health check thành công được giữ trong đường tìm kiếm thường dùng của checkout tại môi trường thử nghiệm. Theo dõi riêng lượng log nhận và lượng indexed. Trước khi mở rộng, xác minh vẫn tìm được lỗi health check, mẫu lỗi nghiệp vụ và các truy vấn phụ thuộc đã liệt kê.

Phiếu thứ hai chưa cần khóa sẵn mọi thông số, nhưng đã xác định được nơi can thiệp, phạm vi, hiệu quả kỳ vọng và tiêu chí quan sát.

Không nên đồng thời thay nguồn phát, bộ lọc, thời hạn lưu và cách truy vấn trong một lần thử nhỏ. Nếu kết quả đổi, đội sẽ khó biết thay đổi nào gây tác động. Khi cần triển khai nhiều điều chỉnh, hãy tách thành các bước có bằng chứng riêng và một thứ tự có thể giải thích.

## 15. Tình huống: indexed logs giảm nhưng ingestion giữ nguyên

Đội checkout dùng bộ số liệu **hoàn toàn giả định** dưới đây cho hai ngày có tải nghiệp vụ tương đương:

| Chỉ tiêu | Ngày trước | Ngày sau |
|---|---:|---:|
| Log nhận, tính theo GB | 100 | 100 |
| Log nhận, tính theo triệu events | 10 | 10 |
| Log indexed, tính theo triệu events | 6 | 2 |
| Yêu cầu nghiệp vụ, tính theo triệu requests | 1 | 1 |

Giả định duy nhất của tình huống: đội thay đổi lựa chọn indexing, không thay nguồn phát hoặc đường gửi. Các số liệu được dùng để luyện cách diễn giải; chúng không mô tả một tài khoản thật.

Có thể kết luận từ bảng:

- Indexed events giảm từ 6 triệu xuống 2 triệu, tức giảm khoảng 66,7% ở chỉ tiêu đó.
- Hai chỉ tiêu ingestion trong bảng không đổi.
- Lưu lượng requests trong bảng không đổi.
- Bảng chưa cho biết số tiền cuối cùng hoặc chất lượng điều tra sau thay đổi.

Không thể dùng bảng để kết luận “giảm tổng chi phí 66,7%”. Nó cũng chưa cho thấy việc mất bốn triệu indexed events có chấp nhận được hay không.

Tiếp theo, đội kiểm tra ba nhóm bằng chứng giả định:

| Nhóm | Kết quả mong muốn của bài tập |
|---|---|
| Lỗi thanh toán đã biết | Còn tìm được nội dung và mã liên kết cần điều tra |
| Health check thành công lặp lại | Phần được giữ tìm kiếm thay đổi đúng chủ đích |
| Đợt lỗi hiếm trên một vùng | Không bị bỏ khỏi khả năng phát hiện và điều tra đã yêu cầu |

Nếu lỗi hiếm không còn đủ bằng chứng, đề xuất cần điều chỉnh dù biểu đồ indexed events đạt mục tiêu. Nếu bằng chứng vẫn đủ, đội có cơ sở tiếp tục theo dõi các thành phần usage và đối chiếu chi phí sau đó.

Trường hợp này cho thấy vì sao mỗi báo cáo cần hai vế: **đã thay đổi lượng dữ liệu ở đâu** và **năng lực điều tra còn đáp ứng việc gì**.

## 16. Tình huống: còn archive nhưng truy vấn hiện tại không có dữ liệu

Một khách hàng giả định yêu cầu đối soát giao dịch sau vài tuần. Người hỗ trợ mở truy vấn thường ngày, chọn đúng mã giao dịch nhưng không thấy kết quả. Đội biết có cấu hình archive nên nói “dữ liệu vẫn còn”.

Cần chuyển câu nói đó thành một chuỗi kiểm tra:

1. Xác định mốc UTC của giao dịch từ nguồn được đối soát.
2. Xác định nguồn đã phát dữ liệu và định danh dùng để liên kết.
3. Xác định giao dịch có nằm trong phạm vi được lưu ở archive lúc đó hay không.
4. Xác minh bản dữ liệu cần tìm còn tồn tại ở đích.
5. Xác định người điều tra có quyền và đường truy cập phù hợp.
6. Chạy đường tìm lại với phạm vi nhỏ và quan sát trạng thái hoàn tất.
7. Đánh giá nội dung lấy được có trả lời câu hỏi đối soát hay không.

Nếu dừng ở bước 3, đội mới xác nhận thiết kế hoặc kỳ vọng. Nếu hoàn thành bước 6 nhưng kết quả thiếu trường cần thiết, khả năng trả lời câu hỏi vẫn chưa được chứng minh.

Cũng cần phân biệt hai thời gian trong phiếu sự cố:

- **Thời gian sự kiện:** giao dịch đã xảy ra khi nào?
- **Thời gian sẵn sàng cho điều tra:** người hỗ trợ có thể nhận bằng chứng vào lúc nào?

Một yêu cầu hỗ trợ có hạn xử lý ngắn sẽ đánh giá đường truy cập khác với một cuộc phân tích nội bộ có thể lên lịch. Chọn tầng dữ liệu theo yêu cầu công việc giúp cuộc trao đổi chi phí cụ thể hơn.

Nếu bản dữ liệu thực sự không còn, tăng một thời hạn lưu mới không tái tạo được chi tiết đã mất. Đội cần ghi nhận giới hạn bằng chứng của sự kiện cũ và thiết kế chính sách cho dữ liệu tương lai. Không nên trả lời đối soát bằng cách suy diễn nội dung chưa từng được tìm thấy.

## 17. Thực hành: lập một bản đồ dữ liệu và thử một thay đổi nhỏ

Bài thực hành này có thể làm bằng thiết kế trên giấy và bộ dữ liệu giả định. Nếu tổ chức cho phép thực hành trên hệ thống, dùng môi trường thử nghiệm, quyền phù hợp và dữ liệu không chứa thông tin nhạy cảm. Không cần thay đổi production để hoàn thành mục tiêu học tập.

### Chuẩn bị một câu hỏi vận hành

Chọn một câu hỏi hẹp, ví dụ: “Đội trực có thể tìm nguyên nhân lỗi của giao dịch thử nghiệm trong khoảng điều tra gần đây, và có thể lấy lại bằng chứng cũ khi cần không?”

Ghi các thuộc tính cần có:

```text
Tên dịch vụ: checkout-lab
Môi trường: lab
Định danh giao dịch: TX-LAB-001 đến TX-LAB-010
Bằng chứng mẫu: thành công, lỗi, retry và một lỗi phụ thuộc
Mốc thời gian: được ghi rõ bằng UTC
Người chịu trách nhiệm: người làm bài
```

Đây là dữ liệu mô tả cho bài tập, không phải lệnh tạo sự kiện hoặc yêu cầu gửi dữ liệu.

### Vẽ bản đồ trước thay đổi

Điền bảng mà không dùng câu “đã lên Datadog” để thay toàn bộ thông tin:

| Chiều | Nội dung người học cần điền |
|---|---|
| Ingestion | Nguồn gửi, điểm đo, đơn vị, giới hạn và bộ lọc trước khi nhận |
| Indexing | Quy tắc chọn dữ liệu hoặc chiều dữ liệu còn dùng để tìm |
| Retention | Từng tầng, thời hạn áp dụng và mốc thời gian cần xác minh |
| Truy vấn | Giao diện, quyền, câu hỏi và tính năng cần dùng |
| Bằng chứng kiểm tra | Một tập mẫu với kết quả mong đợi |
| Usage | Chỉ tiêu dự kiến thay đổi và chỉ tiêu dự kiến giữ nguyên |

Nếu chưa biết một ô, ghi “chưa xác minh” cùng người hoặc nguồn cần hỏi. Việc lấp ô bằng một giả định không được đánh dấu sẽ làm bản đồ kém tin cậy.

### Đề xuất đúng một thay đổi

Chọn một trong các hướng: giảm sự kiện lặp trước khi gửi; giảm phần được giữ tìm kiếm; giảm chiều metric không dùng; hoặc chọn đường truy cập dữ liệu cũ phù hợp hơn.

Viết ba dòng:

```text
Thay đổi tại:
Usage kỳ vọng thay đổi:
Câu hỏi điều tra vẫn phải trả lời được:
```

Không dùng một mục tiêu như “giảm 50% chi phí” khi chưa xác định chỉ tiêu và căn cứ tính tiền. Có thể đặt mục tiêu học tập là “chứng minh indexed events thay đổi còn ingestion không đổi trong mô hình được chọn”.

### Xác minh và ghi kết luận

Trong một thử nghiệm được cho phép, kiểm tra bằng dữ liệu sau thời điểm thay đổi và cùng phạm vi môi trường. Ghi riêng dữ liệu cũ để tránh nhầm tác động của chính sách mới với dữ liệu đã tồn tại trước đó.

Mẫu kết quả:

| Tiêu chí | Bằng chứng cần ghi |
|---|---|
| Thay đổi đúng phạm vi | Nguồn, thời điểm và cấu hình thực sự áp dụng |
| Đường nhận dữ liệu | Kết quả quan sát ở điểm ingestion đã xác định |
| Đường tìm kiếm | Truy vấn trên các mẫu đã biết trước |
| Đường lấy dữ liệu cũ | Kết quả kiểm chứng hoặc kế hoạch còn thiếu |
| Chỉ tiêu usage | Đơn vị, cửa sổ so sánh và nguồn số liệu |
| Quyết định tiếp theo | Giữ thử nghiệm, điều chỉnh hoặc khôi phục cấu hình |

Khôi phục cấu hình có thể giúp luồng dữ liệu mới trở lại chính sách cũ; nó không bảo đảm phục hồi mọi dữ liệu đã bị bỏ trong thời gian thử nghiệm. Vì vậy, cần chọn phạm vi thử nhỏ và xác định trước cách giữ bằng chứng quan trọng.

Sản phẩm hoàn thành của bài thực hành là một bản đồ có thể giải thích, một đề xuất có mẫu số usage rõ ràng và một bảng bằng chứng. Không cần đạt một tỷ lệ tiết kiệm nhất định để chứng minh đã hiểu bài.

## 18. Các câu hỏi tự kiểm tra khi duyệt một chính sách dữ liệu

**Vì sao một log đã ingest có thể không xuất hiện trong truy vấn thường ngày?**

Có thể nó không thuộc tập hoặc tầng đang tìm, đã ngoài thời hạn của đường đó, không khớp điều kiện, chưa sẵn sàng hoặc nằm ngoài quyền xem. Cần lần theo bản đồ dữ liệu và truy vấn thực tế; kết quả rỗng chưa đủ để kết luận log chưa được nhận.

**Giảm indexing có luôn giảm ingestion không?**

Không có suy luận tự động như vậy. Phải xác định vị trí can thiệp và đo hai chỉ tiêu riêng. Một thay đổi chỉ tác động bước sau điểm nhận không tự thay đổi lượng đã đi qua điểm nhận.

**Giữ lâu hơn có bảo đảm mọi loại phân tích đều dùng được không?**

Thời gian tồn tại và năng lực truy vấn là hai chiều. Cần kiểm tra tầng, giao diện, quyền, các chiều còn có thể lọc và phép phân tích mà công việc yêu cầu.

**Có thể dùng một chỉ số tổng hợp để thay thế toàn bộ sự kiện gốc không?**

Chỉ khi các câu hỏi được giao đều có thể trả lời bằng thông tin còn lại. Một số tổng hợp không chứa mọi chi tiết của các sự kiện tạo ra nó.

**Giảm tag queryable trên metric cần kiểm tra điều gì?**

Cần biết những tài sản nào lọc hoặc phân nhóm bằng tag đó, câu hỏi nào sẽ mất khả năng trả lời, và có đường bằng chứng nào phù hợp cho phần chi tiết. Sự tồn tại của metric tổng không chứng minh mọi truy vấn cũ còn đúng.

**Tại sao không chỉ báo một con số tiết kiệm?**

Vì một con số tổng không cho biết lượng nào giảm, đơn vị nào được dùng, và bằng chứng điều tra nào còn lại. Báo cáo cần gắn tác động usage với thay đổi tại một điểm cụ thể và kết quả kiểm chứng năng lực quan sát.

Một chính sách dữ liệu có thể giải thích được phải nêu rõ: **nhận phần nào, chọn phần nào để tìm, giữ ở đâu trong bao lâu và ai có thể trả lời câu hỏi gì bằng phần còn lại**.
