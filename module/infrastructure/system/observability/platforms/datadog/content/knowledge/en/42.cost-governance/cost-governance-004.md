# Metrics without Limits và tag indexing của custom metrics

Một custom metric có thể cần nhiều tags để mô tả dữ liệu, nhưng không phải tag nào cũng cần được truy vấn thường xuyên. Các giá trị như host hoặc pod thay đổi liên tục có thể tạo nhiều tổ hợp series, trong khi câu hỏi vận hành chỉ cần service, môi trường và region.

Metrics without Limits™ cho phép lựa chọn những tag keys còn queryable trong Datadog, tách indexing khỏi ingestion. Quyết định này cần được xem là thay đổi khả năng điều tra, không chỉ là một thao tác giảm volume.

Bài học dùng metric giả `learning.checkout.requests` để thiết kế cấu hình, ước lượng tác động và kiểm chứng query. Các con số là dữ liệu học tập; các ví dụ API không thực hiện thay đổi trên một tài khoản thật.

## 1. Ingested tags và queryable tags khác nhau

Datadog mô tả Metrics without Limits là cơ chế tách custom metric ingestion khỏi indexing, với hai lựa chọn Include tags và Exclude tags. Tags không được index không còn queryable theo cấu hình, trong khi dữ liệu vẫn được ingest. [Metrics without Limits](https://docs.datadoghq.com/metrics/metrics-without-limits/).

Một mô hình:

```text
Ứng dụng/Agent gửi metric cùng tags
→ Datadog ingest dữ liệu
→ tag configuration quyết định các chiều queryable
→ dashboard, monitor, notebook và API sử dụng các chiều đó
```

| Khái niệm | Ý nghĩa |
| --- | --- |
| Submitted tags | Tags nguồn gửi cùng metric |
| Ingested volume | Volume ghi nhận ở ingestion theo model |
| Queryable tags | Keys/chiều còn sử dụng được khi query |
| Indexed volume | Volume còn queryable theo model |
| Tag configuration | Mode Include/Exclude và các thuộc tính liên quan |

Không dùng “indexed giảm” để suy “ingested đã giảm cùng tỷ lệ”.

Nếu mục tiêu là ngừng truyền một trường ra khỏi ứng dụng, cần xử lý tại nguồn hoặc đường thu thập phù hợp. Tag indexing sau ingestion không thay thế việc đó.

## 2. Tag key khác tag value và query filter

Ví dụ tập tags:

```text
env:learning
service:checkout
region:ap
version:lab-1
host:node-a
pod_name:checkout-abc
```

Tag configuration chọn keys như:

```text
env
service
region
version
```

chứ không phải chọn một giá trị `env:learning`. API định nghĩa danh sách tag keys và mode xử lý chúng. [Create a Tag Configuration](https://docs.datadoghq.com/api/latest/metrics/create-a-tag-configuration/).

Phân biệt:

| Việc | Ví dụ |
| --- | --- |
| Chọn key được query | Giữ `region` |
| Lọc dữ liệu của một query | `region:ap` |
| Giới hạn quyền đọc | Policy áp dụng cho danh tính/phạm vi |

Giữ `env` không có nghĩa chỉ giữ môi trường learning. Bỏ `customer_id` khỏi indexing cũng không chứng minh trường đó chưa được gửi vào Datadog.

Không dùng cấu hình cost/indexing làm ranh giới bảo mật. Quyền đọc và loại bỏ dữ liệu nhạy cảm cần cơ chế riêng phù hợp.

## 3. Nhiều tổ hợp không có nghĩa nhiều metric names

Trong Timeseries/cardinality pricing, custom metric được nhận diện từ tên và tổ hợp tag values, gồm host tag theo định nghĩa billing. Đếm tên metric chưa đủ. [Custom Metrics Billing](https://docs.datadoghq.com/account_management/billing/custom_metrics/).

Giả sử metric mẫu có các tổ hợp sau trong một cửa sổ:

| Region | Version | Host | Pod |
| --- | --- | --- | --- |
| ap | lab-1 | n1 | p1 |
| ap | lab-1 | n2 | p2 |
| ap | lab-2 | n3 | p3 |
| ap | lab-2 | n4 | p4 |
| eu | lab-1 | n5 | p5 |
| eu | lab-1 | n6 | p6 |
| eu | lab-2 | n7 | p7 |
| eu | lab-2 | n8 | p8 |

Tất cả cùng `env:learning` và `service:checkout`.

Xét phép chiếu trên các keys:

```text
env, service, region, version, host, pod_name:
8 tổ hợp trong ví dụ.

env, service, region, version:
4 tổ hợp.

env, service, region:
2 tổ hợp.
```

Đây là ví dụ về chiều dữ liệu, không phải billable quantity cuối kỳ hoặc cam kết estimator luôn trả đúng các con số đó.

Giữ version có thể đáng giá để điều tra canary hoặc deploy. Mục tiêu là giữ độ chi tiết cần thiết cho quyết định, không chỉ đạt số tổ hợp thấp nhất.

## 4. Bỏ một key không luôn giảm cardinality

Trong bảng trên, host và pod đều phân biệt các dòng. Nếu chỉ bỏ host nhưng giữ một pod khác nhau cho mỗi dòng, độ chi tiết có thể vẫn tương tự.

Không tính “bỏ một trong sáu tags nên giảm một phần sáu”. Cần xem:

- Các tags có tương quan không?
- Key khác có còn phân biệt cùng các dòng không?
- Những tổ hợp nào thực sự xuất hiện?
- Cửa sổ có chứa deploy hoặc workload khác không?
- Metric type và cấu hình liên quan có gì đặc thù?

Tài liệu billing cũng giải thích thêm một tag không luôn làm tăng số custom metrics nếu tag đó không tăng mức chi tiết đã có. [Tag Cardinality Examples](https://docs.datadoghq.com/account_management/billing/custom_metrics/#counting-custom-metrics).

Giữ nhãn của các loại số rõ ràng:

```text
Tổ hợp quan sát được
Ước lượng của cấu hình đề xuất
Usage sau thay đổi
Billable quantity của kỳ
```

Không lấy một ước lượng cardinality ngắn hạn làm hóa đơn dự báo chắc chắn.

## 5. Include và Exclude phản ứng khác nhau với key mới

API biểu diễn mode bằng `exclude_tags_mode`:

| Mode | Giá trị | Hành vi |
| --- | --- | --- |
| Include/allowlist | `false` | Giữ keys trong danh sách, keys khác không queryable |
| Exclude/blocklist | `true` | Loại keys trong danh sách, giữ các submitted keys còn lại |

Đây là ngữ nghĩa cấu hình. [Update a Tag Configuration](https://docs.datadoghq.com/api/latest/metrics/update-a-tag-configuration/).

Hai đề xuất:

```text
A — Include:
env, service, region, version

B — Exclude:
host, pod_name
```

Với tập keys hiện tại chúng có thể tương tự, nhưng khác khi ứng dụng gửi một key mới:

| Key mới | Include bốn keys | Exclude chỉ host/pod |
| --- | --- | --- |
| request_id | Không tự được đưa vào tập queryable | Có thể còn queryable theo mode |
| deployment_ring | Cần xem lại nếu muốn giữ | Có thể được giữ theo mode |

Allowlist giúp định nghĩa tập chiều chủ động. Blocklist phù hợp khi muốn loại một số chiều đã biết, đồng thời cần quản lý tags mới.

Không đổi mode mà giữ nguyên danh sách rồi mong kết quả không đổi. Cùng một danh sách có thể mang ý nghĩa ngược nhau.

## 6. Xác định câu hỏi trước khi chọn tags

Đội checkout trong ví dụ cần:

```text
So sánh request volume theo environment.
Định vị region thay đổi tải.
Đối chiếu phiên bản deploy.
Duy trì monitor tổng hợp theo service.
```

Lập bảng:

| Key | Nhu cầu | Đề xuất |
| --- | --- | --- |
| env | Tách môi trường | Giữ |
| service | Phạm vi service | Giữ |
| region | Điều tra khu vực | Giữ |
| version | Điều tra deploy/canary | Giữ |
| host | Chưa thấy nhu cầu với metric ứng dụng mẫu | Xác minh assets trước khi bỏ |
| pod_name | Nhiều giá trị ngắn hạn | Xác minh trước khi bỏ |
| request_id | Không phục vụ tổng hợp mẫu | Xem thiết kế tại nguồn nếu có |

Đây là quyết định cho metric cụ thể. Với metric hạ tầng hoặc phát hiện instance riêng, host có thể là chiều thiết yếu.

Một tag ít dùng trong tuần bình thường có thể cần cho sự cố hiếm. Ghi rõ nhu cầu đó trước khi loại.

Không áp cùng allowlist cho mọi metric chỉ vì chúng nằm trong một organization.

## 7. Kiểm kê assets và consumers

Metrics Catalog cung cấp metadata, tags, related assets và query activity. Metric có thể được dùng trong asset dù chưa được query gần đây. [Metrics Catalog](https://docs.datadoghq.com/metrics/catalog/).

Kiểm tra:

| Nơi dùng | Cần tìm |
| --- | --- |
| Dashboard | Filter, template variables, group-by |
| Monitor | Scope, nhóm đánh giá và thông báo |
| Notebook | Query phục vụ điều tra |
| SLO | Phạm vi và cách tính |
| API/automation | Query ở consumer ngoài giao diện |
| Runbook | Chiều dữ liệu cần cho tình huống hiếm |

Phiếu dependency:

```text
Metric:
Asset/consumer:
Keys dùng trong filter:
Keys dùng trong grouping:
Mục đích:
Owner:
Có thể đổi query không:
Kết quả đối chiếu:
```

Đừng chỉ tìm `by {host}`. Query có thể lọc `host:node-a` mà không group theo host. Cả hai cần xem xét.

Kết hợp thông tin sản phẩm với cấu hình/code và owner trong phạm vi được giao. Một danh sách asset quen thuộc không đảm bảo đã nhận diện mọi API consumer.

## 8. Query activity là đầu mối để hỏi tiếp

Giao diện MWL gợi ý tags từ hoạt động query gần đây và các assets. Tài liệu khuyến khích giữ cả tags có trong assets dù chưa được query tích cực. [Choosing Tags](https://docs.datadoghq.com/metrics/metrics-without-limits/#configuration-of-tags-for-a-single-metric).

Không có query trong cửa sổ có thể nghĩa là:

- Tag đã hết giá trị.
- Chỉ dùng khi có sự cố hiếm.
- Dùng trong công việc định kỳ dài hơn cửa sổ.
- Metric/tag mới, chưa đủ lịch sử.
- Lần kiểm kê chưa tìm được consumer.

Hỏi “chiều này giúp quyết định gì?” thay cho “không thấy query nên bỏ”.

```text
Tag:
Cửa sổ query activity:
Assets liên quan:
Nhu cầu hiếm:
Owner:
Quyết định:
Ngày xem lại:
```

Thiếu owner là vấn đề cần xử lý, không phải bằng chứng dữ liệu không cần.

## 9. MWL khác sửa nguồn và đổi query

| Biện pháp | Bước thay đổi |
| --- | --- |
| Ngừng gửi tag từ ứng dụng | Trước ingestion |
| Agent aggregation/filtering theo khả năng | Trước gửi tới Datadog |
| Metrics without Limits | Indexing/queryability |
| Query không group theo tag | Một góc nhìn |
| Access policy | Quyền đọc theo danh tính/phạm vi |

Một graph có ít đường hơn không chứng minh indexed usage đã giảm. Tag vẫn có thể đang được index dù query không dùng nó.

Nếu muốn giảm ingested volume, xem meter và đường nguồn tương ứng. Nếu tag nhạy cảm, xử lý việc gửi trước khi nó đến ingestion.

Metrics Catalog phân biệt các khả năng quản lý tại Agent và tag indexing; kiểm tra trạng thái hỗ trợ của đúng cơ chế định dùng. [Metric Management Options](https://docs.datadoghq.com/metrics/catalog/).

Đừng sửa nguồn và indexing cùng lúc khi mục đích là đo tác động riêng của MWL, trừ khi công việc đã có thiết kế đối chiếu rõ.

## 10. Xác nhận billing model

### Timeseries/cardinality

Tài liệu cardinality-based phân biệt ingested và indexed custom metrics; chỉ các metrics được cấu hình MWL góp vào ingested custom metrics volume theo quy tắc model đó. [Custom Metrics Billing](https://docs.datadoghq.com/account_management/billing/custom_metrics/).

Indexed giảm chưa đủ để kết luận tổng phí giảm cùng tỷ lệ. Cần xem cả các thành phần usage, allowances và commitment.

### Metric Name

Metric Name pricing có các SKUs liên quan tên metric, indexed points và ingested points. Mọi datapoints gửi vào góp vào ingested volume theo model, không chỉ metric có MWL. [Metric Name Pricing](https://docs.datadoghq.com/account_management/billing/metric_name_pricing/).

Phiếu cần ghi:

```text
Model/hợp đồng:
Đơn vị ingested:
Đơn vị indexed:
Allowances/commitments liên quan:
Nguồn estimated usage:
Nguồn billable usage:
```

Không dùng câu “tần suất points không ảnh hưởng billing” cho mọi tổ chức. Cũng không hứa tiết kiệm một tỷ lệ tiền từ một tỷ lệ giảm cardinality khi model khác.

## 11. Baseline phải có đơn vị và cửa sổ

Một field tên `indexed_volume` chưa đủ cho biết đơn vị. API metric volumes mô tả ý nghĩa volume theo pricing model; cần đọc schema cùng nguồn tài khoản. [Metric Volumes API](https://docs.datadoghq.com/api/latest/metrics/list-all-metrics-with-volumes-and-query-activity/).

Giữ các trường:

| Trường | Nội dung |
| --- | --- |
| Metric/type | Đúng tên và loại hiện có |
| Organization/site | Đúng phạm vi |
| Configuration | Mode và keys hiện tại |
| Ingested volume | Quantity, unit, window |
| Indexed volume | Quantity, unit, window |
| Workload | Tải/deploy có ảnh hưởng |
| Dependencies | Các nhu cầu đã xác minh |
| Capture time | Thời điểm lấy số liệu |

Không so indexed của giờ ít tải với ingested của giờ cao tải rồi gán chênh lệch cho MWL.

`null`, thiếu dữ liệu và số 0 khác nhau. Không thay mọi trường hợp không đọc được thành “không có usage”.

Khi đối chiếu trước/sau, giữ loại nguồn và các cửa sổ đủ tương đồng để hiểu tác động.


## 12. Dùng estimator cho một cấu hình đề xuất

Tag Configuration Cardinality Estimator là operation đọc:

```text
GET /api/v2/metrics/{metric_name}/estimate
```

Các tham số gồm danh sách keys, Include/Exclude mode và cửa sổ ước lượng. Response có `estimated_output_series`. [Cardinality Estimator API](https://docs.datadoghq.com/api/latest/metrics/tag-configuration-cardinality-estimator/).

Ví dụ Bash/cURL cho EU1, giả định token phù hợp đã được cung cấp qua môi trường:

```bash
DD_API_BASE="https://api.datadoghq.eu"
METRIC_NAME="learning.checkout.requests"

if [ -z "${DD_BEARER_TOKEN:-}" ]; then
  printf '%s\n' 'Missing DD_BEARER_TOKEN' >&2
  exit 1
fi

curl --silent --show-error --get \
  --url "$DD_API_BASE/api/v2/metrics/$METRIC_NAME/estimate" \
  --header "Accept: application/json" \
  --header "Authorization: Bearer $DD_BEARER_TOKEN" \
  --data-urlencode "filter[groups]=env,service,region,version" \
  --data-urlencode "filter[exclude_tags_mode]=false" \
  --data-urlencode "filter[hours_ago]=0" \
  --data-urlencode "filter[timespan_h]=1" \
  --write-out '\nHTTP_STATUS=%{http_code}\n'
```

Đây là phép ước lượng, không ghi tag configuration. Chọn đúng site của organization; tên metric mẫu phải được thay bằng metric học tập tồn tại khi thực hành.

Giữ kết quả cùng chính proposal đã dùng:

```text
Metric:
Mode:
Keys:
Window:
Estimated at:
Estimated output series:
Current comparable volume:
Điều kiện workload:
Dependencies đã xem:
Giới hạn:
```

Không lấy estimator của proposal A rồi lưu proposal B.

Một phép thử trên giờ bình thường có thể không đại diện cho deploy hoặc giờ cao điểm. Chọn các cửa sổ liên quan tới công việc; không cần gọi lặp vô hạn để tìm một con số thấp nhất.

Estimator không xác nhận query quan trọng vẫn hoạt động. Nó trả lời một câu hỏi volume; bài kiểm chứng khả năng quan sát là phần riêng.

## 13. Phân biệt không có dữ liệu với ước lượng bằng 0

API estimator mô tả 404 khi không có metric theo tên và 400 cho tham số không hợp lệ hoặc không có dữ liệu trong cửa sổ, cùng thông tin lỗi tương ứng. Đọc body thay vì suy chỉ từ status. [Estimator Errors](https://docs.datadoghq.com/api/latest/metrics/tag-configuration-cardinality-estimator/).

| Kết quả | Cách xử lý |
| --- | --- |
| Estimate hợp lệ | Ghi proposal, quantity và window |
| Không có dữ liệu | Chọn cửa sổ có bằng chứng dữ liệu phù hợp |
| Không tìm thấy metric | Kiểm tra tên, organization và site |
| Sai tham số | Đối chiếu schema |
| Không đủ quyền | Xác định quyền cho operation |
| Output bất thường | Giữ trạng thái chưa xác minh, không coi là tiết kiệm |

Metrics Catalog nêu yêu cầu metric đủ lịch sử cho cardinality estimator trong giao diện. [Metrics Catalog — Metrics without Limits](https://docs.datadoghq.com/metrics/catalog/#metrics-without-limits).

Nếu metric mới tạo chưa đủ điều kiện, ghi rõ phần chưa ước lượng được. Không dùng một metric production không liên quan chỉ để lấy một response hợp lệ.

Tài liệu MWL hướng dẫn không lưu proposal khi estimate indexed lớn hơn ingested. Đối chiếu metric type, unit và cấu hình trước khi tiếp tục. [Estimate Before Saving](https://docs.datadoghq.com/metrics/metrics-without-limits/#getting-started-with-metrics-without-limits).

Một con số không đọc được không phải 0; một con số thấp bất thường không tự là kết quả tốt.

## 14. Lưu cấu hình theo metric với Include hoặc Exclude

Một proposal JSON để giữ bốn keys cho metric count mẫu:

```json
{
  "data": {
    "type": "manage_tags",
    "id": "learning.checkout.requests",
    "attributes": {
      "metric_type": "count",
      "exclude_tags_mode": false,
      "tags": [
        "env",
        "service",
        "region",
        "version"
      ]
    }
  }
}
```

Đây là payload minh họa của create operation, không phải log đã áp dụng thành công.

API phân biệt:

| Operation | Method/path |
| --- | --- |
| Đọc tag configuration | `GET /api/v2/metrics/{metric_name}/tags` |
| Tạo | `POST /api/v2/metrics/{metric_name}/tags` |
| Sửa cấu hình đã có | `PATCH /api/v2/metrics/{metric_name}/tags` |

Nguồn: [Read Configuration](https://docs.datadoghq.com/api/latest/metrics/list-tag-configuration-by-name/), [Create](https://docs.datadoghq.com/api/latest/metrics/create-a-tag-configuration/) và [Update](https://docs.datadoghq.com/api/latest/metrics/update-a-tag-configuration/).

Đối với Exclude mode, phần attributes sẽ dùng danh sách cần loại:

```json
{
  "exclude_tags_mode": true,
  "tags": [
    "host",
    "pod_name"
  ]
}
```

Không gửi đoạn attributes riêng như toàn bộ request body khi operation yêu cầu envelope `data`.

Các nguyên tắc thực hiện:

1. Đọc trạng thái hiện tại.
2. Xác định metric type thật, không đổi type để lách lỗi cấu hình.
3. Ước lượng đúng mode/keys.
4. Đọc các dependencies cần giữ.
5. Thực hiện đúng create hoặc update khi công việc được phép.
6. Đọc lại cấu hình và kiểm tra đầu ra.

API ghi yêu cầu quyền `metric_tags_write`; yêu cầu xác thực phải theo operation được dùng. [Create Permissions](https://docs.datadoghq.com/api/latest/metrics/create-a-tag-configuration/).

Không coi quyền đọc/query metric là quyền sửa indexing. Ngược lại, một người sửa được tag configuration vẫn cần hiểu consumers của metric.

## 15. Đọc cấu hình hiện tại đúng nghĩa

Read Tag Configuration trả về cấu hình theo metric name. Tài liệu phân biệt trường hợp metric tồn tại nhưng chưa có tag configuration với metric không tồn tại; cả hai có thể có status 404 nhưng message khác nhau. [Read Tag Configuration](https://docs.datadoghq.com/api/latest/metrics/list-tag-configuration-by-name/).

Vì vậy:

```text
Không có direct tag configuration
≠ metric không có dữ liệu
≠ metric chắc chắn không chịu tác động của mọi rule
≠ mọi tag đều queryable theo suy đoán
```

Cần xem cả cấu hình theo metric, rules và kết quả queryable thực tế trong môi trường.

Khi ghi snapshot trước thay đổi, giữ đủ mode và keys. Một danh sách `env,service,region,version` không có mode thì chưa thể tái lập ý nghĩa.

Đối với metric có percentiles hoặc các thuộc tính liên quan, giữ cả các thuộc tính cần thiết. Không dùng một payload tối giản để vô tình thay đổi nhiều chức năng ngoài mục đích.

Phân biệt các nhãn:

| Nhãn | Nội dung |
| --- | --- |
| Submitted | Nguồn đang gửi gì |
| Direct configuration | Cấu hình trực tiếp của metric |
| Rules | Các quy tắc nhóm có liên quan |
| Effective/queryable | Kết quả thực sự được dùng |
| Proposal | Điều định thay đổi |

Một proposal đẹp trong tài liệu chưa chứng minh effective configuration đã đổi.

## 16. Thực hiện qua giao diện và kiểm tra readback

Đối với một custom metric trong Metrics Catalog, luồng được tài liệu mô tả là mở metric, chọn Manage Tags, Include hoặc Exclude, xem volume preview rồi Save. [Metrics without Limits in Catalog](https://docs.datadoghq.com/metrics/catalog/#metrics-without-limits).

Trước khi Save, đối chiếu:

```text
Đúng organization/site?
Đúng metric?
Đúng Include hay Exclude?
Đúng tag keys?
Đã đọc proposal estimate?
Đã ghi cấu hình trước thay đổi?
Đã xác định consumers?
```

Sau Save, đọc lại từ giao diện hoặc API phù hợp. Kiểm tra mode/keys thực tế, rồi kiểm tra queryability và usage theo cửa sổ.

Đừng chỉ thấy thông báo Save thành công rồi ghi “không ảnh hưởng monitor”. Thao tác lưu xác nhận một lớp kết quả; hoạt động của consumers là lớp khác.

Nếu kết quả chưa xuất hiện như dự kiến, ghi thời điểm và kiểm tra đường cấu hình. Không sửa tiếp nhiều rules và nguồn dữ liệu cùng lúc để làm mất khả năng giải thích.

Một bảng kết quả:

| Mặt | Trước | Đề xuất | Đọc lại |
| --- | --- | --- | --- |
| Mode | Giá trị đã đọc | Giá trị dự kiến | Giá trị thực tế |
| Keys | Tập cũ | Tập mới | Tập hiện tại |
| Percentiles/thuộc tính khác | Trạng thái cũ | Giữ hoặc thay rõ | Trạng thái đọc lại |
| Queryable tags | Đã kiểm tra | Nhu cầu mong muốn | Kết quả |
| Volume | Baseline | Estimate | Quan sát sau |

## 17. Tag Indexing Rules cho nhiều metrics

Tag Indexing Rules áp dụng theo metric names hoặc prefixes, có phạm vi và lựa chọn Include/Exclude. Tài liệu hiện mô tả thứ tự đánh giá, Merge/Override và tùy chọn chỉ áp cho metrics mới. [Tag Indexing Rules](https://docs.datadoghq.com/metrics/guide/tag-indexing-rules/).

Khi mở rộng từ một metric sang namespace:

```text
Một metric:
learning.checkout.requests

Một namespace:
learning.checkout.*

Một nhóm rộng:
Cần kiểm kê nhiều consumers và loại metric khác nhau.
```

Không áp một rule rộng chỉ vì đã thử thành công trên một metric count.

Ví dụ namespace có thể gồm:

| Metric | Nhu cầu |
| --- | --- |
| requests | Tổng hợp lưu lượng theo region/version |
| queue_depth | Phân biệt hàng đợi hoặc instance có vấn đề |
| dependency_latency | Giữ chiều dependency cần thiết |
| canary_errors | Giữ version/deployment ring |

Một tập keys tối thiểu cho requests có thể không đủ cho những metric còn lại.

Tài liệu MWL nêu các cấu hình theo metric hiện có được ưu tiên hơn Tag Indexing Rules. Vì vậy, kiểm tra cấu hình riêng và kết quả hiệu lực, không chỉ tên rule. [Multiple Metrics Configuration](https://docs.datadoghq.com/metrics/metrics-without-limits/#configure-multiple-metrics-at-a-time).

Một hồ sơ rule:

```text
Tên/mục đích:
Names/prefixes:
Exceptions:
Apply-existing/new:
Mode và keys:
Order/interaction với rules khác:
Các cấu hình metric riêng:
Preview:
Owner:
Cách kiểm chứng:
```

Đừng dùng “rule đã tạo” làm bằng chứng mọi metric trong namespace đã có đúng tập queryable tags.

## 18. Scope và thứ tự rules cần được đọc cụ thể

Theo tài liệu Tag Indexing Rules, pattern hỗ trợ một dấu `*` ở cuối; thứ tự cùng Merge/Override ảnh hưởng kết quả của các rules chồng lấn. [Rule Scope and Precedence](https://docs.datadoghq.com/metrics/guide/tag-indexing-rules/).

Ví dụ scope có chủ đích:

```text
learning.checkout.*
```

khác với một chuỗi substring tùy ý. Preview không có affected metric có thể là pattern sai hoặc không có metric phù hợp; không tự coi đó là “rule không có tác động nên an toàn”.

Khi hai rules trùng phạm vi, không suy từ tên rằng rule “cụ thể hơn” chắc chắn thắng. Đọc thứ tự, behavior, exceptions và cấu hình metric riêng.

Một phiếu thử có ba nhóm:

| Nhóm metric | Mục đích |
| --- | --- |
| Cần bị rule tác động | Xác nhận rule có hiệu lực đúng |
| Không thuộc scope | Xác nhận không bị mở rộng |
| Có ngoại lệ/cấu hình riêng | Xác nhận kết quả hiệu lực mong đợi |

Rule mới áp cho metrics tương lai cũng cần owner. Nếu không theo dõi khi namespace có thêm metric mang nhu cầu khác, giới hạn cũ có thể không còn phù hợp.

Không đổi thứ tự rules chỉ để một metric hoạt động trở lại mà chưa xem các metrics khác bị ảnh hưởng.

## 19. Percentiles, metric type và aggregations cần được giữ riêng

MWL không có nghĩa phải thay metric type hoặc bỏ percentile cần thiết để giảm volume.

Create/Update API có thuộc tính `include_percentiles` cho các metric types được hỗ trợ. Các trường cấu hình aggregations cũ hiện được đánh dấu deprecated; không chép một payload cũ rồi coi mọi field còn là yêu cầu bắt buộc. [Create Schema](https://docs.datadoghq.com/api/latest/metrics/create-a-tag-configuration/), [Update Schema](https://docs.datadoghq.com/api/latest/metrics/update-a-tag-configuration/).

Trước khi thay:

```text
Metric type hiện tại:
Các phép query quan trọng:
Có percentile nào cần giữ không?
Proposal chỉ thay tags hay cả thuộc tính khác?
Các fields được API hiện tại hỗ trợ:
```

Với latency distribution, giữ region và version có thể cần cho p95 theo khu vực/phiên bản. Bỏ version làm mất khả năng phân biệt phiên bản có vấn đề dù p95 toàn service vẫn có dữ liệu.

Không tính p95 toàn bộ từ trung bình các p95 nhóm rồi coi tương đương. Một thay đổi cấu hình queryability không làm những phép tổng hợp khác nhau trở thành cùng ý nghĩa.

Nếu mục tiêu chỉ là bỏ pod_name, giữ các quyết định percentiles ngoài phạm vi thay đổi trừ khi đã được phân tích riêng.

## 20. Kiểm chứng query theo câu hỏi, không chỉ theo graph còn hiện

Chuẩn bị một tập query hoặc asset cần bảo toàn trước thay đổi.

| Câu hỏi | Key cần |
| --- | --- |
| Checkout learning có lưu lượng không? | env, service |
| Region nào tăng tải? | region |
| Phiên bản mới có khác phiên bản cũ không? | version |
| Một pod cụ thể có lỗi không? | pod_name nếu đây là nhu cầu của metric |

Với proposal giữ bốn keys, ba câu đầu có thể là các yêu cầu phải duy trì. Câu cuối cần một quyết định rõ: có đường dữ liệu khác đủ phục vụ điều tra hay phải giữ pod_name trên metric này?

Ví dụ query mẫu cho một metric count, cần được xác minh với semantics nguồn:

```text
sum:learning.checkout.requests{env:learning,service:checkout}.as_count()

sum:learning.checkout.requests{env:learning,service:checkout} by {region}.as_count()

sum:learning.checkout.requests{env:learning,service:checkout} by {version}.as_count()
```

Không áp `.as_count()` cho mọi metric type chỉ vì ví dụ dùng nó.

Mỗi query cần có expected behavior và dữ liệu để đối chiếu:

```text
Query/asset:
Cửa sổ:
Dữ liệu kiểm chứng:
Kết quả trước:
Kết quả mong muốn sau:
Kết quả sau:
Giới hạn:
```

Graph toàn service vẫn hiện chưa chứng minh filter theo region hoặc monitor theo version hoạt động.

Ngược lại, một query theo key chủ động loại có thể không còn đáp ứng mục đích cũ; không xem đó là lỗi bất ngờ nếu chưa có quyết định thay consumer tương ứng.

## 21. No data, ít groups và lượng bằng nhau là các kết quả khác nhau

Sau thay đổi có thể thấy:

| Dấu hiệu | Câu hỏi tiếp theo |
| --- | --- |
| Graph không có dữ liệu | Query dùng key nào, dữ liệu/cửa sổ có tồn tại không? |
| Ít nhóm hơn | Đúng mức tổng hợp mong muốn hay mất chiều cần thiết? |
| Tổng gần như cũ | Có đủ giữ mọi phép so sánh quan trọng không? |
| Volume chưa giảm | Key khác còn giữ độ chi tiết, workload hoặc rule hiệu lực là gì? |
| Volume giảm mạnh | Scope/queryability có bị thu hẹp ngoài dự kiến không? |

Một tổng số bằng nhau không chứng minh tất cả chiều điều tra được giữ. Hai dataset có thể cùng tổng requests nhưng chỉ một dataset phân biệt được phiên bản.

Khi tổng thay đổi, xem metric type, aggregation, thiếu dữ liệu, cửa sổ và nguồn. Không mặc định MWL bảo đảm mọi phép tính tự viết trước/sau đều tương đương.

Đối với monitors, kiểm tra scope, grouping và trạng thái đánh giá. Không chỉ xem monitor definition còn tồn tại.

Đối với SLO hoặc notebook dùng lâu dài, kiểm tra các cửa sổ và thao tác thực tế phục vụ nhiệm vụ. Một lần mở dashboard không đại diện cho mọi consumer.

## 22. Đánh giá kết quả volume và chi phí theo đúng model

Ghi ít nhất ba lớp:

```text
Estimator:
Ước lượng trước thay đổi.

Observed usage:
Volume sau thay đổi, với đơn vị và window.

Billing impact:
Đối chiếu kỳ và điều khoản thực tế.
```

Trong Timeseries model, theo dõi indexed và ingested components phù hợp. Trong Metric Name model, đọc names/points và các allowances liên quan. Tài liệu phân biệt hai mô hình, nên không chuyển công thức của mô hình này sang mô hình khác. [Timeseries Billing](https://docs.datadoghq.com/account_management/billing/custom_metrics/), [Metric Name Billing](https://docs.datadoghq.com/account_management/billing/metric_name_pricing/).

Một kết quả giả định có thể viết:

```text
Indexed quantity đã giảm trong các cửa sổ được chọn.
Các query region/version đã được kiểm chứng.
Ingested quantity vẫn được theo dõi riêng.
Chưa kết luận mức giảm phí của cả kỳ.
```

Không viết “giảm 70% chi phí” chỉ vì indexed estimate giảm 70%.

Nếu có commitment hoặc lượng included, việc giảm một quantity có thể ảnh hưởng phần vượt khác với tổng phí. Đánh giá theo tài khoản đang dùng, không dùng bảng giá công khai làm hóa đơn của mọi organization.

Giữ giá trị vận hành trong cùng báo cáo: nhóm đã mất/giữ khả năng trả lời những câu hỏi nào.

## 23. Hoàn tác là khôi phục cấu hình có thể kiểm chứng

Trước thay đổi, giữ một bản ghi mode, keys, các thuộc tính liên quan và rules/cấu hình riêng có thể tác động.

Nếu query thiết yếu bị ảnh hưởng:

1. Xác định đúng metric và chiều bị thiếu.
2. Kiểm tra proposal cùng cấu hình thực tế.
3. Quyết định khôi phục hoặc bổ sung key cần thiết.
4. Thực hiện thay đổi được phép tại đúng lớp.
5. Đọc lại mode/keys.
6. Kiểm chứng query và theo dõi volume.

Không mặc định xóa direct configuration luôn khôi phục trạng thái trước đó. Rules khác có thể tiếp tục ảnh hưởng metric.

Cũng không hứa việc bật lại key sẽ tự tái tạo mọi góc nhìn lịch sử như chưa từng thay đổi. Xác minh cửa sổ cần dùng và khả năng sản phẩm thực tế.

Một hồ sơ kết quả:

```text
Thời điểm thay đổi:
Thời điểm phát hiện:
Asset/query bị ảnh hưởng:
Cấu hình đã khôi phục:
Rules liên quan:
Readback:
Cửa sổ đã thử:
Kết quả:
Phần chưa xác minh:
```

Hoàn tác cần trả lời đúng nhu cầu vận hành, không chỉ khiến danh sách keys trông giống một ảnh chụp cũ.

## 24. Tình huống hoàn chỉnh: giữ version để điều tra canary

Đội checkout phát hiện metric requests có nhiều tổ hợp pod/host. Đội cần giảm chiều không cần thiết nhưng vẫn so sánh canary với phiên bản trước.

### Xác định nhu cầu

```text
Giữ:
env, service, region, version

Cần xem trước khi loại:
host, pod_name

Không thuộc mục đích:
Phân biệt từng request bằng ID trên metric.
```

Kiểm kê cho thấy dashboard tổng và monitor theo service cần env/service. Notebook canary cần version và region. Một runbook cũ dùng pod_name, nên owner phải quyết định có consumer thay thế phù hợp hay vẫn cần key đó.

Đội không bỏ pod_name chỉ dựa vào việc runbook chưa mở trong tháng.

### Lập proposal

Proposal A giữ env/service/region/version. Proposal B bỏ cả version để được ít tổ hợp hơn.

Bảng quyết định:

| Mặt | A | B |
| --- | --- | --- |
| Điều tra region | Giữ chiều | Giữ chiều |
| Điều tra canary theo version | Giữ chiều | Mất chiều trong metric này |
| Indexed estimate | Cần đo | Cần đo |
| Phù hợp nhiệm vụ hiện tại | Đánh giá sau kiểm chứng | Chưa đáp ứng nhu cầu canary |

Không chọn B chỉ vì estimator nhỏ hơn.

### Thực hiện và kiểm chứng

Đội lưu baseline và proposal, chọn cửa sổ có dữ liệu cả hai versions, ước lượng rồi áp dụng trong phạm vi được phép.

Sau đó đọc lại configuration, chạy các query tổng/region/version và xem consumers. Nếu một rule namespace ảnh hưởng kết quả, kiểm tra cấu hình hiệu lực thay vì sửa proposal ngẫu nhiên.

### Báo cáo

Báo cáo gồm lượng indexed/ingested đúng đơn vị, các query đã kiểm chứng và phần chi phí cần đối chiếu theo model.

Kết quả thành công là giảm độ chi tiết không cần mà vẫn trả lời được câu hỏi canary. Số indexed nhỏ nhất không phải tiêu chí duy nhất.

## 25. Sai lầm thường gặp

| Sai lầm | Cách xử lý |
| --- | --- |
| MWL ngừng gửi tags | Phân biệt ingestion và indexing |
| Danh sách tags là các key:value filters | Đọc schema theo tag keys |
| Cùng danh sách ở Include/Exclude là tương đương | Đọc mode trước |
| Bỏ một key chắc chắn giảm một tỷ lệ cố định | Xem tổ hợp thực tế và estimator |
| Không query 30 ngày nghĩa là không cần | Kiểm tra assets, nhu cầu hiếm và owner |
| Global graph còn hiện là đủ | Thử filters, groups và consumers quan trọng |
| Một rule namespace đúng cho mọi metric | Kiểm kê scope, type và các ngoại lệ |
| Không có direct configuration nghĩa là không có tác động khác | Kiểm tra rules và kết quả hiệu lực |
| Estimate lỗi nghĩa là cardinality 0 | Đọc status/body/window |
| Indexed giảm bằng phí giảm cùng tỷ lệ | Đối chiếu toàn model và các thành phần |
| Đổi type/percentiles cùng lúc cho tiện | Giữ phạm vi thay đổi rõ |
| Khôi phục keys là đã phục hồi mọi lịch sử | Kiểm chứng cửa sổ cần thiết |
| Một tag nhạy cảm được unindex là đã loại khỏi ingestion | Xử lý đường nguồn phù hợp |
| Xóa cấu hình riêng là luôn về trạng thái cũ | Kiểm tra rules còn lại |

## 26. Bài thực hành với một metric học tập

### Chuẩn bị

Chọn một custom metric đủ dữ liệu trong môi trường được phép. Không tạo dữ liệu khách hàng hoặc secret để thử tags.

Ghi metric/type, organization/site, model billing và owner. Nếu chưa xác nhận model, giữ pending và chưa đưa ra kết luận tiền tiết kiệm.

### Kiểm kê

Liệt kê submitted keys, queryable keys, direct configuration và rules liên quan. Chọn ba câu hỏi vận hành phải bảo toàn.

Tạo bảng dependencies gồm filters và group-by, không chỉ tên assets.

### Ước lượng

Chuẩn bị hai proposals có mode và keys rõ ràng. Ước lượng trên các cửa sổ có dữ liệu phù hợp; giữ kết quả với chính cấu hình đã dùng.

Giải thích tại sao proposal thấp nhất có thể không phù hợp nhu cầu.

### Thực hiện khi thuộc phạm vi được phép

Áp dụng một proposal đã chọn. Nếu chưa được cấp quyền ghi, hoàn thành thiết kế và ghi rõ chưa thực hiện thay đổi.

Sau ghi, đọc lại cấu hình rồi kiểm tra queryability và các consumers. Không ghi “PASS” cho những phần chưa thử.

### Bàn giao

```text
Metric/type:
Organization/site:
Billing model:
Baseline và cửa sổ:
Cấu hình trước:
Proposal/estimate:
Cấu hình đọc lại:
Rules/ngoại lệ:
Queries/assets đã thử:
Observed indexed/ingested usage:
Giới hạn chi phí:
Owner/cách khôi phục:
Thời điểm xem lại:
```

Bài thực hành đạt mục tiêu khi lựa chọn tags có lý do, tác động được đo với đơn vị rõ và các khả năng điều tra thiết yếu đã được kiểm chứng hoặc được ghi nhận là chưa xác minh.
