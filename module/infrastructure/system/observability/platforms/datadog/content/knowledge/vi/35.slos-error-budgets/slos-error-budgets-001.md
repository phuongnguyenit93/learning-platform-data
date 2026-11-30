# Phân biệt SLI, SLO và mục tiêu chất lượng dịch vụ

Một nhóm vận hành có thể báo cáo rằng CPU chỉ dùng 35%, mọi container đều chạy và không có host nào mất kết nối. Cùng lúc đó, người dùng vẫn không hoàn tất được thanh toán vì ứng dụng trả lỗi ở bước xác nhận.

Để đánh giá chất lượng dịch vụ, cần nối dữ liệu quan sát với kết quả mà người dùng mong đợi. **SLI là phép đo chất lượng; SLO xác định mức chất lượng cần đạt trong một khoảng thời gian.** Mục tiêu chất lượng bắt đầu từ trải nghiệm cần bảo vệ, rồi được cụ thể hóa thành điều kiện có thể đo và kiểm chứng.

Trong Datadog, bạn có thể dùng metrics hoặc trạng thái monitor để theo dõi SLO. Logs, APM traces, RUM và kiểm tra tổng hợp giúp giải thích điều gì đã làm chất lượng thay đổi. Bài học này tập trung vào ý nghĩa của các khái niệm và cách viết một định nghĩa đủ rõ trước khi cấu hình công cụ.

Sau bài học, bạn có thể:

- Phân biệt nhu cầu chất lượng, SLI, kết quả SLI quan sát được và SLO.
- Viết điều kiện “tốt” cùng phạm vi sự kiện được tính.
- Giải thích vì sao tỷ lệ request, tỷ lệ thời gian và trạng thái monitor có thể khác nhau.
- Ánh xạ mục tiêu sang ba loại SLO của Datadog.
- Đọc kết quả SLO và error budget để thảo luận ưu tiên vận hành.

Tên dịch vụ, metric, tag và các con số trong bài là ví dụ tự xây dựng, không phải mục tiêu mặc định mà mọi hệ thống cần áp dụng.

## 1. Tách nhu cầu, phép đo và mục tiêu

### 1.1. Nhu cầu chất lượng mô tả kết quả mong muốn

Một người dùng dịch vụ Checkout có thể mong:

> Khi gửi một yêu cầu đặt hàng hợp lệ, tôi nhận được kết quả đúng, đủ nhanh và không phải thử lại nhiều lần vì lỗi hệ thống.

Câu này nêu nhu cầu có ý nghĩa với người dùng, nhưng còn thiếu nhiều chi tiết để tính toán:

- “Hợp lệ” gồm những yêu cầu nào?
- “Đúng” được xác định bằng điều kiện gì?
- “Đủ nhanh” là dưới bao nhiêu thời gian?
- Đo ở trình duyệt, gateway hay ứng dụng?
- Đánh giá trên bao nhiêu request và khoảng thời gian nào?

Một mục tiêu chất lượng ở mức định hướng như “Checkout phải đáng tin cậy” là điểm khởi đầu. Nó cần được chuyển thành đặc tả vận hành để các nhóm cùng hiểu một con số theo cùng cách.

### 1.2. SLI xác định cách đo một khía cạnh chất lượng

SLI, viết tắt của Service Level Indicator, là đại lượng định lượng một khía cạnh chất lượng dịch vụ. SLO, Service Level Objective, đặt mục tiêu cho SLI trong một khoảng thời gian. [Datadog Service Level Objectives](https://docs.datadoghq.com/service_level_objectives/).

Ví dụ SLI cho khả năng xử lý yêu cầu:

```text
SLI thành công
  = số yêu cầu hợp lệ được xử lý thành công
    / tổng số yêu cầu hợp lệ được tính
```

Đây là định nghĩa phép đo. Nếu dữ liệu của 30 ngày cho thấy 999.400 yêu cầu tốt trên 1.000.000 yêu cầu được tính, kết quả quan sát là 99,94%.

Phân biệt ba cách nói:

| Cách nói | Ý nghĩa |
| --- | --- |
| “Tỷ lệ yêu cầu hợp lệ thành công” | Tên và bản chất của SLI |
| “SLI trong 30 ngày vừa qua bằng 99,94%” | Kết quả quan sát từ dữ liệu |
| “SLI phải đạt ít nhất 99,9% trong 30 ngày gần nhất” | SLO được đặt ra |

Trong giao tiếp, từ “SLI” có thể dùng cho cả phép đo và giá trị hiện tại. Khi viết tài liệu, hãy chỉ rõ đang nói về định nghĩa hay kết quả.

### 1.3. SLO cần có cả mức đạt và cửa sổ đánh giá

Ví dụ:

> Trong 30 ngày gần nhất, ít nhất 99,9% yêu cầu Checkout hợp lệ tại production phải được xử lý thành công, đo tại gateway theo định nghĩa sự kiện tốt của dịch vụ.

SLO trên có:

- Dịch vụ và môi trường.
- Tập yêu cầu được tính.
- Điều kiện thành công được dẫn chiếu.
- Mức mục tiêu 99,9%.
- Cửa sổ 30 ngày gần nhất.
- Điểm quan sát là gateway.

Một con số “99,9%” đứng riêng chưa cho biết bạn đang đo gì. Một câu “phản hồi dưới 800 ms” cũng chưa cho biết bao nhiêu yêu cầu cần đạt và đánh giá trong bao lâu.

### 1.4. SLA là khái niệm liên quan nhưng có vai trò khác

SLA là thỏa thuận mức dịch vụ có kỳ vọng và hệ quả khi không đáp ứng. SLO có thể dùng để quản lý nội bộ dù chưa có SLA với khách hàng. [Google SRE: Service Level Objectives](https://sre.google/sre-book/service-level-objectives/).

Trong ví dụ của bài:

```text
Nhu cầu:
  người dùng có thể hoàn tất yêu cầu đặt hàng.

SLI:
  tỷ lệ yêu cầu Checkout hợp lệ được xử lý thành công.

SLO nội bộ:
  ít nhất 99,9% trong 30 ngày gần nhất.

SLA nếu tổ chức có thỏa thuận:
  phải đọc theo phạm vi, phương pháp đo và điều khoản riêng.
```

Không tự suy ra nghĩa vụ với khách hàng từ một SLO vừa tạo trên Datadog. Các bên cần thống nhất phạm vi và cách sử dụng mục tiêu đó.

## 2. Chọn khía cạnh chất lượng cần bảo vệ

### 2.1. Chất lượng dịch vụ có nhiều chiều

Các chỉ báo nên phản ánh những điều người dùng quan tâm. Đối với một API, thời gian phản hồi và khả năng phục vụ thường quan trọng; với pipeline, độ mới của dữ liệu có thể quan trọng hơn thời gian phản hồi của một endpoint. [Google SRE: Service Level Objectives](https://sre.google/sre-book/service-level-objectives/).

Những ví dụ dưới đây minh họa cách chuyển nhu cầu thành câu hỏi đo lường:

| Nhu cầu | SLI có thể đề xuất | Điều cần làm rõ |
| --- | --- | --- |
| Gọi API thành công | Tỷ lệ yêu cầu hợp lệ nhận kết quả thành công | Mã lỗi và lỗi nghiệp vụ được phân loại thế nào? |
| Không phải chờ lâu | Tỷ lệ yêu cầu có thời lượng dưới ngưỡng | Đo ở đâu, có tính request lỗi nhanh không? |
| Xem dữ liệu cập nhật | Tỷ lệ lượt đọc nhận dữ liệu còn mới | “Mới” so với mốc thời gian nào? |
| Nhận kết quả đúng | Tỷ lệ kết quả vượt qua kiểm tra tính đúng | Có nguồn đối chiếu đáng tin cậy không? |
| Tác vụ chạy đúng hạn | Tỷ lệ công việc hoàn tất trước hạn | Tổng số công việc phải chạy được xác định ở đâu? |

Một SLI thành công không bao phủ toàn bộ các chiều trên. API trả thành công nhưng mất 20 giây vẫn có thể làm người dùng bỏ cuộc.

### 2.2. Phân biệt chỉ báo kết quả với chỉ báo nguyên nhân

CPU, bộ nhớ, queue depth và số connection là dữ liệu quan trọng để vận hành. Tuy nhiên, cần diễn giải mối liên hệ giữa chúng với chất lượng.

Ví dụ tự xây dựng:

```text
CPU tăng lên 85%, nhưng Checkout vẫn nhanh và thành công:
  có thể là tín hiệu cần điều tra dung lượng.

CPU bình thường, nhưng Checkout lỗi 3%:
  chất lượng người dùng đã bị ảnh hưởng.

Queue tăng, nhưng tác vụ vẫn hoàn tất trước hạn:
  có thể là cảnh báo sớm.

Queue nhỏ, nhưng nhiều tác vụ bị bỏ sót:
  số lượng trong queue không phản ánh đầy đủ chất lượng xử lý.
```

Bạn có thể xây mục tiêu riêng cho một dịch vụ hạ tầng nội bộ nếu đó là dịch vụ mà nhóm khác trực tiếp sử dụng. Điểm quan trọng là xác định người dùng và kết quả cần cung cấp, thay vì mặc định mọi metric đều là SLI hướng người dùng.

### 2.3. Bắt đầu bằng một hành trình có ý nghĩa

Với một ứng dụng mua hàng:

```mermaid
flowchart LR
    A[Người dùng gửi đặt hàng] --> B[Gateway nhận yêu cầu]
    B --> C[Checkout xử lý]
    C --> D[Payment xác nhận]
    D --> E[Lưu đơn hàng]
    E --> F[Người dùng thấy kết quả]
```

Một phép đo tại Checkout có thể bỏ qua lỗi trước gateway hoặc lỗi hiển thị ở trình duyệt. Một bài kiểm tra tổng hợp có thể chạy đúng hành trình nhưng chỉ đại diện một vài vị trí và dữ liệu kiểm thử.

Vì thế, trên sơ đồ hãy đánh dấu điểm bắt đầu và kết thúc phép đo. Điều này giúp diễn giải:

> SLO đang phản ánh chất lượng của đoạn nào trong hành trình?

Bạn có thể có một mục tiêu cho API Checkout và một mục tiêu cho toàn bộ hành trình. Hai mục tiêu cần tên và phạm vi riêng để người đọc không hiểu kết quả API là chất lượng toàn ứng dụng.

## 3. Viết đặc tả SLI trước khi viết truy vấn

### 3.1. Phân biệt điều muốn đo và cách thu được dữ liệu

Có thể tách SLI thành đặc tả kết quả và cách triển khai phép đo. Cùng một kết quả mong muốn có thể được quan sát bằng server logs, bộ thăm dò hoặc dữ liệu phía client; mỗi cách có phạm vi bao phủ khác nhau. [Google SRE Workbook: Implementing SLOs](https://sre.google/workbook/implementing-slos/).

Với Checkout:

```text
Đặc tả:
  yêu cầu đặt hàng hợp lệ được xử lý thành công.

Triển khai ban đầu:
  đếm kết quả cuối tại gateway cho route POST /checkout.

Giới hạn đã biết:
  chưa phản ánh yêu cầu không đến được gateway;
  chưa chứng minh giao diện hiển thị kết quả đúng.
```

Ghi giới hạn giúp nhóm dùng dữ liệu đúng mức. Nó cũng cho biết cần bổ sung RUM, Synthetic test hay dữ liệu nghiệp vụ khi yêu cầu quan sát rộng hơn.

### 3.2. Xác định tập sự kiện được tính

Gọi tập sự kiện hợp lệ là `E`. Mỗi sự kiện cần được xếp vào tốt hoặc xấu theo quy tắc rõ ràng:

```text
E = G hợp B
G giao B = rỗng

G: các sự kiện tốt.
B: các sự kiện xấu.
E: toàn bộ sự kiện được tính trong phạm vi.
```

Với SLI dạng tỷ lệ:

```text
SLI = G / (G + B)
SLI% = 100 × G / (G + B)
```

Điều kiện quan trọng là tử số và mẫu số nói về cùng một quần thể sự kiện, cùng phạm vi và cùng thời gian.

Ví dụ phạm vi:

```text
Service: checkout-api
Environment: prod
Route: POST /checkout
Traffic: yêu cầu thực của người dùng
Point of measurement: gateway, khi có kết quả cuối
Counting unit: mỗi yêu cầu được đo tại gateway một lần
```

Nếu một nguồn đếm mỗi retry nội bộ là một sự kiện riêng nhưng nguồn còn lại đếm mỗi thao tác của người dùng, phép chia có thể trả một con số khó diễn giải.

### 3.3. Phân loại sự kiện tốt theo ý nghĩa dịch vụ

Bảng ví dụ cần được thống nhất với chủ sở hữu Checkout:

| Trường hợp giả định | Phân loại đề xuất cho SLI thành công | Lý do |
| --- | --- | --- |
| Tạo đơn thành công | Good | Hệ thống hoàn thành kết quả mong muốn |
| Người dùng gửi payload sai, được từ chối đúng quy tắc | Ngoài tập được tính trong ví dụ | Không thuộc yêu cầu hợp lệ đã định nghĩa |
| Dependency timeout khiến yêu cầu hợp lệ thất bại | Bad | Người dùng không nhận được dịch vụ cần thiết |
| Ứng dụng trả HTTP 200 nhưng nội dung cho biết lỗi hệ thống | Bad | Mã HTTP không đủ xác nhận thành công |
| Yêu cầu thử nghiệm của health check | Ngoài tập được tính trong ví dụ | Không thuộc traffic người dùng đã chọn |
| Người dùng bị từ chối vì hết hàng đúng nghiệp vụ | Cần quy tắc riêng | Có thể là kết quả đúng của hệ thống |

Các lựa chọn trên là định nghĩa cho tình huống, không phải quy tắc chung về mọi HTTP 4xx hoặc 200.

Một quy tắc loại trừ cần có lý do. Nếu mọi lỗi khó xử lý đều bị loại khỏi mẫu số, SLI có thể đẹp hơn nhưng ít phản ánh chất lượng thực tế.

### 3.4. Đặc tả latency cần có ngưỡng tốt riêng

Một SLI latency có thể là:

```text
Tập được tính:
  các yêu cầu Checkout hợp lệ trong phạm vi đã thống nhất.

Sự kiện tốt:
  thời lượng từ gateway nhận đến trả kết quả cuối < 800 ms.

Sự kiện xấu:
  các yêu cầu còn lại trong tập được tính.
```

Tại đây, `800 ms` là ngưỡng phân loại từng sự kiện. Nếu SLO là “99% yêu cầu dưới 800 ms trong 30 ngày”, thì `99%` mới là mức mục tiêu cho tỷ lệ sự kiện tốt.

Hai con số đảm nhiệm hai vai trò:

| Giá trị | Vai trò |
| --- | --- |
| 800 ms | Ranh giới tốt/xấu của một sự kiện |
| 99% | Tỷ lệ cần đạt trong cửa sổ SLO |
| 30 ngày | Khoảng dữ liệu được dùng đánh giá |

Một request lỗi rất nhanh có thể vẫn đạt ngưỡng latency. Nếu bạn muốn “thành công và nhanh”, cần định nghĩa điều kiện kết hợp hoặc giữ hai SLI riêng và diễn giải chúng cùng nhau.

## 4. Tính SLI và đọc mục tiêu bằng một ví dụ

### 4.1. Tỷ lệ thành công

Trong 30 ngày gần nhất, giả sử có:

```text
Yêu cầu hợp lệ được tính: 1.000.000
Good:                      999.400
Bad:                           600

SLI thành công
  = 999.400 / 1.000.000
  = 0,9994
  = 99,94%
```

Nếu SLO là ít nhất 99,9%, kết quả này đáp ứng mục tiêu trong cửa sổ đang xét.

Điều đó không khẳng định không có người dùng bị ảnh hưởng. Có 600 yêu cầu được phân loại xấu. Nhóm vẫn cần biết chúng tập trung ở đâu và có biểu hiện lặp lại hay không.

### 4.2. Tỷ lệ yêu cầu nhanh

Vẫn trên tập 1.000.000 yêu cầu, giả sử:

```text
Có thời lượng < 800 ms: 985.000
Các yêu cầu còn lại:      15.000

SLI latency
  = 985.000 / 1.000.000
  = 98,5%
```

Nếu SLO latency là ít nhất 99%, mục tiêu này chưa đạt. Dịch vụ có thể đáp ứng SLO thành công nhưng chưa đáp ứng SLO latency.

Bảng kết quả nên giữ hai dòng:

| Mục tiêu | Kết quả quan sát | Mức cần đạt | Diễn giải |
| --- | --- | --- | --- |
| Thành công | 99,94% | 99,9% | Đạt trong cửa sổ |
| Nhanh hơn 800 ms | 98,5% | 99% | Chưa đạt trong cửa sổ |

Không lấy trung bình 99,94% và 98,5% để tạo “chất lượng chung”. Hai tỷ lệ đo những điều kiện khác nhau.

### 4.3. Kết hợp thành công và nhanh cần dữ liệu giao nhau

Giả sử một mẫu nhỏ gồm:

| Loại sự kiện | Số lượng |
| --- | --- |
| Thành công và nhanh | 960 |
| Thành công nhưng chậm | 25 |
| Thất bại nhưng nhanh | 10 |
| Thất bại và chậm | 5 |
| Tổng | 1.000 |

Từ mẫu này:

```text
SLI thành công = (960 + 25) / 1.000 = 98,5%
SLI nhanh     = (960 + 10) / 1.000 = 97%
SLI vừa thành công vừa nhanh
              = 960 / 1.000 = 96%
```

Không nhân hai tỷ lệ đầu rồi mặc định đó là tỷ lệ kết hợp. Cần biết các điều kiện xảy ra trên cùng sự kiện như thế nào.

Ví dụ cũng cho thấy giá trị của một đặc tả rõ: một con số mang tên “Checkout tốt” có thể có ba cách tính khác nhau nếu nhóm không thống nhất điều kiện.

## 5. Tỷ lệ request và tỷ lệ thời gian là hai phép đo khác nhau

### 5.1. Tỷ lệ request có trọng số theo số sự kiện

Metric-based SLO tính tỷ lệ tổng sự kiện tốt trên tổng sự kiện được tính. [Datadog Metric-based SLOs](https://docs.datadoghq.com/service_level_objectives/metric/).

Giả sử hai region có dữ liệu:

| Region | Tổng request | Good | SLI |
| --- | --- | --- | --- |
| A | 900.000 | 899.100 | 99,9% |
| B | 100.000 | 99.000 | 99% |
| Gộp | 1.000.000 | 998.100 | 99,81% |

Cách gộp:

```text
(899.100 + 99.000) / (900.000 + 100.000)
  = 99,81%
```

Trung bình số học của hai tỷ lệ là:

```text
(99,9% + 99%) / 2 = 99,45%
```

Hai kết quả khác vì region A có nhiều request hơn. Muốn tính tỷ lệ chung của request, hãy gộp số sự kiện rồi chia.

Kết quả tổng 99,81% có thể đáp ứng một mục tiêu 99,8%, trong khi người dùng ở B trải qua chất lượng thấp hơn. Vì vậy, xem phân nhóm vẫn quan trọng ngay cả khi mục tiêu tổng đang đạt.

### 5.2. Tỷ lệ thời gian đánh giá các khoảng thời gian

Một phép đo theo thời gian có thể hỏi:

> Trong bao nhiêu phần trăm thời gian, điều kiện chất lượng của dịch vụ đạt yêu cầu?

Ví dụ tự xây dựng có bốn khoảng dài bằng nhau:

| Khoảng | Điều kiện thời gian tốt? | Request tốt | Tổng request |
| --- | --- | --- | --- |
| 1 | Có | 900 | 900 |
| 2 | Có | 50 | 50 |
| 3 | Có | 40 | 40 |
| 4 | Không | 0 | 10 |

Với giả định các khoảng đủ dữ liệu:

```text
Tỷ lệ khoảng tốt = 3 / 4 = 75%
Tỷ lệ request tốt = 990 / 1.000 = 99%
```

Không có mâu thuẫn toán học. Một phép đo coi mỗi khoảng có trọng số bằng nhau; phép đo kia coi mỗi request có trọng số bằng nhau.

Đừng tự đổi 1% request lỗi thành một số phút downtime. Muốn quy đổi như vậy, cần các giả định về traffic và mô hình đo mà ví dụ trên không đáp ứng.

### 5.3. Percentile của cửa sổ và tỷ lệ sự kiện cũng cần phân biệt

Một câu hỏi về percentile:

```text
p95 latency của mỗi khoảng một phút có nhỏ hơn 800 ms không?
```

Một câu hỏi về số sự kiện:

```text
Trong 30 ngày, bao nhiêu phần trăm request có latency nhỏ hơn 800 ms?
```

Hai câu dùng những cách tổng hợp khác nhau. Bạn cần giữ cả tên phép đo, độ dài khoảng và cách gộp khi diễn giải kết quả.

Nếu dashboard đang hiển thị p95 theo từng phút, không đọc tỷ lệ phút đạt điều kiện thành tỷ lệ request đạt điều kiện mà chưa xem lại định nghĩa.

## 6. Viết một mục tiêu chất lượng đủ để thực hiện

### 6.1. Mẫu đặc tả SLO cho dịch vụ

Một bản đặc tả có thể bắt đầu từ mẫu sau:

```yaml
name: checkout-success
purpose: bảo vệ khả năng xử lý yêu cầu đặt hàng hợp lệ
users: người dùng thực hiện đặt hàng
service: checkout-api
environment: prod
measurement_point: gateway
eligible_events: yêu cầu POST /checkout hợp lệ thuộc phạm vi đã thống nhất
good_event: có kết quả cuối được phân loại thành công
bad_event: các sự kiện còn lại trong tập được tính
target_percent: 99.9
window: 30 ngày gần nhất
owner: nhóm Checkout
known_limits: chưa bao phủ lỗi xảy ra trước gateway và lỗi hiển thị phía client
review_trigger: thay đổi hành trình, instrumentation hoặc định nghĩa thành công
```

Đây là mẫu tài liệu cho con người, không phải file cấu hình hay payload API Datadog.

Tên `checkout-success` được chọn để thể hiện phép đo thành công. Nếu mục tiêu đo “thành công trong 800 ms”, cần đổi tên và định nghĩa tương ứng để tránh người đọc hiểu sai.

### 6.2. Từ một câu mơ hồ đến một câu có thể đo

| Phát biểu ban đầu | Thông tin còn thiếu | Cách viết cụ thể hơn trong ví dụ |
| --- | --- | --- |
| “API phải nhanh” | API nào, ngưỡng nào, tỷ lệ nào? | Ít nhất 99% request Checkout hợp lệ dưới 800 ms trong 30 ngày gần nhất |
| “Hệ thống phải sẵn sàng 99,9%” | Đo request hay thời gian, điểm đo nào? | Ít nhất 99,9% request hợp lệ thành công, đo tại gateway |
| “Pipeline không được trễ” | Hạn xử lý và tập công việc | Ít nhất 99% batch phải hoàn tất trước hạn đã định nghĩa trong 30 ngày |
| “Mọi dữ liệu phải mới” | Mốc độ mới, đối tượng truy cập | Ít nhất 99% lượt đọc trong phạm vi nhận dữ liệu được cập nhật trong 5 phút gần nhất |

Các ngưỡng trong bảng chỉ dùng để minh họa cấu trúc. Để chọn ngưỡng thật, cần hiểu nhu cầu người dùng và giới hạn vận hành.

### 6.3. Chọn mục tiêu cùng người sử dụng kết quả

Việc chọn SLO cần sự thống nhất giữa bên hiểu nhu cầu sản phẩm và bên chịu trách nhiệm duy trì hệ thống. Một mục tiêu hữu ích phải hỗ trợ quyết định ưu tiên, đồng thời có thể duy trì mà không dựa vào nỗ lực bất thường thường xuyên. [Google SRE Workbook: Implementing SLOs](https://sre.google/workbook/implementing-slos/).

Với Checkout, có thể tổ chức một cuộc trao đổi theo các câu hỏi:

- Người dùng bắt đầu chịu tác động rõ rệt ở mức lỗi hoặc độ trễ nào?
- Mục tiêu có bao phủ giờ cao điểm và các nhóm người dùng quan trọng không?
- Dữ liệu hiện tại đã đo đúng trải nghiệm đó chưa?
- Nếu muốn nâng từ 99,9% lên 99,99%, cần thay đổi những gì?
- Khi chất lượng giảm, ai có quyền ưu tiên công việc ổn định hệ thống?
- Khi nào xem lại định nghĩa vì hành trình hoặc nhu cầu đã thay đổi?

Đặt mục tiêu cao hơn có thể yêu cầu nhiều khả năng dự phòng, tự động phục hồi và kiểm thử hơn. Quyết định cần gắn với lợi ích của người dùng, thay vì chỉ chọn số có nhiều chữ số 9.

### 6.4. Không để kết quả hôm nay tự trở thành mục tiêu ngày mai

Dữ liệu lịch sử giúp nhận biết khả năng của hệ thống. Tuy nhiên, việc thấy một tuần đạt 99,99% chưa đủ để cam kết mọi cửa sổ tương lai đều đạt mức đó.

Ví dụ:

```text
Tuần A:
  traffic thấp, không có thay đổi lớn.

Tuần B:
  traffic cao, nhiều dependency và một lần chuyển đổi dữ liệu.

Câu hỏi:
  dữ liệu tuần A có đại diện cho điều kiện mà mục tiêu phải bảo vệ không?
```

Một mục tiêu ban đầu có thể được xem lại khi có thêm dữ liệu. Khi thay đổi, ghi lý do và phạm vi tác động để người đọc không so sánh hai thời kỳ theo hai định nghĩa khác nhau mà không biết.

## 7. Hiểu cửa sổ đánh giá và thời điểm quan sát

### 7.1. Cửa sổ trượt không phải một kỳ đã đóng

Cửa sổ trượt 30 ngày tại thời điểm `t` xét dữ liệu từ `t - 30 ngày` đến `t`. Sau một giờ, cả đầu và cuối cửa sổ cùng dịch chuyển.

Ví dụ:

```text
Tại 10:00:
  xem 30 ngày kết thúc lúc 10:00.

Tại 11:00:
  xem 30 ngày kết thúc lúc 11:00.
```

Một sự cố cũ có thể rời khỏi cửa sổ theo thời gian. Đồng thời, traffic và lỗi mới tiếp tục đi vào. Vì vậy, thay đổi SLI không chỉ do trạng thái hiện tại của dịch vụ.

### 7.2. Kỳ lịch là câu hỏi báo cáo khác

“Tháng 11” thường là một kỳ cố định theo lịch. “30 ngày gần nhất” là một cửa sổ liên tục dịch chuyển. Hai cửa sổ có thể có số ngày và tập sự kiện khác nhau.

Khi báo cáo một giá trị:

```text
SLI thành công: 99,94%
Phạm vi: checkout-api / prod
Cửa sổ: 30 ngày gần nhất
Thời điểm chụp: ghi thời điểm và múi giờ
Nguồn: phép đo gateway đã định nghĩa
```

Nếu đội sản phẩm xem báo cáo theo tháng còn đội vận hành xem cửa sổ trượt, hãy ghi rõ hai cách nhìn. Chênh lệch số liệu cần được giải thích bằng khoảng dữ liệu trước khi nghi ngờ phép tính.

Datadog cho cấu hình các cửa sổ SLO trượt 7, 30 hoặc 90 ngày. [Datadog Service Level Objectives](https://docs.datadoghq.com/service_level_objectives/).

### 7.3. Cửa sổ dài có thể che một sự cố đang diễn ra

Ví dụ, SLI 30 ngày vẫn cao vì phần lớn request trước đó đều tốt. Nhưng 10 phút gần nhất có thể đang lỗi nghiêm trọng.

Bởi vậy, khi xem SLO cần đặt cạnh tín hiệu gần thời điểm hiện tại:

- Error rate và latency gần đây.
- Lượng traffic để hiểu mẫu số.
- Region hoặc hành trình đang bị ảnh hưởng.
- Monitor và thông báo đang hoạt động.
- Thay đổi triển khai hoặc dependency liên quan.

SLO giúp đánh giá mức chất lượng theo cửa sổ đã thống nhất. Quy trình phát hiện và xử lý sự cố vẫn cần nhìn dữ liệu ngắn hạn để hành động kịp thời.

## 8. Ánh xạ sang ba loại SLO trong Datadog

### 8.1. Chọn mô hình đo trước khi chọn loại SLO

Datadog có ba loại: Metric-based, Monitor-based và Time Slice SLO. Chúng khác nhau ở cách xác định phần tốt và cách tổng hợp. [Datadog SLO Type Comparison](https://docs.datadoghq.com/service_level_objectives/guide/slo_types_comparison/).

| Loại | Câu hỏi mô hình | Nguồn định nghĩa phần tốt |
| --- | --- | --- |
| Metric-based | Bao nhiêu sự kiện tốt trong tập được tính? | Count, rate hoặc distribution phù hợp |
| Monitor-based | Bao nhiêu thời gian monitor thể hiện hành vi tốt? | Trạng thái của monitor nền |
| Time Slice | Bao nhiêu khoảng thời gian đạt điều kiện metric? | Điều kiện trên từng lát thời gian |

Không chọn loại chỉ vì monitor đã tồn tại hoặc một metric dễ tìm. Hãy đối chiếu xem kết quả của loại đó có trả lời đúng câu hỏi chất lượng hay không.

### 8.2. Metric-based SLO cho phép đo theo sự kiện

Khi tạo metric-based SLO hiện nay, Datadog dùng hai phần **Good events** và **Bad events**, rồi tính Good / (Good + Bad). Định nghĩa truy vấn Total events thuộc cách cũ; loại metric phù hợp gồm COUNT, RATE hoặc DISTRIBUTION có bật percentile. [Datadog Metric-based SLOs](https://docs.datadoghq.com/service_level_objectives/metric/).

Cho ví dụ Checkout, có thể thiết kế metric COUNT tự tạo:

```text
Metric: lab.checkout.requests

Tag phạm vi:
  env:prod
  service:checkout-api

Tag phân loại:
  sli_result:good
  hoặc
  sli_result:bad
```

Đơn vị đếm là một request được đo tại gateway, sau khi kết quả cuối đã được phân loại.

Ví dụ ghi nhận ở mức khái niệm:

```text
khi một request thuộc tập được tính hoàn tất:
    nếu đạt định nghĩa thành công:
        ghi một đơn vị count với sli_result:good
    ngược lại:
        ghi một đơn vị count với sli_result:bad
```

Đây là giả mã về instrumentation, không phải lời gọi SDK Datadog cụ thể.

Các lựa chọn trong editor cần cùng metric, cùng phạm vi và hai tập phân loại không chồng nhau. Nếu Good đếm production nhưng Bad đếm cả staging, kết quả sẽ phản ánh hai quần thể khác nhau.

### 8.3. Monitor-based SLO phụ thuộc cách monitor định nghĩa trạng thái

Monitor-based SLO dùng thời gian thể hiện hành vi tốt của monitor. WARN được tính như OK; cách xử lý dữ liệu thiếu phụ thuộc monitor nền. Mute monitor không tự thay đổi phép tính SLO. [Datadog Monitor-based SLOs](https://docs.datadoghq.com/service_level_objectives/monitor/).

Ví dụ, một monitor có thể chỉ chuyển ALERT khi error rate cao liên tục qua cửa sổ đánh giá. SLO xây trên monitor đó sẽ phản ánh chuỗi trạng thái được tạo bởi cấu hình này.

Điều cần ghi trong hồ sơ:

```text
Monitor nguồn:
  ID và tên rõ ràng.

Ý nghĩa trạng thái tốt:
  dựa trên query, threshold và các lựa chọn của monitor.

Giới hạn:
  SLO này mô tả thời gian theo trạng thái monitor,
  không phải tự động là tỷ lệ request thành công.
```

Nếu thay threshold hoặc cách xử lý dữ liệu thiếu của monitor, hãy xem xét tác động đến ý nghĩa SLO. Một thay đổi vốn nhằm giảm nhiễu thông báo có thể làm phép đo chất lượng thay đổi.

### 8.4. Time Slice SLO đánh giá điều kiện theo từng lát

Time Slice SLO chia chuỗi dữ liệu thành lát 1 hoặc 5 phút, đánh giá điều kiện trên mỗi lát và tính uptime. Nó không cần một monitor nền; dữ liệu thiếu hiện được tính là uptime. [Datadog Time Slice SLOs](https://docs.datadoghq.com/service_level_objectives/time_slice/).

Ví dụ thiết kế:

```text
Điều kiện lát tốt:
  p95 latency < 800 ms.

Độ dài lát:
  1 phút.

SLO:
  ít nhất 99% lát đạt điều kiện trong cửa sổ đã chọn.
```

Đây là mục tiêu về tỷ lệ lát đạt điều kiện p95, không phải câu khẳng định 99% tổng request có latency dưới 800 ms.

Nếu không có dữ liệu trong một số lát, cần xem tính đầy đủ của telemetry trước khi diễn giải kết quả là trải nghiệm tốt của người dùng.

### 8.5. Không trung bình các nhóm một cách tùy ý

Metric-based tổng hợp theo số sự kiện. Với Time Slice có groups, overall uptime đòi hỏi mọi group đều uptime tại lát đó. [Datadog SLO Type Comparison](https://docs.datadoghq.com/service_level_objectives/guide/slo_types_comparison/).

Ví dụ tự xây dựng cho hai group:

```text
Có 10 lát, mỗi lát dài bằng nhau.
Group A không đạt ở lát 2.
Group B không đạt ở lát 8.
Các lát còn lại đều đạt.

A: 9/10 lát tốt = 90%.
B: 9/10 lát tốt = 90%.
Overall theo điều kiện mọi group cùng tốt:
  8/10 lát tốt = 80%.
```

Kết quả 80% có ý nghĩa khác trung bình 90% của hai group. Trước khi dùng SLO tổng để báo cáo, phải hiểu quy tắc gộp của loại đã chọn.

## 9. Dữ liệu quyết định ý nghĩa của con số

### 9.1. Thiếu dữ liệu không chứng minh dịch vụ tốt

Theo bảng so sánh Datadog, metric-based bỏ qua dữ liệu thiếu trong phép tính; monitor-based phụ thuộc monitor; Time Slice tính thiếu dữ liệu là uptime. [Datadog SLO Type Comparison](https://docs.datadoghq.com/service_level_objectives/guide/slo_types_comparison/).

Ví dụ giả định:

```text
22:00–22:10:
  khách hàng gửi request nhưng một nguồn telemetry ngừng báo cáo.

Kết quả:
  không thể kết luận mọi request đều tốt chỉ vì không thấy bad event.
```

Khi SLI bất ngờ lên 100%, hãy kiểm tra lượng sự kiện cùng với tỷ lệ. Có thể chất lượng đã cải thiện; cũng có thể chỉ một phần dữ liệu đang biến mất.

Một bảng theo dõi nên đặt cạnh nhau:

| Đại lượng | Mục đích đọc |
| --- | --- |
| Good events | Số kết quả được phân loại tốt |
| Bad events | Số kết quả được phân loại xấu |
| Good + Bad | Tập quan sát thực tế có đang đủ lớn không? |
| Traffic tham chiếu | Có dấu hiệu một phần request chưa được ghi nhận không? |
| SLI | Tỷ lệ trên tập đã ghi nhận |

Khi mẫu số bằng zero, đừng tự viết `0/0 = 100%`. Cần xác định trạng thái không có sự kiện và cách công cụ xử lý.

### 9.2. Cùng tag không bảo đảm cùng phép đo

Giả sử Good được đếm tại gateway, còn Bad được đếm từ ứng dụng sau một loạt retry. Cả hai đều có `service:checkout-api`, nhưng đơn vị đếm chưa chắc giống nhau.

Trước khi chia, hãy đối chiếu:

- Có cùng điểm bắt đầu và kết thúc một sự kiện không?
- Một lần retry được tính thành một sự kiện mới hay thuộc sự kiện cũ?
- Các bộ lọc environment, route và region có tương ứng không?
- Có khoảng thời gian một nguồn hoạt động còn nguồn kia không?
- Lỗi trước ứng dụng có được quan sát không?

Những câu hỏi này giúp kiểm tra phép đo, không yêu cầu lưu mọi thuộc tính của mỗi request vào metric.

### 9.3. Phân biệt dữ liệu dùng đo với dữ liệu dùng điều tra

Một thiết kế hợp lý cho ví dụ có thể là:

```text
Metric count:
  tính tổng good/bad cho SLI.

Logs:
  tìm mẫu lỗi và thông điệp liên quan.

APM traces:
  xác định dependency hoặc đoạn xử lý chậm.

RUM và kiểm tra tổng hợp:
  bổ sung góc nhìn từ hành trình người dùng.
```

Nếu nguồn dữ liệu điều tra chỉ ghi một phần sự kiện, hãy xác minh mức bao phủ trước khi xem nó là toàn bộ mẫu số của SLI.

Không cần biến mọi thuộc tính điều tra thành tag metric. Trước hết chọn các chiều thực sự phục vụ phạm vi SLO, chẳng hạn môi trường, dịch vụ và region. Các định danh riêng từng request nên được cân nhắc ở nơi phục vụ điều tra phù hợp.

### 9.4. Tính nhất quán cần được giữ qua các lần thay đổi

Giả sử phiên bản cũ phân loại “HTTP 200 có lỗi nghiệp vụ” là Good, còn phiên bản mới phân loại một phần là Bad. SLI có thể giảm dù hệ thống không hỏng thêm.

Khi thay quy tắc:

```text
Ghi lại:
  định nghĩa cũ;
  định nghĩa mới;
  lý do thay đổi;
  thời điểm áp dụng;
  cách diễn giải dữ liệu đi qua mốc đó.
```

Điều này giúp nhóm giải thích biến động đúng nguyên nhân và tránh điều chỉnh mục tiêu chỉ để làm kết quả trở lại màu xanh.

## 10. Error budget là phần dung sai suy ra từ SLO

### 10.1. Mức mục tiêu xác định tỷ lệ xấu cho phép

Error budget là phần chất lượng chưa hoàn hảo được chấp nhận theo mục tiêu. Với tỷ lệ tốt mục tiêu `T`, phần xấu cho phép là `1 - T`. [Datadog Service Level Objectives](https://docs.datadoghq.com/service_level_objectives/).

Ví dụ:

```text
T = 99,9% = 0,999
Phần xấu cho phép = 1 - 0,999 = 0,001 = 0,1%
```

Trên 1.000.000 request được tính trong ví dụ:

```text
Budget sự kiện xấu
  = 1.000.000 × 0,001
  = 1.000 request
```

Với 600 request xấu quan sát được:

```text
Đã dùng = 600 / 1.000 = 60% budget
Còn lại = 40% budget
```

“Còn 40% budget” không có nghĩa 40% request được phép lỗi. Trong ví dụ, phần còn lại tương ứng 400 request so với tập một triệu đã xét.

### 10.2. Kết quả có thể vượt quá budget

Với SLO latency 99% trên 1.000.000 request:

```text
Budget request không đạt latency
  = 1.000.000 × 1%
  = 10.000

Thực tế không đạt:
  15.000

Đã dùng:
  15.000 / 10.000 = 150%

Budget còn lại:
  -50%
```

Số âm diễn đạt đã tiêu thụ vượt phần cho phép. Nó không phải tỷ lệ request tốt âm.

Một cách tính tương đương theo tỷ lệ:

```text
Budget còn lại %
  = 100 × (SLI - Target) / (100 - Target)
```

Trong công thức này, SLI và Target cùng dùng thang 0–100. Với `98,5` và `99`, kết quả là `-50%`. Không trộn `0,985` với `99` trong cùng phép tính.

### 10.3. Request budget không phải một khoản cố định cho mọi tương lai

Trong một cửa sổ trượt, cả số sự kiện được tính và số sự kiện xấu đều có thể thay đổi. “Còn 400 request” ở thời điểm tính ví dụ không phải quyền gây thêm chính xác 400 lỗi bất kể traffic và thời gian sau đó.

Khi ra quyết định, đọc budget cùng:

- Cửa sổ đang dùng.
- Tốc độ phát sinh lỗi gần đây.
- Traffic hiện tại.
- Phạm vi bị ảnh hưởng.
- Khả năng giảm rủi ro của thay đổi sắp thực hiện.

Các cảnh báo theo error budget hoặc burn rate là phần triển khai tiếp theo. Trước hết cần một SLI có ý nghĩa và mục tiêu được thống nhất.

### 10.4. Vì sao 100% không tạo budget vận hành hữu ích

SLO 100% tạo error budget bằng zero và gây vấn đề chia cho zero trong đánh giá cảnh báo SLO của Datadog. Khi dùng error budget, mục tiêu cần nhỏ hơn 100%. [Datadog Service Level Objectives](https://docs.datadoghq.com/service_level_objectives/).

Mục tiêu “không có lỗi dữ liệu nghiêm trọng” có thể vẫn là yêu cầu sản phẩm cần kiểm soát bằng nhiều biện pháp. Tuy nhiên, không nên coi việc nhập 100% vào một ô SLO là cách hoàn tất thiết kế độ tin cậy.

Một mục tiêu hữu ích cần giúp nhóm quyết định đầu tư và phản ứng, có thước đo và người chịu trách nhiệm rõ ràng.

## 11. SLO, monitor và KPI phục vụ những câu hỏi khác nhau

### 11.1. Monitor giúp nhận biết điều kiện cần phản ứng

Ví dụ:

```text
Monitor:
  error rate tăng bất thường trong khoảng gần đây.

SLO:
  ít nhất 99,9% request hợp lệ thành công trong 30 ngày.

SLI đang quan sát:
  99,94% trong cửa sổ đó.
```

Một monitor có thể phát cảnh báo khi SLO 30 ngày vẫn đạt. Đây có thể là dấu hiệu sự cố mới cần xử lý trước khi tác động tích lũy lớn hơn.

Ngược lại, một monitor hiện đã OK không làm các request xấu trước đó biến mất khỏi cửa sổ. SLO vẫn có thể chưa đạt dù sự cố đã được khắc phục.

### 11.2. KPI kinh doanh có thể thay đổi vì nhiều nguyên nhân

Tỷ lệ hoàn tất mua hàng là thông tin quan trọng. Nó có thể giảm do lỗi hệ thống, mức giá, hết hàng, thay giao diện hoặc chiến dịch mang về nhóm người dùng khác.

Vì vậy, khi muốn dùng một chỉ số kinh doanh để đánh giá độ tin cậy, cần tách kết quả dịch vụ khỏi những yếu tố ngoài khả năng cung cấp dịch vụ.

Trong ví dụ:

```text
Checkout API xử lý đúng:
  một phần của chất lượng kỹ thuật.

Người dùng quyết định mua:
  còn phụ thuộc nhiều điều kiện sản phẩm và kinh doanh.
```

Đặt các dữ liệu cạnh nhau giúp điều tra. Gọi mọi tỷ lệ chuyển đổi là SLI độ tin cậy mà không phân tích phạm vi sẽ khiến việc diễn giải khó hơn.

### 11.3. SLO không thay thế yêu cầu về an toàn dữ liệu và tính đúng

Một mục tiêu tổng thể vẫn có thể đạt khi một nhóm nhỏ bị ảnh hưởng nặng. Nếu có loại lỗi cần xử lý ngay theo yêu cầu sản phẩm, giữ quy trình phát hiện và xử lý tương ứng.

Ví dụ, một lỗi tạo đơn trùng hiếm gặp có thể chiếm tỷ lệ rất nhỏ nhưng vẫn cần ưu tiên cao. Con số tổng không thể tự quyết định mức tác động của mọi loại lỗi.

## 12. Thực hành từ đặc tả đến cách cấu hình

### 12.1. Chọn một mục tiêu ban đầu

Dùng tình huống:

```text
Service: checkout-api
Environment: prod
Users: người dùng gửi yêu cầu đặt hàng hợp lệ
Measurement: kết quả cuối tại gateway
SLI: Good / (Good + Bad)
SLO: ít nhất 99,9% trong 30 ngày gần nhất
```

Viết một bảng phân loại ít nhất sáu trường hợp, gồm thành công, timeout, lỗi nhanh, kết quả nghiệp vụ hợp lệ và traffic thử nghiệm. Nếu một trường hợp chưa có quy tắc, ghi là điểm cần thống nhất trước khi đo.

### 12.2. Kiểm tra bằng số nhỏ trước khi cấu hình

Dùng bộ dữ liệu minh họa:

```text
Tổng sự kiện được tính: 10.000
Good:                   9.980
Bad:                       20
```

Tính:

```text
SLI = 9.980 / 10.000 = 99,8%

Target = 99,9%
Budget = 10.000 × 0,1% = 10 sự kiện xấu

Thực tế có 20 sự kiện xấu:
  đã dùng 200% budget;
  còn -100% budget.
```

Mục tiêu của bài tập là kiểm tra ý nghĩa các đại lượng. Với lượng request thấp, chỉ vài sự kiện xấu cũng có thể thay đổi kết quả đáng kể.

### 12.3. Ánh xạ vào Datadog

Nếu có metric count đủ bao phủ và phân loại đúng:

1. Mở phần Service Level Objectives.
2. Chọn tạo SLO theo Count.
3. Điền Good events và Bad events với cùng phạm vi dịch vụ.
4. Chọn mục tiêu cùng cửa sổ phù hợp bản đặc tả.
5. Đặt tên thể hiện rõ điều đang đo.
6. Ghi owner, giới hạn phép đo và các liên kết điều tra.
7. Xem số lượng Good, Bad và tỷ lệ trước khi dùng kết quả để ra quyết định.

Nếu muốn theo dõi điều kiện chất lượng theo thời gian, so sánh Time Slice với Monitor-based trước khi cấu hình. Chọn theo mô hình đo, không chuyển qua lại chỉ để tìm loại trả kết quả cao hơn.

Trong bài thực hành, chỉ tạo trong môi trường được phép và với nguồn dữ liệu đã hiểu. Có thể hoàn thành phần thiết kế mà chưa cần tạo tài nguyên thật.

### 12.4. Đọc một báo cáo chất lượng đủ ngữ cảnh

Một bản ghi ngắn có thể là:

```text
SLO: Checkout success
Định nghĩa: request hợp lệ được xử lý thành công tại gateway
Phạm vi: checkout-api / prod
Cửa sổ: 30 ngày gần nhất, ghi thời điểm quan sát
Kết quả: 99,94%
Mục tiêu: 99,9%
Good / Bad: 999.400 / 600
Budget còn lại: 40%
Giới hạn: chưa bao phủ lỗi trước gateway và lỗi hiển thị
Nhóm cần xem thêm: region có tỷ lệ thấp nhất
Hành động: điều tra nguồn lỗi lặp, đối chiếu thay đổi gần đây
```

Một người chưa tham gia cấu hình vẫn nên hiểu con số đang nói về phần nào của dịch vụ và nên dùng nó vào quyết định nào.

## 13. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách diễn giải đúng trong ví dụ |
| --- | --- |
| “SLI là con số chúng ta muốn đạt” | SLI là phép đo; SLO đặt mức muốn đạt |
| “99,9% là đủ để định nghĩa SLO” | Cần sự kiện, phạm vi, điều kiện tốt và cửa sổ |
| “800 ms chính là SLO” | Đây có thể là ngưỡng phân loại; còn cần tỷ lệ đạt và thời gian |
| “HTTP 200 luôn là Good” | Cần kiểm tra ý nghĩa kết quả đối với dịch vụ |
| “Một phút lỗi tương đương một tỷ lệ request lỗi cố định” | Còn phụ thuộc traffic và mô hình đo |
| “Trung bình các tỷ lệ luôn ra tỷ lệ tổng” | Với sự kiện, cần gộp Good và tổng trước khi chia |
| “SLO xanh nghĩa là không có sự cố hiện tại” | Cửa sổ dài có thể chưa phản ánh đủ lỗi mới |
| “Monitor về OK thì SLO đã phục hồi hoàn toàn” | Sự kiện xấu cũ vẫn có thể nằm trong cửa sổ |
| “Không thấy Bad nghĩa là mọi thứ tốt” | Cần kiểm tra độ đầy đủ của dữ liệu |
| “Còn 40% budget nghĩa là 40% traffic có thể lỗi” | Đó là phần còn lại của mức xấu cho phép |
| “Chọn SLO cao hơn luôn tốt hơn” | Cần đánh giá lợi ích người dùng và chi phí duy trì |
| “Một SLO tổng bao phủ mọi loại lỗi” | Phạm vi và điều kiện đo luôn có giới hạn |

Khi xem một SLO, hãy đọc theo thứ tự: **người dùng và kết quả cần bảo vệ → phạm vi sự kiện → điều kiện tốt → nguồn đo → mục tiêu → cửa sổ → hành động**. Chuỗi này giúp đưa metrics, logs và traces vào một cuộc trao đổi cụ thể về chất lượng dịch vụ và trách nhiệm vận hành.
