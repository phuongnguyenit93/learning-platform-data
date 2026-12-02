# Datadog là gì và giải quyết bài toán quan sát hệ thống nào

Một hệ thống thương mại điện tử có thể vẫn trả về mã HTTP thành công trong khi khách hàng phải đợi tám giây để hoàn tất thanh toán. Máy chủ vẫn chạy, CPU trung bình không cao, nhưng trải nghiệm người dùng đã xấu đi. Nếu mỗi nhóm chỉ xem một màn hình riêng của máy chủ, ứng dụng hoặc cơ sở dữ liệu, việc xác định nơi phát sinh độ trễ sẽ tốn nhiều thời gian.

Datadog là một nền tảng quan sát hệ thống, thường được sử dụng dưới dạng dịch vụ SaaS, giúp thu thập và phân tích dữ liệu từ hạ tầng cùng ứng dụng. Trong phạm vi module này, chúng ta tập trung vào metrics, logs, APM traces, dashboard và cảnh báo; đồng thời học cách kết nối các tín hiệu, điều tra lỗi và độ trễ, quản lý tag và kiểm soát chi phí thu thập.

Giá trị thực tế của nền tảng nằm ở khả năng hỗ trợ một chuỗi câu hỏi: **Hệ thống đang có vấn đề gì? Ai đang bị ảnh hưởng? Vấn đề bắt đầu khi nào? Cần kiểm tra thành phần nào tiếp theo?** Dữ liệu quan sát hỗ trợ việc trả lời các câu hỏi đó; người vận hành vẫn cần kiểm chứng giả thuyết trước khi kết luận nguyên nhân.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích Datadog giải quyết sự phân tán dữ liệu vận hành như thế nào.
- Phân biệt mục đích sử dụng của metrics, logs và traces.
- Mô tả đường đi cơ bản từ nguồn phát dữ liệu đến dashboard và cảnh báo.
- Chọn tín hiệu để bắt đầu điều tra một sự cố chậm hoặc lỗi.
- Nhận diện vai trò của tag, chất lượng dữ liệu, bảo mật và chi phí trong một triển khai quan sát.

Bạn chưa cần cài đặt Agent hay viết truy vấn Datadog để học bài này. Kiến thức cơ bản về HTTP, ứng dụng backend và máy chủ sẽ giúp bạn liên hệ ví dụ dễ hơn.

## 2. Từ monitoring đến observability

### Monitoring: theo dõi điều kiện đã biết

Monitoring, hay giám sát, thường bắt đầu bằng một điều kiện mà đội vận hành đã xác định trước:

- Dung lượng đĩa còn dưới ngưỡng cho phép.
- Tỷ lệ request lỗi vượt ngưỡng trong một khoảng thời gian.
- Một thành phần không còn gửi tín hiệu hoạt động.

Mục đích là nhận biết sự thay đổi đáng chú ý và thông báo cho người có trách nhiệm. Một cảnh báo tốt giúp người trực biết cần hành động khi nào và bắt đầu kiểm tra ở đâu.

### Observability: suy luận trạng thái bên trong từ dữ liệu phát ra

Observability, hay khả năng quan sát, nhấn mạnh việc sử dụng dữ liệu mà hệ thống phát ra để hiểu hành vi bên trong, kể cả khi câu hỏi điều tra chưa được dự đoán trước.

Ví dụ, sau khi thấy độ trễ thanh toán tăng, bạn có thể cần trả lời:

- Chỉ môi trường production chậm hay cả staging cũng chậm?
- Phiên bản ứng dụng mới có chậm hơn phiên bản trước không?
- Bước gọi dịch vụ thanh toán hay bước truy vấn cơ sở dữ liệu đang mất thời gian?
- Vấn đề xuất hiện trên mọi instance hay chỉ một nhóm instance?

Monitoring và observability bổ sung cho nhau. Cảnh báo có thể mở đầu một cuộc điều tra; các tín hiệu có ngữ cảnh giúp thu hẹp phạm vi và kiểm tra giả thuyết.

Một dashboard đẹp chưa đủ để tạo khả năng quan sát. Nếu dữ liệu thiếu tên dịch vụ, không phân biệt môi trường hoặc không có instrumentation ở đoạn mã quan trọng, việc điều tra vẫn có thể bế tắc.

## 3. Datadog giải quyết những bài toán nào?

### 3.1. Dữ liệu vận hành nằm rải rác

Trong một hệ thống có nhiều dịch vụ, dữ liệu có thể xuất hiện ở nhiều nơi: chỉ số máy ảo, thông tin container, log ứng dụng, số liệu cơ sở dữ liệu và thời gian xử lý request. Khi các nguồn này được thu thập về một nền tảng chung, người vận hành có thể chuyển từ dấu hiệu tổng quát sang dữ liệu chi tiết trong cùng phạm vi thời gian và dịch vụ.

Điều kiện là các nguồn phải có ngữ cảnh nhất quán. Hai biểu đồ đặt cạnh nhau chưa mặc nhiên nói về cùng một môi trường hoặc cùng một nhóm request.

### 3.2. Hạ tầng khỏe nhưng ứng dụng vẫn chậm

CPU và RAM cho biết trạng thái tài nguyên, nhưng không mô tả đầy đủ trải nghiệm người dùng. Một request có thể chậm do chờ kết nối cơ sở dữ liệu, chờ dịch vụ phụ thuộc, khóa tranh chấp hoặc retry.

Datadog hỗ trợ kết hợp tín hiệu hạ tầng với tín hiệu ứng dụng. Người điều tra có thể đối chiếu thời điểm độ trễ tăng với các thay đổi ở tài nguyên và đường đi request. Sự trùng thời điểm là manh mối, chưa phải bằng chứng đủ để kết luận quan hệ nhân quả.

### 3.3. Không biết lỗi bắt đầu từ đâu

Trong hệ thống phân tán, một request có thể đi qua API gateway, dịch vụ đặt hàng, dịch vụ thanh toán và cơ sở dữ liệu. Nếu chỉ có tổng thời gian xử lý ở đầu vào, bạn khó biết đoạn nào chiếm nhiều thời gian.

APM và distributed tracing giúp biểu diễn các thao tác được instrument trong vòng đời request. Logs bổ sung thông tin về trạng thái nghiệp vụ hoặc lỗi tại một thời điểm cụ thể. Kết hợp hai nguồn có thể giúp giải thích vì sao một thao tác kéo dài, miễn là dữ liệu cần thiết đã được ghi nhận.

### 3.4. Cảnh báo nhiều nhưng khó hành động

Nếu mọi biến động nhỏ đều gửi thông báo, người trực dễ mất tập trung. Một nền tảng cảnh báo có ích khi đội vận hành chọn được tín hiệu phản ánh tác động thực, xác định cửa sổ đánh giá phù hợp và gắn cảnh báo với trách nhiệm xử lý.

Datadog cung cấp khả năng xây dựng các monitor dựa trên dữ liệu quan sát. Chính đội vận hành phải thiết kế điều kiện, phạm vi, cách xử lý thiếu dữ liệu và nội dung thông báo phù hợp với dịch vụ của mình.

### 3.5. Thu thập quá nhiều dữ liệu nhưng thiếu câu trả lời

Tăng lượng log hoặc gắn mọi thuộc tính vào metric có thể làm chi phí tăng mà không giúp điều tra tốt hơn. Một triển khai hiệu quả cần ưu tiên câu hỏi vận hành quan trọng, chọn dữ liệu phù hợp và kiểm tra khả năng sử dụng dữ liệu đó trong thực tế.

## 4. Ba nhóm tín hiệu cốt lõi

Metrics, logs và traces là ba nhóm tín hiệu quan trọng trong phạm vi bài học. Chúng biểu diễn các khía cạnh khác nhau của cùng một hệ thống.

| Tín hiệu | Biểu diễn điều gì? | Câu hỏi phù hợp | Giới hạn cần nhớ |
| --- | --- | --- | --- |
| Metrics | Giá trị hoặc phân bố số liệu theo thời gian, có thể phân nhóm bằng tag | Bao nhiêu request? Tỷ lệ lỗi thay đổi ra sao? Độ trễ tăng từ khi nào? | Dữ liệu tổng hợp thường không giữ toàn bộ chi tiết từng request |
| Logs | Bản ghi sự kiện với thời gian, thông điệp và các thuộc tính liên quan | Ứng dụng ghi nhận lỗi gì? Trạng thái nào xuất hiện quanh thời điểm sự cố? | Khó nối các sự kiện nếu thiếu cấu trúc hoặc thiếu ngữ cảnh |
| Traces | Các thao tác được instrument trong quá trình xử lý một request hoặc công việc | Request đi qua đâu? Thao tác nào mất thời gian? | Chỉ phản ánh phần được instrument và dữ liệu thực sự được thu thập, giữ lại |

### 4.1. Metrics: nhìn hình dạng của vấn đề

Ví dụ metric có thể là số request, số request lỗi, mức sử dụng CPU hoặc phân bố thời gian xử lý.

Giả sử trong năm phút có 10.000 request và 200 request bị lỗi theo định nghĩa của đội vận hành:

```text
Tỷ lệ lỗi = số request lỗi / tổng số request
          = 200 / 10.000
          = 2%
```

Cần xác định rõ thế nào là lỗi. Chỉ đếm HTTP 5xx có thể chưa phản ánh đầy đủ lỗi nghiệp vụ; ngược lại, một HTTP 4xx có thể là phản hồi hợp lệ trước đầu vào không đúng. Định nghĩa phải phù hợp với câu hỏi đang theo dõi.

Với độ trễ, số trung bình có thể che khuất một nhóm người dùng gặp trải nghiệm xấu. P95 là một phân vị: khoảng 95% giá trị quan sát nằm ở mức bằng hoặc thấp hơn giá trị đó, theo tập dữ liệu và cách tính đang sử dụng. Nếu P95 thời gian xử lý là 1,2 giây, điều đó không có nghĩa mọi request đều mất 1,2 giây.

Khi so sánh độ trễ, phải thống nhất đơn vị, cửa sổ thời gian và tập request. Không lấy trung bình các P95 của nhiều instance rồi coi đó là P95 của toàn dịch vụ.

### 4.2. Logs: đọc sự kiện với ngữ cảnh

Một log chỉ ghi `payment failed` sẽ khó sử dụng hơn một log có cấu trúc cho biết môi trường, dịch vụ, phiên bản và loại lỗi.

Ví dụ dưới đây là **dữ liệu minh họa**, không phải cấu hình bắt buộc hay bằng chứng rằng tính năng liên kết đã được bật:

```json
{
  "timestamp": "2026-01-15T09:12:30Z",
  "level": "error",
  "env": "production",
  "service": "checkout-api",
  "version": "1.8.0",
  "message": "Payment dependency timed out",
  "dependency": "payment-api",
  "timeout_ms": 2000,
  "trace_id": "1234567890123456789"
}
```

Từ bản ghi này, người điều tra có thể đặt giả thuyết rằng một lần gọi dịch vụ thanh toán đã hết thời gian chờ. Bản ghi chưa chứng minh dịch vụ thanh toán là nguyên nhân cuối cùng: vấn đề cũng có thể liên quan đến mạng, cấu hình timeout hoặc tài nguyên của bên gọi.

Việc chuyển từ log sang trace phụ thuộc vào cấu hình thu thập, định dạng ID tương thích và việc trace tương ứng còn sẵn để truy vấn. Thêm một trường tên `trace_id` tùy ý chưa đảm bảo nền tảng tự liên kết được.

### 4.3. Traces: nhìn đường đi của công việc

Một trace gồm các span. Mỗi span mô tả một thao tác với thời điểm bắt đầu, thời lượng và ngữ cảnh liên quan. Quan hệ giữa các span giúp biểu diễn các bước của request.

```text
Request: POST /checkout
└─ checkout-api: xử lý thanh toán
   ├─ database: đọc giỏ hàng
   ├─ payment-api: gửi yêu cầu thanh toán
   └─ database: lưu kết quả
```

Một span dài ở thao tác gọi `payment-api` là điểm bắt đầu điều tra hợp lý. Bạn cần xem thêm span con, lỗi, log, retry và tín hiệu của dịch vụ phụ thuộc để hiểu phần thời gian đó được sử dụng vào đâu.

Trong thực tế, các thao tác có thể chạy song song hoặc lồng nhau. Không cộng đơn giản mọi thời lượng span để suy ra tổng thời gian request.

Traces cũng không mặc nhiên bao phủ toàn bộ request. Instrumentation, propagation ngữ cảnh, sampling và chính sách giữ dữ liệu ảnh hưởng đến những gì có thể tìm thấy. Không tìm được một trace không đồng nghĩa request đó chưa từng xảy ra.

## 5. Dữ liệu đi qua Datadog như thế nào?

Có thể hình dung luồng cơ bản như sau:

```mermaid
flowchart LR
    A[Hạ tầng và nền tảng đám mây] --> C[Thu thập và chuyển tiếp]
    B[Ứng dụng đã instrument] --> C
    C --> D[Datadog: tiếp nhận và xử lý dữ liệu]
    D --> E[Truy vấn và dashboard]
    D --> F[Monitor và thông báo]
    E --> G[Điều tra và quyết định vận hành]
    F --> G
```

### Nguồn phát dữ liệu

Nguồn có thể là máy chủ, container, nền tảng đám mây, cơ sở dữ liệu hoặc mã ứng dụng. Mỗi nguồn có cách tích hợp riêng. Một số tín hiệu cần Agent; một số đi qua integration, thư viện instrumentation hoặc cơ chế chuyển tiếp khác.

### Thu thập và chuyển tiếp

Datadog Agent là một thành phần thường gặp để thu thập dữ liệu từ môi trường chạy. Tuy vậy, không nên hiểu rằng chỉ cần cài Agent là mọi tín hiệu ứng dụng sẽ tự xuất hiện đầy đủ.

Ví dụ, muốn quan sát đường đi chi tiết của request, ứng dụng thường cần instrumentation phù hợp và truyền ngữ cảnh trace qua các thành phần. Muốn khai thác log tốt, ứng dụng cần phát log có ích và pipeline cần nhận đúng các trường cần dùng.

### Tiếp nhận, xử lý và lưu giữ

Dữ liệu cần được diễn giải đúng kiểu, thời gian và thuộc tính. Một timestamp sai hoặc một trường được parse không đúng có thể làm việc tìm kiếm và đối chiếu thời gian trở nên khó khăn.

Chính sách lọc, sampling và lưu giữ tác động đến cả khả năng điều tra lẫn chi phí. Cần biết dữ liệu nào được gửi, dữ liệu nào thực sự có thể tìm lại và dữ liệu đó sẵn trong bao lâu.

### Truy vấn, hiển thị và cảnh báo

Dashboard giúp xem trạng thái và xu hướng của nhiều tín hiệu. Monitor đánh giá một điều kiện để phát hiện trạng thái cần chú ý. Cùng một metric có thể được dùng trên dashboard và trong monitor, nhưng biểu đồ có dữ liệu không có nghĩa cảnh báo đã được thiết kế đúng.

## 6. Tag là nền tảng của việc kết nối tín hiệu

Tag là thuộc tính mô tả dữ liệu theo các chiều như môi trường, dịch vụ, phiên bản, vùng chạy hoặc nhóm sở hữu. Trong Datadog, bộ tag `env`, `service`, `version` thường được sử dụng để thống nhất ngữ cảnh dịch vụ.

Ví dụ:

```text
env:production
service:checkout-api
version:1.8.0
team:commerce
region:ap-southeast-1
```

Nếu metric ghi `service:checkout-api` nhưng log lại dùng `service:checkout`, cùng một dịch vụ có thể bị chia thành những tập dữ liệu khó đối chiếu. Tương tự, trộn production với staging có thể làm chỉ số tổng hợp không phản ánh đúng trải nghiệm thật.

Một quy ước tag nên trả lời được:

- Tên dịch vụ chuẩn là gì?
- Môi trường có những giá trị hợp lệ nào?
- Phiên bản có thể liên hệ với lần triển khai nào?
- Nhóm nào chịu trách nhiệm xử lý?
- Những thuộc tính nào được phép dùng để phân nhóm metric?

### Cardinality và lý do không gắn mọi thứ thành tag metric

Cardinality thể hiện số lượng giá trị hoặc tổ hợp giá trị khác nhau của các chiều dữ liệu. Với metric, nhiều tổ hợp tag có thể tạo ra nhiều chuỗi dữ liệu riêng biệt.

Giả sử một metric được tách theo 3 môi trường, 20 dịch vụ và 4 vùng chạy. Nếu mọi tổ hợp đều tồn tại, riêng ba chiều đó đã có thể tạo 240 tổ hợp. Thêm một chiều `user_id` có rất nhiều giá trị có thể làm không gian tổ hợp tăng mạnh.

Đây là ví dụ tư duy về số tổ hợp, không phải công thức tính hóa đơn Datadog. Cách tính chi phí thực tế phụ thuộc sản phẩm, loại dữ liệu, cấu hình và điều khoản sử dụng.

Các giá trị thay đổi theo từng request như request ID thường thích hợp để tìm sự kiện chi tiết trong logs hoặc traces hơn là làm chiều phân nhóm cho mọi metric. Dù đặt ở đâu, vẫn phải đánh giá độ nhạy cảm, quyền truy cập và chi phí.

## 7. Ví dụ điều tra: thanh toán chậm sau triển khai

Giả sử hệ thống có ba thành phần:

```text
Người dùng → checkout-api → payment-api → cổng thanh toán
                    └────→ cơ sở dữ liệu
```

Các số liệu dưới đây chỉ phục vụ minh họa. Chúng không phải ngưỡng khuyến nghị chung.

| Chỉ số | Trước triển khai | Sau triển khai |
| --- | --- | --- |
| Lưu lượng checkout | Khoảng 120 request/giây | Khoảng 125 request/giây |
| P95 độ trễ checkout | 350 ms | 2.400 ms |
| Tỷ lệ lỗi checkout | 0,2% | 0,3% |
| CPU trung bình nhóm máy chủ | 40% | 43% |

### Bước 1: xác định tác động và phạm vi

Tỷ lệ lỗi chỉ tăng nhẹ nhưng độ trễ tăng mạnh. Người dùng có thể đang phải đợi lâu dù phần lớn request vẫn thành công. Vì vậy, chỉ nhìn số lỗi sẽ bỏ sót một phần tác động.

Trước hết, xác nhận dữ liệu thuộc production, đúng dịch vụ, đúng route và đúng cửa sổ thời gian. So sánh với mức nền trong điều kiện lưu lượng tương đương nếu có thể.

### Bước 2: tìm thay đổi liên quan

Kiểm tra thời điểm độ trễ bắt đầu tăng so với mốc triển khai. Nếu có dữ liệu theo `version`, so sánh phiên bản mới với phiên bản cũ.

Việc độ trễ tăng sau triển khai khiến thay đổi phần mềm trở thành một giả thuyết đáng kiểm tra. Nó chưa đủ để khẳng định triển khai là nguyên nhân, vì dịch vụ phụ thuộc hoặc lưu lượng cũng có thể thay đổi cùng thời điểm.

### Bước 3: dùng traces để thu hẹp vị trí

Chọn một số trace chậm có cùng ngữ cảnh với metric đang xem. Giả sử chúng cho thấy thao tác gọi `payment-api` mất nhiều thời gian hơn trước.

Tiếp tục xem thao tác phía `payment-api` nếu dữ liệu đã được thu thập và ngữ cảnh được truyền qua. Đồng thời kiểm tra các thao tác chạy song song, retry và khoảng thời gian không được instrument.

Một trace chậm là một mẫu điều tra. Cần kiểm tra thêm các mẫu và số liệu tổng hợp trước khi suy rộng cho toàn bộ dịch vụ.

### Bước 4: dùng logs và tín hiệu phụ thuộc để kiểm chứng

Tìm logs trong cùng khoảng thời gian, cùng dịch vụ và cùng trace khi có thể. Nếu nhiều log ghi nhận timeout, đối chiếu với độ trễ dịch vụ phụ thuộc, tình trạng pool kết nối và dữ liệu mạng sẵn có.

CPU trung bình gần như không đổi không loại trừ việc thiếu tài nguyên ở một instance hoặc một thành phần khác. Giá trị trung bình toàn nhóm có thể che khuất điểm nóng.

### Bước 5: chọn hành động và xác nhận kết quả

Đội vận hành có thể cân nhắc rollback, điều chỉnh cấu hình hoặc giảm tải tùy bằng chứng và quy trình thay đổi. Sau hành động, tiếp tục theo dõi độ trễ, tỷ lệ lỗi và lưu lượng trong khoảng thời gian đủ để đánh giá tác động.

Nếu P95 trở lại mức bình thường, đó là bằng chứng về hiệu quả giảm tác động. Việc xác định nguyên nhân gốc vẫn có thể cần thêm phân tích. Ghi lại giả thuyết, bằng chứng, hành động và kết quả để tránh nhầm một biện pháp khôi phục với lời giải thích đầy đủ.

## 8. Dashboard và cảnh báo phục vụ hai nhu cầu khác nhau

Dashboard thường giúp trả lời “trạng thái hiện tại và xu hướng là gì?”. Với một API, bộ góc nhìn ban đầu có thể gồm:

- Lưu lượng request.
- Tỷ lệ hoặc số lượng lỗi theo định nghĩa đã thống nhất.
- Phân bố độ trễ, chẳng hạn P50 và P95 khi dữ liệu hỗ trợ.
- Tài nguyên và tín hiệu của các phụ thuộc quan trọng.
- Mốc triển khai hoặc thay đổi cấu hình có liên quan.

Monitor giúp quyết định khi nào một điều kiện cần được chú ý. Ví dụ, đội vận hành có thể muốn biết khi độ trễ cao kéo dài trong lúc dịch vụ có lưu lượng đủ lớn. Mức ngưỡng và thời gian đánh giá phải dựa trên yêu cầu dịch vụ, mức nền và tác động đến người dùng.

Một cảnh báo có thể hành động nên có tên dịch vụ, môi trường, mô tả ảnh hưởng, người hoặc nhóm phụ trách và hướng kiểm tra ban đầu. Đường dẫn tới dashboard hoặc tài liệu xử lý giúp rút ngắn thời gian tìm dữ liệu.

Thiếu dữ liệu cần được xem xét riêng. Nó có thể xuất phát từ dịch vụ ngừng chạy, đường thu thập bị lỗi hoặc giai đoạn không có lưu lượng. Không nên tự động diễn giải mọi trường hợp thiếu dữ liệu thành trạng thái khỏe hoặc trạng thái lỗi mà chưa xét bối cảnh.

## 9. Chi phí và an toàn dữ liệu là một phần của thiết kế

### Thu thập để phục vụ câu hỏi cụ thể

Trước khi mở rộng dữ liệu, hãy xác định câu hỏi cần trả lời. Ví dụ:

| Câu hỏi | Dữ liệu tối thiểu cần xem xét |
| --- | --- |
| Người dùng có đang chờ lâu hơn không? | Phân bố độ trễ theo dịch vụ, môi trường và thao tác |
| Lỗi tăng ở phiên bản nào? | Số liệu lỗi có ngữ cảnh phiên bản và định nghĩa lỗi rõ ràng |
| Một request chậm ở bước nào? | Trace có instrumentation cho các bước liên quan |
| Ứng dụng đã ghi nhận loại lỗi gì? | Log có cấu trúc, timestamp đúng và thuộc tính lỗi hữu ích |

“Mức tối thiểu” ở đây là điểm bắt đầu thiết kế, không đảm bảo đủ cho mọi sự cố. Cần thử một tình huống điều tra thực tế để biết còn thiếu dữ liệu gì.

### Kiểm soát khối lượng và thời gian lưu

Các lựa chọn như mức độ log, sampling, retention, số chiều metric và số nguồn thu thập đều ảnh hưởng đến lượng dữ liệu có thể khai thác và chi phí. Giảm dữ liệu có thể tiết kiệm tài nguyên nhưng cũng có thể làm mất bằng chứng hiếm gặp.

Đội vận hành cần biết tác động của từng chính sách trước khi áp dụng. Không coi sampling hoặc lọc dữ liệu là biện pháp luôn giữ nguyên khả năng điều tra.

### Tránh gửi dữ liệu nhạy cảm không cần thiết

Không đưa mật khẩu, API key, token truy cập, số thẻ hoặc dữ liệu cá nhân không cần thiết vào log và các thuộc tính telemetry. Ưu tiên hạn chế dữ liệu tại nguồn, sau đó áp dụng cơ chế xử lý và quyền truy cập phù hợp.

Nếu cần định danh một giao dịch để điều tra, sử dụng mã tham chiếu được thiết kế cho mục đích đó. Việc dữ liệu xuất hiện trong công cụ quan sát không làm mất đi yêu cầu bảo vệ dữ liệu của tổ chức.

## 10. Datadog hỗ trợ điều gì và còn phụ thuộc điều gì?

| Nhu cầu | Datadog hỗ trợ | Điều kiện đội triển khai cần chuẩn bị |
| --- | --- | --- |
| Nhìn trạng thái hệ thống tập trung | Thu thập, truy vấn và hiển thị nhiều nguồn dữ liệu | Kết nối nguồn đúng và kiểm tra dữ liệu đến đầy đủ |
| Điều tra lỗi, độ trễ | Khai thác metrics, logs và APM traces | Instrumentation phù hợp, ngữ cảnh nhất quán và dữ liệu còn sẵn |
| Phát hiện bất thường cần xử lý | Monitor và luồng thông báo | Điều kiện hợp lý, người chịu trách nhiệm và quy trình phản ứng |
| So sánh các phiên bản | Lọc và phân nhóm theo thuộc tính có sẵn | Tag phiên bản chính xác và cách so sánh cùng phạm vi |
| Quản lý hiệu quả thu thập | Cấu hình và theo dõi dữ liệu theo khả năng sản phẩm sử dụng | Hiểu mô hình chi phí, kiểm tra mức sử dụng và đánh đổi dữ liệu |

Nền tảng quan sát không tự đảm bảo ứng dụng được instrument đầy đủ, dữ liệu được diễn giải đúng hay nguyên nhân gốc được xác định chính xác. Những yếu tố đó đến từ thiết kế telemetry, quy ước chung và năng lực điều tra của đội vận hành.

## 11. Bài tập tư duy: thiết kế một góc nhìn cho dịch vụ

Chọn một dịch vụ mà bạn hiểu, chẳng hạn API đăng nhập, xử lý đơn hàng hoặc gửi email. Chưa cần kết nối dịch vụ đó với Datadog. Viết một ghi chú ngắn theo mẫu:

```text
Dịch vụ:
Môi trường cần theo dõi:
Nhóm phụ trách:

Một trải nghiệm người dùng cần bảo vệ:
Một dấu hiệu cho thấy trải nghiệm đó xấu đi:

Metric để nhận biết phạm vi và xu hướng:
Log để giải thích một sự kiện cụ thể:
Các thao tác quan trọng cần có span:

Các tag cần thống nhất:
Dữ liệu nhạy cảm phải loại bỏ:
Một lựa chọn thu thập có thể làm tăng chi phí:

Khi thấy cảnh báo, ba bước kiểm tra đầu tiên:
```

Ví dụ với dịch vụ gửi email, “request API trả về thành công” có thể chưa đủ để xác nhận email đã được gửi. Bạn cần phân biệt việc tiếp nhận yêu cầu, xử lý hàng đợi và kết quả gửi thực tế. Cách xác định thành công quyết định loại telemetry cần có.

Hoàn thành bài tập khi ghi chú của bạn cho phép một người khác hiểu tác động cần theo dõi, biết tín hiệu bắt đầu điều tra và chỉ ra ít nhất một giới hạn dữ liệu còn tồn tại.

## 12. Các lỗi tư duy thường gặp

- **Chỉ theo dõi CPU và RAM:** dễ bỏ qua request chậm do chờ dịch vụ phụ thuộc hoặc tài nguyên dùng chung.
- **Cho rằng có nhiều log là quan sát tốt:** log thiếu cấu trúc, thiếu thời gian chính xác hoặc thiếu ngữ cảnh vẫn khó khai thác.
- **Xem một trace là đại diện cho mọi request:** một mẫu cần được đối chiếu với các mẫu khác và dữ liệu tổng hợp.
- **Đồng nhất trùng thời điểm với nguyên nhân:** thay đổi cùng lúc là manh mối cần kiểm chứng.
- **Đặt cùng một ngưỡng cho mọi dịch vụ:** yêu cầu về độ trễ, lưu lượng và tác động kinh doanh có thể khác nhau.
- **Gắn định danh từng người dùng vào mọi metric:** có thể làm số tổ hợp tag tăng mạnh và tạo thêm rủi ro dữ liệu.
- **Coi thiếu dữ liệu là không có lỗi:** đường thu thập cũng có thể gặp sự cố.

## 13. Tự kiểm tra

1. Vì sao hệ thống có tỷ lệ HTTP 5xx thấp vẫn có thể cần xử lý sự cố?
2. Khi P95 độ trễ tăng, metrics, logs và traces hỗ trợ ba phần nào của cuộc điều tra?
3. Vì sao tag `env` và `service` cần nhất quán giữa các tín hiệu?
4. Một span gọi cơ sở dữ liệu kéo dài có đủ để kết luận cơ sở dữ liệu là nguyên nhân gốc không?
5. Nếu không tìm được trace của một request, bạn cần kiểm tra những giả định nào?
6. Một quy tắc thu thập mới có thể ảnh hưởng đồng thời đến chi phí và khả năng điều tra như thế nào?

Một câu trả lời tốt cần liên hệ dữ liệu với phạm vi và giới hạn của nó. Chẳng hạn, câu 4 nên nêu được rằng span dài chỉ ra nơi thời gian được quan sát, còn nguyên nhân có thể liên quan đến truy vấn, chờ kết nối, mạng hoặc các yếu tố khác cần kiểm chứng.
