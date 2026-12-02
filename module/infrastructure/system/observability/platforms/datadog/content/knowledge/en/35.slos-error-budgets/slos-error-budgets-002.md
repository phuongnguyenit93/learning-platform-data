# Chọn chỉ số theo hành trình người dùng

Một dịch vụ có thể trả phần lớn request thành công, CPU ổn định và không có cảnh báo hạ tầng, trong khi người dùng vẫn không đặt được hàng. Request tạo đơn đã nhận được phản hồi, nhưng bước xác nhận ở phía sau thất bại; hoặc backend hoàn tất nhanh nhưng giao diện không hiển thị kết quả. Nếu SLO chỉ đo một đoạn thuận tiện, error budget sẽ mô tả chất lượng của đoạn đó.

Chọn SLI theo hành trình người dùng bắt đầu bằng một câu cụ thể: **người dùng nào đang cố hoàn thành việc gì, và kết quả nào chứng minh hệ thống đã phục vụ họ đạt yêu cầu?** Sau đó mới chọn metrics, logs, traces hoặc dữ liệu phía trình duyệt để đo câu trả lời trong Datadog. Datadog cũng đặt các câu hỏi về tương tác, hành trình và kỳ vọng của người dùng ở bước đầu của quy trình thiết kế SLO. [SLO Checklist](https://docs.datadoghq.com/service_level_objectives/guide/slo-checklist/)

Bài này hướng tới một đầu ra thực hành: bản đặc tả SLI có tử số, mẫu số, điểm đo và giới hạn rõ ràng. Các tên metric, ngưỡng thời gian, số liệu và hợp đồng đo bên dưới đều là ví dụ thiết kế; chúng không phải metric tích hợp sẵn hoặc mức mục tiêu mặc định của Datadog.

## 1. Bắt đầu bằng việc người dùng cần hoàn thành

Hành trình là một chuỗi tương tác nhằm đạt kết quả. Một hành trình có thể đi qua nhiều ứng dụng và dịch vụ; một dịch vụ cũng có thể tham gia nhiều hành trình. Cách chia team hoặc danh sách microservice chưa đủ để xác định ranh giới trải nghiệm.

Ví dụ, trong hệ thống bán hàng:

| Cách gọi ban đầu | Cách mô tả đủ rõ để bắt đầu chọn SLI |
|---|---|
| Hệ thống tìm kiếm hoạt động | Người mua gửi truy vấn hợp lệ và nhận được kết quả đúng cấu trúc trong thời gian chấp nhận được |
| API giỏ hàng khỏe | Người mua thêm một mặt hàng có thể bán và thấy trạng thái giỏ hàng đã cập nhật |
| Thanh toán thành công | Người mua gửi yêu cầu thanh toán hợp lệ và nhận được kết luận chính xác, rõ ràng về yêu cầu đó |
| Job xuất báo cáo chạy | Người vận hành yêu cầu xuất báo cáo hợp lệ và tải được tệp đúng nội dung trước hạn công bố |
| Pipeline không bị nghẽn | Người xem báo cáo nhận được số liệu đủ mới cho quyết định họ đang đưa ra |

Các câu ở cột phải vẫn cần chi tiết, nhưng đã chỉ ra đối tượng, hành động và kết quả. “Máy chủ còn sống” chưa trả lời được các câu đó.

Google SRE phân biệt **đặc tả SLI** — kết quả dịch vụ muốn đánh giá — với **cách triển khai SLI** — cơ chế thực tế dùng để đo kết quả. Một đặc tả có thể có nhiều cách đo với độ bao phủ khác nhau. Đây là cách hữu ích để tránh chọn chỉ số chỉ vì nó đang có sẵn trên dashboard. [Implementing SLOs](https://sre.google/workbook/implementing-slos/)

Chẳng hạn, đặc tả “người dùng thấy giỏ hàng cập nhật trong hai giây” khác với cách triển khai “đếm request POST giỏ hàng trả 2xx trong hai giây”. Cách đo backend chỉ có thể được dùng như đại diện khi team chấp nhận phần trải nghiệm chưa được quan sát, như lỗi JavaScript sau khi API trả kết quả.

### Phân biệt mục tiêu sản phẩm với độ tin cậy kỹ thuật

Tỷ lệ mua hàng thấp có thể đến từ lỗi kỹ thuật, giá bán, hết nhu cầu, thao tác nhầm hoặc người dùng chủ động đổi ý. Nếu lấy mọi lượt ghé trang làm mẫu số và mọi giao dịch hoàn tất làm tử số, ta đang đo chuyển đổi của cả hành vi lẫn hệ thống.

Một SLI kỹ thuật cần kết quả mà hệ thống có trách nhiệm cung cấp. Với thanh toán, “trả một kết luận hợp lệ và hiển thị được cho người dùng” khác với “ngân hàng chấp thuận giao dịch”. Một kết luận từ chối chính xác theo nghiệp vụ có thể là kết quả kỹ thuật đạt yêu cầu. Ngược lại, hiện thông báo thành công khi thực tế chưa tạo đơn là lỗi dù HTTP status là 200.

Có thể đặt chỉ số chuyển đổi cạnh SLI để điều tra tác động. Không nên tự coi mọi lượt bỏ dở là lỗi hoặc tự loại mọi lượt bỏ dở khỏi phép đo: trước hết cần xác định người dùng đổi ý, gặp lỗi hay chờ quá lâu.

## 2. Chọn những hành trình cần được bảo vệ trước

Bắt đầu từ một số hành trình có ảnh hưởng rõ và có người chịu trách nhiệm. Với mỗi hành trình, ghi lại:

- Người dùng bị ảnh hưởng: khách mua hàng, nhân viên vận hành hay một hệ thống khác gọi API.
- Hậu quả nếu không hoàn thành: không truy cập được dịch vụ, không xác nhận được giao dịch, hoặc ra quyết định dựa trên dữ liệu cũ.
- Tần suất và thời điểm sử dụng: liên tục, theo đợt hoặc tập trung ở một khoảng thời gian.
- Khả năng nhận biết kết quả: có tín hiệu thành công, lỗi, hết hạn và cách liên kết các bước hay chưa.

Không chỉ xếp theo lưu lượng. Một hành trình khôi phục tài khoản ít được dùng vẫn có thể quan trọng khi người dùng cần quay lại dịch vụ. Ngược lại, endpoint phục vụ polling với lưu lượng rất lớn có thể che khuất hành trình xác nhận đơn có lưu lượng nhỏ hơn.

Với hành trình “gửi đơn và nhận xác nhận”, bản đồ ban đầu có thể là:

```mermaid
flowchart LR
    A[Người dùng gửi đơn] --> B[Giao diện kiểm tra và gửi yêu cầu]
    B --> C[API tiếp nhận]
    C --> D[Xử lý và lưu đơn]
    D --> E[Trả hoặc cập nhật kết quả]
    E --> F[Người dùng thấy xác nhận]
    D --> G[Gửi thông báo bổ sung]
```

Trước khi đo, quyết định xác nhận trên giao diện hay cả thông báo bổ sung mới là kết thúc bắt buộc. Nếu email chỉ hỗ trợ tra cứu, lỗi email không nhất thiết làm hỏng hành trình xác nhận trên web. Nếu sản phẩm cam kết giao mã xác nhận qua email để người dùng tiếp tục, email lại nằm trong ranh giới cần bảo vệ. Ranh giới này phải theo chức năng sản phẩm, không theo việc team nào sở hữu dịch vụ gửi mail.

## 3. Chọn đặc tính chất lượng phù hợp với kết quả

Một hành trình thường cần hơn một góc nhìn, nhưng không cần biến mọi metric thành SLO. Hãy chọn đặc tính có thể làm thay đổi đánh giá của người dùng về kết quả.

| Đặc tính | Câu hỏi thiết kế | Ví dụ SLI cho hành trình |
|---|---|---|
| Khả dụng | Hệ thống có cung cấp được kết quả hợp lệ không? | Số lần gửi đơn có kết luận hợp lệ chia số lần gửi đủ điều kiện |
| Độ trễ | Kết quả đến trong khoảng thời gian chấp nhận được không? | Số lần xác nhận đạt hạn ba giây chia số lần thử theo hợp đồng đã chọn |
| Tính đúng đắn | Kết quả có đúng với yêu cầu và dữ liệu nghiệp vụ không? | Số tệp xuất vượt qua kiểm tra nội dung chia số yêu cầu xuất đủ điều kiện |
| Độ mới | Dữ liệu mới đã xuất hiện kịp cho người sử dụng chưa? | Số lần đọc có dữ liệu mới không quá hai phút chia số lần đọc đủ điều kiện |
| Độ bền dữ liệu | Dữ liệu đã xác nhận lưu có còn lấy lại được khi cần không? | Tỷ lệ đối tượng được kiểm tra vẫn truy xuất và xác thực đúng theo phạm vi đã định |

Datadog phân nhóm các gợi ý SLI theo dịch vụ request/response, lưu trữ và pipeline; trong đó correctness và freshness đặc biệt phù hợp khi giá trị sử dụng phụ thuộc vào dữ liệu được xử lý. [SLO Checklist](https://docs.datadoghq.com/service_level_objectives/guide/slo-checklist/)

Các ví dụ trong bảng là điểm xuất phát, chưa phải công thức dùng chung. “Đúng” cần một quy tắc kiểm tra; “mới” cần timestamp gốc đáng tin cậy và ranh giới dữ liệu cần tính; “đã lưu” cần biết hệ thống đã xác nhận ở bước nào. Nếu chưa có cơ chế đánh giá tính đúng đắn, nên ghi đó là khoảng trống đo lường, thay vì thay thế bằng HTTP 200 rồi gọi là correctness.

Lưu lượng và mức sử dụng tài nguyên vẫn hữu ích. Số request giúp biết mẫu số có đủ lớn hay không; queue depth, CPU, connection pool và độ trễ database giúp tìm nguyên nhân. Tuy nhiên, một ngưỡng CPU vượt mức không tự chứng minh rằng hành trình đã thất bại. Mối liên hệ giữa tài nguyên và kết quả cần được quan sát qua dữ liệu của hệ thống cụ thể.

## 4. Viết hợp đồng đo trước khi chọn truy vấn

Một tỷ lệ có ý nghĩa khi người đọc biết một đơn vị trong mẫu số đại diện cho điều gì. Có thể dùng tám câu hỏi để chuyển tên hành trình thành đặc tả:

| Thành phần | Điều cần quyết định |
|---|---|
| Phạm vi | Ứng dụng, môi trường, kênh truy cập và nhóm người dùng nào được tính? |
| Bắt đầu | Tín hiệu nào cho biết một lần thử đã bắt đầu và đủ điều kiện? |
| Kết thúc | Tín hiệu nào chứng minh kết quả đã đến đúng điểm quan sát? |
| Đạt yêu cầu | Điều kiện về kết quả, nội dung và thời gian là gì? |
| Không đạt | Lỗi rõ ràng, kết quả sai và hết hạn được phân loại thế nào? |
| Loại trừ | Trường hợp nào không thuộc cam kết, với lý do cụ thể nào? |
| Đơn vị đếm | Một request, một lần thử logic, một job hay một khoảng thời gian? |
| Khoảng trống | Người dùng hoặc lỗi nào cơ chế hiện tại chưa nhìn thấy? |

### Một lần thử và nhiều request là hai đơn vị khác nhau

Giả sử giao diện gửi một lệnh, request đầu timeout và thư viện thử lại. Người dùng cuối cùng nhận được kết quả sau bốn giây. Có thể quan sát hai request nhưng chỉ một lần thử của người dùng.

- SLI theo request phản ánh hai lần gọi mạng theo quy tắc phân loại request.
- SLI theo lần thử logic phản ánh một kết quả cuối cùng, với thời gian tính từ lần bắt đầu ban đầu.
- Số lần retry là tín hiệu giải thích vì sao hành trình chậm hoặc tốn tài nguyên hơn.

Nếu SLO bảo vệ thời gian chờ của người dùng, việc khởi động lại đồng hồ khi retry làm mất phần chờ đã xảy ra. Nếu SLO bảo vệ một API cho khách tích hợp, việc đo từng request có thể hợp lý. Lựa chọn cần được ghi trong hợp đồng, vì hai tỷ lệ có thể cùng đúng về số học nhưng trả lời hai câu hỏi khác nhau.

Để đếm theo lần thử logic, hệ thống cần nhận diện lần thử và chống ghi nhận trùng tại nơi tổng hợp kết quả. Mã tương quan có thể nằm trong log hoặc sự kiện phục vụ điều tra. Khi xuất metric, dùng các nhóm ổn định như tên hành trình và loại kết quả; không cần biến mỗi mã lần thử thành một tag của chuỗi metric.

### Hết hạn cũng là một kết quả cần được ghi nhận

Nếu chỉ phát metric khi có phản hồi thành công, request treo hoặc tiến trình chết có thể không xuất hiện trong mẫu số. Tỷ lệ tốt lên chỉ vì các trường hợp tệ nhất không gửi được sự kiện kết thúc.

Một cách thiết kế cho ví dụ là đăng ký lần thử ở điểm bắt đầu, rồi kết thúc đúng một lần khi nhận kết quả, nhận lỗi hoặc chạm deadline. Cần có cơ chế đối chiếu lần thử đã bắt đầu nhưng chưa đóng; một callback thành công ở ứng dụng đơn lẻ chưa giải quyết được trường hợp ứng dụng chết giữa chừng. Nếu kết quả đến sau deadline, nó có thể phục vụ điều tra hoặc cập nhật trạng thái nghiệp vụ, nhưng không biến lần thử đã hết hạn thành lần thử đạt hạn.

Khi tính theo cửa sổ thời gian, không ghép tùy ý “số bắt đầu trong cửa sổ” với “số kết thúc trong cửa sổ”. Một lần thử bắt đầu trước cửa sổ nhưng kết thúc trong cửa sổ sẽ làm hai tập không còn khớp. Có thể chọn đếm toàn bộ kết quả đã được phân loại ở thời điểm đóng, hoặc phân tích một nhóm lần thử bắt đầu trong cùng khoảng và chờ đủ deadline. Dù chọn cách nào, phải ghi rõ quy tắc thời gian và độ trễ của phép đo.

### Loại trừ phải dựa vào ý nghĩa của cam kết

Không nên lấy nguyên một dải HTTP status làm định nghĩa “lỗi của người dùng”. Lỗi xác thực do token bị hỏng trong bản phát hành mới có thể trả 4xx nhưng vẫn là sự cố của hệ thống. Một request nhập sai dữ liệu được giải thích đúng, rõ ràng lại có thể hoàn thành chức năng kiểm tra dữ liệu như thiết kế.

Với hủy thao tác và bỏ dở, cần phân biệt:

1. Người dùng chủ động rút yêu cầu trước khi hệ thống có trách nhiệm hoàn tất.
2. Người dùng rời đi sau khi chờ quá lâu hoặc gặp lỗi.
3. Không đủ tín hiệu để xác định nguyên nhân kết thúc.

Nhóm thứ ba là sự không chắc chắn của phép đo. Không nên mặc định chuyển nó thành thành công hoặc loại trừ. Hợp đồng cần một chính sách nhất quán và một chỉ số theo dõi phần chưa phân loại, để team biết tỷ lệ SLI đang bao phủ bao nhiêu hoạt động thực tế.

## 5. Chọn tử số và mẫu số để trả lời đúng câu hỏi

Với SLI theo sự kiện, gọi:

```text
E = số lần thử đủ điều kiện đã được phân loại trong tập quan sát
G = số lần thử đạt điều kiện tốt
B = số lần thử không đạt điều kiện tốt

E = G + B
SLI = G / E = G / (G + B)
```

Một lần thử không được đồng thời nằm trong G và B. Đồng thời, các lần thử đủ điều kiện phải có đường đi đến một trong hai nhóm theo quy tắc đo. Phần chưa phân loại cần được theo dõi riêng và xử lý theo chính sách đã công bố; không được biến mất âm thầm khỏi báo cáo.

### Ví dụ: cùng dữ liệu, ba cách đánh giá

Xét một tập 100.000 lần thử gửi đơn đã có kết quả cuối hoặc đã hết deadline. “Thành công” ở đây nghĩa là hệ thống cung cấp kết luận hợp lệ theo hợp đồng; ngưỡng nhanh là ba giây. Không có lần thử đang chờ phân loại trong tập minh họa.

| Kết quả cuối | Số lần thử |
|---|---:|
| Thành công trong ba giây | 98.000 |
| Thành công nhưng quá ba giây | 1.000 |
| Lỗi, sai kết quả hoặc hết deadline | 1.000 |
| Tổng đủ điều kiện | 100.000 |

Từ đó có ba tỷ lệ:

```text
Khả dụng:
    99.000 / 100.000 = 99%

Nhanh, với điều kiện đã thành công:
    98.000 / 99.000 ≈ 98,99%

Vừa thành công vừa nhanh, trên mọi lần thử đủ điều kiện:
    98.000 / 100.000 = 98%
```

Tỷ lệ thứ hai giúp đánh giá tốc độ trong các lần đã thành công. Nó không trả lời đầy đủ “bao nhiêu lần thử của người dùng vừa thành công vừa nhanh”, vì 1.000 lần lỗi không nằm trong mẫu số. Tỷ lệ thứ ba trả lời trực tiếp câu hỏi đó. Không có quy tắc buộc mọi SLI latency phải dùng chung một mẫu số; điều quan trọng là tên, mô tả và phép tính phải đồng nhất.

Cũng không thể thay tỷ lệ số lần đạt hạn bằng độ trễ trung bình. Chín lần hoàn tất trong một giây và một lần mất 21 giây có trung bình ba giây, nhưng chỉ 90% đạt ngưỡng ba giây. Percentile giúp mô tả phân bố; muốn đếm tỷ lệ đạt ngưỡng thì cần cơ chế đếm các quan sát ở hai phía ngưỡng, hoặc phân loại sự kiện tương ứng.

### Tổng hợp theo lưu lượng hay theo thời gian

Giả sử một phút có 10 lần thử và 1 lỗi; phút tiếp theo có 990 lần thử và không lỗi. Tỷ lệ tốt của hai phút là 90% và 100%.

```text
Trung bình hai tỷ lệ phút:
    (90% + 100%) / 2 = 95%

Tỷ lệ trên tổng số lần thử:
    (9 + 990) / (10 + 990) = 99,9%
```

Nếu hợp đồng đo theo lần thử, giá trị cần dùng cho cả tập là 99,9%. Trung bình các tỷ lệ phút trao trọng số ngang nhau cho phút ít và nhiều người dùng. Ngược lại, nếu hợp đồng cố ý đánh giá mỗi khoảng thời gian đạt hay không đạt một điều kiện, đó là một định nghĩa theo thời gian và cần được gọi, tính toán theo định nghĩa ấy.

## 6. Chọn điểm quan sát và ghi rõ phần chưa nhìn thấy

Cùng một hành trình, dữ liệu từ những vị trí khác nhau có thể trả lời những câu hỏi khác nhau:

| Điểm đo | Câu hỏi có thể trả lời | Giới hạn cần ghi trong đặc tả |
|---|---|---|
| Metric ở API hoặc gateway | Lần gọi đã đến điểm này có trả kết quả đúng quy tắc và đủ nhanh không? | Không tự biết lỗi trước khi request đến đây hoặc giao diện có hiển thị kết quả không |
| Sự kiện kết thúc nghiệp vụ | Lệnh hoặc job có đạt trạng thái cuối đúng không? | Cần liên kết với lần bắt đầu, xử lý trùng và thiếu kết thúc |
| RUM hoặc tín hiệu từ ứng dụng khách | Người dùng trong phần được quan sát có hoàn tất thao tác và thấy kết quả không? | Phụ thuộc vào instrumentation và khả năng gửi telemetry của ứng dụng khách |
| Synthetic test | Kịch bản đã định có chạy được từ điểm kiểm tra tại những lần được thực thi không? | Không đại diện tự động cho mọi thiết bị, dữ liệu và đường đi của người dùng thật |
| Trace và log chi tiết | Bước nào chậm hoặc lỗi, và dữ liệu liên quan là gì? | Cần hiểu phạm vi thu thập trước khi dùng các bản ghi tìm được làm mẫu số |

Bảng này là cách phân tích phạm vi đo. Ví dụ, có thể chọn SLI chính ở ứng dụng khách và dùng API metrics để phân rã nguyên nhân; hoặc bắt đầu bằng API SLI khi chưa có phép đo cuối hành trình, đồng thời đặt tên thể hiện đúng ranh giới “gửi đơn tại API”.

Không cộng các mẫu số từ RUM, API và Synthetic vào một tổng chung. Một thao tác có thể xuất hiện ở cả RUM lẫn API, còn một lượt Synthetic là hoạt động kiểm tra theo lịch. Chúng có đơn vị, quần thể và tần suất khác nhau. Đặt cạnh nhau để bổ sung bằng chứng thường rõ hơn một tỷ lệ tổng hợp không có ý nghĩa nhất quán.

## 7. Chuyển đặc tả thành phép đo trong Datadog

### SLO theo số sự kiện

Metric-based SLO phù hợp khi hợp đồng đếm lần thử đạt và không đạt. Giao diện hiện tại của Datadog dùng lựa chọn **By Count**, với truy vấn good events và bad events; SLI là good chia good cộng bad. Truy vấn total events vẫn tồn tại cho định nghĩa cũ, nhưng việc tạo định nghĩa mới với total query dùng API. Vì vậy cần đọc đúng loại trường đang xuất hiện thay vì dán công thức total vào ô bad. [Metric-based SLOs](https://docs.datadoghq.com/service_level_objectives/metric/)

Ví dụ team thiết kế một metric COUNT riêng:

```text
learning.journey.attempts

env:prod
journey:submit_order
channel:web
result:fast_success | slow_success | failure
```

Mỗi lần thử chỉ tăng một nhóm kết quả, sau khi đã phân loại cuối. Ba giá trị `result` là quy ước của ví dụ; ứng dụng hoặc bộ tổng hợp phải thực sự phát dữ liệu theo quy ước này. Datadog không suy ra trạng thái nghiệp vụ từ tên metric.

| SLI muốn đo | Good events | Bad events |
|---|---|---|
| Có kết luận hợp lệ | `fast_success` và `slow_success` | `failure` |
| Có kết luận hợp lệ trong ba giây | `fast_success` | `slow_success` và `failure` |
| Nhanh trong số lần thành công | `fast_success` | `slow_success` |

Trong hàng cuối, các lần thất bại cố ý không thuộc quần thể của chỉ số. Mô tả phải nói rõ điều đó, và nên có SLI khả dụng riêng để nhìn được phần thất bại. Với hai hàng đầu, cả ba nhóm đều đóng góp vào good hoặc bad.

Giữ cùng filter `env`, `journey`, `channel` và cùng cách nhóm ở các truy vấn. Nếu tử số lấy toàn bộ production nhưng phần bad chỉ lấy một vùng, phép tính không còn mô tả cùng quần thể. Kiểm tra tên tag và giá trị đang có trong metric thực tế trước khi cấu hình.

Datadog yêu cầu các truy vấn loại này dùng COUNT, RATE hoặc DISTRIBUTION đã bật percentile. Với distribution, threshold query có thể đếm các giá trị thỏa điều kiện số, thay vì dùng trực tiếp một giá trị p95 làm số sự kiện tốt. Cần xác minh đơn vị của duration trước khi đặt ngưỡng. [Metric-based SLOs](https://docs.datadoghq.com/service_level_objectives/metric/)

### SLO theo thời gian

Nếu câu hỏi là “bao nhiêu phần thời gian hành trình ở trạng thái tốt”, có thể cần SLO theo thời gian. Time Slice SLO xác định trạng thái tốt của khoảng thời gian bằng điều kiện trên metric; monitor-based SLO sử dụng trạng thái monitor. Time Slice không đòi hỏi một monitor nền. Đây là hai cách triển khai khác với phép đếm mọi lần thử của người dùng. [SLO Type Comparison](https://docs.datadoghq.com/service_level_objectives/guide/slo_types_comparison/)

Ví dụ “tỷ lệ phút mà kịch bản đăng nhập đạt điều kiện đã định” có mẫu số là thời gian theo cấu hình. Nó không đồng nghĩa với “tỷ lệ lần đăng nhập thật thành công”. Khi chọn loại SLO, cần quyết định đơn vị cam kết trước, rồi mới chọn cách thể hiện tương ứng trên giao diện.

### Nếu dùng RUM Operations hoặc Journey Monitoring

RUM Operations cung cấp metric số lượng operation và thời gian operation để xây dựng SLO. Chúng đo vòng đời operation đã instrument, nên điểm bắt đầu, thành công và thất bại vẫn phải tương ứng với thao tác kỹ thuật cần bảo vệ. Không nên suy luận rằng mọi bước trong một funnel đã có hợp đồng operation hoàn chỉnh. [Operations Monitoring](https://docs.datadoghq.com/real_user_monitoring/operations_monitoring/)

Khi dùng các công thức SLO được Datadog hướng dẫn cho RUM Operations, đọc riêng quy tắc abandonment. Hướng dẫn hiện tại loại abandonment khỏi bad của availability, còn latency xét các lần thành công và các lần abandoned chậm theo công thức riêng. Vì vậy, tên “latency SLO” không bảo đảm mẫu số giống ví dụ tự thiết kế trong bài. Các bộ lọc và đơn vị nanosecond của metric duration cũng cần đúng theo hướng dẫn đó. [Best Practices for Creating SLOs for RUM Operations](https://docs.datadoghq.com/real_user_monitoring/guide/best-practices-for-creating-slos-on-operations/)

Nếu tổ chức đã sử dụng Journey Monitoring, trạng thái hành trình có thể kết hợp SLO trên RUM operation được liên kết với SLO uptime của Synthetic test suite. Trạng thái tổng hợp đó không tạo ra một tỷ lệ thành công mới trên mọi lần thử người dùng. Vẫn cần xem SLI và phạm vi của từng đầu vào. Khả năng sử dụng sản phẩm phụ thuộc Datadog site và quyền truy cập sản phẩm của tổ chức. [Journey Status](https://docs.datadoghq.com/journey_monitoring/status/)

## 8. Nhóm dữ liệu để nhìn thấy ảnh hưởng thực tế

Một tỷ lệ toàn cục có thể che một nhóm nhỏ bị hỏng hoàn toàn. Giả sử 99.000 lần thử của vùng A đều thành công, còn 1.000 lần thử của vùng B đều thất bại. Tỷ lệ chung là 99%, nhưng người dùng vùng B không hoàn thành được thao tác nào trong tập quan sát.

Chọn một vài chiều phân tách gắn với cách người dùng sử dụng dịch vụ và khả năng xử lý sự cố, chẳng hạn:

- Môi trường để tách production khỏi hoạt động thử nghiệm.
- Hành trình hoặc loại thao tác để không trộn tìm kiếm với xác nhận đơn.
- Kênh web/mobile nếu cơ chế triển khai và trải nghiệm khác nhau.
- Vùng phục vụ nếu sự cố thường có ranh giới vùng.

Không nhất thiết tạo SLO riêng cho mọi tổ hợp. Có thể bắt đầu bằng SLO chính và phân tích nhóm trên dashboard, rồi quyết định nhóm nào cần cam kết riêng. Nhóm ít lưu lượng cần xem cả số lượng và tỷ lệ: một lỗi trên một lần thử có ý nghĩa khác về quy mô ảnh hưởng so với mười nghìn lỗi trên mười nghìn lần thử, dù cả hai cùng có tỷ lệ thất bại 100%.

Giữ tập giá trị tag có giới hạn và có ý nghĩa vận hành. Gắn `attempt_id` hoặc mã đơn vào metric làm số chuỗi tăng theo từng lần thử; dùng chúng trong tín hiệu chi tiết để nối log và trace sẽ phù hợp hơn. Với metric phục vụ SLO, mục đích chính là đếm theo các nhóm cần quyết định, không lưu lại danh tính của mọi sự kiện.

Đồng thời quan sát sức khỏe của phép đo:

```text
Số lần bắt đầu đã ghi nhận
Số lần đã có phân loại cuối
Số lần đang chờ nhưng chưa quá deadline
Số lần quá deadline chưa có phân loại
Số kết quả trùng hoặc không nối được về lần bắt đầu
```

Các số này không mặc nhiên là tử số/mẫu số của SLO. Chúng giúp phát hiện lỗi instrumentation. Nếu số lần thử giảm về không trong khi sản phẩm vẫn có giao dịch, cần điều tra đường thu thập trước khi kết luận dịch vụ hoàn toàn ổn định. Với một tập không có sự kiện, không tự gán tỷ lệ thành công 100% chỉ để lấp ô trống trên dashboard.

## 9. Mẫu đặc tả hoàn chỉnh cho một hành trình

Dưới đây là hợp đồng minh họa cho “xác nhận kết quả gửi đơn trên web”. Khối này là tài liệu thiết kế, không phải file cấu hình Agent, payload API hay cú pháp tạo SLO có thể áp dụng trực tiếp.

```yaml
journey: submit_order
user: nguoi_mua_tren_web
scope:
  env: prod
  channel: web
unit: logical_attempt
start: ung_dung_khach_tiep_nhan_lenh_gui_don_hop_le
end: ung_dung_khach_ghi_nhan_hoan_tat_hien_thi_ket_luan
retry: cung_lan_thu_khong_khoi_dong_lai_dong_ho
fast_threshold_seconds: 3
classification_deadline_seconds: 30
valid_conclusion:
  - don_duoc_xac_nhan_voi_trang_thai_nhat_quan
  - tu_choi_nghiep_vu_co_ma_ly_do_theo_hop_dong
result_classes:
  fast_success: ket_luan_hop_le_trong_3_giay
  slow_success: ket_luan_hop_le_sau_3_giay_nhung_khong_qua_deadline
  failure: loi_ky_thuat_hoac_ket_luan_sai_hoac_qua_deadline
counting_time: thoi_diem_phan_loai_cuoi
primary_sli: fast_success / (fast_success + slow_success + failure)
secondary_sli: (fast_success + slow_success) / all_classified_attempts
metric_dimensions:
  - env
  - journey
  - channel
  - serving_region
owner: nhom_phu_trach_hanh_trinh_dat_hang
```

Một số quyết định cần đi kèm khối trên:

**Ranh giới trách nhiệm.** Đặc tả bắt đầu khi ứng dụng khách nhận lệnh gửi hợp lệ, kết thúc khi ghi nhận cập nhật kết luận trên giao diện. Nếu chỉ triển khai metric tại API, phép đo chưa đạt ranh giới này; cần ghi là SLI đại diện ở API hoặc bổ sung tín hiệu ứng dụng khách. Sự kiện cập nhật giao diện cũng chưa chứng minh người dùng đã đọc hay hiểu thông báo.

**Từ chối nghiệp vụ.** Tập mã kết luận hợp lệ phải được thống nhất. Đưa một lỗi hệ thống vào danh sách từ chối nghiệp vụ chỉ để tăng SLI sẽ làm sai câu hỏi đang đo. Việc đơn có được chấp nhận về mặt kinh doanh nên được theo dõi riêng nếu cần phân tích chuyển đổi.

**Chính sách đóng lần thử.** Mỗi lần thử cần đúng một phân loại cuối. Sự kiện đến muộn sau deadline không được tăng thêm một lần thành công cho cùng lần thử. Nơi đếm cần xử lý retry của chính đường gửi telemetry, vì gửi lại bản ghi cũng có thể gây đếm trùng.

**Khoảng trống quan sát.** Có thể còn lỗi trước khi SDK khởi tạo, mất kết nối làm không gửi được sự kiện hoặc thiếu end event ở một nhánh giao diện. Ghi rõ cách phát hiện từng khoảng trống, thay vì tuyên bố mọi lần thử đều đã được bao phủ chỉ vì đã có metric.

**Bằng chứng điều tra.** Metric cho biết nhóm nào suy giảm; log, trace và sự kiện chi tiết giúp giải thích nguyên nhân. Các tín hiệu nên có khóa tương quan phù hợp để người vận hành đi từ khoảng thời gian và nhóm bị ảnh hưởng đến một số lần thử đại diện. Không cần biến mọi khóa tương quan thành dimension của SLO.

## 10. Gắn ngưỡng và mục tiêu với điều người dùng cần

Ngưỡng “ba giây” phân loại một lần thử nhanh hay chậm. Mục tiêu “99,5% trong một cửa sổ” đánh giá bao nhiêu phần của tập quan sát cần đạt. Đây là hai quyết định khác nhau:

```text
Điều kiện tốt của từng lần thử:
    Có kết luận hợp lệ trong không quá 3 giây.

Mục tiêu trên tập quan sát:
    Ít nhất 99,5% lần thử đủ điều kiện đạt điều kiện tốt.
```

Cả hai con số trên chỉ để minh họa. Khi chọn giá trị thực tế, trao đổi với người chịu trách nhiệm sản phẩm về thời gian chờ chấp nhận được, xem phân bố đã đo và xác định hậu quả của các lần vượt hạn. Một ngưỡng vừa đủ để dashboard có màu xanh nhưng người dùng vẫn phải thử lại nhiều lần sẽ không phục vụ mục đích của SLO.

Error budget cũng mang đơn vị của SLI đã chọn. Trên một tập cố định 100.000 lần thử, mục tiêu 99,5% cho phép 500 lần không tốt. Nếu SLI chính trong ví dụ chỉ đạt 98%, số lần không tốt là 2.000; phép so sánh đó dùng sự kiện, không phải số phút downtime. Muốn nói về ngân sách thời gian phải có định nghĩa SLI theo thời gian tương ứng. Khi báo cáo SLO theo cửa sổ cuốn, cần để công cụ tính lại trên dữ liệu thực sự thuộc cửa sổ, thay vì giữ nguyên mẫu số của ví dụ cố định.

Tên SLO nên thể hiện đủ để người khác đọc đúng: “Web production: xác nhận kết quả gửi đơn hợp lệ trong 3 giây” rõ hơn “Checkout health”. Mô tả bổ sung đơn vị đếm, loại trừ, chủ sở hữu và liên kết đến bằng chứng. Không cần nhét tất cả chi tiết của hợp đồng vào tên.

## 11. Quy trình áp dụng cho một hành trình mới

**Bước 1 — Viết một câu về kết quả.** Chọn một hành trình, chỉ rõ người dùng và kết quả. Chuyển “job đã chạy” thành “người yêu cầu lấy được báo cáo đúng trước hạn”; chuyển “trả 200” thành “giao diện nhận được một kết luận hợp lệ”.

**Bước 2 — Vẽ ranh giới và các nhánh kết thúc.** Ghi điểm bắt đầu, kết thúc, lỗi, timeout và hủy. Với tác vụ bất đồng bộ, tách “đã tiếp nhận” khỏi “đã hoàn tất”. Một HTTP 202 xác nhận tiếp nhận không chứng minh báo cáo đã sẵn sàng để tải.

**Bước 3 — Chốt đơn vị và phép phân loại.** Quyết định đếm request hay lần thử logic, good và bad là gì, retry có dùng chung đồng hồ không. Lấy vài tình huống cụ thể như thành công nhanh, thành công chậm, timeout và lỗi kết quả để giải thích mỗi tình huống tăng nhóm nào. Nếu hai người phân loại khác nhau, hợp đồng còn thiếu quyết định.

**Bước 4 — Chọn nguồn thực thi phép đo.** Kiểm tra metric có đúng loại, tag và đơn vị; điểm đo có bao phủ ranh giới đã viết không. Nếu dùng log hoặc trace để tạo metric, cần biết dữ liệu nào đi vào nguồn đếm, nguồn nào chỉ còn phục vụ điều tra và những lần thiếu telemetry được phát hiện bằng cách nào.

**Bước 5 — Đối chiếu số đếm trước khi dùng để quyết định.** Trong phạm vi được phép của hệ thống thực tế, dùng các lần thử có kết quả đã biết để đối chiếu đường ghi nhận. Một lần thử thành công không được tăng hai lần vì retry; một lần hết hạn phải được phân loại theo chính sách. Đồng thời xem số bắt đầu, số đóng và phần chưa phân loại để tìm sai lệch về bao phủ.

**Bước 6 — Tạo SLO và đường điều tra tương ứng.** Chọn loại theo sự kiện hay theo thời gian, đặt mục tiêu và cửa sổ sau khi định nghĩa SLI đã rõ. Chuẩn bị dashboard thể hiện SLI, lưu lượng, các nhóm quan trọng và tín hiệu chất lượng thu thập. Từ một điểm suy giảm, người vận hành cần đi được đến log hoặc trace liên quan để giải thích điều đã xảy ra.

**Bước 7 — Xem lại khi hành trình thay đổi.** Thêm bước xác thực, chuyển sang xử lý bất đồng bộ, thay chính sách retry hoặc thay điểm kết thúc đều có thể đổi ý nghĩa SLI. Ghi phiên bản và thời điểm thay đổi định nghĩa, để việc so sánh trước và sau không nhầm một thay đổi phép đo với cải thiện độ tin cậy.

Đầu ra của quy trình là một hợp đồng mà team sản phẩm, vận hành và phát triển cùng đọc được: kết quả nào được bảo vệ, những ai nằm trong mẫu số, mỗi trường hợp được tính ra sao, dữ liệu nằm ở đâu và ai xử lý khi chỉ số suy giảm. Khi hợp đồng ấy rõ ràng, Datadog mới có thể thể hiện một tỷ lệ gắn với quyết định vận hành và trải nghiệm cần bảo vệ.