# Chọn phạm vi tài nguyên và mức tổng hợp trên dịch vụ đám mây

Một dịch vụ đám mây có thể trải rộng qua nhiều tài khoản, project, region, zone, cluster, namespace và tài nguyên riêng lẻ. Nếu chỉ nhìn số liệu tổng ở cấp tài khoản, một region đang lỗi có thể bị che bởi các vùng còn lại. Nếu cảnh báo tới từng virtual machine hoặc từng pod, người trực có thể nhận hàng trăm notification cho một vấn đề chung. Chọn đúng phạm vi tài nguyên và mức tổng hợp giúp tín hiệu thể hiện nơi người dùng bị ảnh hưởng, đội nào có thể hành động và mức độ chi tiết cần thiết để điều tra.

Trong module DEVOPS_ALERTING_STRATEGY, Grafana Cloud có thể tập trung metrics, logs, traces và dữ liệu từ các nền tảng cloud để quan sát dịch vụ xuyên nhiều lớp. Tuy nhiên, việc thu thập được nhiều chiều dữ liệu không có nghĩa mọi dashboard hoặc alert đều nên giữ tất cả các chiều đó. Bài học này hướng dẫn xây dựng mô hình phạm vi tài nguyên, chuẩn hóa metadata, chọn phép tổng hợp đúng ý nghĩa metric, giữ đủ chi tiết cho cảnh báo và kiểm soát cardinality khi vận hành hệ thống cloud nhiều tài khoản hoặc nhiều region.

## 1. Phạm vi tài nguyên quyết định câu hỏi mà tín hiệu trả lời

Một metric luôn mô tả một đối tượng hoặc một tập đối tượng trong một khoảng thời gian. Trước khi viết truy vấn, cần xác định câu hỏi vận hành:

- Tài khoản cloud có đang thu thập dữ liệu đầy đủ không?
- Một project hoặc subscription có vượt quota hay không?
- Một region có đang suy giảm khả năng phục vụ không?
- Một cluster có thiếu capacity không?
- Một namespace hoặc workload có lỗi không?
- Một resource cụ thể có cần được thay thế, scale hoặc cô lập không?
- Toàn bộ dịch vụ có đang vi phạm SLO bất kể nó chạy trên bao nhiêu tài nguyên?

Mỗi câu hỏi cần một mức phạm vi khác nhau. Cảnh báo quota có thể phù hợp ở cấp account/project; cảnh báo mất khả năng phục vụ thường cần service/region; cảnh báo một volume đầy có thể cần resource hoặc volume group; SLO của sản phẩm thường cần tổng hợp theo service và hành trình người dùng.

Không nên chọn scope chỉ vì metric đang có label đó. Hãy bắt đầu từ người nhận cảnh báo và hành động có thể thực hiện, sau đó xác định chiều dữ liệu cần giữ.

## 2. Mô hình phân cấp tài nguyên trên cloud

Các nền tảng cloud có cách đặt tên và tổ chức khác nhau, nhưng có thể chuẩn hóa thành một mô hình khái niệm:

~~~text
Organization / Folder
        |
        +-- Account / Subscription / Project
                |
                +-- Region
                      |
                      +-- Availability Zone
                            |
                            +-- Cluster / Managed service
                                  |
                                  +-- Namespace / Workload / Service
                                        |
                                        +-- Resource instance
~~~

Ví dụ, AWS thường tổ chức tài nguyên theo account và region; Azure có subscription, resource group và region; Google Cloud có organization, folder, project và region/zone. Các khái niệm này không hoàn toàn tương đương về quyền hạn hoặc vòng đời, vì vậy không nên ép chúng thành một cấu trúc vật lý duy nhất. Có thể ánh xạ vào các dimension chuẩn như cloud_account, cloud_project, region và zone, đồng thời giữ provider-native ID khi cần điều tra.

Một mô hình telemetry trung lập có thể dùng các labels:

| Label | Ý nghĩa | Ví dụ |
|---|---|---|
| cloud_provider | Nhà cung cấp | aws, azure, gcp |
| cloud_account | Account hoặc subscription đã chuẩn hóa | prod-commerce |
| cloud_project | Project hoặc resource grouping | checkout-prod |
| environment | Môi trường triển khai | production |
| region | Region phục vụ hoặc triển khai | ap-southeast-1 |
| zone | Availability zone | ap-southeast-1a |
| cluster | Cluster hoặc managed compute group | prod-asia-01 |
| namespace | Namespace logic | checkout |
| service | Dịch vụ sở hữu SLI/SLO | checkout |
| workload | Workload triển khai | checkout-api |
| resource_type | Loại tài nguyên | vm, database, volume |
| resource_id | ID tài nguyên nguồn | i-... hoặc resource URI |
| owner_team | Đội chịu trách nhiệm | payments |

Các tên trên là schema tham khảo. Hãy chọn quy ước thống nhất, lưu mapping giữa tên chuẩn và ID native, đồng thời xác định label nào bắt buộc trên từng loại metric.

## 3. Phân biệt phạm vi quản trị, phạm vi triển khai và phạm vi người dùng

Một tài nguyên có thể thuộc một account nhưng phục vụ nhiều dịch vụ; một service có thể chạy trên nhiều cluster và region; một request có thể đi qua gateway ở vùng này rồi xử lý tại vùng khác. Vì vậy, cần phân biệt ba loại phạm vi:

- **Administrative scope:** account, subscription, project, folder hoặc resource group. Dùng cho quyền, quota, billing và quản trị cloud.
- **Deployment scope:** region, zone, cluster, namespace, workload và resource instance. Dùng cho capacity, health và điều tra hạ tầng.
- **Service/user scope:** service, route group, tenant cohort hoặc region phục vụ người dùng. Dùng cho SLI, SLO và impact.

Không mặc định region của máy chủ chính là region mà người dùng cảm nhận. Nếu traffic được định tuyến qua CDN, global load balancer hoặc active-active service, cần dùng dimension phản ánh failure domain hoặc nơi request được phục vụ theo định nghĩa SLI.

Một alert tốt thường giữ cả service và một chiều phạm vi có thể hành động. Ví dụ service/region cho lỗi người dùng, cluster cho capacity, resource_id cho một volume cần xử lý riêng. Administrative scope có thể xuất hiện trong dashboard hoặc alert về quota, nhưng không nhất thiết phải có trên mọi page.

## 4. Chọn mức tổng hợp theo người sở hữu và hành động

Một cách chọn scope thực tế là tìm mức nhỏ nhất mà người nhận có thể hành động, nhưng vẫn đủ lớn để tránh nhiễu:

| Mức | Khi phù hợp | Ví dụ hành động |
|---|---|---|
| Organization | Sự cố quản trị hoặc tích hợp ảnh hưởng nhiều account | Kiểm tra quyền và trạng thái kết nối cloud |
| Account / Subscription / Project | Quota, billing, API access hoặc telemetry bị gián đoạn | Kiểm tra quota, IAM, budget hoặc integration |
| Region | Suy giảm dịch vụ hoặc capacity theo vùng | Chuyển traffic, kiểm tra dependency vùng |
| Zone | Failure domain độc lập có thể drain hoặc failover | Cordon, drain hoặc cân bằng workload |
| Cluster | Control plane, node pool hoặc capacity cluster | Scale node pool, kiểm tra scheduler |
| Service / Namespace | SLI/SLO và tác động của một dịch vụ | Rollback, scale workload hoặc xử lý dependency |
| Workload / Resource | Một instance, volume hoặc managed resource có lỗi riêng | Thay instance, tăng disk hoặc sửa cấu hình |

Nếu một region có 200 resource cùng phát CPU high vì cùng một workload tăng tải, cảnh báo theo từng resource có thể không giúp người trực quyết định nhanh hơn. Có thể page theo service/region và cung cấp top resource trong dashboard. Nếu một volume duy nhất sắp đầy và cần mở rộng đúng volume đó, cảnh báo theo resource hoặc volume group lại phù hợp.

Không có yêu cầu mọi metric phải được tổng hợp về service. Giữ dữ liệu chi tiết cho điều tra, nhưng chọn cấp alert theo hành động và ownership.

## 5. Tạo hợp đồng metadata và tagging

Tag cloud và labels telemetry là cơ sở để tổng hợp xuyên tài khoản. Nếu cùng một service được gắn tên checkout-api ở account này và checkout ở account khác, dashboard service-level có thể tách thành hai nhóm hoặc route không tìm được owner.

Nên xác định một hợp đồng metadata tối thiểu:

- service: mã dịch vụ logic ổn định.
- owner_team: mã đội chịu trách nhiệm.
- environment: production, staging, development.
- cost_center hoặc business_unit: nếu cần phân tích chi phí.
- region và zone: theo quy ước provider.
- managed_by hoặc platform: công cụ/đội quản lý tài nguyên.
- resource_type: loại tài nguyên chuẩn hóa.

Một registry hoặc inventory có thể ánh xạ native resource ID sang service, owner và environment. Khi cloud provider không hỗ trợ tag trên một số loại tài nguyên, có thể bổ sung mapping từ deployment metadata hoặc service catalog. Mapping cần có owner và thời điểm cập nhật.

Không dùng tag tự do do người dùng nhập trực tiếp làm label không kiểm soát. Giá trị không chuẩn, viết hoa/thường khác nhau hoặc tag thiếu làm tăng số nhóm và khiến alert routing không ổn định. Trước khi tổng hợp, hãy đo tỷ lệ tài nguyên có đủ metadata và tạo cảnh báo riêng cho resource chưa được phân loại.

## 6. Chọn phép tổng hợp đúng ý nghĩa metric

PromQL aggregation phải phản ánh ý nghĩa dữ liệu. Không có một phép tổng hợp mặc định phù hợp cho mọi cloud metric.

| Metric | Phép tổng hợp thường dùng | Câu hỏi |
|---|---|---|
| Request count / bytes counter | rate hoặc increase, sau đó sum | Tổng lưu lượng hoặc tốc độ |
| CPU usage cores | sum | Tổng số core đang tiêu thụ |
| CPU utilization ratio | max hoặc weighted average | Có hotspot hay mức sử dụng trung bình theo capacity? |
| Memory working set | sum | Tổng bộ nhớ đang dùng |
| Memory utilization ratio | max hoặc weighted average | Có resource nào sát giới hạn? |
| Disk free bytes | min | Resource nào còn ít dung lượng nhất? |
| Disk used bytes | sum | Tổng dung lượng đã dùng |
| Queue age | max | Công việc cũ nhất đã chờ bao lâu? |
| Error ratio | sum(errors) / sum(requests) | Tỷ lệ lỗi có trọng số theo request |
| Histogram latency | sum bucket theo chiều cần giữ, giữ le, rồi histogram_quantile | Percentile của toàn nhóm |
| Cloud cost | sum theo currency và billing dimension thống nhất | Tổng chi phí trong kỳ |

Với counter, áp dụng rate hoặc increase trước khi cộng. Với ratio, tổng hợp tử số và mẫu số riêng rồi mới chia. Với histogram, giữ label le đến khi tính quantile. Với gauge, quyết định sum, avg, min hoặc max dựa trên câu hỏi và đơn vị đo.

Một giá trị trung bình có thể che mất hotspot. Một giá trị max có thể phản ánh một instance lỗi nhưng không cho biết toàn dịch vụ đang chịu ảnh hưởng bao nhiêu. Dashboard thường cần cả góc nhìn tổng và góc nhìn cực trị.

## 7. Tổng hợp CPU theo service và region

Giả sử pipeline chuẩn hóa xuất hai gauge:

- cloud_resource_cpu_usage_cores: số CPU core đang sử dụng trên từng resource.
- cloud_resource_cpu_capacity_cores: tổng capacity CPU core của resource đó.

Mức sử dụng CPU có trọng số theo capacity ở cấp service/region:

~~~promql
sum by (service, region) (
  cloud_resource_cpu_usage_cores{
    environment="production"
  }
)
/
clamp_min(
  sum by (service, region) (
    cloud_resource_cpu_capacity_cores{
      environment="production"
    }
  ),
  0.001
)
~~~

Phép chia này tính tổng core đang dùng chia tổng core capacity, nên resource lớn có trọng số tương ứng. Nó khác với avg đơn giản của CPU utilization ratio trên từng instance, vốn cho instance 2 vCPU và 64 vCPU trọng số ngang nhau.

Để tìm hotspot, dùng max:

~~~promql
max by (service, region) (
  cloud_resource_cpu_utilization_ratio{
    environment="production"
  }
)
~~~

Có thể hiển thị cả weighted utilization và max utilization. Nếu weighted utilization thấp nhưng max rất cao, một số resource có thể bị mất cân bằng tải. Nếu cả hai cùng cao, toàn nhóm có thể thiếu capacity.

Các metric names trên là tên chuẩn hóa minh họa, không phải tên mặc định của mọi integration Grafana Cloud hoặc cloud provider. Hãy kiểm tra metric thực tế trong data source trước khi dùng truy vấn.

## 8. Tổng hợp memory và storage

Với memory, có thể tính tỷ lệ sử dụng theo service/region từ tổng working set và tổng capacity:

~~~promql
sum by (service, region) (
  cloud_resource_memory_working_set_bytes{
    environment="production"
  }
)
/
clamp_min(
  sum by (service, region) (
    cloud_resource_memory_capacity_bytes{
      environment="production"
    }
  ),
  1
)
~~~

Đây là tỷ lệ theo capacity tổng. Để phát hiện resource gần cạn memory, dùng max utilization:

~~~promql
max by (service, region) (
  cloud_resource_memory_utilization_ratio{
    environment="production"
  }
)
~~~

Đối với storage, tổng dung lượng đã dùng và lượng free nhỏ nhất trả lời hai câu hỏi khác nhau:

~~~promql
sum by (service, region) (
  cloud_resource_disk_used_bytes{
    environment="production"
  }
)
~~~

~~~promql
min by (service, region) (
  cloud_resource_disk_free_bytes{
    environment="production"
  }
)
~~~

Tổng disk used có thể hữu ích cho capacity planning hoặc cost allocation; min disk free giúp tìm volume nguy hiểm nhất. Nếu mỗi volume có kích thước rất khác nhau, tỷ lệ sử dụng theo từng volume có thể hữu ích hơn số byte free. Khi cảnh báo cần người trực mở rộng một volume cụ thể, giữ resource_id hoặc volume_id trong alert; khi chỉ cần cảnh báo service đang thiếu storage capacity, tổng hợp theo service/region và cung cấp danh sách volume trong dashboard.

## 9. Tổng hợp network và request metrics

Network bytes thường là counter. Tính tốc độ trước rồi mới cộng theo service và region:

~~~promql
sum by (service, region) (
  rate(cloud_network_transmit_bytes_total{
    environment="production"
  }[5m])
)
~~~

Nếu muốn xem traffic theo zone, giữ zone trong phép tổng hợp. Không giữ resource_id trong alert cấp service nếu mỗi interface hoặc instance không cần một page riêng.

Đối với request, có thể tính error ratio theo service/region:

~~~promql
sum by (service, region) (
  rate(service_requests_total{
    environment="production",
    outcome="bad"
  }[5m])
)
/
clamp_min(
  sum by (service, region) (
    rate(service_requests_total{
      environment="production",
      outcome=~"good|bad"
    }[5m])
  ),
  0.000001
)
~~~

Đây là SLI ở cấp service/region, có trọng số theo lượng request. Không lấy trung bình các error ratio của từng pod hoặc từng zone nếu muốn tính tỷ lệ chung; hãy cộng số lỗi và tổng request trước khi chia.

Nếu service có route_group với SLO khác nhau, có thể giữ route_group trong cả tử số và mẫu số. Nếu mục tiêu là SLO toàn dịch vụ, bỏ route_group khỏi cả hai vế. Scope phải nhất quán giữa numerator và denominator.

## 10. Giữ label histogram khi tính latency

Cloud managed services và ứng dụng có thể cung cấp histogram latency. Khi tổng hợp histogram giữa nhiều instance, giữ label le cho tới khi gọi histogram_quantile:

~~~promql
histogram_quantile(
  0.95,
  sum by (service, region, le) (
    rate(service_request_duration_seconds_bucket{
      environment="production"
    }[5m])
  )
)
~~~

Nếu muốn p95 theo service trên mọi region, bỏ region khỏi cả sum by và kết quả. Nếu cần phát hiện một region suy giảm trong khi các region khác khỏe, giữ region. Không lấy trung bình p95 của từng instance để tạo p95 toàn nhóm; phải cộng bucket trước rồi tính quantile.

Kiểm tra bucket boundaries có đủ độ phân giải quanh ngưỡng SLO hay không. Histogram có bucket quá thưa có thể làm percentile ước lượng kém chính xác. Với metric summary không thể cộng bucket, cần hiểu giới hạn trước khi tổng hợp cross-resource.

## 11. Chọn scope cho alert và dashboard khác nhau

Dashboard có thể cần nhiều mức drill-down, còn alert cần ít chiều hơn và có hành động rõ ràng.

| Mục đích | Scope phù hợp | Chiều nên giữ |
|---|---|---|
| SLO availability của sản phẩm | Service | service, environment |
| SLO theo vùng | Service/region | service, region, environment |
| Capacity của node pool | Cluster/node pool | cluster, node_pool, region |
| Volume sắp đầy | Resource/volume | service, region, volume_id |
| Cloud API quota | Account/project/service API | cloud_account, cloud_project, api |
| Cloud integration mất dữ liệu | Account/region/integration | cloud_provider, cloud_account, integration |
| Chi phí theo owner | Account/service/cost center | cloud_account, service, owner_team, currency |
| Điều tra một instance nóng | Resource | resource_id, resource_type, cluster |

Một dashboard có thể hiển thị bảng top resource theo CPU hoặc disk để drill-down. Alert page nên tạo ở cấp service/region nếu người trực xử lý toàn nhóm; chỉ giữ resource_id nếu cần hành động riêng lên resource đó.

Không dùng một rule page cho từng resource rồi hy vọng Alertmanager grouping sẽ tự giải quyết mọi vấn đề. Grouping chỉ gom notification; nó không giảm số series mà Prometheus phải lưu và đánh giá, cũng không sửa một metric schema có cardinality quá lớn.

## 12. Quản lý cardinality khi theo dõi nhiều tài nguyên

Cardinality tăng theo số tổ hợp label. Một metric có 10.000 resource_id, 8 region, 5 environment và nhiều dimension khác có thể tạo ra lượng series rất lớn. Thêm label có giá trị không ổn định như request_id hoặc container_id có thể làm cardinality tăng nhanh theo thời gian.

Các nguyên tắc:

- Không đưa user ID, request ID, email, URL động hoặc token vào labels metric.
- Dùng service và workload ổn định thay cho tên instance ngẫu nhiên khi mục tiêu là alert cấp dịch vụ.
- Giữ resource_id trong metric chi tiết nếu cần điều tra, nhưng không mặc định giữ trong recording rule và alert output.
- Giới hạn route_group, owner_team và environment vào vocabulary có kiểm soát.
- Đưa dữ liệu có cardinality cao sang logs/traces hoặc inventory lookup.
- Theo dõi active series, series churn và chi phí ingest.
- Review label mới trước khi triển khai toàn bộ cloud account.

Một chiến lược hữu ích là hai tầng dữ liệu: raw/high-detail telemetry cho điều tra trong retention và sampling policy phù hợp; recording rules hoặc derived metrics ở cấp service/region cho dashboard và alert thường xuyên. Không xóa chi tiết cần thiết nếu đội vẫn cần truy nguyên resource cụ thể; hãy quản lý nó theo mục đích và giới hạn lưu trữ.

## 13. Chuẩn hóa nhiều cloud provider mà vẫn giữ nguồn gốc

Một hệ thống có thể kết hợp AWS, Azure, Google Cloud và Kubernetes. Tên metric, đơn vị, chu kỳ lấy mẫu và semantics của provider có thể khác nhau. Trước khi tổng hợp xuyên provider, cần chuẩn hóa:

- Tên metric và ý nghĩa đo.
- Đơn vị: bytes, seconds, ratio, cores hoặc currency.
- Loại metric: counter, gauge, histogram hoặc cumulative distribution.
- Resource type và identifier.
- Region/zone mapping.
- Environment, service và owner mapping.
- Timestamp, scrape interval và độ trễ dữ liệu.
- Giá trị missing, stale hoặc delayed.

Không cộng trực tiếp metric có đơn vị khác nhau. Không so sánh CPU percentage nếu một provider tính theo host capacity và provider khác theo container limit mà chưa chuẩn hóa semantics. Giữ cloud_provider và native_resource_id để truy ngược nguồn khi cần.

Một lớp normalization có thể tạo metric chuẩn hóa, nhưng không nên xóa label provider. Khi một alert service-level được tạo từ nhiều cloud, người trực cần biết nhóm resource nào thuộc provider nào nếu hành động khắc phục khác nhau.

## 14. Xử lý chu kỳ lấy mẫu và dữ liệu thiếu

Cloud provider metrics có thể được thu thập qua API với chu kỳ khác Prometheus scrape. Một số integration cập nhật mỗi phút, một số metric billing chỉ cập nhật theo lô hoặc có độ trễ dài hơn. Nếu tổng hợp các chuỗi có độ mới khác nhau, dashboard có thể tạo cảm giác rằng toàn bộ tài nguyên đang cùng thời điểm.

Trước khi viết alert:

- Xác nhận timestamp và update interval của metric.
- Chọn cửa sổ rate phù hợp với tần suất thu thập.
- Phân biệt zero thực với missing data.
- Theo dõi stale series và lỗi API/scrape.
- Không coi không có series là utilization bằng 0.
- Dùng inventory hoặc expected-resource metric để phát hiện tài nguyên biến mất.
- Ghi rõ dữ liệu cost/billing là delayed và không dùng làm tín hiệu availability tức thời.

Ví dụ, một resource không gửi CPU metric có thể đã bị xóa, mất quyền truy cập API hoặc integration ngừng hoạt động. Alert CPU tổng hợp có thể giảm xuống vì resource biến mất khỏi phép cộng. Vì vậy, cần một tín hiệu độc lập theo dõi inventory/coverage và số resource dự kiến.

## 15. Tách cảnh báo tài nguyên khỏi cảnh báo tác động người dùng

CPU cao không tự động đồng nghĩa người dùng bị ảnh hưởng. Một workload có thể dùng 90% CPU nhưng vẫn đáp ứng SLO; ngược lại, một dịch vụ có error ratio tăng do dependency ngoài cloud dù CPU rất thấp.

Nên thiết kế hai lớp tín hiệu:

- **Resource health:** CPU, memory, disk, network, quota, throttling và trạng thái instance. Chúng giúp phát hiện nguy cơ hoặc hướng điều tra.
- **User/service impact:** availability, error ratio, latency, throughput, queue delay và SLO burn rate. Chúng cho biết dịch vụ có đang không đáp ứng mục tiêu người dùng không.

Có thể dùng resource alert làm warning hoặc diagnostic và dùng SLO/user-impact alert để quyết định page. Tuy nhiên, một số resource event có thể cần page độc lập, ví dụ disk sắp đầy trên database quan trọng hoặc quota sắp cạn trước một đợt tải dự kiến. Quyết định severity cần dựa trên hậu quả và thời gian còn lại để hành động, không chỉ ngưỡng phần trăm.

## 16. Recording rules cho các cấp tổng hợp

Recording rules có thể chuẩn hóa các phép tính dùng chung. Ví dụ, ghi lại CPU usage và capacity ở cấp service/region:

~~~yaml
groups:
  - name: cloud-service-capacity
    interval: 1m
    rules:
      - record: service_region:cloud_cpu_usage_cores:sum
        expr: |
          sum by (service, region) (
            cloud_resource_cpu_usage_cores{
              environment="production"
            }
          )

      - record: service_region:cloud_cpu_capacity_cores:sum
        expr: |
          sum by (service, region) (
            cloud_resource_cpu_capacity_cores{
              environment="production"
            }
          )

      - record: service_region:cloud_cpu_utilization:ratio
        expr: |
          service_region:cloud_cpu_usage_cores:sum
          /
          clamp_min(
            service_region:cloud_cpu_capacity_cores:sum,
            0.001
          )
~~~

Metric names ở ví dụ là tên chuẩn hóa tự định nghĩa. Hãy bảo đảm recording rule name và label set thống nhất với convention của repository. Nếu service/region có thể không tồn tại ở một vế, cần kiểm tra vector matching và missing data thay vì để ratio biến mất mà không có tín hiệu.

Có thể tạo thêm recording rule cấp cluster hoặc workload nếu dashboard/alert thực sự dùng. Không tạo mọi tổ hợp account × region × cluster × namespace × resource chỉ để dự phòng; số series và chi phí query có thể tăng đáng kể.

Khi đổi schema label, cập nhật recording rules và alert rules theo trình tự tương thích. Một rule tổng hợp bỏ region không thể khôi phục region ở bước alert phía sau.

## 17. Chọn cấp cảnh báo và grouping trong Alertmanager

Scope của alert instance và group_by của Alertmanager là hai quyết định riêng. PromQL hoặc rule labels quyết định alert instance có những label nào; Alertmanager dùng group_by để gom các alert thành notification group.

Ví dụ alert service/region:

~~~yaml
groups:
  - name: cloud-service-alerts
    rules:
      - alert: CloudServiceCpuSaturation
        expr: service_region:cloud_cpu_utilization:ratio > 0.9
        for: 10m
        labels:
          severity: warning
          team: platform
        annotations:
          summary: "CPU capacity cao tại {{ $labels.service }} / {{ $labels.region }}"
          description: "CPU usage vượt 90% liên tục 10 phút; kiểm tra workload và capacity theo region."
~~~

Alertmanager có thể gom theo:

~~~yaml
route:
  receiver: platform-oncall
  group_by: ["alertname", "service", "region"]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
~~~

Nếu rule đã tổng hợp theo service/region, mỗi alert instance đã đại diện cho một cặp service/region. Grouping có thể gom các alert cùng loại trong cùng scope. Nếu bỏ region khỏi group_by, notification có thể chứa nhiều vùng; template cần liệt kê từng alert member thay vì giả định region là label chung.

Không đưa resource_id vào group_by trừ khi mỗi resource cần một notification độc lập. Nếu resource-level detail chỉ để điều tra, giữ nó trong dashboard hoặc annotations có kiểm soát.

## 18. Quản lý cost và usage theo scope

Dữ liệu billing/cloud cost thường được phân tích theo account, project, service, region, owner_team và cost_center. Tổng chi phí có thể cộng theo thời gian và dimension nếu currency và quy tắc phân bổ nhất quán.

Ví dụ metric cost chuẩn hóa:

~~~promql
sum by (cloud_account, service, region, currency) (
  cloud_cost_amount{
    billing_period="current"
  }
)
~~~

Tên metric và label billing_period ở đây là schema minh họa. Dữ liệu chi phí có thể được cập nhật trễ, điều chỉnh hồi tố hoặc phân bổ sau khi kỳ sử dụng kết thúc. Không dùng metric cost trễ để thay thế alert availability hoặc capacity gần thời gian thực.

Trước khi cộng cost xuyên account/provider, chuẩn hóa currency hoặc giữ currency trong group. Không cộng USD với EUR thành một tổng số có ý nghĩa. Phân biệt cost trực tiếp của resource với shared cost được phân bổ cho service; ghi rõ phương pháp phân bổ và độ tin cậy của tag.

Cost anomaly có thể được cảnh báo ở cấp account/project/cost_center; resource utilization nên được cảnh báo ở cấp deployment/service/resource tùy hành động. Hai loại tín hiệu có thể liên kết trong dashboard nhưng không nên trộn đơn vị.

## 19. Ví dụ chọn scope qua một tình huống multi-region

Giả sử checkout chạy ở hai region, mỗi region có ba cluster. Một database managed service được dùng chung bởi các workload trong cùng region.

Các quyết định có thể là:

| Tín hiệu | Scope | Vì sao |
|---|---|---|
| Error ratio của checkout | service/region | Phát hiện người dùng tại một vùng bị ảnh hưởng |
| p95 latency checkout | service/region/route_group nếu SLO theo luồng | Phân biệt thanh toán với luồng đọc |
| CPU node pool | cluster/node_pool | Đội nền tảng có thể scale hoặc cân bằng workload |
| Disk free database | database resource/volume | Cần xử lý đúng resource |
| API quota provider | account/project/API | Quota thuộc phạm vi quản trị |
| Cloud cost | account/service/cost_center | Phục vụ phân bổ chi phí |
| Missing cloud metrics | account/region/integration | Phát hiện mất quyền hoặc ngừng thu thập |

Nếu region A có lỗi database, error ratio checkout tại region A sẽ tăng trong khi region B vẫn khỏe. Alert service/region giúp định tuyến đúng đội và hỗ trợ failover. Alert resource-level database cung cấp bằng chứng để điều tra. Alert account-level không nên thay thế hai tín hiệu đó nếu account chứa nhiều dịch vụ độc lập.

## 20. Kiểm thử scope và phép tổng hợp

Trước khi triển khai, tạo test cases cho cả dữ liệu bình thường và tình huống biên:

| Kịch bản | Kết quả mong đợi |
|---|---|
| Một resource CPU cao, các resource khác thấp | Max utilization phát hiện hotspot; weighted average phản ánh tải chung |
| Một region lỗi, region khác khỏe | Service/region alert chỉ phát ở vùng lỗi |
| Hai provider dùng đơn vị khác nhau | Không cộng trước khi chuẩn hóa đơn vị |
| Resource biến mất khỏi inventory | Missing-resource/telemetry check phát hiện, tổng không âm thầm giảm |
| Một label service thiếu | Alert đi vào metadata fallback hoặc được phát hiện bởi data-quality check |
| Traffic thấp hoặc bằng không | Ratio không bị diễn giải sai thành khỏe mạnh |
| Histogram nhiều instance | Bucket được cộng trước khi tính quantile, giữ le |
| Cost có currency khác nhau | Không cộng chung nếu chưa quy đổi |
| Thêm resource_id vào rule | Đánh giá cardinality và số alert instance trước rollout |
| Một resource thuộc nhiều service mapping | Ownership được xác định rõ, không đếm trùng ngoài ý muốn |

Có thể dùng promtool check rules và promtool test rules để xác minh biểu thức trong Prometheus. Dùng Grafana Explore để xem labels và sample thực tế; dashboard nên cho phép drill-down từ service/region xuống cluster/resource. Kiểm thử cả alert firing, resolved, missing data và route tới đúng owner.

Đừng chỉ so sánh giá trị cuối cùng. Kiểm tra cả label set của kết quả; một CPU ratio đúng nhưng thiếu region vẫn có thể làm cảnh báo không thể hành động.

## 21. Quy trình chọn phạm vi và mức tổng hợp

Một quy trình lặp lại được cho mỗi metric hoặc alert:

1. Viết câu hỏi vận hành và hành động cần thực hiện.
2. Xác định service owner và failure domain.
3. Chọn administrative, deployment hoặc user scope phù hợp.
4. Xác nhận metric type, đơn vị và chu kỳ lấy mẫu.
5. Chuẩn hóa cloud provider, account, project, region và owner metadata.
6. Chọn phép tổng hợp đúng: sum, max, min, weighted ratio hoặc histogram quantile.
7. Giữ cùng tập label ở numerator/denominator và giữ le với histogram.
8. Chọn mức alert thấp nhất có thể hành động mà không tạo nhiễu.
9. Kiểm soát cardinality và tách metric chi tiết khỏi derived metrics.
10. Kiểm tra missing telemetry và inventory coverage.
11. Xác nhận grouping, routing và dashboard drill-down.
12. Kiểm thử multi-region, multi-account và multi-provider trước rollout.

Ghi lại lý do chọn scope và phép tổng hợp. Khi service chuyển region, thêm account hoặc thay đổi owner, review lại schema và recording rules để bảo đảm kết quả vẫn phản ánh đúng topology mới.

## 22. Checklist review dashboard và alert cloud

**Phạm vi và ownership**

- Scope có gắn với hành động và owner cụ thể?
- Phân biệt account/project, region/zone, cluster/workload và service/user impact?
- Service, owner_team, environment và region có vocabulary ổn định?
- Có inventory để phát hiện resource thiếu tag hoặc biến mất?

**Phép tổng hợp**

- Counter đã rate/increase trước khi sum?
- Ratio được tính từ tổng tử số và mẫu số?
- Gauge dùng sum/avg/min/max đúng ý nghĩa?
- CPU/memory utilization có cần weighted average?
- Histogram giữ le trước khi tính quantile?
- Cost đã chuẩn hóa currency và billing period?

**Cardinality và dữ liệu**

- Có label high-cardinality không cần thiết?
- Resource ID chỉ được giữ khi cần hành động/điều tra?
- Chu kỳ lấy mẫu và độ trễ cloud metrics đã được hiểu?
- Missing series được phân biệt với zero?
- Metric names và units giữa provider đã chuẩn hóa?

**Alert và dashboard**

- Alert page ở cấp người dùng/service hay resource thực sự cần xử lý riêng?
- Region/cluster được giữ khi cần phân vùng?
- Grouping không làm mất ngữ cảnh?
- Dashboard có drill-down từ service tới resource?
- Đã test firing, resolved, missing data và route?

Chọn phạm vi tài nguyên và mức tổng hợp là quyết định về ngữ nghĩa vận hành, không chỉ là thao tác thêm hoặc bỏ label. Khi scope phản ánh đúng owner và failure domain, phép tổng hợp giữ đúng ý nghĩa metric, metadata cloud được chuẩn hóa và cardinality được kiểm soát, Grafana Cloud có thể cung cấp cả góc nhìn service-level để bảo vệ SLO lẫn chi tiết resource-level để điều tra. Người trực nhận được cảnh báo ở mức có thể hành động và vẫn có đường đi tới dữ liệu nguồn khi cần tìm nguyên nhân.
