# Dùng profiles, database và network để kiểm chứng giả thuyết

Khi một request chậm, trace giúp thấy đoạn xử lý nào mất thời gian. Nhưng một đoạn gọi database dài chưa nói rõ ứng dụng đang tính toán, đợi connection, đợi truy vấn thực thi hay chờ giao tiếp mạng.

Profiles, Database Monitoring và network telemetry bổ sung các góc nhìn khác nhau. Giá trị của chúng nằm ở việc phân biệt những cách giải thích cạnh tranh, với cùng service, đối tượng và cửa sổ thời gian.

Bài học dùng tình huống giả định: checkout-api có độ trễ tạo đơn tăng. Đội nghi ngờ CPU, database hoặc network. Các tên service, số liệu và đoạn mã giả dưới đây là ví dụ học tập; không có yêu cầu thay đổi một hệ thống thật.

## 1. Viết giả thuyết có thể kiểm tra

Một giả thuyết hữu ích có ba phần:

```text
Cơ chế được nghi ngờ.
Dấu hiệu sẽ quan sát nếu giả thuyết đúng.
Dấu hiệu hoặc phép kiểm tra có thể làm giả thuyết yếu đi.
```

Ví dụ:

| Giả thuyết | Nếu đúng, có thể thấy | Bằng chứng cần phân biệt |
| --- | --- | --- |
| Mã mới tốn CPU | CPU work tăng ở đường xử lý liên quan | CPU profile và workload tương đồng |
| Query chậm ở server | Query metrics/waits thay đổi | DBM đúng query, host và thời gian |
| Đường mạng có vấn đề | Kết nối phù hợp có RTT/errors khác baseline | Network flow đúng client/server |
| Ứng dụng chờ connection | Pending/borrow time và stack chờ pool tăng | Pool metrics, profile phù hợp, trace boundaries |
| Runtime pause | Request chậm trùng hoạt động runtime | Timeline/profile và runtime metrics |

Đừng chỉ viết “database lỗi” hoặc “network chậm”. Các cụm này thiếu cơ chế để chọn dữ liệu kiểm tra.

Một phép kiểm tra tốt nên giúp giảm số giả thuyết. Nếu mọi kết quả đều có thể được giải thích là “database có vấn đề”, giả thuyết đang quá rộng.

## 2. Hiểu mỗi nguồn quan sát một ranh giới khác nhau

| Nguồn | Đơn vị quan sát chính | Có thể hỗ trợ |
| --- | --- | --- |
| APM trace | Request và spans được instrument | Đường đi, thời gian và lỗi của tác vụ |
| Profile | Mẫu hoạt động stack/process trong khoảng | Code tiêu CPU, allocation, chờ theo profile type |
| DBM query metrics | Query được chuẩn hóa theo database | Xu hướng số lần, latency, tổng thời gian |
| DBM query samples | Snapshot query tại thời điểm thu | Trường hợp cụ thể, plan/waits theo khả năng |
| Network telemetry | Kết nối/flow giữa client và server | RTT, retransmits, throughput, lỗi kết nối |
| Metrics ứng dụng | Counter/gauge/distribution đã định nghĩa | Queue, pool, request và runtime context |

Không cộng trực tiếp thời gian của mọi nguồn thành một tổng. Chúng có thể khác đơn vị, cửa sổ, cách lấy mẫu và vùng được đo.

Một profile của process trong một phút không tự là profile riêng của request được chọn. Một database sample không tự đại diện cho mọi query trong phút đó. Một network flow có thể mang nhiều request qua cùng kết nối.

Đọc đúng ranh giới đo trước khi nối các nguồn.

## 3. Giữ một ngữ cảnh điều tra chung

Ngữ cảnh ban đầu của ví dụ:

```text
Service: checkout-api
Environment: prod
Region: region-a
Endpoint: tạo đơn hàng
Version: phiên bản đang được đối chiếu
Khoảng: 14:00–14:20 UTC
Baseline: khoảng tương đồng trước biến động
Database: orders-db
Đường kết nối: ứng dụng → proxy nếu có → database
```

Tên thuộc tính và thành phần phải lấy từ môi trường thực. Đừng giả định mọi service có tag version hoặc mọi proxy đều xuất hiện trong trace.

Khi chuyển công cụ, kiểm tra:

- Time range có còn cố định không?
- Múi giờ có thống nhất không?
- Profile thuộc đúng process/host/pod không?
- Query thuộc đúng database instance hoặc replica không?
- Network flow có đúng chiều client → server không?
- Workload giữa baseline và giai đoạn lỗi có so được không?

Nếu phải mở rộng phạm vi, ghi lý do. Ví dụ: “Mở DBM của replica B vì connection thực tế từ pod lỗi đi tới replica đó”.

## 4. Bắt đầu từ triệu chứng và ranh giới span

Trước khi đọc profile hay DBM, xác định:

1. Request nào hoặc cohort nào chậm?
2. Đoạn nào trong trace chiếm thời gian?
3. Span đó bắt đầu và kết thúc quanh thao tác gì?
4. Có khoảng không được instrument không?
5. Có song song, retry hoặc tác vụ con không?

Một đoạn truy cập database có thể bao gồm hoặc không bao gồm:

```text
Lấy connection.
Tạo hoặc tái sử dụng kết nối.
Chờ và gửi query.
Server xử lý.
Nhận dữ liệu.
Giải mã/mapping kết quả.
Trả connection.
```

Phạm vi cụ thể phụ thuộc instrumentation và driver. Không tự gán mọi phần trên cho một span có tên “database”.

Nếu span chỉ bao quanh lời gọi execute, thời gian chờ pool trước đó có thể nằm ngoài span. Nếu đội tạo một parent span cho toàn bộ thao tác dữ liệu, nó có thể bao gồm phần chờ pool.

Đây là lý do cần đọc span boundaries hoặc code instrument trước khi diễn giải thời gian.

## 5. Chọn profile type đúng với câu hỏi

Các profile types phụ thuộc ngôn ngữ và phiên bản. Datadog phân biệt CPU time, wall time, allocations, live heap và các loại khác theo runtime được hỗ trợ. CPU mô tả thời gian chạy trên CPU; wall time bao gồm cả lúc thực thi và chờ. [Profile Types](https://docs.datadoghq.com/profiler/profile_types/).

Bảng lựa chọn khái niệm:

| Câu hỏi | Profile cần xem xét nếu có |
| --- | --- |
| Method nào tiêu CPU? | CPU |
| Request đang chờ ở stack nào? | Wall time/timeline phù hợp |
| Method nào cấp phát nhiều? | Allocation/allocated memory |
| Đối tượng nào còn tồn sau GC? | Live heap hoặc loại tương ứng |
| Có chờ lock không? | Lock/block/wait profile theo runtime |
| Runtime có hoạt động gây gián đoạn không? | Timeline và runtime signals được hỗ trợ |

Không thấy một method trong CPU profile không chứng minh nó không liên quan độ trễ. Method có thể dành thời gian đợi.

Allocation cao không tự chứng minh memory leak. Đối tượng có thể được tạo nhiều rồi giải phóng. Cần dữ liệu vòng đời và live memory phù hợp để kiểm tra giả thuyết rò rỉ.

Không mặc định một loại profile có sẵn trên mọi hệ điều hành, SDK và ngôn ngữ. Khi nguồn không có, ghi giới hạn thay vì suy ra kết quả âm tính.

## 6. Đọc flame graph theo đúng ý nghĩa

Trong Datadog Profiles, có thể lọc theo service, env, version và host. Flame graph thể hiện stack được tổng hợp; với CPU profile, độ rộng frame phản ánh phần CPU được dùng. Top list self time không bao gồm phần gọi phương thức con. [Profile Visualizations](https://docs.datadoghq.com/profiler/profile_visualizations/).

Khi đọc:

- Xác định profile type và đơn vị trước.
- Xem khoảng thời gian và process đang được tổng hợp.
- Phân biệt inclusive cost với self cost.
- Mở stack để hiểu method con.
- Đối chiếu với workload và request liên quan.

Một frame cha rộng có thể rộng vì nó bao gồm code con tốn thời gian. Không cộng phần trăm của frame cha và tất cả frame con để tạo một “tổng CPU mới”.

Flame graph tổng hợp không phải timeline trái sang phải của từng lời gọi. Các stack có thể được gom lại từ nhiều thời điểm và nhiều hoạt động trong phạm vi profile.

Nếu cần biết một hoạt động runtime trùng thời điểm request chậm hay không, dùng timeline hoặc nguồn thời gian phù hợp khi được hỗ trợ.

## 7. Nối trace với profile khi đã có điều kiện

Datadog có khả năng nối APM spans với profiling data cho process đã bật tracing và profiling phù hợp; có thể mở Profiles từ thông tin span. Điều kiện chi tiết khác theo ngôn ngữ và nền tảng. [Investigate Slow Traces or Endpoints](https://docs.datadoghq.com/profiler/connect_traces_and_profiles/).

Luồng kiểm tra:

1. Chọn một trace thuộc cohort chậm.
2. Xác nhận span và process liên quan.
3. Mở profile/timeline được liên kết nếu có.
4. Chọn loại dữ liệu trả lời câu hỏi.
5. So với request hoặc khoảng khỏe phù hợp.
6. Ghi phần chưa được liên kết hoặc chưa có mẫu.

Một CPU hotspot ở process không tự thuộc request đang xem nếu process đồng thời chạy batch hoặc background task.

Nếu không có liên kết ở mức span, vẫn có thể dùng profile cùng process và cửa sổ để hỗ trợ giả thuyết, nhưng phải mô tả đây là tương quan theo phạm vi, không phải quy kết chính xác cho từng request.

## 8. So profile với workload tương đồng

Datadog hỗ trợ so profile hoặc profile aggregation giữa các khoảng và bộ tag khác nhau. Tài liệu khuyến nghị workload tương đồng để so có ý nghĩa. [Compare Profiles](https://docs.datadoghq.com/profiler/compare_profiles/).

Ví dụ:

```text
Baseline:
10.000 request trong cửa sổ.
Cơ cấu endpoint tương tự.
Process chạy version A.

Giai đoạn nghi vấn:
10.200 request trong cửa sổ.
Cơ cấu endpoint gần tương tự.
Process chạy version B.
```

Nếu tổng CPU tăng cùng mức tăng traffic, cần chuẩn hóa hoặc phân nhóm trước khi nói “mỗi request tốn CPU hơn”.

Một trường hợp dễ sai:

```text
Method serialize chiếm 50% CPU trước.
Method serialize chiếm 70% CPU sau.
```

Tỷ trọng tăng có thể do method khác giảm. Cần xem số tuyệt đối, workload và cách chuẩn hóa của view đang dùng.

Tương tự, allocation theo process phải được đọc cùng lượng công việc. Không lấy một cửa sổ nhàn rỗi làm baseline trực tiếp cho cửa sổ peak.

## 9. Dùng DBM để tách query volume, latency và tổng tải

Query Metrics của Datadog trình bày hiệu năng query đã chuẩn hóa, có thể lọc/group theo nguồn và tags. Các cột gồm Requests, Average latency, Total time và những metrics phụ thuộc database. `query_signature` dùng để nhận diện normalized query thay vì dựa vào chuỗi query tag có thể bị cắt. [Exploring Query Metrics](https://docs.datadoghq.com/database_monitoring/query_metrics/).

Ba câu hỏi khác nhau:

| Chỉ số | Câu hỏi |
| --- | --- |
| Số lần query | Ứng dụng gọi nhiều hơn không? |
| Latency mỗi query | Mỗi lần thực thi có chậm hơn không? |
| Tổng thời gian | Query đóng góp bao nhiêu công việc/tải? |

Ví dụ giả định trong một khoảng:

| Query | Số lần | Thời gian trung bình | Tổng thời gian xấp xỉ |
| --- | ---: | ---: | ---: |
| Q1 | 10.000 | 100 ms | 1.000 s |
| Q2 | 100 | 3 s | 300 s |

Q2 chậm hơn mỗi lần; Q1 có tổng thời gian lớn hơn. Ưu tiên tùy câu hỏi: giảm tail latency cho request nào hay giảm tổng tải database.

Tổng query time có thể vượt wall-clock của cửa sổ khi có thực thi đồng thời. Không coi điều đó tự là dữ liệu sai.

Không so average query latency với p95 request như thể chúng cùng là một phép đo.

## 10. Dùng query samples cho trường hợp cụ thể

Query Samples là snapshot của query đang chạy hoặc vừa kết thúc; không nhất thiết đại diện mọi query. Có thể xem chi tiết, duration và explain plan theo dữ liệu hỗ trợ. Plan cost là đơn vị nội bộ để so kế hoạch, không phải thời gian thực thi tính bằng mili giây. [Exploring Query Samples](https://docs.datadoghq.com/database_monitoring/query_samples/).

Một sample hữu ích khi:

- Thuộc đúng database/host.
- Nằm trong cửa sổ triệu chứng.
- Có query identity phù hợp.
- Có thông tin wait hoặc plan liên quan.
- Có thể so với trạng thái bình thường phù hợp.

Không tìm thấy query trong samples không chứng minh query chưa chạy. Nó có thể ngắn, ít xuất hiện hoặc ngoài khả năng thu tại thời điểm đó.

Không chọn sample chậm nhất rồi coi đó là thời gian trung bình. Giữ phân biệt sample với metrics tổng hợp.

Khi đọc plan, tránh suy luận “cost 100 nghĩa là 100 ms”. Một thay đổi cost cần được xem cùng rows, cấu trúc plan, thời gian thực và điều kiện dữ liệu.

## 11. Kiểm tra waits, blocking và connection theo database cụ thể

Database chậm có thể do nhiều cơ chế:

```text
Query dùng CPU nhiều.
Query đọc nhiều dữ liệu từ storage.
Query chờ lock.
Transaction giữ tài nguyên lâu.
Số connection hoặc workload gây cạnh tranh.
Replica hoặc hạ tầng có vấn đề.
```

Datadog Databases view hỗ trợ xem host/cluster và các mục như active connections, top queries, blocking queries theo database được hỗ trợ. [Exploring Database Hosts](https://docs.datadoghq.com/database_monitoring/database_hosts/).

Đối chiếu từng giả thuyết:

| Giả thuyết | Bằng chứng cần tìm |
| --- | --- |
| Lock contention | Query chờ, đối tượng blocking và thời điểm |
| Query plan kém | Plan/rows và thực thi khác baseline |
| Tải tăng | Số calls, tổng query time và tài nguyên |
| Connection pressure | Connection states và giới hạn có liên quan |
| Storage bottleneck | Query waits cùng metrics IO phù hợp |
| Replica khác biệt | Đúng instance mà client đang dùng |

Không dùng CPU database thấp để loại trừ mọi vấn đề database. Query có thể đang chờ lock hoặc IO.

Cũng không dùng connection count cao làm nguyên nhân chắc chắn. Connections có thể nhiều nhưng nhàn rỗi; cần trạng thái, giới hạn và workload.

## 12. Nối DBM với APM để giữ danh tính truy vấn

Datadog có cơ chế correlation DBM–APM bằng propagation thông tin từ ứng dụng tới database theo mode và compatibility. Mode service phục vụ ngữ cảnh service; full có thể hỗ trợ điều tra trace riêng theo integration. Cần setup cả APM và DBM tương ứng. [Correlate DBM and Traces](https://docs.datadoghq.com/database_monitoring/connect_dbm_and_apm/).

Không mặc định bật APM là đã nối được mọi query với DBM.

Khi có liên kết:

1. Mở span database của trace.
2. Xác nhận query/instance liên quan.
3. Chuyển sang dữ liệu DBM tương ứng.
4. Giữ cửa sổ và phạm vi.
5. Đọc metrics lẫn sample phù hợp.
6. Ghi mức liên kết: service hay trace/query cụ thể.

Khi chưa có liên kết, dùng query signature, instance và thời gian làm ngữ cảnh hỗ trợ, nhưng không ghép hai bản ghi chỉ vì chúng có câu SQL trông giống nhau.

Propagation có thể đưa thông tin vào ngữ cảnh database theo cơ chế được tài liệu mô tả. Khi thiết lập, chọn mode phù hợp quyền và chính sách dữ liệu của môi trường; không tự thay cấu hình production trong lúc chỉ cần đọc bằng chứng.

## 13. Đọc network theo đúng cặp client và server

Network Analytics có thể lọc/group traffic theo tags của client và server. Client là bên khởi tạo kết nối; server là bên đáp ứng. Các metrics như RTT và retransmits được xem trên luồng đã chọn. [Network Analytics](https://docs.datadoghq.com/network_monitoring/cloud_network_monitoring/network_analytics/).

Trong ví dụ:

```text
Client: pod checkout-api đang xử lý cohort chậm.
Server: proxy hoặc database instance thực sự nhận kết nối.
Time range: cùng cửa sổ trace và DBM.
```

Nếu giữa ứng dụng và database có proxy, flow từ ứng dụng có thể kết thúc ở proxy. Không tự coi nó là toàn bộ đường tới database.

Nếu có NAT, service mesh hoặc nhiều hop, cần hiểu danh tính nguồn/đích đã được quan sát ở đâu. Một dòng network được group theo service có thể là aggregate của nhiều kết nối.

Đừng xem network toàn cluster rồi kết luận cặp checkout-api → orders-db bình thường. Cần thu hẹp đúng cặp và chiều có liên quan.

## 14. TCP RTT không phải request latency

Trong Datadog, TCP Latency được mô tả là smoothed round-trip time giữa frame gửi và acknowledgement. TCP retransmits là số lần truyền lại được phát hiện; chúng không trực tiếp là tỷ lệ request ứng dụng thất bại. [Network metric definitions](https://docs.datadoghq.com/network_monitoring/cloud_network_monitoring/network_analytics/#metrics).

Một request có thể gồm:

```text
DNS
→ tạo kết nối
→ TLS hoặc xác thực nếu có
→ nhiều lượt gửi/nhận
→ server xử lý
→ truyền kết quả
→ client giải mã
```

Không lấy request duration trừ một giá trị RTT rồi gọi phần còn lại là “thời gian server”. Một request có thể có nhiều round trips, dùng kết nối sẵn hoặc truyền payload lớn.

Tương tự, database query duration ở client và server có ranh giới đo khác nhau. Không trừ p95 client với average server để tính network latency.

Một RTT ổn định giúp làm yếu một giả thuyết cụ thể về tăng độ trễ TCP trên flow quan sát. Nó chưa loại mọi vấn đề DNS, kết nối mới, proxy, TLS, payload hoặc đường mạng chưa được thu thập.

## 15. Dùng nhiều chỉ số mạng để phân biệt cơ chế

| Quan sát | Câu hỏi tiếp theo |
| --- | --- |
| RTT tăng cùng cohort chậm | Có cùng cặp client/server và cùng zone không? |
| Retransmits tăng | Lượng traffic, vị trí quan sát và lỗi kết nối có đổi không? |
| Connection errors tăng | Đích có đang nhận kết nối và routing có đúng không? |
| Throughput tăng | Payload hoặc khối lượng dữ liệu có đổi không? |
| Nhiều kết nối mới | Pool/reuse hoặc deployment có thay đổi không? |
| Không có flow tới đích | Query không chạy, scope sai hay thiếu coverage? |

Không suy ra nguyên nhân vật lý từ một chỉ số. Retransmits có thể chỉ ra hiện tượng giao tiếp cần điều tra thêm, không tự xác định thiết bị hoặc policy gây ra.

Không chia retransmits cho request count rồi gọi đó là packet loss rate. Đơn vị khác nhau và một request có thể dùng nhiều packets.

Khi so baseline, giữ traffic và loại kết nối tương đối phù hợp. Một cửa sổ ít kết nối dài có thể khác với cửa sổ nhiều kết nối ngắn dù tổng request gần nhau.

## 16. Kiểm tra DNS khi lỗi xảy ra trước query

DNS Monitoring trong CNM cung cấp dữ liệu như query rate, response time, errors và mối quan hệ client–DNS server theo nguồn được thu thập. Có prerequisites riêng về Agent/CNM. [DNS Monitoring](https://docs.datadoghq.com/network_monitoring/dns/).

Một nhánh điều tra:

```text
Ứng dụng báo không resolve được hostname.
DBM không thấy query tương ứng.
Network tới database không có kết nối mới như kỳ vọng.
```

Điều đó gợi ý kiểm tra trước bước thực thi query, chẳng hạn resolution hoặc thiết lập kết nối. Nó chưa đủ để gọi database khỏe toàn bộ; chỉ nói query cụ thể có thể chưa tới server.

Khi xem DNS, xác nhận:

- Client bị ảnh hưởng.
- Tên miền đang truy vấn.
- DNS server được dùng.
- Loại lỗi hoặc timeout quan sát.
- Thời điểm và độ bao phủ.
- Client có dùng cache hay cơ chế resolver khác không.

Một DNS lỗi có thể ảnh hưởng nhiều dependency cùng lúc. Nhưng một domain lỗi riêng không nên được mở rộng thành “toàn network hỏng” nếu các đường khác vẫn bình thường.

Không dùng DNS metric của một host khác để giải thích request đang điều tra mà chưa xác nhận resolver path.

## 17. Tình huống chính: database span dài nhưng chờ ở ứng dụng

Dữ liệu giả định ban đầu:

```text
Endpoint tạo đơn có p95 khoảng 2,4 giây, trước đó khoảng 300 ms.
Lượng request gần baseline.
Một parent span do ứng dụng tạo cho thao tác dữ liệu chiếm khoảng 2,1 giây.
CPU process không tăng rõ khi so workload tương đồng.
```

Parent span trong ví dụ được định nghĩa bao quanh lấy connection, query và mapping. Đây không phải giả định về mọi database span tự động.

Bốn giả thuyết:

| Mã | Giả thuyết |
| --- | --- |
| H1 | Method mới tiêu CPU nhiều |
| H2 | Query ở database server chậm |
| H3 | Đường TCP tới database chậm |
| H4 | Request chờ connection trước khi query |

Nếu chỉ nhìn parent span 2,1 giây, H2 và H3 có thể trông hợp lý. Cần thêm nguồn để phân biệt.

## 18. Đối chiếu profiles trong tình huống

Quan sát giả định:

- CPU profile không cho thấy CPU work của đường xử lý tăng đủ để giải thích mức chậm.
- Wall-time/timeline phù hợp cho thấy hoạt động chờ ở đường lấy connection.
- Pool metric báo các connections đang dùng chạm giới hạn 20.
- Pending requests chờ pool tăng trong cùng cửa sổ.

Cách diễn giải:

> Bằng chứng hiện tại làm H4 đáng ưu tiên. H1 chưa được hỗ trợ trong phạm vi process/profile đã chọn.

Không ghi “CPU hoàn toàn không liên quan”. Profile có độ bao phủ và sampling; process cũng có thể chịu scheduling hoặc giới hạn tài nguyên cần kiểm tra riêng.

Để nối với request, đội bổ sung hoặc dùng instrumentation đã có cho thời gian lấy connection. Trong một trace minh họa:

| Phần được instrument trong ví dụ | Thời gian |
| --- | ---: |
| Lấy connection | 1,85 s |
| Driver thực hiện query | 90 ms |
| Mapping/đoạn còn lại đã xác định | Khoảng 160 ms |
| Parent thao tác dữ liệu | Khoảng 2,1 s |

Bảng chỉ được cộng theo các đoạn tuần tự đã được xác nhận trong ví dụ. Không áp dụng phép cộng này cho spans có overlap hoặc phạm vi cha/con khác.

Số liệu cho thấy phần lớn thời gian của đoạn này nằm trước query. Đây là bằng chứng phân biệt mạnh hơn một parent span dài đứng riêng.

## 19. Đối chiếu DBM trong tình huống

Đội chọn đúng query và instance mà request dùng. Dữ liệu minh họa:

```text
Query metrics không có mức tăng latency tương xứng với request.
Sample liên quan được quan sát có thời gian server ở mức hàng chục ms.
Không thấy blocking phù hợp với nhóm request đang chờ pool.
```

Cách ghi:

> Chưa có bằng chứng query execution tại server giải thích phần chờ 1,85 giây trước khi lấy được connection. H2 giảm ưu tiên cho cohort này; vẫn giữ scope và giới hạn query metrics/samples.

Không suy ra database không có vấn đề nào khác. DBM có thể chỉ cho thấy một phần queries hoặc instance được chọn.

Nếu query metrics tăng do số calls tăng nhưng latency mỗi query ổn định, đó là thay đổi về workload, không phải cùng một kết luận với “mỗi query chậm hơn”.

Cũng không lấy một sample 80 ms rồi trừ khỏi driver span 90 ms để tuyên bố 10 ms là network. Ranh giới, sample và timestamp có thể không tương đương đến mức đó.

## 20. Đối chiếu network trong tình huống

Đội chọn flow từ pod bị ảnh hưởng tới database/proxy đúng đích.

Quan sát minh họa:

```text
TCP RTT trên flow đã chọn gần baseline.
Không thấy mức tăng retransmits hoặc lỗi kết nối phù hợp trong nguồn đang có.
Lượng dữ liệu không đổi đáng kể cho cohort so sánh.
```

Cách ghi:

> H3 về tăng độ trễ TCP trên flow đã quan sát hiện chưa được hỗ trợ. Kết quả này phù hợp với việc request đang đợi tài nguyên cục bộ trước khi gửi query.

Giới hạn vẫn cần nói rõ:

- Chưa loại mọi vấn đề DNS hoặc kết nối mới.
- Chưa đánh giá mọi đường network ngoài flow này.
- Không có lỗi trong aggregate không chứng minh mọi packet đều tốt.
- Không đánh giá đường payment nếu chỉ xem đường database.

Không mở rộng kết luận sang toàn mạng của tổ chức.

## 21. Tìm lý do connection bị giữ lâu

H4 đã được hỗ trợ nhưng “pool đầy” vẫn có thể là triệu chứng trung gian.

Cần hỏi:

- Có connection leak không?
- Transaction giữ connection trong lúc chờ một API khác không?
- Traffic tăng vượt thiết kế pool không?
- Query hoặc transaction riêng nào kéo dài không?
- Cấu hình pool có thay đổi không?
- Connection có được trả khi xảy ra exception không?
- Một background task có dùng chung pool không?

Trong ví dụ, trace khác và kiểm tra code cho thấy một transaction giữ connection trong lúc chờ payment-api. Đây là bằng chứng mới, cần được ghi riêng.

Chuỗi giả thuyết đã được củng cố:

```text
Connection được giữ trong lúc chờ lời gọi ngoài
→ thời gian giữ connection tăng
→ số connection sẵn có giảm
→ request mới đợi pool
→ parent data operation và latency request tăng
```

Mỗi mũi tên cần dữ liệu hoặc kiểm tra cơ chế phù hợp. Chỉ thấy pool đầy chưa đủ để khẳng định connection leak.

Tăng kích thước pool có thể giảm chờ tạm thời trong một số điều kiện nhưng cũng tăng tải lên database. Không chọn thao tác đó chỉ vì một gauge chạm trần mà chưa hiểu cơ chế và năng lực dependency.

Việc sửa vòng đời transaction hoặc cách dùng connection phải giữ đúng yêu cầu nghiệp vụ và nhất quán dữ liệu, theo thiết kế của hệ thống.

## 22. Ma trận bằng chứng sau điều tra

| Giả thuyết | Bằng chứng hỗ trợ | Bằng chứng làm yếu đi hoặc giới hạn | Bước tiếp |
| --- | --- | --- | --- |
| H1: CPU work tăng | Chưa có dấu hiệu rõ | CPU/profile tương đồng, còn giới hạn coverage | Giữ theo dõi nếu workload đổi |
| H2: Query server chậm | Có đoạn dữ liệu dài ở parent span | Query execution không giải thích phần chờ trước pool | Xem query/transaction khác nếu cần |
| H3: TCP tới DB chậm | Chưa có dấu hiệu trên flow đã chọn | RTT/errors gần baseline; chưa phủ mọi cơ chế | Chỉ mở rộng khi có dấu hiệu cụ thể |
| H4: Chờ pool | Acquisition timing, wall profile, pending pool | Cần tìm lý do connection bị giữ | Kiểm tra transaction/lifecycle |
| Nguyên nhân giữ connection | Code và trace cho thấy chờ API ngoài trong vòng đời liên quan | Cần xác nhận mức phổ biến | So nhiều request và hành vi sau sửa |

Ma trận giúp người tiếp nhận hiểu vì sao hướng điều tra thay đổi. Nó cũng ngăn việc một giả thuyết bị xem là đã loại vĩnh viễn chỉ vì chưa thấy bằng chứng trong một cửa sổ.

Dùng các trạng thái như “được hỗ trợ”, “giảm ưu tiên”, “chưa có dữ liệu” và “chưa phân biệt được”. Không gán phần trăm tin cậy tùy ý nếu không có phương pháp để tính.

## 23. Tình huống khác: CPU hotspot thật

Giả sử dữ liệu khác cho thấy:

```text
Request chậm ở đoạn xử lý nội bộ.
CPU work trên workload tương đồng tăng.
CPU profile xuất hiện hotspot ở bước biến đổi dữ liệu.
DB query latency và network flow liên quan gần baseline.
```

Đây là chuỗi hỗ trợ giả thuyết xử lý CPU hơn tình huống chờ pool.

Bước phân biệt:

1. Xác nhận hotspot thuộc endpoint/cohort cần điều tra.
2. So số lần gọi và kích thước dữ liệu.
3. Xem thay đổi thuật toán hoặc vòng lặp.
4. Phân biệt self cost và cost từ lời gọi con.
5. Xác minh có thể giảm công việc mà giữ kết quả đúng.
6. Đo CPU, latency và throughput sau thay đổi.

Không tối ưu method chỉ vì nó đứng đầu profile. Một method thường xuyên được gọi có thể đứng đầu do lưu lượng lớn và vẫn cần thiết. Cần xét chi phí trên tác vụ, mục tiêu latency và khả năng thay đổi.

Cũng không loại toàn bộ ứng dụng ngoài hotspot khỏi điều tra nếu profile chỉ đại diện một process trong fleet.

## 24. Tình huống khác: database wait hoặc network có bằng chứng mạnh hơn

Với database wait:

```text
Driver/query span chậm.
DBM đúng query/instance cho thấy wait hoặc blocking phù hợp.
Client profile cho thấy chờ kết quả.
Flow network không có thay đổi tương xứng trong phạm vi đã kiểm tra.
```

Hướng ưu tiên là cơ chế query/transaction/server, với bằng chứng blocking hoặc waits cụ thể.

Với network:

```text
Request chậm tập trung ở một cặp source/destination hoặc zone.
Server-side query thực thi không thay đổi tương xứng.
Network RTT hoặc connection errors tăng đúng flow.
Các request đi đường khác có hành vi tốt hơn.
```

Hướng ưu tiên là đường kết nối, routing hoặc thành phần trên đường đó. Vẫn cần xác định vị trí/cơ chế; không tự quy cho một thiết bị chỉ từ dữ liệu aggregate.

Trong cả hai tình huống, hãy tìm cohort đối chứng phù hợp. Một region khỏe hoặc phiên bản không bị ảnh hưởng có thể giúp phân biệt, nhưng phải xem khác biệt tải và topology.

## 25. Đọc bằng chứng âm tính theo độ bao phủ

“Không thấy” có nhiều nghĩa:

| Quan sát | Chưa thể tự kết luận |
| --- | --- |
| Không có profile liên quan | Request không có vấn đề CPU/chờ |
| Không thấy query trong samples | Query chưa chạy |
| Không thấy network error | Toàn bộ đường mạng không có vấn đề |
| Không có DBM–trace link | Hai nguồn chắc chắn không liên quan |
| CPU average bình thường | Mọi thread/core đều không giới hạn |
| Không có DNS query mới | DNS không liên quan, bất kể cache/path |
| Profile không có frame mong đợi | Method không chạy trong mọi request |

Trước khi dùng một kết quả để loại giả thuyết, kiểm tra:

- Nguồn đã bật và có dữ liệu mới chưa?
- Cửa sổ có chứa request không?
- Process/instance/flow đã chọn có đúng không?
- Profile type có đo điều kiện đó không?
- Sampling và aggregate có thể bỏ qua sự kiện ngắn không?
- Tag hoặc topology có khoảng trống nào?
- Có nguồn độc lập nào xác nhận cùng kết luận?

Một kết quả âm tính có phạm vi rõ vẫn có giá trị. Chỉ cần không mở rộng nó vượt dữ liệu.

## 26. Xác minh sau thay đổi bằng cả cơ chế và kết quả người dùng

Nếu đội thực hiện một thay đổi theo quyền và runbook, xác minh hai lớp:

| Lớp | Ví dụ kiểm tra |
| --- | --- |
| Cơ chế | Pool wait giảm, blocking giảm, CPU work giảm hoặc flow lỗi cải thiện |
| Kết quả | Request latency/error và tác vụ nghiệp vụ đạt tiêu chí |

Với tình huống chờ pool:

1. Xác nhận thay đổi áp dụng đúng version và phạm vi.
2. So workload và cơ cấu request.
3. Xem thời gian giữ/lấy connection.
4. Xem pending pool và số connection dùng.
5. Đối chiếu query latency và network để phát hiện tác động mới.
6. Xem request latency, error và kết quả nghiệp vụ.
7. Theo dõi đủ điều kiện từng làm lỗi xuất hiện.

Nếu pool wait giảm vì traffic biến mất, chưa chứng minh phục hồi. Nếu CPU giảm vì bỏ qua một phần xử lý cần thiết, chưa đạt mục tiêu.

Không gọi một biện pháp tăng timeout là đã sửa nguyên nhân khi request vẫn chờ lâu tương tự. Nó có thể thay đổi biểu hiện lỗi, cần được mô tả theo đúng tác động.

Giữ cửa sổ, nguồn và giới hạn trong note sau thay đổi để người khác so lại.

## 27. Lưu hồ sơ điều tra có thể bàn giao

Mẫu gợi ý:

```text
Triệu chứng:
Endpoint/cohort và thời điểm.

Phạm vi:
Service, env, version, process/pod, database và flow.

Giả thuyết ban đầu:
CPU / query / network / pool hoặc cơ chế khác.

Bằng chứng:
- Trace và span boundaries.
- Profile type, cửa sổ và workload.
- DBM query identity/instance và metrics/samples.
- Network client/server và chỉ số được đọc.

Kết quả:
Giả thuyết nào được hỗ trợ, giảm ưu tiên hoặc chưa phân biệt được.

Cơ chế được xác nhận:
Các bước có bằng chứng trực tiếp hoặc suy luận được nêu rõ.

Hành động:
Đã thực hiện theo quy trình nào, ở phạm vi nào, nếu có.

Xác minh:
Dữ liệu cơ chế và kết quả người dùng sau thay đổi.

Giới hạn:
Nguồn thiếu, sampling, topology hoặc nhóm chưa được kiểm tra.

Bước tiếp:
Owner và câu hỏi cần giải quyết.
```

Một link profile nên có mô tả type và điều quan sát. Một link query nên chỉ đúng signature/instance. Một link network nên chỉ đúng client/server và time range.

Không đưa toàn bộ query parameters nhạy cảm hoặc payload request vào note chỉ để tăng chi tiết. Chọn định danh và dữ liệu cần thiết cho câu hỏi.

## 28. Thực hành kiểm chứng ba giả thuyết

Dùng service hoặc dữ liệu học tập đã được phép quan sát. Không cần tạo tải hay thay đổi database thật để có tình huống.

### Bước 1: Chọn một request hoặc cohort chậm

Ghi service, endpoint, version, region và cửa sổ. Đọc span boundaries.

### Bước 2: Đặt ít nhất ba giả thuyết

Chọn CPU, database, network hoặc chờ tài nguyên ứng dụng. Mỗi giả thuyết có một dấu hiệu hỗ trợ và một phép kiểm tra phân biệt.

### Bước 3: Xem profile phù hợp

Ghi type, process, thời gian, workload và giới hạn. Nếu không có profile type cần thiết, nêu điều chưa thể trả lời.

### Bước 4: Xem database

Chọn đúng instance/query. Phân biệt metrics với sample, average với outlier và server time với client time.

### Bước 5: Xem network

Chọn đúng cặp client/server. Đọc RTT, retransmits hoặc errors theo ngữ nghĩa; ghi hop/proxy chưa được bao phủ.

### Bước 6: Lập ma trận bằng chứng

Nêu kết quả cho từng giả thuyết. Không cần chọn một nguyên nhân cuối nếu dữ liệu chưa phân biệt được.

### Bước 7: Đề xuất bước tiếp

Chọn phép kiểm tra có khả năng giảm bất định nhiều nhất. Nếu đề xuất thay đổi, mô tả target, quyền cần thiết và tiêu chí xác minh theo quy trình của đội.

Sản phẩm bài thực hành là một ma trận có liên kết dữ liệu và một chuỗi giải thích với giới hạn rõ. Số lượng công cụ đã mở không phải tiêu chí hoàn tất.

## 29. Những suy luận dễ sai

| Suy luận | Cách sửa |
| --- | --- |
| “DB span dài nghĩa là database server chậm” | Đọc boundary, pool wait và query data |
| “CPU profile không có hotspot thì request không chờ” | Chọn profile type đo chờ phù hợp |
| “Frame cha rộng cộng frame con là tổng chi phí” | Phân biệt inclusive và self cost |
| “Profile process là profile của mọi request” | Kiểm tra liên kết và workload đồng thời |
| “Query chậm nhất gây tải lớn nhất” | Xem cả số calls và tổng thời gian |
| “Plan cost là milliseconds” | Đọc đơn vị và so với thời gian thực |
| “Không có sample nghĩa là query không chạy” | Xem giới hạn snapshot và nguồn metrics |
| “Client duration trừ server average là network” | Không trừ khác ranh giới và phân bố |
| “RTT là thời gian request HTTP/SQL” | Phân biệt TCP với ứng dụng |
| “Retransmits/request là packet loss rate” | Giữ đúng đơn vị và mẫu số |
| “Pool đầy thì chỉ cần tăng pool” | Tìm lý do giữ connection và năng lực dependency |
| “Không thấy network lỗi thì loại toàn bộ mạng” | Ghi đúng flow, cửa sổ và độ bao phủ |
| “Action thành công nghĩa là request đã phục hồi” | Xác minh cơ chế cùng kết quả người dùng |

Profiles, database và network tạo giá trị khi chúng giúp trả lời những câu hỏi khác nhau trong cùng một giả thuyết. Giữ đúng đối tượng, thời gian và ranh giới đo giúp đội đi từ “có một đoạn chậm” tới một giải thích có thể kiểm tra, rồi xác nhận kết quả sau khi xử lý.
