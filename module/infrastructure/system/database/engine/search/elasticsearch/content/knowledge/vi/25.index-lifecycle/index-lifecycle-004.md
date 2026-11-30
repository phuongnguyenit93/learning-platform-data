# Data tier, tier preference và phân bổ dữ liệu theo nhu cầu truy cập trong Elasticsearch

Một hệ thống ghi log có thể nhận dữ liệu liên tục trong vài ngày đầu, sau đó chỉ thỉnh thoảng cần tra cứu và cuối cùng giữ lại để tuân thủ thời hạn lưu trữ. Nếu mọi shard đều nằm trên cùng loại máy, hệ thống phải trả chi phí lưu trữ hiệu năng cao cho cả dữ liệu ít được truy cập. Elasticsearch giải quyết bài toán này bằng **data tiers**: phân nhóm node theo đặc tính lưu trữ và truy cập, rồi điều phối shard tới tier phù hợp.

Các tier thường gặp gồm **hot**, **warm**, **cold** và **frozen** cho dữ liệu chuỗi thời gian; **content** dành cho dữ liệu không theo chu kỳ thời gian. Index setting **index.routing.allocation.include._tier_preference** xác định thứ tự tier mà shard nên sử dụng. Index Lifecycle Management (ILM) có thể tự cập nhật lựa chọn này khi index chuyển qua các phase trong vòng đời.

Bài học thuộc chương **Vòng đời dữ liệu** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Module hướng tới lập chỉ mục, tìm kiếm toàn văn và phân tích document, từ mapping, analyzer, Query DSL, relevance scoring đến aggregation và vector search; đồng thời thực hành quản trị shard, tối ưu truy vấn, bảo mật, sao lưu và kết nối Java/Spring Data Elasticsearch. Nội dung tập trung vào cách bố trí dữ liệu theo tần suất truy cập, lựa chọn tier, điều phối shard và kết hợp data tier với ILM.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích mục đích của data tier và vai trò của từng tier.
2. Phân biệt data_hot, data_warm, data_cold, data_frozen và data_content.
3. Khai báo node roles để đưa node vào tier phù hợp.
4. Đọc và cấu hình _tier_preference.
5. Hiểu thứ tự ưu tiên và cơ chế fallback giữa các tier.
6. Phân biệt tier preference với allocation filter tùy chỉnh.
7. Giải thích ILM chuyển index giữa các tier theo phase.
8. Hiểu cách searchable snapshots hỗ trợ cold và frozen tier.
9. Theo dõi shard allocation và chẩn đoán shard không được phân bổ.
10. Thiết kế tier theo yêu cầu truy cập, dung lượng, độ sẵn sàng và chi phí.

## 2. Data tier giải quyết vấn đề gì?

Một cluster có thể lưu nhiều nhóm dữ liệu với yêu cầu rất khác nhau:

- Log mới cần ghi liên tục và được dashboard truy vấn thường xuyên.
- Log của tháng trước chủ yếu được đọc, ít khi cập nhật.
- Log cũ chỉ được mở khi điều tra sự cố.
- Dữ liệu lịch sử cần giữ lâu nhưng có thể chấp nhận thời gian truy cập dài hơn.
- Hồ sơ sản phẩm hoặc dữ liệu danh mục không có vòng đời hot-to-cold giống log.

Nếu tất cả dữ liệu cùng dùng node SSD hiệu năng cao, chi phí tăng. Nếu tất cả dữ liệu dùng storage chậm, ingest và truy vấn nóng bị ảnh hưởng. Data tier cho phép phân nhóm node và đặt shard vào nhóm phù hợp với workload.

Data tier là cách tổ chức **nơi lưu shard**. Nó không thay đổi cú pháp truy vấn, analyzer hay nội dung document. Khi shard được chuyển sang tier khác, ứng dụng vẫn tìm dữ liệu qua index, alias hoặc data stream như trước.

## 3. Các loại data tier

| Tier | Vai trò | Kiểu truy cập | Đặc điểm hạ tầng thường gặp |
|---|---|---|---|
| Hot | Dữ liệu mới, đang ingest và được đọc thường xuyên | Đọc/ghi nhiều | CPU, RAM và storage nhanh; tối ưu I/O |
| Warm | Dữ liệu đã ổn định, chủ yếu đọc | Đọc nhiều hơn ghi | Storage dung lượng lớn, hiệu năng thấp hơn hot |
| Cold | Dữ liệu ít truy cập, vẫn cần tìm kiếm khi cần | Đọc không thường xuyên | Có thể dùng searchable snapshots và shared storage |
| Frozen | Dữ liệu lịch sử rất ít truy cập | Đọc hiếm, chấp nhận latency cao hơn | Fully mounted searchable snapshots, tận dụng shared storage và cache |
| Content | Dữ liệu không theo chu kỳ thời gian | Phụ thuộc ứng dụng | Tier tổng quát cho index nội dung như catalog hoặc hồ sơ |

Các tier không phải năm mức retention bắt buộc. Một hệ thống có thể chỉ dùng hot và warm; một hệ thống khác có thể dùng hot, warm, cold và frozen. Content tier thường phục vụ index không phải time-series và không nhất thiết phải chuyển qua các phase theo tuổi dữ liệu.

### 3.1. Hot tier

Hot tier nhận dữ liệu mới và thường có workload ingest, update, search cao. Đây thường là tier cần storage có IOPS và throughput tốt.

Ví dụ:

- Log của 1–7 ngày gần nhất.
- Metrics đang được dashboard theo dõi.
- Event stream có tốc độ ghi cao.

Hot tier cần đủ dung lượng cho primary shard, replica, rollover và tăng trưởng dữ liệu. Nếu hot tier đầy, shard mới hoặc shard được di chuyển có thể không phân bổ được do disk watermark hoặc thiếu node phù hợp.

### 3.2. Warm tier

Warm tier lưu dữ liệu đã ít thay đổi. Với time-series index, ILM thường chuyển index sang read-only trước khi chuyển tới warm tier. Có thể cân nhắc force merge hoặc shrink khi phù hợp với workload.

Ví dụ:

- Log từ 7 đến 30 ngày.
- Metrics tháng trước.
- Dữ liệu điều tra vẫn cần truy vấn nhanh vừa phải.

Warm tier thường dùng storage dung lượng cao hơn và ít đắt hơn hot tier. Việc chuyển shard cần tính đến số replica, kích thước shard và khả năng phục vụ truy vấn.

### 3.3. Cold tier

Cold tier dành cho dữ liệu ít được truy cập nhưng vẫn cần khả năng tìm kiếm. Có thể dùng searchable snapshots để lưu bản dữ liệu trên repository dùng chung và giữ cache cục bộ trên node.

Ở cold phase, searchable snapshot thường được mount ở chế độ partially mounted. Cách này giảm lượng dữ liệu phải giữ trên local storage nhưng có thể làm tăng latency khi cần đọc segment chưa có trong cache.

Nếu không dùng searchable snapshots, hãy thiết kế node và storage cold theo đúng yêu cầu dung lượng, độ bền và hiệu năng; kiểm tra khả năng hỗ trợ của phiên bản và license đang triển khai.

### 3.4. Frozen tier

Frozen tier dành cho dữ liệu lịch sử rất ít được truy cập. Nó sử dụng fully mounted searchable snapshots: dữ liệu chính được đọc từ snapshot repository, còn node dùng cache để phục vụ truy vấn.

Frozen tier phù hợp với truy vấn điều tra hoặc compliance hiếm gặp. Truy vấn có thể chậm hơn hot/warm vì cache không chứa sẵn mọi segment và dữ liệu cần đọc từ shared storage.

Searchable snapshots và các khả năng liên quan phụ thuộc phiên bản Elasticsearch, cấu hình repository và license. Hãy xác minh điều kiện triển khai trước khi xây lifecycle policy dựa trên chúng.

### 3.5. Content tier

Content tier dành cho dữ liệu không phải time-series, chẳng hạn:

- Catalog sản phẩm.
- Hồ sơ khách hàng.
- Nội dung bài viết.
- Dữ liệu tham chiếu và metadata nghiệp vụ.

Content tier thường dùng cho index có thời gian tồn tại dài và workload tìm kiếm tương đối ổn định. Nếu dữ liệu nội dung có vòng đời khác nhau, có thể dùng nhiều index/template hoặc allocation policy riêng thay vì giả định mọi index phải đi qua hot, warm, cold và frozen.

## 4. Node roles xác định tier

Elasticsearch xác định node thuộc tier nào thông qua node roles. Vai trò được cấu hình trong elasticsearch.yml hoặc cấu hình node tương ứng.

Ví dụ node chuyên hot:

~~~yaml
node.roles: [ data_hot ]
~~~

Node chuyên warm:

~~~yaml
node.roles: [ data_warm ]
~~~

Node chuyên cold:

~~~yaml
node.roles: [ data_cold ]
~~~

Node chuyên frozen:

~~~yaml
node.roles: [ data_frozen ]
~~~

Node content:

~~~yaml
node.roles: [ data_content ]
~~~

Một node có thể mang nhiều role nếu thiết kế cluster yêu cầu, nhưng production thường tách dedicated master nodes khỏi data nodes để giảm tranh chấp tài nguyên. Ví dụ node master chuyên dụng:

~~~yaml
node.roles: [ master ]
~~~

Khi thay đổi node roles, cần thực hiện theo quy trình cấu hình và restart node phù hợp. Không chỉnh role của toàn cluster cùng lúc nếu việc đó có thể làm mất quorum master hoặc khiến một tier không còn node phục vụ shard.

### 4.1. Kiểm tra roles của node

~~~http
GET /_nodes?filter_path=nodes.*.name,nodes.*.roles
~~~

Response cho biết node name và danh sách roles. Kiểm tra cluster có node trong tier mà index đang yêu cầu hay không trước khi thay đổi tier preference.

### 4.2. Một tier phải có tài nguyên phù hợp

Nếu index yêu cầu data_warm nhưng cluster không có node role data_warm, shard có thể không được phân bổ vào tier mong muốn. Với preference có fallback, Elasticsearch có thể dùng tier tiếp theo trong danh sách khi tier ưu tiên không khả dụng.

Đừng tạo policy chuyển dữ liệu sang cold/frozen trước khi chuẩn bị node hoặc searchable snapshot repository tương ứng.

## 5. Tier preference (_tier_preference)

Tier preference là index setting có tên đầy đủ:

**index.routing.allocation.include._tier_preference**

Giá trị là danh sách tier theo thứ tự ưu tiên, phân tách bằng dấu phẩy. Elasticsearch ưu tiên tier đứng đầu; các tier phía sau là lựa chọn fallback theo thứ tự khi tier trước không khả dụng.

Trong cấu hình tier tiêu chuẩn, index time-series thường được ưu tiên vào hot tier, còn index nội dung thường được ưu tiên vào content tier. Hãy đọc setting thực tế và index template vì template hoặc policy riêng có thể đặt giá trị khác.

Một số giá trị thường gặp:

| Giá trị | Ý nghĩa |
|---|---|
| data_hot | Ưu tiên hot tier |
| data_warm,data_hot | Ưu tiên warm, fallback hot |
| data_cold,data_warm,data_hot | Ưu tiên cold, rồi warm, cuối cùng hot |
| data_frozen | Yêu cầu frozen tier |
| data_content | Đưa index content vào content tier |

Tier preference không phải retention policy. Nó không tự xóa dữ liệu, không quyết định thời điểm rollover và không tự tạo snapshot. Nó chỉ hướng dẫn allocation nơi shard nên được đặt.

### 5.1. Xem tier preference hiện tại

~~~http
GET /logs-000001/_settings?flat_settings=true&include_defaults=true
~~~

Tìm setting index.routing.allocation.include._tier_preference. Với data stream/time-series index, ILM có thể quản lý giá trị này theo lifecycle phase.

### 5.2. Cấu hình tier preference thủ công

Ví dụ chuyển index sang warm và cho phép fallback về hot:

~~~http
PUT /logs-000001/_settings
{
  "index.routing.allocation.include._tier_preference": "data_warm,data_hot"
}
~~~

Elasticsearch sẽ điều phối shard theo preference mới khi allocation có thể thực hiện. Việc di chuyển không nhất thiết hoàn tất ngay; còn phụ thuộc node đủ điều kiện, disk watermark, replica, shard recovery và các allocation decider khác.

### 5.3. Fallback không phải bảo đảm mọi shard sẽ được phân bổ

Tier preference không vượt qua các điều kiện allocation khác. Shard vẫn có thể unassigned nếu:

- Không có node ở các tier được liệt kê.
- Disk watermark ngăn phân bổ.
- Allocation awareness hoặc filter khác không cho phép node.
- Không đủ node độc lập để đặt replica.
- Shard recovery hoặc cluster state đang có vấn đề.

Nếu shard không di chuyển, dùng allocation explain để xác định decider từ chối. Không kết luận chỉ dựa trên giá trị _tier_preference.

### 5.4. Cẩn trọng với index do ILM quản lý

ILM có thể tự cập nhật tier preference khi index đi qua warm, cold hoặc frozen phase. Tránh sửa thủ công _tier_preference trên index do ILM quản lý vì lần chạy lifecycle tiếp theo có thể ghi lại lựa chọn theo policy.

Nếu cần thay đổi cách phân bổ, sửa ILM policy hoặc cấu hình node/tier thay vì duy trì hai nguồn điều khiển mâu thuẫn.

## 6. Tier preference và allocation filter tùy chỉnh

Tier preference dùng node roles tiêu chuẩn. Elasticsearch cũng hỗ trợ allocation filtering dựa trên node attributes hoặc các điều kiện include/require/exclude.

Ví dụ cấu hình node attribute:

~~~yaml
node.attr.storage_class: fast
~~~

Một node khác có thể khai báo:

~~~yaml
node.attr.storage_class: capacity
~~~

Sau đó yêu cầu index chỉ phân bổ lên node có storage_class fast:

~~~http
PUT /orders/_settings
{
  "index.routing.allocation.require.storage_class": "fast"
}
~~~

Các filter có thể hữu ích khi cần phân vùng theo rack, zone, loại thiết bị hoặc yêu cầu vận hành riêng. Tuy nhiên, filter require có thể thu hẹp tập node tới mức không còn node hợp lệ.

### 6.1. So sánh hai cơ chế

| Cơ chế | Điều khiển theo | Ví dụ |
|---|---|---|
| _tier_preference | Vai trò data tier của node | data_warm,data_hot |
| require/include/exclude | Node attributes và điều kiện allocation | storage_class=fast |
| Allocation awareness | Vị trí/topology của node | zone, rack |

Các điều kiện allocation được áp dụng đồng thời. Một index có thể yêu cầu tier warm nhưng cũng yêu cầu một attribute chỉ tồn tại trên hot nodes; khi đó không có node nào thỏa cả hai điều kiện và shard sẽ không được phân bổ như mong muốn.

### 6.2. Khi nào dùng custom allocation filter?

Ưu tiên data tier khi mục tiêu là phân tầng hot/warm/cold/frozen/content. Dùng custom attributes khi cần ràng buộc bổ sung như:

- Phân tán replica giữa availability zone.
- Đưa một nhóm index tới node có thiết bị đặc thù.
- Tách workload theo tenant hoặc nhóm ứng dụng.
- Tuân thủ quy tắc đặt dữ liệu theo rack/region.

Không dùng custom attribute để tự mô phỏng toàn bộ data tier nếu node roles tiêu chuẩn đã đáp ứng nhu cầu.

## 7. Data tier kết hợp với Index Lifecycle Management

Data tier quyết định nơi shard có thể được đặt. ILM quyết định **khi nào** index chuyển phase và có những hành động nào được thực hiện trong mỗi phase.

Với time-series index, ILM thường dùng:

- Hot phase: ingest và rollover.
- Warm phase: read-only, force merge hoặc shrink khi phù hợp; chuyển sang warm tier.
- Cold phase: giảm chi phí lưu trữ và có thể tạo searchable snapshot.
- Frozen phase: dùng fully mounted searchable snapshot cho dữ liệu rất ít truy cập.
- Delete phase: xóa index khi hết thời hạn lưu trữ.

Trong warm/cold/frozen phase, ILM có thể tự thực hiện migrate action để cập nhật _tier_preference theo tier của phase. Không cần tự viết script di chuyển shard trong mỗi lần rollover.

### 7.1. Tạo ILM policy minh họa

Ví dụ policy cho log:

~~~http
PUT /_ilm/policy/app-logs-lifecycle
{
  "policy": {
    "phases": {
      "hot": {
        "actions": {
          "rollover": {
            "max_primary_shard_size": "50gb",
            "max_age": "30d"
          }
        }
      },
      "warm": {
        "min_age": "30d",
        "actions": {
          "readonly": {},
          "forcemerge": {
            "max_num_segments": 1
          }
        }
      },
      "cold": {
        "min_age": "90d",
        "actions": {
          "searchable_snapshot": {
            "snapshot_repository": "my_repository"
          }
        }
      },
      "frozen": {
        "min_age": "180d",
        "actions": {
          "searchable_snapshot": {
            "snapshot_repository": "my_repository"
          }
        }
      },
      "delete": {
        "min_age": "365d",
        "actions": {
          "delete": {}
        }
      }
    }
  }
}
~~~

Đây là policy minh họa cho cluster đã đăng ký snapshot repository my_repository và có quyền sử dụng searchable snapshots. Cold phase tạo searchable snapshot partially mounted; frozen phase sử dụng fully mounted snapshot. Nếu môi trường không dùng searchable snapshots, hãy thiết kế cold/frozen lifecycle theo khả năng được cấp phép và cấu hình của phiên bản đang chạy.

min_age của phase sau rollover được tính theo mốc thời gian rollover của index. Hãy kiểm tra policy và lifecycle explain trên cluster thật trước khi chọn thời hạn cho dữ liệu nghiệp vụ.

### 7.2. Gắn policy vào data stream bằng index template

Ví dụ template cho data stream app-logs-prod:

~~~http
PUT /_index_template/app-logs-template
{
  "index_patterns": [
    "app-logs-*"
  ],
  "data_stream": {},
  "template": {
    "settings": {
      "index.lifecycle.name": "app-logs-lifecycle"
    },
    "mappings": {
      "properties": {
        "@timestamp": {
          "type": "date"
        },
        "service.name": {
          "type": "keyword"
        },
        "message": {
          "type": "text"
        }
      }
    }
  }
}
~~~

Sau khi template được tạo, ghi event vào data stream:

~~~http
POST /app-logs-prod/_doc
{
  "@timestamp": "2026-11-29T10:00:00Z",
  "service": {
    "name": "checkout"
  },
  "message": "Payment request accepted"
}
~~~

Data stream tạo backing index và ILM quản lý lifecycle của các backing index theo policy gắn trong template. Ứng dụng ghi vào tên data stream; không cần tự chọn backing index hoặc tier cho từng event.

### 7.3. ILM và tier preference phối hợp

Khi index chuyển phase, ILM chạy các action của phase và migrate action để đặt tier preference tương ứng. Ví dụ:

| Phase | Tier mong muốn | Mục tiêu |
|---|---|---|
| Hot | data_hot | Ingest và truy vấn thường xuyên |
| Warm | data_warm, có thể fallback data_hot | Lưu dữ liệu ổn định, chủ yếu đọc |
| Cold | data_cold, có thể fallback theo policy | Lưu trữ ít truy cập |
| Frozen | data_frozen | Lưu lịch sử rất ít truy cập |

Giá trị thực tế của _tier_preference do ILM và phiên bản cluster quản lý. Hãy xem settings của index sau khi phase chuyển trạng thái để xác nhận, thay vì giả định policy đã di chuyển shard ngay lập tức.

### 7.4. Xem trạng thái ILM

~~~http
GET /app-logs-prod/_ilm/explain
~~~

Response cho biết lifecycle policy, phase, action, step hiện tại và thời điểm chuyển phase. Nếu index đang chờ, đọc step và thông tin lỗi trước khi thay đổi policy.

## 8. Searchable snapshots trong cold và frozen tier

Searchable snapshots cho phép tìm kiếm trực tiếp trên dữ liệu đã snapshot mà không cần giữ toàn bộ shard data trên local storage của node như index thông thường.

### 8.1. Partially mounted snapshot

Cold phase thường dùng partially mounted searchable snapshot. Elasticsearch có thể dùng local cache để giữ các phần dữ liệu được truy cập thường xuyên, còn segment chưa có trong cache được đọc từ snapshot repository.

Điều này giảm yêu cầu local disk nhưng latency có thể thay đổi tùy cache hit, tốc độ repository và pattern truy vấn.

### 8.2. Fully mounted snapshot

Frozen phase dùng fully mounted searchable snapshot. Dữ liệu chủ yếu được đọc từ repository với cache cục bộ; node frozen được thiết kế cho workload này.

Không nên đặt workload truy vấn tương tác có SLA rất thấp lên frozen tier nếu chưa benchmark với kích thước dữ liệu và cache thực tế.

### 8.3. Snapshot repository là điều kiện cần

Trước khi policy dùng searchable_snapshot:

1. Đăng ký snapshot repository được cluster hỗ trợ.
2. Xác minh tất cả node cần truy cập repository có cấu hình và quyền phù hợp.
3. Kiểm thử snapshot/restore.
4. Xác nhận license và tính năng searchable snapshots.
5. Ước lượng dung lượng repository, network và cache.

Snapshot repository phải được quản lý như một phần hạ tầng lưu trữ bền vững. Không xóa snapshot hoặc repository đang được index searchable snapshot sử dụng.

## 9. Phân bổ shard theo yêu cầu truy cập

Khi thiết kế tier, hãy bắt đầu từ workload và yêu cầu dịch vụ thay vì chỉ dựa trên tuổi dữ liệu.

| Yêu cầu | Tier gợi ý | Điều cần xác nhận |
|---|---|---|
| Ingest liên tục, dashboard real-time | Hot | IOPS, CPU, RAM, shard size |
| Báo cáo trong vài tuần gần đây | Warm | Search latency, read-only, replica |
| Điều tra dữ liệu vài tháng trước | Cold | Snapshot repository, cache, latency |
| Tra cứu lịch sử hiếm, retention dài | Frozen | Shared storage, cache, license |
| Catalog và hồ sơ không phải time-series | Content | Search workload và dung lượng |

### 9.1. Dung lượng và shard size

Đừng chỉ tính tổng dung lượng index. Cần xem:

- Số primary shard và replica.
- Kích thước từng shard.
- Tốc độ tăng dữ liệu.
- Dung lượng trống cần giữ cho recovery và merge.
- Disk watermark.
- Thời gian di chuyển shard giữa node.

Một index quá nhiều shard nhỏ làm tăng overhead cluster. Một shard quá lớn làm recovery, relocation và force merge lâu hơn. Chọn shard size theo benchmark và hướng dẫn vận hành phù hợp với workload.

### 9.2. Replica và độ sẵn sàng

Replica giúp tăng khả năng chịu lỗi và có thể tăng năng lực đọc, nhưng cũng làm tăng dung lượng và chi phí di chuyển shard. Tier preference áp dụng cho allocation của primary và replica; cần đủ node hợp lệ để đặt các bản sao theo quy tắc allocation awareness.

Không giảm replica chỉ để ép shard vào một tier khi điều đó làm mất mức sẵn sàng mà ứng dụng yêu cầu.

### 9.3. Availability zone và allocation awareness

Nếu cluster chạy trên nhiều zone, cấu hình awareness để Elasticsearch phân tán shard theo topology. Ví dụ node có attribute zone:

~~~yaml
node.attr.zone: zone-a
~~~

Cluster setting:

~~~http
PUT /_cluster/settings
{
  "persistent": {
    "cluster.routing.allocation.awareness.attributes": "zone"
  }
}
~~~

Allocation awareness và tier preference giải quyết hai chiều khác nhau: tier chọn nhóm node theo workload/storage; awareness giúp phân bố bản sao theo vị trí để tăng khả năng chịu lỗi.

## 10. Theo dõi node, tier và shard allocation

Không nên thay đổi tier preference khi chưa biết shard hiện nằm ở đâu và node nào đủ điều kiện.

### 10.1. Xem node và roles

~~~http
GET /_cat/nodes?v&h=name,node.role,heap.percent,disk.used_percent
~~~

Kiểm tra node roles và tình trạng tài nguyên.

### 10.2. Xem dung lượng allocation

~~~http
GET /_cat/allocation?v
~~~

Response cho biết shard count và dung lượng theo node. Dùng để nhận biết tier nào đang gần đầy hoặc có phân bổ không đồng đều.

### 10.3. Xem shard của index

~~~http
GET /_cat/shards/logs-000001?v
~~~

Kiểm tra primary/replica, trạng thái shard và node đang giữ shard.

### 10.4. Giải thích vì sao shard không được phân bổ

~~~http
GET /_cluster/allocation/explain
{
  "index": "logs-000001",
  "shard": 0,
  "primary": true
}
~~~

Allocation explain trả các decider và lý do node được hoặc không được chọn. Đọc phần node_allocation_decisions, deciders và thông tin cấp shard để tìm điều kiện đang chặn.

### 10.5. Xem tier preference

~~~http
GET /logs-000001/_settings?flat_settings=true&include_defaults=true
~~~

Đối chiếu _tier_preference với node roles thực tế. Nếu index do ILM quản lý, xem thêm ILM explain để hiểu phase hiện tại.

## 11. Chẩn đoán vấn đề phân bổ

### 11.1. Tier đích không có node

Triệu chứng: shard không thể chuyển tới tier được ưu tiên.

Kiểm tra:

- Node role có đúng không?
- Node đã join cluster chưa?
- Có node nào trong tier còn hoạt động không?
- Tier preference có fallback không?

Nếu tier không có node và preference không có tier fallback phù hợp, shard có thể unassigned.

### 11.2. Disk watermark ngăn allocation

Node trong tier có thể tồn tại nhưng disk vượt ngưỡng cho phép. Kiểm tra:

~~~http
GET /_cat/allocation?v
GET /_cluster/settings?include_defaults=true&flat_settings=true
~~~

Không hạ watermark chỉ để ép shard vào node đầy. Hãy giải phóng dung lượng, mở rộng tier hoặc điều chỉnh retention/rollover theo quy trình vận hành.

### 11.3. Custom filter xung đột tier

Nếu index có require.storage_class=fast nhưng tier warm chỉ có node storage_class=capacity, shard không thỏa đồng thời hai điều kiện.

Đọc allocation explain để xác định decider filter hoặc data_tier. Sửa filter theo mục tiêu thực tế hoặc chuẩn hóa attribute trên node phù hợp.

### 11.4. Replica không đủ node

Nếu một index có primary và replica nhưng tier chỉ có một node đủ điều kiện, replica không thể được đặt cùng node với primary. Cần thêm node, giảm replica chỉ khi chấp nhận rủi ro hoặc điều chỉnh awareness đúng thiết kế.

### 11.5. ILM đang chờ

Nếu ILM không chuyển index:

~~~http
GET /logs-*/_ilm/explain
~~~

Kiểm tra phase/action/step, lỗi gần nhất, điều kiện rollover và trạng thái allocation. Không tự sửa _tier_preference để che lỗi policy; xử lý nguyên nhân tại ILM hoặc hạ tầng.

## 12. Tier preference không phải search preference

Hai khái niệm có tên gần giống nhau nhưng khác mục đích:

| Khái niệm | Phạm vi | Mục đích |
|---|---|---|
| _tier_preference | Index allocation setting | Chọn tier để đặt shard |
| Search preference | Tham số của Search API | Điều khiển shard copy/route được ưu tiên cho một search request |

Ví dụ Search API có preference=_local không di chuyển shard sang hot hoặc warm. Nó chỉ ảnh hưởng cách chọn shard copy cho request đó.

Tương tự, routing trong Search API có thể giới hạn shard theo routing key; nó không thay thế tier preference.

## 13. Hiệu năng và chi phí khi chuyển tier

Chuyển shard giữa tier là hoạt động vận hành có chi phí:

- Shard recovery đọc và truyền dữ liệu giữa các node.
- Disk I/O và network có thể tăng.
- Cache ở node đích cần thời gian nóng lên.
- Search latency có thể thay đổi sau relocation.
- Snapshot/restore có thể chiếm băng thông repository.

Lập lịch rollover và migration phù hợp với tải ingest. Tránh chuyển đồng loạt quá nhiều shard nếu cluster không đủ network/disk throughput.

### 13.1. Tối ưu hot tier

- Giữ primary shard có kích thước hợp lý.
- Theo dõi ingest rate và indexing pressure.
- Dành headroom cho rollover và relocation.
- Tránh force merge khi index vẫn đang ghi liên tục.

### 13.2. Tối ưu warm tier

- Chuyển index sang read-only trước các thao tác phù hợp.
- Force merge khi lợi ích về segment/merge cost phù hợp với workload.
- Cân nhắc shrink nếu số shard hiện tại quá lớn và điều kiện shrink được đáp ứng.
- Giữ đủ replica và node cho yêu cầu availability.

### 13.3. Tối ưu cold/frozen

- Đo latency từ repository thực tế.
- Theo dõi cache hit/miss và network.
- Đặt query timeout phù hợp với loại workload.
- Không dùng frozen cho dashboard cần phản hồi nhanh.
- Bảo đảm snapshot repository có độ bền và khả năng phục hồi phù hợp.

## 14. Thiết kế chính sách theo nhóm dữ liệu

Không phải mọi index đều nên dùng chung một ILM policy. Hãy phân nhóm theo mục đích:

| Nhóm dữ liệu | Ví dụ vòng đời | Chính sách gợi ý |
|---|---|---|
| Application logs | Ghi nhanh, đọc nhiều vài ngày, giữ lịch sử lâu | Hot → warm → cold/frozen → delete |
| Metrics | Ghi đều, truy vấn theo thời gian, có thể downsample | Hot → warm/cold, retention theo nhu cầu |
| Audit events | Cần giữ theo compliance, truy cập không đều | Hot → warm/cold, snapshot và retention chặt |
| Product catalog | Cập nhật thường xuyên, tìm kiếm liên tục | Content tier, cập nhật theo index/template |
| Reference data | Ít thay đổi, đọc nhiều | Content tier hoặc tier phù hợp với SLA |

Với audit/compliance, thời hạn lưu trữ và khả năng phục hồi cần được xác định theo yêu cầu tổ chức. Không xóa index chỉ vì đã tới phase delete nếu retention requirement chưa cho phép.

## 15. Tích hợp Java API Client và Spring Data Elasticsearch

Ứng dụng ingest dữ liệu time-series thường ghi vào data stream hoặc write alias. Ứng dụng không cần tự chọn backing index và tier ở mỗi lần ghi; ILM quản lý rollover và allocation.

Ví dụ ghi event vào data stream bằng Java API Client:

~~~java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch.core.CreateResponse;
import java.io.IOException;
import java.util.Map;

public class LogIngestService {
    private final ElasticsearchClient client;

    public LogIngestService(ElasticsearchClient client) {
        this.client = client;
    }

    public CreateResponse writeEvent(Map<String, Object> event)
            throws IOException {
        return client.create(request -> request
                .index("app-logs-prod")
                .document(event));
    }
}
~~~

Request ghi vào tên data stream. Index template gắn ILM policy; các backing index được rollover và chuyển tier theo lifecycle.

Với Spring Data Elasticsearch, có thể dùng repository hoặc ElasticsearchOperations để ghi document vào data stream/alias theo cấu hình mapping tương ứng. Node roles, tier preference và ILM policy là cấu hình cluster/index, nên quản lý qua deployment config hoặc Elasticsearch APIs thay vì gắn vào từng entity.

### 15.1. Khi ứng dụng cần tạo index thủ công

Nếu ứng dụng quản lý index ngoài data stream, việc đặt tier preference cần được quản lý tập trung và phối hợp với ILM. Tránh để mỗi service tự ghi đè _tier_preference theo logic riêng, vì có thể xung đột với lifecycle policy và tạo allocation khó dự đoán.

## 16. Quy trình triển khai data tier

Một quy trình triển khai an toàn:

1. Phân loại index theo workload: time-series, content, audit hoặc reference.
2. Xác định tần suất ingest, đọc, SLA latency và retention.
3. Chọn tier và thiết kế node roles.
4. Chuẩn bị storage, network, replica và allocation awareness.
5. Xác nhận tier preference mặc định hoặc cấu hình riêng.
6. Tạo ILM policy phù hợp cho nhóm time-series.
7. Gắn policy qua index template/data stream.
8. Kiểm thử rollover và migration trên dữ liệu mẫu.
9. Theo dõi shard allocation, disk watermark và ILM explain.
10. Benchmark search latency sau khi chuyển tier.
11. Kiểm thử snapshot/restore nếu dùng searchable snapshots.
12. Hoàn thiện cảnh báo và quy trình rollback.

## 17. Bài tập thực hành

### Bài 1 — Nhận diện node roles

Tạo hoặc kiểm tra node có role data_hot, data_warm và data_content. Gọi Nodes API để xem roles.

**Kết quả mong đợi:** hiểu role của node quyết định tier mà node tham gia.

### Bài 2 — Tier preference thủ công

Tạo index thử nghiệm và đặt _tier_preference thành data_warm,data_hot. Quan sát shard allocation trước/sau.

**Kết quả mong đợi:** hiểu thứ tự ưu tiên và fallback.

### Bài 3 — Thử tier không có node

Trong cluster lab, đặt preference vào tier không có node và kiểm tra allocation explain. Khôi phục preference sau thử nghiệm.

**Kết quả mong đợi:** đọc được nguyên nhân shard không được phân bổ.

### Bài 4 — Custom allocation filter

Gắn node attribute storage_class và dùng require.storage_class cho một index. So sánh với _tier_preference.

**Kết quả mong đợi:** hiểu hai điều kiện có thể kết hợp và gây xung đột.

### Bài 5 — ILM hot/warm

Tạo policy rollover ở hot, chuyển warm sau một khoảng thời gian, sau đó kiểm tra ILM explain và tier preference.

**Kết quả mong đợi:** hiểu ILM quản lý vòng đời và migration.

### Bài 6 — Data stream

Tạo index template có data_stream và lifecycle policy. Ghi event qua data stream rồi kiểm tra backing index.

**Kết quả mong đợi:** ứng dụng ghi vào tên stream trong khi ILM quản lý backing index.

### Bài 7 — Searchable snapshots

Trong môi trường có license và repository phù hợp, thử cold/frozen searchable snapshot. Đo latency và quan sát cache.

**Kết quả mong đợi:** hiểu trade-off local storage, shared storage và truy vấn.

### Bài 8 — Chẩn đoán allocation

Tạo điều kiện khiến shard không thể chuyển tier, sau đó dùng _cluster/allocation/explain, _cat/allocation và ILM explain để tìm nguyên nhân.

**Kết quả mong đợi:** chẩn đoán bằng allocation decider thay vì sửa setting ngẫu nhiên.

## 18. Câu hỏi tự kiểm tra

1. Data tier giải quyết vấn đề vận hành nào?
2. Hot tier phù hợp với workload nào?
3. Warm tier thường lưu dữ liệu ở trạng thái nào?
4. Cold tier khác frozen tier ra sao?
5. Content tier phù hợp với loại index nào?
6. Node roles xác định tier bằng cách nào?
7. data_hot và data_content khác nhau thế nào?
8. _tier_preference là index setting nào?
9. Danh sách tier preference được xử lý theo thứ tự ra sao?
10. Fallback có bảo đảm shard luôn được phân bổ không?
11. Vì sao custom allocation filter có thể xung đột tier preference?
12. ILM migrate action liên quan _tier_preference thế nào?
13. Khi nào cần searchable snapshots?
14. Partially mounted và fully mounted snapshot khác nhau thế nào?
15. Vì sao frozen tier có thể có latency cao hơn?
16. routing hoặc search preference có thay đổi tier allocation không?
17. Allocation explain giúp chẩn đoán điều gì?
18. Disk watermark có thể ảnh hưởng migration ra sao?
19. Vì sao cần tính replica và awareness khi thiết kế tier?
20. Ứng dụng Java nên ghi vào data stream hay backing index?

## 19. Ghi nhớ

Data tier phân nhóm node theo workload và đặc tính lưu trữ: **hot** cho dữ liệu mới, ghi/đọc thường xuyên; **warm** cho dữ liệu ổn định, chủ yếu đọc; **cold** cho dữ liệu ít truy cập; **frozen** cho dữ liệu lịch sử rất ít truy cập qua fully mounted searchable snapshots; **content** cho dữ liệu không theo chu kỳ thời gian.

_tier_preference xác định thứ tự tier mà shard ưu tiên sử dụng. Node roles cung cấp năng lực cho từng tier; allocation filters và awareness bổ sung ràng buộc về thuộc tính hoặc topology. ILM điều khiển thời điểm chuyển phase và có thể tự cập nhật tier preference. Hãy thiết kế từ access pattern, SLA, retention, replica và dung lượng; theo dõi allocation explain, ILM explain và latency sau mỗi lần chuyển tier.
