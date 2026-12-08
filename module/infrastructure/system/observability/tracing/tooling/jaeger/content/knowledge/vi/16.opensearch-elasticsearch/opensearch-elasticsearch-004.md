# Shard, replica và chi phí của nhiều chỉ mục nhỏ

OpenSearch và Elasticsearch phân phối dữ liệu qua index, primary shard và replica shard. Cơ chế này giúp Jaeger lưu lượng trace lớn trên nhiều node, mở rộng khả năng ghi và tìm kiếm, đồng thời duy trì khả năng phục vụ khi một node gặp sự cố. Tuy nhiên, mỗi index và mỗi shard đều tạo ra chi phí quản lý, bộ nhớ, file descriptor, segment và hoạt động nền. Khi Jaeger tạo quá nhiều index nhỏ hoặc chia một lượng dữ liệu ít thành nhiều shard, cluster có thể tốn tài nguyên cho metadata và quản lý shard nhiều hơn giá trị mà dữ liệu mang lại.

Với Jaeger v2, trace được nhận qua OTLP, đi qua Collector pipeline rồi được storage exporter ghi vào backend. Jaeger Query đọc dữ liệu từ backend để tìm kiếm và tải trace. Vì vậy, thiết kế shard, replica và số lượng index ảnh hưởng trực tiếp tới độ trễ ghi, truy vấn, retention và khả năng phục hồi. Bài viết tập trung vào cách hiểu primary/replica shard, nhận diện chi phí của nhiều index nhỏ và chọn cách tổ chức dữ liệu phù hợp với lưu lượng trace.

## 1. Index, primary shard và replica shard

Index là đơn vị logic chứa các document. Trong Jaeger, storage plugin ghi các document đại diện cho trace, span và dữ liệu phục vụ truy vấn theo schema của plugin. Một index được chia thành một hoặc nhiều primary shard. Mỗi primary shard chứa một phần document của index và có thể được phân phối tới một node trong cluster.

Replica shard là bản sao của một primary shard. Replica giúp duy trì khả năng đọc và phục hồi khi node chứa primary gặp sự cố. Một replica không phải một phần dữ liệu độc lập; nó chứa bản sao của dữ liệu primary tương ứng.

```mermaid
flowchart TB
    I["Index Jaeger"] --> P0["Primary shard 0"]
    I --> P1["Primary shard 1"]
    I --> P2["Primary shard 2"]
    P0 --> R0["Replica shard 0"]
    P1 --> R1["Replica shard 1"]
    P2 --> R2["Replica shard 2"]
    P0 --> N1["Node A"]
    P1 --> N2["Node B"]
    P2 --> N3["Node C"]
    R0 --> N2
    R1 --> N3
    R2 --> N1
```

Trong ví dụ, mỗi primary có một replica được đặt trên node khác. Backend cố gắng tránh đặt primary và replica của cùng shard trên cùng một node để một lỗi node không làm mất cả hai bản. Quy tắc phân bổ thực tế còn phụ thuộc allocation awareness, số node, zone và trạng thái cluster.

Số primary shard được xác định khi tạo index trong nhiều trường hợp và không thể tùy ý thay đổi như một setting thông thường sau khi index đã có dữ liệu. Việc thay đổi có thể cần split, shrink hoặc reindex sang index mới tùy backend và phiên bản. Số replica thường có thể thay đổi trong quá trình vận hành, nhưng tăng replica làm tăng dung lượng và chi phí ghi.

## 2. Shard phân phối dữ liệu và tải như thế nào?

Khi Jaeger exporter ghi document, backend xác định primary shard đích bằng routing và cơ chế phân phối của index. Primary xử lý thao tác ghi rồi đồng bộ tới replica theo cấu hình và trạng thái cluster. Khi Query tìm trace, backend có thể gửi truy vấn tới các shard phù hợp và tổng hợp kết quả.

Nhiều primary shard có thể phân phối tải ghi và truy vấn trên nhiều node. Tuy nhiên, tăng shard không tự động làm hệ thống nhanh hơn. Nếu một index chỉ có vài trăm MB nhưng chia thành nhiều shard, mỗi shard đều tạo segment, metadata và công việc nền riêng. Truy vấn cũng có thể phải fan-out tới nhiều shard hơn rồi hợp nhất kết quả.

Shard cần được phân phối hợp lý giữa node. Nếu tất cả primary shard của các index mới đều rơi vào một node, node đó có thể trở thành điểm nóng dù cluster còn tài nguyên ở nơi khác. Ngược lại, shard quá nhỏ và quá nhiều làm cluster state và quá trình allocation phức tạp hơn.

Một cluster khỏe cần cân bằng ba mục tiêu:

- **Throughput ghi:** đủ shard và node để xử lý lượng span mới.
- **Hiệu năng tìm kiếm:** giới hạn số shard phải tham gia một truy vấn và tránh shard quá lớn.
- **Khả năng phục hồi:** có replica ở failure domain khác và đủ tài nguyên để phục hồi shard khi node mất.

## 3. Replica tăng độ sẵn sàng nhưng cũng tăng chi phí

Số replica quyết định có bao nhiêu bản sao bổ sung của mỗi primary shard. Ví dụ, một index có 3 primary và 1 replica sẽ có tổng cộng 6 shard copy. Nếu đặt 2 replica, tổng số shard copy tăng thành 9.

| Primary shards | Replicas | Tổng shard copy |
|---:|---:|---:|
| 1 | 0 | 1 |
| 3 | 0 | 3 |
| 3 | 1 | 6 |
| 3 | 2 | 9 |
| 5 | 1 | 10 |

Replica có các lợi ích và chi phí:

- Có thể phục vụ một phần truy vấn đọc, tùy cách backend chọn shard copy.
- Giúp duy trì khả năng phục vụ khi primary node gặp sự cố và replica được promote.
- Tăng dung lượng disk gần tương ứng với số bản sao bổ sung của dữ liệu primary.
- Tăng lưu lượng mạng và công việc ghi vì thay đổi phải được sao chép.
- Tăng thời gian recovery và lượng shard phải phân bổ khi node quay lại hoặc cluster mở rộng.

Nếu cluster chỉ có một node, replica thường không thể được phân bổ cùng primary trên node đó và có thể ở trạng thái unassigned. Điều này không nhất thiết làm primary mất khả năng ghi/đọc, nhưng cluster không có mức dự phòng như mong muốn. Không giảm replica chỉ để làm trạng thái cluster xanh nếu yêu cầu availability cần nhiều node hoặc nhiều zone.

Replica cũng không phải backup. Nếu xóa nhầm index, ghi dữ liệu sai hoặc áp dụng thao tác phá hủy, thay đổi có thể lan sang replica. Cần snapshot repository độc lập và kiểm thử restore.

## 4. Vì sao nhiều index nhỏ gây tốn tài nguyên?

Mỗi index có metadata, mapping, settings, alias và trạng thái quản lý riêng. Mỗi shard lại có các cấu trúc nội bộ, segment, cache, file descriptor và công việc nền. Khi một workload tạo hàng trăm hoặc hàng nghìn index nhỏ, tổng chi phí quản lý có thể tăng nhanh dù tổng dung lượng document không lớn.

Các chi phí thường gặp:

- **Cluster state:** backend phải quản lý metadata của từng index và shard, truyền trạng thái này tới node.
- **Heap và metadata:** mỗi shard có cấu trúc quản lý, cache và thông tin truy vấn riêng.
- **File descriptor:** shard mở các file segment và file liên quan; quá nhiều shard làm tăng số file cần quản lý.
- **Segment và merge:** dữ liệu ghi tạo segment; backend cần merge segment, tiêu thụ CPU và disk I/O.
- **Shard allocation:** node phải theo dõi, phân bổ, phục hồi và cân bằng nhiều shard nhỏ.
- **Search fan-out:** một truy vấn có thể phải kiểm tra nhiều shard và hợp nhất nhiều kết quả.
- **Index lifecycle:** policy, template, alias và thao tác rollover phải quản lý nhiều index hơn.

Ví dụ, cùng một lượng dữ liệu 30 GB có thể được lưu trong một vài shard hợp lý hoặc hàng trăm shard nhỏ. Trường hợp thứ hai thường có overhead quản lý cao hơn, tốn heap và làm truy vấn fan-out nhiều hơn, dù dung lượng document gần như không đổi.

Không nên đánh giá cluster chỉ bằng tổng dung lượng disk. Hãy theo dõi số index, số shard, kích thước trung bình mỗi shard, số shard trên mỗi node, heap, cluster state update, segment count và thời gian query. Một cluster còn trống disk nhưng có quá nhiều shard vẫn có thể gặp áp lực bộ nhớ và hiệu năng.

## 5. Nhận diện shard quá nhỏ hoặc quá lớn

Shard quá nhỏ thường có dung lượng thấp nhưng số lượng lớn. Shard quá lớn làm recovery, relocation, merge và truy vấn tốn thời gian hơn. Mục tiêu là chọn kích thước shard phù hợp với workload và giới hạn vận hành của backend, không tối ưu theo một con số cứng.

Dấu hiệu shard quá nhỏ:

- Nhiều shard có dung lượng chỉ vài MB hoặc vài trăm MB.
- Số shard trên mỗi node tăng nhanh hơn tốc độ tăng dữ liệu.
- Heap và cluster state tăng dù lượng trace không lớn.
- Truy vấn phải fan-out qua nhiều shard nhỏ.
- Nhiều index chỉ chứa một lượng document rất ít.

Dấu hiệu shard quá lớn:

- Một số shard chiếm phần lớn disk của node.
- Recovery hoặc relocation kéo dài khi node mất hoặc thêm node mới.
- Merge và search latency tăng trên shard lớn.
- Một shard nóng nhận phần lớn traffic ghi.
- Khó thay đổi số shard hoặc phân phối dữ liệu sau khi index đã lớn.

Kích thước shard mục tiêu thường được chọn ở mức hàng chục GB trong nhiều workload tìm kiếm, nhưng con số thích hợp phụ thuộc loại document, heap, tốc độ ghi, thời gian retention và khả năng recovery. Không áp dụng một ngưỡng duy nhất cho mọi cluster. Hãy kiểm tra khuyến nghị của phiên bản OpenSearch/Elasticsearch đang chạy và đo bằng dữ liệu trace thực tế.

## 6. Ước lượng số shard từ tốc độ trace

Bắt đầu bằng việc đo dung lượng primary index tăng mỗi ngày, sau khi backend đã index document. Sau đó chọn kích thước shard mục tiêu theo khả năng truy vấn và recovery.

Công thức dự toán đơn giản:

```text
Số primary shard ≈ ceil(dung lượng primary index / kích thước shard mục tiêu)
```

Ví dụ, một nhóm index Jaeger dự kiến tăng 120 GB primary data trong một chu kỳ tạo index. Nếu mục tiêu thử nghiệm là khoảng 30 GB mỗi shard, có thể bắt đầu đánh giá 4 primary shard. Nếu cùng workload chỉ tăng 1,5 GB trong chu kỳ đó, 3 hoặc 4 primary shard sẽ tạo các shard rất nhỏ; có thể cần ít primary hơn hoặc gom dữ liệu theo chu kỳ dài hơn nếu storage plugin và chính sách retention cho phép.

Cần phân biệt dung lượng primary với dung lượng tổng có replica. Nếu có một replica, dung lượng disk vật lý gần gấp đôi primary data, chưa kể overhead, segment merge và snapshot. Không lấy tổng dung lượng disk đã bao gồm replica để tính số primary shard.

Dự toán cũng cần tính burst và biến động. Một ngày có thể có lượng span cao hơn nhiều do sự cố, debug hoặc tăng traffic. Hãy đo nhiều ngày, gồm giờ cao điểm và các giai đoạn phát hành. Kiểm tra số span, kích thước attributes/events và tỷ lệ sampling vì chúng ảnh hưởng trực tiếp đến kích thước document.

## 7. Nhiều index theo thời gian: lợi ích và đánh đổi

Jaeger storage plugin có thể tổ chức dữ liệu theo các index được phân vùng theo thời gian hoặc theo cấu trúc riêng của phiên bản. Chia index theo ngày hoặc chu kỳ ngắn giúp áp dụng retention và xóa dữ liệu cũ thuận tiện. Tuy nhiên, nếu lưu lượng thấp mà mỗi index vẫn có nhiều primary và replica, mỗi ngày có thể sinh ra nhiều shard rất nhỏ.

Ví dụ minh họa với cùng số primary và replica cho từng index:

| Cách chia dữ liệu | Số index trong 30 ngày | Primary/index | Tổng primary shard | Nhận xét |
|---|---:|---:|---:|---|
| Một index mỗi ngày | 30 | 3 | 90 | Dễ xóa theo ngày nhưng có thể tạo shard nhỏ |
| Một index mỗi tuần | Khoảng 5 | 3 | 15 | Ít shard hơn, retention theo tuần |
| Một index mỗi tháng | 1 | 3 | 3 | Ít overhead nhưng khó xóa một phần dữ liệu cũ |

Bảng chỉ minh họa số lượng shard nếu mỗi index dùng cùng cấu hình; cách Jaeger plugin thực tế tạo index có thể khác. Index theo tháng giảm số index nhưng có thể làm việc xóa dữ liệu theo retention chính xác khó hơn, vì phải giữ hoặc xóa cả index. Index theo ngày thuận tiện cho retention nhưng cần tránh tạo quá nhiều shard trên mỗi index.

Không tự đổi tên index hoặc chu kỳ index của Jaeger khi chưa kiểm tra storage plugin. Jaeger Query và exporter cần thống nhất cách tìm và ghi dữ liệu; đổi prefix hoặc pattern không đúng có thể khiến dữ liệu được ghi nhưng UI không truy vấn được. Nếu plugin quản lý index tự động, dùng cấu hình được hỗ trợ để điều chỉnh template, rollover hoặc retention.

## 8. Chọn số primary shard và replica hợp lý

Không có cấu hình shard dùng chung cho mọi môi trường. Hãy chọn theo dữ liệu đo được:

1. Đo dung lượng primary data mỗi ngày hoặc mỗi chu kỳ index.
2. Xác định kích thước shard mục tiêu theo workload và khả năng recovery.
3. Tính số primary shard ban đầu.
4. Đánh giá số node và khả năng phân phối shard.
5. Chọn replica theo yêu cầu availability và failure domain.
6. Chạy tải ghi và truy vấn đại diện.
7. Theo dõi shard size, heap, disk, query latency và recovery.
8. Điều chỉnh template cho các index mới sau khi có bằng chứng.

Ví dụ template minh họa cho index mới có prefix Jaeger:

```json
{
  "index_patterns": ["jaeger-*"],
  "template": {
    "settings": {
      "number_of_shards": 3,
      "number_of_replicas": 1
    }
  },
  "priority": 100
}
```

Đây là ví dụ khái niệm. Pattern thực tế phải khớp tên index do Jaeger storage plugin tạo ra; template của plugin có thể có priority hoặc mapping riêng. Không áp dụng template chung đè lên template Jaeger nếu chưa kiểm tra thứ tự ưu tiên và schema. Số primary shard trong template chỉ ảnh hưởng index được tạo sau khi template có hiệu lực, không tự chia lại các index cũ.

Replica thường có thể điều chỉnh cho index hiện có bằng API settings của backend, nhưng cần tuân thủ chính sách availability. Thay đổi số primary shard thường cần thao tác split, shrink hoặc reindex tùy trường hợp. Lập kế hoạch thay đổi trước, kiểm tra dung lượng trống và chuẩn bị rollback.

## 9. Rollover, retention và tránh index nhỏ

Rollover tạo index mới khi index hiện tại đạt điều kiện về tuổi, kích thước hoặc số document. Cách này có thể giúp shard đạt kích thước phù hợp hơn so với việc tạo index cố định theo thời gian. Tuy nhiên, rollover chỉ dùng được nếu cách Jaeger storage plugin tổ chức index và alias hỗ trợ nó.

Nếu workload thấp, một index mỗi ngày với nhiều shard có thể tạo nhiều shard nhỏ. Có thể cân nhắc giảm primary shard cho index mới, dùng chu kỳ dài hơn hoặc rollover theo kích thước. Nếu workload cao, index theo ngày có thể cần nhiều shard để phân phối ghi. Quyết định phải dựa trên dung lượng thực tế và yêu cầu retention.

Retention policy như OpenSearch ISM hoặc Elasticsearch ILM có thể xóa index sau một thời hạn. Cần kiểm tra index pattern, alias và rollover alias trước khi áp dụng. Nếu policy không khớp index của Jaeger, dữ liệu có thể không được xóa và dung lượng tăng liên tục.

Không gắn policy delete lên mọi index có prefix rộng nếu prefix đó còn chứa index không thuộc Jaeger. Dùng pattern chính xác, kiểm thử trên index mẫu và xác minh trạng thái policy trước khi áp dụng production.

## 10. Phân phối shard trên node và zone

Số shard hợp lý vẫn có thể tạo hotspot nếu allocation không cân bằng. Backend phân phối primary và replica dựa trên disk, shard allocation awareness, node attributes và các ràng buộc cluster. Trong môi trường nhiều availability zone, nên khai báo awareness để replica của cùng shard được đặt ở zone khác nếu số node và cấu hình cho phép.

Một số nguyên tắc:

- Tránh đặt primary và replica của cùng shard trên cùng node.
- Phân bố node storage trên các zone độc lập nếu yêu cầu availability cần điều đó.
- Theo dõi số shard và dung lượng trên từng node, không chỉ tổng cluster.
- Kiểm tra node mới có đủ disk và heap trước khi mở rộng.
- Tránh rollout đồng thời quá nhiều node khi cluster đang recovery.
- Đánh giá shard relocation và recovery time sau khi thay đổi topology.

Nếu một node có nhiều shard nóng hoặc nhận phần lớn indexing traffic, kiểm tra allocation và routing. Đừng chỉ thêm node nếu nguyên nhân là số shard không phù hợp hoặc template tạo quá nhiều shard. Mở rộng node có thể giảm áp lực trong ngắn hạn nhưng không loại bỏ overhead của hàng nghìn shard nhỏ.

## 11. Ảnh hưởng tới ghi và tìm kiếm Jaeger

Đường ghi trace chịu ảnh hưởng của số primary shard, replica, bulk size, refresh và khả năng disk. Nhiều shard nhỏ làm tăng metadata và công việc ghi trên nhiều shard. Quá nhiều replica làm tăng lượng dữ liệu phải sao chép. Nếu bulk queue hoặc indexing thread pool bị đầy, exporter có thể nhận lỗi hoặc phải retry.

Đường tìm kiếm cũng bị ảnh hưởng. Query theo service, operation, thời gian và tags có thể phải truy cập nhiều index/shard. Khi số index tăng theo ngày, lookback rộng có thể fan-out tới nhiều shard. Nhiều shard nhỏ làm tăng overhead mở search context, lập kế hoạch truy vấn và hợp nhất kết quả.

Một số hướng tối ưu:

- Giữ lookback tìm kiếm vừa đủ với câu hỏi điều tra.
- Giảm số shard nhỏ bằng template phù hợp cho index mới.
- Dùng retention để giới hạn số index hoạt động.
- Theo dõi refresh interval và bulk queue.
- Tránh index động không kiểm soát từ attributes tùy ý.
- Chỉ tăng replica khi cần khả năng đọc hoặc availability tương ứng.
- Đo query latency và indexing latency trước/sau thay đổi.

Không thay đổi đồng thời shard count, replica, refresh interval và batch exporter nếu chưa có baseline. Thay đổi từng yếu tố giúp xác định nguyên nhân khi throughput hoặc latency biến động.

## 12. Theo dõi shard và sức khỏe cluster

Các thông tin cần theo dõi thường xuyên:

| Chỉ số | Ý nghĩa | Dấu hiệu cần chú ý |
|---|---|---|
| Tổng số index | Số nhóm dữ liệu đang quản lý | Tăng nhanh dù ingestion ổn định |
| Tổng shard và shard/node | Quy mô metadata và phân phối | Quá nhiều shard nhỏ hoặc lệch node |
| Kích thước shard | Dung lượng mỗi shard | Nhiều shard vài MB hoặc shard quá lớn |
| Unassigned shards | Shard chưa được phân bổ | Replica không có node phù hợp hoặc allocation lỗi |
| Heap pressure | Áp lực bộ nhớ của backend | Heap tăng cùng số shard/index |
| Disk watermark | Mức sử dụng disk | Node gần ngưỡng flood-stage |
| Indexing rejections | Backend từ chối thao tác ghi | Bulk queue hoặc tài nguyên quá tải |
| Search latency | Thời gian truy vấn | Tăng khi lookback hoặc shard fan-out lớn |
| Recovery/relocation time | Thời gian di chuyển shard | Kéo dài khi node mất hoặc rollout |

Có thể dùng API quản trị của OpenSearch/Elasticsearch để xem cluster health, shard allocation, index stats và node stats. Cú pháp API có thể khác theo phiên bản và quyền truy cập; dùng tài khoản quan sát chỉ có quyền đọc khi kiểm tra production.

Không chỉ nhìn trạng thái cluster xanh/vàng/đỏ. Cluster xanh không đảm bảo truy vấn nhanh hoặc số shard hợp lý. Cluster vàng có thể chỉ do replica chưa được phân bổ, nhưng vẫn là dấu hiệu giảm khả năng chịu lỗi. Cần xem lý do allocation và yêu cầu availability của hệ thống.

## 13. Chẩn đoán lỗi do shard và nhiều index nhỏ

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Heap tăng dù dữ liệu ít | Quá nhiều index/shard và metadata | Đếm shard, shard/node, kích thước trung bình |
| Cluster state update chậm | Số lượng index/shard lớn hoặc thay đổi allocation liên tục | Kiểm tra cluster state, shard allocation và log master |
| Search latency cao | Query fan-out qua nhiều shard hoặc shard quá lớn | Kiểm tra lookback, số index và search profile |
| Bulk write bị reject | Indexing pressure, queue đầy hoặc replica/network chậm | Kiểm tra thread pool, bulk queue, node load và replica |
| Replica unassigned | Thiếu node, disk watermark hoặc allocation awareness | Kiểm tra allocation explain và topology |
| Recovery kéo dài | Shard lớn, disk/network chậm hoặc nhiều shard đồng thời | Kiểm tra recovery status, I/O và giới hạn concurrent recovery |
| Nhiều index không có dữ liệu | Index pattern hoặc lịch tạo index không phù hợp | Kiểm tra plugin, template và rollover |
| Disk tăng liên tục | Retention không khớp pattern hoặc index mới tạo quá nhiều | Kiểm tra ISM/ILM và tuổi index |
| Trace ghi được nhưng tìm kiếm không thấy | Query đọc sai prefix/backend hoặc index chưa sẵn sàng | Kiểm tra storage exporter, Query backend và index |

Quy trình điều tra nên bắt đầu bằng việc đếm index và shard, xem kích thước từng shard, rồi kiểm tra node nào đang giữ nhiều shard. Nếu số lượng shard quá lớn, xác định index pattern nào tạo ra chúng và vì sao. Sau đó kiểm tra template, rollover và retention trước khi thay đổi cấu hình.

Nếu có bulk rejection, xác định nguyên nhân ở indexing pressure, disk, queue hay replica. Giảm replica có thể tăng throughput nhưng làm giảm khả năng chịu lỗi; chỉ thực hiện khi chính sách availability cho phép và có phương án khôi phục. Nếu search chậm, kiểm tra số shard tham gia query và lookback trước khi tăng node.

## 14. Thực hành đánh giá một cấu hình index

Giả sử một môi trường Jaeger nhận khoảng 2 triệu span mỗi ngày. Storage plugin tạo một index mỗi ngày với 5 primary shard và 1 replica. Sau 30 ngày, chỉ riêng nhóm index này đã có khoảng 150 primary shard và 150 replica shard, tổng cộng 300 shard copy. Nếu mỗi index chỉ có vài GB dữ liệu, mỗi primary shard sẽ rất nhỏ.

Cách đánh giá:

1. Đo dung lượng primary index mỗi ngày và kích thước shard thực tế.
2. Kiểm tra heap, cluster state và số shard trên từng node.
3. Xác định có cần 5 primary shard cho throughput ghi hiện tại không.
4. Thử giảm số primary shard cho index mới trong staging.
5. Kiểm tra throughput ghi, query latency và khả năng recovery.
6. Giữ số replica theo yêu cầu availability, không giảm chỉ để làm shard count đẹp.
7. Điều chỉnh template hoặc cấu hình plugin được hỗ trợ cho index tạo mới.
8. Dùng retention policy để giới hạn số ngày dữ liệu cần giữ.

Nếu sau thử nghiệm một index/ngày với 1 primary shard vẫn đáp ứng throughput và query, số shard copy trong 30 ngày có thể giảm từ 300 xuống 60 với 1 replica. Đây là ví dụ số học, không phải khuyến nghị cố định. Nếu dữ liệu tăng nhanh hoặc một primary trở thành hotspot, cần nhiều primary hơn hoặc thay đổi cách phân vùng.

Đối với index đã tạo, thay đổi template không làm số primary shard của chúng thay đổi. Muốn thay đổi dữ liệu cũ, cần kế hoạch reindex, shrink hoặc migration theo khả năng backend. Không xóa index cũ chỉ để giảm shard count nếu dữ liệu vẫn thuộc retention.

## 15. Checklist thiết kế shard và index cho Jaeger

- Xác định phiên bản OpenSearch/Elasticsearch và storage plugin Jaeger tương thích.
- Hiểu cách plugin tạo index, alias, template và mapping.
- Đo span/ngày, dung lượng primary data và kích thước document.
- Chọn primary shard theo throughput, kích thước và khả năng recovery.
- Chọn replica theo yêu cầu availability và số node/zone.
- Theo dõi số shard copy và shard/node, không chỉ dung lượng disk.
- Tránh nhiều index nhỏ với nhiều primary shard không cần thiết.
- Dùng template có pattern khớp index Jaeger thực tế.
- Dùng rollover/ISM/ILM nếu plugin và backend hỗ trợ, kiểm tra pattern trước khi áp dụng.
- Không coi replica là backup; cấu hình snapshot riêng.
- Theo dõi heap, cluster state, segment, indexing rejection, query latency và recovery.
- Kiểm thử thay đổi trên staging trước khi áp dụng production.
- Lập kế hoạch riêng cho index cũ vì thay template không đổi primary shard hiện có.

Primary shard quyết định cách index được chia và phân phối; replica tăng khả năng phục vụ và chịu lỗi nhưng nhân thêm dung lượng cùng chi phí ghi. Nhiều index nhỏ và shard nhỏ tạo overhead về heap, metadata, file descriptor, segment, allocation và truy vấn. Với Jaeger v2, cần đo lưu lượng span, hiểu cách storage plugin tạo index và chọn shard/replica theo throughput, retention, khả năng phục hồi và nhu cầu tìm kiếm. Một cấu hình phù hợp giúp backend giữ trace ổn định mà không tiêu tốn tài nguyên chỉ để quản lý quá nhiều index và shard nhỏ.
