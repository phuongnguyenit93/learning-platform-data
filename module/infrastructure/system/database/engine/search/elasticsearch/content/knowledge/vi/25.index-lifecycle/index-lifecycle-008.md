# Retention, downsampling và dữ liệu chuỗi thời gian

## Mục tiêu bài học

Trong chương **Vòng đời dữ liệu** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**, dữ liệu chuỗi thời gian thường được ghi liên tục từ máy chủ, ứng dụng, thiết bị IoT, hệ thống thanh toán hoặc nền tảng quan sát. Số lượng document tăng theo thời gian, trong khi giá trị của dữ liệu cũ giảm dần đối với nhiều truy vấn vận hành. Giữ mọi mẫu đo ở độ chi tiết ban đầu mãi mãi sẽ làm tăng dung lượng lưu trữ, chi phí replica, thời gian snapshot và lượng dữ liệu phải quản lý.

Elasticsearch cung cấp các cơ chế để quản lý vòng đời dữ liệu:

- **Retention:** xác định dữ liệu được giữ trong bao lâu và khi nào index đủ tuổi để xóa.
- **Downsampling:** gộp nhiều mẫu đo trong một khoảng thời gian thành dữ liệu tổng hợp có độ chi tiết thấp hơn.
- **Time Series Data Streams (TSDS):** mô hình lưu dữ liệu chuỗi thời gian với timestamp, dimensions và metric fields.
- **Index Lifecycle Management (ILM):** tự động rollover, chuyển phase, downsample và xóa index theo policy.
- **Data tiers và snapshot:** đặt dữ liệu theo mức độ truy cập, chi phí và yêu cầu lưu trữ.

Sau bài học, bạn có thể:

1. Phân biệt retention ở mức index với thời hạn lưu của từng event.
2. Giải thích data stream, backing index và rollover.
3. Thiết kế mapping cho time series dimensions và metrics.
4. Chọn khoảng rollover theo thời gian và dung lượng shard.
5. Thiết kế ILM policy với hot, warm và delete phases.
6. Chọn downsample interval và hiểu phần thông tin được giữ lại.
7. Xác định giới hạn của dữ liệu đã downsample khi truy vấn.
8. Theo dõi lifecycle execution và xử lý policy bị mắc kẹt.
9. Kết hợp retention với snapshot, data tiers và yêu cầu compliance.
10. Tích hợp quy trình ingest/search với Java hoặc Spring Data Elasticsearch.

Các ví dụ dùng Elasticsearch REST API trong Kibana Dev Tools. ILM downsampling và TSDS có yêu cầu về phiên bản, mapping và trạng thái index. Hãy kiểm tra tài liệu đúng phiên bản cluster trước khi áp dụng vào production.

## 1. Vì sao cần quản lý vòng đời dữ liệu?

### 1.1. Dữ liệu chuỗi thời gian tăng liên tục

Một hệ thống metrics có thể ghi mẫu CPU, memory, request count và latency mỗi 10 giây. Với 1.000 host, mỗi host có 4 metric và mỗi metric ghi 6 mẫu/phút, số lượng document tăng nhanh theo số host và thời gian.

Khi dữ liệu tăng:
- Primary và replica shards chiếm nhiều disk hơn.
- Snapshot lớn hơn và mất nhiều thời gian hơn.
- Recovery sau sự cố kéo dài hơn.
- Search phải quản lý nhiều segment và index cũ.
- Chi phí lưu trữ dữ liệu ít được truy vấn tăng lên.

Không phải mọi dữ liệu đều cần cùng độ chi tiết trong suốt vòng đời.

### 1.2. Giá trị của dữ liệu thay đổi theo tuổi

Ví dụ với metrics hạ tầng:

| Tuổi dữ liệu | Mục đích thường gặp | Độ chi tiết phù hợp |
|---|---|---|
| 0–7 ngày | Điều tra sự cố, xem spike | Mẫu gốc, độ phân giải cao |
| 7–30 ngày | So sánh xu hướng theo giờ | Tổng hợp theo 1 giờ |
| 30–180 ngày | Báo cáo dài hạn | Tổng hợp theo ngày |
| Sau 180 ngày | Hết nhu cầu vận hành | Xóa hoặc lưu archive theo chính sách |

Các mốc trên chỉ là ví dụ. Log bảo mật, giao dịch tài chính và dữ liệu tuân thủ có thể cần retention dài hơn hoặc không được phép xóa theo lịch thông thường.

### 1.3. Ba khái niệm cần tách biệt

- **Retention** quyết định dữ liệu còn được giữ hay không.
- **Downsampling** giảm số điểm dữ liệu bằng cách tổng hợp nhiều mẫu.
- **Rollover** đóng backing index hiện tại và tạo backing index mới để ghi tiếp.

Rollover không xóa dữ liệu. Downsampling không phải retention. Retention không tự tạo ra dữ liệu tổng hợp. Một policy có thể phối hợp cả ba để tạo vòng đời hoàn chỉnh.

### 1.4. Sơ đồ vòng đời

```mermaid
flowchart LR
    A["Ghi mẫu metrics"] --> B["Hot: dữ liệu gốc"]
    B --> C["Rollover"]
    C --> D["Warm: downsample theo giờ"]
    D --> E["Giữ dữ liệu tổng hợp"]
    E --> F["Delete: hết retention"]
    F --> G["Xóa backing index"]
```

Mỗi backing index trải qua các phase theo tuổi của nó. Khi index được rollover, ILM có thể chuyển index cũ sang giai đoạn xử lý; write index mới tiếp tục nhận dữ liệu.

## 2. Data Stream và backing index

### 2.1. Data stream là gì?

Data stream là abstraction dành cho dữ liệu append-only, thường dùng cho log, metrics và event có timestamp. Ứng dụng ghi document vào tên data stream. Elasticsearch quản lý một tập backing indices ở phía dưới.

Ví dụ tên data stream:

```text
metrics-production
logs-api
traces-service
```

Khi ghi:

```http
POST /metrics-production/_doc
{
  "@timestamp": "2026-11-29T10:00:00Z",
  "service.name": "catalog-api",
  "cpu.usage": 0.42
}
```

Elasticsearch ghi document vào backing index hiện tại của data stream. Ứng dụng không cần tự chọn tên index theo ngày.

### 2.2. Backing index

Backing index là index vật lý chứa document của data stream. Tên thường có dạng:

```text
.ds-metrics-production-2026.11.29-000001
.ds-metrics-production-2026.11.30-000002
```

Tên thực tế do Elasticsearch tạo và có thể thay đổi theo thời điểm rollover. Ứng dụng nên ghi/đọc qua data stream hoặc alias, không hard-code backing index.

### 2.3. Rollover

Rollover tạo backing index mới khi index hiện tại đạt điều kiện về tuổi, kích thước hoặc số document.

Ví dụ điều kiện:
- Index đã tồn tại 1 ngày.
- Primary shard lớn hơn 30 GB.
- Số document đạt ngưỡng đã chọn.

Rollover giúp giới hạn kích thước index, giữ shard dễ quản lý và tạo ranh giới tự nhiên để ILM xử lý index cũ.

### 2.4. Data stream khác index thông thường

| Đặc điểm | Index thông thường | Data stream |
|---|---|---|
| Mục tiêu | Document tổng quát | Dữ liệu append-only theo thời gian |
| Ghi dữ liệu | Ghi vào index cụ thể | Ghi qua tên stream |
| Cấu trúc vật lý | Một index hoặc alias | Nhiều backing index |
| Rollover | Alias/ILM hoặc thao tác thủ công | Cơ chế rollover của stream |
| Timestamp | Tùy mapping | Bắt buộc có timestamp field theo quy ước |
| Retention | Thường quản lý từng index | Có thể áp dụng lifecycle lên backing indices |

Data stream phù hợp với dữ liệu mới liên tục. Nếu thường xuyên cập nhật hoặc xóa từng document theo ID, index thông thường có thể phù hợp hơn.

### 2.5. Data stream và index template

Data stream được tạo dựa trên index template có khai báo data_stream. Template xác định mapping và settings cho các backing indices mới.

Khi cần đổi mapping hoặc settings, cập nhật template để các backing index tạo sau sử dụng cấu hình mới. Thay đổi template không tự sửa mapping của backing indices đã tồn tại; cần migration hoặc reindex khi muốn thay đổi dữ liệu cũ.

## 3. Time Series Data Streams (TSDS)

### 3.1. TSDS là gì?

Time Series Data Stream là data stream được cấu hình ở time series mode. Nó tối ưu cho dữ liệu có:
- Timestamp xác định thời điểm đo.
- Dimensions xác định chuỗi hoặc thực thể được đo.
- Metric fields chứa giá trị đo.

Ví dụ một chuỗi CPU của host node-01 trong service catalog-api được xác định bởi dimensions host.name và service.name. Mỗi timestamp có thể chứa giá trị cpu.usage.pct.

### 3.2. Timestamp

Field timestamp thường là @timestamp với mapping date. Timestamp cho biết thời điểm sự kiện xảy ra, không phải thời điểm document được index.

Phân biệt:
- Event time: thời điểm metric được đo.
- Ingest time: thời điểm dữ liệu đến Elasticsearch.
- Index creation time: thời điểm backing index được tạo.

Ba thời điểm này có thể khác nhau khi dữ liệu đến trễ hoặc được backfill.

### 3.3. Dimensions

Dimension nhận diện một time series. Ví dụ:
- host.name
- service.name
- cloud.region
- device.id
- container.name

Dimension thường được map với time_series_dimension: true. Các dimension kết hợp xác định một chuỗi cụ thể.

Tránh đưa các giá trị có cardinality rất cao và không cần thiết vào dimensions, ví dụ request.id hoặc một UUID mới cho mỗi event. Cardinality cao làm tăng số series và chi phí lưu trữ/indexing.

### 3.4. Metrics

Metric fields chứa giá trị đo. Với TSDS, mapping có thể đánh dấu field bằng time_series_metric để khai báo semantics:

- gauge: giá trị đo có thể tăng hoặc giảm, ví dụ CPU usage, temperature hoặc memory utilization.
- counter: bộ đếm tích lũy, ví dụ số request hoặc bytes đã xử lý; giá trị thường tăng theo thời gian và có thể reset.
- position: dữ liệu vị trí theo semantics được hỗ trợ.
- histogram: dữ liệu histogram theo cấu trúc được hỗ trợ.

Chọn metric type đúng với dữ liệu. Không map mọi số thành gauge nếu dữ liệu thực chất là counter hoặc histogram.

### 3.5. Dimension và metric khác nhau

| Field | Vai trò | Ví dụ mapping |
|---|---|---|
| host.name | Dimension | keyword + time_series_dimension |
| service.name | Dimension | keyword + time_series_dimension |
| cloud.region | Dimension | keyword + time_series_dimension |
| cpu.usage.pct | Gauge | double + time_series_metric=gauge |
| requests.total | Counter | long + time_series_metric=counter |
| @timestamp | Timestamp | date |

Dimension dùng để phân biệt chuỗi; metric dùng để tổng hợp giá trị theo thời gian.

### 3.6. Vì sao TSDS hữu ích cho downsampling?

Khi downsample, Elasticsearch cần biết field nào xác định chuỗi và field nào là metric để tổng hợp. TSDS mapping cung cấp semantics này.

Nếu field dimension/metric được khai báo sai, dữ liệu tổng hợp có thể không phản ánh đúng ý nghĩa nghiệp vụ. Hãy thiết kế mapping trước khi ingest lượng lớn dữ liệu.

## 4. Retention và các cách quản lý thời hạn lưu

### 4.1. Retention ở mức index

ILM thường xóa index khi index đủ tuổi trong delete phase. Với data stream, điều đó có nghĩa là backing index được xóa nguyên khối.

Ví dụ:
- Backing index A chứa dữ liệu từ ngày 1 đến ngày 2.
- Backing index B chứa dữ liệu từ ngày 2 đến ngày 3.
- Khi A đạt retention age, ILM xóa toàn bộ A.

Không thể dùng ILM delete phase để xóa riêng từng document cũ bên trong một backing index.

### 4.2. Retention không nhất thiết là tuổi của từng event

Một điểm quan trọng: ILM phase min_age được tính theo tuổi lifecycle của index, thường gắn với thời điểm rollover đối với index đã rollover, hoặc thời điểm tạo index khi chưa rollover. Nó không tự so sánh @timestamp của từng document để xóa chính xác từng event.

Ví dụ:
- Một backing index được rollover sau khi đã chứa gần 24 giờ dữ liệu.
- Warm phase bắt đầu 7 ngày sau rollover.
- Delete phase bắt đầu 90 ngày sau rollover.

Event đầu tiên và event cuối cùng trong backing index có thể chênh nhau gần một ngày. Vì vậy, thời gian lưu thực tế của từng event có độ lệch theo cửa sổ rollover.

### 4.3. Chọn rollover window theo độ chính xác retention

Nếu cần retention gần đúng theo ngày, rollover hằng ngày có thể đủ. Nếu cần giới hạn sai số nhỏ hơn, giảm cửa sổ rollover nhưng sẽ tạo nhiều index hơn.

Đánh đổi:
- Rollover thường xuyên: retention gần chính xác hơn, nhiều backing index nhỏ hơn.
- Rollover thưa: ít index hơn, sai số thời gian lưu lớn hơn và index có thể lớn hơn.
- Rollover theo kích thước: phù hợp tải không đều nhưng thời điểm rollover thay đổi theo volume.

Hãy chọn theo giới hạn compliance và khả năng vận hành.

### 4.4. Retention theo từng document

Nếu yêu cầu là xóa mỗi event đúng 30 ngày sau @timestamp, ILM index-level không đủ chính xác khi một backing index chứa nhiều ngày dữ liệu.

Có thể cân nhắc:
- Chia index theo khoảng thời gian nhỏ hơn.
- Dùng job cleanup theo timestamp có kiểm soát.
- Thiết kế data stream retention theo khả năng của phiên bản đang dùng.
- Lưu dữ liệu vào hệ thống có cơ chế TTL/document expiration phù hợp.

Delete By Query có thể xóa document theo range, nhưng chạy thường xuyên trên index lớn có chi phí và ảnh hưởng đến indexing/merge. Không nên dùng như cơ chế TTL miễn phí.

### 4.5. Retention, snapshot và legal hold

Retention tự động không được làm mất dữ liệu cần giữ theo quy định. Trước khi policy xóa:
- Xác định thời hạn pháp lý/nghiệp vụ.
- Kiểm tra snapshot archive nếu cần.
- Xử lý legal hold hoặc yêu cầu điều tra.
- Kiểm tra dữ liệu có nằm trong backup/replica khác hay không.
- Định nghĩa quy trình khôi phục và thời hạn giữ snapshot.

Snapshot không thay thế policy retention. Nó tạo bản backup có thể khôi phục; việc xóa index và xóa snapshot là hai hoạt động khác nhau.

## 5. Index Lifecycle Management (ILM)

### 5.1. ILM là gì?

Index Lifecycle Management quản lý vòng đời index thông qua policy. Policy gồm các phase và action.

Các phase phổ biến:
- hot: index đang nhận ghi hoặc được truy cập thường xuyên.
- warm: dữ liệu ít thay đổi, chủ yếu đọc.
- cold: dữ liệu ít được truy cập hơn.
- frozen: dữ liệu rất ít truy cập, có thể dùng searchable snapshots tùy cấu hình.
- delete: xóa index khi hết retention.

Không phải mọi triển khai đều cần đủ các phase. Một metrics stream nhỏ có thể chỉ cần hot, warm và delete.

### 5.2. ILM và data tiers

Data tiers phân bổ shard theo vai trò phần cứng:
- hot tier ưu tiên indexing và search nhanh.
- warm tier tối ưu lưu trữ cho dữ liệu ít ghi.
- cold tier ưu tiên chi phí thấp hơn.
- frozen tier có thể đọc dữ liệu từ searchable snapshot.

ILM có thể phối hợp phase transition và tier migration. Hãy kiểm tra node roles, allocation và license/cấu hình snapshot tương ứng trước khi dùng cold/frozen.

### 5.3. Action thường gặp

| Action | Mục đích |
|---|---|
| rollover | Tạo index/backing index mới |
| set_priority | Điều chỉnh recovery priority |
| readonly | Chặn ghi vào index cũ |
| forcemerge | Gộp segment khi dữ liệu không còn thay đổi |
| downsample | Tổng hợp TSDS sang độ phân giải thấp hơn |
| allocate/migrate | Điều phối shard theo tier hoặc node attributes |
| searchable_snapshot | Dùng snapshot để phục vụ tìm kiếm ở tier phù hợp |
| delete | Xóa index |

Action hợp lệ phụ thuộc phase và phiên bản Elasticsearch. Không phải action nào cũng dùng được trong mọi phase.

### 5.4. Phase age

min_age là thời điểm sớm nhất index có thể vào phase. Khi điều kiện đạt, ILM vẫn cần thời gian thực thi action và cluster cần đủ tài nguyên.

Đối với index đã rollover, tuổi phase thường được tính từ thời điểm rollover. Vì thế, warm min_age 7d và delete min_age 90d là mốc tính từ rollover của index đó, không phải từ ngày tạo document đầu tiên.

### 5.5. Rollover và điều kiện nhiều ngưỡng

Một policy có thể khai báo nhiều điều kiện rollover. Khi một trong các điều kiện đạt, index có thể rollover.

Ví dụ:
- max_age: 1d.
- max_primary_shard_size: 30gb.

Điều kiện theo dung lượng giúp tránh shard quá lớn khi ingest tăng đột biến. Điều kiện theo tuổi giúp rollover ngay cả khi lượng dữ liệu thấp.

Không chọn max_primary_shard_size chỉ theo tổng dung lượng index; đây là ngưỡng theo primary shard. Ước lượng số shard và volume từng shard để chọn hợp lý.

## 6. Downsampling

### 6.1. Downsampling là gì?

Downsampling giảm độ phân giải thời gian bằng cách gom nhiều mẫu trong một interval thành bản ghi tổng hợp.

Ví dụ dữ liệu CPU ghi mỗi 10 giây:

```text
09:00:00  20%
09:00:10  24%
09:00:20  22%
09:00:30  35%
09:00:40  28%
...
```

Sau downsample theo 1 giờ, hệ thống có thể lưu các thống kê đại diện cho giờ đó thay vì từng mẫu 10 giây. Điều này giảm số document cần lưu và vẫn hỗ trợ truy vấn xu hướng dài hạn.

### 6.2. Downsampling có mất thông tin không?

Có. Downsampling là phép tổng hợp có mất mát chi tiết. Sau khi gộp:
- Không thể khôi phục từng mẫu gốc.
- Spike ngắn có thể chỉ còn thể hiện qua min/max nếu metric hỗ trợ.
- Thứ tự chính xác của các mẫu trong interval bị mất.
- Truy vấn ở độ phân giải nhỏ hơn interval không thể tái tạo dữ liệu gốc.

Vì vậy, giữ dữ liệu raw trong một khoảng thời gian đủ dài trước khi downsample.

### 6.3. Chọn fixed interval

Downsample dùng fixed interval như:
- 1m
- 5m
- 1h
- 1d

Chọn interval dựa trên câu hỏi cần trả lời:
- Điều tra sự cố: interval nhỏ.
- Dashboard theo giờ: interval 1h.
- Báo cáo dài hạn: interval 1d.

Interval đích cần tương thích với độ phân giải hiện có và yêu cầu của Elasticsearch. Không dùng calendar interval như 1M khi action yêu cầu fixed interval. Hãy xác minh các ràng buộc về bội số interval trên phiên bản đang dùng.

### 6.4. Downsampling và metric type

Với gauge, downsample giữ các thống kê tổng hợp như min, max, sum và value_count để hỗ trợ truy vấn tổng hợp ở độ phân giải thấp hơn. Từ sum và count, có thể tính giá trị trung bình.

Với counter và metric type khác, Elasticsearch áp dụng semantics phù hợp với loại metric. Cần hiểu counter reset, histogram và cấu trúc dữ liệu đầu vào trước khi chọn cách đọc kết quả. Không diễn giải mọi metric như gauge.

### 6.5. Dimensions được giữ lại

Các dimension xác định series cần được giữ trong dữ liệu downsample để phân biệt host, service, region hoặc thiết bị.

Ví dụ:
- node-01 / catalog-api
- node-02 / catalog-api
- node-01 / search-api

Downsample theo giờ vẫn phải phân biệt các series này. Nếu dimension bị thiếu hoặc mapping sai, kết quả có thể gộp các nguồn khác nhau ngoài ý muốn.

### 6.6. Chọn interval theo câu hỏi

| Câu hỏi | Interval gợi ý để benchmark |
|---|---|
| CPU spike trong 15 phút gần nhất | Raw hoặc 10s |
| Xu hướng CPU theo giờ trong tháng | 1h |
| So sánh tải theo ngày trong quý | 1d |
| Tổng quan theo tháng nhiều năm | 1d hoặc interval dài hơn theo mô hình lưu trữ |

Các giá trị chỉ là điểm bắt đầu. Nếu cần điều tra spike ngắn, không xóa raw data quá sớm.

### 6.7. Downsampling không phải compression đơn thuần

Compression làm giảm dung lượng biểu diễn nhưng giữ nội dung logic. Downsampling thay đổi tập điểm dữ liệu bằng cách tổng hợp nhiều mẫu.

Có thể dùng cả compression và downsampling:
- Compression tối ưu dung lượng segment.
- Downsampling giảm số điểm dữ liệu.
- Retention xóa dữ liệu khi hết thời hạn.

## 7. Thiết kế ILM policy cho TSDS

### 7.1. Vòng đời mẫu

Một policy đơn giản:

| Phase | Điều kiện | Action |
|---|---|---|
| Hot | Đang ghi | Rollover khi đạt 1 ngày hoặc 30 GB/primary shard |
| Warm | 7 ngày sau rollover | Downsample thành 1 giờ |
| Delete | 90 ngày sau rollover | Xóa backing index đã qua lifecycle |

Trong mô hình này, data stream tiếp tục nhận dữ liệu vào write backing index mới. Backing index cũ được ILM xử lý độc lập.

### 7.2. Tạo ILM policy

Tạo policy:

```http
PUT /_ilm/policy/metrics-retention-008
{
  "policy": {
    "phases": {
      "hot": {
        "actions": {
          "rollover": {
            "max_age": "1d",
            "max_primary_shard_size": "30gb"
          }
        }
      },
      "warm": {
        "min_age": "7d",
        "actions": {
          "downsample": {
            "fixed_interval": "1h"
          }
        }
      },
      "delete": {
        "min_age": "90d",
        "actions": {
          "delete": {}
        }
      }
    }
  }
}
```

Policy chỉ là cấu hình. Nó chưa tác động lên index cho tới khi được gắn vào index template hoặc index settings phù hợp.

### 7.3. Giải thích policy

Hot phase:
- Index nhận dữ liệu mới.
- Rollover khi đạt max_age hoặc max_primary_shard_size.
- Write backing index mới tiếp tục nhận event.

Warm phase:
- Bắt đầu khi index đủ 7 ngày theo lifecycle age.
- Downsample dữ liệu TSDS theo fixed interval 1h.
- Dữ liệu tổng hợp tiếp tục được giữ để truy vấn xu hướng.

Delete phase:
- Khi index đạt 90 ngày theo lifecycle age, ILM xóa index.
- Nếu cần retention lâu hơn, điều chỉnh mốc delete và kiểm tra snapshot/legal hold.

Downsample action chỉ phù hợp với time series indices đáp ứng điều kiện của Elasticsearch. Không gắn policy này vào index log thông thường không có TSDS mapping rồi mong action tự parse field.

### 7.4. Một policy khác cho log không phải TSDS

Với log thông thường, có thể dùng rollover và delete mà không có downsample:

```http
PUT /_ilm/policy/log-retention-008
{
  "policy": {
    "phases": {
      "hot": {
        "actions": {
          "rollover": {
            "max_age": "1d",
            "max_primary_shard_size": "40gb"
          }
        }
      },
      "delete": {
        "min_age": "30d",
        "actions": {
          "delete": {}
        }
      }
    }
  }
}
```

Không dùng downsample cho log chỉ vì log có timestamp. Downsampling cần time-series semantics và metric mapping phù hợp.

## 8. Tạo TSDS index template

### 8.1. Mapping và settings

Tạo index template cho data stream:

```http
PUT /_index_template/metrics-ts-template-008
{
  "index_patterns": ["metrics-ts-008*"],
  "data_stream": {},
  "template": {
    "settings": {
      "index.mode": "time_series",
      "index.routing_path": [
        "host.name",
        "service.name",
        "cloud.region"
      ],
      "index.lifecycle.name": "metrics-retention-008"
    },
    "mappings": {
      "properties": {
        "@timestamp": {
          "type": "date"
        },
        "host.name": {
          "type": "keyword",
          "time_series_dimension": true
        },
        "service.name": {
          "type": "keyword",
          "time_series_dimension": true
        },
        "cloud.region": {
          "type": "keyword",
          "time_series_dimension": true
        },
        "cpu.usage.pct": {
          "type": "double",
          "time_series_metric": "gauge"
        },
        "memory.used.bytes": {
          "type": "long",
          "time_series_metric": "gauge"
        },
        "requests.total": {
          "type": "long",
          "time_series_metric": "counter"
        }
      }
    }
  }
}
```

Template gắn ILM policy vào backing indices mới và đặt index mode là time_series. Dimensions dùng keyword trong ví dụ; metrics dùng kiểu số cùng metric semantics.

### 8.2. Vì sao routing_path khớp dimensions?

routing_path chỉ định dimensions được dùng để phân phối series vào shard. Các field được chọn phải phù hợp với dimensions khai báo trong mapping.

Routing giúp dữ liệu của cùng một series được phân phối nhất quán. Tuy nhiên, thêm quá nhiều dimension vào routing path có thể làm tăng cardinality và ảnh hưởng cân bằng shard.

### 8.3. Tạo data stream

Sau khi template tồn tại:

```http
PUT /_data_stream/metrics-ts-008
```

Kiểm tra:

```http
GET /_data_stream/metrics-ts-008
```

Response cho biết data stream và danh sách backing indices. Kiểm tra template được áp dụng đúng trước khi gửi dữ liệu lớn.

### 8.4. Ghi dữ liệu mẫu

Ghi một vài mẫu:

```http
POST /metrics-ts-008/_doc
{
  "@timestamp": "2026-11-29T09:00:00Z",
  "host.name": "node-01",
  "service.name": "catalog-api",
  "cloud.region": "ap-southeast-1",
  "cpu.usage.pct": 0.35,
  "memory.used.bytes": 4294967296,
  "requests.total": 1200
}
POST /metrics-ts-008/_doc
{
  "@timestamp": "2026-11-29T09:00:10Z",
  "host.name": "node-01",
  "service.name": "catalog-api",
  "cloud.region": "ap-southeast-1",
  "cpu.usage.pct": 0.42,
  "memory.used.bytes": 4311744512,
  "requests.total": 1210
}
POST /metrics-ts-008/_doc
{
  "@timestamp": "2026-11-29T09:00:20Z",
  "host.name": "node-01",
  "service.name": "catalog-api",
  "cloud.region": "ap-southeast-1",
  "cpu.usage.pct": 0.38,
  "memory.used.bytes": 4328521728,
  "requests.total": 1225
}
```

Dữ liệu chỉ để minh họa. Trong production, counter cần có semantics nhất quán, bao gồm cách xử lý reset/restart của process.

### 8.5. Kiểm tra mapping và document

```http
GET /metrics-ts-008/_mapping
GET /metrics-ts-008/_search
{
  "size": 10,
  "sort": [
    { "@timestamp": "asc" }
  ]
}
```

Kiểm tra:
- @timestamp là date.
- Dimension fields có time_series_dimension.
- Metric fields có time_series_metric.
- Data stream có backing index.
- ILM policy được gắn lên backing index.

### 8.6. Kiểm tra template trước khi mở rộng

Có thể đọc template đã lưu:

```http
GET /_index_template/metrics-ts-template-008
```

Nếu cluster hỗ trợ simulate index template, dùng API simulate để xem cấu hình cuối cùng trước khi tạo data stream. Đặc biệt kiểm tra template priority và component templates nếu hệ thống có nhiều template trùng pattern.

## 9. Downsampling trong ILM

### 9.1. Vì sao phải rollover trước?

Downsample không nên chạy trên write index đang nhận dữ liệu. Rollover tạo backing index mới cho luồng ghi, để backing index cũ trở thành mục tiêu lifecycle.

ILM thực hiện action theo trạng thái và điều kiện phase. Do đó, policy cần rollover trước khi downsample.

### 9.2. Downsample action

Cấu hình cơ bản:

```json
{
  "downsample": {
    "fixed_interval": "1h"
  }
}
```

ILM downsample action áp dụng cho time series indices phù hợp. Elasticsearch tạo dữ liệu tổng hợp theo interval, giữ dimension và metric semantics để truy vấn lịch sử.

Không coi downsample action là processor ingest. Nó là lifecycle action trên index đã được rollover.

### 9.3. Nhiều mức độ phân giải

Có thể thiết kế:
- Raw: giữ mẫu gốc trong giai đoạn hot.
- Hourly: downsample thành 1h khi sang warm.
- Daily: nếu cần, tiếp tục giảm độ phân giải ở một giai đoạn sau khi đã kiểm tra khả năng downsample tiếp trên phiên bản cluster.
- Delete: xóa khi hết retention.

Mỗi lần giảm độ phân giải làm mất thêm chi tiết. Trước khi triển khai nhiều tầng, benchmark kết quả truy vấn và kiểm tra tính tương thích của interval.

### 9.4. Không downsample quá sớm

Nếu downsample sau vài phút, spike ngắn hoặc sự kiện bất thường có thể không còn đủ dữ liệu để điều tra. Chọn warm min_age dựa trên:
- Thời gian đội vận hành thường cần điều tra.
- Chu kỳ phát hiện sự cố.
- Yêu cầu báo cáo.
- SLA và compliance.
- Chi phí lưu trữ raw.

### 9.5. Query trên dữ liệu downsample

Sau downsampling, query theo timestamp và dimensions vẫn có thể phục vụ xu hướng dài hạn. Tuy nhiên, kết quả là thống kê theo interval, không phải từng mẫu raw.

Ví dụ dashboard theo giờ nên hiển thị rõ dữ liệu là hourly aggregate. Không gắn nhãn dữ liệu downsample là raw measurement.

### 9.6. Downsampling và average

Với gauge, dữ liệu tổng hợp có thể lưu sum và value_count. Trung bình có thể tính từ tổng chia số lượng mẫu; không nên lấy trung bình của các giá trị trung bình nếu mỗi bucket có số lượng mẫu khác nhau.

Ví dụ:
- Bucket A: sum 100, count 10, average 10.
- Bucket B: sum 300, count 30, average 10.
- Average gộp phải là (100 + 300) / (10 + 30) = 10.

Đối với các metric cần percentile, histogram hoặc phân phối, hãy kiểm tra loại metric và thông tin tổng hợp được giữ lại. Không giả định mọi percentile raw có thể được tái tạo chính xác sau downsample.

## 10. Theo dõi ILM và xử lý sự cố

### 10.1. Kiểm tra trạng thái ILM

Kiểm tra ILM service:

```http
GET /_ilm/status
```

Kiểm tra data stream và backing indices:

```http
GET /_data_stream/metrics-ts-008
```

Lấy danh sách index:

```http
GET /_cat/indices/.ds-metrics-ts-008-*?v
```

Sau khi lấy tên backing index từ data stream, kiểm tra lifecycle execution:

```http
GET /.ds-metrics-ts-008-*/_ilm/explain
```

Response explain cho biết phase, action, step, thời điểm chuyển phase và lỗi nếu policy bị dừng.

### 10.2. Policy bị mắc kẹt

Nguyên nhân thường gặp:
- Cluster thiếu node phù hợp với tier allocation.
- Disk watermark hoặc shard allocation issue.
- Snapshot repository không sẵn sàng.
- Mapping không đáp ứng điều kiện downsample.
- Index vẫn là write index.
- Action thất bại do cấu hình/phiên bản không tương thích.
- ILM service bị stop hoặc cluster state chưa ổn định.

Đọc step và error trong explain trước khi retry. Không xóa index hoặc chỉnh policy tùy tiện chỉ để làm mất trạng thái ERROR.

### 10.3. Retry lifecycle step

Khi nguyên nhân lỗi đã được sửa, Elasticsearch cung cấp thao tác retry policy execution cho index bị ERROR. Kiểm tra API và quyền trên phiên bản đang dùng, sau đó retry đúng index.

Không retry lặp đi lặp lại khi nguyên nhân chưa được xử lý; action có thể thất bại tiếp và làm tăng thời gian khôi phục.

### 10.4. Thay đổi policy đang chạy

ILM policy có thể được cập nhật. Index đang quản lý sẽ tiếp tục theo policy đã gắn và phase execution tương ứng; các thay đổi phase/action cần được hiểu theo cơ chế policy version và cached phase definition của Elasticsearch.

Sau khi sửa policy, kiểm tra explain để xác nhận index thực sự đang đi theo cấu hình mong muốn. Đừng giả định thay đổi JSON policy sẽ lập tức đảo ngược action đã chạy.

### 10.5. Dữ liệu đến trễ

Một event có @timestamp cũ có thể đến sau khi backing index tương ứng đã rollover hoặc downsample. Cần xác định:
- Chấp nhận event trễ vào write index hiện tại hay không.
- Có cần backfill vào index lịch sử không.
- Index time bounds/routing của TSDS có cho phép timestamp đó không.
- Dữ liệu đã downsample có cần được rebuild từ nguồn raw không.

Đối với event đến trễ quan trọng, giữ nguồn gốc raw hoặc có quy trình backfill riêng thay vì kỳ vọng lifecycle tự sửa dữ liệu tổng hợp đã tạo.

## 11. Data Stream Lifecycle và ILM

### 11.1. Data Stream Lifecycle

Elasticsearch có cơ chế Data Stream Lifecycle cho việc quản lý vòng đời data stream với cấu hình retention đơn giản hơn trong các phiên bản hỗ trợ.

Cơ chế này phù hợp khi yêu cầu chính là tự động giữ/xóa dữ liệu của data stream mà không cần toàn bộ phase/action của ILM.

### 11.2. Chọn cơ chế phù hợp

| Nhu cầu | Cơ chế nên đánh giá |
|---|---|
| Rollover, nhiều phase và tier migration | ILM |
| Downsample TSDS theo lifecycle action | ILM với phiên bản hỗ trợ |
| Retention đơn giản cho data stream | Data Stream Lifecycle |
| Retention theo từng document chính xác | Job cleanup hoặc thiết kế dữ liệu khác |
| Archive/khôi phục dài hạn | Snapshot lifecycle và repository |

Khả năng cụ thể của Data Stream Lifecycle thay đổi theo phiên bản. Kiểm tra tài liệu cluster trước khi quyết định; không giả định mọi tùy chọn của ILM đều có trong DSL.

### 11.3. Tránh hai bộ điều khiển cạnh tranh

Một data stream nên có một chiến lược lifecycle rõ ràng. Trước khi chuyển từ DSL sang ILM hoặc ngược lại:
- Kiểm tra policy hiện tại.
- Xác định index/backing index đang được quản lý.
- Xác định ai chịu trách nhiệm rollover, retention và downsample.
- Thử chuyển đổi trên data stream test.
- Kiểm tra trạng thái sau khi chuyển.

Không thiết kế hai policy độc lập cùng cố xóa hoặc thay đổi cùng backing index.

## 12. Snapshot, archive và data tiers

### 12.1. Snapshot khác retention

Snapshot tạo bản sao lưu index/data stream vào repository. Retention xóa dữ liệu khỏi cluster sau thời hạn. Một snapshot còn tồn tại có thể giữ dữ liệu lâu hơn thời hạn online retention.

Cần có policy riêng cho:
- Snapshot frequency.
- Snapshot retention.
- Repository lifecycle.
- Restore testing.
- Xóa snapshot khi hết archive retention.

### 12.2. Warm và cold tiers

Warm/cold tiers giúp phân bổ shard theo tần suất truy cập và chi phí. Khi chuyển phase, ILM có thể phối hợp migrate/allocation action tùy cluster.

Kiểm tra:
- Node có đúng role không.
- Disk còn đủ không.
- Replica và shard allocation có đạt không.
- Search latency chấp nhận được không.
- Snapshot repository có đáp ứng yêu cầu không.

### 12.3. Frozen và searchable snapshots

Frozen tier có thể dùng searchable snapshots để truy vấn dữ liệu ít truy cập mà không giữ toàn bộ bản sao hoạt động như hot/warm. Cấu hình phụ thuộc phiên bản, license và repository.

Đây là lựa chọn cho dữ liệu archive cần truy vấn thỉnh thoảng. Nếu dữ liệu cần search liên tục với latency thấp, frozen có thể không phù hợp.

### 12.4. Restore và khôi phục

Trước khi xóa dữ liệu theo retention:
- Xác minh snapshot thành công.
- Thử restore trong môi trường test.
- Kiểm tra mapping, alias, data stream và template.
- Xác định quy trình replay dữ liệu mới sau thời điểm snapshot.
- Kiểm tra quyền truy cập sau restore.

Snapshot chưa từng được restore thử không phải bằng chứng đầy đủ rằng quy trình phục hồi hoạt động.

## 13. Thiết kế retention policy theo nghiệp vụ

### 13.1. Metrics vận hành

Ví dụ:
- Raw 7 ngày.
- Hourly aggregates tới 90 ngày.
- Daily aggregates tới 1 năm.
- Sau đó xóa nếu không có yêu cầu archive.

Cần kiểm tra việc downsample nhiều tầng có được hỗ trợ và cho kết quả đúng trên phiên bản triển khai. Nếu không, có thể tạo pipeline tổng hợp riêng sang data stream/archive index khác.

### 13.2. Log ứng dụng

Log có thể cần giữ 7–30 ngày tùy môi trường. Log có cấu trúc thời gian nhưng không phải TSDS metrics thì thường dùng rollover + tier migration + delete, không downsample.

### 13.3. Audit và security events

Audit/security events có thể có retention theo quy định và yêu cầu legal hold. Không dùng ví dụ 30/90 ngày mặc định cho loại dữ liệu này. Cần thống nhất với policy bảo mật và chủ sở hữu dữ liệu.

### 13.4. Dữ liệu IoT

Thiết bị IoT có thể gửi mẫu thường xuyên và số lượng thiết bị lớn. Cần:
- Chọn dimensions ổn định.
- Tránh dimension cardinality quá cao.
- Đặt rollover theo volume.
- Downsample theo nhu cầu phân tích.
- Theo dõi dữ liệu đến trễ và thiết bị offline.
- Xác định chính sách xóa thiết bị/tenant.

### 13.5. Retention theo tenant

Nếu tenant có thời hạn lưu khác nhau, một data stream chung với ILM policy duy nhất có thể không đáp ứng. Cân nhắc tách stream/index theo retention class hoặc dùng kiến trúc lưu trữ khác có khả năng áp dụng policy theo tenant.

Không tạo một index cho mỗi tenant nếu số tenant lớn mà chưa tính chi phí shard và cluster state.

## 14. Hiệu năng và chi phí

### 14.1. Số lượng backing indices

Rollover quá thường xuyên tạo nhiều backing indices và shards nhỏ. Rollover quá thưa tạo shard lớn, khó recovery và retention thô hơn.

Chọn ngưỡng dựa trên:
- Ingest rate.
- Số primary shards.
- Kích thước shard mục tiêu.
- Số replica.
- Thời gian recovery.
- Số backing index tối đa trong retention window.

### 14.2. Downsampling giảm số điểm

Nếu một series có 1 mẫu mỗi 10 giây:
- 6 mẫu/phút.
- 360 mẫu/giờ.
- 8.640 mẫu/ngày.

Downsample theo giờ có thể giảm số record đại diện rất mạnh tùy số dimensions và metric fields. Tổng số record sau downsample còn phụ thuộc số series và interval.

### 14.3. Cardinality dimensions

Nếu dimension gồm host, service và region, số series tối đa có thể tăng theo tích số giá trị của các dimension.

Ví dụ:
- 500 host.
- 20 service.
- 3 region.

Số tổ hợp lý thuyết là 30.000 series. Nếu thêm request ID có hàng triệu giá trị, số series có thể tăng đột biến.

Chỉ chọn dimension phục vụ phân biệt series và truy vấn. Những thuộc tính mô tả event đơn lẻ nên cân nhắc để thành field thường, không phải dimension.

### 14.4. Chi phí downsample

Downsampling cần tài nguyên CPU, disk I/O và thời gian xử lý. Nếu nhiều index đồng thời vào warm phase, cluster có thể chịu tải tăng.

Điều phối:
- Rollover lệch thời điểm nếu có thể.
- Theo dõi lifecycle queue và node load.
- Không chạy rebuild/reindex lớn cùng thời điểm nếu thiếu tài nguyên.
- Kiểm tra dung lượng tạm trong lúc downsample.
- Đo search latency trước và sau downsample.

### 14.5. Snapshot và merge

Forcemerge có thể giảm segment count sau khi index không còn ghi, nhưng tiêu tốn I/O và disk tạm. Không chạy force merge trên write index đang hoạt động. Downsampling, force merge và snapshot cần được sắp xếp để tránh cạnh tranh tài nguyên.

## 15. Bảo mật và quản trị dữ liệu

### 15.1. Quyền lifecycle

Tách quyền:
- Ứng dụng ingest: ghi vào data stream.
- Ứng dụng search: đọc dữ liệu được phép.
- Quản trị lifecycle: tạo/sửa ILM policy và index template.
- Backup operator: quản lý snapshot repository và restore.

Không cấp quyền quản trị ILM cho ứng dụng chỉ cần ghi metrics.

### 15.2. Dữ liệu nhạy cảm trong metrics/logs

Không đưa token, password, session ID hoặc thông tin cá nhân vào labels/dimensions. Dimension cardinality cao vừa tốn tài nguyên vừa có thể làm lộ dữ liệu nhận dạng.

Áp dụng redaction trước khi ingest và kiểm soát ai có quyền truy vấn raw data.

### 15.3. Xóa dữ liệu và audit

Policy delete cần được kiểm tra như một thao tác dữ liệu quan trọng:
- Xác nhận retention period.
- Kiểm tra policy gắn đúng stream.
- Có snapshot nếu yêu cầu.
- Theo dõi backing indices sẽ bị xóa.
- Lưu audit trail của thay đổi policy.
- Có quy trình ngoại lệ/legal hold.

Không rút ngắn retention trên production mà không đánh giá tác động tới compliance và khả năng điều tra.

## 16. Thực hành: xây data stream có retention và downsampling

Bài lab dùng Kibana Dev Tools Console. Các tên resource hậu tố 008 được dành riêng cho ví dụ. Nếu đã tồn tại, chọn tên mới và thay nhất quán.

### 16.1. Preflight

Kiểm tra ILM và data stream:

```http
GET /_ilm/status
GET /_ilm/policy/metrics-retention-008
GET /_index_template/metrics-ts-template-008
GET /_data_stream/metrics-ts-008
```

Nếu resource đã tồn tại, xem cấu hình trước khi cập nhật. Không xóa policy/data stream có thể đang được workload khác sử dụng.

### 16.2. Tạo policy

Chạy request tạo metrics-retention-008 ở mục 7.2. Đọc lại policy:

```http
GET /_ilm/policy/metrics-retention-008
```

Xác nhận:
- Hot rollover có max_age và max_primary_shard_size.
- Warm downsample dùng fixed_interval 1h.
- Delete phase dùng min_age 90d.

### 16.3. Tạo template và data stream

Tạo template metrics-ts-template-008 ở mục 8.1, sau đó tạo stream:

```http
PUT /_data_stream/metrics-ts-008
GET /_data_stream/metrics-ts-008
```

Kiểm tra backing index đầu tiên có index.mode=time_series và lifecycle policy đúng.

### 16.4. T01 — Ghi metrics

```http
POST /metrics-ts-008/_bulk
{"create":{}}
{"@timestamp":"2026-11-29T09:00:00Z","host.name":"node-01","service.name":"catalog-api","cloud.region":"ap-southeast-1","cpu.usage.pct":0.35,"memory.used.bytes":4294967296,"requests.total":1200}
{"create":{}}
{"@timestamp":"2026-11-29T09:00:10Z","host.name":"node-01","service.name":"catalog-api","cloud.region":"ap-southeast-1","cpu.usage.pct":0.42,"memory.used.bytes":4311744512,"requests.total":1210}
{"create":{}}
{"@timestamp":"2026-11-29T09:00:20Z","host.name":"node-02","service.name":"search-api","cloud.region":"ap-southeast-1","cpu.usage.pct":0.68,"memory.used.bytes":8589934592,"requests.total":980}
```

Kiểm tra response Bulk có errors=false và từng item thành công. Bulk dùng create action vì data stream append-only.

### 16.5. T02 — Kiểm tra document và dimensions

```http
GET /metrics-ts-008/_search
{
  "size": 10,
  "query": {
    "range": {
      "@timestamp": {
        "gte": "2026-11-29T00:00:00Z",
        "lt": "2026-11-30T00:00:00Z"
      }
    }
  },
  "sort": [
    { "@timestamp": "asc" }
  ]
}
```

Expected:
- Có ba document.
- node-01/catalog-api và node-02/search-api là hai series khác nhau.
- cpu.usage.pct và memory.used.bytes là metric fields.
- @timestamp được parse thành date.

### 16.6. T03 — Aggregation theo host

```http
GET /metrics-ts-008/_search
{
  "size": 0,
  "aggs": {
    "by_host": {
      "terms": {
        "field": "host.name"
      },
      "aggs": {
        "avg_cpu": {
          "avg": {
            "field": "cpu.usage.pct"
          }
        }
      }
    }
  }
}
```

Kết quả cho thấy mức CPU trung bình theo host trong dữ liệu mẫu. Khi dữ liệu đã downsample, cần hiểu rằng kết quả phản ánh thống kê tổng hợp chứ không phải từng mẫu ban đầu.

### 16.7. T04 — Kiểm tra lifecycle

Lấy data stream để tìm tên backing index:

```http
GET /_data_stream/metrics-ts-008
```

Sau đó dùng tên index được trả về:

```http
GET /.ds-metrics-ts-008-*/_ilm/explain
```

Trong môi trường lab, policy có min_age tính bằng ngày nên action warm/delete sẽ chưa chạy ngay. Đây là hành vi mong đợi. Không chỉnh retention production xuống vài giây chỉ để ép lab chạy.

### 16.8. T05 — Thử rollover trong môi trường test

Rollover thủ công có thể dùng để kiểm tra backing index mới nếu phiên bản và loại data stream hỗ trợ endpoint tương ứng. Ví dụ:

```http
POST /metrics-ts-008/_rollover
```

Kiểm tra lại data stream để thấy backing index mới. Thao tác này thay đổi write index, do đó chỉ chạy trên stream lab riêng. Không thực hiện rollover thủ công trên production chỉ để thử nghiệm.

### 16.9. T06 — Kiểm tra downsample readiness

Trước khi downsample, xác minh:
- Index là TSDS.
- Index đã rollover và không còn là write index.
- Dimensions và metric fields có mapping đúng.
- fixed_interval hợp lệ với độ phân giải hiện tại.
- Cluster có đủ disk và tài nguyên xử lý.
- ILM policy đang ở phase/action dự kiến.

Không thể chứng minh downsample action chỉ bằng một query search; cần kiểm tra lifecycle explain sau khi action thực thi.

### 16.10. T07 — Kiểm tra policy và trạng thái lỗi

```http
GET /_ilm/policy/metrics-retention-008
GET /_ilm/status
GET /.ds-metrics-ts-008-*/_ilm/explain
```

Expected:
- Policy tồn tại.
- ILM service đang chạy.
- Explain trả phase/action/step cho backing indices.
- Index mới có thể ở hot phase và chờ rollover condition.

### 16.11. T08 — Xóa resource lab

Chỉ xóa resource lab do chính bạn tạo và sau khi hoàn thành kiểm tra. Nếu muốn dọn data stream:

```http
DELETE /_data_stream/metrics-ts-008
```

Xóa data stream sẽ xóa các backing indices của stream. Không chạy request này nếu stream đang chứa dữ liệu cần giữ.

Nếu cần giữ data stream nhưng bỏ template/policy, kiểm tra index settings và policy references trước khi xóa tài nguyên quản trị.

### 16.12. Bảng kết quả lab

| Test | Mục tiêu | Kết quả cần xác nhận |
|---|---|---|
| T01 | Bulk ingest | Ba metric documents được ghi thành công |
| T02 | Search theo thời gian | Timestamp và dimensions đúng |
| T03 | Aggregation | Tính avg CPU theo host |
| T04 | Lifecycle explain | Nhìn thấy phase/action/step |
| T05 | Rollover test | Tạo backing index mới trong lab |
| T06 | Downsample readiness | TSDS, mapping và interval phù hợp |
| T07 | Policy status | Policy và ILM status được xác nhận |
| T08 | Cleanup | Chỉ xóa đúng data stream lab |

## 17. Lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Không tạo được data stream | Thiếu template có data_stream | Tạo template đúng pattern trước |
| Mapping TSDS lỗi | Dimension/metric field khai báo không hợp lệ | Kiểm tra field type và time_series attributes |
| Document thiếu @timestamp | Payload không có timestamp field | Chuẩn hóa timestamp trước ingest |
| Rollover không chạy | Chưa đạt điều kiện hoặc ILM không hoạt động | Kiểm tra policy, status và explain |
| Backing index quá lớn | Rollover threshold quá cao hoặc ingest tăng | Điều chỉnh max_primary_shard_size/max_age |
| Nhiều shard nhỏ | Rollover quá thường xuyên hoặc shard count cao | Tối ưu shard và rollover window |
| Downsample thất bại | Index không phải TSDS hoặc chưa đủ điều kiện | Kiểm tra mode, mapping và write state |
| Downsample interval không hợp lệ | Interval không tương thích độ phân giải hiện tại | Chọn fixed interval hợp lệ theo version |
| Dashboard thiếu spike | Raw data đã downsample quá sớm | Giữ raw lâu hơn hoặc giảm interval |
| Metric average sai | Gộp trung bình của các bucket thay vì sum/count | Tính weighted average từ tổng và count |
| Retention xóa sớm/muộn | Nhầm min_age với event timestamp | Tính theo rollover/index lifecycle age |
| Dữ liệu cũ vẫn tồn tại | Backing index chưa đạt delete phase | Kiểm tra explain và retention age |
| ILM ERROR | Tier, disk, snapshot hoặc action failure | Đọc step/error rồi xử lý nguyên nhân |
| Event đến trễ không vào đúng index | Timestamp cũ và write/index time bounds | Thiết kế late-arrival/backfill strategy |
| Snapshot không khôi phục được | Chưa test restore hoặc thiếu template | Thực hiện restore drill và kiểm tra metadata |
| Cardinality tăng bất thường | Dimension chứa ID duy nhất mỗi event | Loại dimension không cần thiết |

### Checklist trước khi đưa policy vào production

```text
[ ] Xác định retention theo nghiệp vụ và compliance?
[ ] Phân biệt event time với index lifecycle age?
[ ] Chọn data stream hay index thông thường đúng mục đích?
[ ] TSDS mapping có @timestamp, dimensions và metric semantics?
[ ] Dimension cardinality đã được ước lượng?
[ ] Rollover dựa trên tuổi và kích thước primary shard?
[ ] Downsample chỉ áp dụng cho TSDS đủ điều kiện?
[ ] fixed_interval phù hợp độ phân giải và truy vấn?
[ ] Giữ raw data đủ lâu để điều tra sự cố?
[ ] Đã đánh giá sai số retention theo rollover window?
[ ] Warm/cold/frozen tier có node và repository phù hợp?
[ ] Snapshot đã được restore thử?
[ ] Đã kiểm tra _ilm/explain trên backing indices?
[ ] Có cảnh báo khi ILM vào ERROR hoặc ingest bị từ chối?
[ ] Có kế hoạch cho late-arriving events và backfill?
[ ] Có quy trình legal hold và ngoại lệ retention?
[ ] Đã thử policy trên data stream lab trước production?
```

## 18. Tích hợp Java / Spring Data Elasticsearch

Trong ứng dụng Java, nên xem data stream, mapping, ILM policy và index template là hạ tầng dữ liệu được quản lý cùng deployment. Business service tập trung ghi event và truy vấn; lifecycle được cluster thực thi tự động.

### 18.1. DTO cho metric event

Một DTO có thể chứa:
- timestamp
- hostName
- serviceName
- region
- cpuUsagePct
- memoryUsedBytes
- requestsTotal

Chuyển đổi DTO sang document theo mapping đã định nghĩa. Đảm bảo timestamp là thời điểm đo và counter có semantics nhất quán.

### 18.2. Ghi vào data stream

Ứng dụng có thể dùng Elasticsearch Java API Client để gửi create/index request vào tên data stream. Với data stream append-only, create action phù hợp cho document mới.

Pseudo code:

```java
Map<String, Object> metric = Map.of(
    "@timestamp", "2026-11-29T09:00:00Z",
    "host.name", "node-01",
    "service.name", "catalog-api",
    "cloud.region", "ap-southeast-1",
    "cpu.usage.pct", 0.35,
    "memory.used.bytes", 4294967296L,
    "requests.total", 1200L
);

CreateRequest<Map<String, Object>> request =
    CreateRequest.of(builder -> builder
        .index("metrics-ts-008")
        .document(metric));

client.create(request);
```

Đây là pseudo code định hướng; tên class và builder phụ thuộc phiên bản Java API Client. Kiểm tra dependency tương thích với Elasticsearch cluster.

### 18.3. ILM không chạy trong ứng dụng

Không cần scheduler Java tự xóa index khi ILM đã quản lý policy. Nếu ứng dụng tự xóa song song, có thể xảy ra xung đột với lifecycle execution.

Ứng dụng nên:
- Ghi vào data stream.
- Không hard-code backing index.
- Theo dõi lỗi ingest và bulk response.
- Đưa metric event đến đúng timestamp/dimensions.
- Không tự thay mapping hoặc lifecycle policy trong business request.

### 18.4. Quản lý policy khi deploy

Có thể quản lý ILM policy và index template bằng:
- Deployment scripts.
- Infrastructure as Code.
- Migration job có version.
- Công cụ quản trị schema.

Khi thay policy:
1. Kiểm tra policy hiện tại.
2. Review diff.
3. Áp dụng thay đổi.
4. Kiểm tra template và backing index.
5. Kiểm tra ILM explain.
6. Theo dõi action sau rollout.

### 18.5. Integration tests cần có

- Template tạo data stream đúng.
- Mapping dimension/metric hợp lệ.
- Event có timestamp và values đúng kiểu.
- Bulk/create ghi được vào data stream.
- Search filter theo thời gian và dimensions.
- Aggregation theo metric hoạt động.
- ILM policy gắn lên backing index.
- Rollover tạo backing index mới.
- Downsample action được cluster hỗ trợ và thực thi trên TSDS test.
- Delete phase hoạt động theo retention age.
- Snapshot restore giữ được template/mapping cần thiết.

## 19. Câu hỏi tự kiểm tra

1. Vì sao dữ liệu chuỗi thời gian cần retention policy?
2. Rollover khác downsampling như thế nào?
3. Data stream ghi dữ liệu vào đâu?
4. Backing index là gì?
5. TSDS khác data stream thông thường ở điểm nào?
6. Dimension xác định điều gì trong một time series?
7. Metric field khác dimension như thế nào?
8. Gauge và counter biểu diễn dữ liệu khác nhau ra sao?
9. Vì sao không nên dùng request ID làm dimension?
10. ILM min_age được tính theo thời điểm nào?
11. Vì sao retention index-level không xóa từng event đúng theo @timestamp?
12. Khi nào cần retention theo từng document?
13. Downsampling làm mất loại thông tin nào?
14. Vì sao cần giữ raw data trước khi downsample?
15. Downsample interval ảnh hưởng tới dashboard như thế nào?
16. Vì sao phải rollover trước khi ILM downsample?
17. Data Stream Lifecycle và ILM khác nhau ở mục đích nào?
18. Cần kiểm tra gì khi ILM bị ERROR?
19. Snapshot khác retention như thế nào?
20. Ứng dụng Java nên tương tác với data stream và ILM ra sao?

**Đáp án định hướng:**

1. Để giới hạn dung lượng và chi phí lưu trữ theo giá trị dữ liệu.
2. Rollover tạo backing index mới; downsampling tổng hợp các mẫu trong index cũ.
3. Vào backing index hiện tại do Elasticsearch quản lý.
4. Index vật lý chứa một phần dữ liệu của data stream.
5. TSDS có time series mode cùng dimension/metric semantics.
6. Phân biệt một series cụ thể như host/service.
7. Dimension nhận diện series; metric chứa giá trị được đo.
8. Gauge có thể tăng/giảm; counter là bộ đếm tích lũy và có thể reset.
9. Cardinality cao làm tăng số series và chi phí.
10. Tuổi lifecycle của index, thường tính từ rollover với index đã rollover.
11. Vì ILM delete xóa nguyên backing index, không lọc từng document theo event timestamp.
12. Khi yêu cầu retention chính xác theo timestamp của từng event.
13. Mẫu gốc và thứ tự/chi tiết bên trong interval.
14. Để điều tra spike và tái xử lý khi cần.
15. Interval lớn làm dữ liệu mượt hơn nhưng không còn chi tiết ngắn hạn.
16. Để index cũ không còn là write index đang nhận dữ liệu.
17. DSL đơn giản hóa lifecycle data stream; ILM cung cấp phase/action quản lý index chi tiết hơn.
18. Explain phase/action/step/error, tier allocation, disk, snapshot và điều kiện TSDS.
19. Snapshot là bản backup; retention là thời hạn giữ dữ liệu online.
20. Ghi event qua data stream; để cluster quản lý rollover, downsample và delete theo policy.

## 20. Ghi nhớ

**Retention quyết định khi nào dữ liệu hết hạn; downsampling quyết định dữ liệu cũ còn được giữ ở độ phân giải nào; rollover tạo ranh giới index để lifecycle xử lý an toàn.** Với metrics, TSDS cung cấp timestamp, dimensions và metric semantics để Elasticsearch hiểu series và tổng hợp dữ liệu. ILM có thể phối hợp hot rollover, warm downsample và delete phase; thời gian phase của index đã rollover được tính theo lifecycle age của index, không phải timestamp riêng của từng document.

Hãy giữ raw data đủ lâu cho điều tra, chọn dimension có cardinality hợp lý, benchmark downsample interval theo truy vấn thực tế và kiểm tra lifecycle bằng _ilm/explain. Kết hợp snapshot/restore, data tiers và legal hold theo yêu cầu lưu trữ. Trong Java/Spring Data Elasticsearch, ghi qua tên data stream và để ILM quản lý backing indices thay vì tự xóa index trong business code.

