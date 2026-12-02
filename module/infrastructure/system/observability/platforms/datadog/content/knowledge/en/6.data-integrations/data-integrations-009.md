# Kiểm soát khoảng thu thập, timeout và số instance

Một integration thu thập chậm chưa chắc cần được chạy thường xuyên hơn. Nếu nguồn đang quá tải hoặc mỗi lần đọc mất nhiều thời gian, giảm khoảng thu thập có thể làm tình hình xấu đi. Ngược lại, timeout quá ngắn có thể loại bỏ nhiều lần thu thập hợp lệ và tạo khoảng trống dữ liệu.

Ba yếu tố cần được thiết kế cùng nhau là **khoảng thu thập**, **ngân sách thời gian chờ** và **số instance thực sự chạy**. Chúng ảnh hưởng tới độ mới dữ liệu, tải nguồn, tài nguyên Agent và mức sử dụng Datadog.

Bài học hướng dẫn cách ước lượng, chọn cấu hình và kiểm chứng. Các công thức là mô hình gần đúng để lập kế hoạch; lịch chạy, retry, timeout và số phép đọc cụ thể phụ thuộc integration, phiên bản và môi trường triển khai.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích sự khác nhau giữa khoảng thu thập được cấu hình và nhịp dữ liệu thực tế.
- Phân biệt timeout từng thao tác với thời gian toàn bộ một lần check.
- Ước lượng tải khi thay khoảng thu thập hoặc số instance.
- Nhận diện cấu hình chồng chéo khiến cùng nguồn bị đọc nhiều lần.
- Cân bằng freshness, khả năng phát hiện và tác động lên nguồn.
- Kiểm tra thay đổi bằng trạng thái Agent, dữ liệu mới và tài nguyên nguồn.
- Chọn bước xử lý khi check chậm thay vì tăng tần suất hoặc quyền một cách tùy ý.

Bạn nên biết một integration có thể có nhiều instance và mỗi instance đọc một nguồn hoặc một phạm vi dữ liệu.

## 2. Ba tham số giải quyết ba câu hỏi

| Yếu tố | Câu hỏi | Tác động chính |
| --- | --- | --- |
| Khoảng thu thập | Bao lâu dự kiến bắt đầu hoặc lặp lại hoạt động thu thập theo cơ chế check? | Freshness, số lần đọc và lượng dữ liệu |
| Timeout | Một thao tác được phép chờ bao lâu theo định nghĩa của integration? | Khả năng kết thúc khi nguồn chậm và nguy cơ bỏ lần đọc hợp lệ |
| Số instance | Có bao nhiêu cấu hình nguồn thực sự được thực thi? | Tổng tải, mức song song và phạm vi dữ liệu |

Ba yếu tố không thể bù trừ tùy ý. Nhiều instance không làm nguồn trả nhanh hơn. Timeout dài không làm phép đọc chắc chắn thành công. Khoảng ngắn không tạo thông tin mới nếu nguồn chỉ cập nhật chậm.

Cần xác định câu hỏi vận hành trước: dữ liệu phải mới đến mức nào, mức tải nào chấp nhận được và khi thiếu dữ liệu thì đội vận hành làm gì.

## 3. Khoảng thu thập được cấu hình khác nhịp thực tế

Với nhiều Agent check, `min_collection_interval` là một tùy chọn dùng để điều chỉnh khoảng thu thập theo cơ chế được hỗ trợ.

Ví dụ một phần cấu hình HTTP check:

```yaml
init_config: {}

instances:
  - name: checkout-health-staging
    url: https://checkout.staging.example/health
    timeout: 3
    min_collection_interval: 30
    tags:
      - env:staging
      - service:checkout-api
      - purpose:availability-check
```

Tên miền trong ví dụ là địa chỉ minh họa. Cấu hình cần được đặt trong integration HTTP check phù hợp; thông tin xác thực, TLS và lựa chọn khác phải theo nguồn thực tế.

`30` và `3` là giá trị minh họa theo đơn vị mà các tùy chọn tương ứng sử dụng, không phải khuyến nghị cho mọi dịch vụ.

### Vì sao nhịp thực tế có thể khác?

- Check mất thời gian thực thi.
- Thành phần chạy check còn phục vụ các tác vụ khác.
- Môi trường đang chịu áp lực CPU, bộ nhớ hoặc mạng.
- Có hoạt động kết nối, retry hoặc backoff.
- Cấu hình chưa được nhận hoặc bị ghi đè.
- Instance được phát hiện hay phân phối theo một cơ chế khác.

Không đọc `min_collection_interval: 30` rồi coi đó là cam kết cứ đúng 30 giây sẽ có một mẫu mới ở Datadog. Cần đo khoảng thực thi và thời điểm dữ liệu mới thực sự xuất hiện.

### Không suy ra một mô hình lịch chạy duy nhất

Các hệ thống lập lịch có thể chạy theo mốc mục tiêu, theo khoảng sau khi hoàn thành hoặc có quy tắc bỏ qua khi tác vụ trước chưa kết thúc. Không áp một mô hình lý thuyết vào mọi Agent check.

Khi check chạy lâu, kiểm tra hành vi thực tế của phiên bản và integration. Mục tiêu là biết nhịp thu thập đạt được và nguyên nhân chậm, không chỉ sửa một số trong YAML.

## 4. Nguồn cập nhật chậm hơn thì polling nhanh chưa chắc có ích

Giả sử nguồn chỉ cập nhật thống kê mỗi phút. Đọc mỗi năm giây có thể trả lại nhiều lần cùng một snapshot. Bạn tăng số request thu thập nhưng chưa chắc tăng độ mới thông tin.

Đồng thời cần phân biệt:

```text
Thời điểm Agent đọc dữ liệu.
Thời điểm giá trị nguồn thực sự được cập nhật.
Thời điểm dữ liệu có thể được truy vấn tại Datadog.
```

Một mẫu metric có timestamp mới không luôn chứng minh nội dung nguồn vừa thay đổi. Nếu nguồn công bố thời điểm cập nhật hoặc tuổi dữ liệu, đó có thể là tín hiệu freshness quan trọng.

### Tần suất thấp có thể bỏ lỡ biến động ngắn

Với gauge đọc theo thời điểm, một đợt tăng ngắn xảy ra giữa hai lần đọc có thể không được quan sát. Nếu cần biết các biến động đó, cân nhắc dữ liệu nguồn có giữ bộ đếm, phân bố hoặc thống kê trong khoảng hay không.

Không thể khôi phục đầy đủ một đỉnh ngắn chỉ từ những mẫu gauge thưa không ghi nhận đỉnh đó. Việc tăng tần suất cần dựa trên mục tiêu và giới hạn nguồn.

## 5. Timeout cần được đọc đúng phạm vi

Một integration có thể có timeout cho kết nối, đọc phản hồi, truy vấn, thao tác riêng hoặc một phạm vi tổng thể. Tên và cách tính phụ thuộc integration.

Đừng mặc định một trường `timeout` luôn giới hạn toàn bộ lần check.

Ví dụ một check giả định thực hiện tuần tự:

```text
Kết nối nguồn
→ đọc trạng thái A
→ đọc trạng thái B
→ đọc trạng thái C
→ xử lý kết quả
```

Nếu mỗi phép đọc có timeout riêng, toàn bộ lần chạy có thể dài hơn một giá trị timeout đơn lẻ. DNS, thiết lập kết nối, retry hoặc thời gian xử lý có thể có ngân sách khác.

### Timeout quá ngắn

- Bỏ các lần đọc hợp lệ khi nguồn có độ trễ bình thường cao hơn dự kiến.
- Tạo lỗi hoặc khoảng trống không phản ánh nguồn thực sự ngừng hoạt động.
- Có thể kích hoạt retry và tăng thêm tải theo cơ chế được dùng.

### Timeout quá dài

- Giữ tài nguyên thu thập lâu khi nguồn không phản hồi.
- Làm các tác vụ khác phải chờ trong một môi trường có giới hạn thực thi.
- Kéo dài thời gian để nhận biết lần thu thập thất bại.

Chọn timeout từ đặc điểm thao tác, độ trễ đại diện và ngân sách freshness. Không dùng một giá trị duy nhất cho mọi dịch vụ chỉ vì đó là giá trị quen thuộc.

### Hết thời gian chờ không luôn đồng nghĩa công việc nguồn đã dừng

Bộ thu thập có thể ngừng chờ trong khi phía nguồn vẫn tiếp tục xử lý. Điều này phụ thuộc giao thức và cơ chế hủy của nguồn.

Nếu ngay sau đó thực hiện thêm request hoặc retry, có thể tạo tải chồng lên công việc cũ. Khi điều tra nguồn chậm, cần hiểu cả phía client lẫn server thay vì coi timeout là cơ chế hủy chắc chắn.

## 6. Thời gian một lần check và khoảng thu thập

Ký hiệu để lập kế hoạch:

```text
I: khoảng thu thập mục tiêu, tính bằng giây.
D: thời gian thực thi một lần check, tính bằng giây.
N: số instance cần chạy theo cùng giả định.
```

Nếu `D` gần hoặc vượt `I`, nhịp mục tiêu có nguy cơ không đạt trong điều kiện triển khai. Hành vi cụ thể phụ thuộc scheduler và giới hạn thực thi.

Đặt timeout nhỏ hơn `I` chưa đủ để đảm bảo `D < I`, vì một check có thể có nhiều thao tác hoặc thời gian ngoài phần được timeout bao phủ.

### Ngân sách freshness gồm nhiều phần

Một mô hình đơn giản:

```text
Thời gian từ sự kiện tới kết quả quan sát
≈ thời gian chờ lần thu thập tiếp theo
+ thời gian thực thi check
+ thời gian chuyển tiếp và xử lý
+ thời gian phép đánh giá hoặc truy vấn có thể nhìn thấy dữ liệu.
```

Trong điều kiện lý tưởng, phần chờ lần thu thập có thể dao động theo vị trí sự kiện trong chu kỳ. Khi có lỗi, backlog hoặc lịch chạy bị chậm, mô hình đơn giản này cần bổ sung.

Giảm một phần không đảm bảo tổng giảm tương ứng. Ví dụ, polling nhanh hơn nhưng làm nguồn chậm hơn có thể khiến dữ liệu cuối cùng không mới hơn.

## 7. Ước lượng tải từ số instance

Giả sử mỗi instance thực hiện trung bình `k` thao tác nguồn trong một lần chạy. Nếu nhịp mục tiêu đạt được và chưa xét retry:

```text
Số thao tác nguồn trung bình mỗi giây ≈ N × k / I
```

Ví dụ có 12 instance, mỗi lần 4 thao tác, khoảng 30 giây:

```text
12 × 4 / 30 = 1,6 thao tác/giây
```

Nếu giảm khoảng còn 15 giây:

```text
12 × 4 / 15 = 3,2 thao tác/giây
```

Nếu đồng thời tăng lên 24 instance:

```text
24 × 4 / 15 = 6,4 thao tác/giây
```

Trong mô hình này, vừa tăng gấp đôi số instance vừa giảm một nửa khoảng thu thập tạo tải trung bình gấp bốn lần.

### Những gì công thức chưa thể hiện

- Chi phí mỗi thao tác khác nhau.
- Các instance có thể cùng chạy tạo đợt tải dồn.
- Retry làm tăng số lần thử.
- Một check có thao tác điều kiện hoặc biến thiên theo dữ liệu.
- Nguồn có giới hạn kết nối hoặc mức song song.
- Agent có thể không đạt nhịp mục tiêu khi tác vụ chậm.

Dùng công thức để nhận diện quy mô thay đổi, rồi đo dữ liệu thực tế. Không dùng kết quả trung bình để kết luận nguồn chắc chắn chịu được đỉnh tải.

## 8. Ước lượng nhu cầu thực thi song song

Một mô hình gần đúng cho lượng công việc đồng thời trung bình được yêu cầu là:

```text
Nhu cầu thực thi trung bình ≈ N × D / I
```

Ví dụ với 12 instance, mỗi lần mất khoảng 2 giây và khoảng thu thập mục tiêu 30 giây:

```text
12 × 2 / 30 = 0,8 tác vụ đồng thời trung bình
```

Nếu mỗi lần kéo dài thành 20 giây:

```text
12 × 20 / 30 = 8 tác vụ đồng thời trung bình
```

Đây là mô hình năng lực thực thi, không phải mô tả số worker mặc định của Agent. Nếu khả năng thực thi không đáp ứng nhu cầu, nhịp thực tế có thể bị kéo dài hoặc có hành vi khác theo scheduler.

### Tăng song song có thể chuyển vấn đề sang nguồn

Thêm năng lực chạy check có thể giúp khi bộ thu thập là điểm nghẽn. Nhưng nếu nguồn đã chậm do quá nhiều kết nối hoặc truy vấn, tăng song song có thể làm nguồn xấu hơn.

Trước khi tăng runner hoặc chia workload, xác định phần thời gian nằm ở CPU bộ thu thập, chờ mạng, xác thực hay xử lý tại nguồn. Chọn hành động theo bằng chứng.

## 9. Đếm instance thực sự, không chỉ số dòng trong một file

Instance có thể được cung cấp từ cấu hình tĩnh, discovery hoặc cơ chế phân phối. Cùng một nguồn có thể vô tình được thu ở nhiều nơi.

Ví dụ:

```text
File thủ công trên Agent A → đọc trạng thái cluster X.
Discovery trên Agent A → cũng đọc trạng thái cluster X.
Agent B và Agent C → tiếp tục đọc cùng trạng thái cluster X.
```

Nếu mục tiêu chỉ cần một phép đọc tổng thể cluster, đây có thể là thu trùng. Nếu mỗi Agent đọc thống kê riêng của node mà nó phụ trách, nhiều instance có thể là đúng thiết kế.

Cần xác định **đối tượng được đo**, không chỉ hostname của bộ thu thập.

### Dấu hiệu cần kiểm tra thu trùng

- Nhiều instance có cùng endpoint và cùng phạm vi dữ liệu.
- Cùng nguồn xuất hiện từ cả file tĩnh lẫn discovery.
- Các node đều đọc một endpoint trả dữ liệu toàn cluster.
- Tăng số Agent làm mức sử dụng nguồn tăng dù số đối tượng cần đo không đổi.

Thêm tag `collector_id` giúp nhìn nơi thu thập nhưng không tự loại bỏ dữ liệu trùng. Nó còn có thể tạo thêm tổ hợp metric.

### Tác động tới cách tổng hợp

Dữ liệu trùng có thể làm các phép tổng số hoặc tốc độ bị sai theo loại metric và pipeline. Với một số gauge, phép trung bình có thể che việc thu trùng nhưng không làm mất tải nguồn.

Không khẳng định mọi luồng đều có cơ chế khử trùng tự động. Cần kiểm tra ngữ nghĩa metric và mô hình thực thi của integration.

## 10. Chọn cấu hình theo một quy trình có căn cứ

### Bước 1: xác định nhu cầu

Viết rõ dữ liệu phục vụ dashboard xu hướng, điều tra hay cảnh báo phản ứng nhanh. Mức freshness cần thiết có thể khác nhau.

### Bước 2: hiểu nguồn

Xác định tốc độ cập nhật, chi phí đọc, giới hạn kết nối và những thao tác integration thực hiện. Kiểm tra quyền tối thiểu và độ trễ đại diện.

### Bước 3: chọn phạm vi thu thập

Chỉ bật những dữ liệu cần dùng. Giảm số thao tác không cần thiết có thể hữu ích hơn tăng timeout cho một check đang đọc quá nhiều.

### Bước 4: chọn khoảng và timeout

Dùng yêu cầu của integration, mức nền đã đo và ngân sách freshness. Ghi rõ timeout áp dụng cho phần nào.

### Bước 5: kiểm kê instance

Xác nhận mỗi instance có nguồn và vai trò rõ ràng. Kiểm tra cấu hình tĩnh, discovery và nơi được giao thực thi.

### Bước 6: áp dụng ở phạm vi nhỏ

Thử trên một nguồn đại diện theo quyền được giao. Đo thời gian check, lỗi, tài nguyên Agent, tải nguồn và thời điểm dữ liệu mới xuất hiện.

### Bước 7: mở rộng và theo dõi

Khi đạt tiêu chí, mở rộng có kiểm soát. Tiếp tục so sánh với giả định ban đầu và có phương án trả cấu hình nếu nguồn chịu ảnh hưởng.

## 11. Kiểm tra cấu hình có hiệu lực và thực thi

Trên triển khai Linux phù hợp, có thể sử dụng:

```bash
sudo datadog-agent configcheck
sudo datadog-agent status
```

Cách gọi và output phụ thuộc môi trường. Không chia sẻ nguyên output trước khi kiểm tra secret hoặc metadata nhạy cảm.

Cần đối chiếu:

| Nhóm bằng chứng | Cần xem |
| --- | --- |
| Cấu hình | Instance đúng, giá trị được nhận và không có nguồn khai báo dư |
| Thực thi | Thời điểm chạy, lần thành công, lỗi và thời gian thực thi nếu có |
| Chuyển tiếp | Lỗi gửi, dữ liệu chờ hoặc dấu hiệu chậm theo pipeline |
| Nguồn | Số kết nối, tải, độ trễ và lỗi tương ứng |
| Datadog | Dữ liệu mới đúng organization, thời gian và tag |

Nếu không có đủ trường thời gian trong output, dùng log hoặc công cụ chẩn đoán phù hợp với phiên bản. Không suy ra thời gian check từ một con số không có ngữ nghĩa rõ.

Tổng số lần chạy từ khi khởi động không thay thế đo nhịp hiện tại. Một Agent vừa restart cũng không thể so tổng bộ đếm trực tiếp với Agent đã chạy nhiều ngày.

## 12. Cảnh báo cần phù hợp với nhịp dữ liệu

Một monitor đánh giá thường xuyên không làm nguồn phát dữ liệu thường xuyên hơn. Nếu khoảng thu thập dài hơn cửa sổ được sử dụng mà không có cách xử lý phù hợp, có thể gặp kết quả thiếu mẫu hoặc biến động khó diễn giải.

Khi thiết kế cảnh báo, kiểm tra:

- Nhịp dữ liệu thực tế và độ trễ thông thường.
- Cửa sổ đánh giá, cách tổng hợp và số mẫu phù hợp.
- Cách xử lý no-data của loại monitor được dùng.
- Khác biệt giữa nguồn không có sự kiện và pipeline không còn gửi.
- Hành động người trực cần thực hiện.

Không kéo dài cửa sổ chỉ để che một pipeline thường xuyên lỗi. Cũng không giảm khoảng thu thập chỉ để đáp ứng một cấu hình cảnh báo chưa được thiết kế đúng.

## 13. Hai tình huống thay đổi cần đánh giá khác nhau

### Tình huống A: dữ liệu không đủ mới nhưng check nhanh

Check hoàn thành nhanh, nguồn chịu tải thấp và dữ liệu nguồn cập nhật thường xuyên hơn nhịp đang đọc. Nếu yêu cầu vận hành cần mới hơn, giảm khoảng có thể là lựa chọn hợp lý sau khi ước lượng mức sử dụng tăng.

Cần kiểm tra dữ liệu mới thực sự đến sớm hơn và nguồn không phát sinh tác động đáng kể. Đồng thời xem chi phí dữ liệu và các metric được sinh thêm theo loại integration.

### Tình huống B: check đã gần hết ngân sách thời gian

Check thường xuyên chậm hoặc timeout, nguồn có áp lực kết nối. Giảm khoảng có thể tăng số lần đọc hoặc nhu cầu thực thi, không giải quyết nguyên nhân.

Ưu tiên kiểm tra thao tác đắt, dữ liệu không cần thiết, lỗi mạng, giới hạn nguồn và số instance trùng. Chỉ tăng timeout khi hiểu lý do nguồn cần thời gian đó và tác động tới freshness cùng tài nguyên.

Hai tình huống đều có biểu hiện “dữ liệu chậm”, nhưng hướng xử lý khác nhau vì bằng chứng về điểm nghẽn khác nhau.

## 14. Mẫu ngân sách thu thập

```text
Integration / nguồn / môi trường:
Câu hỏi vận hành:
Freshness cần đạt:

Số instance thực tế:
Đối tượng mà mỗi instance đo:
Số thao tác nguồn mỗi lần, theo ước lượng:
Khoảng thu thập mục tiêu:
Thời gian thực thi đại diện và khi chậm:
Timeout và phạm vi nó bao phủ:
Retry / backoff nếu có:

Tải trung bình và nguy cơ tải dồn:
Giới hạn hoặc điều kiện của nguồn:
Bằng chứng không thu trùng:

Phạm vi thử:
Tiêu chí đạt:
Điều kiện trả cấu hình:
Người phụ trách:
```

Mẫu này không phải schema cấu hình Datadog. Nó ghi lại giả định để người khác có thể đánh giá và kiểm chứng.

## 15. Bài tập thực hành tư duy

Một integration có 20 instance, mỗi lần thực hiện 3 thao tác, khoảng mục tiêu 30 giây. Khi nguồn chậm, mỗi instance giữ tài nguyên khoảng 15 giây. Nhóm dự định giảm khoảng còn 10 giây và tăng số instance lên 40 để “thu nhanh hơn”.

Hãy trả lời:

1. Theo mô hình đơn giản chưa có retry, tải thao tác trung bình ban đầu là bao nhiêu?
2. Với cấu hình dự định, tải trung bình thay đổi bao nhiêu lần?
3. Nhu cầu thực thi đồng thời trung bình theo mô hình `N × D / I` thay đổi thế nào nếu thời gian mỗi lần vẫn là 15 giây?
4. Những giả định nào khiến các con số đó chưa phải kết quả thực tế chắc chắn?
5. Vì sao cần kiểm tra trùng nguồn trước khi thêm instance?
6. Cần bằng chứng gì để xác định nguồn hay bộ thu thập là điểm nghẽn?
7. Bạn sẽ thử một thay đổi nhỏ nào trước và xác nhận bằng những chỉ số nào?

Bài làm đạt yêu cầu khi nhận ra cấu hình dự định tăng tải nhiều lần, không xem số instance như cách làm nguồn trả nhanh hơn và nêu được điều kiện kiểm tra trước khi áp dụng.

## 16. Tự kiểm tra

1. `min_collection_interval` khác nhịp dữ liệu xuất hiện thực tế như thế nào?
2. Vì sao timeout của một thao tác chưa chắc giới hạn toàn bộ lần check?
3. Đặt timeout nhỏ hơn khoảng thu thập có đủ để đảm bảo check hoàn thành trong khoảng không?
4. Vì sao polling nhanh hơn tốc độ cập nhật nguồn có thể không tăng freshness?
5. Công thức `N × k / I` có ích và bỏ qua những yếu tố nào?
6. Tăng mức song song có thể gây tác động gì nếu nguồn là điểm nghẽn?
7. Làm sao phân biệt nhiều instance cần thiết với thu trùng?
8. Vì sao bỏ chờ ở client chưa chắc dừng công việc trên server?
9. Sau thay đổi cần xem gì ngoài việc Agent còn chạy?

Hãy trả lời bằng nhu cầu dữ liệu, ngân sách thời gian, số nguồn thực tế và bằng chứng đo được. Kiểm soát ba yếu tố này giúp dữ liệu Datadog đủ mới cho vận hành mà vẫn giữ tải thu thập và chi phí trong phạm vi được thiết kế.
