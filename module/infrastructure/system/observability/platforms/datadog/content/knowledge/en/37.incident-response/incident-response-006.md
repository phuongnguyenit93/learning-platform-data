# Phối hợp điều tra và ghi nhận mốc thời gian có bằng chứng

Một timeline hữu ích phải giúp người đọc biết điều gì xảy ra, đội biết điều đó từ đâu và đã quyết định làm gì tại thời điểm ấy. Danh sách tin nhắn theo thứ tự thời gian chưa đủ nếu không có phạm vi dữ liệu, nguồn bằng chứng hoặc sự phân biệt giữa dữ kiện và giả thuyết.

Trong Datadog Incident Management, timeline ghi lại các hoạt động và cập nhật của incident theo thời gian. Người xử lý có thể bổ sung ghi chú, đồ thị và liên kết để giữ kết quả điều tra bên cạnh các thay đổi trạng thái đã được ghi nhận. [Timeline](https://docs.datadoghq.com/incident_response/incident_management/investigate/timeline/)

Bài này dùng tình huống minh họa `checkout-api`, `env:prod`, vùng A có độ trễ và số lần gửi đơn thất bại tăng. Tên bằng chứng, thời gian và số liệu bên dưới được tạo để học cách phối hợp, không mô tả một sự cố đang diễn ra.

## 1. Thiết lập một ngữ cảnh điều tra chung

Khi nhiều người cùng mở Datadog, họ có thể nhìn những tập dữ liệu khác nhau mà không nhận ra. Một người xem APM production, người khác mở log staging; một dashboard dùng 30 phút gần nhất, còn trace được chọn thuộc một giờ trước. Nếu đưa các phát hiện đó vào cùng timeline mà thiếu scope, đội dễ ghép thành một câu chuyện sai.

Trước khi chia nhánh, ghi một bản trạng thái ngắn:

```text
Incident: <ID và URL>
Service đang điều tra: checkout-api
Environment: prod
Phạm vi đã xác nhận: vùng A, hành trình gửi đơn
Khoảng cần xem ban đầu: 08:45–09:15, UTC+07:00
Ảnh hưởng đã biết: <dữ kiện hiện có>
Điều chưa biết: <phạm vi, nguyên nhân hoặc mức ảnh hưởng còn thiếu>
IC và đầu mối tổng hợp: <người phụ trách>
```

Đây là mẫu nội dung, không phải payload API hay các field bắt buộc phải có trên tài khoản Datadog. Khi phạm vi thay đổi, cập nhật trạng thái chung và ghi mốc thay đổi để người đang điều tra biết cần mở rộng hoặc thu hẹp query.

### Chia nhánh theo câu hỏi có đầu ra

| Nhánh điều tra | Câu hỏi | Đầu ra đưa về ngữ cảnh chung |
|---|---|---|
| Metrics và APM | Service, endpoint, version hoặc vùng nào suy giảm? | Đồ thị có query/scope, mẫu số và khoảng thời gian |
| Logs và trace | Lỗi hoặc thời gian chờ xảy ra ở đâu trong lần xử lý cụ thể? | Bản ghi liên quan, định danh tương quan và giới hạn đại diện |
| Dependency/hạ tầng | Áp lực hoặc bất thường nào có thể giải thích hành vi? | Dữ liệu đúng thành phần và diễn biến trước/sau |
| Thay đổi | Deployment, cấu hình hoặc sự kiện nào gần thời điểm suy giảm? | Mốc từ nguồn thay đổi và phạm vi version thực sự hoạt động |
| Ảnh hưởng người dùng | Kết quả nào bị lỗi hoặc chậm và còn diễn ra không? | Phép đo hoặc báo cáo có thời gian, đối tượng và phương pháp xác minh |

Giao mỗi nhánh cho một người chính và hẹn mốc cập nhật. Một nhánh có thể cần nhiều người hỗ trợ, nhưng phải rõ ai trả kết quả. Không cần đợi tất cả nhánh hoàn tất mới giảm ảnh hưởng nếu đã có đủ căn cứ và quy trình vận hành phù hợp.

## 2. Tách dữ kiện, giả thuyết, quyết định và kết quả

Mỗi loại ghi nhận có vai trò khác nhau:

| Loại mục | Ví dụ | Bằng chứng hoặc ngữ cảnh đi kèm |
|---|---|---|
| Quan sát | Error rate của checkout vùng A tăng trong khoảng 09:00–09:05 | Query, tổng request, số lỗi, time range và đồ thị |
| Giả thuyết | Bản triển khai mới có thể làm tăng thời gian chờ pool | Những dữ kiện hỗ trợ, phần cần kiểm tra và người phụ trách |
| Quyết định | Chọn một biện pháp giảm ảnh hưởng theo runbook | Lý do, phạm vi, người thực hiện và điều kiện kiểm chứng |
| Hành động | Bắt đầu áp dụng biện pháp lúc 09:15 | Ai làm, thay đổi gì, đích nào và kết quả thao tác |
| Kiểm chứng | Sau 09:20, tỷ lệ tốt phục hồi trong tập đo đã định | Cửa sổ sau hành động, mẫu số và bằng chứng người dùng |
| Điều chỉnh nhận định | Trace mới không hỗ trợ giả thuyết ban đầu trong phạm vi đã kiểm tra | Dữ liệu mới và phần kết luận được thay đổi |

Một note “09:05: deployment gây lỗi” gộp quan sát thời gian và kết luận nguyên nhân mà chưa chỉ ra bước chứng minh. Có thể viết rõ hơn:

```text
[Quan sát] APM cho thấy version mới nhận request trước thời điểm lỗi tăng.
[Giả thuyết] Thay đổi code hoặc cấu hình đi cùng version có thể liên quan.
[Việc tiếp theo] So sánh cùng endpoint và nhóm traffic giữa hai version.
```

Thời gian gần nhau là căn cứ để điều tra, không tự là bằng chứng nhân quả. Nếu cả bản cũ lẫn bản mới cùng suy giảm sau một thay đổi downstream, cần xem lại giả thuyết thay vì chỉ giữ câu chuyện “vừa deploy nên chắc do deploy”.

### Kết luận phải giữ nguyên giới hạn của dữ liệu

Một trace có thể chứng minh một request đã chờ ở một bước, nhưng chưa chứng minh mọi request đều gặp cùng vấn đề. Một log báo timeout cho biết một điều kiện đã xảy ra ở nguồn đó; chưa tự chỉ ra lỗi gốc nằm ở caller, mạng hay service đích.

Ghi rõ tập quan sát, cách chọn mẫu và phần chưa nhìn thấy. “Không tìm thấy lỗi loại X trong query này” khác với “lỗi X không tồn tại”. Nếu query, retention hoặc sampling làm giới hạn phạm vi, đưa giới hạn đó vào note để các nhánh khác đọc đúng mức khẳng định.

## 3. Dùng thời gian có nguồn và có múi giờ

Trong điều tra, ít nhất ba loại mốc cần được tách:

| Mốc | Ý nghĩa | Cách dùng |
|---|---|---|
| Thời điểm sự kiện | Nguồn cho biết việc xảy ra lúc nào | Sắp chuỗi diễn biến khi timestamp đáng tin cậy |
| Thời điểm tiếp nhận/hiển thị | Dữ liệu đến đường thu thập hoặc xuất hiện trong công cụ | Hiểu độ trễ telemetry, không tự thay thời điểm xảy ra |
| Thời điểm quan sát/ghi nhận | Người xử lý phát hiện hoặc viết note | Hiểu đội biết gì và quyết định lúc nào |

Ví dụ, một lỗi có timestamp nguồn 09:02 nhưng đến 09:09 người xử lý mới tìm được; note được ghi lúc 09:10. Nếu chỉ ghi “09:10: lỗi bắt đầu”, timeline sẽ nhầm thời điểm biết với thời điểm xảy ra.

Một ghi nhận đầy đủ có thể là:

```text
Sự kiện nguồn: 2026-11-29T09:02:00+07:00
Người xử lý quan sát: 2026-11-29T09:09:00+07:00
Note được bổ sung: 2026-11-29T09:10:00+07:00
Nguồn: <URL hoặc ID bản ghi>
Diễn giải: Lỗi đã có trong nguồn lúc 09:02; chưa xác định đây là lần đầu tiên.
```

Dùng timestamp có offset hoặc quy định rõ múi giờ chung của bảng. `2026-11-29T09:02:00+07:00` và `2026-11-29T02:02:00Z` biểu diễn cùng thời điểm. Một chuỗi “09:02” riêng lẻ dễ bị hiểu khác khi người tham gia ở nhiều múi giờ hoặc khi xem lại ngày khác.

### Không tạo độ chính xác vượt dữ liệu

Nếu đồ thị chỉ cho thấy bucket một phút đầu tiên tăng cao, hãy ghi “bất thường xuất hiện trong bucket hoặc khoảng này”, chưa khẳng định chính xác giây bắt đầu. Nếu đồng hồ nguồn có sai lệch, ghi phần không chắc chắn và tìm thêm dữ liệu tương quan trước khi sắp hai sự kiện rất gần nhau theo thứ tự tuyệt đối.

Có thể dùng khoảng ước tính khi cần, kèm căn cứ như báo cáo người dùng hoặc bucket metric. Cập nhật mốc khi có bằng chứng tốt hơn, đồng thời giữ lý do điều chỉnh để người đọc không nhầm mốc ước tính ban đầu với dữ kiện chính xác có sẵn ngay từ đầu.

## 4. Ghi vào timeline Datadog theo đúng loại thông tin

Mở incident cần điều tra và chọn **Timeline**. Đọc các mục đã có trước khi thêm note, đặc biệt là cập nhật trạng thái, severity, ảnh hưởng và những hành động đội đã ghi nhận. Datadog phân biệt responder note với các cập nhật incident, tích hợp, task và thông báo trong timeline. [Timeline](https://docs.datadoghq.com/incident_response/incident_management/investigate/timeline/)

Khi thêm ghi chú, viết một diễn biến hoặc một kết quả đủ rõ để người khác dùng được:

```text
[Quan sát E01] Error rate checkout-api/prod/vùng A tăng trong 09:00–09:05.
Phạm vi: cùng endpoint và tập request đủ điều kiện theo query đính kèm.
Bằng chứng: <graph URL>, <query hoặc mô tả phép đo>, <số lượng liên quan>.
Chưa biết: bắt đầu chính xác ở giây nào; ảnh hưởng ngoài vùng A chưa xác nhận.
Người kiểm tra: Linh. Bước tiếp theo: đối chiếu version và trace.
```

`E01` là quy ước bằng chứng của ví dụ, không phải field bắt buộc hoặc ID tự sinh của Datadog. Đội có thể dùng quy ước khác miễn người đọc nối được nhận định về đúng nguồn.

Responder note hỗ trợ chọn timestamp lúc tạo để ghi nhận diễn biến trước đó; người viết có thể sửa nội dung hoặc timestamp note của mình. Khi bổ sung muộn, ghi cả thời điểm diễn biến và lúc đội tìm thấy bằng chứng trong nội dung. [Timeline](https://docs.datadoghq.com/incident_response/incident_management/investigate/timeline/)

### Chỉnh mốc khi có căn cứ, giữ lý do thay đổi

Giả sử ban đầu ước tính ảnh hưởng từ 09:05 vì đó là lúc monitor báo. Sau đó tìm thấy request không tốt từ 09:01. Bổ sung bằng chứng mới, nêu mốc nào được điều chỉnh và phần chưa chắc chắn. Không sửa tất cả note cũ thành một câu chuyện như thể đội đã biết 09:01 ngay khi bắt đầu.

Mục cập nhật property được sản phẩm ghi tự động có ý nghĩa khác với một responder note được đặt thời gian cho diễn biến trước đó. Khi đọc lại, xem content type và nguồn thay vì coi mọi timestamp trong timeline là cùng một loại sự kiện.

Các mốc `declared`, `detected`, `resolved` của incident cũng có định nghĩa phục vụ analytics. Chúng không đồng nghĩa tự động với lần đầu người dùng bị ảnh hưởng; phải đọc riêng phần impact và nguồn khai báo. [Analytics and Reporting](https://docs.datadoghq.com/incident_response/incident_management/analytics_and_reporting/)

### Thu thập graph và liên kết qua Clipboard

Datadog Clipboard giúp gom graph và link rồi xuất sang incident. Clipboard cá nhân không tự sao chép query text hoặc event JSON, vì vậy cần giữ thêm phần ngữ cảnh bằng văn bản khi dữ liệu đó quan trọng. [Datadog Clipboard](https://docs.datadoghq.com/dashboards/guide/datadog_clipboard/)

Khi dùng Clipboard hoặc action từ graph:

1. Chọn đúng service/env và time range ở nguồn.
2. Kiểm tra đơn vị, nhóm và phép tổng hợp của graph.
3. Thêm graph hoặc link liên quan vào đúng incident.
4. Đọc lại mục được thêm và bổ sung câu nó hỗ trợ kết luận nào.
5. Kiểm tra người khác trong nhóm mở được nguồn để tiếp tục điều tra.

Một graph tự nó có thể không giải thích vì sao quan trọng. Viết câu kết luận đúng mức ngay cạnh nó, chẳng hạn “chỉ vùng A tăng lỗi trong tập request được tính” thay vì “xem graph”.

Nếu làm việc qua Slack đã tích hợp, kiểm tra chế độ đồng bộ mà tổ chức bật: mirror mọi tin nhắn và chọn từng tin đưa vào timeline là hai cách khác nhau. Đừng mặc định mọi kết quả trong chat đã được lưu vào hồ sơ incident. [Integrate Slack with Datadog Incident Management](https://docs.datadoghq.com/incident_response/incident_management/setup_and_configuration/integrations/slack/)

## 5. Giữ một gói bằng chứng có thể đọc lại

Một URL động hoặc ảnh chụp không có query có thể thiếu ngữ cảnh khi người khác mở sau đó. Với bằng chứng quan trọng, giữ các thành phần đủ để giải thích và tái kiểm tra:

| Thành phần | Cần ghi |
|---|---|
| Định danh nguồn | Monitor ID/group, URL graph, log/trace ID hoặc bản ghi thay đổi |
| Phạm vi | Service, env, region, resource, version và bộ lọc quan trọng |
| Khoảng thời gian | Mốc bắt đầu/kết thúc tuyệt đối, múi giờ và thời điểm quan sát |
| Phép đo | Metric/query, đơn vị, aggregation, rollup, tử/mẫu nếu là tỷ lệ |
| Kết quả thấy được | Giá trị hoặc hiện tượng cụ thể, có số lượng khi cần |
| Giới hạn | Sampling, thiếu dữ liệu, nguồn đến trễ hoặc mức ước tính |
| Kết luận hỗ trợ | Điều đã xác nhận và điều chưa đủ căn cứ |

Có thể dùng một mẫu nội dung như sau:

```yaml
evidence_id: E01
kind: metric_observation
scope:
  service: checkout-api
  env: prod
  region: region-a
time_range:
  from: "2026-11-29T09:00:00+07:00"
  to: "2026-11-29T09:05:00+07:00"
observed_at: "2026-11-29T09:08:00+07:00"
source: "<URL graph hoặc bản ghi>"
query_and_aggregation: "<query và cách tổng hợp thực tế>"
finding: "<hiện tượng và số liệu đọc được>"
limits: "<giới hạn nguồn dữ liệu>"
next_check: "<việc cần kiểm tra tiếp>"
```

Mẫu này chỉ để tổ chức note; không phải cấu hình Agent, schema incident hoặc API payload. Với một note nhỏ, dùng vài dòng văn bản cũng được nếu vẫn giữ các thông tin cần thiết.

### Link sống và hình lưu lại có vai trò khác nhau

Link tới explorer hỗ trợ tiếp tục lọc, tìm thêm dữ liệu và kiểm tra giả thuyết. Hình lưu lại giữ cách dữ liệu được hiển thị ở một thời điểm. Hình không tự bảo tồn toàn bộ dữ liệu thô; link cũng có thể không còn trả dữ liệu khi nguồn đã hết retention.

Datadog hiện mô tả graph cell có tương tác đầy đủ trong 24 giờ sau khi thêm; sau đó được thay bằng ảnh tĩnh để giữ phần hình đã hiển thị. Không coi cơ chế đó là bản lưu toàn bộ logs hoặc traces liên quan. [Timeline](https://docs.datadoghq.com/incident_response/incident_management/investigate/timeline/)

Chọn lượng bằng chứng đủ cho nhận định. Một vài trace đại diện có giải thích thường hữu ích hơn hàng loạt link không phân loại. Giữ các định danh tương quan cần thiết, đồng thời chỉ đưa nội dung phù hợp phạm vi người tham gia; không sao chép nguyên payload giao dịch nếu phần đó không phục vụ kết luận đang ghi.

## 6. Đọc metric, log và trace theo độ phân giải thực tế

### Metric: giữ aggregation và mẫu số

Đồ thị đã tổng hợp có thể làm đỉnh ngắn bị làm nhẹ hoặc ghép nhiều nguồn vào cùng một đường. Datadog dùng rollup theo thời gian; cách hiển thị và time range có thể làm độ phân giải thay đổi. [Rollup](https://docs.datadoghq.com/dashboards/functions/rollup/)

Khi timeline nói “tỷ lệ lỗi tăng”, bổ sung tập request và thời gian dùng để tính. 10 lỗi trên 20 request khác với 10 lỗi trên 100.000 request. Khi nói “đỉnh bắt đầu lúc 09:00”, kiểm tra đó là nhãn bucket, một điểm lấy mẫu hay mốc sự kiện riêng.

Một graph lúc xem 30 phút và cùng graph lúc xem 30 ngày có thể gộp dữ liệu khác nhau. Khi dùng nó làm bằng chứng, giữ khoảng cố định và độ phân giải đủ để hỗ trợ nhận định; không suy ra diễn biến theo giây từ bucket lớn.

### Log: xác minh timestamp đang dùng

Datadog có thể dùng thời gian tiếp nhận nếu thời gian trong nội dung log chưa được đưa vào trường date đúng cách. Timestamp lưu ở UTC và được hiển thị theo múi giờ người dùng. Vì vậy, cần kiểm tra parsing, date mapping và timezone khi thứ tự log không như dự kiến. [Logs Not Showing the Expected Timestamp](https://docs.datadoghq.com/logs/guide/logs-not-showing-expected-timestamp/)

Nếu phát hiện date parsing sai trong lúc điều tra, ghi giới hạn của dữ liệu hiện có. Sửa pipeline chỉ tác động log mới theo đường ingestion, không tự sửa mọi bản ghi lịch sử. [Logs Not Showing the Expected Timestamp](https://docs.datadoghq.com/logs/guide/logs-not-showing-expected-timestamp/)

### Trace: nối bản ghi nhưng không phóng đại độ bao phủ

Trace/span ID cùng service, env và version giúp nối log với request được quan sát. Logs và traces có thể được sampling riêng; một log có trace ID không bảo đảm trace đó còn được ingest hoặc giữ lại để mở. [Correlate Logs and Traces](https://docs.datadoghq.com/tracing/other_telemetry/connect_logs_and_traces/)

Khi trace cho thấy chờ 2,4 giây ở một bước, ghi rõ đây là lần xử lý nào, endpoint, version và thời điểm của nó. Dùng thêm metric hoặc tập quan sát phù hợp để đánh giá quy mô. Không lấy số trace tìm được sau một bộ lọc tùy ý làm mẫu số request toàn service nếu chưa hiểu nguồn và phạm vi dữ liệu.

## 7. Theo dõi giả thuyết để các nhánh không điều tra trùng

Giả thuyết cần có người kiểm tra, dữ liệu mong đợi và trạng thái rõ ràng. Nó không nên chỉ xuất hiện trong một câu nói rồi được mọi người nhớ theo cách khác nhau.

| Giả thuyết minh họa | Dữ kiện khiến cần xem xét | Kiểm tra tiếp | Người chính |
|---|---|---|---|
| H1: truy vấn database chậm | Request chờ ở nhánh truy cập dữ liệu | Đối chiếu query latency, lỗi và tài nguyên database cùng thời gian | Phúc |
| H2: giới hạn pool làm request chờ | Trace có thời gian chờ trước lúc thực thi query | Xem pool wait/usage của đúng workload và các thay đổi liên quan | Linh |
| H3: bản mới có khác biệt hành vi | Bản mới bắt đầu nhận traffic gần thời điểm suy giảm | So sánh cùng endpoint và nhóm traffic giữa version cũ/mới | Minh |

Ghi trạng thái theo mức bằng chứng: đang kiểm tra, được hỗ trợ trong phạm vi cụ thể, chưa đủ dữ liệu hoặc không được hỗ trợ bởi kiểm tra đã làm. Tránh dùng “đã loại trừ database” chỉ vì CPU database thấp: CPU là một chỉ dấu, không phủ định mọi cách database có thể ảnh hưởng request.

Khi nhánh hoàn tất, trả về cả kết quả âm và giới hạn. Ví dụ:

```text
H1 — cập nhật 09:12 UTC+07:00:
Query latency của các query được chọn không tăng trong 09:00–09:10.
Nguồn E05: <URL graph/query>, phạm vi <database và workload liên quan>.
Giới hạn: chưa bao phủ mọi query; chưa chứng minh toàn bộ database bình thường.
Đề xuất: ưu tiên kiểm tra chờ trước query theo E04 của nhánh trace.
```

Một kết quả như vậy giúp IC chuyển ưu tiên có căn cứ mà không làm mất phần chưa biết. Nếu hai nhánh cho kết quả khác nhau, trước hết đối chiếu service/env, khoảng thời gian, đơn vị và nguồn dữ liệu; không vội chọn người có nhiều kinh nghiệm hơn làm kết luận cuối.

### Bản cập nhật chung cần ngắn nhưng đủ điều kiện

Tại mỗi mốc tổng hợp, có thể dùng năm dòng:

```text
Ảnh hưởng: <đã xác nhận và phần chưa rõ>.
Bằng chứng mới: <E-ID và kết luận đúng phạm vi>.
Giả thuyết: <đang ưu tiên kiểm tra, chưa phải root cause>.
Hành động: <ai đang làm gì, mốc kiểm chứng>.
Cần quyết định/hỗ trợ: <điều đang chặn bước tiếp theo>.
```

Các chi tiết query có thể nằm ở note hoặc tài nguyên liên kết. Người tổng hợp không cần đọc lại toàn bộ log, nhưng phải giữ được đường nối từ mỗi kết luận về bằng chứng.

## 8. Ghi can thiệp và kết quả thành hai mốc riêng

“Đã rollback” hoặc “đã thay cấu hình” mô tả một hành động. Nó chưa chứng minh người dùng đã phục hồi. Cần phân biệt lúc bắt đầu, lúc thao tác hoàn tất và lúc dữ liệu đủ để đánh giá kết quả.

Trước can thiệp, người xử lý ghi:

- Mục tiêu và giả thuyết mà hành động đang giải quyết.
- Service/env, workload hoặc nhóm bị tác động.
- Người thực hiện, phạm vi thẩm quyền và runbook liên quan.
- Giá trị hoặc trạng thái trước thay đổi cần giữ để đối chiếu.
- Tín hiệu sẽ dùng để kiểm chứng và điều kiện cần xem lại hoặc quay lui.

Sau can thiệp, ghi kết quả thao tác và dữ liệu quan sát, gồm cả trường hợp thao tác thất bại hoặc không có hiệu quả. Không chỉ lưu những hành động thành công; một biện pháp không giúp giảm ảnh hưởng vẫn là dữ kiện cần cho người mới tham gia.

Mẫu hai note có thể là:

```text
[Hành động A01]
09:15:00+07:00 — Minh bắt đầu biện pháp theo runbook <URL>.
Phạm vi: checkout-api/prod/vùng A, workload <định danh>.
Mục tiêu: giảm thời gian chờ đã quan sát ở E04/E06.
09:17:00+07:00 — hệ thống thực thi báo hoàn tất; chưa xác nhận hết ảnh hưởng.
Nguồn: <bản ghi thay đổi hoặc kết quả thực thi>.
```

```text
[Kiểm chứng A01]
Quan sát lúc 09:22+07:00, dữ liệu 09:18–09:22.
E07: <metric và mẫu số>, thời gian chờ giảm trong phạm vi được đo.
E08: <phép kiểm tra kết quả người dùng>, phần công việc tồn đọng vẫn đang xử lý.
Kết luận: có cải thiện sau hành động; chưa xác nhận toàn bộ ảnh hưởng đã hết.
Tiếp theo: <người tiếp tục kiểm chứng và mốc xem lại>.
```

Các mẫu là nội dung ghi nhận, không phải lệnh thực thi. Trong thực tế, các thao tác production vẫn theo quyền và quy trình vận hành của tổ chức.

### Giữ khả năng giải thích khi có nhiều thay đổi

Nếu nhiều can thiệp vào cùng thành phần diễn ra cùng lúc, ghi rõ từng hành động và thời điểm. Khi chưa tách được tác dụng, viết “cải thiện sau nhóm thay đổi này” thay vì gán toàn bộ hiệu quả cho một biện pháp riêng.

Các nhánh điều tra đọc dữ liệu có thể chạy song song. Những can thiệp có thể ảnh hưởng lẫn nhau cần được người điều phối và lead kỹ thuật phối hợp. Timeline phải thể hiện trạng thái thực tế, gồm thay đổi tạm thời còn hiệu lực, để ca sau không vô tình lặp lại hoặc đảo ngược một phần chưa được đánh giá.

## 9. Ví dụ timeline có nguồn và giới hạn rõ ràng

Tất cả mốc ngắn trong bảng sau thuộc ngày **2026-11-29, UTC+07:00**. Các E-ID là mã bằng chứng minh họa; khi áp dụng, mỗi mã cần dẫn tới tài nguyên thực đã được kiểm tra.

| Thời điểm diễn biến | Mốc ghi nhận | Loại | Nội dung và bằng chứng |
|---|---|---|---|
| 09:00–09:01 | 09:08 | Quan sát | E01: bucket metric đầu tiên có mức lỗi tăng ở checkout/prod/vùng A; chưa xác định giây bắt đầu |
| 09:02 | Tự ghi theo nguồn monitor | Tín hiệu | E02: monitor/group chuyển trạng thái; đây là mốc phát hiện bởi điều kiện monitor |
| 09:06 | 09:06 | Quy trình | Incident được khai báo; phạm vi ngoài vùng A chưa xác nhận |
| 09:01:42 | 09:10 | Quan sát request | E04: trace của một lần gửi đơn có chờ trước query; chưa suy ra tỷ lệ toàn traffic |
| 09:00–09:10 | 09:12 | Kiểm tra giả thuyết | E05: tập query được kiểm tra không có latency tăng tương ứng; giới hạn tập query được ghi rõ |
| 09:14 | 09:14 | Quyết định | Ưu tiên biện pháp giảm chờ theo dữ kiện hiện có; H2 vẫn là giả thuyết cần điều tra tiếp |
| 09:15–09:17 | 09:17 | Hành động | A01 được thực hiện và báo hoàn tất; liên kết nguồn thay đổi |
| 09:18 | Tự ghi theo nguồn monitor | Tín hiệu | Monitor recover; chưa dùng mốc này làm kết thúc ảnh hưởng người dùng |
| 09:18–09:22 | 09:22 | Kiểm chứng | E07/E08 cho thấy chỉ số cải thiện, phần tồn đọng vẫn có thể ảnh hưởng |
| 09:24 | 09:25 | Xác nhận | Kiểm tra người dùng và backlog hỗ trợ kết luận đã phục hồi trong phạm vi đã định; ghi phương pháp xác minh |

Bảng giữ được hai thứ tự: diễn biến của hệ thống và lúc đội có thêm tri thức. Trace 09:01:42 được tìm lúc 09:10 giúp hiểu hiện tượng đã có trước khi khai báo incident, nhưng không được dùng để viết rằng đội đã nhận ra nhánh chờ này lúc 09:01:42.

Mốc 09:24 là thời điểm xác nhận phục hồi theo phương pháp của ví dụ. Nếu dữ liệu chỉ xác định được một khoảng phục hồi, ghi khoảng đó và quy tắc chọn mốc cho báo cáo. Đừng thêm độ chính xác tới giây chỉ để bảng trông hoàn chỉnh.

### Từ timeline đến quyết định tiếp theo

Sau bảng, người đọc phải thấy rõ:

- Ảnh hưởng nào đã được xác nhận và dựa vào phép đo nào.
- Những hành động đã thực hiện, kết quả và thay đổi tạm thời còn hiệu lực.
- Giả thuyết nào còn mở, ai tiếp tục kiểm tra và dữ liệu nào đang thiếu.
- Mốc cập nhật trạng thái incident có ý nghĩa gì, khác gì mốc monitor.

Nếu một phần chưa biết, ghi thẳng vào trạng thái hiện tại và giao bước kiểm tra tiếp. Một timeline trung thực có khoảng trống được đánh dấu vẫn hữu ích hơn một câu chuyện trơn tru được lấp bằng suy đoán.

## 10. Cập nhật bằng chứng mà không làm mất lịch sử nhận định

Điều tra thường phát hiện dữ liệu đến muộn hoặc timestamp cần sửa. Cần bổ sung tri thức mới và giữ được lý do mà đội đã quyết định trước đó.

Mẫu ghi điều chỉnh:

```text
[Điều chỉnh mốc — ghi lúc 10:05 UTC+07:00]
Nhận định trước: dấu hiệu đầu tiên được biết là bucket 09:00–09:01 từ E01.
Bằng chứng mới E09: <nguồn và scope>, tìm thấy hoạt động không tốt sớm hơn.
Điều chỉnh: <mốc hoặc khoảng mới>, mức chắc chắn <cách xác định>.
Chưa xác định: đây có phải lần đầu tiên của toàn quần thể hay không.
Ảnh hưởng tới báo cáo: <field hoặc phép tính cần xem lại>.
```

Không cần sửa nội dung cũ thành đúng theo hậu kiến nếu việc đó làm mất bối cảnh ra quyết định. Có thể liên kết note mới tới mục cũ và nêu rõ phần nào được thay. Nếu sửa lỗi nhập đơn giản trong note, vẫn giữ đủ ngữ cảnh để người đọc hiểu đó là sửa bản ghi chứ không phải một diễn biến hệ thống mới.

Datadog có cơ chế timestamp override cho một số mốc incident phục vụ analytics khi tổ chức bật tính năng. Override có thể thay cách tính các chỉ số liên quan nhưng không sửa lịch sử đã tự ghi trong timeline; cần phân biệt nó với chỉnh timestamp một responder note hoặc cập nhật impact. [Analytics and Reporting](https://docs.datadoghq.com/incident_response/incident_management/analytics_and_reporting/)

Chỉ số báo cáo cần dựa vào mốc có ý nghĩa và bằng chứng. Không chuyển thời gian khai báo thành thời gian bắt đầu ảnh hưởng chỉ để rút ngắn hoặc kéo dài một duration. Khi phải dùng ước tính, ghi căn cứ và giữ quy tắc nhất quán.

### Duy trì chỉ mục bằng chứng cho incident có nhiều nhánh

Với một incident dài, có thể có một bảng chỉ mục để người mới không phải mở mọi note:

| Mã trong ví dụ | Loại dữ liệu | Nội dung cần dẫn tới |
|---|---|---|
| E01 | Metrics | Tỷ lệ lỗi, request count, scope và bucket bất thường đầu tiên |
| E02 | Monitor event | Monitor/group và mốc chuyển trạng thái |
| E04 | Trace | Lần gửi đơn có chờ trước query, endpoint/version và timestamp |
| E05 | Database metrics | Tập query được kiểm tra cùng phạm vi và giới hạn |
| E06 | Pool/workload metrics | Dữ kiện chờ hoặc mức sử dụng ở đúng workload liên quan |
| E07 | Metrics sau hành động | Tập dữ liệu dùng để đọc cải thiện và mẫu số |
| E08 | Kiểm tra kết quả người dùng | Phương pháp xác minh kết quả và phần công việc tồn đọng |
| A01 | Bản ghi can thiệp | Người làm, đích, thời gian, giá trị trước/sau và kết quả |

Chỉ mục không thay timeline và không tạo thêm sự thật. Nó giúp nối nhanh nhận định với nguồn. Không cần đánh số liên tiếp hoàn hảo hoặc ép mọi tin nhắn thành một bằng chứng riêng; chọn quy ước dễ dùng khi đang ứng phó.

## 11. Tránh những cách ghi làm người khác kết luận sai

| Cách ghi | Điều bị thiếu | Cách diễn đạt có thể kiểm chứng hơn |
|---|---|---|
| “09:05: hệ thống hỏng” | Hệ thống nào, ảnh hưởng gì và thời gian lấy từ đâu? | Ghi service/env, hiện tượng, nguồn và mốc hoặc khoảng quan sát |
| “Do deployment” | Tương quan bị coi là nguyên nhân | Ghi thay đổi quan sát được, giả thuyết và bước đối chiếu |
| “Database bình thường” | Phạm vi kiểm tra quá rộng so với dữ liệu | Ghi metric/query nào không tăng trong phạm vi nào |
| “Đã sửa” | Lẫn hoàn tất thao tác với phục hồi người dùng | Ghi hành động, kết quả thao tác và kiểm chứng riêng |
| “Không có log nên không có lỗi” | Có thể thiếu thu thập, retention hoặc query sai | Nêu không thấy trong nguồn/phạm vi đã kiểm tra và giới hạn |
| Chỉ giữ URL “last 15 minutes” | Mở lại sẽ thấy khoảng khác | Giữ time range tuyệt đối và ngữ cảnh phép đo |
| Chỉ giữ ảnh graph | Khó biết query, đơn vị và nhóm | Thêm mô tả, link nguồn và scope |
| Sửa mốc cũ không ghi căn cứ | Mất lịch sử đội đã biết gì khi quyết định | Ghi điều chỉnh, nguồn mới và phần nhận định thay đổi |

Những thông tin cần ghi không nhất thiết dài. Một note vài dòng có scope, thời gian, nguồn và kết luận đúng mức có thể đủ. Điều quan trọng là người đọc không phải đoán một con số đến từ đâu hoặc phải hỏi lại tác giả mới tiếp tục được.

## 12. Bàn giao trạng thái điều tra và mốc còn mở

Trước khi đổi ca hoặc chuyển người điều phối, tổng hợp kết quả có hiệu lực hiện tại. Timeline giữ lịch sử; bản trạng thái giúp người nhận biết cần làm gì tiếp.

```text
Incident và phạm vi hiện tại: <ID, service/env, vùng/hành trình>.
Ảnh hưởng: <đã xác nhận, phần chưa biết, phép đo đang dùng>.
Bằng chứng trọng yếu: <E-ID và kết luận đúng phạm vi>.
Giả thuyết còn mở: <ai kiểm tra, dữ liệu còn thiếu>.
Can thiệp đã làm: <A-ID, thời điểm, kết quả và thay đổi tạm thời>.
Kiểm chứng phục hồi: <nguồn, khoảng thời gian và phần còn chờ>.
Mốc chưa chắc chắn: <ước tính, lệch đồng hồ, dữ liệu đến muộn>.
Việc tiếp theo: <người chính, đầu ra, mốc cập nhật>.
```

Người nhận đối chiếu bản này với timeline và các nguồn chính, đặc biệt những hành động chưa được kiểm chứng. Nếu một phép điều tra đã dừng vì không đủ dữ liệu, ghi lý do để người sau không mặc nhiên hiểu nhánh đó đã được loại trừ.

Các khoảng trống phát hiện được, như log thiếu thời gian nguồn, metric không có tag vùng hoặc trace khó nối về request, có thể thành công việc cải tiến riêng với owner. Trong lúc ứng phó, giữ giới hạn đó hiện rõ trong kết luận; về sau bổ sung instrumentation để lần điều tra tiếp theo có bằng chứng tốt hơn.

Một hồ sơ điều tra có thể sử dụng lại khi nó cho người khác tái dựng được diễn biến, hiểu căn cứ của quyết định và biết phần nào còn chưa chắc chắn. Sự phối hợp nằm ở việc các nhánh đưa dữ liệu về cùng phạm vi và nhịp quyết định; chất lượng timeline nằm ở đường nối từ mỗi mốc tới bằng chứng và kết quả thực tế.