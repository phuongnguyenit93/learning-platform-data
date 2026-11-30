# Tạo snapshot, chọn index và theo dõi trạng thái

Snapshot là cơ chế sao lưu được Elasticsearch cung cấp để lưu dữ liệu index và các metadata được chọn vào một snapshot repository. Một snapshot hoàn chỉnh có thể dùng để khôi phục index sau khi xóa nhầm, lỗi dữ liệu hoặc sự cố hạ tầng. Chất lượng bản sao lưu phụ thuộc vào ba việc: chọn đúng dữ liệu cần bảo vệ, tạo snapshot thành công và xác minh rằng snapshot có thể được dùng để khôi phục.

Bài học này thuộc module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Module hướng dẫn lập chỉ mục, tìm kiếm toàn văn và phân tích dữ liệu document, từ mapping, analyzer, Query DSL và relevance scoring đến aggregation, vector search; đồng thời thực hành quản trị shard, tối ưu truy vấn, bảo mật, sao lưu và kết nối Java hoặc Spring Data Elasticsearch. Trong chương **Sao lưu và khôi phục**, bài này tập trung vào cách tạo snapshot, chọn index hoặc data stream, quyết định có lưu cluster state hay không, theo dõi tiến độ và kiểm tra kết quả.

## 1. Snapshot hoạt động như thế nào?

Elasticsearch tạo snapshot ở cấp shard. Mỗi shard được chụp từ một trạng thái dữ liệu nhất quán của shard đó, trong khi cluster vẫn có thể tiếp tục nhận request tìm kiếm và ghi dữ liệu. Snapshot không yêu cầu dừng toàn bộ cluster, nhưng hoạt động sao lưu vẫn sử dụng tài nguyên đọc đĩa, CPU và mạng.

Snapshot repository là nơi Elasticsearch lưu các segment và metadata của snapshot. Repository có thể đặt trên filesystem dùng chung hoặc dịch vụ lưu trữ được Elasticsearch hỗ trợ như object storage. Repository phải được đăng ký đúng cách và mọi node cần thiết phải truy cập được theo cấu hình của repository.

Một số đặc điểm cần nhớ:

- **Snapshot có tính incremental:** các snapshot tiếp theo có thể tái sử dụng segment đã được lưu trong repository và chỉ bổ sung dữ liệu mới hoặc thay đổi. Vì vậy, kích thước logic của mỗi snapshot không nhất thiết bằng lượng byte mới ghi thêm.
- **Mỗi snapshot có metadata riêng:** tên snapshot, thời điểm bắt đầu/kết thúc, danh sách index, shard thành công/thất bại và metadata do người vận hành cung cấp.
- **Snapshot không phải bản sao thư mục data của node:** không copy thủ công thư mục dữ liệu Elasticsearch để tạo snapshot.
- **Repository được Elasticsearch quản lý:** không sửa, đổi tên hoặc xóa file bên trong repository bằng filesystem hay công cụ object storage. Hãy dùng Snapshot API để tạo và xóa snapshot.
- **Snapshot không thay thế mọi loại backup:** cấu hình node, file keystore, chứng chỉ, cấu hình triển khai, script bên ngoài và dữ liệu của ứng dụng khác cần có quy trình sao lưu riêng.

Một snapshot có thể chứa nhiều index và data stream. Tuy nhiên, snapshot không tạo một transaction xuyên suốt cho mọi index trong cluster. Mỗi shard có điểm nhất quán riêng; nếu ứng dụng cần bảo đảm một quy trình nghiệp vụ nhiều index ở cùng một trạng thái logic, cần phối hợp ghi hoặc tạo checkpoint ứng dụng trước khi snapshot.

## 2. Chuẩn bị và xác minh snapshot repository

Trước khi tạo snapshot, repository phải được đăng ký trong cluster. Bài học giả định repository tên **prod-repository** đã được cấu hình bởi quản trị viên và có quyền truy cập hợp lệ.

Xem repository đã đăng ký:

~~~http
GET _snapshot/prod-repository
~~~

Yêu cầu Elasticsearch kiểm tra khả năng truy cập repository từ các node:

~~~http
POST _snapshot/prod-repository/_verify
~~~

Nếu verify thất bại, cần xử lý nguyên nhân trước khi tiếp tục. Các lỗi thường gặp gồm:

- Repository chưa được đăng ký hoặc tên repository bị sai.
- Plugin repository cần thiết chưa được cài trên các node.
- Node không truy cập được filesystem hoặc object storage.
- Credential, quyền bucket hoặc quyền thư mục chưa đúng.
- Các node nhìn thấy các cấu hình repository không nhất quán.
- Repository đã được sử dụng bởi một cluster khác hoặc bị thay đổi ngoài Elasticsearch.

Với filesystem repository, đường dẫn cần được cho phép trong cấu hình node theo quy định của Elasticsearch. Với object storage, plugin, endpoint, credential và quyền truy cập phải được cấu hình theo tài liệu của nhà cung cấp và phiên bản đang chạy.

Repository dùng chung cần được bảo vệ khỏi việc nhiều cluster cùng ghi không có phối hợp. Không mount cùng một repository cho nhiều cluster độc lập cùng lúc nếu không có cơ chế được Elasticsearch hỗ trợ và cấu hình phù hợp; thao tác đó có thể làm hỏng metadata repository.

Sau khi verify thành công, hãy xác nhận repository đúng môi trường, đúng vùng lưu trữ và có chính sách bảo vệ phù hợp. Với dữ liệu quan trọng, nên cân nhắc quyền ghi hạn chế, versioning hoặc retention lock ở tầng object storage khi nền tảng hỗ trợ. Những cơ chế bảo vệ này cần được thiết kế cùng quy trình xóa snapshot để tránh vô tình làm mất bản sao lưu cần giữ.

## 3. Chọn index và data stream cần sao lưu

Trường **indices** trong request tạo snapshot xác định index hoặc data stream cần đưa vào bản sao lưu. Có thể chọn tên cụ thể hoặc pattern wildcard.

Ví dụ, chỉ sao lưu index đơn hàng và khách hàng:

~~~json
PUT _snapshot/prod-repository/orders-before-release?wait_for_completion=false
{
  "indices": "orders-2026.11,customers",
  "ignore_unavailable": false,
  "include_global_state": false,
  "partial": false,
  "metadata": {
    "purpose": "before-release",
    "owner": "search-platform"
  }
}
~~~

Trong ví dụ:

- **indices** chọn hai index cụ thể.
- **ignore_unavailable: false** khiến request thất bại nếu index được yêu cầu không tồn tại hoặc không thể đưa vào snapshot theo điều kiện API.
- **include_global_state: false** không đưa cluster-wide state vào snapshot này. Đây là lựa chọn phù hợp cho một bản sao lưu dữ liệu index có phạm vi hẹp, nhất là khi không muốn khôi phục cấu hình cluster vào môi trường khác.
- **partial: false** yêu cầu snapshot không được xem là hoàn chỉnh nếu shard cần sao lưu không thể được chụp đầy đủ.
- **metadata** ghi thông tin mô tả mục đích snapshot; không đặt password, API key hoặc credential trong metadata.

Có thể chọn nhiều index theo pattern:

~~~json
PUT _snapshot/prod-repository/logs-before-maintenance?wait_for_completion=false
{
  "indices": "logs-app-*,logs-api-*",
  "ignore_unavailable": false,
  "include_global_state": false,
  "partial": false,
  "metadata": {
    "purpose": "maintenance-window"
  }
}
~~~

Pattern wildcard tiện cho index theo ngày hoặc theo ứng dụng, nhưng cần kiểm tra tập index thực tế khớp với pattern trước khi tạo snapshot. Pattern quá rộng có thể đưa vào các index không liên quan; pattern quá hẹp có thể bỏ sót index quan trọng.

Nếu trường indices bị bỏ qua, API có thể chọn phạm vi mặc định rộng hơn dự kiến. Trong quy trình backup có yêu cầu kiểm soát, hãy chỉ định rõ index hoặc data stream cần bảo vệ, sau đó xác minh danh sách thực tế trong metadata snapshot.

### Chọn data stream

Với workload log, metric hoặc event dùng data stream, có thể chọn tên data stream trong trường indices:

~~~json
PUT _snapshot/prod-repository/logs-app-backup?wait_for_completion=false
{
  "indices": "logs-app",
  "ignore_unavailable": false,
  "include_global_state": false,
  "partial": false
}
~~~

Snapshot sẽ bao gồm dữ liệu backing index thuộc data stream. Khi khôi phục, cần bảo đảm các thành phần cần thiết để sử dụng data stream như index template và metadata liên quan cũng được chuẩn bị. Tùy phiên bản và phạm vi khôi phục, có thể cần snapshot cluster state hoặc feature state phù hợp; hãy kiểm tra hướng dẫn restore cho phiên bản Elasticsearch đang triển khai.

### Xử lý index không khả dụng

Hai tùy chọn cần được hiểu riêng:

| Tùy chọn | Ý nghĩa | Khi sử dụng |
|---|---|---|
| ignore_unavailable | Bỏ qua index được yêu cầu nhưng không khả dụng theo điều kiện API | Chỉ bật khi bỏ qua index thiếu là chủ đích |
| partial | Cho phép snapshot chứa một phần shard nếu một số shard không thể được chụp | Chỉ bật khi chấp nhận bản sao lưu không đầy đủ và có quy trình xử lý |

Với backup production, thường nên giữ **ignore_unavailable: false** và **partial: false** để lỗi được phát hiện rõ ràng. Nếu bật ignore_unavailable, một index bị thiếu có thể không xuất hiện trong snapshot mà quy trình vẫn tiếp tục. Nếu bật partial, snapshot có thể hoàn thành với một số shard thất bại. Cả hai trường hợp đều cần được phản ánh trong kiểm tra và cảnh báo.

Trước khi tạo snapshot, nên đối chiếu danh sách index bắt buộc với kết quả CAT API:

~~~http
GET _cat/indices?v&h=health,status,index,pri,rep,docs.count,pri.store.size
~~~

Có thể lưu danh sách index mong đợi trong cấu hình backup của ứng dụng hoặc hệ thống vận hành. Sau khi snapshot hoàn tất, đối chiếu danh sách đó với trường indices trong metadata snapshot để phát hiện thiếu dữ liệu.

## 4. Quyết định có đưa cluster state vào snapshot hay không

Cluster state chứa metadata ở cấp cluster như persistent settings, templates, ingest pipelines, lifecycle policies và các cấu hình liên quan khác. Snapshot có thể lưu global cluster state tùy theo tùy chọn **include_global_state**.

Đối với snapshot phục vụ khôi phục một nhóm index cụ thể, thường đặt:

~~~json
{
  "include_global_state": false
}
~~~

Cách này giúp snapshot chỉ tập trung vào dữ liệu đã chọn. Khi restore sang cluster khác, quản trị viên có thể chủ động kiểm tra và áp dụng template, pipeline hoặc policy phù hợp với môi trường đích.

Đối với kế hoạch disaster recovery cấp cluster, có thể cần lưu cluster state và feature states. Khi đó phải hiểu rõ metadata nào sẽ được khôi phục và tác động của nó đến cluster đích. Cluster state khôi phục có thể ghi đè hoặc làm thay đổi cấu hình hiện có; không nên bật chỉ vì muốn “backup đầy đủ” mà không có kế hoạch restore.

Một số nguyên tắc:

- **Backup index theo ứng dụng:** chọn index cụ thể và cân nhắc tắt global state để giảm phạm vi ảnh hưởng khi restore.
- **Backup phục vụ disaster recovery:** xác định rõ yêu cầu về templates, persistent settings, ingest pipelines, lifecycle policies và feature states.
- **Backup system feature:** dùng cơ chế feature state mà Elasticsearch cung cấp cho các tính năng hệ thống, theo đúng hướng dẫn phiên bản. Không tùy tiện sao lưu hoặc khôi phục riêng từng system index được Elasticsearch quản lý.
- **Restore sang môi trường khác:** kiểm tra phiên bản tương thích, plugin, template, security configuration và các dependency trước khi khôi phục global state.

Metadata của snapshot nên ghi rõ mục đích, chủ sở hữu hoặc ticket thay đổi. Không đưa bí mật vào metadata vì nó có thể được đọc bởi người có quyền xem snapshot.

## 5. Tạo snapshot đồng bộ hoặc bất đồng bộ

API tạo snapshot có thể chờ đến khi hoàn tất hoặc trả về ngay để tiến trình tiếp tục chạy nền.

**Chờ hoàn tất:** dùng wait_for_completion=true khi snapshot nhỏ hoặc khi client có thể chờ request kết thúc. Request chỉ trả kết quả sau khi snapshot hoàn thành hoặc thất bại.

~~~http
PUT _snapshot/prod-repository/customers-manual-backup?wait_for_completion=true
{
  "indices": "customers",
  "ignore_unavailable": false,
  "include_global_state": false,
  "partial": false
}
~~~

**Chạy bất đồng bộ:** dùng wait_for_completion=false cho snapshot lớn hoặc quy trình vận hành cần trả quyền điều khiển sớm. Sau khi khởi tạo, tiếp tục kiểm tra trạng thái bằng Snapshot Status API.

~~~http
PUT _snapshot/prod-repository/nightly-2026.11.29?wait_for_completion=false
{
  "indices": "orders-*,customers,logs-app",
  "ignore_unavailable": false,
  "include_global_state": false,
  "partial": false,
  "metadata": {
    "purpose": "nightly-backup",
    "backup_date": "2026-11-29"
  }
}
~~~

Tên repository và snapshot trong ví dụ là tên minh họa; snapshot name phải duy nhất trong repository. Hãy đặt tên theo quy ước có ngày, môi trường và mục đích để dễ tìm kiếm, kiểm toán và tự động hóa.

Snapshot có thể làm tăng hoạt động đọc đĩa và lưu lượng mạng. Với cluster đang ingest hoặc search nặng, nên chọn cửa sổ sao lưu phù hợp và theo dõi ảnh hưởng lên latency, disk I/O, network và recovery. Không khởi tạo lặp lại cùng một snapshot chỉ vì request đầu tiên chưa trả về khi đang chạy bất đồng bộ.

## 6. Theo dõi snapshot đang chạy

Khi snapshot được tạo với wait_for_completion=false, dùng Snapshot Status API để xem tiến độ:

~~~http
GET _snapshot/prod-repository/nightly-2026.11.29/_status
~~~

Để xem các snapshot đang chạy trên các repository:

~~~http
GET _snapshot/_status
~~~

Phản hồi status cung cấp thông tin theo snapshot và shard, chẳng hạn:

- **state:** trạng thái hiện tại của snapshot.
- **shards_stats.total:** tổng số shard được xử lý trong snapshot status.
- **shards_stats.done:** số shard đã hoàn tất xử lý; kiểm tra thêm failed để biết có lỗi hay không.
- **shards_stats.failed:** số shard thất bại.
- **indices:** chi tiết tiến trình theo từng index và shard, gồm trạng thái và thông tin kích thước hoặc thời gian khi API cung cấp.

Một snapshot đang chạy có thể có số shard successful tăng dần. Không đánh giá snapshot thành công chỉ vì API tạo snapshot trả về HTTP thành công; với request bất đồng bộ, điều đó chỉ xác nhận thao tác đã được khởi tạo.

Ví dụ phản hồi rút gọn:

~~~json
{
  "snapshots": [
    {
      "snapshot": "nightly-2026.11.29",
      "repository": "prod-repository",
      "state": "IN_PROGRESS",
      "shards_stats": {
        "initializing": 1,
        "started": 2,
        "finalizing": 0,
        "done": 5,
        "failed": 0,
        "total": 8
      }
    }
  ]
}
~~~

Cấu trúc chi tiết của phản hồi có thể thay đổi theo phiên bản Elasticsearch và endpoint được gọi. Hãy dựa vào trường trạng thái, số shard và danh sách lỗi thực tế thay vì giả định mọi snapshot đều có cùng số shard hoặc cùng thời gian hoàn tất.

### Theo dõi trạng thái ở cấp snapshot

Status API được dùng để xem tiến trình chi tiết của snapshot đang chạy. Khi snapshot đã kết thúc, lấy metadata cuối cùng bằng Get Snapshot API:

~~~http
GET _snapshot/prod-repository/nightly-2026.11.29
~~~

Liệt kê snapshot trong repository:

~~~http
GET _snapshot/prod-repository/_all
~~~

Metadata cuối cùng giúp xác nhận:

- Snapshot có trạng thái **SUCCESS** hay trạng thái không hoàn chỉnh.
- Thời điểm bắt đầu và kết thúc.
- Danh sách index/data stream đã được lưu.
- Số shard total, successful và failed trong metadata snapshot.
- Danh sách lỗi theo index/shard nếu có.
- Metadata mô tả mục đích backup.

Nếu snapshot đã hoàn tất, gọi lại status API không thay thế việc kiểm tra metadata cuối cùng. Dùng Get Snapshot API để đánh giá kết quả lưu trữ sau khi tiến trình kết thúc.

## 7. Xử lý snapshot chậm hoặc thất bại

Khi snapshot chạy lâu hơn dự kiến, trước tiên xác định snapshot đang ở trạng thái nào và shard nào chưa hoàn tất. Sau đó kiểm tra node, repository, dung lượng và hoạt động I/O.

Một số nguyên nhân thường gặp:

| Dấu hiệu | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Một số shard chưa bắt đầu | Shard đang initializing, relocating hoặc node chưa sẵn sàng | Cluster health, shard allocation và recovery |
| Snapshot dừng lâu ở một shard | Node bận, disk I/O chậm hoặc shard lớn | Node stats, disk latency, recovery và task |
| Repository verify thất bại | Quyền hoặc kết nối storage không đúng | Repository settings, plugin, credential và network |
| Một hoặc nhiều shard failed | Shard unavailable hoặc lỗi đọc/ghi repository | Trường failures trong snapshot status và log node |
| Snapshot tăng tải cluster | Nhiều dữ liệu mới hoặc storage/network giới hạn | Disk I/O, throughput, indexing/search latency |
| Snapshot hoàn tất nhưng thiếu index | Pattern chọn sai hoặc ignore_unavailable được bật | Metadata snapshot và danh sách index mong đợi |

Các bước điều tra:

1. Gọi Snapshot Status API để xác định snapshot và shard đang chạy.
2. Kiểm tra cluster health và danh sách shard unassigned.
3. Xem log của node liên quan để tìm lỗi repository hoặc I/O.
4. Kiểm tra quyền truy cập và dung lượng của repository.
5. Đối chiếu các index yêu cầu với metadata snapshot sau khi tiến trình kết thúc.
6. Nếu snapshot thất bại, xử lý nguyên nhân rồi chạy một snapshot mới với tên phù hợp và ghi lại sự cố.

Không xóa file repository thủ công để “dọn chỗ” cho snapshot. Không xóa snapshot đang được dùng bởi quy trình khác. Dùng Snapshot Delete API và retention policy để quản lý vòng đời bản sao lưu.

## 8. Xác minh snapshot sau khi hoàn tất

Một phản hồi API có state thành công là điều kiện cần, nhưng quy trình backup đáng tin cậy cần xác minh thêm phạm vi và khả năng restore.

### Kiểm tra metadata và số shard

Lấy metadata snapshot:

~~~http
GET _snapshot/prod-repository/nightly-2026.11.29
~~~

Đối chiếu:

- Tên snapshot và repository đúng với môi trường.
- Tập index/data stream chứa đúng dữ liệu bắt buộc.
- Số shard successful bằng số shard cần snapshot.
- Không có shard failure chưa được chấp nhận.
- include_global_state phù hợp với mục đích backup.
- Thời điểm tạo và metadata đúng lịch.

Nếu snapshot có trạng thái PARTIAL hoặc có shard failed, cần xem đó là bản sao lưu chưa đạt yêu cầu đầy đủ cho các index liên quan. Chỉ chấp nhận partial khi có quyết định rõ ràng, biết chính xác dữ liệu thiếu và có kế hoạch backup bù.

### Kiểm tra khả năng khôi phục

Cách xác minh mạnh nhất là thực hiện restore thử trên môi trường kiểm tra hoặc cluster cô lập. Trước khi restore, bảo đảm repository đã được đăng ký trên cluster đích và phiên bản Elasticsearch tương thích.

Ví dụ khôi phục một index sang tên khác để kiểm tra:

~~~json
POST _snapshot/prod-repository/nightly-2026.11.29/_restore
{
  "indices": "customers",
  "ignore_unavailable": false,
  "include_global_state": false,
  "rename_pattern": "(.+)",
  "rename_replacement": "restore_test_$1",
  "include_aliases": false
}
~~~

Tên index được đổi thành prefix restore_test_ để tránh ghi đè index đang sử dụng. Trước khi restore vào môi trường dùng chung, phải bảo đảm tên index đích chưa tồn tại và không xung đột với alias hoặc data stream hiện có.

Sau khi restore:

~~~http
GET _cat/indices?v&h=health,status,index,docs.count,pri.store.size
~~~

Kiểm tra document count, mapping, settings cần thiết và chạy một số truy vấn đại diện. Với ứng dụng quan trọng, cần thử cả luồng đọc và luồng ghi trên bản restore trong môi trường an toàn.

Restore test cần được thực hiện định kỳ, không chỉ sau khi snapshot đầu tiên được tạo. Một bản sao lưu chưa từng được khôi phục thử vẫn có rủi ro về quyền repository, phiên bản, mapping, plugin và quy trình cutover.

## 9. Quản lý vòng đời snapshot

Snapshot incremental giúp tiết kiệm dữ liệu trùng lặp trong repository, nhưng số lượng snapshot và metadata vẫn tăng theo thời gian. Cần có chính sách retention phù hợp với RPO, RTO, yêu cầu kiểm toán và chi phí lưu trữ.

Có thể dùng Snapshot Lifecycle Management (SLM) để tự động tạo snapshot theo lịch và xóa snapshot cũ theo retention. SLM phù hợp cho lịch backup định kỳ; vẫn cần kiểm tra trạng thái thực tế và cảnh báo khi snapshot không thành công.

Ví dụ policy SLM tạo snapshot mỗi ngày và giữ tối đa 30 snapshot:

~~~json
PUT _slm/policy/daily-backup
{
  "schedule": "0 30 1 * * ?",
  "name": "<daily-{now/d}>",
  "repository": "prod-repository",
  "config": {
    "indices": "orders-*,customers,logs-app",
    "ignore_unavailable": false,
    "include_global_state": false,
    "partial": false
  },
  "retention": {
    "expire_after": "30d",
    "min_count": 7,
    "max_count": 30
  }
}
~~~

Lịch cron trong ví dụ chạy mỗi ngày lúc 01:30 theo lịch của Elasticsearch; hãy kiểm tra múi giờ và thời điểm thực thi trong môi trường triển khai. Retention cố gắng giữ ít nhất 7 snapshot, kể cả khi một số snapshot đã cũ hơn expire_after, đồng thời giới hạn số lượng tối đa là 30. Các giá trị cần được chọn theo yêu cầu lưu trữ và khả năng repository.

Xem policy:

~~~http
GET _slm/policy/daily-backup
~~~

Chạy policy thủ công để kiểm tra:

~~~http
POST _slm/policy/daily-backup/_execute
~~~

Xem trạng thái SLM:

~~~http
GET _slm/status
~~~

Xem lịch sử snapshot gần đây:

~~~http
GET _slm/stats
~~~

SLM giúp tự động hóa nhưng không thay thế giám sát. Cần cảnh báo khi lần snapshot gần nhất quá cũ, snapshot thất bại, số shard failed lớn hơn 0, retention không chạy hoặc repository không còn truy cập được.

## 10. Thiết kế quy trình backup theo yêu cầu phục hồi

Hai chỉ số cần xác định trước là:

- **RPO (Recovery Point Objective):** lượng dữ liệu tối đa tổ chức chấp nhận mất khi xảy ra sự cố. RPO 24 giờ thường đòi hỏi snapshot thành công ít nhất mỗi ngày và cần tính thêm thời gian tạo snapshot.
- **RTO (Recovery Time Objective):** thời gian tối đa để khôi phục dịch vụ. RTO phụ thuộc dung lượng cần restore, throughput storage/network, số shard, số node, thời gian allocation và kiểm tra ứng dụng.

Tần suất snapshot phải phù hợp RPO. Một snapshot chạy mỗi ngày nhưng thường mất 10 giờ mới hoàn tất không có nghĩa hệ thống có RPO chính xác 24 giờ trong mọi tình huống. Hãy theo dõi thời điểm snapshot thành công gần nhất, không chỉ thời điểm lịch bắt đầu chạy.

RTO cần được đo bằng restore test. Thời gian tải dữ liệu từ repository chỉ là một phần; cluster còn phải mở shard, khôi phục metadata, phân bổ replica, làm nóng cache khi cần và xác minh ứng dụng.

Một quy trình backup có thể gồm:

1. Xác định index/data stream và metadata bắt buộc.
2. Xác minh repository trước lịch backup hoặc theo chu kỳ.
3. Tạo snapshot với ignore_unavailable và partial theo chính sách rõ ràng.
4. Theo dõi trạng thái đến khi hoàn tất.
5. Xác minh danh sách index, số shard và lỗi.
6. Ghi nhận snapshot thành công gần nhất và thời gian hoàn tất.
7. Chạy restore test theo lịch.
8. Áp dụng retention và bảo vệ repository.
9. Cảnh báo khi vi phạm RPO, RTO dự kiến hoặc snapshot có lỗi.

## 11. Những lỗi thường gặp

- **Chỉ nhìn HTTP 200 của request tạo snapshot:** request bất đồng bộ có thể mới khởi chạy; phải kiểm tra trạng thái cuối.
- **Không chỉ định index:** có thể sao lưu phạm vi rộng hơn mong đợi.
- **Dùng wildcard quá rộng:** snapshot chứa nhiều index không liên quan, tốn storage và kéo dài restore.
- **Bật ignore_unavailable mà không kiểm tra danh sách thiếu:** backup có thể bỏ sót index quan trọng.
- **Bật partial để snapshot luôn “chạy được”:** kết quả có thể thiếu shard dữ liệu.
- **Luôn bật include_global_state:** restore có thể mang theo cấu hình cluster không phù hợp với môi trường đích.
- **Chỉ backup index nhưng quên metadata cần thiết:** template, pipeline, lifecycle policy hoặc feature state có thể cần được quản lý riêng.
- **Copy file repository bằng công cụ ngoài:** có thể phá vỡ metadata và tính toàn vẹn snapshot.
- **Không kiểm tra restore:** bản backup có thể không đáp ứng yêu cầu khi sự cố xảy ra.
- **Không quản lý retention:** repository tăng dung lượng ngoài dự kiến hoặc xóa mất bản backup cần thiết.
- **Không theo dõi thời điểm snapshot thành công gần nhất:** lịch chạy đúng không đồng nghĩa dữ liệu đã được bảo vệ.

## 12. Checklist tạo và theo dõi snapshot

- [ ] Repository đã được đăng ký và verify thành công.
- [ ] Repository có quyền truy cập và dung lượng phù hợp.
- [ ] Danh sách index/data stream bắt buộc đã được xác định.
- [ ] Wildcard đã được kiểm tra trước khi chạy.
- [ ] ignore_unavailable và partial được đặt theo chính sách backup.
- [ ] include_global_state được chọn theo mục đích restore.
- [ ] Snapshot name và metadata giúp truy vết được mục đích.
- [ ] Snapshot bất đồng bộ được theo dõi đến trạng thái cuối.
- [ ] Số shard successful và failed được kiểm tra.
- [ ] Danh sách index trong snapshot khớp danh sách mong đợi.
- [ ] Snapshot thành công gần nhất đáp ứng RPO.
- [ ] Restore test được thực hiện định kỳ để xác nhận RTO.
- [ ] SLM retention và cảnh báo được kiểm tra.
- [ ] Repository được bảo vệ và không bị chỉnh sửa thủ công.

Snapshot chỉ trở thành một phần đáng tin cậy của kế hoạch khôi phục khi tổ chức biết chính xác dữ liệu nào được lưu, snapshot đã hoàn tất ra sao và có thể restore trong thời gian yêu cầu. Hãy kết hợp chọn index rõ ràng, kiểm tra trạng thái đến cuối, quản lý global state có chủ đích và restore test định kỳ để phát hiện lỗi trước khi sự cố thật xảy ra.

