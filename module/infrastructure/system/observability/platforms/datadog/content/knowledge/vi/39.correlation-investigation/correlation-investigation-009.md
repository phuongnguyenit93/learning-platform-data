# Phân biệt tương quan, giả thuyết và nguyên nhân đã kiểm chứng

Hai đường biểu đồ tăng cùng lúc, một bản triển khai xuất hiện ngay trước cảnh báo hoặc một tag chiếm phần lớn lỗi đều có giá trị điều tra. Chúng cho biết nên đặt câu hỏi ở đâu. Chúng chưa tự trả lời vì sao hệ thống có hành vi đó.

Một kết luận vận hành đáng tin cậy cần giữ ba lớp: điều dữ liệu trực tiếp thể hiện, cách giải thích đang được kiểm tra và cơ chế đã được củng cố bằng những phép kiểm chứng phù hợp.

Bài học này sử dụng Datadog để tổ chức các lớp bằng chứng đó. Tình huống xuyên suốt là lỗi tạo đơn tăng gần một lần triển khai, nhưng phân tích theo khu vực và cấu hình connection pool làm thay đổi hướng điều tra. Toàn bộ tên, số liệu và mốc thời gian trong tình huống là dữ liệu giả định phục vụ học tập.

## 1. Phân biệt bốn loại phát biểu

| Loại phát biểu | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Quan sát | Điều tìm thấy trong một nguồn, với phạm vi xác định | Tỷ lệ lỗi của region-b là 5% trong cửa sổ đã chọn |
| Tương quan | Các hiện tượng biến đổi hoặc xuất hiện cùng nhau | Lỗi tăng gần thời điểm có version mới |
| Giả thuyết | Cách giải thích có thể kiểm tra | Cấu hình pool mới làm request phải chờ connection |
| Nguyên nhân đã kiểm chứng | Cơ chế có chuỗi bằng chứng và phép kiểm tra phù hợp | Pool bị giảm giới hạn, chờ tăng theo cơ chế được đo và giảm sau hoàn nguyên có kiểm soát |

Không phải mọi phát biểu đều cần dùng từ “có thể”. Một số quan sát đủ rõ để nói trực tiếp. Ví dụ, nếu bộ đếm và mẫu số đúng, có thể nói “451 trên 10.000 request lỗi”. Điều cần hạn chế là bước nhảy từ con số đó sang nguyên nhân.

Một giả thuyết có thể rất hợp lý nhưng vẫn chưa được kiểm chứng. Một nguyên nhân đã kiểm chứng cũng cần phạm vi: service nào, cấu hình nào, loại tải nào và phần triệu chứng nào nó giải thích.

Không cần chờ hiểu mọi điều của hệ thống mới có thể kết luận. Cần biết kết luận đang dựa trên điều gì và chưa bao phủ phần nào.

## 2. Bắt đầu bằng triệu chứng thay vì tên nguyên nhân

So sánh:

```text
Phát biểu A:
Bản triển khai mới gây lỗi database.

Phát biểu B:
Từ khoảng 15:04 UTC, tỷ lệ lỗi tạo đơn ở region-b tăng.
Một nhóm request có thời gian chờ ở thao tác dữ liệu.
Version mới và một thay đổi cấu hình xuất hiện trong cửa sổ liên quan.
```

B cho phép kiểm tra nhiều giải thích. A đã chọn nguyên nhân trước khi nêu bằng chứng.

Một mô tả ban đầu cần:

- Kết quả không đạt là gì.
- Phạm vi service, môi trường và thao tác.
- Nhóm bị ảnh hưởng.
- Khoảng thời gian và độ chính xác.
- Nguồn dữ liệu cùng giới hạn rõ.
- Điều đội chưa biết.

Mẫu:

```text
Service: checkout-api
Environment: prod
Thao tác: tạo đơn hàng
Cửa sổ: 14:45–15:30 UTC
Triệu chứng: timeout tăng và độ trễ cao ở region-b
Chưa biết: phần chờ nằm ở ứng dụng, database hay đường kết nối
```

Không ghi “database chết” chỉ vì ứng dụng ghi một exception có chữ database. Nội dung exception mô tả điểm phát hiện lỗi, có thể khác nơi cơ chế gây lỗi bắt đầu.

## 3. Tương quan có thể xuất hiện theo nhiều cách

Hai đại lượng biến đổi cùng nhau có thể có những cách giải thích khác nhau:

| Khả năng | Ví dụ vận hành |
| --- | --- |
| A góp phần gây B | Retry làm tăng tải dependency |
| B góp phần gây A | Dependency chậm làm client retry nhiều |
| C tác động lên cả A và B | Traffic tăng làm cả CPU và latency tăng |
| A và B phản ánh cùng một nguồn | Hai dashboard dùng cùng một metric |
| Các nhóm bị trộn | Version mới nhận nhiều traffic ở region đang lỗi |
| Thay đổi cách đo | Instrumentation mới làm cả error count và log count tăng |
| Trùng thời điểm | Hai hoạt động độc lập diễn ra gần nhau |

Một sơ đồ giả thuyết:

```mermaid
flowchart LR
    T[Lưu lượng hoặc cơ cấu request] --> C[CPU tăng]
    T --> L[Latency tăng]
    L --> R[Retry tăng]
    R --> D[Tải dependency tăng]
```

Sơ đồ không khẳng định đây là cơ chế của mọi hệ thống. Nó cho thấy vì sao thấy CPU và latency tăng chưa đủ để chọn chiều CPU → latency.

Muốn phân biệt, cần hỏi điều gì xảy ra trước, đường xử lý nào liên quan và phép so sánh nào có thể tách các khả năng.

## 4. Giả thuyết phải tạo ra dự đoán phân biệt được

Một giả thuyết tốt nên chứa:

```text
Nếu cơ chế X đang xảy ra trong điều kiện Y,
thì sẽ quan sát dấu hiệu Z ở phạm vi đã chọn.

Nếu không thấy Z trong dữ liệu có đủ khả năng đo,
hoặc thấy một kết quả đối chứng trái với dự đoán,
thì cần giảm ưu tiên hoặc sửa giả thuyết.
```

Ví dụ:

| Giả thuyết | Dự đoán cụ thể | Phép kiểm tra phân biệt |
| --- | --- | --- |
| Version mới tự gây lỗi | Cùng region và loại request, version mới xấu hơn | So cohort version trong cùng điều kiện |
| Query server chậm | Thời gian thực thi/wait phù hợp tăng ở DB | DBM đúng query và instance |
| Pool quá nhỏ | Pending và thời gian lấy connection tăng | Pool metrics và đoạn instrument tương ứng |
| Đường TCP chậm | Flow liên quan có thay đổi phù hợp | Network đúng client/server |
| Traffic vượt năng lực | Tải hoặc cơ cấu tăng trước triệu chứng | Requests, concurrency và baseline phù hợp |

“Có một lỗi hạ tầng đâu đó” chưa tạo ra một phép kiểm tra rõ. Hãy thu hẹp đến một cơ chế và điều kiện có thể đo.

Google SRE mô tả troubleshooting như một vòng lặp giữa quan sát, giả thuyết và kiểm tra bằng dữ liệu hoặc thay đổi có kiểm soát. Việc giảm tác động có thể diễn ra trước khi hoàn tất phân tích nguyên nhân. [Effective Troubleshooting](https://sre.google/sre-book/effective-troubleshooting/).

Các bảng và tình huống trong bài là cách áp dụng phương pháp đó cho một cuộc điều tra Datadog cụ thể.

## 5. Kiểm tra dữ liệu trước khi tranh luận nguyên nhân

Một quan sát cần đủ ngữ cảnh để người khác kiểm tra:

| Thành phần | Câu hỏi |
| --- | --- |
| Nguồn | Metric, log, trace, profile hay event? |
| Danh tính | Service, env, version, host, database hoặc flow nào? |
| Thời gian | Cửa sổ cố định và múi giờ nào? |
| Đơn vị | Request, attempt, tác vụ, giây hay phần trăm? |
| Tổng hợp | Sum, average, percentile hoặc snapshot? |
| Mẫu số | Tỷ lệ được tính trên tập nào? |
| Độ bao phủ | Có sampling, dữ liệu thiếu hoặc group bị bỏ sót không? |
| Độ mới | Điểm dữ liệu gần nhất và thời điểm tiếp nhận? |

Hai người có thể tranh luận về nguyên nhân trong khi đang nhìn hai môi trường khác nhau. Xác nhận scope thường giải quyết được bất đồng sớm hơn việc mở thêm nhiều công cụ.

Một graph error rate của toàn service và một trace từ endpoint ít dùng không tự có cùng phạm vi. Nếu chọn trace để minh họa, nói rõ nó đại diện điều gì và chưa đại diện điều gì.

Không coi việc query trả dữ liệu là xác nhận query đã đo đúng câu hỏi.

## 6. Phân biệt thời gian thao tác, có hiệu lực và được quan sát

Một deployment có thể có:

- Thời gian pipeline bắt đầu.
- Thời gian artifact được tạo.
- Thời gian rollout bắt đầu.
- Thời gian instance nhận cấu hình hoặc mã mới.
- Thời gian request đầu tiên được quan sát.
- Thời gian dữ liệu đến nền tảng.
- Thời gian monitor chuyển trạng thái.

Trong Datadog Deployment Tracking, first/last seen của version dựa trên traces quan sát được. Chỉ báo error types mới phản ánh lỗi chưa thấy ở version trước, không chứng minh version mới đã đưa lỗi đó vào. [Deployment Tracking](https://docs.datadoghq.com/tracing/services/deployment_tracking/).

Vì vậy, “version xuất hiện lúc 15:00” phải nói rõ nguồn đang mô tả mốc nào.

Nếu metric theo bucket một phút và event đến trễ, khoảng cách vài giây trên giao diện chưa đủ để xếp thứ tự chắc chắn. Ghi khoảng thời gian chưa xác định chính xác thay vì tạo một timeline có độ chính xác giả.

Trình tự thời gian đúng là điều kiện quan trọng cho một cơ chế, nhưng chỉ “A trước B” chưa đủ chứng minh “A gây B”.

## 7. Dùng Change Tracking để tìm ứng viên, rồi kiểm tra cơ chế

Change Tracking hiển thị thay đổi liên quan service và dependencies, có thể xem trong ngữ cảnh monitor, service hoặc dashboard theo điều kiện thiết lập. [Change Tracking](https://docs.datadoghq.com/change_tracking/).

Khi một thay đổi nằm gần triệu chứng, ghi nó thành một ứng viên:

```text
Ứng viên C1:
Thay đổi cấu hình pool của checkout-api tại region-b.

Điều đã biết:
Có bản ghi thay đổi trong cửa sổ.

Chưa biết:
Giá trị runtime đã áp dụng ở instance nào.
Thời điểm có hiệu lực.
Điều kiện tải có đủ làm giới hạn mới gây chờ không.
```

Đừng chọn thay đổi gần nhất chỉ vì nó gần nhất. Một thay đổi trước đó có thể cần thời gian tích lũy mới gây biểu hiện; một thay đổi mới có thể hoàn toàn độc lập.

Không thấy change event cũng chưa chứng minh hệ thống không đổi. Cần biết nguồn nào được thu thập và tên đối tượng có khớp không.

## 8. Tình huống: version mới có tỷ lệ lỗi tổng cao hơn

Đội quan sát:

```text
15:00: rollout version v63 bắt đầu.
15:02: cấu hình pool ở region-b được cập nhật.
Khoảng 15:04: lỗi tạo đơn bắt đầu tăng trong dữ liệu.
15:09: monitor cảnh báo.
```

Trong cùng một cửa sổ, tổng theo version:

| Version | Request | Request lỗi | Tỷ lệ lỗi |
| --- | ---: | ---: | ---: |
| v62 | 10.000 | 59 | 0,59% |
| v63 | 10.000 | 451 | 4,51% |

Kết luận quan sát:

> Trong tập request đã chọn, v63 có tỷ lệ lỗi tổng cao hơn v62.

Kết luận chưa được chứng minh:

> Mã của v63 gây lỗi.

Lý do cần kiểm tra tiếp: traffic của hai version có thể khác region, endpoint, khách hàng hoặc đường xử lý. Một version có thể nhận phần lớn nhóm đã có vấn đề vì cách rollout/routing.

Bảng tổng cho thấy cần điều tra v63, nhưng chưa tách được tác động của version khỏi cơ cấu traffic.

## 9. Tách cohort để tìm biến đang bị trộn

Cùng tập request đó được chia theo region:

| Region | Version | Request | Request lỗi | Tỷ lệ lỗi |
| --- | --- | ---: | ---: | ---: |
| region-a | v62 | 9.000 | 9 | 0,1% |
| region-a | v63 | 1.000 | 1 | 0,1% |
| region-b | v62 | 1.000 | 50 | 5,0% |
| region-b | v63 | 9.000 | 450 | 5,0% |

Phép tính khớp với bảng tổng:

```text
v62: (9 + 50) / (9.000 + 1.000) = 0,59%
v63: (1 + 450) / (1.000 + 9.000) = 4,51%
```

Trong từng region, hai version có cùng tỷ lệ lỗi trong dữ liệu minh họa. Version mới nhận nhiều traffic ở region-b hơn nên tỷ lệ tổng cao hơn.

Điều này làm yếu giả thuyết “chỉ mã v63 gây lỗi”. Nó chưa chứng minh region tự nó là nguyên nhân. Region là một chiều phân nhóm; bên trong có thể khác cấu hình, database, routing hoặc loại workload.

Cách ghi:

> Khác biệt tỷ lệ tổng được giải thích bởi cơ cấu traffic theo region trong bảng hiện tại. Cần kiểm tra điều kiện riêng của region-b; chưa xác nhận version là cơ chế gây lỗi.

Đừng chỉ đổi nghi phạm từ “version” thành “region” rồi dừng. Cần một cơ chế có thể kiểm chứng.

## 10. Giữ ý nghĩa của nhóm đối chứng

Một nhóm khỏe có ích khi giúp trả lời “nếu không có điều kiện nghi ngờ thì chuyện gì khác?”.

Với ví dụ:

| So sánh | Điều có thể giúp |
| --- | --- |
| v62 và v63 trong region-b | Tách giả thuyết chỉ do version |
| Region-a và region-b cùng version | Tìm khác biệt theo môi trường vận hành |
| Trước/sau cấu hình ở region-b | Tìm thay đổi theo thời gian |
| Region-b trước/sau, giữ region-a làm tham chiếu | Kiểm tra xu hướng chung diễn ra đồng thời |

Nhóm đối chứng phải được xem về khả năng so sánh:

- Có cùng endpoint và định nghĩa lỗi không?
- Traffic có tương đương về loại công việc không?
- Có khác dependency hoặc dữ liệu không?
- Một nhóm có ít mẫu hơn nhiều không?
- Có spillover qua tài nguyên dùng chung không?

Nếu canary và control cùng dùng một database, lỗi do database chung có thể làm cả hai xấu. Khi đó, hai nhóm giống nhau không chứng minh version không có tác động nào; nó chỉ không tách được tác động qua tài nguyên chung bằng phép so đó.

Không gọi mọi so sánh trước/sau là thử nghiệm có đối chứng. Có thể có thay đổi thời gian, tải hoặc cấu hình đồng thời chưa được giữ ổn định.

## 11. Phân biệt mẫu số với mức phổ biến của một tag

Một tag xuất hiện nhiều trong error events có thể do nó phổ biến trong toàn bộ traffic.

Ví dụ:

```text
Version v63 chiếm phần lớn errors.
Version v63 cũng chiếm phần lớn request ở region đang lỗi.
```

Câu hỏi cần là:

```text
Tỷ lệ lỗi trong nhóm = errors của nhóm / requests của nhóm
```

Không chỉ là:

```text
Tỷ trọng errors = errors của nhóm / mọi errors
```

Hai số trả lời hai câu khác nhau.

Watchdog Insights có outliers là tags xuất hiện quá mức trong loại sự kiện hoặc liên quan metrics cao hơn trong query/time frame đang chọn. Đây là gợi ý để thu hẹp điều tra. Thay scope bằng một insight cũng thay tập dữ liệu đang xem. [Watchdog Insights](https://docs.datadoghq.com/watchdog/insights/).

Khi đi theo một insight, ghi lại scope trước và sau. Một kết quả có thể biến mất sau khi lọc vì nhóm được chọn đã trở thành baseline của góc nhìn mới, không nhất thiết vì vấn đề hết.

Một tag overrepresented giúp tìm cohort. Nó chưa tự là cơ chế gây lỗi.

## 12. Lập danh sách giả thuyết cạnh tranh

Sau phân nhóm, đội giữ các giả thuyết sau:

| Mã | Giả thuyết | Dự đoán phân biệt |
| --- | --- | --- |
| H1 | Mã v63 gây lỗi riêng | Trong cùng region và workload, v63 vẫn xấu hơn |
| H2 | Pool của region-b bị giảm quá mức | Chờ lấy connection tăng, cả hai version cùng ảnh hưởng |
| H3 | Database của region-b chậm | Query execution hoặc waits phù hợp tăng |
| H4 | Đường network tới database lỗi | Flow liên quan có thay đổi tương ứng |
| H5 | Tải/cơ cấu request region-b tăng | Mẫu số, concurrency hoặc loại request đổi trước lỗi |

Mỗi giả thuyết nên có owner hoặc bước kiểm tra để không bị treo như một danh sách phỏng đoán.

Không cần mở vô hạn giả thuyết. Chọn vài cách giải thích phù hợp kiến trúc và bằng chứng, rồi cập nhật khi có dữ liệu mới.

Nếu một quan sát mới không phù hợp giả thuyết ưu tiên, giữ quan sát đó và điều chỉnh hướng điều tra. Không lọc nó khỏi dashboard chỉ để câu chuyện nhất quán.

## 13. Chọn phép kiểm tra có khả năng thay đổi quyết định

Không phải mọi dữ liệu bổ sung đều có giá trị như nhau. Một graph CPU toàn hệ thống có thể ít giúp phân biệt H2 và H3 hơn thời gian lấy connection của đúng request.

Trước mỗi bước, hỏi:

```text
Tôi đang kiểm tra giả thuyết nào?
Nếu kết quả A thì bước tiếp theo là gì?
Nếu kết quả B thì bước tiếp theo có khác không?
Nguồn này có thực sự đo được điều cần phân biệt không?
```

Ví dụ thứ tự kiểm tra:

| Bước | Lý do chọn |
| --- | --- |
| Xác nhận cấu hình runtime của pool | Kiểm tra thay đổi có thật sự được áp dụng |
| Đo thời gian chờ lấy connection | Tách chờ trước query khỏi query execution |
| Xem query đúng instance | Kiểm tra server-side explanation |
| Xem flow đúng cặp | Kiểm tra giả thuyết network cụ thể |
| So workload/cơ cấu request | Kiểm tra yếu tố tải có làm phép so lệch |

Không nhất thiết thực hiện theo đúng thứ tự này ở mọi sự cố. Chọn bước có chi phí hợp lý và khả năng phân biệt lớn trong kiến trúc đang vận hành.

Một câu “mở thêm logs để xem” có thể được làm rõ thành “tìm thời điểm request bắt đầu lấy connection và lúc nhận được connection để kiểm tra H2”.

## 14. Từ event cấu hình tới bằng chứng có hiệu lực

Event trong ví dụ ghi pool được đổi từ 40 xuống 10 ở region-b. Đội cần xác nhận:

- Đối tượng thay đổi là pool nào.
- Giá trị trước/sau đúng không.
- Cả v62 và v63 dùng cấu hình này hay không.
- Instance nào đã nạp.
- Mốc có hiệu lực được xác định bằng nguồn nào.
- Có cấu hình khác thay đổi trong cùng thao tác không.

Kết quả giả định:

```text
Nguồn cấu hình ghi yêu cầu đổi giới hạn 40→10.
Dữ liệu runtime xác nhận các instance thuộc scope region-b dùng giới hạn 10.
Region-a vẫn dùng 40.
Hai version ở region-b dùng cùng cấu hình pool.
```

Đây là bằng chứng mạnh hơn “có event ở timeline”. Nó nối được thao tác với trạng thái hệ thống.

Nhưng vẫn chưa đủ để kết luận giới hạn 10 gây lỗi. Pool 10 có thể hoàn toàn đủ trong một workload khác. Cần chứng minh nó tạo điều kiện chờ trong workload đang xảy ra.

Một thay đổi được áp dụng là sự thật về trạng thái. Tác động của thay đổi là một câu hỏi riêng.

## 15. Kiểm tra cơ chế ở đúng ranh giới đo

Trong ví dụ, đội đã có instrumentation cho:

```text
Parent: toàn bộ thao tác dữ liệu.
Child: lấy connection.
Child: thực thi query.
Các đoạn xử lý còn lại được xác định.
```

Quan sát giả định của một số request chậm phù hợp cohort:

| Phần | Quan sát |
| --- | --- |
| Lấy connection | Chờ khoảng 1,9 giây |
| Thực thi query sau khi lấy được connection | Khoảng 80 ms ở request mẫu |
| Pool metrics | Active chạm giới hạn 10, pending tăng |
| Request lỗi | Một số hết thời gian chờ lấy connection |
| Hai version | Cùng kiểu biểu hiện trong region-b |

Một sample không đủ đại diện tổng thể; đội cần đối chiếu nhiều request phù hợp và metric tổng hợp. Tuy vậy, các ranh giới trên giúp phân biệt “chờ tài nguyên ứng dụng” với “query đang thực thi ở server”.

Chuỗi giải thích đang được củng cố:

```text
Giới hạn pool giảm trong region-b
→ mức connection sẵn có không đủ cho concurrency hiện tại
→ request chờ lấy connection
→ một phần request chạm timeout
→ tỷ lệ lỗi và độ trễ tạo đơn tăng
```

Mỗi mũi tên cần có bằng chứng hoặc được đánh dấu là suy luận. Nếu chưa đo concurrency hoặc vòng đời connection, ghi rõ phần chưa xác nhận.

Không cộng duration của các spans chồng nhau. Không gán một parent span dài thành thời gian database server nếu parent bao gồm cả chờ pool.

## 16. Kết quả không hỗ trợ giả thuyết khác phải được ghi đúng phạm vi

Dữ liệu giả định bổ sung:

| Nguồn | Kết quả | Ý nghĩa phù hợp |
| --- | --- | --- |
| DBM | Query latency không tăng tương xứng trong scope đúng | H3 giảm ưu tiên cho phần chờ đang xét |
| Network | RTT/errors gần baseline trên flow đã chọn | H4 chưa có bằng chứng hỗ trợ ở flow đó |
| Request metrics | Lượng và cơ cấu đã kiểm tra gần baseline | H5 chưa giải thích được mức thay đổi |
| Profiles | Không có CPU work tăng phù hợp trong process được chọn | Giảm ưu tiên cơ chế CPU ở scope đó |

Không đổi những kết quả này thành “database, network và CPU chắc chắn không có vấn đề”. Chúng chỉ giới hạn những giải thích mà dữ liệu hiện tại có thể hỗ trợ.

Ví dụ, DB query nhanh sau khi request lấy được connection không phủ nhận khả năng một transaction khác giữ connection lâu. Đó là giả thuyết khác về vòng đời tài nguyên, không phải cùng câu hỏi với “query cụ thể này chạy chậm”.

Giữ câu hỏi hẹp giúp tránh việc một kết quả âm tính bị dùng quá rộng.

## 17. Thiếu bằng chứng chỉ có giá trị khi nguồn có khả năng quan sát

Trước khi nói “không thấy X nên loại X”, kiểm tra:

1. Nguồn đã được bật chưa?
2. Có dữ liệu mới trong cửa sổ không?
3. Scope có đúng không?
4. Sampling hoặc snapshot có thể bỏ sót không?
5. Loại dữ liệu có đo được hiện tượng đó không?
6. Hiện tượng đủ lâu hoặc đủ thường xuyên để có cơ hội xuất hiện không?

Datadog Query Samples là snapshot, không nhất thiết biểu diễn tất cả queries. Không thấy một query trong samples chưa chứng minh query không chạy. [Exploring Query Samples](https://docs.datadoghq.com/database_monitoring/query_samples/).

Tương tự, profile comparison cần workload tương đồng để tránh nhầm tăng tổng công việc với regression của code. [Compare Profiles](https://docs.datadoghq.com/profiler/compare_profiles/).

Một mẫu ghi:

> Chưa quan sát thấy tăng query latency ở normalized query và database instance đã chọn. Query metrics vẫn có dữ liệu trong cửa sổ. Kết quả làm yếu H3 đối với cohort này; chưa đánh giá các queries hoặc instance khác.

Câu có scope giúp người khác sử dụng bằng chứng mà không phải đoán giới hạn.

## 18. Nhiều màn hình không đồng nghĩa nhiều bằng chứng độc lập

Một lỗi có thể xuất hiện ở:

- Metric error rate.
- Monitor dùng chính metric đó.
- Dashboard sao chép query của monitor.
- Bản tổng hợp tự động đọc cùng dữ liệu.

Bốn biểu diễn có thể cùng bắt nguồn từ một nguồn. Không coi đó là bốn lần xác nhận độc lập về cơ chế.

Ngược lại, các nguồn đo những ranh giới khác nhau có thể bổ sung nhau:

| Bằng chứng | Vai trò |
| --- | --- |
| Runtime config | Xác nhận giới hạn pool thực sự |
| Pool gauge và acquisition timing | Xác nhận cơ chế chờ |
| Request outcome | Xác nhận tác động xử lý |
| Code hoặc cấu hình triển khai | Giải thích cách giới hạn được áp dụng |
| Can thiệp có kiểm soát | Kiểm tra dự đoán khi điều kiện thay đổi |

Các nguồn này vẫn có thể chia sẻ instrumentation hoặc sai lệch chung. Điều cần làm là hiểu quan hệ giữa chúng, không chỉ đếm số link.

Nếu một AI summary trích lại note của người điều tra, summary không trở thành bằng chứng mới cho chính note đó.

## 19. Thiết kế can thiệp để kiểm tra dự đoán cụ thể

Trong ca đang ảnh hưởng, hành động cần theo quyền và runbook của đội. Một can thiệp giảm tác động có thể đồng thời cung cấp bằng chứng, nhưng phục hồi người dùng là mục tiêu vận hành chính.

Với ví dụ, nếu quy trình cho phép khôi phục giới hạn đã được kiểm chứng trước đó, đội lập kế hoạch:

```text
Target:
Pool của checkout-api trong region-b.

Hành động:
Khôi phục giới hạn từ 10 về 40 theo cơ chế áp dụng được phép.

Giữ ngữ cảnh:
Không đổi version v62/v63 trong cùng thao tác nếu không cần thiết.
Ghi traffic, routing và thay đổi đồng thời.

Dự đoán:
Pending và thời gian lấy connection giảm.
Timeout liên quan pool giảm.
Request latency/error cải thiện dưới workload còn đại diện.

Theo dõi tác động:
Database và dependency có duy trì trạng thái phù hợp không?
```

Đây là kế hoạch học tập, không phải chỉ thị thực hiện trên production.

Không dùng “thay một yếu tố” như lời bảo đảm tuyệt đối. Cách cập nhật pool có thể reset connections hoặc restart process. Nếu điều đó xảy ra, phải ghi như một phần can thiệp và xem nó có thể giải thích kết quả không.

## 20. Diễn giải cải thiện sau can thiệp

Giả sử timeline ghi:

| Thời gian UTC | Quan sát |
| --- | --- |
| 15:16 | Giá trị 40 được áp dụng và xác nhận trong scope |
| 15:17 | Pending cùng thời gian lấy connection giảm |
| 15:19 | Error rate và latency về gần baseline |
| 15:19–15:29 | Traffic vẫn đại diện, hai version tiếp tục cùng chạy |
| Sau đó | Đối chiếu tác vụ còn tồn theo tiêu chí riêng |

Kết quả phù hợp với dự đoán H2. Đây là bằng chứng mạnh hơn một event đứng gần lỗi.

Vẫn hỏi:

- Có scale, routing hoặc dependency change đồng thời không?
- Traffic hoặc loại request có giảm không?
- Telemetry có còn hoạt động và giữ cùng định nghĩa không?
- Can thiệp có reset state mà không phụ thuộc giới hạn pool không?
- Có đủ cửa sổ để quan sát cơ chế từng gây lỗi không?
- Nhóm người dùng cũ còn ảnh hưởng gì?

Một kết luận phù hợp:

> Trong phạm vi region-b và workload được ghi nhận, khôi phục giới hạn pool đi kèm giảm chờ lấy connection trước khi request error/latency cải thiện. Version được giữ nguyên trong cửa sổ đó. Bằng chứng hỗ trợ cơ chế thiếu connection; tiếp tục kiểm tra yếu tố đồng thời và xác nhận bằng môi trường tái hiện phù hợp.

Không ghi “rollback thành công nên deployment là root cause”. Rollback có thể thay nhiều yếu tố, và từ “rollback” cần nêu rõ đã hoàn nguyên điều gì.

## 21. Phục hồi sau restart chưa xác định duy nhất nguyên nhân

Restart có thể:

- Giải phóng state hoặc tài nguyên đang bị giữ.
- Tạo lại connection.
- Nạp cấu hình mới.
- Chuyển traffic sang instance khác.
- Làm cache trở về trạng thái khác.
- Tạm thay đổi workload.

Vì vậy, restart làm hệ thống tốt lên là một quan sát có ích nhưng có nhiều cách giải thích.

Một hồ sơ nên ghi:

```text
Restart đã giảm triệu chứng trong cửa sổ quan sát.
Chưa phân biệt được nguyên nhân là connection state, cấu hình nạp lại
hay tác động khác của restart.
Cần xem trạng thái trước restart và điều kiện tái diễn.
```

Không cần giữ hệ thống lỗi để có bằng chứng “đẹp”. Khi cần giảm tác động ngay, thực hiện theo runbook rồi giữ mức kết luận phù hợp.

Nếu chỉ có dữ liệu sau restart và thiếu dữ liệu trước, có thể chưa đủ xác định nguyên nhân cuối. Ghi khoảng trống là kết quả hợp lệ, đồng thời chọn instrumentation có mục tiêu cho lần quan sát tiếp theo.

## 22. Tái hiện cơ chế trong môi trường phù hợp

Không cần cố tạo lại sự cố trên production để đạt tiêu chuẩn “đã kiểm chứng”.

Một kiểm tra trong môi trường học tập hoặc thử nghiệm có thể giữ:

- Cùng đường xử lý có liên quan.
- Phiên bản và cấu hình được ghi rõ.
- Loại workload, concurrency và dữ liệu có ý nghĩa.
- Các giới hạn dependency đã biết.
- Cách đo acquisition time, pending và outcome.
- Cleanup/reset được kiểm soát giữa các lần.

Thiết kế minh họa:

```text
Chạy workload đại diện với pool 40.
Ghi baseline chờ connection và kết quả request.

Trong môi trường thử nghiệm được phép:
Áp dụng pool 10, giữ điều kiện đã xác định.
Kiểm tra pending, acquisition time và timeout.

Khôi phục pool 40 theo cùng quy trình.
Kiểm tra cơ chế có trở về như dự đoán không.

Lặp lại ở mức cần thiết để phân biệt với biến động ngẫu nhiên.
Ghi yếu tố nào vẫn khác production.
```

Đây là mô tả kế hoạch kiểm chứng, không phải lệnh tải hoặc cấu hình sẵn để chạy.

Nếu không tái hiện, không tự kết luận H2 sai hoặc môi trường thử “không đáng tin”. Kiểm tra điều kiện còn thiếu: thời gian giữ connection, workload mix, dependency latency hoặc giới hạn khác.

## 23. Nguyên nhân đã kiểm chứng cần giải thích được cả phạm vi và cơ chế

Trong tình huống, một kết luận được củng cố có thể là:

> Giới hạn pool ở region-b bị giảm từ 40 xuống 10 và đã được áp dụng cho cả hai version. Dưới workload đang vận hành, request chờ connection tăng và một phần chạm timeout. Khôi phục giới hạn làm cơ chế chờ giảm trong khi version và workload được giữ tương đối ổn định. Kiểm tra ở môi trường thử phù hợp tái hiện cùng cơ chế khi dùng giới hạn thấp.

Kết luận này trả lời:

| Câu hỏi | Phần được giải thích |
| --- | --- |
| Vì sao region-b xấu? | Cấu hình có hiệu lực tại region-b |
| Vì sao cả hai version lỗi? | Dùng chung điều kiện pool |
| Vì sao v63 có tỷ lệ tổng cao hơn? | Nhận nhiều traffic ở region-b hơn |
| Vì sao request chậm? | Chờ lấy connection trước query |
| Vì sao hoàn nguyên giúp? | Điều kiện giới hạn được thay theo dự đoán |
| Giới hạn kết luận? | Workload, scope và môi trường đã kiểm tra |

“Đã kiểm chứng” không có nghĩa mọi câu hỏi về hệ thống đều đóng. Có thể còn chưa biết tại sao cấu hình sai được phát hành hoặc vì sao kiểm thử trước đó không bắt được.

Nhưng cũng không cần làm yếu một cơ chế đã có bằng chứng chỉ vì chưa biết mọi yếu tố tổ chức. Tách các cấp giải thích.

## 24. Phân biệt trigger, cơ chế, yếu tố góp phần và khoảng trống phòng ngừa

Một hồ sơ nguyên nhân có thể có nhiều lớp:

| Lớp | Ví dụ trong tình huống |
| --- | --- |
| Trigger | Cấu hình pool thay đổi và có hiệu lực |
| Cơ chế gần triệu chứng | Chờ connection rồi timeout |
| Điều kiện góp phần | Thời gian giữ connection và concurrency hiện tại |
| Cách ảnh hưởng lan rộng | Nhiều request chờ, retry có thể làm tải tăng |
| Khoảng trống phát hiện | Monitor chỉ phát sau cửa sổ đánh giá |
| Khoảng trống ngăn ngừa | Chưa có validation cấu hình theo workload phù hợp |

Không coi “người thao tác nhầm” là một cơ chế kỹ thuật đầy đủ. Cần hiểu hệ thống đã cho phép giá trị đó có hiệu lực như thế nào và vì sao ảnh hưởng xuất hiện.

Cũng không tự bịa yếu tố tổ chức. Nếu chưa xem quy trình review hoặc validation, ghi đó là câu hỏi tiếp theo chứ không kết luận đội “không có quy trình”.

Một sự cố có thể cần nhiều điều kiện cùng xuất hiện. Việc tìm một trigger không loại vai trò của thiết kế pool, transaction lifecycle hoặc retry policy.

## 25. Dùng kết quả tự động như một nguồn hỗ trợ có ngữ cảnh

Watchdog RCA của Datadog dùng nhiều nguồn như APM, deployment tracking, infrastructure metrics và log anomalies để tự động hóa điều tra sơ bộ. Tài liệu phân biệt root cause, critical failure và impact; độ bao phủ nguyên nhân được hỗ trợ có phạm vi cụ thể. [Watchdog RCA](https://docs.datadoghq.com/watchdog/rca/).

Khi công cụ đề xuất một nguyên nhân:

1. Đọc đối tượng và cửa sổ.
2. Mở dữ liệu nó tham chiếu.
3. So với phạm vi ảnh hưởng đã biết.
4. Kiểm tra cơ chế đề xuất có phù hợp kiến trúc không.
5. Tìm bằng chứng phân biệt với giả thuyết cạnh tranh.
6. Ghi rõ phần là kết quả công cụ và phần đội đã kiểm chứng.

Nếu giao diện dùng nhãn “Root cause”, vẫn cần giữ ngữ cảnh đó trong hồ sơ:

> Watchdog đề xuất version change trong phạm vi phân tích. Đội đã kiểm tra cohort và đang đánh giá thay đổi cấu hình đồng thời.

Không đổi tên thuật ngữ sản phẩm; chỉ phân biệt kết quả do hệ thống đưa ra với mức xác nhận vận hành của đội.

Một kết quả tự động không tìm thấy nguyên nhân cũng chưa chứng minh không có nguyên nhân có thể tìm. Có thể dữ liệu, loại failure hoặc phạm vi không đủ cho khả năng đang dùng.

## 26. Tách quyết định hành động khỏi mức chắc chắn của nguyên nhân

Trong sự cố đang ảnh hưởng, quyết định giảm tác động có thể được đưa ra trước khi biết nguyên nhân đầy đủ.

Hai câu hỏi riêng:

```text
Có đủ bằng chứng để chọn một hành động phù hợp với quyền/runbook và mục tiêu giảm tác động?

Có đủ bằng chứng để công bố một cơ chế là nguyên nhân đã kiểm chứng?
```

Một hành động có phạm vi nhỏ, đã có runbook và đo được kết quả có thể hợp lý khi giả thuyết vẫn còn bất định. Điều đó không tự nâng giả thuyết thành kết luận cuối.

Ngược lại, không cần thử mọi giả thuyết bằng một thay đổi có tác động. Một phép đọc runtime config hoặc so cohort có thể trả lời đủ một câu hỏi.

Mẫu note quyết định:

```text
Quan sát:
Pool wait và timeout tăng trong scope.

Giả thuyết ưu tiên:
Giới hạn pool mới không đủ cho workload hiện tại.

Hành động theo quyền/runbook:
Nêu đúng target và giá trị dự kiến.

Lý do chọn:
Có baseline và cách theo dõi kết quả phù hợp.

Điều chưa biết:
Vai trò của yếu tố đồng thời hoặc state reset.

Xác minh:
Cơ chế chờ, request outcome và tác động dependency.
```

Đây là quyết định minh bạch dưới bất định, không phải lời khẳng định đã biết hết nguyên nhân.

## 27. Ghi mức kết luận mà người khác có thể sử dụng

Có thể dùng các mức diễn đạt:

| Mức | Cách viết |
| --- | --- |
| Quan sát | “Trong dữ liệu đã chọn, ...” |
| Tương quan | “Hai hiện tượng xuất hiện gần nhau/cùng nhóm, chưa xác định chiều tác động” |
| Giả thuyết | “Nếu X gây Y qua cơ chế Z, dự kiến sẽ thấy ...” |
| Được hỗ trợ | “Bằng chứng A, B phù hợp và làm yếu cách giải thích C” |
| Đã kiểm chứng trong phạm vi | “Cơ chế được xác nhận bởi dữ liệu và phép kiểm tra ..., giới hạn ở ...” |
| Chưa đủ dữ liệu | “Chưa phân biệt được X và Y vì thiếu ...” |
| Giảm ưu tiên | “Kết quả hiện tại không hỗ trợ X trong scope ..., chưa loại mọi trường hợp” |

Không cần gán “90% chắc chắn” nếu không có mô hình hoặc phương pháp tạo ra con số đó. Mô tả điều đã kiểm tra thường có ích hơn một tỷ lệ cảm tính.

Một conclusion tốt có thể chứa cả điều đã biết và chưa biết mà không trở nên mơ hồ:

> Cơ chế chờ connection được xác nhận cho cohort đang xét. Chưa xác định đầy đủ vì sao giá trị cấu hình vượt qua validation; phần này thuộc phân tích sau sự cố.

## 28. Giữ dấu vết giả thuyết thay đổi theo thời gian

Datadog incident timeline có thể chứa responder notes, graphs và links để ghi hoạt động điều tra. Note có thể mang timestamp phù hợp khi bổ sung thông tin hồi cứu. [Incident Timeline](https://docs.datadoghq.com/incident_response/incident_management/investigate/timeline/).

Một hồ sơ gợi ý:

```text
15:10 — Quan sát:
v63 có tỷ lệ lỗi tổng cao; nghi deployment.

15:12 — Cập nhật:
Trong từng region, v62/v63 có tỷ lệ tương tự.
Giảm ưu tiên giả thuyết chỉ do version.

15:14 — Bằng chứng:
Runtime pool ở region-b là 10; pending/acquisition wait tăng.
Ưu tiên giả thuyết cấu hình pool.

15:16 — Hành động:
Ghi target, giá trị, danh tính và nguồn xác nhận.

15:19 — Kết quả:
Pool wait giảm trước khi error/latency gần baseline.
Ghi traffic và thay đổi đồng thời.

Sau điều tra:
Ghi kết quả tái hiện, cơ chế đã kiểm chứng và việc chưa xác nhận.
```

Không viết lại lịch sử như thể đội đã biết cấu hình pool từ lúc alert. Quá trình thay đổi nhận định giúp người tiếp nhận hiểu lý do hành động và cải thiện cách tìm bằng chứng.

Nếu note cũ có thông tin sai có ý nghĩa, thêm đính chính rõ thay vì để hai kết luận trái nhau mà không giải thích.

## 29. Đánh giá dữ liệu cần bổ sung theo câu hỏi còn mở

Một khoảng trống điều tra không đồng nghĩa phải thu mọi thứ.

| Câu hỏi còn mở | Dữ liệu có mục tiêu |
| --- | --- |
| Chờ trước query hay trong query? | Span/timing cho ranh giới cần tách |
| Version có nhận workload khác không? | Chiều cohort phù hợp trên nguồn đã chọn |
| Cấu hình đã nạp ở đâu? | Metadata runtime hoặc trạng thái cấu hình |
| Tác vụ người dùng có hoàn tất không? | Outcome nghiệp vụ với đơn vị rõ |
| Không biết query/flow nào liên quan | Danh tính hoặc propagation được hỗ trợ |
| Chỉ có dữ liệu sau reset | Snapshot hoặc telemetry trước reset cho lần sau |

Chọn tag có giá trị phân biệt như service, env, version hoặc region theo thiết kế. Không thêm user ID/request ID làm tag cho mọi metric chỉ để có thể truy vết từng request.

Chi tiết định danh phù hợp hơn ở logs, traces hoặc nguồn sự kiện theo nhu cầu và chính sách. Việc chọn đúng nguồn giúp giảm chi phí và tránh tạo dữ liệu nhiều nhưng không trả lời câu hỏi.

Một phép đo mới phải có định nghĩa và người sử dụng. Nếu không biết quan sát nào sẽ thay đổi quyết định, xem lại nhu cầu trước khi mở rộng thu thập.

## 30. Mẫu hồ sơ kiểm chứng nguyên nhân

```text
Triệu chứng:
Điều người dùng hoặc hệ thống không đạt.

Phạm vi:
Service, env, version, cohort và time range.

Quan sát:
Các phát biểu trực tiếp từ nguồn, kèm mẫu số và độ chính xác.

Tương quan:
Những hiện tượng cùng xuất hiện, chưa gán cơ chế.

Giả thuyết:
Cách giải thích và dự đoán của từng giả thuyết.

Phép kiểm tra:
Nguồn đọc, nhóm đối chứng hoặc can thiệp theo quy trình.

Kết quả:
Điều đã thấy, điều không thấy và khả năng quan sát của nguồn.

Cơ chế:
Chuỗi bước được dữ liệu hỗ trợ, đánh dấu phần suy luận.

Yếu tố đồng thời:
Thay đổi khác, workload hoặc state reset cần xem xét.

Kết luận:
Mức đã kiểm chứng và phạm vi áp dụng.

Giới hạn:
Dữ liệu thiếu, sampling, khác biệt môi trường.

Tiếp theo:
Hành động phòng ngừa, owner và tiêu chí xác minh.
```

Hồ sơ không cần dài ở mọi mục. Điều cần là người đọc biết phát biểu nào có bằng chứng và bằng chứng đó dẫn tới quyết định nào.

## 31. Bài thực hành trên một tình huống đã biết

Dùng dữ liệu học tập hoặc một sự cố đã được phép phân tích. Không cần thay đổi hệ thống để làm bài.

### Bước 1: Viết lại triệu chứng

Bỏ tên nguyên nhân khỏi câu đầu. Ghi phạm vi, thời gian, kết quả không đạt và nguồn.

### Bước 2: Chọn ba phát biểu đang có

Đánh dấu phát biểu nào là quan sát, tương quan hoặc giả thuyết. Nếu có câu đã gọi là nguyên nhân, liệt kê bằng chứng đang hỗ trợ nó.

### Bước 3: Lập ít nhất hai giả thuyết cạnh tranh

Mỗi giả thuyết cần một dự đoán và một phép kiểm tra có thể làm nó yếu đi.

### Bước 4: Kiểm tra cohort và mẫu số

Tách một chiều có ý nghĩa. Giải thích liệu kết quả tổng có bị cơ cấu nhóm làm lệch không.

### Bước 5: Dựng chuỗi cơ chế

Viết các mũi tên từ điều kiện tới triệu chứng. Với mỗi mũi tên, ghi nguồn hoặc đánh dấu chưa xác nhận.

### Bước 6: Đánh giá can thiệp hoặc kết quả đã có

Nếu đã có rollback/restart, xác định những yếu tố nào cùng thay đổi. Không coi kết quả cải thiện là bằng chứng duy nhất cho một nguyên nhân cụ thể.

### Bước 7: Viết kết luận theo mức phù hợp

Có thể kết luận đã kiểm chứng, được hỗ trợ hoặc chưa đủ dữ liệu. Nêu bước tiếp có khả năng phân biệt lớn nhất.

Sản phẩm là một ma trận giả thuyết và một hồ sơ kết luận có thể được người khác kiểm tra. Một kết luận “chưa đủ dữ liệu” với câu hỏi tiếp theo rõ ràng vẫn tốt hơn một nguyên nhân chắc chắn chỉ dựa trên sự gần nhau về thời gian.

## 32. Những bước nhảy suy luận cần tránh

| Bước nhảy | Cách điều chỉnh |
| --- | --- |
| “Sau deployment thì lỗi, nên deployment gây lỗi” | Kiểm tra thời điểm có hiệu lực, cohort và thay đổi đồng thời |
| “Tag chiếm nhiều errors nên tag là nguyên nhân” | Xem mẫu số và cơ chế gắn với nhóm |
| “Hai version cùng lỗi nên code hoàn toàn vô can” | Xem dependency chung và khả năng ảnh hưởng lan |
| “Không có sample nghĩa là không có hiện tượng” | Kiểm tra coverage và khả năng đo |
| “Bốn dashboard xác nhận nên có bốn bằng chứng độc lập” | Truy về nguồn dữ liệu gốc |
| “Restart tốt lên nên đã biết nguyên nhân” | Phân biệt các state/cấu hình cùng bị thay đổi |
| “Rollback thành công chứng minh mọi thay đổi trong bản đó đều lỗi” | Chỉ ra phần can thiệp và cơ chế được kiểm tra |
| “AI ghi root cause nên không cần xác minh” | Mở bằng chứng và giữ phạm vi sản phẩm |
| “Chưa biết toàn bộ nên không được giảm tác động” | Quyết định theo quyền/runbook và mức bằng chứng phù hợp |
| “Đã giảm tác động nên nguyên nhân đã kiểm chứng” | Tách kết quả hành động khỏi kết luận cơ chế |
| “Người thao tác là toàn bộ root cause” | Phân tích điều kiện hệ thống và cơ chế thực |
| “Phải tái tạo lỗi trên production mới chắc chắn” | Chọn bằng chứng và môi trường kiểm tra phù hợp |

Điều tra có căn cứ giữ ranh giới giữa điều đã thấy và điều đang giải thích. Datadog giúp liên kết tín hiệu; người điều tra dùng phạm vi, dự đoán và phép kiểm chứng để biến các liên kết đó thành một kết luận rõ về cơ chế, cùng những giới hạn còn cần xử lý.
