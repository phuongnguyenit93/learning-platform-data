# Snapshot Lifecycle Management và chính sách lưu giữ

Snapshot Lifecycle Management (SLM) tự động hóa việc tạo snapshot của Elasticsearch theo lịch và quản lý thời hạn lưu giữ. Thay vì chờ đến khi có sự cố mới tạo bản sao lưu, quản trị viên định nghĩa snapshot repository, lịch chạy, phạm vi dữ liệu và retention policy. Elasticsearch thực hiện snapshot định kỳ, ghi nhận trạng thái thành công/thất bại và xóa các snapshot hết hạn theo chính sách.

SLM là một phần của chiến lược backup/recovery. Nó không thay thế việc kiểm tra khả năng restore, quản lý credential của repository hay lập kế hoạch Recovery Point Objective (RPO) và Recovery Time Objective (RTO). Một policy chạy xanh mỗi ngày vẫn chưa đủ nếu repository không thể truy cập trong thảm họa hoặc bản snapshot chưa từng được thử khôi phục.

## 1. Snapshot, repository và SLM

Snapshot là bản sao lưu nhất quán của một hoặc nhiều index, data stream và các phần cluster state được chọn. Snapshot được lưu trong **snapshot repository**, thường là shared filesystem hoặc object storage như S3. Elasticsearch tổ chức snapshot theo cách incremental: các snapshot sau tái sử dụng segment đã có và chỉ lưu phần dữ liệu mới cần thiết. Vì vậy, snapshot hằng ngày không có nghĩa mỗi ngày phải sao chép toàn bộ dữ liệu.

Ba khái niệm cần phân biệt:

| Thành phần | Trách nhiệm | Ví dụ |
|---|---|---|
| Snapshot repository | Lưu dữ liệu snapshot và metadata của repository | Shared filesystem, S3 bucket |
| Snapshot | Một điểm sao lưu được tạo tại một thời điểm | `orders-daily-2026.11.29` |
| Snapshot Lifecycle Management | Lập lịch tạo snapshot và áp dụng retention policy | Snapshot mỗi ngày, giữ trong 30 ngày |

SLM quản lý vòng đời snapshot; Index Lifecycle Management (ILM) quản lý vòng đời index. Hai cơ chế có thể hoạt động cùng lúc nhưng xử lý hai loại tài nguyên khác nhau:

| Cơ chế | Quản lý | Ví dụ hành động |
|---|---|---|
| ILM | Index và data stream backing index | Rollover, shrink, migrate tier, delete index |
| SLM | Snapshot trong repository | Tạo snapshot theo lịch, xóa snapshot hết hạn |

Xóa index bằng ILM không tự động xóa snapshot đã lưu trong repository. Ngược lại, retention của SLM không xóa index đang chạy trong cluster. Cần thiết kế riêng cả retention dữ liệu online lẫn retention bản backup.

## 2. Xác định RPO, RTO và phạm vi sao lưu

Trước khi tạo policy, cần xác định mức mất dữ liệu và thời gian gián đoạn mà ứng dụng có thể chấp nhận:

- **RPO (Recovery Point Objective):** khoảng dữ liệu tối đa có thể mất, tính từ thời điểm backup gần nhất có thể sử dụng.
- **RTO (Recovery Time Objective):** thời gian mục tiêu để khôi phục dịch vụ về trạng thái đáp ứng nghiệp vụ.

Ví dụ, nếu RPO là 24 giờ, snapshot hằng ngày có thể là điểm khởi đầu, nhưng cần tính cả thời gian snapshot thất bại hoặc chạy kéo dài. Nếu RPO là 15 phút, snapshot mỗi ngày không đáp ứng yêu cầu; cần kiến trúc bổ sung như replication hoặc pipeline có khả năng phát lại dữ liệu.

RPO/RTO cần được xác định theo từng nhóm dữ liệu:

| Nhóm dữ liệu | RPO tham khảo | Yêu cầu restore |
|---|---|---|
| Index giao dịch quan trọng | Ngắn, theo yêu cầu nghiệp vụ | Ưu tiên khôi phục nhanh, kiểm tra tính toàn vẹn và mapping |
| Log/metric vận hành | Có thể chấp nhận theo chu kỳ backup dài hơn | Khôi phục theo khoảng thời gian hoặc index cụ thể |
| Dữ liệu lịch sử phục vụ audit | Theo chính sách tuân thủ | Giữ bản backup dài hạn, kiểm tra khả năng đọc lại |
| Cấu hình cluster và security | Theo tần suất thay đổi cấu hình | Có quy trình khôi phục templates, settings, feature state và quyền truy cập |

Phạm vi snapshot phải bao gồm đúng index, data stream, feature state và cluster metadata mà hệ thống cần để hoạt động. Chỉ sao lưu index dữ liệu có thể chưa đủ nếu việc khôi phục còn cần mapping template, ingest pipeline, lifecycle policy hoặc cấu hình bảo mật.

## 3. Chuẩn bị snapshot repository

SLM chỉ có thể tạo snapshot vào repository đã được đăng ký và xác minh. Repository phải được cấu hình trước khi tạo policy.

### Shared filesystem repository

Với repository kiểu `fs`, đường dẫn lưu snapshot phải nằm trong `path.repo` và được mount giống nhau trên các node phù hợp. Ví dụ trong `elasticsearch.yml` của các node liên quan:

```yaml
path.repo:
  - /mnt/es-snapshots
```

Sau khi cập nhật cấu hình cần restart node theo quy trình triển khai. Đăng ký repository:

```http
PUT _snapshot/production-fs
{
  "type": "fs",
  "settings": {
    "location": "/mnt/es-snapshots/production",
    "compress": true
  }
}
```

Đường dẫn cần tồn tại và có quyền đọc/ghi phù hợp với user chạy Elasticsearch. Với cluster nhiều node, tất cả node có thể tham gia snapshot/restore phải nhìn thấy cùng một repository thực sự dùng chung. Nếu mỗi node trỏ đến một thư mục local khác nhau nhưng cùng tên, repository sẽ không hoạt động đúng.

### Object storage repository

Với dữ liệu production, object storage thường thuận tiện hơn vì có thể tách vòng đời backup khỏi máy chủ Elasticsearch. Ví dụ đăng ký S3 repository:

```http
PUT _snapshot/production-s3
{
  "type": "s3",
  "settings": {
    "bucket": "company-es-backups",
    "base_path": "production/elasticsearch",
    "client": "default"
  }
}
```

Credential của S3 client được lưu trong Elasticsearch keystore trên các node cần truy cập repository, ví dụ `s3.client.default.access_key`, `s3.client.default.secret_key` hoặc session token tương ứng. Không ghi access key và secret key vào request đăng ký repository, YAML trong Git hoặc log triển khai. Plugin/repository client và quyền truy cập bucket phải được chuẩn bị theo đúng phiên bản và nền tảng.

### Xác minh repository

Sau khi đăng ký, chạy verify:

```http
POST _snapshot/production-s3/_verify
```

Kiểm tra repository đã đăng ký:

```http
GET _snapshot/production-s3
```

Verify giúp xác nhận các node có thể truy cập repository theo cấu hình hiện tại. Nó không chứng minh rằng snapshot đã được tạo, retention chạy đúng hoặc restore sẽ đáp ứng RTO. Những điều đó cần được kiểm tra bằng snapshot thử và restore diễn tập.

## 4. Tạo snapshot policy với SLM

Một SLM policy gồm lịch chạy, tên snapshot, repository, cấu hình phạm vi snapshot và retention policy. Ví dụ sau tạo snapshot mỗi ngày lúc 01:30 UTC, lấy các index log và đơn hàng, không đưa global cluster state vào snapshot và giữ bản backup theo giới hạn đã định:

```http
PUT _slm/policy/production-daily
{
  "schedule": "0 30 1 * * ?",
  "name": "<production-daily-{now/d}>",
  "repository": "production-s3",
  "config": {
    "indices": ["logs-*", "orders-*"],
    "ignore_unavailable": true,
    "include_global_state": false,
    "metadata": {
      "environment": "production",
      "managed_by": "slm"
    }
  },
  "retention": {
    "expire_after": "30d",
    "min_count": 7,
    "max_count": 60
  }
}
```

Trong ví dụ, biểu thức lịch dùng cú pháp cron của Elasticsearch với trường giây ở đầu. Tên snapshot dùng date math để mỗi lần chạy tạo tên khác nhau theo ngày. Hãy chọn múi giờ và thời điểm chạy phù hợp với cửa sổ backup, tải ingest và thời gian bảo trì của hệ thống.

`indices` nhận tên index, wildcard hoặc data stream phù hợp với cấu hình. `ignore_unavailable: true` cho phép snapshot tiếp tục khi một mục trong danh sách không tồn tại hoặc không khả dụng; cần cân nhắc nếu mọi index đều bắt buộc phải có trong backup. Nếu đặt `false`, lỗi với index không khả dụng có thể khiến snapshot không hoàn tất như mong muốn.

`include_global_state: false` phù hợp khi chỉ muốn backup dữ liệu được chọn và không muốn restore ghi đè global cluster state của cluster đích. Nếu cần bảo vệ cấu hình cluster hoặc feature state, phải thiết kế phạm vi snapshot phù hợp và kiểm tra cách khôi phục riêng cho từng feature. Không mặc định rằng một snapshot chỉ chứa index dữ liệu đã đủ để dựng lại toàn bộ môi trường.

### Chạy policy ngay để kiểm thử

Không cần đợi đến lịch chạy mới kiểm tra policy. Có thể yêu cầu thực thi:

```http
POST _slm/policy/production-daily/_execute
```

API trả về thông tin snapshot được khởi chạy. Snapshot có thể mất thời gian để hoàn thành; theo dõi trạng thái bằng các API ở phần giám sát.

## 5. Thiết kế retention policy

Retention policy quyết định snapshot nào được giữ lại và snapshot nào có thể xóa. SLM hỗ trợ ba giới hạn thường dùng:

| Thuộc tính | Ý nghĩa | Ví dụ |
|---|---|---|
| `expire_after` | Tuổi tối đa của snapshot trước khi đủ điều kiện xóa | `30d` |
| `min_count` | Số snapshot tối thiểu cần giữ lại | `7` |
| `max_count` | Số snapshot tối đa được giữ | `60` |

Các điều kiện phối hợp để retention giữ lại số bản tối thiểu, đồng thời loại snapshot đã quá tuổi hoặc vượt giới hạn số lượng theo policy. Ví dụ `expire_after: 30d`, `min_count: 7` nghĩa là các snapshot trong ít nhất bảy lần gần nhất được bảo vệ khỏi việc xóa chỉ vì tuổi; nếu lịch snapshot bị gián đoạn, các bản gần nhất vẫn có thể được giữ lại. `max_count` giới hạn số bản được tích lũy khi policy chạy đều.

Chọn retention theo RPO/RTO, yêu cầu audit, dung lượng repository và khả năng phục hồi. Không chọn `max_count` quá thấp nếu cần giữ nhiều điểm khôi phục trong thời gian dài. Cũng không đặt `min_count` lớn hơn mức dung lượng có thể duy trì hoặc kỳ vọng số snapshot sẽ có nếu policy mới chạy.

### Ví dụ retention theo nhiều cấp

Một hệ thống có thể dùng hai policy riêng:

| Policy | Lịch | Retention tham khảo | Mục đích |
|---|---|---|---|
| Daily | Mỗi ngày | 30 ngày, tối thiểu 7 bản | Khôi phục vận hành gần đây |
| Weekly | Mỗi tuần | 180 ngày, tối thiểu 8 bản | Khôi phục dài hạn và audit |

Hai policy có thể cùng dùng một repository nhưng cần tên snapshot khác nhau và phạm vi index được xác định rõ. Dữ liệu snapshot là incremental trong repository, nên chi phí lưu trữ thực tế phụ thuộc vào số segment còn được snapshot tham chiếu, không chỉ tổng dung lượng từng snapshot hiển thị riêng lẻ.

### Retention không thay thế chính sách lưu trữ của object storage

Không tự đặt lifecycle rule của S3 hoặc công cụ bên ngoài để xóa object trong thư mục repository theo tuổi. Repository snapshot quản lý metadata và các blob có thể được nhiều snapshot cùng tham chiếu. Xóa object trực tiếp ngoài Elasticsearch có thể làm hỏng repository và khiến snapshot không restore được.

Hãy để SLM xóa snapshot theo retention. Nếu dùng lifecycle/immutability policy của object storage, phải thiết kế tương thích với thời hạn giữ snapshot, quy trình xóa của SLM và tài liệu chính thức của repository type. Không để một lifecycle rule xóa các object mà Elasticsearch vẫn cần.

## 6. Giám sát trạng thái và lịch sử SLM

SLM cần được giám sát như một job production. Một policy tồn tại không có nghĩa snapshot đã chạy thành công. Cần theo dõi operation mode, lần chạy gần nhất, snapshot thành công/thất bại và retention failure.

Kiểm tra trạng thái chung:

```http
GET _slm/status
```

Liệt kê policy:

```http
GET _slm/policy
```

Kiểm tra trạng thái một policy:

```http
GET _slm/policy/production-daily/_status
```

Xem thống kê SLM:

```http
GET _slm/stats
```

Liệt kê snapshot trong repository:

```http
GET _snapshot/production-s3/_all
```

Xem trạng thái một snapshot đang chạy hoặc đã hoàn tất:

```http
GET _snapshot/production-s3/production-daily-2026.11.29/_status
```

Các dấu hiệu cần theo dõi:

- Policy bị stop hoặc SLM không ở operation mode mong muốn.
- `last_success` quá cũ so với lịch chạy.
- `last_failure` thay đổi hoặc snapshot liên tiếp thất bại.
- Thời gian snapshot tăng bất thường và chồng lấn với lịch kế tiếp.
- Retention execution thất bại hoặc số snapshot tăng vượt dự kiến.
- Repository không truy cập được, credential hết hạn hoặc dung lượng/quota object storage gần giới hạn.

Hãy đặt cảnh báo theo thời gian kể từ snapshot thành công gần nhất, không chỉ theo log lỗi. Ví dụ, nếu policy chạy mỗi ngày nhưng `last_success` đã cách 48 giờ, cảnh báo nên được phát ra dù scheduler hiện không báo lỗi rõ ràng.

## 7. Xử lý lỗi snapshot và retention

Khi snapshot thất bại, kiểm tra lỗi theo thứ tự:

1. Repository có đăng ký và verify thành công không?
2. Tất cả node liên quan có thể truy cập filesystem/object storage không?
3. Credential còn hiệu lực và có quyền đọc/ghi/list/delete cần thiết không?
4. Các index/data stream được chọn có tồn tại, mở và khả dụng không?
5. Cluster có shard failed, node rời cluster hoặc recovery kéo dài không?
6. Repository có quota, dung lượng, throttling hoặc lỗi mạng không?
7. Snapshot trước đó có còn chạy, khiến lần kế tiếp bị trễ hoặc bỏ qua không?

Xem trạng thái snapshot và thông tin lỗi:

```http
GET _snapshot/production-s3/_all
GET _slm/stats
GET _cluster/health?pretty
```

Nếu retention không chạy, kiểm tra SLM status, lịch retention, quyền xóa trong repository và lỗi ghi nhận trong SLM stats. Không xóa object bằng tay để giảm dung lượng. Khi repository bị lỗi, khôi phục quyền truy cập và kiểm tra repository trước khi tiếp tục snapshot hoặc retention.

## 8. Restore snapshot và kiểm tra khả năng khôi phục

Snapshot chỉ có giá trị khi có thể restore. Trước khi khôi phục production, nên dùng cluster test hoặc index đích có tên khác để xác minh snapshot và quy trình ứng dụng.

### Liệt kê và xem snapshot

```http
GET _snapshot/production-s3/_all
GET _snapshot/production-s3/production-daily-2026.11.29
```

Xem các index/data stream và trạng thái snapshot, kiểm tra thời gian tạo, phiên bản Elasticsearch, số shard thành công/thất bại và phạm vi dữ liệu.

### Restore vào index tên khác

Nếu index gốc vẫn tồn tại, không thể restore đè trực tiếp lên index đang mở. Có thể đổi tên index trong lúc restore để kiểm tra:

```http
POST _snapshot/production-s3/production-daily-2026.11.29/_restore
{
  "indices": "orders-*",
  "include_global_state": false,
  "rename_pattern": "(.+)",
  "rename_replacement": "restore-$1"
}
```

Sau khi restore, kiểm tra index mới:

```http
GET _cat/indices/restore-*?v
GET restore-orders-*/_count
GET restore-orders-*/_mapping
```

So sánh số document, mapping, settings, dữ liệu theo khoảng thời gian và truy vấn nghiệp vụ. Với data stream hoặc feature state, dùng quy trình restore tương ứng và kiểm tra template/metadata cần thiết.

### Restore để thay thế index hiện có

Nếu cần khôi phục lại tên index cũ trong cùng cluster, quy trình phổ biến là:

1. Dừng hoặc chuyển writer để không phát sinh thay đổi trong lúc khôi phục.
2. Đổi alias hoặc bảo đảm ứng dụng không ghi vào index đang được thay thế.
3. Đóng hoặc xóa index đích theo kế hoạch đã kiểm chứng; restore không ghi đè index đang mở.
4. Gọi restore với tên index mong muốn và chờ shard recovery.
5. Kiểm tra mapping, settings, document count, alias và truy vấn nghiệp vụ.
6. Mở lại traffic và theo dõi indexing/search error.

Không xóa index hiện tại trước khi xác nhận snapshot đúng, repository có thể đọc và phương án rollback đã sẵn sàng. Nếu restore sang cluster khác, bảo đảm phiên bản đích tương thích; snapshot được tạo bởi phiên bản mới hơn không thể restore vào phiên bản Elasticsearch cũ hơn.

## 9. Global state, feature state và khôi phục cluster

Snapshot có thể chứa global cluster state và các feature state tùy cấu hình. Global state có thể bao gồm cấu hình cluster và metadata cần thiết để dựng lại môi trường; feature state lưu dữ liệu thuộc một số tính năng của Elastic Stack. Khi restore, việc đưa global state vào cluster đang chạy có thể tác động đến settings, templates hoặc metadata hiện có.

Vì vậy, cần chọn rõ một trong hai mục tiêu:

- **Khôi phục dữ liệu index:** restore các index/data stream cần thiết, thường đặt `include_global_state: false` để hạn chế tác động lên cluster đích.
- **Khôi phục môi trường/cluster state:** sử dụng snapshot có chứa thành phần metadata/feature state cần thiết và thực hiện trên cluster đích theo quy trình phù hợp, sau khi đánh giá xung đột và quyền truy cập.

Không giả định snapshot index pattern sẽ tự khôi phục mọi cấu hình ứng dụng, security realm, API key, ingest pipeline hoặc lifecycle policy. Hãy lập danh sách những thành phần cần backup và kiểm tra cách snapshot/restore được hỗ trợ cho từng feature ở phiên bản đang chạy.

## 10. Repository dùng chung và cluster disaster recovery

Một snapshot repository có thể được đăng ký trên cluster khác để phục vụ disaster recovery. Tuy nhiên, không để nhiều cluster cùng ghi vào một repository. Mô hình an toàn phổ biến là cluster chính ghi snapshot, còn cluster DR đăng ký repository ở chế độ read-only:

```http
PUT _snapshot/production-s3-dr
{
  "type": "s3",
  "settings": {
    "bucket": "company-es-backups",
    "base_path": "production/elasticsearch",
    "client": "default",
    "readonly": true
  }
}
```

Cluster DR chỉ đọc repository để liệt kê và restore. Không cho cluster DR chạy SLM policy ghi vào cùng repository. Nếu cần backup độc lập từ DR, dùng repository khác với quyền ghi và kế hoạch riêng.

Snapshot repository không phải cơ chế đồng bộ realtime. Thời điểm snapshot gần nhất xác định giới hạn RPO của phương án restore từ backup. Nếu yêu cầu RPO thấp hơn khoảng snapshot, cần kết hợp nguồn dữ liệu có thể phát lại, replication hoặc một kiến trúc recovery bổ sung.

## 11. Diễn tập restore và đo RTO

Một policy chỉ được xem là đáng tin cậy khi tổ chức đã thử khôi phục. Lập lịch diễn tập định kỳ trên môi trường cách ly:

1. Chọn snapshot gần nhất và một snapshot cũ theo yêu cầu retention.
2. Đăng ký repository trên cluster thử nghiệm ở chế độ read-only nếu dùng chung repository.
3. Xác minh repository và liệt kê snapshot có thể restore.
4. Restore index vào tên mới hoặc cluster thử nghiệm.
5. Kiểm tra shard health, mapping, số document, dữ liệu mẫu và truy vấn nghiệp vụ.
6. Ghi lại thời gian từ lúc bắt đầu đến khi ứng dụng có thể sử dụng dữ liệu; đây là số liệu thực tế để so với RTO.
7. Xóa dữ liệu thử nghiệm theo quy trình, không tác động đến repository backup gốc.

Đo riêng thời gian truyền dữ liệu, shard recovery, khởi tạo template/alias và thời gian kiểm thử ứng dụng. Một snapshot có thể restore thành công về mặt Elasticsearch nhưng ứng dụng vẫn chưa sẵn sàng nếu thiếu secret, template, pipeline hoặc cấu hình bên ngoài.

## 12. Checklist xây dựng SLM production

- [ ] Đã xác định RPO, RTO, phạm vi index/data stream và yêu cầu backup cluster/feature state.
- [ ] Đã đăng ký repository với storage bền vững, credential và quyền truy cập phù hợp.
- [ ] Đã chạy repository verify trên cluster.
- [ ] Đã tạo SLM policy với lịch, tên snapshot duy nhất và phạm vi dữ liệu rõ ràng.
- [ ] Đã cấu hình `expire_after`, `min_count`, `max_count` theo retention và dung lượng.
- [ ] Đã thực thi policy thử và xác nhận snapshot hoàn tất.
- [ ] Đã giám sát last success, failure, duration, SLM stats và repository capacity.
- [ ] Đã cấu hình cảnh báo khi snapshot thành công gần nhất quá cũ.
- [ ] Không dùng lifecycle rule bên ngoài để xóa object trực tiếp trong repository.
- [ ] Đã thử restore định kỳ và đo RTO thực tế.
- [ ] Đã kiểm tra repository dùng chung ở chế độ read-only trên cluster DR.
- [ ] Đã lưu runbook khôi phục, quyền truy cập, credential và người chịu trách nhiệm.

SLM giúp tự động hóa lịch snapshot và retention, nhưng độ tin cậy của backup còn phụ thuộc repository, phạm vi dữ liệu, credential, giám sát và khả năng restore. Khi RPO/RTO được xác định rõ, policy được kiểm tra bằng snapshot thực tế và restore được diễn tập định kỳ, snapshot mới trở thành một phần có thể tin cậy của kế hoạch phục hồi Elasticsearch.
