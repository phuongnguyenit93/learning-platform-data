# Continuous Profiler bổ sung gì cho APM và metrics

## 1. Mục tiêu học tập

Khi một dịch vụ chậm, biểu đồ CPU có thể cho biết tài nguyên đang bị sử dụng nhiều, còn APM có thể chỉ ra request và dependency nào kéo dài. Tuy nhiên, vẫn còn một câu hỏi quan trọng: bên trong tiến trình, đoạn code nào đang tiêu thụ tài nguyên và theo đường gọi nào?

Continuous Profiler bổ sung góc nhìn đó bằng cách thu thập dữ liệu profiling trong quá trình ứng dụng vận hành. Tùy runtime, profiler và cấu hình được hỗ trợ, dữ liệu có thể phản ánh hoạt động CPU, cấp phát bộ nhớ, chờ hoặc tranh chấp tài nguyên. Nó giúp đi từ hiện tượng ở cấp dịch vụ đến giả thuyết có thể kiểm chứng ở cấp code.

Sau bài này, bạn có thể:

- Phân biệt câu hỏi mà metrics, APM traces, logs và profiles trả lời.
- Giải thích profiling liên tục và vì sao lấy mẫu không phải ghi lại mọi lần thực thi.
- Đọc flame graph theo loại tài nguyên, phạm vi dữ liệu và trọng số được chọn.
- Phân biệt CPU time với thời gian trôi qua, cấp phát với bộ nhớ còn được giữ lại.
- Kết hợp các tín hiệu trong Datadog để điều tra latency, mức sử dụng tài nguyên và thay đổi sau triển khai.
- Đánh giá một tối ưu bằng workload, kết quả nghiệp vụ và tài nguyên, đồng thời kiểm soát overhead cùng dữ liệu thu thập.

Bài này tập trung vào vai trò của Continuous Profiler trong quan sát hệ thống. Các loại profile, khả năng liên kết với traces và yêu cầu tương thích cần được kiểm tra theo ngôn ngữ, runtime, phiên bản tracer/profiler và môi trường thực tế.

## 2. Một triệu chứng, nhiều lớp câu hỏi

Giả sử P95 latency của dịch vụ thanh toán tăng từ 250 ms lên 900 ms. Một vài thông tin có thể xuất hiện cùng lúc:

```text
Metrics: CPU tăng, throughput gần như giữ nguyên.
APM: thời gian xử lý trong ứng dụng tăng, database span không tăng tương ứng.
Logs: không có lỗi rõ ràng, nhiều request vẫn thành công.
Profile: một đường gọi xử lý JSON chiếm tỷ trọng CPU cao trong khoảng thời gian đó.
```

Mỗi tín hiệu đóng góp một phần. Profile làm cho giả thuyết về xử lý JSON đáng điều tra hơn, nhưng chưa chứng minh mọi request chậm đều do JSON. Bạn vẫn phải kiểm tra phiên bản, workload, phạm vi profile, loại tài nguyên và đường xử lý thực tế.

Nếu CPU không tăng mà pool kết nối đã đầy, một CPU profile ít mẫu cũng không phủ nhận vấn đề. Khi phần lớn thời gian là chờ, cần các tín hiệu phù hợp với thời gian chờ và trạng thái tài nguyên.

Giá trị của profiler nằm ở việc bổ sung bằng chứng, giúp lựa chọn bước kiểm tra tiếp theo có cơ sở.

## 3. Metrics, traces, logs và profiles nhìn hệ thống khác nhau

| Tín hiệu | Đơn vị nhìn chính | Câu hỏi thường trả lời | Giới hạn cần nhớ |
|---|---|---|---|
| Metrics | Giá trị hoặc phân bố theo thời gian và tag | Mức tải, lỗi, latency, tài nguyên thay đổi thế nào? | Thường không chỉ ra đầy đủ đường gọi trong code |
| APM traces | Các hoạt động liên quan trong một lần xử lý | Request đi qua đâu, dependency nào chậm, các bước liên hệ thế nào? | Không tự mô tả toàn bộ stack và tài nguyên của mọi dòng code |
| Logs | Sự kiện do ứng dụng hoặc hệ thống ghi | Điều gì xảy ra, với trạng thái hoặc thông báo nào? | Phụ thuộc nội dung và điểm ghi log |
| Profiles | Hoạt động tài nguyên gắn với stack hoặc sự kiện profiling | Code nào tiêu thụ CPU, cấp phát hoặc chờ theo loại profile? | Phạm vi và độ chi tiết phụ thuộc cách thu thập và lấy mẫu |

Một metric CPU cao không cho biết nguyên nhân là serialize, mã hóa, nén, GC hay tác vụ nền. Một trace dài không khẳng định toàn bộ thời gian là CPU. Một log ghi “processing started” không đo đầy đủ khoảng thời gian và tài nguyên của công việc.

Profile có thể cho thấy stack gọi dẫn đến phần code đang tiêu thụ tài nguyên. Sau đó traces giúp kiểm tra hoạt động đó có nằm trong đường quan trọng của request hay không, còn metrics giúp xác nhận quy mô và tác động ở cấp dịch vụ.

## 4. Continuous profiling có nghĩa gì?

Profiling là thu thập thông tin về hành vi thực thi của chương trình. Continuous profiling áp dụng việc thu thập trong một khoảng vận hành kéo dài hoặc lặp lại thường xuyên, giúp xem lại những gì xảy ra khi triệu chứng xuất hiện.

“Liên tục” không có nghĩa ghi lại mọi lệnh CPU, mọi lần gọi hàm hoặc toàn bộ bộ nhớ tại từng thời điểm. Một profiler thường dùng lấy mẫu, sự kiện runtime hoặc kết hợp nhiều cơ chế. Dữ liệu được thu gom theo khoảng thời gian và gửi tới hệ thống phân tích theo thiết kế sản phẩm.

Điều này khác với việc chỉ khởi động công cụ profiling sau khi sự cố đã biến mất. Có dữ liệu từ trước giúp đặt câu hỏi: phiên bản nào bắt đầu tiêu thụ thêm CPU, stack nào xuất hiện trong đợt tải cao, tác vụ nền nào trùng với thời gian latency tăng?

```mermaid
flowchart LR
    A[Ứng dụng đang chạy] --> B[Profiler thu thập dữ liệu]
    B --> C[Profile theo khoảng thời gian]
    C --> D[Lọc service env version và tài nguyên]
    D --> E[Phân tích stack hoặc flame graph]
    E --> F[Đối chiếu metrics traces logs]
    F --> G[Giả thuyết và phép kiểm chứng]
```

Sơ đồ mô tả quy trình khái niệm. Đường vận chuyển dữ liệu, thời gian thu gom, độ trễ hiển thị và các thành phần cần cài đặt phụ thuộc cấu hình Datadog được sử dụng. Không suy ra profile phải xuất hiện tức thì sau mỗi request.

## 5. Lấy mẫu tạo bằng chứng thống kê

Một CPU profiler lấy mẫu có thể quan sát stack ở các thời điểm trong quá trình thực thi và gom trọng số theo đường gọi. Một hàm chạy lâu hoặc tiêu thụ nhiều CPU có cơ hội xuất hiện trong mẫu nhiều hơn, tùy cơ chế thu thập.

Những giới hạn cần hiểu:

- Một hàm có thể chạy nhưng không xuất hiện trong mẫu của khoảng thời gian ngắn.
- Số mẫu không phải số lần hàm được gọi.
- Hàm rất ngắn nhưng được gọi nhiều lần có thể góp tài nguyên đáng kể dù từng lần rất nhỏ.
- Các runtime, trạng thái thread và cơ chế sampling có thể ảnh hưởng mức độ đại diện của dữ liệu.
- Dữ liệu được hiển thị còn phụ thuộc phạm vi đã lọc, loại profile và trọng số đang chọn.

Nếu profile có 10.000 đơn vị trọng số CPU được chọn và một nhánh chiếm 4.000 đơn vị, nhánh đó chiếm 40% trọng số trong tập dữ liệu ấy. Chưa thể đổi con số đó thành 40% latency của mọi request hoặc 40 ms cho mỗi lần gọi.

Muốn so sánh, cần đủ dữ liệu và workload đại diện. Một profile ngắn chụp lúc ứng dụng đang khởi động không tương đương profile sau warm-up dưới tải ổn định. JIT, cache, khởi tạo kết nối và tác vụ nền đều có thể làm hình dạng profile thay đổi.

## 6. CPU time khác thời gian trôi qua

Thời gian trôi qua là khoảng từ lúc hoạt động bắt đầu đến lúc kết thúc. CPU time phản ánh thời gian xử lý trên CPU theo phạm vi đo. Khi nhiều thread chạy trên nhiều core, tổng CPU time của tiến trình có thể lớn hơn thời gian trôi qua của khoảng quan sát.

Ví dụ một request kéo dài 1 giây:

```text
80 ms    tính toán và chuẩn bị dữ liệu
700 ms   chờ tài nguyên hoặc I/O
120 ms   xử lý phản hồi
100 ms   các phần khác và điều phối
```

Đây là một cách phân rã minh họa. Trong hệ thống thật, các hoạt động có thể chồng lấn và cần dữ liệu để xác định ranh giới. Không nên dùng một CPU profile để gán toàn bộ 1 giây cho code tính toán.

Một trường hợp khác: hai worker chạy song song, mỗi worker dùng khoảng 400 ms CPU. Tổng CPU cho hai worker có thể gần 800 ms, trong khi phần thời gian trôi qua bao chúng chỉ khoảng hơn 400 ms. Cộng các duration từ nhiều nhánh mà bỏ qua concurrency sẽ dẫn đến kết luận sai.

| Hiện tượng | Góc nhìn cần ưu tiên |
|---|---|
| CPU tăng cùng throughput ổn định | CPU metrics và CPU profile, sau đó đối chiếu traces |
| Latency tăng nhưng CPU thấp | Queue, connection pool, I/O, locks và profile về chờ nếu được hỗ trợ |
| CPU tăng sau deploy | So sánh version, workload, background work và các stack tiêu thụ CPU |
| Thời gian request giảm nhưng CPU tăng | Kiểm tra concurrency, throughput và tài nguyên trên mỗi đơn vị công việc |

Một loại wall-time hoặc elapsed-time profile, nếu môi trường hỗ trợ, có thể giúp xem stack trong phạm vi thời gian trôi qua rộng hơn CPU đang chạy. Nhưng phải đọc đúng định nghĩa của loại profile đó: không mặc định nó là phép phân rã hoàn hảo toàn bộ request latency hay mọi trạng thái chờ.

## 7. Các nhóm tài nguyên mà profiling có thể làm rõ

| Nhóm profile hoặc dữ liệu | Câu hỏi điều tra | Điều không nên suy ra ngay |
|---|---|---|
| CPU | Đường gọi nào đang tiêu thụ khả năng xử lý? | Nhánh rộng nhất là nguyên nhân duy nhất của P95 latency |
| Allocation | Code nào tạo nhiều đối tượng hoặc bytes? | Các đối tượng đó còn sống lâu hoặc là memory leak |
| Live/retained memory, nếu có | Bộ nhớ đang còn được giữ có liên quan đến đâu? | Một ảnh quan sát đơn lẻ đủ chứng minh leak |
| Lock/contention, nếu có | Tài nguyên đồng bộ nào gây chờ? | Thay mọi khóa bằng cơ chế khác sẽ cải thiện hệ thống |
| Wall time hoặc thời gian chờ, nếu có | Stack và hoạt động nào gắn với elapsed time? | Mọi phần thời gian đều được phân loại đầy đủ |

Không phải mọi runtime đều có các loại dữ liệu giống nhau. Một tính năng xuất hiện ở một ngôn ngữ hoặc phiên bản không bảo đảm tồn tại với ứng dụng khác. Bước đầu là xác nhận ứng dụng của mình đang gửi loại profile nào, đơn vị nào và phạm vi nào.

Profiler cũng không thay thế mọi công cụ chuyên dụng. Thread dump, heap analysis, database monitoring hoặc dữ liệu hệ điều hành vẫn có thể cần thiết, tùy câu hỏi. Chọn công cụ theo loại bằng chứng còn thiếu.

## 8. Allocation không đồng nghĩa memory leak

Một ứng dụng có thể tạo nhiều đối tượng ngắn hạn và giải phóng chúng nhanh. Allocation profile giúp tìm đường gọi tạo đối tượng, từ đó điều tra áp lực GC hoặc chi phí cấp phát. Nó không tự cho biết toàn bộ lượng bộ nhớ đó vẫn đang được giữ.

Ví dụ cùng một endpoint liên tục tạo chuỗi tạm để định dạng dữ liệu. Allocation rate cao có thể đi kèm GC nhiều và CPU tăng, trong khi heap sau các chu kỳ thu gom vẫn ổn định. Đây là vấn đề hiệu quả xử lý có thể đáng tối ưu, nhưng chưa đủ gọi là rò rỉ bộ nhớ.

Ngược lại, một cache giữ đối tượng qua thời gian có thể làm live heap tăng dù tốc độ cấp phát không phải nhánh lớn nhất. Cần xem vòng đời đối tượng, giới hạn cache, tải, chu kỳ GC và dữ liệu giữ tham chiếu phù hợp.

Quy trình hợp lý là:

1. Metrics xác định xu hướng bộ nhớ và GC trong khoảng đủ dài.
2. Profile phù hợp chỉ ra đường cấp phát hoặc dữ liệu bộ nhớ có thể liên quan.
3. Đối chiếu workload, thay đổi cấu hình và vòng đời dữ liệu.
4. Dùng phép kiểm chứng hoặc công cụ bộ nhớ cần thiết để phân biệt churn với retention bất thường.

Không giảm allocation bằng mọi giá nếu thay đổi làm code khó kiểm soát hoặc giữ dữ liệu lâu hơn. Mục tiêu cuối là hiệu quả và độ ổn định của ứng dụng, không phải chỉ làm một con số trong profile nhỏ đi.

## 9. Đọc flame graph đúng trục

Flame graph thường gom các stack có quan hệ gọi hàm và thể hiện phần trọng số tương ứng bằng chiều rộng. Với flame graph tổng hợp điển hình, trục ngang biểu diễn phần tài nguyên hoặc trọng số được chọn; nó không phải timeline của một request. Trục dọc thể hiện các tầng trong stack, không phải mức độ nghiêm trọng.

```text
                      [ parseRules ] [ validate ]
          [ buildQuote                  ] [ serialize ]
[ handleRequest                                               ]
[ framework / runtime / entry                                 ]
```

Đây là minh họa quan hệ, không phải số đo thực tế. Cách sắp xếp, chiều stack và thao tác giao diện có thể khác theo chế độ xem. Luôn kiểm tra nhãn, loại profile và đơn vị trên màn hình đang dùng.

Các khái niệm hữu ích:

- **Inclusive weight**: trọng số gắn với một frame cùng các phần con theo cách tổng hợp của công cụ.
- **Self weight**: phần trọng số được quy cho chính frame, không gồm phần con theo cách tính đó.
- **Call path**: cùng tên phương thức có thể xuất hiện dưới các caller khác nhau và mang ý nghĩa khác nhau.
- **Selected total**: mẫu số sau khi chọn khoảng thời gian, tiến trình, tag, thread hoặc bộ lọc khác.

Một frame framework rộng có thể vì nó là tổ tiên của nhiều công việc. Hãy đi xuống các nhánh con và xem self weight trước khi quyết định phải sửa framework. Một phương thức nhỏ nằm ở nhiều call path cũng có thể đáng điều tra khi tổng hợp theo tên, nhưng cần quay lại đường gọi để hiểu ngữ cảnh.

Flame graph không nói các nhánh bên trái chạy trước các nhánh bên phải. Cũng không được cộng phần trăm của một frame cha với phần trăm của con như hai khoản chi phí độc lập: chúng có thể chứa cùng trọng số.

## 10. Chọn đúng phạm vi trước khi chọn đoạn code

Một profile của nhiều tiến trình và nhiều endpoint có thể làm mờ vấn đề của một nhóm request nhỏ. Trước khi phân tích, ghi rõ:

```text
service: dịch vụ nào?
env: môi trường nào?
version: bản triển khai nào?
time range: khoảng nào và múi giờ nào?
profile type: CPU, allocation hoặc loại nào?
unit: mẫu, thời gian, bytes hay đơn vị nào?
workload: request, batch, warm-up hoặc nền?
filters: đã lọc và loại dữ liệu nào?
```

Nếu mục tiêu là so sánh hai version, tránh vô tình gom cả hai vào một profile rồi quy toàn bộ nhánh nóng cho version mới. Nếu chỉ một instance có bất thường, hãy kiểm tra cấp instance trước khi kết luận toàn bộ service giống nhau.

Một profile theo tiến trình có thể chứa HTTP handlers, scheduler, GC, cache refresh, consumer và công việc nền. Chúng cùng cạnh tranh tài nguyên nhưng không nhất thiết thuộc một request. APM integration hoặc nhãn hỗ trợ có thể giúp thu hẹp phạm vi; khả năng cụ thể phải được xác nhận ở runtime đang dùng.

Lọc làm tăng độ liên quan nhưng có thể giảm lượng dữ liệu. Một nhánh biến mất sau bộ lọc quá hẹp có thể do không còn đủ mẫu, không phải do code đó chưa bao giờ chạy.

## 11. Liên kết profile với APM có ích gì?

APM giúp xác định một request, endpoint hoặc service đang chậm. Profile giúp hỏi sâu hơn về code và tài nguyên trong phạm vi có liên quan. Khi tổ hợp runtime và cấu hình hỗ trợ liên kết, việc đi từ trace sang dữ liệu profiling có thể rút ngắn bước tìm khoảng thời gian và workload cần xem.

Tuy nhiên, đừng hiểu một nút liên kết trong giao diện là bản ghi đầy đủ mọi stack của đúng request đó. Cần biết profile được thu theo cửa sổ nào, mức liên kết nào và dữ liệu đã được lấy mẫu ra sao. Hai dữ liệu cùng thời gian chỉ tạo quan hệ thời gian; mức độ quy thuộc cho request cần theo khả năng tích hợp thực tế.

Một trình tự điều tra:

1. Dùng APM chọn endpoint và khoảng thời gian latency bất thường.
2. Xem dependency spans để xác định phần chờ ngoài ứng dụng và phần xử lý bên trong.
3. Chuyển sang profile phù hợp, giữ service, env, version và khoảng thời gian liên quan.
4. Tìm stack có trọng số đáng kể, đối chiếu với code trên đường xử lý được quan tâm.
5. Kiểm tra metrics và logs để xác nhận quy mô, trạng thái hệ thống và các thay đổi đồng thời.

Nếu không có liên kết trực tiếp, vẫn có thể đối chiếu bằng định danh dịch vụ và thời gian, nhưng cần thận trọng hơn về quy thuộc. Không tự gán toàn bộ CPU của tiến trình cho một trace chỉ vì trace đó diễn ra trong cùng phút.

## 12. Quy trình từ triệu chứng đến giả thuyết

```mermaid
flowchart TD
    A[Phát hiện latency lỗi hoặc tài nguyên bất thường] --> B[Metrics xác định phạm vi và thời điểm]
    B --> C[APM xác định request và dependency]
    C --> D{Cần hiểu phần xử lý trong tiến trình?}
    D -->|Có| E[Chọn loại profile phù hợp]
    E --> F[Đọc stack và trọng số đúng phạm vi]
    F --> G[Giả thuyết về code hoặc tài nguyên]
    G --> H[Kiểm chứng dưới workload đại diện]
    H --> I[Đánh giá latency lỗi throughput và tài nguyên]
    D -->|Chưa đủ dữ liệu| J[Bổ sung logs metrics hoặc công cụ phù hợp]
    J --> C
```

Đừng bắt đầu bằng một nhánh flame graph nổi bật rồi tìm lý do tối ưu bằng mọi cách. Bắt đầu từ mục tiêu cụ thể: giảm CPU cho cùng throughput, giảm allocation gây áp lực GC, hay giảm latency của một endpoint quan trọng.

Mỗi giả thuyết nên có dạng có thể bác bỏ. Ví dụ: “Sau deploy, đường tính thuế gọi lại bộ phân tích quy tắc nhiều lần trên mỗi request, làm CPU trên mỗi đơn vị công việc tăng.” Bạn có thể kiểm tra bằng code path, dữ liệu workload, profile trước/sau và kết quả khi loại bỏ việc xử lý lặp.

## 13. Tình huống 1: CPU cao và phần xử lý ứng dụng dài

Dịch vụ tính báo giá có throughput gần như ổn định. Sau một bản triển khai, CPU tăng, P95 latency tăng và APM cho thấy phần thời gian trong ứng dụng dài hơn. Database và HTTP dependency spans chưa có thay đổi tương ứng.

CPU profile của đúng version và thời gian đó cho thấy một đường gọi phân tích biểu thức chiếm tỷ trọng lớn. Phân tích code phát hiện quy tắc được parse lại cho mỗi dòng sản phẩm thay vì tái sử dụng kết quả phù hợp với vòng đời dữ liệu.

Các bước kiểm chứng:

- Xác nhận workload trước và sau có số dòng sản phẩm cùng phân bố tương đương.
- Phân biệt code parse với code đánh giá quy tắc; chúng có thể cùng nằm dưới một caller.
- Thử thay đổi trong môi trường kiểm soát, giữ kết quả nghiệp vụ đúng.
- So sánh CPU trên mỗi đơn vị công việc, latency, lỗi và bộ nhớ.
- Kiểm tra việc tái sử dụng không làm dữ liệu cũ hoặc cache tăng không giới hạn.

Nếu profile sau thay đổi có phần trăm parse giảm nhưng tổng CPU tăng mạnh do workload khác, chưa thể kết luận hiệu quả tổng thể. Cần xem giá trị tuyệt đối và mẫu số của phép so sánh.

## 14. Tình huống 2: latency cao nhưng CPU thấp

Một API có P95 tăng trong khi CPU tiến trình không cao. CPU profile không thấy nhánh ứng dụng nào chiếm nhiều tài nguyên. APM cho thấy request có khoảng kéo dài trước khi query bắt đầu; metrics connection pool có nhiều request chờ.

Giả thuyết là thời gian chờ tài nguyên, không phải một hàm đang tính toán quá lâu. Bằng chứng tiếp theo có thể gồm:

- Thời gian lấy connection và số waiter.
- Số connection active, idle và giới hạn.
- Khoảng giữ connection trong transaction.
- Dependency chậm khiến tài nguyên không được trả về kịp.
- Stack hoặc profile về chờ/locks nếu môi trường hỗ trợ.

CPU profile vẫn có ích: nó giúp tránh giả định mọi latency tăng đều do code tốn CPU. Nhưng dữ liệu CPU ít không chứng minh dịch vụ khỏe. Người dùng có thể đang chờ rất lâu trong khi phần lớn thread không chạy trên CPU.

Không tăng pool chỉ vì waiter cao. Cần xem giới hạn downstream và nguyên nhân giữ tài nguyên. Profiler là một nguồn bằng chứng trong quá trình này, không phải công cụ tự đưa ra cấu hình tối ưu.

## 15. Tình huống 3: allocation tăng và GC dày hơn

Sau khi bổ sung log chi tiết, dịch vụ có allocation rate tăng và GC diễn ra thường xuyên hơn. APM ghi nhận latency dao động, còn CPU profile có thêm công việc xử lý chuỗi và GC. Allocation profile chỉ ra đường tạo chuỗi lớn trong code xây dựng thông điệp log.

Câu hỏi tiếp theo không chỉ là “phương thức nào tạo nhiều bytes” mà còn là:

- Có tạo thông điệp dù mức log đó không được ghi không?
- Có đưa dữ liệu lớn hoặc nhạy cảm vào log không?
- Có serialize cùng dữ liệu nhiều lần không?
- Thay đổi cách ghi có giữ đủ thông tin điều tra không?
- Heap sau GC có trở về mức ổn định không?

Một tối ưu hợp lý cần giảm công việc dư thừa và giữ khả năng quan sát cần thiết. Sau thay đổi, kiểm tra cả lượng logs, độ đầy đủ thông tin, CPU, allocation, GC và kết quả người dùng. Đừng gọi tình huống này là memory leak nếu chưa có bằng chứng dữ liệu bị giữ bất thường.

## 16. So sánh trước và sau cần cùng đơn vị công việc

Giả sử có hai khoảng vận hành ổn định:

| Khoảng | CPU trung bình của phạm vi đo | Throughput hoàn tất | Tỷ lệ đơn giản CPU/throughput |
|---|---:|---:|---:|
| A | 2 CPU-seconds mỗi giây | 100 request/giây | 20 ms CPU/request |
| B | 2,4 CPU-seconds mỗi giây | 160 request/giây | 15 ms CPU/request |

CPU tổng tăng nhưng tỷ lệ tài nguyên trên request giảm. Đây là một chỉ báo hiệu quả tổng hợp, không phải phép đo chính xác CPU cho từng request: CPU có thể gồm công việc nền, loại request khác nhau, retry và công việc chưa hoàn tất trong cửa sổ.

Muốn so sánh đáng tin hơn, cần:

- Cùng phạm vi service/instance và cách đo CPU.
- Workload có phân bố endpoint, kích thước dữ liệu và tỷ lệ cache tương đương.
- Khoảng thời gian đủ dài, không chỉ gồm warm-up hoặc một batch bất thường.
- Cùng cách xem loại profile, trọng số và bộ lọc.
- Có latency, lỗi, throughput cùng chỉ số nghiệp vụ để phát hiện đánh đổi.

Một thay đổi giảm CPU vì bỏ qua kiểm tra bắt buộc hoặc làm tăng lỗi không đạt mục tiêu. Một thay đổi giảm CPU nhưng tăng bộ nhớ đến mức mất ổn định cũng cần được đánh giá lại.

## 17. Từ profile đến thay đổi code có kiểm soát

Một frame nóng là điểm xuất phát. Trước khi sửa, xác định vì sao nó nóng:

```text
Nó chạy nhiều lần hơn dự kiến?
Mỗi lần xử lý nhiều dữ liệu hơn?
Thuật toán có chi phí tăng nhanh theo kích thước đầu vào?
Có lặp serialize, parse, copy hoặc chuyển đổi dữ liệu?
Có công việc nền cạnh tranh cùng tài nguyên?
Có thay đổi JIT, cache, thư viện hoặc cấu hình?
```

Cùng một phương thức có thể cần thiết và hợp lý trong workload hiện tại. Nếu một bước chiếm 70% CPU nhưng không thể giảm đáng kể mà không thay đổi nghiệp vụ, có thể việc quan trọng hơn là kiểm soát tải hoặc phân bổ tài nguyên. Profile giúp lượng hóa khu vực cần hiểu, không khẳng định mọi hotspot đều là lỗi.

Sau khi có giả thuyết, chọn thay đổi nhỏ có tác động dự đoán được. Kiểm tra tính đúng đắn trước, sau đó đo dưới workload phù hợp. Dùng cùng các bộ lọc để xem profile thay đổi ở đâu; nếu xuất hiện bottleneck mới, đánh giá toàn bộ mục tiêu thay vì chỉ điểm cũ.

Không cần chạy một tối ưu vi mô chỉ vì tên phương thức trông quen. Sự khác biệt trong benchmark nhỏ có thể không ảnh hưởng đáng kể đến đường xử lý thực tế khi phần lớn latency là I/O hoặc chờ hàng đợi.

## 18. Overhead phải được đo trong môi trường thực tế

Thu thập profile cần tài nguyên. Mức ảnh hưởng phụ thuộc runtime, loại dữ liệu, cấu hình, tần suất, stack, workload và môi trường. Không dùng một tỷ lệ overhead cố định để đại diện mọi ứng dụng.

Khi triển khai hoặc thay đổi cấu hình profiling, theo dõi:

| Nhóm | Dữ liệu cần đối chiếu |
|---|---|
| Người dùng | Latency, lỗi, timeout và kết quả nghiệp vụ |
| Hiệu suất | Throughput, CPU, bộ nhớ và GC |
| Vận hành | Khởi động JVM, ổn định tiến trình, giới hạn container |
| Telemetry | Profile nhận được, độ trễ hiển thị, lỗi gửi và lượng dữ liệu |
| Tài nguyên phụ | Network, buffering hoặc storage nếu cơ chế triển khai sử dụng |

Chọn workload đại diện, có baseline và so sánh khoảng đủ dài. Nếu hai lần chạy khác nhau về tải hoặc dữ liệu, phần chênh lệch không thể tự động quy cho profiler.

Có phương án điều chỉnh hoặc tắt theo cơ chế được hỗ trợ khi cần. Một số thay đổi có thể cần restart; phải xác định theo cấu hình thực tế. Việc tắt profiling cũng làm giảm bằng chứng cho khoảng thời gian tiếp theo, nên ghi nhận thay đổi để người điều tra hiểu dữ liệu thiếu ở đâu.

## 19. Định danh, dữ liệu và chi phí

`service`, `env`, `version` nhất quán giúp đối chiếu profiles với metrics và traces. Chúng cần phản ánh đúng ứng dụng triển khai; nếu version sai, phép so sánh trước/sau có thể gán nhầm dữ liệu.

Stack có thể chứa tên lớp, phương thức, thư viện và thông tin cấu trúc code. Các metadata hoặc nhãn bổ sung cũng có thể mang dữ liệu ứng dụng. Xác định dữ liệu thực sự được thu trong môi trường của mình, cùng quyền truy cập và thời gian lưu phù hợp với nhu cầu vận hành.

Không tự thêm token, body, user ID hoặc dữ liệu nghiệp vụ nhạy cảm vào nhãn chỉ để tìm profile dễ hơn. Nên chọn định danh ổn định, tập giá trị hữu hạn và đủ để lọc workload. Một mã request biến thiên liên tục không phải tag thích hợp cho mọi metric đi kèm.

Chi phí sản phẩm không thể suy ra chỉ từ số mẫu hoặc độ rộng một nhánh. Cần đối chiếu cách tính của sản phẩm và lượng sử dụng đang áp dụng cho tổ chức. Về kỹ thuật, theo dõi cả lượng thu thập, số workload được bật và giá trị điều tra nhận lại.

Không cần bật mọi loại dữ liệu trên mọi ứng dụng ngay từ đầu. Chọn phạm vi phù hợp, xác nhận dữ liệu có ích và ảnh hưởng được chấp nhận, sau đó mở rộng theo nhu cầu. Khi giảm thu thập, ghi rõ câu hỏi nào sẽ khó trả lời hơn.

## 20. Bài thực hành: kết nối ba góc nhìn

Dùng một ứng dụng thử nghiệm và dữ liệu giả. Chọn một endpoint có các bước xử lý trong tiến trình cùng một dependency. Đặt giới hạn tải và thời lượng để tránh ảnh hưởng môi trường dùng chung.

Thực hiện ba kịch bản nhỏ:

1. **Tăng tính toán:** thêm một khối xử lý CPU có giới hạn trong lab. Kiểm tra CPU metrics, thời gian xử lý trên trace và stack của CPU profile.
2. **Tăng thời gian chờ:** tạo một khoảng chờ hoặc dependency chậm có kiểm soát. Kiểm tra latency tăng nhưng phần CPU có thể không tăng tương ứng; tìm bằng chứng ở dependency hoặc trạng thái tài nguyên.
3. **Tăng cấp phát:** tạo đối tượng tạm có giới hạn. Nếu có loại profile phù hợp, đối chiếu allocation với metrics bộ nhớ/GC; không kết luận leak chỉ từ lượng cấp phát.

Với mỗi kịch bản, ghi:

```text
Service / env / version:
Thời gian và workload:
Loại profile / đơn vị / bộ lọc:
Metrics đã thay đổi:
Trace cho thấy ranh giới nào thay đổi:
Stack hoặc nhánh đáng chú ý:
Giả thuyết:
Bằng chứng còn thiếu:
Kết quả khi trả ứng dụng về baseline:
```

Bài thực hành đạt mục tiêu khi bạn giải thích được vì sao các tín hiệu cùng phù hợp với một giả thuyết, và chỉ ra điều nào chúng chưa chứng minh. Không cần ép mọi kịch bản tạo cùng hình dạng flame graph.

## 21. Các cách đọc sai thường gặp

| Cách kết luận vội | Cách kiểm tra tốt hơn |
|---|---|
| Nhánh rộng nhất gây toàn bộ latency | Kiểm tra loại profile, critical path, workload và thời gian chờ |
| Có 1.000 mẫu nghĩa là gọi hàm 1.000 lần | Xem trọng số và cơ chế sampling; dùng phép đếm phù hợp nếu cần số lần gọi |
| Không thấy hàm nghĩa là nó không chạy | Kiểm tra bộ lọc, độ dài cửa sổ và khả năng được lấy mẫu |
| Allocation lớn nghĩa là memory leak | Đối chiếu retention, heap, GC và vòng đời đối tượng |
| Phần trăm giảm nghĩa là chi phí tuyệt đối giảm | Xem tổng trọng số và cùng đơn vị công việc |
| Flame graph là timeline | Đọc nó như tổng hợp call stack theo trọng số của chế độ xem |
| Profile của tiến trình thuộc một request | Kiểm tra phạm vi và khả năng liên kết APM thực tế |
| CPU thấp nghĩa là ứng dụng khỏe | Kiểm tra latency, queue, I/O, locks và kết quả nghiệp vụ |
| Profiler thấy method thì biết chính xác dòng cần sửa | Đối chiếu code, tối ưu runtime, call path và phép kiểm chứng |
| Một lần chụp đủ đại diện mọi tải | So sánh nhiều khoảng đại diện với workload được hiểu rõ |

Các giới hạn này không làm profiling kém hữu ích. Chúng giúp dùng đúng loại bằng chứng và tránh tối ưu nhầm chỗ.

## 22. Câu hỏi tự kiểm tra

1. Metrics CPU cao còn thiếu thông tin gì mà một CPU profile có thể bổ sung?
2. Vì sao một trace 2 giây không đồng nghĩa ứng dụng dùng 2 giây CPU?
3. Continuous profiling có bảo đảm ghi mọi lần gọi phương thức không?
4. Chiều rộng và chiều cao của flame graph tổng hợp thường có ý nghĩa gì?
5. Vì sao không cộng trọng số của frame cha với frame con như hai chi phí độc lập?
6. Allocation profile và bằng chứng memory leak khác nhau ở đâu?
7. Khi latency tăng nhưng CPU thấp, bạn sẽ tìm dữ liệu nào tiếp theo?
8. Cần giữ những điều kiện nào để so sánh profile trước và sau deploy?
9. Nếu throughput tăng nhanh hơn CPU, chỉ nhìn CPU tổng có thể dẫn tới nhận xét sai nào?
10. Khi profile có liên kết với trace, bạn vẫn cần hiểu những giới hạn quy thuộc nào?
11. Bạn sẽ đo overhead và giá trị sử dụng của profiling ra sao?
12. Một hotspot giảm sau tối ưu có đủ để kết luận hệ thống tốt hơn không?

Hãy trả lời bằng một sự cố cụ thể: metrics xác định quy mô, traces chỉ ra đường xử lý, profiles đưa việc điều tra tới stack và code, còn phép kiểm chứng xác nhận thay đổi có cải thiện mục tiêu thực tế hay không.
