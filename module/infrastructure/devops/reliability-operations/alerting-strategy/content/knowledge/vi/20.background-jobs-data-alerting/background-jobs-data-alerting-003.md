# Cảnh báo độ trễ sao chép theo yêu cầu về dữ liệu

Trong module **DEVOPS_ALERTING_STRATEGY**, cảnh báo độ trễ sao chép giúp đội vận hành phát hiện dữ liệu đến hệ thống đích chậm hơn cam kết mà ứng dụng hoặc người dùng cần. Một pipeline vẫn có thể chạy, worker vẫn hoạt động và hàng đợi vẫn tiêu thụ bản ghi, nhưng dữ liệu ở đích đã cũ đến mức không còn phù hợp cho truy vấn, báo cáo hoặc quyết định nghiệp vụ. Bài học này trình bày cách chuyển yêu cầu về độ mới của dữ liệu thành SLI, ngưỡng cảnh báo, quy tắc grouping/inhibition, định tuyến và runbook có thể hành động.

## 1. Bắt đầu từ yêu cầu sử dụng dữ liệu

Không có một ngưỡng replication lag đúng cho mọi pipeline. Một luồng cập nhật số dư hoặc trạng thái thanh toán có thể cần dữ liệu gần thời gian thực; kho dữ liệu phục vụ báo cáo ngày có thể chấp nhận trễ hàng giờ. Trước khi viết alert rule, hãy xác định ai dùng dữ liệu, dùng để làm gì và thời điểm dữ liệu phải sẵn sàng.

Với mỗi dataset và consumer, ghi lại các yêu cầu sau:

- **Dataset và phạm vi:** bảng, topic, stream, collection hoặc nhóm partition được sao chép; xác định nguồn và đích.
- **Consumer:** ứng dụng, dịch vụ, dashboard, feature hoặc nhóm phân tích đang đọc dữ liệu ở đích.
- **Freshness objective:** độ trễ tối đa mà consumer chấp nhận, ví dụ 30 giây, 5 phút hoặc trước giờ chạy báo cáo.
- **Mức độ quan trọng:** hậu quả nếu dữ liệu cũ, số người dùng hay giao dịch bị ảnh hưởng và quy trình nghiệp vụ phụ thuộc.
- **Lịch hoạt động:** liên tục, theo giờ, theo ngày hay chỉ trong một khoảng thời gian; cần xác định thời điểm không có dữ liệu mới là bình thường.
- **Khả năng phục hồi:** thời gian cho phép để bắt kịp sau khi gián đoạn, giới hạn tải có thể tăng và yêu cầu giữ nguyên thứ tự hoặc tính nhất quán.
- **Chủ sở hữu:** đội chịu trách nhiệm nguồn, pipeline, nền tảng dữ liệu và consumer; xác định đội trực nhận page.

Ghi yêu cầu thành một hợp đồng dữ liệu dễ kiểm tra. Ví dụ: “Bản ghi đơn hàng đã commit ở nguồn phải có thể đọc tại serving store trong vòng 60 giây đối với ít nhất 99,9% cửa sổ đánh giá trong tháng; consumer checkout là luồng quan trọng và được page khi vi phạm kéo dài.” Hợp đồng cần nêu rõ cách đo, lịch áp dụng và ngoại lệ bảo trì.

## 2. Phân biệt replication lag, backlog và data freshness

Ba khái niệm liên quan nhưng không thể thay thế cho nhau:

- **Replication lag theo thời gian:** khoảng thời gian từ lúc thay đổi được commit ở nguồn đến lúc thay đổi đó được áp dụng và có thể đọc ở đích.
- **Backlog theo offset hoặc số lượng:** lượng bản ghi chưa được consumer xử lý, thường đo bằng chênh lệch source offset và applied/committed offset theo partition.
- **Data freshness:** độ mới của dữ liệu mà consumer thực sự nhìn thấy, xét theo thời điểm nghiệp vụ hoặc commit ở nguồn.

Với một bản ghi, có thể định nghĩa độ trễ đầu-cuối như sau:

\[
L_{replication} = t_{visible\_at\_target} - t_{committed\_at\_source}
\]

Trong đó hai mốc thời gian phải cùng hệ quy chiếu và được đo bằng timestamp đáng tin cậy. Nếu dùng thời điểm sự kiện do thiết bị hoặc client gửi lên, đồng hồ của client có thể lệch hoặc sự kiện có thể đến muộn; khi đó phép đo phản ánh cả độ trễ phát sinh sự kiện, không chỉ độ trễ sao chép. Ưu tiên commit timestamp ở nguồn và thời điểm bản ghi thực sự đọc được ở đích.

Offset lag cho biết còn bao nhiêu bản ghi phải xử lý, nhưng không tự cho biết cần bao nhiêu giây để bắt kịp. Một backlog 10.000 bản ghi có thể được xử lý trong vài giây nếu throughput cao, hoặc mất hàng giờ nếu consumer chậm. Nếu tốc độ xử lý và tốc độ dữ liệu mới tương đối ổn định, thời gian bắt kịp ước tính là:

\[
T_{catchup} = \frac{N_{backlog}}{R_{process} - R_{incoming}}
\]

Công thức chỉ có ý nghĩa khi tốc độ xử lý lớn hơn tốc độ dữ liệu đến. Nếu `R_process` nhỏ hơn hoặc bằng `R_incoming`, consumer không thể thu hẹp backlog trong điều kiện hiện tại. Dùng ước lượng này để hỗ trợ chẩn đoán, không thay thế phép đo tuổi của bản ghi cũ nhất đang chờ.

Đối với nguồn ít phát sinh dữ liệu, “không có bản ghi mới” không nhất thiết là lag. Cần heartbeat hoặc marker kiểm tra đi qua cùng đường sao chép để phân biệt nguồn đang yên lặng với pipeline bị kẹt. Nếu chỉ đo `now - timestamp của bản ghi cuối`, một dataset không có thay đổi hợp lệ sẽ phát cảnh báo giả.

## 3. Chọn tín hiệu và điểm đo

Không nên dựa vào một metric duy nhất. Hãy quan sát cả tiến độ ở nguồn, consumer, đích và kết quả mà consumer đọc được.

| Tín hiệu | Ý nghĩa | Câu hỏi vận hành được trả lời |
|---|---|---|
| End-to-end replication delay | Thời gian từ commit nguồn đến khi đọc được ở đích | Dữ liệu có đến đúng hạn không? |
| Oldest pending event age | Tuổi của bản ghi cũ nhất chưa được áp dụng | Pipeline đã bị kẹt bao lâu? |
| Offset lag theo partition | Chênh lệch offset chưa xử lý | Backlog tập trung ở partition nào? |
| Consumer throughput | Số bản ghi xử lý mỗi giây | Consumer có đang xử lý đủ nhanh không? |
| Incoming throughput | Tốc độ dữ liệu mới phát sinh | Backlog tăng do tải nguồn hay do consumer chậm? |
| Last applied checkpoint | Thời điểm checkpoint gần nhất đã áp dụng | Tiến độ có ngừng cập nhật không? |
| Source/target heartbeat | Marker gần nhất đi qua pipeline | Nguồn yên lặng hay đường sao chép bị đứt? |
| Retry và dead-letter count | Lỗi xử lý, bản ghi bị chuyển sang hàng chờ lỗi | Có bản ghi độc hại hoặc lỗi schema cản trở tiến độ không? |
| Target query freshness | Tuổi dữ liệu mà consumer truy vấn thực tế | Dữ liệu phục vụ người dùng có còn mới không? |

### Chọn điểm đo đúng

Đặt mốc thời gian tại nơi dữ liệu thực sự được commit và tại nơi dữ liệu đã có thể đọc. Với hệ thống CDC, có thể ghi nhận source commit timestamp, consumer applied offset và checkpoint đã commit ở đích. Với database replica, theo dõi tiến độ WAL/LSN đã replay cùng thời gian commit tương ứng. Với batch replication, đo thời điểm partition hoặc batch hoàn tất và sẵn sàng cho consumer.

Đối với stream phân vùng, một partition chậm có thể bị số trung bình che khuất. Theo dõi lag từng partition khi đội vận hành có thể xử lý độc lập, đồng thời tạo chỉ số tổng hợp theo pipeline, dataset và consumer để đánh giá cam kết dữ liệu. Đừng chỉ dùng trung bình nếu một partition bị kẹt có thể làm mất một phần dữ liệu quan trọng.

Kiểm tra đồng bộ đồng hồ giữa các thành phần. Timestamp âm, nhảy đột ngột hoặc tăng giảm bất thường có thể là lỗi clock skew, reset offset hay thay đổi checkpoint. Gắn đơn vị rõ ràng cho metric: giây, bản ghi, byte hoặc offset; không cộng hay so sánh các đại lượng khác đơn vị.

## 4. Thiết kế SLI và SLO về độ mới dữ liệu

Một SLI cần xác định chính xác đối tượng được đo, cửa sổ đánh giá và điều kiện được tính là tốt. Có hai cách phổ biến:

1. **Theo bản ghi:** tỷ lệ bản ghi hợp lệ được đọc ở đích trong thời hạn freshness objective.
2. **Theo cửa sổ thời gian:** tỷ lệ cửa sổ mà độ trễ của dataset hoặc heartbeat không vượt ngưỡng cho phép.

Ví dụ SLI theo bản ghi:

\[
SLI_{fresh} =
\frac{\text{số bản ghi đến đích trong thời hạn}}{\text{tổng bản ghi hợp lệ cần sao chép}}
\]

Có thể viết gọn tên là `SLI_fresh`; tử số và mẫu số phải dùng cùng phạm vi dataset, consumer và khoảng đánh giá. Loại trừ bản ghi bị từ chối theo hợp đồng chỉ khi quy tắc loại trừ được công bố và theo dõi riêng. Không âm thầm bỏ bản ghi lỗi khỏi mẫu số để làm đẹp SLI.

Ví dụ: consumer phục vụ màn hình đơn hàng yêu cầu 99,9% bản ghi được đọc ở đích trong 60 giây trong cửa sổ 30 ngày. Consumer báo cáo theo ngày có thể có objective riêng là dữ liệu hoàn tất trước 06:00. Hai consumer có thể dùng cùng nguồn nhưng khác hợp đồng freshness.

Với dữ liệu ít thay đổi, SLI theo bản ghi có thể không phát hiện pipeline ngừng hoạt động. Bổ sung heartbeat freshness hoặc cửa sổ kiểm tra định kỳ. Với dữ liệu theo lịch, chỉ đánh giá trong khoảng thời gian pipeline được kỳ vọng chạy; nếu job hằng ngày chưa đến giờ chạy thì không được coi là trễ.

Không đặt SLO chỉ vì metric có thể đo được. SLO nên gắn với nhu cầu consumer, mức độ ảnh hưởng và khả năng đội vận hành kiểm soát. Nếu một dataset có nhiều consumer với yêu cầu khác nhau, đặt SLO theo consumer hoặc data product thay vì áp một ngưỡng chung cho mọi bên.

## 5. Đặt ngưỡng cảnh báo theo yêu cầu

Ngưỡng page cần đủ sớm để đội trực có thời gian khôi phục trước khi consumer vi phạm cam kết. Cân nhắc ít nhất các yếu tố sau:

- **Freshness objective:** dữ liệu được phép cũ tối đa bao lâu.
- **Thời gian phát hiện và khôi phục:** pipeline thường cần bao lâu để điều tra, tăng năng lực hoặc replay.
- **Backlog và xu hướng:** backlog đang tăng, ổn định hay giảm; tốc độ xử lý có vượt tốc độ dữ liệu mới không.
- **Phạm vi ảnh hưởng:** một partition, một consumer hay toàn bộ dataset; có luồng nghiệp vụ trọng yếu bị ảnh hưởng không.
- **Lịch chạy và lưu lượng:** dữ liệu có theo mùa vụ, giờ cao điểm hoặc lịch batch không.
- **Độ tin cậy của phép đo:** heartbeat, timestamp và checkpoint có được cập nhật đầy đủ không.

Có thể chia cảnh báo thành các mức:

| Mức | Điều kiện minh họa | Hành động |
|---|---|---|
| Warning | Lag vượt 50% freshness objective trong vài cửa sổ liên tiếp hoặc backlog tăng nhanh | Gửi thông báo tới đội sở hữu, kiểm tra dashboard và xu hướng |
| Page | Lag chạm freshness objective, hoặc dự báo vi phạm trước thời gian khôi phục cần thiết | Đánh thức đội trực, mở runbook và đánh giá tác động consumer |
| Critical | Lag vượt xa objective trên dataset trọng yếu, hoặc nhiều consumer không thể sử dụng dữ liệu | Xử lý sự cố ưu tiên cao, phối hợp đội nguồn, pipeline và consumer |

Các tỷ lệ và thời gian trong bảng chỉ là ví dụ để minh họa cách phân tầng. Hãy thay bằng giá trị lấy từ hợp đồng dữ liệu và lịch vận hành thực tế. Với batch job, ngưỡng nên tính từ thời điểm hoàn thành dự kiến cộng thời gian ân hạn; không dùng một ngưỡng 60 giây cho mọi loại pipeline.

Khi có đủ dữ liệu, dùng cảnh báo burn rate của SLO freshness trên cửa sổ ngắn và dài. Cửa sổ ngắn phát hiện một đợt trễ đột ngột; cửa sổ dài xác nhận mức vi phạm có đủ lớn để ảnh hưởng ngân sách độ tin cậy. Với hệ thống ít lưu lượng, ưu tiên oldest pending age và heartbeat thay vì tỷ lệ lỗi trên một mẫu số quá nhỏ.

### Ví dụ truy vấn Prometheus

Ví dụ sau giả định pipeline xuất metric tuổi của bản ghi cũ nhất đang chờ theo dataset và consumer. Tên metric, nhãn và cách xử lý giá trị khi không có backlog cần điều chỉnh theo instrumentation thực tế:

```promql
max by (pipeline, dataset, consumer) (
  replication_oldest_pending_event_age_seconds
) > 60
```

Nếu metric pending age chỉ có ý nghĩa khi còn bản ghi chờ, có thể kết hợp với số lượng pending:

```promql
(
  max by (pipeline, dataset, consumer) (
    replication_oldest_pending_event_age_seconds
  ) > 60
)
and on (pipeline, dataset, consumer)
sum by (pipeline, dataset, consumer) (
  replication_pending_records
) > 0
```

Để phát hiện pipeline ngừng tiến độ ngay cả khi nguồn ít dữ liệu, theo dõi heartbeat riêng:

```promql
max by (pipeline, dataset, consumer) (
  time() - replication_last_end_to_end_heartbeat_timestamp_seconds
) > 180
```

Heartbeat phải được tạo ở nguồn và chỉ được ghi nhận hoàn tất sau khi marker đi qua cùng pipeline và có thể đọc tại đích. Nếu heartbeat chỉ đo worker còn sống, nó không chứng minh dữ liệu đã được sao chép. Cần thêm cảnh báo cho metric mất hẳn hoặc telemetry ngừng cập nhật; một chuỗi thời gian biến mất không đồng nghĩa lag bằng 0.

Không cảnh báo offset lag theo một con số chung cho mọi topic. Nếu dùng `source_offset - applied_offset`, hãy giữ đúng partition, kiểm tra reset/rebalance và hiệu chỉnh ngưỡng theo tốc độ dữ liệu. Offset lag là backlog, còn age/freshness mới cho biết thời gian người dùng phải chờ.

## 6. Phân đoạn tín hiệu và kiểm soát cardinality

Chọn các chiều phân đoạn cho phép khoanh vùng và hành động:

- `pipeline`: tên pipeline hoặc job sao chép.
- `dataset`: bảng, topic hoặc data product có tập giá trị được quản lý.
- `consumer`: nhóm consumer hoặc hợp đồng sử dụng dữ liệu.
- `source` và `target`: hệ thống nguồn và đích khi nhiều cặp kết nối dùng chung pipeline.
- `region`: vùng triển khai hoặc vùng dữ liệu nếu có ý nghĩa vận hành.
- `partition`: chỉ thêm khi số partition hữu hạn và đội trực có thể xử lý theo partition.

Không gắn nhãn metrics bằng event ID, record key, request ID, email, user ID hoặc giá trị tùy ý từ payload. Các nhãn có cardinality cao làm tăng chi phí lưu trữ, truy vấn và có thể khiến hệ thống giám sát mất ổn định. Dùng log hoặc trace để điều tra bản ghi cụ thể; metrics chỉ giữ chiều tổng hợp cần thiết.

Với dashboard, hiển thị cả tổng thể và lát cắt: lag lớn nhất, p95/p99, backlog, throughput, heartbeat gần nhất và trạng thái consumer. Một pipeline tổng thể có vẻ khỏe vẫn có thể có một partition hoặc một consumer quan trọng bị trễ.

## 7. Grouping, inhibition và định tuyến cảnh báo

Khi cảnh báo kích hoạt, nội dung cần cho người trực biết dữ liệu nào bị trễ, consumer nào chịu ảnh hưởng và thời hạn freshness nào đang bị vi phạm. Nên đính kèm `pipeline`, `dataset`, `consumer`, `source`, `target`, `region`, `severity`, giá trị lag hiện tại, objective, dashboard và liên kết runbook.

### Grouping

Grouping gom các cảnh báo liên quan thành một thông báo. Có thể nhóm theo `alertname`, `pipeline`, `dataset` và `consumer`. Nếu chỉ nhóm theo pipeline, hai consumer có cam kết freshness khác nhau có thể bị gộp và che mất bên đang vi phạm. Nếu nhóm theo từng record hoặc nhãn biến thiên cao, người trực sẽ nhận quá nhiều thông báo. Chọn các chiều phản ánh đơn vị có thể được xử lý như một sự cố.

### Inhibition

Inhibition có thể ức chế cảnh báo con khi một cảnh báo cha đã mô tả nguyên nhân chung. Ví dụ, nếu hệ thống nguồn mất kết nối hoàn toàn ở một region và cảnh báo source-unavailable đã kích hoạt, các cảnh báo lag của những dataset phụ thuộc cùng nguồn và cùng region có thể được ức chế tạm thời.

Phạm vi inhibition phải khớp chính xác các nhãn như `source`, `region` và `environment`. Không để cảnh báo “pipeline đang chạy” hoặc “cluster khỏe” ức chế cảnh báo freshness của một dataset cụ thể; worker hoạt động không đảm bảo dữ liệu đã đến đích. Cũng không ức chế cảnh báo của consumer khác nguồn hoặc khác vùng chỉ vì chúng cùng nằm trong một pipeline lớn.

### Định tuyến

Định tuyến theo quyền sở hữu và hành động cần thực hiện. Lỗi connector hoặc replication engine có thể gửi đội nền tảng dữ liệu; nguồn không ghi được có thể gửi đội sở hữu database; schema incompatibility có thể cần đội producer; dữ liệu đích không thể đọc có thể cần đội serving hoặc consumer. Với sự cố ảnh hưởng nhiều bên, runbook cần nêu người điều phối và cách phối hợp giữa các đội.

Page khi người trực cần can thiệp trong thời gian ngắn để bảo vệ hợp đồng dữ liệu. Warning có thể gửi tới kênh theo dõi hoặc tạo ticket. Cảnh báo cần nêu rõ liệu consumer đang đọc dữ liệu cũ, dữ liệu thiếu hay dữ liệu không nhất quán để tránh hành động sai.

## 8. Runbook điều tra và khôi phục

Khi nhận page về replication lag, thực hiện theo thứ tự:

1. **Xác nhận hợp đồng bị ảnh hưởng:** đọc dataset, consumer, freshness objective, lịch hoạt động và mức độ quan trọng trong nội dung alert.
2. **Kiểm tra phép đo:** xác nhận timestamp, heartbeat, checkpoint và metric đang cập nhật; loại trừ clock skew hoặc telemetry bị mất.
3. **Xác định phạm vi:** xem lag ở toàn pipeline, một topic, partition, region hay chỉ một consumer; so sánh với consumer khác dùng cùng nguồn.
4. **Đối chiếu tốc độ:** so sánh incoming throughput, processing throughput, pending records và oldest pending age; xác định backlog đang tăng hay giảm.
5. **Kiểm tra trạng thái pipeline:** xem worker, connector, consumer group, rebalance, retry, dead-letter queue, checkpoint và lỗi schema.
6. **Kiểm tra nguồn và đích:** xác minh source load, giới hạn kết nối, WAL/binlog retention, network, quota, dung lượng đích, lock và độ trễ truy vấn.
7. **Tìm thay đổi gần nhất:** deployment, thay đổi schema, quyền truy cập, cấu hình batch size, parallelism, partition assignment hoặc lịch chạy.
8. **Chọn biện pháp giảm tác động:** khôi phục kết nối, sửa cấu hình, tăng consumer capacity có kiểm soát, xử lý bản ghi lỗi, hoặc chuyển consumer sang chế độ an toàn theo runbook.
9. **Catch up và xác minh:** theo dõi backlog giảm, checkpoint tiến lên, heartbeat tới đích và dữ liệu được consumer đọc đúng hạn.
10. **Đóng sự cố:** xác nhận freshness đã phục hồi trong đủ khoảng quan sát, ghi lại phạm vi ảnh hưởng, thời gian vi phạm và nguyên nhân.

Không xóa offset, bỏ qua partition hoặc tăng parallelism một cách mù quáng. Trước khi replay/backfill, kiểm tra tính idempotent, thứ tự sự kiện, khả năng ghi trùng và tải phát sinh lên nguồn/đích. Nếu WAL hoặc log nguồn có retention hữu hạn, đánh giá nguy cơ mất khả năng bắt kịp trước khi thời gian lưu giữ hết.

## 9. Kiểm thử đường truyền cảnh báo

Kiểm thử trong staging hoặc môi trường có kiểm soát để xác minh cả phát hiện lẫn hành động:

- **Tạo lag có kiểm soát:** làm chậm consumer hoặc tăng tốc độ dữ liệu thử nghiệm để vượt warning rồi page; xác nhận metric age và backlog phản ánh đúng.
- **Dừng consumer:** xác nhận heartbeat đầu-cuối ngừng tiến lên và cảnh báo telemetry/pipeline kích hoạt sau thời gian dự kiến.
- **Một partition bị kẹt:** bảo đảm chỉ lát cắt cần thiết được cảnh báo và dashboard chỉ ra partition bị ảnh hưởng.
- **Nguồn không có dữ liệu mới:** giữ pipeline hoạt động nhưng không phát sinh bản ghi; heartbeat phải giúp phân biệt trạng thái yên lặng hợp lệ với pipeline chết.
- **Bản ghi lỗi hoặc schema không tương thích:** xác nhận retry/dead-letter được quan sát và cảnh báo đi tới đội có thể xử lý.
- **Khôi phục và catch up:** xác nhận backlog giảm, freshness phục hồi, alert resolve và không tạo dữ liệu trùng.
- **Định tuyến và ức chế:** xác nhận page tới đúng lịch trực, grouping gom đúng phạm vi và inhibition chỉ chặn cảnh báo con có cùng nguyên nhân.

Đo thời gian từ lúc tạo độ trễ đến lúc alert firing và notification được gửi. Kiểm tra cảnh báo resolve khi dữ liệu thực sự mới trở lại, không chỉ khi metric biến mất. Ghi lại kết quả, ngưỡng đã thử và liên kết dashboard để lần kiểm thử sau có thể lặp lại.

## 10. Lỗi thiết kế thường gặp

- **Đồng nhất offset lag với thời gian trễ:** backlog lớn không luôn đồng nghĩa dữ liệu cũ; backlog nhỏ vẫn có thể chứa một bản ghi quan trọng bị kẹt.
- **Dùng timestamp sự kiện không đáng tin:** clock skew hoặc sự kiện đến muộn làm sai phép đo replication.
- **Không có heartbeat:** pipeline của dataset ít hoạt động bị coi là trễ hoặc pipeline chết bị nhầm là nguồn yên lặng.
- **Chỉ đo trung bình:** partition chậm hoặc consumer quan trọng bị che khuất.
- **Dùng cùng ngưỡng cho batch và streaming:** cảnh báo liên tục trong thời gian pipeline chưa đến lịch chạy.
- **Không theo dõi telemetry bị mất:** metric biến mất khiến alert không đánh giá được nhưng dashboard vẫn có thể trông bình thường.
- **Grouping quá rộng:** nhiều consumer có freshness objective khác nhau bị gộp thành một cảnh báo khó hành động.
- **Inhibition sai phạm vi:** cảnh báo hạ tầng chung che mất vi phạm dữ liệu riêng lẻ.
- **Replay thiếu kiểm soát:** catch-up tạo bản ghi trùng, sai thứ tự hoặc làm quá tải hệ thống nguồn.

## 11. Checklist trước khi đưa cảnh báo vào vận hành

- [ ] Dataset, source, target và consumer được xác định rõ.
- [ ] Freshness objective phản ánh yêu cầu nghiệp vụ và lịch hoạt động.
- [ ] Điểm bắt đầu/kết thúc phép đo phản ánh thời điểm commit nguồn và khả năng đọc ở đích.
- [ ] Offset lag, oldest pending age, heartbeat và throughput được phân biệt rõ.
- [ ] Có cách xử lý nguồn ít dữ liệu và metric/telemetry bị mất.
- [ ] Ngưỡng warning/page có đủ thời gian cho đội trực phản ứng và khôi phục.
- [ ] Cảnh báo có nhãn phạm vi, giá trị hiện tại, objective, dashboard và runbook.
- [ ] Grouping giữ riêng các consumer hoặc dataset cần hành động độc lập.
- [ ] Inhibition chỉ áp dụng khi cảnh báo cha bao phủ đúng nguồn, vùng và môi trường.
- [ ] Notification route trỏ tới đúng đội sở hữu và lịch trực.
- [ ] Runbook đề cập retention, replay, idempotency, backfill và xác minh freshness.
- [ ] Đã thử lag, consumer dừng, partition kẹt, nguồn yên lặng, phục hồi và alert resolve.

## Kết luận

Cảnh báo replication lag có giá trị khi nó đo được độ mới mà consumer thực sự cần, chỉ ra phạm vi dữ liệu bị ảnh hưởng và giúp đội trực khôi phục trước khi vi phạm hợp đồng. Hãy bắt đầu từ freshness objective, đo từ commit nguồn đến khả năng đọc ở đích, kết hợp tuổi bản ghi chờ với offset, throughput và heartbeat, rồi đặt ngưỡng theo lịch và mức độ quan trọng. Grouping, inhibition, định tuyến và runbook phải giữ rõ dataset cùng consumer đang gặp vấn đề để cảnh báo dẫn tới hành động đúng.
