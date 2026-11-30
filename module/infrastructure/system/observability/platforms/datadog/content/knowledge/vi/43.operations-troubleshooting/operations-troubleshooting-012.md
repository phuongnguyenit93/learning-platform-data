# Lập sổ tay vận hành và kiểm tra phục hồi đường telemetry

Đường telemetry là hệ thống đưa metrics, logs, traces và profiles từ nguồn phát sinh tới nơi có thể truy vấn, hiển thị và phát cảnh báo. Khi đường này lỗi, ứng dụng nghiệp vụ vẫn có thể chạy nhưng người vận hành mất một phần khả năng nhìn thấy trạng thái của nó.

Một sổ tay vận hành hữu ích phải giúp người trực xác định phạm vi, tìm điểm đứt, phục hồi đúng thành phần và chứng minh dữ liệu đã trở lại đúng nghĩa. Việc Agent hoặc Worker chạy lại chỉ là một mốc. Dữ liệu mới có thể đã tới trong khi backlog chưa xả hết, một số event đã mất hoặc retry đã tạo bản ghi trùng.

Bài học xây dựng sổ tay theo đường đi tín hiệu trong Datadog và các Agent, SDK, Collector hoặc pipeline liên quan. Phần kiểm tra phục hồi dùng các thử nghiệm có phạm vi và bằng chứng trước–trong–sau lỗi, không giả định mọi đường gửi đều có cùng khả năng lưu đệm và phát lại.

## 1. Xác định phạm vi của sổ tay

Mỗi runbook cần một câu mở đầu cụ thể:

```text
Sổ tay này xử lý việc telemetry từ nhóm workload X
không tới đúng Datadog organization/site hoặc tới quá trễ.
Phạm vi gồm nguồn, Agent/Collector, pipeline và query/cảnh báo liên quan.
```

Không gộp mọi sự cố thành “Datadog bị lỗi”. Phân biệt:

- Nguồn không tạo dữ liệu.
- Bộ thu không nhận hoặc xử lý được.
- Gửi tới đích lỗi.
- Queue tăng, backlog hoặc drop.
- Dữ liệu tới nhưng không query theo scope hiện tại.
- Monitor đánh giá hoặc notification không hoạt động như kỳ vọng.
- Giao diện hoặc nền tảng đích có vấn đề ngoài phạm vi đội có thể sửa.

Sổ tay không cần chứa mọi chi tiết cấu hình. Nó cần chỉ rõ nơi lấy bằng chứng, hành động nào phù hợp với điều kiện nào và kết quả mong đợi sau mỗi bước.

## 2. Vẽ đường đi cho từng tín hiệu

Ví dụ kiến trúc:

```text
Metrics:
  ứng dụng/check → DogStatsD/Agent/Collector → intake → query → monitor

Logs:
  file/stdout/SDK → bộ thu → processor/buffer → destination → index/search

Traces:
  SDK → Agent hoặc Collector → intake → ingestion/retention → trace search

Profiles:
  profiler → đường upload đã cấu hình → profile search
```

Sơ đồ cần khớp hệ thống thực tế. Một tín hiệu có thể bỏ qua Agent, đi qua Worker riêng hoặc có nhiều destination.

Với mỗi mũi tên, ghi transport, endpoint hoặc nguồn cấu hình, identity, owner và cách xác minh. Không đặt API key hoặc mật khẩu vào sơ đồ; chỉ ghi tham chiếu tới nơi quản lý quyền và bí mật.

Datadog Agent gửi traffic ra các destination phụ thuộc dịch vụ và site. Runbook cần dùng danh sách destination của đúng site và tính năng đang bật, thay vì kiểm tra một hostname rồi coi mọi tín hiệu đều thông. [Agent Network Traffic](https://docs.datadoghq.com/agent/configuration/network/)

Giữ luồng nghiệp vụ bên cạnh luồng telemetry. Một request thành công không chứng minh log hoặc trace đã được gửi, và telemetry phục hồi không tự chứng minh nghiệp vụ đã khỏe.

## 3. Tạo bảng kiểm kê tối thiểu

| Thông tin | Nội dung cần ghi |
| --- | --- |
| Owner | Nhóm chịu trách nhiệm từng chặng và tuyến dự phòng |
| Tín hiệu | Metrics/logs/traces/profiles nào cần giữ |
| Phiên bản | Agent, SDK, Collector, Worker, runtime |
| Topology | Host/container/node/cluster và các bản triển khai |
| Cấu hình | Nguồn quản lý, bản đang chạy, bản tốt gần nhất |
| Identity | Site/org, env, service, host/resource |
| Buffer | Vị trí, loại, dung lượng, giới hạn và vòng đời |
| Retry | Thành phần sở hữu retry và điều kiện dừng |
| Quan sát | Health, queue, errors, drop, lag, query đối chứng |
| Thao tác | Quyền cần có, công cụ và cách khôi phục |
| Kiểm chứng | Probe, cửa sổ và tiêu chí đạt |

Bảng cần phân biệt “đã cấu hình” với “đã kiểm thử”. Một destination có tùy chọn disk buffer chưa chứng minh volume được mount bền vững hoặc dữ liệu còn sau khi pod được thay.

Ghi thời điểm kiểm tra gần nhất. Thay SDK, Agent, topology, pipeline hoặc secret delivery có thể làm giả định cũ không còn đúng.

## 4. Định nghĩa phục hồi theo ba mốc

Tách ít nhất:

1. **Nhận lại dữ liệu mới:** probe mới đi qua được toàn tuyến.
2. **Trở lại đủ mới:** độ trễ và backlog về mức chấp nhận.
3. **Hoàn tất kiểm chứng:** xác định phần mất/trùng và consumer hoạt động đúng.

Một timeline mẫu:

```text
t0: lỗi bắt đầu
t_detect: phát hiện và nhận việc
t_restore: nguyên nhân trực tiếp được khắc phục
t_first: dữ liệu mới đầu tiên xác minh được ở đích
t_fresh: freshness đạt mục tiêu
t_drained: backlog về mức nền đã định
t_verified: hoàn tất kiểm tra dữ liệu và consumer
```

Các mốc có thể khác thứ tự trong một kiến trúc cụ thể. Ghi chúng như quan sát, không ép kết quả vào một sơ đồ duy nhất.

“RTO telemetry” phải nói rõ đo tới mốc nào. Khôi phục process trong một phút nhưng phải chờ thêm một giờ cho dữ liệu đủ mới là hai kết quả khác nhau.

Ngân sách mất dữ liệu cũng cần theo tín hiệu: số event, khoảng trống thời gian, tập traces quan trọng hoặc profile periods. Không dùng một con số thời gian chung để mô tả mọi loại mất dữ liệu.

## 5. Xác định kỳ vọng dữ liệu ở từng đường

| Tín hiệu | Kỳ vọng kiểm tra | Giới hạn cần ghi |
| --- | --- | --- |
| Gauge định kỳ | Điểm mới đúng nhịp, unit và tags | Không tự tạo lại trạng thái chưa từng đo |
| Count/rate | Lượng theo cửa sổ đúng nghĩa | Phải hiểu interval và aggregation |
| Logs thử | Event mong đợi có thể đối chiếu theo ID | Filter, quota, rotation và retry có thể ảnh hưởng |
| Trace thử | Cấu trúc/parent và spans cần thiết | Sampling, export và indexing khác nhau |
| Profiles | Các kỳ thu mới xuất hiện | Upload và engine có vòng đời riêng |

Không đánh đồng “gửi thành công” với “query được”. Có thể dữ liệu đã nhận nhưng bị lọc, không index hoặc đang xem sai cửa sổ.

Với trace, Live Search xét dữ liệu ingested trong cửa sổ 15 phút cuốn chiếu, khác dữ liệu đã index. Runbook phải ghi chế độ tìm kiếm khi kiểm tra một trace mới hoặc dữ liệu cũ. [Trace Explorer](https://docs.datadoghq.com/tracing/trace_explorer/)

Với logs, index filters và exclusion filters ảnh hưởng dữ liệu query trong index; không tìm thấy ở một index chưa đủ kết luận log chưa đi vào pipeline. [Log Indexes](https://docs.datadoghq.com/logs/log_configuration/indexes/)

## 6. Thiết kế tín hiệu phát hiện lỗi đường telemetry

Kết hợp các góc nhìn:

- Nhịp dữ liệu của nguồn đáng lẽ luôn báo.
- Thời điểm mới nhất của dữ liệu tại đích.
- Receive/send, errors, retry, queue và drop tại bộ thu.
- Tài nguyên CPU, memory, disk và trạng thái restart.
- Probe đi qua toàn tuyến.
- Trạng thái monitor và đường thông báo.

Datadog có hành vi xử lý missing data theo cấu hình monitor. Một monitor mới chưa từng đánh giá dữ liệu cho scope mong đợi không phải bằng chứng đã kiểm tra được no-data. Vì vậy cần chạy thử từ trạng thái có dữ liệu hợp lệ rồi xác minh hành vi khi mất. [Monitor Configuration](https://docs.datadoghq.com/monitors/configuration/)

Không dùng default zero hoặc giữ trạng thái cũ để che khoảng trống của đường báo cáo nếu ngữ nghĩa nguồn không cho phép. Một monitor xanh có thể chỉ phản ánh cách xử lý dữ liệu thiếu.

Có thể dùng tư duy black-box cho probe từ nguồn tới đích và white-box cho trạng thái bên trong từng chặng; hai góc nhìn bổ sung cho nhau. [Monitoring Distributed Systems](https://sre.google/sre-book/monitoring-distributed-systems/)

## 7. Chuẩn bị nguồn đối chứng khi hệ thống quan sát đang lỗi

Nếu tất cả health metrics của pipeline chỉ đi qua chính pipeline đó, khi đường gửi hỏng người trực có thể không còn bằng chứng mới.

Runbook cần xác định nguồn có thể xem trong tình huống ấy:

- Trạng thái process/container hoặc orchestrator.
- Log cục bộ đã giới hạn phạm vi.
- Endpoint internal telemetry được bảo vệ.
- Bộ đếm/probe manifest tại nguồn thử.
- Quan sát network/DNS/TLS tại nơi gửi.
- Một đường cảnh báo dự phòng đã được thiết kế nếu tổ chức cần.

Không mặc định mọi nguồn đều độc lập. Hai dashboard dùng chung intake vẫn có thể cùng mất dữ liệu. Một kênh thông báo khác nhưng phụ thuộc cùng hạ tầng xác thực cũng cần được hiểu rõ.

Bản sổ tay và thông tin liên hệ cần truy cập được trong điều kiện lỗi dự kiến. Ghi quy trình lấy quyền hoặc quyền khẩn cấp đang áp dụng; không nhúng token vào tài liệu để giải quyết vấn đề truy cập.

## 8. Mẫu runbook có thể dùng khi đang trực

```text
Tên và phạm vi:
Owner / tuyến dự phòng:
Phiên bản tài liệu / ngày thử gần nhất:

Kích hoạt khi:
Ảnh hưởng có thể xảy ra:
Điều kiện tiên quyết và quyền:
Sơ đồ đường telemetry:
Nguồn cấu hình và bản tốt gần nhất:

1. Xác nhận site/org, scope, thời gian, freshness.
   Bằng chứng:
   Kết quả mong đợi:

2. Xác định chặng đầu chưa có bằng chứng đúng.
   Bằng chứng:
   Nhánh tiếp theo:

3. Thực hiện biện pháp có phạm vi.
   Điều kiện được làm:
   Tác động:
   Điều kiện dừng và khôi phục:

4. Xác minh dữ liệu mới.
5. Theo dõi backlog, resource, retry/drop.
6. Đối chiếu mất/trùng và consumer.
7. Ghi timeline, giới hạn và bàn giao.

Escalation:
Tiêu chí hoàn tất:
Việc sau sự cố và ngày review:
```

Mỗi bước nên có một kết quả để quyết định tiếp. “Kiểm tra Agent” quá rộng; “xem Running Checks của integration X và sample ở lần chạy gần nhất” có thể thực hiện và báo lại được.

Tránh ghi một chuỗi restart chung cho mọi triệu chứng. Restart có thể làm mất bằng chứng hoặc dữ liệu nằm trong memory buffer, nên phải biết vì sao cần làm.

## 9. Phân loại ban đầu trong một sự cố

Bắt đầu bằng các câu hỏi:

1. Một tín hiệu hay mọi tín hiệu bị ảnh hưởng?
2. Một source/host/service hay cả organization?
3. Dữ liệu không tới, tới trễ hay query không thấy?
4. Lỗi bắt đầu gần deploy, network change, rotation secret hoặc scale không?
5. Source vẫn tạo dữ liệu không?
6. Chặng nào còn bằng chứng mới?
7. Ứng dụng có bị backpressure hoặc tài nguyên telemetry ảnh hưởng không?

Dùng bảng nhánh:

| Quan sát | Nhánh ưu tiên |
| --- | --- |
| Nguồn không phát probe | Nguồn/instrumentation |
| Nguồn phát, receiver không nhận | Transport, quyền, listener |
| Receiver nhận, processor không ra | Mapping/filter/lỗi xử lý |
| Queue tăng, send lỗi | Network, auth, destination |
| Send tốt, probe không query được | Site/org, thời gian, filter/index |
| Probe tới, monitor không phản ứng | Query, scope, evaluation, notification |
| Dữ liệu mới tới nhưng lag lớn | Backlog hoặc năng lực xả |

Đây là cách ưu tiên bằng chứng, không phải kết luận cố định. Có thể có hai lỗi đồng thời, chẳng hạn credential sai cùng disk gần đầy.

## 10. Thu trạng thái Agent mà không thay đổi ngay

Ví dụ lệnh thông tin trên Linux có Datadog Agent phù hợp:

```shell
sudo datadog-agent status
sudo datadog-agent configcheck
sudo datadog-agent hostname
```

Các lệnh status, configcheck và hostname giúp xem runtime và cấu hình đã resolve; chọn lệnh tương ứng hệ điều hành hoặc container đang chạy. [Agent Commands](https://docs.datadoghq.com/agent/configuration/agent-commands/)

Agent status có Running Checks, config/loading errors, hostname/clocks, forwarder và các phần tín hiệu. Dùng chúng để tìm sample, transaction thành công, retry queue và drop trong cùng cửa sổ. [Agent Status Page](https://docs.datadoghq.com/agent/configuration/agent-status-page/)

Không chỉ nhìn service status “running”. Một integration có thể lỗi trong process vẫn sống. Một số transaction thành công cũng không chứng minh mọi tín hiệu đều thành công.

Sổ tay cần ghi đúng process/container liên quan, kể cả thành phần phụ theo kiến trúc. Sau khi nâng phiên bản, cập nhật tên phần và công cụ quan sát nếu chúng thay đổi.

Chỉ lưu phần output cần thiết. Cấu hình có thể chứa thông tin nhạy cảm; trích đoạn trước khi chia sẻ và không tự gửi gói chẩn đoán ra ngoài.

## 11. Phục hồi lỗi cấu hình, đích gửi và xác thực

Khi lỗi xuất hiện sau thay đổi, đối chiếu cấu hình runtime với bản tốt đã biết. Đừng chỉ đọc file trong repository nếu deployment chưa áp dụng hoặc runtime còn nhận cấu hình từ nguồn khác.

Kiểm tra:

- Site và organization đích.
- Endpoint và transport cho đúng tín hiệu.
- Secret reference có được mount/inject đúng không.
- Quyền, thời hạn và trạng thái xác thực theo nguồn quản lý.
- Proxy/DNS/TLS theo nơi gửi thực tế.
- Thời điểm cấu hình được nạp và cách reload/restart được hỗ trợ.

Datadog troubleshooting hướng dẫn kiểm tra kết nối/proxy, API key, site và status khi Agent không báo dữ liệu. [Agent Troubleshooting](https://docs.datadoghq.com/agent/troubleshooting/)

Nếu cần rollback, phục hồi cấu hình đã xác minh, không lặp đi lặp lại nhiều thay đổi chưa hiểu. Xác nhận đúng phiên bản đã có hiệu lực rồi gửi probe mới.

Không vô hiệu hóa xác minh TLS để gọi là phục hồi. Sửa trust, proxy hoặc đích đúng. Không chuyển sang site khác như một failover tùy ý: cần kế hoạch về đích dữ liệu, quyền, cấu hình và consumer được thiết kế trước.

## 12. Hiểu buffer và durability trước khi restart

Buffer không đồng nghĩa dữ liệu bền vững. Ghi cho từng điểm:

```text
Dữ liệu vào buffer khi nào?
Ack được trả ở chặng nào?
Buffer ở RAM hay disk?
Volume có tồn tại khi process/pod/node đổi không?
Đầy thì block hay drop?
Retry có giới hạn nào?
Checkpoint/state nằm đâu?
Điều kiện nào làm dữ liệu không thể gửi lại?
```

Observability Pipelines phân biệt memory/disk buffer và hành vi block hoặc drop khi đầy. Memory buffer không tồn tại qua Worker restart; disk buffer giảm rủi ro mất nhưng vẫn phải xem cấu hình và hạ tầng lưu trữ. Backpressure có thể lan về ứng dụng. [Buffering and Backpressure](https://docs.datadoghq.com/observability_pipelines/scaling_and_performance/buffering_and_backpressure/)

Với OTel Collector, sending queue, retry và file_storage là các cơ chế khác nhau. Persistent queue có thể giúp qua restart nhưng vẫn chịu giới hạn disk, retry và thành phần exporter. [Collector Resiliency](https://opentelemetry.io/docs/collector/resiliency/)

Không khẳng định “restart sẽ không mất dữ liệu” chỉ vì có buffer. Kiểm thử đúng loại restart và vòng đời volume. Process restart, pod replacement và mất node là ba tình huống khác nhau.

## 13. Ước lượng dung lượng và thời gian xả

Với giả định đơn giản:

```text
Backlog_bytes ≈ Input_bytes_per_second × Outage_seconds

Drain_seconds ≈ Backlog_bytes
                / (Output_bytes_per_second - New_input_bytes_per_second)
```

Công thức xả chỉ dùng khi output lớn hơn input mới và các tốc độ giữ đủ ổn định. Cần thêm headroom cho burst, metadata, serialization, retry và cách buffer lưu thực tế.

Ví dụ giả định:

```text
Input: 8 MiB/giây
Destination gián đoạn: 300 giây
Backlog phát sinh: khoảng 2.400 MiB

Sau phục hồi:
Output bền vững: 24 MiB/giây
Input mới: 8 MiB/giây
Năng lực xả ròng: 16 MiB/giây
Thời gian xả lý tưởng: 2.400 / 16 = 150 giây
```

Đây là ước lượng lab, không bảo đảm thực tế. Nếu output chỉ bằng input, backlog không giảm. Nếu destination giới hạn, tăng Worker không chắc làm xả nhanh hơn.

So với bộ nhớ/disk khả dụng và tác động tới ứng dụng. Buffer lớn hơn kéo dài khả năng chịu gián đoạn nhưng cũng tăng dữ liệu cần xả và tài nguyên quản lý.

Ghi cả tốc độ vào/ra, queue và lag; chỉ nhìn phần trăm buffer dùng sẽ không cho biết dữ liệu cũ nhất đang chậm bao lâu.

## 14. Phục hồi đường gửi mà không gây đợt quá tải tiếp theo

Sau khi destination hoạt động lại:

1. Xác nhận một probe mới qua được.
2. Xem retry có đang tiếp tục và queue có giảm không.
3. Theo dõi CPU, memory, disk, network và giới hạn destination.
4. Xác minh traffic nghiệp vụ không bị ảnh hưởng.
5. Giữ nhịp phục hồi phù hợp với năng lực toàn tuyến.
6. Kiểm tra dữ liệu cũ và mới theo timestamp đúng.

Không restart toàn bộ collector đồng thời chỉ để ép retry nếu chưa biết tác động. Không xóa queue để làm health xanh; đó là một quyết định loại dữ liệu cần được ghi rõ theo quy trình tổ chức.

Nếu backlog tăng tiếp sau phục hồi, tìm bottleneck hiện tại. Có thể đích đã mở nhưng quota/throttle, network, serialization hoặc disk vẫn giới hạn throughput.

Khi cần tăng tài nguyên hoặc scale, xác minh topology stateful và phân công scrape. Scale sai có thể tạo dữ liệu trùng hoặc chia trạng thái của cùng series/trace ngoài dự kiến.

## 15. Phân biệt phục hồi cấu hình với phục hồi dữ liệu

Rollback cấu hình giúp đường phát sinh tiếp theo hoạt động đúng. Nó không tạo lại gauge chưa từng đo hoặc span chưa từng được tạo.

Dữ liệu có thể phát lại chỉ khi có nguồn giữ lại, cơ chế đọc lại và đích chấp nhận đúng cách. Trước replay, xác định:

- Nguồn lưu nào thực sự có dữ liệu cần thiết.
- Khoảng thời gian và tập dữ liệu còn thiếu.
- Timestamp, schema và giới hạn đích.
- Filter/processor hiện tại có làm đổi nghĩa dữ liệu cũ không.
- Consumer/monitor có thể phản ứng với dữ liệu tới trễ như thế nào.
- Cách nhận diện retry/replay để đối chiếu trùng.
- Tài nguyên và usage tăng thêm dự kiến.

Không replay cả lịch sử chỉ vì chưa tìm được một phần ở query. Xác minh trước rằng dữ liệu thiếu ở đích, thay vì bị loại khỏi index hoặc query sai scope.

Nếu không thể phục hồi một khoảng dữ liệu, ghi rõ phạm vi, lý do và tác động. “Đường mới đã khỏe” và “dữ liệu giai đoạn lỗi đã đầy đủ” là hai kết luận riêng.

## 16. Tạo bộ probe có dữ liệu đối chứng

Một bộ thử nhỏ có thể gồm:

| Probe | Đối chứng tại nguồn | Bằng chứng tại đích |
| --- | --- | --- |
| Gauge hữu hạn | Giá trị và thời điểm phát | Điểm mới đúng scope/unit |
| Count thử | Lượng theo cửa sổ đã biết | Kết quả theo aggregation đúng |
| Logs thử | Danh sách event ID/sequence | Unique IDs, bản lặp, thời gian tới |
| Trace thử | Đường A→B và quan hệ mong đợi | Trace ID/parent và spans mục tiêu |
| Profile | Các kỳ workload đã ghi | Profile mới và đúng service/version |

Dùng namespace và environment riêng, giá trị tag hữu hạn. Không đưa event ID tăng liên tục vào metric tags. Với logs thử, ID trong attribute có thể giúp đối chiếu một tập thử giới hạn.

Với traces có sampling, phải biết tập nào được kỳ vọng giữ. Không so mọi request với số trace tìm thấy rồi gọi phần chênh là mất dữ liệu. Trong lab có thể chọn chính sách phù hợp để kiểm chứng, nhưng phải ghi rõ nó khác production.

Lưu manifest đối chứng ở nơi không phụ thuộc đường đang thử theo quy trình lab. Đây là artifact phục vụ thử nghiệm, không phải dữ liệu nghiệp vụ.

## 17. Thiết kế bài thử phục hồi có phạm vi

Mỗi bài thử cần:

```text
Mục đích và giả thuyết:
Môi trường / nguồn thử / destination:
Owner thực hiện và người theo dõi:
Phiên bản và cấu hình:
Tải vào, tập probe và đối chứng:
Gián đoạn mô phỏng:
Thời gian tối đa:
Điều kiện dừng:
Cách bỏ gián đoạn và khôi phục:
Nguồn quan sát độc lập:
Mục tiêu dữ liệu mới / freshness / backlog / mất-trùng:
Kết quả và việc theo sau:
```

Ưu tiên lab hoặc canary có đường thử riêng. Không tạo outage rộng để kiểm tra một giả thuyết nhỏ.

Thông báo kế hoạch thử theo quy trình đội và dùng tuyến notification thử nếu cần kiểm chứng. Việc kiểm tra gửi thông báo phải có scope rõ để tránh làm người trực xử lý nhầm một sự cố thật.

Đừng dùng cùng một bài thử để kết luận mọi failure mode. Chặn destination trong một phút không chứng minh chịu được disk failure hoặc mất node.

## 18. Ma trận bài thử gợi ý

| Kịch bản | Điều cần chứng minh | Giới hạn cần nhớ |
| --- | --- | --- |
| Destination thử tạm unavailable | Retry, queue và phục hồi gửi | Không chứng minh volume sống qua node loss |
| Process collector restart | Cấu hình và state trở lại đúng | Khác pod replacement |
| Pod/instance được thay | Identity, secret, volume theo thiết kế | Không mặc định storage bền |
| Cấu hình sai được rollback | Bản tốt có hiệu lực, probe đi qua | Không tự bù dữ liệu đã mất |
| Credential thử không hợp lệ rồi khôi phục | Phát hiện auth, secret delivery, gửi lại | Không dùng credential production tùy tiện |
| Burst vượt mức thường | Queue, backpressure, thời gian xả | Không vượt điều kiện dừng |
| Destination chậm | Freshness và sức khỏe nguồn | “Vẫn nhận” chưa đủ nghĩa bền vững |
| Giới hạn buffer trong lab | Hành vi block/drop và cảnh báo | Không lấp đầy disk hệ thống thật |
| Receiver thay identity | Không gắn sai hoặc nhân đôi nguồn | Cần đối chứng theo source |
| Query/index đổi | Phân biệt dữ liệu nhận với dữ liệu tìm được | Không sửa delivery cho lỗi query |

Với disk, dùng phạm vi thử hoặc quota được thiết kế riêng. Không làm đầy filesystem dùng chung như một bước mặc định.

Chọn các kịch bản theo rủi ro và kiến trúc thực. Đánh dấu những gì chưa thử; một ma trận có ô “chưa xác minh” rõ ràng tốt hơn bảo đảm không có bằng chứng.

## 19. Trình tự trước–trong–sau một bài thử

### Trước gián đoạn

Xác nhận mọi chặng khỏe, probe baseline xuất hiện, đồng hồ phù hợp và owner có thể xem nguồn đối chứng. Ghi config/version, queue, lag, tài nguyên và bộ dữ liệu kỳ vọng.

Nếu baseline chưa đúng, chưa bắt đầu gây lỗi. Nếu không biết cách bỏ gián đoạn hoặc khôi phục, bài thử chưa đủ điều kiện thực hiện.

### Trong gián đoạn

Ghi thời điểm, quan sát đầu vào, retry, queue, disk và ảnh hưởng ứng dụng. Xác minh cơ chế phát hiện theo đúng thời gian mục tiêu.

Dừng nếu scope lan rộng, tài nguyên vượt giới hạn hoặc ảnh hưởng nghiệp vụ ngoài dự kiến. Giữ log sự kiện thay đổi để phân biệt hành động thử với phản ứng tự động của hệ thống.

### Sau khi bỏ gián đoạn

Xác minh dữ liệu mới, năng lực xả và freshness. Đối chiếu tập dữ liệu cũ sau khi đủ cửa sổ xử lý; kiểm tra trùng và consumer.

Kết thúc bằng phục hồi cấu hình thử, tắt debug tạm nếu có và xác nhận tuyến thử không còn gửi ngoài kế hoạch.

## 20. Đo mất dữ liệu và gửi trùng

Với một tập logs lab có đúng một event cho mỗi ID:

```text
N_expected = số ID nguồn xác nhận đã phát và thuộc phạm vi cần giữ
N_unique = số ID kỳ vọng tìm được duy nhất ở đích
N_raw = tổng bản ghi của tập ID ấy ở đích

Missing = N_expected - N_unique
Excess_copies = N_raw - N_unique
Completeness = N_unique / N_expected
```

Công thức chỉ hợp lệ khi scope, thời gian, filter và tập ID đã rõ; không áp trực tiếp cho mọi nguồn production hoặc dữ liệu sampling.

Ví dụ:

```text
Expected: 1.800 ID
Unique nhận được: 1.780 ID
Raw records: 1.820
Thiếu: 20 ID
Bản lặp dư: 40
Completeness: khoảng 98,89%
```

Tổng 1.820 lớn hơn 1.800 không chứng minh không mất dữ liệu. Vừa mất vừa trùng là khả năng cần kiểm tra.

Retry có thể tạo bản lặp tùy giao thức và chặng ack; không tự tuyên bố exactly-once. Ngược lại, hai processing spans của hai lần retry nghiệp vụ thật không nhất thiết là duplicate telemetry.

Với metrics và profiles, dùng tiêu chí phù hợp hợp đồng: nhịp và cửa sổ, tổng lượng đúng nghĩa, reset counter, kỳ thu, unit và identity. Không ép mọi tín hiệu thành bài toán đếm event ID.

## 21. Kiểm tra freshness đúng nghĩa

Định nghĩa rõ:

```text
Source age = thời điểm quan sát - thời điểm sự kiện tại nguồn
Receive lag = thời điểm nhận - thời điểm nguồn, nếu có đủ timestamp
Queue age = tuổi dữ liệu còn chờ theo nguồn đo hỗ trợ
```

Đồng hồ nguồn lệch làm các phép tính sai. Kiểm tra UTC/NTP và semantics timestamp trước khi kết luận dữ liệu tới trễ.

Sau replay, có thể thấy nhiều dữ liệu cũ cùng lúc. Throughput tăng không chứng minh dữ liệu mới đã đủ mới. Xem probe mới và dữ liệu cũ riêng theo thiết kế để biết cả hai tiến triển.

Một điểm mới xuất hiện trong dashboard dùng cửa sổ dài cũng không đủ chứng minh nhịp đã ổn. Theo dõi liên tiếp đủ các chu kỳ gửi, flush và đánh giá phù hợp nguồn.

Chọn ngưỡng freshness theo mục đích: dữ liệu dùng để phát hiện sự cố nhanh khác dữ liệu đối soát định kỳ. Ghi ngoại lệ thay vì chọn một con số chung.

## 22. Xác minh consumer và đường cảnh báo

Sau khi dữ liệu trở lại:

1. Query tối giản đúng site/org có dữ liệu mới.
2. Filter theo env/service/source trả đúng tập.
3. Dashboard và notebook dùng trường/metric liên quan hoạt động.
4. Monitor đánh giá query với dữ liệu mới và đúng missing-data policy.
5. Tuyến notification thử được xác minh theo phạm vi đã thống nhất.
6. SLO/báo cáo liên quan được xem xét nếu khoảng trống ảnh hưởng.
7. Log–trace hoặc các liên kết cần thiết còn đúng.

Một monitor tự resolve hoặc không còn báo lỗi chưa chứng minh đường notification đã phục hồi. Việc nhận đúng một thông báo cũng chưa chứng minh query dữ liệu đã đúng scope.

Kiểm tra consumer bằng dữ liệu kiểm thử thích hợp, không kích hoạt sự cố nghiệp vụ thật. Khi cần giải thích khoảng trống lịch sử, thêm ghi chú hoặc bàn giao theo quy trình của đội thay vì sửa số liệu để che mất khoảng đó.

## 23. Quan sát pipeline khi phục hồi

Observability Pipelines có Health/Workers và metric theo component để xem input/output, lỗi, tài nguyên và dữ liệu discard có/chưa có chủ đích. Dùng chúng để xác định backlog đang đi qua chặng nào. [Monitoring Pipelines](https://docs.datadoghq.com/observability_pipelines/monitoring_and_troubleshooting/monitoring_pipelines/)

OTel Collector có internal telemetry cho CPU/memory, accepted/refused, processor input/output, exporter sent/failed và queue. Tên metric và cách xuất cần đối chiếu phiên bản đang chạy. [Collector Internal Telemetry](https://opentelemetry.io/docs/collector/internal-telemetry/)

Đặt cạnh nhau:

- Lưu lượng nguồn đang phát.
- Lượng receiver nhận.
- Lượng processor cho ra hoặc loại theo policy.
- Queue và thời gian dữ liệu chờ.
- Gửi thành công, retry và drop.
- Tài nguyên tại bộ thu và destination.
- Freshness của probe tại đích.

Không yêu cầu mọi số bằng nhau nếu pipeline có transform, split, aggregate hoặc filter. Ghi phép chuyển đổi mong đợi để phân biệt chênh lệch hợp lệ với mất dữ liệu.

## 24. Tình huống minh họa: destination gián đoạn năm phút

Một pipeline lab nhận 8 MiB/giây, có buffer đã được kiểm thử theo vòng đời đang dùng. Destination thử bị gián đoạn 300 giây; input tiếp tục trong giới hạn bài thử.

Quan sát:

1. Lỗi gửi và queue tăng; nguồn đối chứng vẫn phát.
2. Cơ chế phát hiện cảnh báo đúng scope.
3. Destination được khôi phục; probe mới đầu tiên tới đích.
4. Output đạt khoảng 24 MiB/giây trong khi input vẫn 8 MiB/giây.
5. Backlog giảm theo xu hướng phù hợp, freshness về mức nền.
6. Đối chiếu ID cho thấy một tập nhỏ thiếu và một số bản lặp.
7. Consumer và tuyến cảnh báo thử được kiểm tra lại.

Kết luận phải tách:

```text
Đường gửi mới: đã phục hồi
Backlog: đã xả theo điều kiện quan sát
Dữ liệu giai đoạn lỗi: chưa đầy đủ hoàn toàn
Nguyên nhân thiếu/trùng: cần xác minh hoặc đã xác nhận tại chặng cụ thể
Tiêu chí consumer: đạt hoặc chưa đạt từng mục
```

Nếu bài thử đặt ngân sách không mất event mà vẫn thiếu, kết quả không đạt ngân sách dù process khỏe và backlog rỗng. Đội sửa cơ chế hoặc thay mục tiêu có căn cứ rồi thử lại phạm vi liên quan.

Không dùng ước lượng 150 giây xả ở công thức trước làm tiêu chí cứng nếu tốc độ thực tế không giữ ổn định; báo cả giả định và timeline đo được.

## 25. Đóng sự cố, bàn giao và duy trì sổ tay

Mẫu bàn giao:

```text
Phạm vi và ảnh hưởng:
Thời điểm bắt đầu / phát hiện / nhận việc:
Nguyên nhân và bằng chứng:
Biện pháp đã thực hiện:
Mốc dữ liệu mới / freshness / backlog:
Phần mất, trùng hoặc chưa xác định:
Consumer và notification đã kiểm tra:
Cấu hình tạm còn lại, owner và hạn:
Điều kiện cần tiếp tục theo dõi:
Việc khắc phục dài hạn:
Runbook cần sửa và ngày thử lại:
```

Tiêu chí hoàn tất nên gồm:

- Dữ liệu mới đúng scope và nhịp.
- Backlog, resource, retry/drop về mức đã thống nhất.
- Chất lượng, identity, unit và liên kết quan trọng đạt.
- Khoảng dữ liệu mất/trùng được ghi nhận.
- Consumer liên quan đã kiểm tra.
- Cấu hình tạm có quyết định giữ hoặc khôi phục.
- Owner tiếp nhận các việc chưa xong.

Review sổ tay sau sự cố hoặc khi kiến trúc thay đổi. Một lệnh, link hoặc owner không còn đúng cần sửa ngay trong quy trình quản trị tài liệu của đội.

Có thể tổ chức buổi walkthrough để một người chưa viết runbook đi theo tài liệu bằng một tình huống lab. Nếu họ phải hỏi những thông tin nền quan trọng, bổ sung thông tin đó thay vì chỉ dựa vào kiến thức của người soạn.

## 26. Bài thực hành

Chọn một đường telemetry trong sơ đồ lab. Không cần tác động hệ thống production.

Thực hiện:

1. Vẽ nguồn, bộ thu, processor, buffer, destination, query và monitor.
2. Ghi owner, config/version, identity và khả năng durability đã xác minh.
3. Viết runbook có điều kiện vào, nhánh chẩn đoán, hành động, khôi phục và tiêu chí đạt.
4. Thiết kế probe có tập dữ liệu đối chứng.
5. Chọn một bài thử gián đoạn nhỏ với thời hạn và điều kiện dừng.
6. Ghi timeline tới dữ liệu mới, freshness, xả backlog và hoàn tất kiểm chứng.
7. Đối chiếu mất/trùng theo hợp đồng tín hiệu.
8. Kiểm tra consumer và viết bàn giao.
9. Nêu rõ những failure mode chưa được thử.

Tình huống suy luận: Agent chạy lại, dashboard có điểm mới nhưng queue vẫn tăng; một monitor vẫn xanh vì xử lý missing data thành zero. Hãy giải thích vì sao chưa thể tuyên bố phục hồi và chọn bằng chứng tiếp theo.

Sổ tay tốt biến việc phục hồi thành chuỗi bước có điều kiện và kết quả quan sát được. Bài thử phục hồi giúp xác nhận những giả định về buffer, retry, nguồn dữ liệu và cảnh báo trước khi đội phải dựa vào chúng trong một sự cố thật.
