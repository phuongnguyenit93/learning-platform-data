# Xác định dịch vụ, hành trình người dùng và kết quả cần bảo vệ

Một cảnh báo vận hành chỉ có ích khi người nhận hiểu dịch vụ nào đang gặp vấn đề, người dùng đang bị ảnh hưởng ra sao và cần hành động gì để khôi phục kết quả mong đợi. Vì vậy, trước khi đặt ngưỡng CPU, tỷ lệ lỗi hay độ trễ, đội vận hành cần thống nhất ba điều: **ranh giới của dịch vụ**, **hành trình người dùng quan trọng** và **kết quả mà dịch vụ phải bảo vệ**.

Trong phạm vi `DEVOPS_ALERTING_STRATEGY`, mục tiêu là thiết kế cảnh báo có thể hành động dựa trên tín hiệu sức khỏe dịch vụ, SLO và mức độ ảnh hưởng tới người dùng. Việc xác định đúng ngữ cảnh từ đầu giúp các bước tiếp theo như đặt ngưỡng, grouping, inhibition, định tuyến tới đội trực, xây runbook và kiểm thử đường truyền cảnh báo có căn cứ rõ ràng.

## Kết quả cần đạt

Sau bài học, bạn có thể:

- Mô tả một dịch vụ bằng trách nhiệm mà nó cung cấp, ranh giới vận hành, người sở hữu và các phụ thuộc chính.
- Tách một hành trình người dùng thành các bước có điểm bắt đầu, điều kiện thành công và các điểm có thể gây gián đoạn.
- Chọn kết quả cần bảo vệ và biểu diễn chúng bằng các chỉ số mức dịch vụ (SLI) cùng mục tiêu mức dịch vụ (SLO) phù hợp.
- Ước lượng mức ảnh hưởng của sự cố để phân biệt cảnh báo cần đánh thức người trực với tín hiệu chỉ cần theo dõi hoặc tạo công việc xử lý.
- Ghi lại đủ ngữ cảnh để một cảnh báo có thể được định tuyến tới đúng đội và dẫn người nhận tới hành động tiếp theo.

## 1. Xác định dịch vụ và ranh giới trách nhiệm

### Dịch vụ là một năng lực có người sử dụng

Trong thiết kế cảnh báo, dịch vụ nên được hiểu là một năng lực có hợp đồng đầu vào và đầu ra, có người dùng hoặc hệ thống tiêu thụ, có đội chịu trách nhiệm vận hành và có kết quả cần duy trì. Dịch vụ có thể được triển khai bằng một hoặc nhiều ứng dụng, worker, cơ sở dữ liệu và tài nguyên hạ tầng.

Không nên mặc định một máy chủ, pod, container hay tiến trình tương ứng với một dịch vụ. Đó thường là thành phần triển khai. Một dịch vụ có thể tiếp tục phục vụ người dùng khi một instance bị thay thế; ngược lại, một thành phần dùng chung có thể làm nhiều dịch vụ cùng suy giảm. Nếu coi mỗi tài nguyên là một dịch vụ độc lập, hệ thống cảnh báo dễ tạo nhiều thông báo trùng lặp mà không chỉ ra được năng lực nào đang hỏng.

Hãy phân biệt các khái niệm sau:

| Khái niệm | Ý nghĩa trong vận hành | Ví dụ |
|---|---|---|
| Sản phẩm | Giá trị hoặc trải nghiệm tổng thể được cung cấp cho khách hàng | Nền tảng bán hàng trực tuyến |
| Dịch vụ | Năng lực có thể mô tả, đo lường và giao trách nhiệm vận hành | Dịch vụ thanh toán đơn hàng |
| Thành phần | Phần mềm hoặc tài nguyên tham gia cung cấp dịch vụ | API thanh toán, worker xử lý giao dịch, cơ sở dữ liệu |
| Phụ thuộc | Năng lực bên trong hoặc bên ngoài mà dịch vụ cần để hoàn thành công việc | Nhà cung cấp thanh toán, DNS, message broker |

Một ranh giới dịch vụ hữu ích phải trả lời được bốn câu hỏi:

1. Dịch vụ chịu trách nhiệm hoàn thành việc gì?
2. Người dùng hoặc hệ thống khác tương tác với nó qua đâu?
3. Đội nào chịu trách nhiệm khôi phục khi dịch vụ suy giảm?
4. Có bằng chứng nào cho thấy dịch vụ đang hoàn thành hoặc không hoàn thành trách nhiệm đó?

Ranh giới không nhất thiết trùng với ranh giới repository hay deployment. Nếu một API và một worker được phát hành riêng nhưng cùng chịu trách nhiệm hoàn thành một giao dịch, có thể mô hình hóa chúng như các thành phần của cùng một dịch vụ nghiệp vụ. Nếu worker có mục tiêu, chủ sở hữu và SLO độc lập, nó có thể cần được quản lý như một dịch vụ riêng. Quyết định này nên dựa trên trách nhiệm, cách đo lường và cách xử lý sự cố.

### Lập hồ sơ ngữ cảnh dịch vụ

Với mỗi dịch vụ quan trọng, hãy ghi tối thiểu:

- **Tên và mục đích:** dịch vụ cung cấp năng lực gì, cho ai.
- **Người dùng và hệ thống tiêu thụ:** khách hàng, ứng dụng nội bộ, API hoặc tác vụ định kỳ.
- **Điểm vào:** endpoint, giao diện, topic, lịch chạy hoặc giao thức mà bên tiêu thụ sử dụng.
- **Thành phần chính:** ứng dụng, worker, kho dữ liệu và các phần triển khai quan trọng.
- **Phụ thuộc:** dịch vụ nội bộ, nhà cung cấp bên ngoài, mạng, DNS, lưu trữ hoặc nền tảng nhắn tin.
- **Chủ sở hữu:** đội chịu trách nhiệm, kênh liên hệ và đội trực nhận cảnh báo.
- **Hợp đồng dịch vụ:** điều kiện thành công, giới hạn thời gian, tính đúng đắn và SLO đã thống nhất.
- **Tài liệu vận hành:** dashboard, runbook và quy trình chuyển cấp khi đội đầu tiên không xử lý được.

Hồ sơ này là điểm tham chiếu cho định tuyến cảnh báo. Một cảnh báo chỉ ghi tên pod hoặc tên metric thường thiếu thông tin để người trực xác định dịch vụ, khách hàng và hành động cần làm.

## 2. Mô tả hành trình người dùng

### Bắt đầu từ việc người dùng muốn hoàn thành

Hành trình người dùng là chuỗi bước mà người dùng hoặc hệ thống tiêu thụ thực hiện để đạt một mục tiêu. Hãy mô tả hành trình bằng ngôn ngữ của kết quả, sau đó mới ánh xạ sang API, service, database và hạ tầng.

Ví dụ với một nền tảng bán hàng, hành trình đặt hàng có thể gồm:

1. Người dùng chọn sản phẩm và số lượng.
2. Hệ thống xác thực giỏ hàng và tính giá cuối cùng.
3. Dịch vụ kho xác nhận và giữ hàng.
4. Dịch vụ đơn hàng tạo giao dịch.
5. Nhà cung cấp thanh toán xác nhận khoản thanh toán.
6. Hệ thống ghi nhận đơn hàng thành công và hiển thị mã đơn cho người dùng.
7. Một tác vụ nền gửi email hoặc thông báo xác nhận.

Điểm kết thúc của hành trình chính cần được định nghĩa rõ. Trong ví dụ này, kết quả cốt lõi có thể là đơn hàng được ghi nhận đúng một lần và người dùng nhận được xác nhận trên giao diện. Email là một bước theo sau có thể bất đồng bộ; lỗi gửi email không nhất thiết có nghĩa là giao dịch đặt hàng thất bại. Nó vẫn cần được theo dõi, nhưng có thể có mục tiêu và mức độ ưu tiên riêng.

### Ghi lại từng hành trình theo cùng một cấu trúc

Với mỗi hành trình quan trọng, hãy ghi:

- **Tác nhân:** ai hoặc hệ thống nào khởi tạo hành trình.
- **Mục tiêu:** việc cần hoàn thành từ góc nhìn người dùng.
- **Điểm bắt đầu:** sự kiện hoặc yêu cầu xác định một lượt thực hiện hợp lệ.
- **Điều kiện thành công:** sự kiện có thể kiểm chứng cho biết mục tiêu đã đạt.
- **Các bước bắt buộc:** bước nào nằm trên đường đi tới kết quả chính.
- **Các bước bất đồng bộ:** công việc nào diễn ra sau khi kết quả chính đã được ghi nhận.
- **Biến thể:** luồng khác nhau theo khu vực, loại tài khoản, phương thức thanh toán hoặc kênh truy cập.
- **Cách nhận biết thất bại:** lỗi, hết thời gian chờ, kết quả sai, dữ liệu không cập nhật hoặc công việc bị tồn đọng.

Phân biệt bước bắt buộc với bước hỗ trợ. Một hệ thống gửi email chậm có thể làm giảm trải nghiệm nhưng không nhất thiết ngăn người dùng hoàn tất thanh toán. Ngược lại, việc không thể giữ hàng có thể khiến giao dịch không thể hoàn thành dù API vẫn trả mã HTTP thành công. Chỉ nhìn vào trạng thái HTTP hoặc sức khỏe của từng thành phần sẽ bỏ sót khác biệt này.

### Ánh xạ hành trình sang dịch vụ và phụ thuộc

Sơ đồ dưới đây minh họa một hành trình đặt hàng. Đây là ví dụ để thảo luận; kiến trúc thực tế có thể có thứ tự hoặc thành phần khác.

```mermaid
flowchart LR
    U[Người dùng] --> C[Checkout API]
    C --> I[Dịch vụ giữ hàng]
    C --> P[Nhà cung cấp thanh toán]
    C --> O[Dịch vụ đơn hàng]
    O --> DB[(Kho dữ liệu đơn hàng)]
    O --> E[Phát sự kiện đơn hàng]
    E --> N[Worker gửi thông báo]
```

Khi lập sơ đồ, đánh dấu rõ:

- Đường đi đồng bộ mà người dùng phải chờ để nhận kết quả.
- Công việc bất đồng bộ có thể hoàn tất sau đó.
- Phụ thuộc bên ngoài mà đội dịch vụ không trực tiếp kiểm soát.
- Điểm lưu trạng thái có thẩm quyền để xác nhận kết quả.
- Ranh giới giữa lỗi của dịch vụ và lỗi do đầu vào hoặc hành động hợp lệ của người dùng.

Sơ đồ phụ thuộc giúp khoanh vùng nguyên nhân, nhưng không tự quyết định mức độ nghiêm trọng. Mức độ nghiêm trọng phải dựa trên việc hành trình và kết quả của người dùng bị ảnh hưởng đến đâu.

## 3. Chọn kết quả cần bảo vệ

### Chuyển mục tiêu người dùng thành kết quả đo được

Một kết quả cần bảo vệ nên diễn đạt được điều người dùng cần nhận, không chỉ điều hệ thống cần làm. Những nhóm kết quả thường gặp gồm:

| Nhóm kết quả | Câu hỏi cần trả lời | Ví dụ tín hiệu |
|---|---|---|
| Khả dụng | Người dùng có thực hiện được thao tác hợp lệ không? | Tỷ lệ yêu cầu hợp lệ hoàn thành |
| Độ trễ | Kết quả có đến trong thời gian chấp nhận được không? | Phân vị độ trễ của giao dịch |
| Tính đúng đắn | Hệ thống có trả hoặc lưu kết quả chính xác không? | Tỷ lệ giao dịch sai, bản ghi trùng hoặc đối soát không khớp |
| Tính kịp thời | Dữ liệu hoặc tác vụ có được cập nhật đủ nhanh không? | Tuổi dữ liệu, thời gian chờ trong hàng đợi |
| Độ bền | Dữ liệu đã xác nhận có được bảo toàn không? | Số lỗi ghi, lỗi phục hồi hoặc mất bản ghi được xác nhận |
| An toàn và quyền truy cập | Người dùng có truy cập đúng quyền và dữ liệu được bảo vệ không? | Tỷ lệ từ chối bất thường, sự kiện truy cập trái phép |

Không phải kết quả nào cũng nên trở thành cảnh báo đánh thức đội trực. Hãy xác định hậu quả, tốc độ hậu quả tăng lên và khả năng can thiệp trước khi chọn cách thông báo. Một chỉ số có thể hữu ích trên dashboard nhưng chưa đủ điều kiện để paging.

### Phân biệt metric, SLI và SLO

- **Metric** là số đo kỹ thuật hoặc nghiệp vụ, chẳng hạn CPU, số request, số đơn hàng hoặc thời gian xử lý.
- **SLI (Service Level Indicator)** là cách đo một khía cạnh cụ thể của chất lượng dịch vụ từ góc nhìn người dùng hoặc hợp đồng dịch vụ.
- **SLO (Service Level Objective)** là mục tiêu định lượng đã thống nhất cho SLI trong một khoảng thời gian.

Metric chỉ trở thành SLI phù hợp khi cách đo phản ánh đúng kết quả cần bảo vệ. Ví dụ, số HTTP 200 không đủ để chứng minh đặt hàng thành công nếu hệ thống trả 200 trước khi lưu đơn hàng hoặc xác nhận thanh toán. Cần xác định sự kiện thành công có ý nghĩa nghiệp vụ và nguồn dữ liệu đáng tin cậy để đo nó.

Ví dụ minh họa cho hành trình checkout:

- SLI khả dụng: số lượt checkout hợp lệ được ghi nhận thành công chia cho tổng số lượt checkout hợp lệ đã bắt đầu.
- SLI độ trễ: tỷ lệ lượt checkout hợp lệ hoàn tất trong giới hạn thời gian đã chọn.
- SLI tính đúng đắn: tỷ lệ giao dịch không bị ghi trùng và có trạng thái thanh toán, đơn hàng nhất quán.
- SLO: mục tiêu tỷ lệ thành công hoặc độ trễ trong một cửa sổ thời gian được thống nhất với chủ sở hữu sản phẩm.

Các con số mục tiêu phải được xác lập từ kỳ vọng người dùng, dữ liệu lịch sử, yêu cầu nghiệp vụ và khả năng vận hành. Không sao chép một tỷ lệ SLO hoặc ngưỡng độ trễ chung cho mọi dịch vụ. Khi định nghĩa SLI, hãy nói rõ mẫu số, điều kiện loại trừ, cửa sổ đo, nguồn dữ liệu và cách xử lý dữ liệu thiếu. Nếu những điều này không rõ, hai dashboard có thể đưa ra kết luận khác nhau về cùng một dịch vụ.

### Gắn kết quả với mức ảnh hưởng

Để đánh giá ảnh hưởng, hãy trả lời:

- Bao nhiêu người dùng hoặc giao dịch bị tác động?
- Hành trình cốt lõi hay chức năng phụ bị gián đoạn?
- Ảnh hưởng xảy ra ở mọi khu vực hay chỉ một phân khúc?
- Người dùng có cách tiếp tục hoặc phương án thay thế an toàn không?
- Dữ liệu có nguy cơ sai, mất, trùng hoặc không thể khôi phục không?
- Tác động đang tăng nhanh hay đã được giới hạn?

Không nên dùng riêng số lượng lỗi tuyệt đối. Một trăm lỗi trong một triệu yêu cầu có thể ít nghiêm trọng hơn mười lỗi trong mười giao dịch của một luồng thanh toán quan trọng. Tỷ lệ, phạm vi người dùng, loại hành trình và hậu quả nghiệp vụ cần được xem cùng nhau.

## 4. Từ ngữ cảnh dịch vụ đến ý định cảnh báo

Trước khi tạo một cảnh báo, hãy viết được câu sau:

> Khi [điều kiện có thể đo], [kết quả hoặc hành trình] đang bị ảnh hưởng ở mức [phạm vi/tốc độ], vì vậy [đội chịu trách nhiệm] cần [hành động cụ thể] trong [khoảng thời gian phù hợp].

Ví dụ: “Khi tỷ lệ checkout hợp lệ hoàn tất giảm liên tục trong khi lưu lượng vẫn bình thường, hành trình đặt hàng đang thất bại đối với người dùng; đội Commerce On-call cần kiểm tra dashboard giao dịch và trạng thái phụ thuộc thanh toán theo runbook checkout.” Tên đội và hành động trong ví dụ cần được thay bằng thông tin thực tế của tổ chức.

Một cảnh báo có thể hành động thường có đủ các thành phần:

1. **Đối tượng:** dịch vụ và hành trình liên quan.
2. **Triệu chứng:** SLI hoặc tín hiệu sức khỏe đang vi phạm mục tiêu.
3. **Ảnh hưởng:** nhóm người dùng, khu vực, tỷ lệ giao dịch hoặc kết quả bị đe dọa.
4. **Mức khẩn cấp:** có cần người trực can thiệp ngay hay có thể xử lý trong giờ làm việc.
5. **Chủ sở hữu:** đội nhận và chịu trách nhiệm điều phối.
6. **Hành động:** dashboard, truy vấn, runbook hoặc bước giảm thiểu đầu tiên.

Ưu tiên cảnh báo dựa trên triệu chứng người dùng có thể quan sát được, chẳng hạn tỷ lệ giao dịch thất bại, độ trễ vượt mục tiêu hoặc hàng đợi làm chậm kết quả. Tín hiệu nguyên nhân như CPU cao, bộ nhớ tăng hoặc một instance lỗi vẫn quan trọng, nhưng thường cần được đặt trong ngữ cảnh. Chúng có thể là cảnh báo sớm hoặc công việc điều tra; chỉ nên paging khi có mức ảnh hưởng và hành động tương ứng.

Một phân loại đơn giản có thể dùng để thống nhất cách phản ứng:

| Mức xử lý | Tình huống điển hình | Phản ứng phù hợp |
|---|---|---|
| Khẩn cấp | Hành trình cốt lõi ngừng hoạt động trên diện rộng, dữ liệu có nguy cơ mất hoặc sai nghiêm trọng | Đánh thức đội trực, mở quy trình sự cố và cập nhật tình hình |
| Cao | Một phần đáng kể người dùng bị suy giảm, tốc độ ảnh hưởng đang tăng hoặc thời gian khôi phục có giới hạn | Thông báo đội trực và điều tra trong thời gian cam kết |
| Trung bình | Chức năng phụ suy giảm, phạm vi nhỏ hoặc có phương án thay thế | Tạo công việc có chủ sở hữu và thời hạn xử lý |
| Thấp / thông tin | Tín hiệu bất thường chưa có ảnh hưởng rõ, hoặc xu hướng cần theo dõi | Ghi nhận trên dashboard hoặc gửi thông báo không đánh thức |

Đây là khung tham khảo, không phải định nghĩa severity bắt buộc. Mỗi tổ chức cần thống nhất tiêu chí, thời gian phản hồi, cách chuyển cấp và người có quyền tuyên bố mức độ sự cố. Một cảnh báo không nên có mức độ cao chỉ vì metric có giá trị lớn; nó cần phản ánh hậu quả và thời gian còn lại để hành động.

## 5. Ví dụ: xác định phạm vi bảo vệ cho dịch vụ checkout

Giả sử một nền tảng thương mại điện tử có dịch vụ checkout. Bảng dưới đây cho thấy cách nối mục tiêu người dùng với đo lường và cách phản ứng.

| Thành phần | Mô tả ví dụ |
|---|---|
| Dịch vụ | Checkout, chịu trách nhiệm tiếp nhận và hoàn tất yêu cầu đặt hàng hợp lệ |
| Người dùng | Khách hàng trên web và ứng dụng di động |
| Hành trình chính | Xác thực giỏ hàng → giữ hàng → thanh toán → ghi nhận đơn hàng → trả xác nhận |
| Kết quả cốt lõi | Đơn hàng hợp lệ được ghi nhận đúng một lần với trạng thái nhất quán |
| Kết quả bổ trợ | Email hoặc thông báo xác nhận được gửi trong thời gian mục tiêu |
| SLI khả dụng | Tỷ lệ lượt checkout hợp lệ kết thúc bằng trạng thái đơn hàng thành công |
| SLI độ trễ | Tỷ lệ lượt checkout hoàn tất trong giới hạn thời gian đã thống nhất |
| Phụ thuộc quan trọng | Dịch vụ giữ hàng, nhà cung cấp thanh toán, kho dữ liệu đơn hàng và message broker |
| Chủ sở hữu | Đội Commerce; tên đội trực và kênh liên hệ được khai báo trong service catalog |
| Hành động ban đầu | Kiểm tra tỷ lệ thành công theo bước, độ trễ phụ thuộc và trạng thái giao dịch; làm theo runbook checkout |

Từ hồ sơ này có thể suy ra các tình huống cần quan sát khác nhau:

- Nếu checkout thất bại ở bước giữ hàng, người dùng không thể hoàn tất hành trình dù API và database vẫn đang hoạt động.
- Nếu nhà cung cấp thanh toán phản hồi chậm, độ trễ toàn hành trình có thể tăng trước khi tỷ lệ thất bại tăng. Cần theo dõi cả kết quả và độ trễ.
- Nếu đơn hàng đã được ghi nhận nhưng worker gửi email bị lỗi, kết quả cốt lõi vẫn có thể thành công. Cần cảnh báo riêng cho độ trễ hoặc tồn đọng thông báo, với chủ sở hữu và mức khẩn cấp phù hợp.
- Nếu sự kiện được phát hai lần và tạo đơn hàng trùng, đây là vấn đề tính đúng đắn dù tỷ lệ request thành công vẫn cao.

Ví dụ cho thấy một dashboard chỉ có CPU, memory và HTTP status chưa đủ để xác nhận dịch vụ đang khỏe. Cần có tín hiệu trực tiếp về hành trình và kết quả nghiệp vụ.

## 6. Thu thập và xác minh ngữ cảnh

Đừng xây hồ sơ dịch vụ chỉ từ sơ đồ kiến trúc hoặc trí nhớ của một kỹ sư. Hãy kết hợp nhiều nguồn:

- Trao đổi với chủ sở hữu sản phẩm để xác định hành trình và hậu quả mà khách hàng quan tâm.
- Trao đổi với đội hỗ trợ để biết lỗi người dùng thường báo, cách họ nhận biết và phương án thay thế hiện có.
- Trao đổi với đội phát triển và vận hành để xác định thành phần, phụ thuộc, giới hạn và cách khôi phục.
- Kiểm tra trace, log, metric và sự kiện nghiệp vụ để xác minh đường đi thực tế của một giao dịch.
- Dùng kiểm thử tổng hợp hoặc giao dịch thử có kiểm soát để kiểm tra hành trình từ điểm vào tới kết quả.
- So sánh định nghĩa thành công với dữ liệu thực tế, bao gồm trường hợp timeout, retry, hủy giao dịch và xử lý bất đồng bộ.

Khi có bất đồng, ghi lại giả định và người cần xác nhận. Ví dụ, nhóm phát triển có thể coi một yêu cầu được chấp nhận là thành công, trong khi nhóm sản phẩm chỉ coi giao dịch thành công khi người dùng nhận được mã đơn. Định nghĩa này phải được thống nhất trước khi dùng làm SLI.

## 7. Những sai lầm thường gặp

- **Bắt đầu từ hạ tầng:** tạo cảnh báo cho từng CPU, pod và ổ đĩa nhưng không biết hành trình nào bị ảnh hưởng. Hãy bắt đầu từ kết quả rồi mới chọn tín hiệu kỹ thuật hỗ trợ.
- **Gộp mọi thứ vào một dịch vụ:** một cảnh báo không rõ chủ sở hữu hoặc một dịch vụ có quá nhiều mục tiêu độc lập sẽ khó định tuyến và khó đặt SLO. Tách theo trách nhiệm và khả năng phản ứng.
- **Bỏ qua công việc bất đồng bộ:** API trả thành công nhưng hàng đợi bị tồn đọng hoặc tác vụ nền không hoàn tất. Hãy xác định rõ kết quả nào đã hoàn thành và kết quả nào còn chờ.
- **Đo số lượng thay vì tỷ lệ hoặc chất lượng:** lưu lượng thay đổi có thể làm số lỗi tăng dù chất lượng ổn định, hoặc che giấu tỷ lệ lỗi cao ở một luồng nhỏ. Chọn mẫu số phản ánh đúng hành trình.
- **Không xác định chủ sở hữu:** cảnh báo tới một kênh chung nhưng không ai chịu trách nhiệm xử lý. Gắn dịch vụ với đội trực, quy trình chuyển cấp và runbook.
- **Đặt SLO không có căn cứ:** sao chép mục tiêu của dịch vụ khác hoặc chọn số đẹp mà không hiểu kỳ vọng người dùng. Xác minh bằng dữ liệu và thỏa thuận với bên liên quan.
- **Cảnh báo không có hành động:** người nhận biết metric bất thường nhưng không biết kiểm tra gì. Mỗi cảnh báo cần có ngữ cảnh, liên kết và bước xử lý ban đầu.

## 8. Bài tập thực hành

Chọn một dịch vụ mà đội của bạn đang vận hành. Có thể chọn API đăng nhập, xử lý thanh toán, đồng bộ dữ liệu hoặc gửi thông báo. Hoàn thành các bước sau:

1. Viết một câu mô tả trách nhiệm của dịch vụ và xác định người dùng chính.
2. Liệt kê các điểm vào, thành phần chính, phụ thuộc và đội sở hữu.
3. Mô tả một hành trình quan trọng với điểm bắt đầu, điều kiện thành công, các bước bắt buộc và bước bất đồng bộ.
4. Chọn tối đa ba kết quả cần bảo vệ. Với mỗi kết quả, nêu cách đo, nguồn dữ liệu và SLO cần được thống nhất.
5. Mô tả hai tình huống: một tình huống cần đánh thức người trực và một tình huống chỉ cần tạo công việc theo dõi.
6. Viết nội dung cảnh báo mẫu có dịch vụ, triệu chứng, ảnh hưởng, đội nhận và hành động đầu tiên.

Đánh giá bài làm bằng các câu hỏi: một người mới trực có xác định được dịch vụ và chủ sở hữu không? Có biết người dùng không thể hoàn thành việc gì không? Có thể kiểm chứng điều kiện thành công từ dữ liệu không? Có phân biệt được lỗi của hành trình chính với lỗi của công việc phụ không? Nếu chưa, hãy bổ sung ngữ cảnh trước khi thiết kế rule cảnh báo.

## Mẫu ghi nhận ngữ cảnh dịch vụ

Mẫu sau là cấu trúc tham khảo để nhóm thống nhất thông tin. Đây không phải schema cấu hình bắt buộc của một công cụ giám sát cụ thể.

```yaml
service:
  name: checkout
  purpose: Hoàn tất yêu cầu đặt hàng hợp lệ của khách hàng
  owner_team: commerce
  primary_users:
    - khách hàng web
    - khách hàng ứng dụng di động
  entry_points:
    - checkout API
  dependencies:
    - inventory reservation
    - payment provider
    - order database
    - message broker
  critical_journeys:
    - name: place_order
      start: yêu cầu checkout hợp lệ được tiếp nhận
      success: đơn hàng được ghi nhận đúng một lần và có trạng thái nhất quán
      synchronous_steps:
        - kiểm tra giỏ hàng
        - giữ hàng
        - xác nhận thanh toán
        - ghi nhận đơn hàng
      asynchronous_steps:
        - gửi email xác nhận
  protected_outcomes:
    - name: checkout_success
      sli: tỷ lệ checkout hợp lệ được ghi nhận thành công
      slo: mục tiêu do chủ sở hữu sản phẩm và đội vận hành thống nhất
    - name: checkout_latency
      sli: tỷ lệ checkout hoàn tất trong giới hạn thời gian
      slo: mục tiêu do chủ sở hữu sản phẩm và đội vận hành thống nhất
  operations:
    on_call_team: commerce-on-call
    runbook: runbook checkout đã được công bố trong hệ thống nội bộ
    dashboard: dashboard sức khỏe hành trình checkout
```

Hồ sơ hoàn chỉnh là đầu vào cho thiết kế cảnh báo. Khi ranh giới, hành trình, kết quả, SLO và chủ sở hữu đã rõ, đội vận hành mới có thể chọn tín hiệu, đặt ngưỡng, nhóm các cảnh báo liên quan, ngăn thông báo thứ cấp gây nhiễu và định tuyến sự cố tới đúng người.
