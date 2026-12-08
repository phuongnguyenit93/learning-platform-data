# Độ lệch đồng hồ (clock skew), cảnh báo điều chỉnh và giới hạn suy luận thời gian

Trace phân tán ghi lại thời điểm bắt đầu và kết thúc của span ở nhiều tiến trình, máy chủ và service. Để đọc waterfall chính xác, các timestamp cần có quan hệ thời gian đáng tin cậy. Nếu đồng hồ của các node lệch nhau, span con có thể hiển thị bắt đầu trước span cha, lời gọi downstream có vẻ xảy ra trước request upstream hoặc thứ tự sự kiện trong trace trở nên khó hiểu. Hiện tượng này thường được gọi là **clock skew**.

Jaeger có thể nhận diện một số dấu hiệu bất thường trong quan hệ thời gian và, tùy phiên bản giao diện, áp dụng clock skew adjustment để biểu đồ dễ đọc hơn. Cảnh báo điều chỉnh là tín hiệu cần điều tra, không phải bằng chứng tuyệt đối rằng đồng hồ của một máy đang sai. Điều chỉnh trên giao diện cũng không đồng bộ lại node, không sửa nguồn timestamp và không thể khôi phục chính xác thứ tự thời gian thật trong mọi trường hợp.

## 1. Timestamp của span được tạo như thế nào?

Một span thường có ít nhất các thông tin thời gian sau:

- **Start time:** thời điểm span bắt đầu.
- **End time:** thời điểm span kết thúc.
- **Duration:** khoảng thời gian giữa thời điểm bắt đầu và kết thúc.

Trong mô hình OpenTelemetry, start time và end time được biểu diễn dưới dạng Unix epoch nanoseconds. Trace backend lưu các mốc thời gian này cùng trace ID, span ID, parent span ID, service và attributes. Jaeger UI dùng chúng để sắp xếp span và vẽ các thanh thời gian trong waterfall.

Về khái niệm:

\[
\text{duration} = \text{end time} - \text{start time}
\]

Thời điểm Unix epoch dựa trên đồng hồ lịch của hệ thống. Để đo thời lượng một thao tác trong cùng tiến trình, SDK có thể dùng nguồn thời gian đơn điệu (monotonic clock) khi khả dụng, vì nguồn này không bị thay đổi theo việc chỉnh đồng hồ hệ thống. Tuy nhiên, timestamp được truyền trong telemetry vẫn cần ánh xạ về thời gian epoch để các hệ thống có thể đặt span trên cùng một trục thời gian.

Hai khái niệm cần phân biệt:

| Loại đồng hồ | Đặc điểm | Dùng để |
|---|---|---|
| Wall clock / đồng hồ lịch | Biểu diễn thời gian hiện tại so với epoch; có thể được đồng bộ hoặc điều chỉnh | Gắn timestamp tuyệt đối cho span và log |
| Monotonic clock | Chỉ tiến theo thời gian chạy, không dùng để biểu diễn ngày giờ lịch | Đo khoảng thời gian trong cùng tiến trình mà không bị ảnh hưởng bởi thay đổi wall clock |

Không phải mọi instrumentation tự viết đều dùng monotonic clock đúng cách. Nếu ứng dụng tự đặt timestamp bằng đồng hồ lịch hoặc đồng hồ bị nhảy giữa lúc bắt đầu và kết thúc span, duration cũng có thể sai. Hãy dùng OpenTelemetry SDK và instrumentation được hỗ trợ thay vì tự tính timestamp nếu không có lý do đặc biệt.

## 2. Clock skew làm sai lệch waterfall ra sao?

Clock skew là chênh lệch giữa thời gian mà các máy hoặc tiến trình ghi nhận tại cùng một thời điểm thực. Ví dụ, node chạy `orders-api` nhanh hơn node chạy `inventory-api` 140 ms. Khi `orders-api` gọi `inventory-api`, server span của dịch vụ đích có thể được ghi với timestamp sớm hơn thời điểm thực.

Ví dụ minh họa:

```text
Thời gian thực ------------------------------------------------>

orders-api (client)       10:00:00.100 [--------------------]
inventory-api (server)    10:00:00.030       [----------]
                          ^
                          server span hiển thị bắt đầu sớm hơn
                          client span do đồng hồ node bị lệch
```

Trong ví dụ, đồng hồ của `inventory-api` chậm hơn khoảng 140 ms. Một server span thực tế bắt đầu sau khi request rời client có thể bị ghi nhận với thời gian sớm hơn client span. Jaeger UI có thể hiển thị child span nằm lệch sang trái so với parent span.

Các dấu hiệu thường gặp:

- Span con có timestamp bắt đầu trước span cha.
- Lời gọi server dường như hoàn tất trước khi client bắt đầu gọi.
- Waterfall có khoảng chồng lấn hoặc thứ tự thời gian khó giải thích.
- Quan hệ thời gian giữa các service thay đổi bất thường khi request đi qua node khác nhau.
- Duration của span trên cùng một máy vẫn hợp lý, nhưng vị trí tuyệt đối của span trên trục thời gian lệch so với service khác.

Clock skew không nhất thiết làm sai duration của mọi span. Nếu đồng hồ một máy chỉ lệch một lượng gần như cố định trong suốt span, phép trừ end time và start time trên cùng máy có thể vẫn cho duration hợp lý. Vấn đề chính thường nằm ở việc so sánh timestamp tuyệt đối giữa các máy. Nếu wall clock bị nhảy trong khi span đang chạy và instrumentation không dùng monotonic clock cho duration, duration cũng có thể bị sai hoặc âm.

## 3. Phân biệt clock skew với quan hệ span hợp lệ

Không phải mọi child span bắt đầu trước, kết thúc sau hoặc chồng lấn parent span đều là lỗi đồng hồ. Trước khi kết luận, cần hiểu ngữ nghĩa của span và luồng thực thi.

| Hiện tượng | Có thể là hành vi hợp lệ khi | Khi nào nên nghi clock skew |
|---|---|---|
| Child span chồng lấn parent span | Parent bao gồm thời gian chờ và xử lý của child | Child bắt đầu trước parent trên nhiều trace và cùng một cặp host/service |
| Child kết thúc sau parent | Công việc bất đồng bộ tiếp tục sau khi request cha hoàn tất hoặc span cha được kết thúc sớm | Nhiều child đồng bộ có timestamp vượt ra ngoài parent theo một độ lệch gần cố định |
| Hai span chạy song song | Các lời gọi downstream được thực hiện đồng thời | Thứ tự thời gian tuyệt đối trái với quan hệ gọi đã xác nhận và lặp lại ổn định |
| Span nằm ở trace khác | Công việc được nối bằng span link hoặc không truyền parent context | Trace context bị mất hoặc bị tạo mới ngoài dự kiến; đây là vấn đề propagation trước khi kết luận clock skew |
| Duration âm hoặc gần bằng không | Dữ liệu timestamp lỗi hoặc instrumentation không hợp lệ | Đồng hồ wall clock bị điều chỉnh trong lúc span chạy hoặc timestamp do ứng dụng tự tạo sai |

Span link thể hiện quan hệ giữa các span nhưng không khẳng định một span là con của span kia. Luồng message queue, scheduled job, fan-out/fan-in và xử lý bất đồng bộ có thể có quan hệ thời gian khác với một lời gọi HTTP đồng bộ. Không dùng quy tắc “mọi child phải nằm trọn trong parent” để tự động đánh giá tất cả trace.

Với HTTP client/server, client span thường bắt đầu trước server span vì request cần được gửi qua mạng. Server span thường kết thúc trước client span vì client còn phải nhận response và hoàn tất lời gọi. Nếu server span liên tục hiển thị bắt đầu trước client span một lượng đáng kể, đó là dấu hiệu cần kiểm tra clock skew hoặc propagation/instrumentation.

## 4. Cảnh báo clock skew adjustment trong Jaeger

Một số phiên bản Jaeger UI có cơ chế phát hiện quan hệ thời gian bất thường giữa span cha và span con. Khi điều kiện heuristic được thỏa mãn, giao diện có thể áp dụng **clock skew adjustment** và hiển thị cảnh báo hoặc chỉ báo rằng thời gian span đã được điều chỉnh để trình bày trace.

Điều chỉnh này nhằm làm waterfall dễ đọc hơn. Tùy phiên bản Jaeger, UI có thể dịch vị trí thời gian của span con dựa trên quan hệ với span cha và giữ cách biểu diễn duration phù hợp với thuật toán. Hãy xem cảnh báo và trạng thái điều chỉnh của đúng phiên bản UI đang dùng; cách hiển thị và khả năng bật/tắt có thể khác nhau.

Khi thấy cảnh báo:

1. Ghi lại trace ID và service/operation của span bị điều chỉnh.
2. Xem timestamp gốc, duration, span kind, parent ID và process/service metadata nếu giao diện cung cấp.
3. Xác định hai span thuộc cùng host hay khác host.
4. Kiểm tra offset đồng hồ trên các node tương ứng.
5. So sánh với log ứng dụng, metric và các trace khác trong cùng khoảng thời gian.
6. Xác minh xem bất thường có lặp lại trên cùng một cặp service/node hay chỉ xuất hiện ở một trace.

Không nên xem cảnh báo của UI như một cảnh báo NTP chính thức. Jaeger quan sát timestamp trong trace và suy ra khả năng lệch đồng hồ từ quan hệ span; nó không trực tiếp đo độ lệch giữa đồng hồ hệ điều hành của hai node.

## 5. Clock skew adjustment là heuristic, không phải đồng bộ đồng hồ

Clock skew adjustment của Jaeger có một số giới hạn quan trọng:

- **Dựa trên quan hệ span:** việc điều chỉnh thường dựa vào timestamp và quan hệ cha–con. Nếu quan hệ parent sai hoặc span context bị truyền sai, phép điều chỉnh cũng có thể dẫn đến cách trình bày sai.
- **Không biết offset thật:** từ một cặp timestamp, UI không thể luôn phân biệt clock skew với network delay, async execution, queueing hoặc instrumentation sai.
- **Không sửa nguồn dữ liệu:** điều chỉnh phục vụ hiển thị; không thay thế việc đồng bộ thời gian trên host và không nên được xem là bản sửa timestamp gốc trong storage.
- **Không bảo đảm áp dụng cho mọi span:** span không có parent rõ ràng, span link, trace bị thiếu span hoặc các quan hệ phức tạp có thể không đủ dữ liệu để suy ra hiệu chỉnh.
- **Không khôi phục thứ tự toàn cục:** sau điều chỉnh, không thể khẳng định mọi event trong trace đã được đặt đúng thứ tự thời gian thực.
- **Có thể che dấu vấn đề vận hành:** nếu chỉ dựa vào waterfall đã điều chỉnh, nhóm vận hành có thể bỏ qua node đang mất đồng bộ thời gian.

Do đó, dùng điều chỉnh để hỗ trợ đọc trace và khoanh vùng, nhưng luôn điều tra nguồn clock khi có cảnh báo lặp lại. Khi cần kết luận chính xác về thứ tự sự kiện giữa các host, phải kết hợp đồng bộ thời gian, log, metric và thông tin vận hành của node.

## 6. Cách xác định node nào có khả năng lệch đồng hồ

Một trace đơn lẻ thường không đủ để xác định host nào nhanh hoặc chậm. Hãy tìm mẫu lặp lại:

1. Thu thập nhiều trace có cùng đường gọi giữa hai service.
2. Xem client span và server span của cùng một request.
3. Ghi lại khoảng chênh giữa thời điểm bắt đầu hai span và xem độ chênh có gần như cố định không.
4. Kiểm tra service đích có chạy trên một nhóm node cụ thể hay không.
5. Đối chiếu offset đồng hồ của các node bằng công cụ đồng bộ thời gian.
6. Lặp lại sau khi khắc phục để xác nhận cảnh báo giảm hoặc biến mất.

Ví dụ, nếu mọi request đến `inventory-api` trên node `worker-3` đều có server span hiển thị sớm hơn client span khoảng 120–150 ms, trong khi request đến các replica khác bình thường, node hoặc môi trường chạy replica đó là nơi cần kiểm tra đầu tiên. Tuy nhiên, nếu độ chênh thay đổi theo tải, hãy xem cả queueing, network delay, retry và instrumentation.

Không suy ra chính xác offset chỉ bằng cách lấy hiệu timestamp client/server. Client span bao gồm thời gian gửi request, mạng, xử lý server, truyền response và scheduling. Chênh lệch timestamp còn chứa các thành phần này, không chỉ clock skew.

## 7. Đồng bộ thời gian trên Linux và Kubernetes

Các máy chạy service, Collector và storage nên đồng bộ với nguồn thời gian đáng tin cậy trong cùng hạ tầng. Trên Linux, các hệ thống thường dùng `chrony` hoặc `systemd-timesyncd`; môi trường yêu cầu độ chính xác cao có thể dùng PTP hoặc nguồn thời gian chuyên dụng theo tiêu chuẩn vận hành.

Một số lệnh kiểm tra trên Linux:

```bash
# Trạng thái đồng bộ thời gian hệ thống
timedatectl status

# Trạng thái nguồn thời gian nếu máy dùng chrony
chronyc tracking

# Các nguồn thời gian và trạng thái đồng bộ
chronyc sources -v
```

Các lệnh `chronyc` chỉ có khi máy cài và sử dụng chrony. Hãy kiểm tra `System clock synchronized`, nguồn thời gian đang được chọn, độ lệch ước tính và trạng thái reachability. Không chỉ kiểm tra một node; cần so sánh các node chạy những service có quan hệ trong trace.

Trong Kubernetes, container thông thường dùng clock của kernel trên node chứa Pod. Việc chạy nhiều Pod trên cùng node không tự tạo ra các đồng hồ độc lập. Nếu Pod ở các node khác nhau, cần bảo đảm đồng hồ node được đồng bộ. Kiểm tra:

- Node nào đang chạy Pod của từng service tại thời điểm trace được tạo.
- Daemon đồng bộ thời gian trên các node có hoạt động và truy cập được nguồn thời gian không.
- Node có bị suspend/resume, mất kết nối NTP hoặc thay đổi cấu hình thời gian không.
- Các workload có bị chuyển node đúng thời điểm sự cố không.
- Đồng hồ của control plane, worker node và hệ thống log/metric có lệch đáng kể không.

Không cài hoặc chạy NTP daemon riêng trong từng container như một cách sửa clock skew thông thường. Đồng bộ thời gian nên được quản lý ở cấp host/node theo chuẩn của nền tảng. Trong cluster managed, phối hợp với cơ chế đồng bộ thời gian do nhà cung cấp hạ tầng quản lý.

## 8. Kiểm tra Windows, VM và môi trường hỗn hợp

Nếu service hoặc hạ tầng chạy trên Windows, có thể xem trạng thái Windows Time bằng:

```powershell
w32tm /query /status
w32tm /query /source
```

Trong môi trường VM, cần kiểm tra cả dịch vụ đồng bộ thời gian của guest và cấu hình host/hypervisor. Nhiều cơ chế đồng bộ cùng lúc có thể làm đồng hồ bị điều chỉnh không nhất quán. Khi VM tạm dừng, snapshot hoặc resume, thời gian guest có thể cần được đồng bộ lại.

Trong môi trường hỗn hợp Linux/Windows/cloud, thống nhất nguồn thời gian, chính sách đồng bộ và giám sát offset. Múi giờ hiển thị khác nhau không tự tạo clock skew nếu timestamp được lưu đúng epoch. Ví dụ, một log hiển thị UTC và một log hiển thị UTC+7 có thể cùng chỉ một thời điểm; cần chuẩn hóa timezone trước khi so sánh.

## 9. Vì sao timezone khác nhau không đồng nghĩa clock skew?

Timezone là quy tắc chuyển đổi thời điểm epoch sang biểu diễn ngày giờ địa phương. Clock skew là chênh lệch giữa thời điểm mà các đồng hồ thực sự ghi nhận. Nếu hai host đồng bộ tốt nhưng một host hiển thị UTC còn host kia hiển thị UTC+7, timestamp epoch của chúng vẫn có thể tương ứng cùng một thời điểm.

Khi đối chiếu log và trace:

- Xác định log ghi timestamp theo UTC hay local timezone.
- Kiểm tra log có offset timezone rõ ràng hay không.
- Chuyển các mốc về cùng một chuẩn, thường là UTC, trước khi so sánh.
- Không cộng hoặc trừ thủ công 7 giờ vào timestamp OpenTelemetry epoch chỉ vì UI hiển thị khác timezone.
- Tách lỗi định dạng timezone khỏi lỗi đồng hồ hệ điều hành.

Nếu trace span có timestamp lệch so với log, kiểm tra timezone và định dạng log trước, sau đó mới kết luận node clock bị lệch.

## 10. Phân tích duration khi có clock skew

Clock skew ảnh hưởng đến suy luận thời gian theo nhiều mức:

| Phép suy luận | Độ tin cậy khi có clock skew | Cách xử lý |
|---|---|---|
| Duration của một span trong cùng tiến trình | Có thể vẫn đáng tin nếu SDK dùng monotonic clock và wall clock không nhảy bất thường | Xác nhận SDK/instrumentation và so sánh với metric latency cùng tiến trình |
| Thứ tự bắt đầu giữa hai span ở hai host | Có thể sai nếu đồng hồ host lệch | Kiểm tra offset node và quan hệ client/server |
| Khoảng thời gian giữa client span và server span | Có thể trộn clock skew với network/scheduling delay | Không dùng hiệu timestamp đơn giản làm số đo network latency |
| Tổng thời gian của trace root span | Thường hữu ích nếu root span bắt đầu và kết thúc trong cùng tiến trình với clock ổn định | Đối chiếu với request duration metric ở service đầu vào |
| Cộng duration của mọi span | Không phản ánh tổng thời gian request nếu có lồng nhau hoặc chạy song song | Đọc waterfall và quan hệ cha–con, không cộng máy móc |
| Thời gian giữa các event trên cùng span | Có thể hữu ích nếu timestamp được ghi bởi cùng clock ổn định | Kiểm tra instrumentation và thay đổi wall clock trong thời gian span |

Một root span của API gateway có thể cung cấp tổng thời gian request được đo tại gateway. Đây thường là cơ sở tốt hơn để so sánh latency tổng thể so với việc cộng duration của các span con trên nhiều host. Tuy nhiên, nếu root span bị ghi sai timestamp hoặc gateway clock không ổn định, số liệu này cũng cần được xác minh.

Không thể lấy duration của span cha trừ duration của các span con rồi gọi phần còn lại là network latency. Span con có thể chạy song song, chồng lấn, retry hoặc không bao phủ toàn bộ công việc; clock skew còn làm timestamp giữa host không đồng nhất.

## 11. Quy trình điều tra cảnh báo điều chỉnh thời gian

Khi Jaeger UI báo clock skew adjustment hoặc waterfall có span nằm trước parent, thực hiện theo thứ tự:

1. **Lưu bằng chứng:** ghi trace ID, timestamp, service, operation, span ID và parent span ID của các span liên quan.
2. **Xem dữ liệu gốc:** kiểm tra timestamp và duration của span nếu API hoặc export dữ liệu cho phép; ghi rõ UI đang hiển thị điều chỉnh hay không.
3. **Xác minh quan hệ:** kiểm tra span kind, parent-child, links, async execution và trace context propagation.
4. **Tìm mẫu lặp:** xem nhiều trace cùng cặp service và xác định độ lệch có ổn định hay không.
5. **Xác định node:** đối chiếu Pod với node tại thời điểm trace phát sinh.
6. **Kiểm tra đồng hồ:** dùng chrony, systemd-timesyncd, Windows Time hoặc công cụ của hạ tầng để đo offset.
7. **Khắc phục nguồn:** sửa cấu hình đồng bộ thời gian ở host/node và xác minh nguồn thời gian.
8. **Kiểm chứng:** tạo request mới, so sánh timestamp gốc, waterfall và trạng thái cảnh báo sau khi đồng bộ.

Nếu chỉ một trace có dấu hiệu bất thường, kiểm tra instrumentation và quan hệ span trước khi thay đổi cấu hình thời gian toàn cluster. Nếu nhiều trace lặp lại cùng độ lệch ở một node, ưu tiên điều tra node đó.

## 12. Những kết luận không nên rút ra chỉ từ waterfall

- Span con bắt đầu trước span cha không tự động chứng minh request được xử lý trước khi được gửi; có thể là clock skew hoặc parent context sai.
- Server span dài hơn client span không tự động chứng minh server chậm hơn toàn bộ request; hai timestamp có thể đến từ các clock khác nhau và span có thể được instrument không đồng nhất.
- Cảnh báo clock skew adjustment không cho biết chính xác node nào nhanh hoặc chậm bao nhiêu.
- Waterfall sau điều chỉnh không phải bản ghi thời gian đã được đồng bộ lại trong storage.
- Thứ tự hiển thị giữa các span không đủ để suy ra thứ tự thực của các event phân tán khi đồng hồ chưa đồng bộ.
- Một trace có timestamp hợp lý không chứng minh mọi node trong cluster đều đồng bộ; cần kiểm tra nhiều node và nhiều trace.
- Chênh lệch timezone trong log không phải bằng chứng clock skew nếu epoch và offset timezone được ghi đúng.

Trace là bằng chứng quan trọng về cấu trúc lời gọi và thời gian được instrumentation ghi nhận. Khi đồng hồ lệch, cần tách điều có thể quan sát trực tiếp khỏi phần chỉ là suy luận. Dùng span duration, parent-child, service metadata, log và số liệu đồng bộ thời gian cùng nhau để đưa ra kết luận.

## 13. Bài thực hành: tái hiện và xử lý clock skew

Thực hiện trong môi trường thử nghiệm có ít nhất hai service chạy trên hai node hoặc hai môi trường thời gian khác nhau. Không cố ý thay đổi đồng hồ trên production.

1. Gửi request từ `orders-api` đến `inventory-api` và xác nhận client/server span nằm trong cùng trace.
2. Ghi lại timestamp gốc, duration và quan hệ parent-child của hai span.
3. Kiểm tra trạng thái đồng bộ thời gian trên hai node bằng công cụ phù hợp.
4. Trong môi trường lab riêng, có thể dùng dữ liệu trace tổng hợp hoặc fixture timestamp lệch để quan sát cách waterfall biểu diễn child span bắt đầu trước parent; không cần chỉnh đồng hồ hệ thống thật.
5. Mở trace trong Jaeger UI và ghi nhận cảnh báo/điều chỉnh nếu phiên bản UI hỗ trợ.
6. So sánh dữ liệu hiển thị với timestamp gốc để hiểu phần nào là điều chỉnh trình bày.
7. Đồng bộ thời gian của node trong lab, gửi lại request và so sánh trace mới.
8. Ghi lại giới hạn: Jaeger UI không thể xác định offset thật chỉ từ một quan hệ span.

Kết quả đạt yêu cầu khi giải thích được clock skew làm sai lệch thứ tự timestamp giữa host như thế nào, phân biệt được với async execution và timezone, hiểu cảnh báo điều chỉnh của Jaeger là heuristic, và biết kiểm tra đồng bộ thời gian tại node để khắc phục nguyên nhân.

## 14. Checklist đọc trace khi nghi clock skew

- [ ] Đã xác định span nào có timestamp bất thường và parent/child của chúng.
- [ ] Đã kiểm tra span kind, links và khả năng xử lý bất đồng bộ.
- [ ] Đã phân biệt timestamp epoch với timezone hiển thị.
- [ ] Đã xem timestamp gốc và trạng thái clock skew adjustment trong Jaeger UI nếu có.
- [ ] Đã so sánh nhiều trace của cùng cặp service/node.
- [ ] Đã ánh xạ Pod về node tại thời điểm trace phát sinh.
- [ ] Đã kiểm tra NTP/chrony/PTP hoặc Windows Time trên host tương ứng.
- [ ] Đã kiểm tra wall clock có bị step/jump hoặc VM suspend/resume không.
- [ ] Đã tránh suy ra network latency từ hiệu timestamp giữa hai host chưa đồng bộ.
- [ ] Đã xác minh lại bằng trace mới sau khi sửa nguồn đồng hồ.

Clock skew có thể làm waterfall của Jaeger khó đọc và dẫn đến kết luận sai về thứ tự xử lý, nhưng cảnh báo điều chỉnh chỉ là gợi ý từ dữ liệu span. Cần đồng bộ thời gian ở các node, xác minh instrumentation và hiểu ngữ nghĩa parent-child trước khi suy luận về latency. Dùng clock skew adjustment để hỗ trợ quan sát, còn kết luận vận hành phải dựa trên timestamp gốc cùng bằng chứng từ hệ thống thời gian, log và metric.
