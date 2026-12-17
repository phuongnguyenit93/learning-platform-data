# Theo dõi lịch sử, cảnh báo và các đường phụ thuộc quan trọng

Một báo cáo trễ có thể do nguồn chưa sẵn sàng, task xếp hàng, truy vấn chậm hoặc bước công bố chưa hoàn tất. Nếu chỉ nhìn màu của run cuối cùng, người vận hành khó biết cần can thiệp ở đâu và người dùng đang đọc phiên bản dữ liệu nào.

Theo dõi workflow cần nối ba lớp: **lịch sử thực thi**, **phụ thuộc của công việc và dữ liệu**, **tình trạng sản phẩm được công bố**. Cảnh báo dựa trên các lớp đó phải cho biết ảnh hưởng, bằng chứng và hành động phù hợp, thay vì phát một thông báo cho mọi lần task thay trạng thái.

Bài dùng workflow báo cáo doanh thu theo giờ cùng các mốc và ngưỡng **giả định để học**. Không có workflow, lệnh hay cảnh báo nào được thực thi hoặc gửi ra ngoài. Các đối chiếu Airflow dùng tài liệu 2.10.5, không phải khuyến nghị phiên bản mới nhất.

## 1. Bắt đầu từ câu hỏi của người sử dụng dữ liệu

Một hệ quan sát hữu ích cần trả lời được:

- Khoảng dữ liệu người dùng cần đã có bản công bố hợp lệ chưa?
- Nếu chưa, nó đang bị chặn bởi đầu vào, task hay tài nguyên nào?
- Lần chạy gần đây có khác lịch sử về thời gian chờ, số lần thử hoặc chất lượng dữ liệu không?
- Lỗi hiện tại ảnh hưởng những sản phẩm và phân vùng nào?
- Thông báo đã tới người chịu trách nhiệm chưa, và khi nào có thể đóng sự cố?

Task success là một tín hiệu thực thi, chưa phải toàn bộ câu trả lời. Có thể task chỉ nộp job từ xa, có thể đầu ra sai phân vùng hoặc một bước làm mới bản đọc còn lỗi.

Airflow xác định trạng thái cuối DAG run dựa vào các task lá; trigger rule của task lá có thể khiến run được đánh dấu thành công dù một bước ở giữa lỗi. Vì vậy, cần đối chiếu chất lượng và phiên bản công bố của sản phẩm. [Trạng thái DAG run Airflow 2.10.5](https://airflow.apache.org/docs/apache-airflow/2.10.5/core-concepts/dag-run.html#dag-run-status).

### Tách các tín hiệu theo vai trò

| Tín hiệu | Câu hỏi phù hợp | Giới hạn nếu dùng riêng |
|---|---|---|
| Lịch sử task/run | Task nào đã chờ, chạy, thử lại hoặc lỗi? | Không tự chứng minh đầu ra đúng và đầy đủ |
| Metrics | Xu hướng, tỷ lệ và phân bố thay đổi thế nào? | Một con số tổng hợp khó giải thích một lần lỗi cụ thể |
| Log | Điều gì đã xảy ra trong một lần thử? | Khó phát hiện kỳ bị thiếu nếu không có phép kiểm tra kỳ vọng |
| Trace/lineage | Job, task và dataset nào liên quan? | Khai báo thiết kế có thể khác dữ liệu thực đọc |
| Manifest và báo cáo chất lượng | Phiên bản dữ liệu nào đã hoàn tất và được chấp nhận? | Không tự giải thích mọi nguyên nhân hạ tầng |
| Cảnh báo | Có tình trạng cần con người hoặc hệ tự phục hồi xử lý không? | Chỉ hữu ích khi có chủ thể và hành động rõ |

Không cần dùng cùng một nền tảng cho mọi tín hiệu, nhưng các danh tính liên kết phải nhất quán để có thể đi từ cảnh báo tới run, log và phiên bản dữ liệu.

## 2. Tình huống giả định: công bố doanh thu mỗi giờ

Workflow revenue_hourly phụ trách khoảng:

~~~text
Ngày mô phỏng: 2030-05-06 UTC
S = 05:00:00
E = 06:00:00
Khoảng dữ liệu = [05:00,06:00)
Hạn công bố của kỳ này = 06:45:00 UTC
~~~

Một bản công bố được chấp nhận khi:

- Dữ liệu đơn hàng đúng khoảng và phiên bản nguồn đã chọn hoàn tất.
- Snapshot khách hàng và bộ tỷ giá đáp ứng chính sách đầu vào cho kỳ đó.
- Candidate doanh thu vượt các kiểm tra bắt buộc.
- Commit công bố đã hoàn tất và có manifest/output version có thể xác minh.
- Người dùng có đường đọc tới phiên bản được công bố theo hợp đồng của sản phẩm.

Mốc 06:45 là hạn giả định của bài, không phải tính năng SLA mặc định của công cụ.

~~~mermaid
flowchart LR
    W["wait_orders_ready"] --> E["extract_orders"]
    E --> O["check_orders"]
    C["snapshot_customers"] --> CQ["check_customers"]
    R["load_rates"] --> RQ["check_rates"]

    O --> A["aggregate_revenue"]
    CQ --> A
    RQ --> A

    A --> Q["check_revenue"]
    Q --> P["publish_revenue"]
~~~

Mọi input của aggregate_revenue phải được gắn phiên bản và đúng phạm vi được quy định. Cạnh trong DAG cho biết điều kiện trước–sau; manifest/lineage cho biết dữ liệu thực sự được đọc.

### Trace của một lần chạy

Mọi giờ sau đây thuộc ngày 2030-05-06 UTC. Để tính tay, giả sử không có retry, khoảng chuyển tiếp không được ghi riêng ngoài những hàng đợi đã nêu.

| Bước | Diễn biến quan sát | Kết thúc |
|---|---|---|
| wait_orders_ready | Bắt đầu chờ 06:00; manifest nguồn đạt điều kiện lúc 06:10 | 06:10 |
| extract_orders | Xếp hàng 06:10–06:12; chạy 06:12–06:20 | 06:20 |
| check_orders | Chạy 06:20–06:23 | 06:23 |
| snapshot_customers | Xếp hàng 06:00–06:01; chạy 06:01–06:07 | 06:07 |
| check_customers | Chạy 06:07–06:09 | 06:09 |
| load_rates | Xếp hàng 06:00–06:01; chạy 06:01–06:04 | 06:04 |
| check_rates | Chạy 06:04–06:06 | 06:06 |
| aggregate_revenue | Đủ input 06:23; xếp hàng tới 06:28; chạy tới 06:40 | 06:40 |
| check_revenue | Chạy 06:40–06:44 | 06:44 |
| publish_revenue | Chạy và commit 06:44–06:46 | 06:46 |

Khoảng chờ nguồn 10 phút không đồng nghĩa dùng CPU liên tục 10 phút. Tương tự, thời gian task đang chờ hoặc deferred phải được phân loại trước khi diễn giải chi phí.

## 3. Đề tự phân tích trước khi xem lời giải

Dùng đúng trace trên:

1. Tại 06:20, input bắt buộc nào còn chưa đạt để aggregate_revenue chạy?
2. Tính thời gian từ E đến công bố, và mức trễ so với hạn 06:45.
3. Xác định nhánh kết thúc input muộn nhất và đường phụ thuộc quyết định thời điểm công bố trong trace.
4. Tách thời gian tính toán/kiểm tra/công bố trên đường đó khỏi chờ nguồn và hàng đợi.
5. Nếu chỉ giảm load_rates một phút, thời điểm công bố có tự sớm hơn một phút không?
6. Tại 06:23, với thời gian còn lại của các bước sau theo trace, aggregate_revenue muộn nhất phải bắt đầu lúc nào để kịp hạn?
7. Nếu run chưa từng được tạo cho kỳ [05:00,06:00), callback task failure có đủ phát hiện không?

Phần tiếp theo là lời giải tham chiếu và cách thiết kế quan sát cho tình huống này. Các phép thay đổi sau đó là các ca độc lập, không cộng tất cả vào một lần chạy.

## 4. Tự đối chiếu: đường phụ thuộc và phần thời gian còn lại

Tại 06:20, extract_orders đã xong nhưng check_orders đang chạy tới 06:23. Snapshot khách hàng và tỷ giá đã được kiểm tra từ 06:09 và 06:06. Vì vậy nhánh đơn hàng còn chặn aggregate_revenue.

Thời điểm các nhánh cung cấp input đạt điều kiện:

~~~text
Nhánh đơn hàng:   06:23
Nhánh khách hàng: 06:09
Nhánh tỷ giá:     06:06

Mốc đủ input cho aggregate_revenue = max(06:23,06:09,06:06)
                                  = 06:23
~~~

Đường quyết định trong trace:

~~~text
wait_orders_ready
    -> extract_orders
    -> check_orders
    -> aggregate_revenue
    -> check_revenue
    -> publish_revenue
~~~

Tính từ E=06:00 đến commit 06:46 là 46 phút; trễ hạn 06:45 một phút.

| Thành phần trên đường này | Thời gian |
|---|---:|
| Chờ nguồn đơn hàng | 10 phút |
| Hàng đợi extract_orders | 2 phút |
| extract_orders thực thi | 8 phút |
| check_orders thực thi | 3 phút |
| Hàng đợi aggregate_revenue | 5 phút |
| aggregate_revenue thực thi | 12 phút |
| check_revenue thực thi | 4 phút |
| publish_revenue và commit | 2 phút |
| Tổng | 46 phút |

Thời gian chạy các bước xử lý/kiểm tra/công bố trên đường này là 8+3+12+4+2=29 phút. Chờ nguồn và hàng đợi là 10+2+5=17 phút. Tổng thời gian task toàn DAG không được dùng làm độ trễ đầu cuối vì một số nhánh diễn ra đồng thời.

Đây là phép giải thích một trace đã biết. Để kết luận nguyên nhân gốc của hàng đợi, còn cần log và metrics tài nguyên; chỉ thấy chờ năm phút chưa đủ kết luận thiếu worker hay pool.

### Đường găng lý thuyết và đường quan sát

Với đồ thị và trọng số thời gian đã xác định, đường găng là đường dài nhất quyết định cận hoàn thành theo các giả định của mô hình. Trong chạy thực tế, chờ nguồn, hàng đợi, retry và tài nguyên dùng chung có thể làm một đường khác trở thành nhánh quyết định.

Bài đang dùng hai phép nhìn bổ sung:

- Đồ thị dependency chỉ ra những điều kiện bắt buộc nối tiếp.
- Trace timestamp cho biết điều kiện nào và khoảng chờ nào thực sự giữ output trong lần chạy này.

Nếu không có timestamp đủ điều kiện hoặc xếp hàng, không nên gộp toàn bộ khoảng trống vào “thời gian chạy SQL”.

### Cải thiện nhánh nào có tác dụng?

Giảm load_rates từ ba phút thực thi xuống hai phút làm nhánh tỷ giá sẵn sàng lúc 06:05. Nhánh đơn hàng vẫn xong lúc 06:23, nên với các giả định còn lại giữ nguyên, mốc đủ input không đổi.

Ngược lại, giảm hàng đợi aggregate_revenue từ năm xuống bốn phút cho nó bắt đầu 06:27 và kết thúc 06:39; các bước sau mất sáu phút nên commit 06:45, kịp đúng hạn. Đây là phép thay đổi độc lập, giả định tài nguyên và thời lượng các bước sau không đổi.

Không bỏ check_orders hoặc check_revenue để giảm thời gian. Các quality gate là điều kiện của sản phẩm, không phải phần trễ tùy chọn có thể âm thầm xóa.

## 5. Theo dõi nguy cơ trễ trước khi đã trễ

Tại 06:23, aggregate_revenue còn 12 phút, check_revenue bốn phút và publish hai phút:

~~~text
Thời gian xử lý tối thiểu còn lại theo giả định = 12+4+2 = 18 phút
Bắt đầu aggregate muộn nhất để kịp hạn         = 06:45 − 18 phút
                                               = 06:27
~~~

Nếu vẫn chưa bắt đầu lúc 06:28, mô hình cho thấy không còn đủ thời gian để kịp hạn nếu các thời lượng đó không giảm.

Có thể mô tả một tín hiệu dự báo:

~~~text
projected_finish = now + estimated_remaining_time
deadline_headroom = due_at − projected_finish
~~~

headroom âm là dấu hiệu nguy cơ hoặc dự báo vi phạm. Đây không phải sự thật chắc chắn: estimated_remaining_time có sai số, hàng đợi có thể thay đổi và task đang chạy còn bao lâu cần được ước lượng hợp lý.

Nếu task chưa bắt đầu ở 06:25, theo giả định không còn hàng đợi sau đó:

~~~text
projected_finish = 06:25 + 18 phút = 06:43
headroom = 2 phút
~~~

Một cảnh báo sớm có thể được định nghĩa khi headroom thấp liên tục hoặc khi còn thiếu đầu vào quan trọng. Ngưỡng và thời gian duy trì phải được chọn từ chi phí can thiệp và hành vi lịch sử, không sao chép số hai phút của ví dụ vào mọi workflow.

### Dùng lịch sử để ước lượng mà không trộn các chế độ khác nhau

Cần so các lần có đặc điểm tương đương:

| Chiều phân nhóm | Vì sao cần |
|---|---|
| Scheduled run và backfill | Khối lượng, ưu tiên và tài nguyên có thể khác |
| Code/config version | Một thay đổi triển khai có thể đổi thời gian xử lý |
| Phạm vi dữ liệu và kích thước input | Nhiều dữ liệu hơn thường tạo tải khác |
| Ngày/giờ hoặc mùa vụ phù hợp | Khối lượng và nguồn sẵn sàng có thể theo chu kỳ |
| Số lần thử và trạng thái cuối | Retry tạo độ trễ khác một lần chạy trơn |
| Worker/engine/resource profile | Cấu hình tính toán có thể đổi hiệu năng |

Median giúp nhìn mức điển hình; các phân vị cao giúp nhìn đuôi phân bố. Cần đủ mẫu và ghi quy tắc tính phân vị. Không lấy một mẫu rất ít rồi trình bày p95 như một cam kết chính xác.

Cũng không cộng p95 của mọi task và gọi đó là p95 đầu cuối. Các thời lượng có thể tương quan và có nhánh song song; hãy đo phân bố đầu cuối thực tế hoặc dùng mô hình dự báo có giả định rõ.

Lần chạy failed hoặc bị dừng không nên biến mất khỏi dashboard chỉ vì thiếu end timestamp thành công. Tách nhóm lỗi, đang chạy và thành công để tránh một lịch sử trông nhanh hơn chỉ vì đã loại những lần chậm nhất.

## 6. Những đường phụ thuộc quan trọng hơn đường dài nhất

“Quan trọng” còn phụ thuộc ảnh hưởng dữ liệu và khả năng phục hồi:

| Kiểu phụ thuộc | Tại sao cần theo dõi |
|---|---|
| Nằm trên đường quyết định thời gian công bố | Chậm ở đây có thể đẩy output trễ |
| Một nguồn được nhiều sản phẩm dùng chung | Một sự cố có phạm vi ảnh hưởng lớn |
| Quality gate trước công bố | Lỗi phải chặn dữ liệu không đạt |
| Dữ liệu phiên bản ngày trước | Sửa lịch sử có thể lan sang nhiều kỳ |
| Bước commit không thể xác nhận rõ | Task lỗi nhưng dữ liệu có thể đã được ghi |
| Consumer ngoài DAG | DAG thành công nhưng sản phẩm người dùng vẫn có thể cũ |

Tỷ giá trong trace chưa phải nhánh chậm nhất, nhưng nếu bị sai schema hoặc thiếu đồng tiền cần dùng thì vẫn chặn báo cáo. Tốc độ và tính bắt buộc là hai thuộc tính khác nhau.

Đồ thị task cho biết đường điều khiển; lineage gắn dataset, phiên bản và job thực thi giúp lần ra ảnh hưởng ngoài ranh giới DAG. OpenLineage tách Job, Run và Dataset để quan sát các quan hệ đầu vào/đầu ra qua nhiều hệ thống. [Mô hình đối tượng OpenLineage](https://openlineage.io/docs/spec/object-model/).

Một cạnh lineage khai báo từ lúc thiết kế không tự chứng minh run đã đọc đúng input. Metadata của lần chạy cần ghi dataset/partition/version thật và liên kết với output được công bố.

## 7. Lưu lịch sử đủ để giải thích một lần chạy

Một hàng chỉ có dag_id, status và duration không đủ phân biệt retry, chạy bù hay dữ liệu được xuất bản. Có thể tổ chức lịch sử thành các thực thể liên kết:

| Thực thể | Metadata quan trọng |
|---|---|
| Workflow run | workflow_id, run_id, loại kích hoạt, khoảng mục tiêu, mốc lịch, code/config version |
| Task instance và lần thử | task_id, map_index nếu có, attempt identity, trạng thái và các mốc chuyển trạng thái |
| Job bên ngoài | Engine, application/query/job ID, trạng thái quan sát, đường dẫn log |
| Input đã chọn | Dataset, phân vùng, phiên bản, manifest và bằng chứng hoàn tất |
| Output | Candidate version, quality report, published version, commit reference |
| Sự cố/cảnh báo | Danh tính sự cố, ảnh hưởng, thời điểm phát hiện, chủ thể xử lý và trạng thái giải quyết |

run_id xác định một lần chạy điều phối; partition xác định phần dữ liệu nghiệp vụ. Không dùng hai khái niệm này thay cho nhau. Một phân vùng có thể có nhiều lần tính, và một run có thể tạo nhiều dataset.

### Ghi các mốc thay vì chỉ ghi một duration

Với mỗi bước cần quan sát, cố gắng có:

~~~text
eligible_at
queued_at
started_at
finished_at
attempt_state
external_job_id
observed_at
~~~

eligible_at trong thiết kế này là lúc các điều kiện đã biết cho bước đó được thỏa, không phải tên trường được hứa có sẵn ở mọi công cụ. Nếu nền tảng không cung cấp, cần suy ra từ sự kiện hoặc ghi nó ở adapter, đồng thời nêu sai số.

observed_at là thời điểm hệ quan sát nhận hoặc xác minh sự kiện. Nó có thể muộn hơn timestamp nguồn báo. Sự kiện đến trễ không được làm lịch sử bị sắp theo thứ tự nhận rồi nhầm thành thứ tự thực thi.

Khi tính chênh lệch giữa timestamp từ nhiều máy, cần đồng hồ được đồng bộ và phát hiện giá trị bất hợp lý. Một thời lượng âm không nên bị ép thành 0 rồi mất dấu lỗi đo lường.

Airflow 2.10.5 hiển thị lịch sử các lần thử/clear trong task instance history; tài liệu cũng nêu một số đối tượng liên quan như XCom và template đã render không nằm trong lịch sử đó. Vì thế cần xác định dữ liệu truy nguồn nào phải được lưu bền vững ngoài giao diện lịch sử task. [Task instance history Airflow 2.10.5](https://airflow.apache.org/docs/apache-airflow/2.10.5/core-concepts/dag-run.html#task-instance-history).

### Ví dụ sự kiện có cấu trúc

~~~json
{
  "event_type": "candidate_completed",
  "workflow_id": "revenue_hourly",
  "run_id": "example_run_0506_05",
  "task_id": "aggregate_revenue",
  "attempt": 1,
  "interval_start": "2030-05-06T05:00:00Z",
  "interval_end_exclusive": "2030-05-06T06:00:00Z",
  "request_id": "example_revenue_request",
  "input_manifest_refs": [
    "orders_v1",
    "customers_v3",
    "rates_v2"
  ],
  "candidate_version": "revenue_candidate_v1",
  "finished_at": "2030-05-06T06:40:00Z"
}
~~~

Các ID ở đây là nhãn giả định. candidate_completed không phải published: tới 06:40 vẫn còn kiểm tra và commit. Một sự kiện xuất bản riêng cần chỉ rõ published_version và bằng chứng commit sau quality gate.

Nếu cùng sự kiện bị gửi lại, hệ lưu lịch sử cần nhận diện được danh tính sự kiện hoặc có cách chuẩn hóa để không đếm một lần hoàn tất thành hai. attempt number một mình không đủ làm khóa toàn hệ thống; phải gắn với workflow/run/task và phạm vi mapping khi có.

### Log, metrics và manifest có vòng đời khác nhau

Có thể giữ log chi tiết trong thời hạn phù hợp, giữ metrics tổng hợp lâu hơn và giữ manifest của sản phẩm đủ lâu để truy nguồn. Cần quy định rõ thay vì để khả năng giải thích báo cáo phụ thuộc vào một worker còn tệp log hay không.

Không ghi token, mật khẩu hoặc toàn bộ dòng dữ liệu nhạy cảm vào log để “dễ debug”. Tham chiếu artifact cùng metadata cần thiết thường giúp truy vết tốt hơn một payload lớn không kiểm soát.

## 8. Metrics cần phản ánh cả độ đúng và độ trễ

Nhóm metric khái niệm của bài:

| Nhóm | Ví dụ chỉ số | Dùng để tìm hiểu |
|---|---|---|
| Tiến độ kỳ dữ liệu | Kỳ kỳ vọng chưa công bố; độ trễ từ E tới commit | Người dùng có dữ liệu đúng kỳ chưa? |
| Nguồn | Chờ manifest, input thiếu phân vùng, schema không đạt | Workflow bị chặn trước xử lý không? |
| Hàng đợi | queued-to-start, task chờ slot, run đang tồn | Có nghẽn điều phối/tài nguyên không? |
| Thực thi | Duration từng bước, retry, trạng thái job bên ngoài | Bước nào chậm hoặc không ổn định? |
| Chất lượng | Kiểm tra bắt buộc failed, bản candidate bị từ chối | Có đủ điều kiện xuất bản không? |
| Công bố | Commit thành công, xác nhận phiên bản, consumer refresh | Dữ liệu đã tới đường đọc chưa? |
| Hệ quan sát | Lần thu thập gần nhất, lỗi exporter/callback, thử thông báo | Có tin được dashboard và cảnh báo không? |

Các tên ở bảng là thiết kế nghiệp vụ, không phải danh sách tên metric có sẵn nguyên văn của Airflow.

Airflow 2.10.5 có thể xuất metrics qua StatsD hoặc OpenTelemetry, với các metric cho scheduler, executor, task và pool. Cần kiểm tra tên, đơn vị và tag theo phiên bản/cấu hình trước khi viết truy vấn giám sát. [Metrics Airflow 2.10.5](https://airflow.apache.org/docs/apache-airflow/2.10.5/administration-and-deployment/logging-monitoring/metrics.html).

Một exporter không tự biết doanh thu kỳ 05:00 đã được công bố đúng phiên bản; trạng thái đó cần được nối từ manifest và hợp đồng sản phẩm.

### Tránh label làm số chuỗi tăng theo mọi lần chạy

run_id, order_id hoặc URI candidate đầy đủ có số giá trị tăng liên tục. Đưa tất cả vào label của metric dài hạn có thể tạo rất nhiều time series.

Có thể giữ label tổng hợp ở mức workflow, task, environment, loại run hoặc loại lỗi hữu hạn; đưa danh tính run/partition/version chi tiết vào log, trace hoặc bảng lịch sử có thể tra cứu. Cần cân bằng với công cụ thực tế, không đặt một quy tắc “cấm mọi nhãn phân vùng” cho mọi mô hình thu thập.

Metrics dùng để phát hiện và khoanh vùng; đường dẫn tới lịch sử chi tiết giúp đi từ một đỉnh bất thường tới các lần chạy cụ thể.

### Theo dõi kỳ bị thiếu, kể cả khi không có lỗi task

Định nghĩa tập kỳ phải có từ lịch và các ngoại lệ được chấp nhận. Một bộ kiểm tra độc lập đối chiếu:

~~~text
Expected intervals tới mốc kiểm tra
    trừ
Intervals có published version hợp lệ
    =
Intervals chưa đáp ứng sản phẩm
~~~

Kỳ nghỉ, lịch tạm dừng hoặc sản phẩm đã ngừng phải được mô hình hóa rõ để không báo thiếu vô ích. Đồng thời, một run backfill vừa thành công cho kỳ cũ không được làm metric “lần thành công gần nhất” che đi kỳ hiện tại đang thiếu.

Tại câu 7 của phần đề: nếu run chưa được tạo, không có task failure để callback quan sát. Phép đối chiếu kỳ kỳ vọng và manifest là một cách phát hiện tình trạng này.

## 9. Thiết kế cảnh báo theo ảnh hưởng và hành động

Một cảnh báo nên nói rõ sản phẩm nào đang thiếu hoặc có nguy cơ thiếu, kỳ nào bị ảnh hưởng và bước tiếp theo để xác minh. Task failed có thể là nguyên nhân cần điều tra, nhưng không phải mọi retry đều cần gọi người trực ngay.

Prometheus khuyến nghị ưu tiên triệu chứng ảnh hưởng người dùng, giữ cảnh báo đơn giản và cung cấp đường tới thông tin chẩn đoán. Với xử lý offline, độ trễ dữ liệu đi qua hệ thống là một tín hiệu quan trọng. [Thực hành cảnh báo của Prometheus](https://prometheus.io/docs/practices/alerting/).

Ma trận minh họa cho sản phẩm của bài:

| Điều kiện | Mức phản ứng giả định | Người xử lý đầu tiên | Hành động |
|---|---|---|---|
| Chưa có manifest hợp lệ cho kỳ sau hạn công bố | Sự cố sản phẩm cần xử lý | Chủ sản phẩm/pipeline | Xác nhận đường đọc, tìm bước chặn và phạm vi ảnh hưởng |
| Quality gate bắt buộc thất bại | Chặn công bố; chuyển đúng nhóm | Chủ dữ liệu/logic liên quan | Kiểm tra báo cáo chất lượng và input version |
| Headroom dự báo thấp trong thời gian đủ tin cậy | Cảnh báo sớm | Nhóm vận hành pipeline | Xem input còn thiếu và hàng đợi trên đường quyết định |
| Một retry đã tự phục hồi, sản phẩm vẫn đúng hạn | Lưu sự kiện hoặc tổng hợp xu hướng | Chủ task khi cần | Không bắt người trực xử lý một lỗi đã hết ảnh hưởng |
| Xuất hiện lỗi scheduler/worker diện rộng | Sự cố nền tảng nếu có ảnh hưởng | Nhóm nền tảng | Kiểm tra hạ tầng và các sản phẩm bị chặn |
| Telemetry ngừng cập nhật | Cảnh báo chất lượng quan sát | Nhóm quan sát/nền tảng | Xác minh hệ thống thực tế qua đường độc lập |

Các mức này là thiết kế ví dụ, không phải SLA của mọi tổ chức. Nếu một lần lỗi có hậu quả nghiệp vụ nghiêm trọng dù chưa chạm deadline, cần tiêu chí phù hợp với sản phẩm đó.

### Cảnh báo sớm và vi phạm thật cần có nhãn khác nhau

Tại 06:25, aggregate chưa bắt đầu và headroom theo mô hình còn hai phút. Có thể phát một cảnh báo nguy cơ theo ngưỡng đã chọn. Tới sau 06:45 nếu chưa có bản công bố hợp lệ, đó là vi phạm hạn thực tế.

Không ghi “đã trễ” chỉ vì một dự báo vượt hạn. Ngược lại, khi đã qua hạn, đừng đợi task báo failed mới phát hiện; task có thể đang chạy hoặc bị kẹt mãi.

Nếu lịch đánh giá cảnh báo mỗi phút và còn có độ trễ thu thập, một vi phạm lúc 06:45 có thể chỉ được quan sát sau đó. Cần ghi detected_at riêng với due_at và thời điểm sự kiện, không hứa thông báo xuất hiện đúng giây đầu tiên.

### Khóa gộp cảnh báo cần giữ được phạm vi sản phẩm

Một khóa sự cố có thể gồm:

~~~text
(environment, product, target_interval, symptom_type)
~~~

Nhiều task retry cùng ảnh hưởng một kỳ có thể cập nhật cùng sự cố. attempt number không nên mặc nhiên tạo một lần gọi người mới.

Ngược lại, gộp mọi kỳ vào một thông báo “revenue lỗi” có thể che việc nhiều khoảng dữ liệu còn thiếu. Có thể gộp thông báo ở mức người nhận, nhưng lịch sử vẫn phải liệt kê chính xác những kỳ chưa đáp ứng.

Nếu cùng một nguồn chặn nhiều downstream, dùng một sự cố nguồn cùng danh sách sản phẩm ảnh hưởng và các sự cố triệu chứng được liên kết. Tránh gửi hàng chục thông báo độc lập không cho thấy quan hệ chung. Việc giảm nhiễu không được xóa dấu vết chất lượng hay thời hạn của từng sản phẩm.

### Nội dung thông báo có thể hành động

Mẫu thông báo thiết kế, không được gửi trong bài:

~~~text
Sản phẩm: revenue_hourly
Kỳ dữ liệu: [2030-05-06 05:00Z, 06:00Z)
Triệu chứng: chưa có bản công bố hợp lệ sau hạn 06:45Z
Phát hiện lúc: 06:46Z
Quan sát gần nhất: publish đang chạy/chưa xác minh commit
Phiên bản candidate: revenue_candidate_v1
Ảnh hưởng: bản đọc cho kỳ này chưa đáp ứng hợp đồng
Người phụ trách: nhóm sở hữu revenue_hourly
Liên kết cần có: run, task log, quality report, manifest, hướng dẫn xử lý
Bước đầu: xác minh commit và published version trước khi chạy lại
~~~

Nếu hệ quan sát chỉ biết “chưa thấy commit”, không viết “commit chắc chắn thất bại”. Cách diễn đạt cần phản ánh bằng chứng và tránh khiến người vận hành tính lại một công việc đã công bố nhưng mất phản hồi.

Thông báo khôi phục nên chỉ rõ kỳ và phiên bản đã được xác minh. Một task aggregate trở lại success chưa đủ để đóng sự cố “chưa có dữ liệu cho người dùng”.

## 10. Cài điểm phát sự kiện và hiểu giới hạn callback

Airflow có callback cho thành công, thất bại, retry và một số sự kiện khác. Callback chỉ được gọi cho các thay đổi trạng thái do worker thực thi theo ngữ nghĩa tài liệu; thay đổi bằng UI/CLI không tự chạy callback. Lỗi callback xuất hiện ở scheduler log thay vì task log trong phiên bản này. [Callbacks Airflow 2.10.5](https://airflow.apache.org/docs/apache-airflow/2.10.5/administration-and-deployment/logging-monitoring/callbacks.html).

Do đó, callback task không phải nguồn sự thật duy nhất cho:

- Một kỳ không hề có run.
- Một thay đổi trạng thái thủ công.
- Một output đã commit nhưng metadata điều phối chưa phản ánh.
- Một thông báo bị lỗi ở chính tầng gửi.

Có thể dùng callback để phát sự kiện thực thi tới hệ quan sát, kết hợp bộ đối chiếu định kỳ kiểm tra sản phẩm. Nếu cần bảo đảm không mất sự kiện quan trọng, thiết kế việc lưu/gửi lại phù hợp thay vì chỉ gọi một HTTP endpoint rồi bỏ qua lỗi.

### Giả mã đánh giá hạn công bố

~~~text
VỚI MỖI KỲ KỲ VỌNG:
    đọc hợp đồng kỳ và hạn công bố
    đọc manifest hiện hành cùng bằng chứng chất lượng
    đọc trạng thái thu thập quan sát gần nhất

    nếu dữ liệu quan sát không đủ tin cậy:
        phát trạng thái OBSERVATION_UNKNOWN
        kiểm tra đường quan sát độc lập

    nếu đã xác minh bản công bố đáp ứng hợp đồng:
        cập nhật trạng thái kỳ là READY
        đóng sự cố thiếu dữ liệu tương ứng nếu có

    nếu chưa đáp ứng và now > due_at:
        mở hoặc cập nhật sự cố DEADLINE_MISSED

    nếu chưa tới hạn:
        tính nguy cơ theo các phụ thuộc còn thiếu và ước lượng thời gian
        phát cảnh báo sớm khi đạt điều kiện đã định
~~~

Các trạng thái viết hoa là nhãn thiết kế trong bài, không phải enum có sẵn của Airflow.

UNKNOWN không được trình bày như READY. Đồng thời, một lỗi exporter chưa chứng minh dữ liệu nghiệp vụ mất; cần tách sự cố quan sát và tình trạng sản phẩm, rồi xác minh qua manifest hoặc đường đọc độc lập.

## 11. Từ cảnh báo tới bằng chứng nguyên nhân

Đối với một kỳ trễ, có thể đi theo trình tự:

1. Xác minh đúng kỳ, hợp đồng và phiên bản người dùng đang đọc.
2. Kiểm tra có output đã commit nhưng mất xác nhận hay không.
3. Tìm bước chưa hoàn tất bắt buộc trước publish.
4. Tại điểm hội tụ, tìm input hoặc quality gate chưa đạt.
5. Tách chờ nguồn, hàng đợi, runtime, retry và job từ xa.
6. Xem thay đổi code/config/input hoặc tài nguyên so với lịch sử tương đương.
7. Chọn hành động có phạm vi phù hợp và xác minh sản phẩm sau xử lý.

Trong trace của bài, không cần điều tra tỷ giá trước chỉ vì task đó đứng đầu danh sách cảnh báo. Tại 06:20 nó đã xong; check_orders là điều kiện còn thiếu. Tại 06:25 tất cả input đã xong; cần xem vì sao aggregate vẫn xếp hàng.

Một task downstream ở upstream_failed thường là hậu quả của điều kiện trước đó. Không retry mọi descendant cùng lúc mà chưa khôi phục input hoặc gate bắt buộc. Nếu input hỏng, lặp truy vấn sẽ không làm nó đúng.

Hành động phục hồi có thể là bổ sung tài nguyên, sửa input, chạy lại phần DAG hoặc chỉ xác nhận/refresh output đã có. Cần dựa vào bằng chứng của từng lớp, giữ lịch sử trước và sau khi can thiệp.

## 12. Tổ chức màn hình quan sát để đi từ ảnh hưởng tới nguyên nhân

Một màn hình tổng quan nên cho thấy tình trạng sản phẩm trước, rồi dẫn tới chi tiết thực thi:

| Mức nhìn | Nội dung cần thấy | Liên kết đi sâu |
|---|---|---|
| Sản phẩm | Kỳ kỳ vọng, trạng thái READY/MISSING/UNKNOWN theo thiết kế, hạn và phiên bản hiện hành | Manifest và đường đọc |
| Workflow run | Đồ thị task, khoảng dữ liệu, code/config, tiến độ | Các task chưa hoàn tất |
| Đường phụ thuộc | Nhánh hội tụ muộn nhất, headroom, thời gian còn lại | Input hoặc hàng đợi đang chặn |
| Task/lần thử | Thời gian chờ, runtime, retry, job bên ngoài | Log và giao diện engine |
| Dữ liệu | Input/output versions, kiểm tra, số dòng và đối soát | Báo cáo chất lượng và lineage |

Dùng cùng chuẩn timestamp và hiển thị múi giờ rõ ràng. Khoảng nghiệp vụ của kỳ không được đổi chỉ vì người xem chuyển múi giờ giao diện.

Một task đang màu xanh không cần đứng đầu cảnh báo nếu sản phẩm liên quan đã sẵn sàng. Ngược lại, một kỳ thiếu run cần xuất hiện trong màn hình sản phẩm ngay cả khi màn hình task không có hàng failed nào.

### Giữ lịch sử qua các lần thử

Airflow ghi log riêng theo task, run và attempt; task mapping còn có map_index. Các ID đó giúp chọn đúng log thay vì đọc nhầm lần thử đã lỗi trước đó hoặc lần thử thành công mới nhất. [Logging task trong Airflow 2.10.5](https://airflow.apache.org/docs/apache-airflow/2.10.5/administration-and-deployment/logging-monitoring/logging-tasks.html).

Khi task có job Spark hoặc truy vấn warehouse, log điều phối cần chứa tham chiếu tới job/query ID. Không nhất thiết sao chép toàn bộ log engine vào scheduler, nhưng phải đi được từ task tới nơi chứa bằng chứng thực thi.

Một lịch sử tốt giữ được cả lỗi đã tự phục hồi. Nếu ba lần chạy gần đây đều retry rồi thành công đúng hạn, có thể chưa cần sự cố sản phẩm nhưng vẫn có tín hiệu giảm độ ổn định để chủ task điều tra.

### Ghi nhận thay đổi và hành động vận hành

Nếu người vận hành clear task, đổi pool, tăng tài nguyên hoặc công bố lại candidate, cần gắn hành động với thời điểm, phạm vi và mục đích. Việc này giúp phân biệt “độ trễ tự hết” với “đã được can thiệp”.

Không xóa lịch sử failed chỉ để dashboard trông sạch. Có thể đánh dấu sự cố đã khôi phục, nhưng các lần thử và dữ liệu đã quan sát vẫn cần tồn tại theo chính sách lưu trữ.

Đối với dữ liệu được sửa, nên giữ thông tin bản nào đã bị thay thế và bản nào đang hiện hành. Không chỉ lưu “lần task thành công cuối” nếu người dùng cần truy lại báo cáo cũ.

## 13. Kiểm tra chính hệ quan sát và cảnh báo

Một luồng dữ liệu hoạt động tốt chưa chứng minh cảnh báo sẽ đến khi có sự cố. Cần kiểm tra cả đường thu thập, đánh giá, định tuyến và nhận thông báo.

Bài chỉ đề xuất các ca; không gửi thông báo hay gây lỗi trên hệ thống thật:

| Ca độc lập | Điều kiện mô phỏng | Điều cần xác nhận |
|---|---|---|
| M1 — Không tạo run | Đã qua hạn kỳ nhưng không có task nào bắt đầu | Bộ đối chiếu kỳ vọng phát hiện kỳ thiếu |
| M2 — Task retry rồi phục hồi | Một lần thử lỗi, lần sau thành công đúng hạn | Giữ lịch sử retry, không tạo nhiều sự cố sản phẩm vô ích |
| M3 — Gate chất lượng lỗi | Candidate tồn tại nhưng kiểm tra bắt buộc không đạt | Không READY, không đóng sự cố chỉ vì aggregate success |
| M4 — Commit mất phản hồi | Kho đích có bản hợp lệ, task publish báo lỗi | Có thể xác minh commit, tránh tính lại mù |
| M5 — Callback lỗi | Sự kiện task có nhưng tầng gửi callback thất bại | Phát hiện lỗi quan sát/gửi; bộ kiểm tra sản phẩm vẫn hoạt động |
| M6 — Telemetry cũ | Collector không cập nhật | Hiển thị UNKNOWN hoặc trạng thái tương đương, không coi là không lỗi |
| M7 — Nhiều downstream cùng bị chặn | Một manifest nguồn thiếu | Có quan hệ sự cố nguồn và danh sách ảnh hưởng, tránh lặp thông báo |
| M8 — Sự kiện gửi lại | Cùng attempt/sự kiện được giao nhiều lần | Không tăng số lỗi hoặc mở sự cố mới vì trùng vận chuyển |
| M9 — Backfill vừa thành công | Kỳ cũ có bản mới, kỳ hiện tại còn thiếu | Thành công lịch sử không che vi phạm hiện tại |
| M10 — Hết triệu chứng | Đã xác minh phiên bản đầu ra hợp lệ cho kỳ bị ảnh hưởng | Đóng đúng sự cố và ghi thời điểm phục hồi |

Đối với đường thông báo, có thể dùng một sự kiện thử có nhãn rõ và tuyến nhận dành cho kiểm thử. Xác minh nó thực sự tới đầu nhận, không chỉ thấy hàm gửi trả mã thành công. Việc này cần được thiết kế trong phạm vi môi trường và quy trình vận hành; bài không thực hiện hành động đó.

Cũng cần thử logic gộp và đóng sự cố. Một thông báo recovery cho kỳ 04:00 không được đóng sự cố kỳ 05:00; một bản candidate mới chưa kiểm tra không được tự xóa cảnh báo dữ liệu chưa sẵn sàng.

## 14. Bài tập củng cố

Dùng trace ở phần 2. Mỗi thay đổi là một ca độc lập:

1. Tại 06:20, vì sao aggregate chưa được phép chạy dù extract_orders đã xong?
2. Tính tổng thời gian chờ trên đường quyết định và tổng thời gian xử lý/kiểm tra/công bố trên cùng đường đó.
3. Nếu giảm snapshot_customers hai phút, thời điểm công bố theo giả định có đổi không?
4. Nếu aggregate bắt đầu ngay 06:23 thay vì 06:28, giữ các thời lượng sau nó, thời điểm commit là bao nhiêu?
5. Tại 06:25 aggregate chưa bắt đầu. Theo mô hình thời lượng còn lại 18 phút và không có chờ bổ sung, headroom còn bao nhiêu?
6. Nếu publish task success nhưng manifest chỉ thuộc kỳ [04:00,05:00), có thể coi kỳ [05:00,06:00) đã READY không?
7. Nếu chưa từng có run của kỳ 05:00, chỉ gắn on_failure_callback vào task có đủ không?
8. Nếu callback gửi lỗi nhưng pipeline đã công bố đúng, cần tách những trạng thái nào?
9. Tại sao một run_id riêng cho từng lần chạy hữu ích trong log nhưng có thể không phù hợp làm label cho mọi metric dài hạn?
10. Tại sao p95 đầu cuối không tự bằng tổng p95 của các task?
11. Nếu task lá dọn dẹp chạy với điều kiện rộng và thành công, vì sao vẫn cần kiểm tra hợp đồng sản phẩm?
12. Khi thông báo “chưa thấy commit”, bước đầu có nên luôn là chạy lại aggregate không?

### Tự đối chiếu

1. check_orders còn chạy tới 06:23 và là quality gate bắt buộc. Tồn tại raw chưa đồng nghĩa input đã được chấp nhận.
2. Chờ nguồn 10 phút, hàng đợi extract hai phút và aggregate năm phút: tổng 17 phút. Các bước thực thi trên đường đó mất 29 phút, cộng thành 46 phút tới commit.
3. Không, nếu mọi yếu tố khác giữ nguyên. Nhánh khách hàng đã xong 06:09, trước nhánh đơn hàng 06:23.
4. Aggregate kết thúc 06:35, kiểm tra tới 06:39, publish tới 06:41. Kết quả sớm hơn hạn bốn phút.
5. Dự báo commit 06:43, nên headroom hai phút. Đây là ước lượng dựa trên giả định, chưa là bảo đảm.
6. Không. Phải khớp dataset, khoảng mục tiêu, phiên bản và bằng chứng chất lượng; task success cho kỳ khác không bù kỳ đang thiếu.
7. Không. Không có task failure để callback nhận. Cần kiểm tra kỳ kỳ vọng và trạng thái sản phẩm bằng cơ chế độc lập.
8. Tình trạng sản phẩm có thể READY trong khi đường quan sát/gửi đang lỗi. Cần xác minh dữ liệu qua bằng chứng độc lập, sửa cảnh báo và tránh suy diễn dữ liệu mất.
9. Nó giúp liên kết một lần chạy cụ thể nhưng tạo số giá trị tăng liên tục. Có thể dùng metrics với chiều tổng hợp hữu hạn và lưu run chi tiết trong lịch sử/log/trace.
10. Các task có thể song song và thời lượng tương quan; phân vị của tổng/đường kết thúc không bằng tổng các phân vị một cách tổng quát.
11. Trạng thái run có thể chịu ngữ nghĩa task lá và trigger rule. Chỉ manifest đúng kỳ cùng quality/commit mới cho bằng chứng sản phẩm đáp ứng hợp đồng.
12. Không. Cần xác minh output và commit trước; có thể dữ liệu đã công bố nhưng mất phản hồi. Hành động đúng có thể chỉ là xác nhận trạng thái hoặc làm mới consumer.

Theo dõi workflow đạt giá trị khi lịch sử thực thi nối được tới kỳ dữ liệu và phiên bản người dùng sử dụng. Đường phụ thuộc giúp tìm điểm đang chặn, còn cảnh báo cần diễn đạt đúng ảnh hưởng và dẫn tới bằng chứng để chọn hành động phục hồi.
