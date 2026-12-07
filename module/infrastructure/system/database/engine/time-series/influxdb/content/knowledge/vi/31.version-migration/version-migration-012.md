# Điều kiện quay lui và xử lý dữ liệu phát sinh trong giai đoạn chuyển đổi

Quay lui (rollback) khi nâng cấp InfluxDB là đưa luồng ghi, truy vấn và vận hành trở lại một trạng thái đã biết là nhất quán. Thao tác đổi URL của client về máy chủ cũ chỉ hoàn tất phần định tuyến. Nếu dữ liệu đã được ghi vào InfluxDB 2.x sau thời điểm chuyển đổi, bản InfluxDB 1.x cũ sẽ không tự có những điểm dữ liệu đó. Nếu không lưu lại và phát lại các lần ghi mới, rollback có thể khiến metrics, số đo cảm biến hoặc sự kiện phát sinh trong giai đoạn chuyển đổi bị mất.

Bài học tập trung vào chuyển InfluxDB 1.x sang InfluxDB OSS 2.10, là phiên bản có hướng dẫn nâng cấp tự động và thủ công được tài liệu InfluxData mô tả. Các nguyên tắc về checkpoint, watermark, nhật ký sự kiện và đối soát cũng áp dụng cho những lần nâng cấp time-series khác, nhưng lệnh và khả năng khôi phục phải được kiểm tra theo đúng phiên bản đích.

## 1. Phân biệt rollback, restore và downgrade

Ba khái niệm này giải quyết ba vấn đề khác nhau:

| Khái niệm | Mục tiêu | Ví dụ trong InfluxDB |
|---|---|---|
| Rollback | Đưa dịch vụ trở về phiên bản và cấu hình vận hành trước cutover | Chuyển client và collector từ 2.10 về 1.x, sau đó đồng bộ các điểm dữ liệu phát sinh |
| Restore | Khôi phục dữ liệu hoặc metadata từ bản sao lưu | Khôi phục bản sao thư mục dữ liệu 1.x trước nâng cấp hoặc chạy influx restore cho một hệ thống 2.x |
| Downgrade | Hạ phiên bản phần mềm hoặc schema theo quy trình được hỗ trợ | influxd downgrade từ InfluxDB 2.10 về một phiên bản 2.x cũ hơn |

Không có một lệnh downgrade tổng quát để biến kho dữ liệu InfluxDB 2.x trở lại kho InfluxDB 1.x. Tài liệu InfluxDB OSS 2.x mô tả influxd downgrade là thao tác hạ metadata schema giữa các bản 2.x. InfluxDB không bảo đảm metadata store đã được bản mới di chuyển có thể mở bằng binary cũ nếu chưa chạy đúng quy trình downgrade. Vì vậy, không khởi động binary 1.x trên thư mục dữ liệu đã được nâng cấp sang cấu trúc 2.x và không xem influxd downgrade là phương án quay về 1.x.

Với nâng cấp tự động 1.x lên 2.10, lệnh influxd upgrade thực hiện chuyển đổi tại chỗ: đọc cấu hình 1.x, chuyển metadata và đường dẫn storage, ghi dữ liệu cùng WAL vào bucket, tạo DBRP mapping và di chuyển một phần thông tin người dùng. Sau khi khởi động, 2.10 còn phải xây dựng lại TSI index. Đây là thay đổi ở cấp lưu trữ và metadata, không phải chỉ thay binary. Hướng dẫn nâng cấp yêu cầu dừng InfluxDB 1.x và sao chép thư mục dữ liệu trước khi chạy lệnh nâng cấp.

Với nâng cấp thủ công, dữ liệu thường được xuất từ 1.x thành line protocol theo từng cặp database/retention policy (DBRP), sau đó ghi vào bucket tương ứng trong 2.10. Cách này cho phép giữ máy chủ 1.x làm nguồn đối chiếu hoặc standby trong thời gian kiểm thử, miễn là quy trình ghi và thời điểm chốt dữ liệu được kiểm soát.

## 2. Những trạng thái phải phân biệt trong giai đoạn chuyển đổi

Hãy xác định rõ hệ thống nào đang là nguồn dữ liệu chuẩn ở từng giai đoạn:

| Giai đoạn | Nguồn dữ liệu chuẩn | Dữ liệu mới được ghi ở đâu? | Có thể quay về 1.x bằng cách đổi endpoint? |
|---|---|---|---|
| Trước migration | InfluxDB 1.x | 1.x | Có, vì 1.x vẫn là hệ thống đang chạy |
| Đang sao chép dữ liệu, chưa cutover | InfluxDB 1.x | 1.x; 2.x chỉ nhận bản sao migration | Có, nhưng cần loại bỏ hoặc làm mới bản thử nghiệm 2.x nếu dữ liệu không còn khớp |
| Cutover đã đóng băng ghi | Checkpoint 1.x và bản sao cuối đã xác nhận | Tạm dừng hoặc xếp hàng ở nguồn ingest | Có, nếu chưa phát sinh ghi độc quyền trên 2.x |
| Sau cutover, chỉ 2.x nhận ghi | InfluxDB 2.x | 2.x | Chỉ khi có nhật ký để phát lại hoặc chấp nhận mất phần dữ liệu chưa đồng bộ |
| Giai đoạn dual-write | Nhật ký sự kiện hoặc nguồn ingest có sequence | Cả 1.x và 2.x | Có điều kiện; phải kiểm tra xác nhận ghi của từng đích và đối soát |
| Rollback đã hoàn tất | InfluxDB 1.x sau khi replay và kiểm tra | 1.x | Có; tiếp tục giữ 2.x ở chế độ cô lập để điều tra |

Không nên để hai hệ thống cùng được xem là nguồn chuẩn mà không có quy tắc phân xử. Nếu hai phía nhận các giá trị khác nhau cho cùng một điểm, kết quả phụ thuộc thứ tự replay và khóa định danh điểm dữ liệu.

### Các mốc thời gian và watermark

Đặt tên cho các mốc trước khi chuyển đổi:

- **T_backup**: thời điểm tạo checkpoint nhất quán của InfluxDB 1.x.
- **T0**: mốc cuối của dữ liệu đã được xác nhận có mặt đầy đủ trên 2.x trước khi mở ghi production.
- **T1**: mốc cuối của dữ liệu phát sinh trên 2.x khi quyết định rollback.
- **Event watermark**: số thứ tự hoặc ID cuối cùng đã được xử lý thành công trong nhật ký ingest.

Timestamp giúp chia dữ liệu theo thời gian, nhưng sequence hoặc event ID từ nguồn phát sinh đáng tin cậy hơn khi cần chứng minh không bỏ sót sự kiện. Nhiều sự kiện có thể cùng timestamp; đồng hồ của máy gửi cũng có thể lệch. Nếu hệ thống không có sequence, hãy kết hợp timestamp UTC, định danh nguồn và một khoảng chồng lấn để đối soát, đồng thời chấp nhận rằng đây không phải bằng chứng exactly-once.

## 3. Điều kiện để kích hoạt rollback

Rollback phải dựa trên tiêu chí được thống nhất trước khi cutover. Không đợi đến khi người dùng báo dashboard trống mới xác định ngưỡng.

| Nhóm kiểm tra | Dấu hiệu cần xem xét rollback | Bằng chứng cần thu thập |
|---|---|---|
| Tính toàn vẹn dữ liệu | Thiếu DBRP/bucket, mất measurement, field hoặc tag quan trọng; số điểm lệch ngoài ngưỡng | Đối soát theo bucket, measurement, tag, time window và số điểm |
| Đường ghi | Telegraf, ứng dụng hoặc gateway liên tục lỗi ghi; hàng đợi tăng không kiểm soát; có điểm bị từ chối | HTTP status, log agent, retry queue, số điểm thành công/thất bại |
| Truy vấn | Truy vấn InfluxQL/Flux trả sai khoảng thời gian, thiếu nhóm hoặc giá trị khác hệ thống cũ | Bộ truy vấn chuẩn, kết quả mẫu và chênh lệch định lượng |
| Hiệu năng | Độ trễ ghi/đọc, CPU, RAM hoặc dung lượng đĩa vượt SLO đã thống nhất | Dashboard giám sát, log, thời gian phản hồi và tốc độ tăng backlog |
| Bảo mật và quyền | Client không thể xác thực, quyền bucket sai hoặc token không được cấp đúng | Kết quả kiểm thử từng loại tài khoản và audit log |
| Tác vụ vận hành | Task thay Continuous Query, cảnh báo, dashboard hoặc tích hợp phụ thuộc không hoạt động | Trạng thái task, alert run, lịch chạy và kiểm thử end-to-end |
| Khả năng khôi phục | Không xác minh được checkpoint, không biết phần ghi sau T0 nằm ở đâu hoặc không thể replay | Kết quả restore thử, event journal và báo cáo đối soát |

Một ngưỡng vận hành cần nêu rõ con số và khoảng quan sát, ví dụ tỷ lệ ghi lỗi tối đa, độ trễ p95, thời gian backlog được phép tồn tại, mức chênh số điểm và thời gian tối đa để khắc phục. Không có một giá trị chung phù hợp mọi hệ thống; metrics máy chủ, cảm biến công nghiệp và sự kiện nghiệp vụ có mức chấp nhận mất dữ liệu khác nhau.

### Rollback hay sửa tiếp trên 2.x?

Chọn rollback khi lỗi có ảnh hưởng rộng, chưa xác định được nguyên nhân trong thời gian khắc phục cho phép, hoặc tính đúng đắn của dữ liệu đã bị ảnh hưởng và có đường phục hồi 1.x đã thử nghiệm. Chọn sửa tiếp trên 2.x khi lỗi có phạm vi nhỏ, dữ liệu vẫn được lưu đầy đủ, có thể sửa mapping/quyền/truy vấn mà không phải thay đổi cấu trúc lưu trữ, và nhóm vận hành có thể khắc phục trong cửa sổ cho phép.

Không rollback chỉ vì một dashboard lỗi nếu đã xác định đó là cấu hình datasource hoặc cú pháp truy vấn. Ngược lại, không cố giữ 2.x nếu ingestion đã mất dữ liệu mà không còn nguồn phát lại. Quyết định phải tính cả RPO (mức mất dữ liệu tối đa chấp nhận được) và RTO (thời gian tối đa để khôi phục dịch vụ).

## 4. Tạo checkpoint 1.x có thể dùng để quay lui

Checkpoint là nền tảng của rollback. Một bản sao chỉ tồn tại trên cùng đĩa với máy chủ đang nâng cấp không phải phương án khôi phục đủ tin cậy; cần có bản sao tách biệt, quyền truy cập phù hợp và kết quả restore thử.

### 4.1. Chốt dữ liệu trước khi sao lưu

1. Liệt kê toàn bộ database, retention policy, thời hạn lưu, cấu hình và đường dẫn data, meta, WAL.
2. Dừng hoặc tạm dừng các nguồn ghi như Telegraf, ứng dụng, gateway và bộ nạp dữ liệu lịch sử.
3. Chờ hàng đợi ở tầng ingest được xử lý hết hoặc ghi nhận chính xác số event còn tồn.
4. Dừng dịch vụ InfluxDB 1.x một cách có trật tự để tạo một mốc nhất quán.
5. Sao chép đầy đủ thư mục dữ liệu và cấu hình 1.x sang vị trí độc lập; ghi lại phiên bản binary, quyền sở hữu, dung lượng và checksum.
6. Giữ bản sao ở trạng thái bất biến trong suốt cửa sổ rollback. Không chạy binary 2.x trên bản sao này.

Ví dụ trên Linux với thư mục dữ liệu mặc định trong home của tài khoản chạy dịch vụ:

~~~sh
# Dừng ingestion trước, sau đó dừng InfluxDB 1.x
sudo systemctl stop influxdb

# Sao chép toàn bộ thư mục dữ liệu mặc định của tài khoản dịch vụ
cp -a ~/.influxdb ~/.influxdb_pre_migration

# Lưu riêng cấu hình nếu cấu hình nằm ngoài thư mục dữ liệu
cp -a /etc/influxdb/influxdb.conf /backup/influxdb-1x.conf
~~~

Đường dẫn trên chỉ là ví dụ. Nếu cấu hình 1.x dùng data-dir, wal-dir hoặc meta-dir tùy chỉnh, phải sao chép đúng tất cả đường dẫn đó và bảo toàn quyền sở hữu. Với triển khai container, cần snapshot hoặc sao chép đầy đủ các volume persistent và lưu lại image tag, biến môi trường, mount cùng cấu hình compose/orchestrator.

Hướng dẫn tự động nâng cấp 1.x lên 2.10 cũng yêu cầu dừng 1.x và tạo bản sao thư mục dữ liệu trước khi chạy influxd upgrade. Đây là cơ sở để phục hồi nguyên trạng khi tiến trình nâng cấp hoặc kiểm thử sau nâng cấp thất bại.

### 4.2. Không nhầm backup logic với bản sao nhất quán của storage

InfluxDB 1.x có các tiện ích influxd backup và influxd restore, nhưng tài liệu nêu backup bỏ qua WAL files và dữ liệu cache còn trong bộ nhớ. Vì vậy, không mặc định rằng một bản backup tạo trong lúc ingest đang chạy sẽ chứa mọi write vừa được xác nhận. Đối với checkpoint trước nâng cấp tại chỗ, dừng ghi, dừng dịch vụ và sao chép toàn bộ thư mục dữ liệu là quy trình được hướng dẫn nâng cấp 2.10 minh họa.

Một số điểm cần nhớ về backup/restore 1.x:

- Portable backup là định dạng dùng cho các bản InfluxDB OSS 1.5–1.13 và Enterprise theo tài liệu v1; legacy backup chỉ dùng được với OSS 1.x.
- Nguồn và đích restore phải cùng phiên bản hoặc chỉ khác minor version trong phạm vi tài liệu hỗ trợ.
- Restore online không phải incremental restore. Công cụ không cho restore vào database đã tồn tại theo cách thông thường; cần database đích mới hoặc quy trình restore phù hợp.
- Backup giới hạn theo thời gian vẫn đóng gói shard. Nếu shard có bất kỳ điểm nào trong khoảng yêu cầu thì toàn bộ shard có thể được đưa vào backup, nên bản restore có thể chứa dữ liệu ngoài khoảng timestamp đã chọn.

Vì thế, không dùng một bản backup 1.x như thể đó là file delta chính xác theo từng điểm dữ liệu và không dùng backup 1.x để restore thẳng vào 2.x. Khi chuyển dữ liệu giữa thế hệ, dùng quy trình export/import line protocol theo tài liệu nâng cấp.

### 4.3. Sao lưu riêng hệ thống 2.x

Sau khi 2.x hoạt động, tạo backup 2.x riêng để phục vụ khôi phục chính hệ thống 2.x hoặc điều tra. Ví dụ:

~~~sh
influx backup /backup/influxdb-2x-post-cutover -t "$INFLUX_OPERATOR_TOKEN"
~~~

Backup 2.10 không tương thích với InfluxDB trước 2.0. Nó không thay thế checkpoint 1.x và không thể dùng để quay lui về 1.x. Từ InfluxDB OSS 2.9.0, token hashing được bật mặc định; backup có thể không chứa plaintext operator token. Với full restore, phải lưu token cần thiết trước lần khởi động đầu tiên và dùng tùy chọn --operator-token theo hướng dẫn của phiên bản CLI tương ứng.

## 5. Giữ lại dữ liệu mới trong cửa sổ migration

Có hai chiến lược phổ biến. Chọn một chiến lược rõ ràng và ghi vào runbook; không chuyển qua lại tùy tiện khi sự cố đang diễn ra.

### 5.1. Write freeze và phát lại từ nhật ký

Đây là cách dễ kiểm soát nhất khi cần cutover ngắn:

1. Tạm dừng nguồn gửi dữ liệu hoặc đưa chúng vào hàng đợi bền vững.
2. Chờ các request đang xử lý hoàn tất; ghi lại watermark cuối cùng.
3. Chốt checkpoint 1.x và hoàn tất lần export cuối.
4. Chuyển dữ liệu sang bucket 2.x, kiểm tra số điểm và truy vấn.
5. Đổi endpoint và xác thực của collector/client sang 2.x.
6. Mở lại nguồn ghi. Hàng đợi tiếp tục phát event vào 2.x, đồng thời giữ bản sao event đủ lâu để replay nếu rollback.

Điểm quan trọng là hàng đợi phải bền vững qua restart và không xóa event chỉ vì một đích ghi đã nhận dữ liệu nếu chính sách yêu cầu khả năng quay lui. Lưu trạng thái xác nhận theo từng đích hoặc giữ event cho đến khi hết cửa sổ rollback.

### 5.2. Dual-write có kiểm soát

Trong một khoảng thời gian ngắn, cùng một event có thể được gửi đến cả InfluxDB 1.x và 2.x. Cách này giúp 1.x tiếp tục nhận dữ liệu mới trong lúc kiểm tra 2.x, nhưng không tạo ra giao dịch nguyên tử giữa hai máy chủ.

Nên đưa việc phân phối qua một broker hoặc transactional outbox ở tầng ứng dụng:

- Mỗi event có ID ổn định, source, measurement, tag set, field set, timestamp gốc và precision.
- Bộ phân phối gửi event đến từng đích độc lập và lưu trạng thái thành công/thất bại riêng.
- Một đích lỗi không làm mất event hoặc khiến hệ thống đánh dấu event đã hoàn tất cho cả hai đích.
- Retry có backoff, giới hạn tốc độ và hàng đợi dead-letter cho event không thể xử lý.
- Chỉ kết thúc dual-write khi đã đối soát xong và quyết định đóng cửa sổ rollback.

Sơ đồ luồng:

~~~mermaid
flowchart TD
    A["Ứng dụng / Telegraf"] --> B["Broker hoặc transactional outbox"]
    B --> C["Bộ phân phối event"]
    C --> D["InfluxDB 1.x"]
    C --> E["InfluxDB 2.10"]
    D --> F["Trạng thái ACK theo đích"]
    E --> F
    F --> G{"Cả hai đích đã xác nhận?"}
    G -->|Chưa| B
    G -->|Rồi| H["Giữ event đến hết cửa sổ rollback"]
~~~

Tài liệu InfluxDB 2.10 có ví dụ Telegraf ghi cùng luồng dữ liệu đến nhiều output trong tình huống tiếp tục dùng Kapacitor và ghi vào 2.10. Có thể áp dụng ý tưởng fan-out ở tầng collector, nhưng phải kiểm thử retry, buffer và tình huống một output lỗi. Một cấu hình nhiều output không tự tạo giao dịch exactly-once giữa hai InfluxDB.

### 5.3. Những dữ liệu cần giữ trong nhật ký

Một bản ghi event đủ để phát lại nên chứa tối thiểu:

| Trường | Vì sao cần |
|---|---|
| event_id hoặc sequence | Xác định event đã được gửi, retry hoặc xác nhận đến đâu |
| source và thời điểm ingest | Phân biệt nguồn, hỗ trợ truy vết và đối soát |
| timestamp gốc và precision | Giữ đúng thời gian đo, tránh tạo điểm mới tại thời gian replay |
| measurement và toàn bộ tag set | Giữ nguyên khóa định danh của series |
| field set cùng kiểu dữ liệu | Tránh thay đổi kiểu float/integer/string/boolean |
| DBRP cũ và bucket đích | Định tuyến đúng khi quay lại 1.x hoặc tiếp tục ở 2.x |
| trạng thái ACK theo từng đích | Không đánh dấu hoàn tất khi một phía còn thiếu |
| phiên bản schema hoặc serializer | Biết cần chuyển đổi field/tag khi hai phía khác schema |

Không chỉ ghi timestamp và giá trị đo. Nếu bỏ tag, đổi tên measurement hoặc làm tròn timestamp khi replay, dữ liệu có thể được ghi thành một series khác hoặc ghi đè điểm cũ.

## 6. Ngữ nghĩa điểm trùng và điều kiện replay an toàn

InfluxDB xác định một điểm dữ liệu theo measurement, tag set và timestamp. Khi ghi lại điểm có cùng ba thành phần này, InfluxDB hợp nhất field set cũ và mới; với field key trùng nhau, giá trị của lần ghi mới được dùng.

Ví dụ:

~~~text
# Điểm đã có
temperature,device_id=sensor-17,site=plant-a value=21.4,quality=1i 1765000000000000000

# Event được replay có cùng measurement, tag set và timestamp
temperature,device_id=sensor-17,site=plant-a value=21.4 1765000000000000000

# Kết quả: field quality vẫn còn; value được ghi bằng giá trị mới
temperature,device_id=sensor-17,site=plant-a value=21.4,quality=1i 1765000000000000000
~~~

Hành vi này hữu ích cho retry khi payload không đổi. Tuy nhiên, không nên kết luận rằng mọi replay đều vô hại:

- Nếu replay một event cũ sau khi một event sửa giá trị mới hơn đã được ghi, field trùng có thể bị ghi đè bởi giá trị cũ.
- Nếu timestamp bị bỏ qua, máy chủ dùng thời gian hiện tại và tạo điểm tại thời điểm replay thay vì thời điểm đo.
- Nếu precision bị khai báo sai, timestamp có thể lệch nhiều bậc độ lớn.
- Nếu tag set khác dù chỉ một tag, InfluxDB coi đó là series khác; nếu tag bị bỏ, điểm có thể hợp nhất với series khác.
- Nếu kiểu field thay đổi giữa các lần ghi, write có thể bị từ chối do schema conflict.

Vì vậy, replay phải giữ nguyên payload, timestamp và thứ tự event. Nếu nguồn cho phép sửa lại dữ liệu lịch sử, cần có quy tắc version hoặc event ordering để event cũ không ghi đè hiệu chỉnh mới.

### Ví dụ phát lại một event bằng line protocol

~~~text
cpu,host=node-07,region=ap-southeast-1 usage_idle=91.2,usage_user=6.4 1765000000000000000
~~~

Timestamp ở cuối ví dụ là Unix nanosecond. Khi ghi qua CLI hoặc HTTP API, khai báo precision tương ứng. Đừng chuyển timestamp nanosecond sang giây mà quên đổi tham số precision.

## 7. Phát lại dữ liệu từ 2.x về 1.x khi phải rollback

Nguồn tốt nhất để replay là event journal hoặc broker vì nó lưu event gốc cùng sequence và trạng thái ACK. Nếu không còn nhật ký, có thể trích xuất dữ liệu đã lưu trên 2.x thành line protocol rồi nhập vào 1.x, nhưng phải hiểu giới hạn của phương pháp.

### 7.1. Xác định chính xác phần dữ liệu cần phát lại

1. Dừng hoặc khóa ghi mới vào 2.x để cố định mốc kết thúc T1.
2. Xác định T0 là mốc cuối cùng mà dữ liệu 2.x đã được đối chiếu đầy đủ với checkpoint 1.x.
3. Liệt kê các bucket nhận dữ liệu sau T0 và DBRP mapping tương ứng với database/RP cũ.
4. Tách dữ liệu theo bucket, measurement và khoảng thời gian; không xuất toàn bộ lịch sử nếu chỉ cần delta.
5. Ghi lại tổng số điểm, timestamp nhỏ nhất/lớn nhất và các thống kê kiểm tra trước khi chuyển.

Nếu có event sequence, ưu tiên lấy dải sequence chưa được xác nhận ở 1.x. Nếu chỉ có timestamp, dùng khoảng chồng lấn có kiểm soát và đối soát điểm trùng sau replay. Không dựa vào thời điểm hệ thống được deploy làm watermark nếu ingest queue vẫn còn event cũ chưa xử lý.

### 7.2. Xuất bucket 2.x thành line protocol

Với InfluxDB OSS 2.x dùng TSM, lệnh influxd inspect export-lp xuất dữ liệu trong bucket thành line protocol. Lệnh cần bucket ID và engine path; có thể giới hạn bằng thời gian bắt đầu/kết thúc:

~~~sh
influxd inspect export-lp \
  --bucket-id BUCKET_ID \
  --engine-path /var/lib/influxdb2/engine \
  --start 2026-12-01T00:00:00Z \
  --end 2026-12-02T00:00:00Z \
  --output-path rollback-delta.lp
~~~

Đường dẫn engine path và bucket ID phải lấy từ máy chủ thực tế. Công cụ này mô tả thao tác xuất dữ liệu TSM trên đĩa; không dùng nó như nhật ký sự kiện thay đổi theo thời gian thực. Để có bản trích xuất nhất quán, hãy làm việc trên snapshot hoặc thư mục engine đã được dừng và kiểm tra theo hướng dẫn vận hành của phiên bản. Các write còn nằm trong hàng đợi bên ngoài phải được lấy từ hàng đợi đó.

### 7.3. Định tuyến file line protocol vào DB/RP cũ

File line protocol xuất từ một bucket không tự mang theo ngữ cảnh database và retention policy của InfluxDB 1.x. Cần đối chiếu DBRP mapping để biết bucket nào phải quay về database/RP nào. Mỗi file import có thể thêm phần ngữ cảnh DML:

~~~text
# DML
# CONTEXT-DATABASE: metrics
# CONTEXT-RETENTION-POLICY: autogen

cpu,host=node-07 usage_idle=91.2,usage_user=6.4 1765000000000000000
~~~

Đảm bảo database và retention policy đích đã tồn tại, thời hạn lưu cho phép chứa các timestamp đang replay, rồi nhập bằng CLI InfluxDB 1.x:

~~~sh
influx -import -path=rollback-delta.lp -precision=ns
~~~

Nếu file chứa timestamp theo đơn vị khác, thay ns bằng precision đúng. Có thể dùng pps để giới hạn tốc độ import; khi file lớn, chia thành các lô vừa phải và lưu output import để phát hiện số insert thất bại. CLI import 1.x đọc database/RP từ DML context trong file.

### 7.4. Những giới hạn phải xử lý trước khi import

- **Retention policy:** điểm cũ hơn retention duration của RP có thể bị từ chối hoặc bị loại bỏ. Nếu cần giữ lịch sử lâu hơn, chuẩn bị RP đích có thời hạn phù hợp trước khi import.
- **Field type:** một field từng là float nhưng trong dữ liệu mới thành integer hoặc string có thể gây schema conflict. Kiểm tra kiểu dữ liệu trước khi ghi.
- **Tag và measurement:** xác minh mapping schema giữa bucket và DB/RP cũ; đổi tag có thể tạo series mới và làm thay đổi kết quả truy vấn.
- **Timestamp:** giữ nguyên timestamp gốc và precision; không để server tự gán thời gian nhận.
- **Điểm trùng:** replay cùng điểm có thể hợp nhất field set; cần so sánh giá trị field trùng và thứ tự event.
- **Dữ liệu chưa flush:** export-lp tập trung vào dữ liệu TSM trên đĩa. Không giả định file xuất đã chứa mọi write vừa nhận nếu vẫn còn dữ liệu ở hàng đợi, WAL hoặc buffer; lấy phần đó từ journal/queue hoặc chốt một snapshot phù hợp.
- **Dữ liệu phát sinh từ task:** nếu 2.x task đã tạo dữ liệu downsample/derived, cần quyết định nhập cả dữ liệu dẫn xuất hay chỉ nhập raw rồi chạy lại Continuous Query cũ. Làm cả hai có thể tạo kết quả trùng hoặc tổng hợp hai lần.

## 8. Runbook rollback sau cutover

Runbook sau giả định đã có checkpoint 1.x bất biến và có event journal hoặc phương án trích xuất delta đã được thử.

### Trước khi ra quyết định

- Ghi nhận lỗi, thời điểm bắt đầu, dashboard, log và request ID liên quan.
- Chốt tiêu chí rollback đã thỏa mãn; thông báo cho người vận hành và chủ dữ liệu theo quy trình nội bộ.
- Chụp trạng thái hệ thống 2.x, lưu log và backup 2.x để phục vụ điều tra.
- Xác định T0, T1 và event watermark cuối cùng; ghi lại bucket ID cùng DBRP mapping.

### Thực hiện quay lui

1. **Ngừng nhận ghi vào 2.x.** Tạm dừng collector/client hoặc route ingest vào durable queue. Chờ request đang chạy hoàn tất và ghi lại watermark T1.
2. **Cô lập 2.x.** Chặn writer production để tránh có hai nguồn chuẩn sau khi chuyển endpoint. Giữ log và storage 2.x để phân tích.
3. **Khôi phục 1.x.** Dùng bản sao checkpoint đã xác minh. Nếu nâng cấp tự động đã biến đổi thư mục dữ liệu gốc, phục hồi vào đường dẫn riêng và dùng đúng binary/cấu hình 1.x.
4. **Xác minh 1.x trước replay.** Kiểm tra phiên bản, database, retention policy, thời hạn lưu, user/privilege, measurement và một bộ truy vấn chuẩn.
5. **Phát lại phần thiếu.** Lấy event sau T0 đến T1 từ journal; nếu phải dùng export-lp, ánh xạ từng bucket về DB/RP, kiểm tra file và import với precision chính xác.
6. **Đối soát.** So sánh sequence/event ID, số điểm theo measurement và time window, timestamp biên, giá trị mẫu, kiểu field và kết quả truy vấn.
7. **Chuyển endpoint về 1.x.** Cập nhật client, Telegraf, gateway, dashboard và dịch vụ liên quan. Chỉ mở lại ingest sau khi write probe và read probe thành công.
8. **Theo dõi sau rollback.** Quan sát write error, queue lag, dung lượng, retention, dashboard và cảnh báo. Giữ 2.x ở chế độ cô lập cho đến khi kết thúc điều tra.

Không restore bản 1.x đè lên một database đang chứa dữ liệu mới mà chưa đánh giá ảnh hưởng. Restore 1.x không phải incremental merge; với trường hợp cần nhập delta, dùng line protocol hoặc một quy trình được kiểm thử riêng.

### Nếu không có nhật ký hoặc không thể tái tạo delta

Nếu 2.x đã nhận ghi production và không có journal, dual-write hay nguồn upstream có thể phát lại, checkpoint 1.x không chứa đủ dữ liệu mới. Khi đó không thể cam kết rollback không mất dữ liệu. Các lựa chọn thực tế là:

1. Tiếp tục phục vụ trên 2.x và sửa lỗi theo hướng forward-fix nếu dữ liệu mới là bắt buộc phải giữ.
2. Quay về 1.x với RPO đã được chủ hệ thống chấp thuận, ghi nhận chính xác khoảng thời gian và loại dữ liệu bị thiếu.
3. Dùng export-lp hoặc pipeline truy vấn để trích phần dữ liệu còn đọc được từ 2.x, sau đó import có kiểm soát vào 1.x; phải kiểm tra phần WAL/buffer, retention và schema trước khi xác nhận đầy đủ.

Không được tuyên bố rollback thành công chỉ vì dịch vụ 1.x đã khởi động và endpoint trả HTTP 200. Thành công còn yêu cầu dữ liệu trong khoảng chuyển đổi đã được xử lý theo RPO, các client ghi đúng đích và truy vấn nghiệp vụ trả kết quả hợp lệ.

## 9. Kiểm chứng tính nhất quán sau khi replay

Đối soát nên được thực hiện ở nhiều cấp, từ tổng quan đến từng điểm:

| Cấp | Phép kiểm tra | Phát hiện |
|---|---|---|
| Nguồn ingest | Sequence đầu/cuối, số event đã nhận, ACK theo đích | Event bị bỏ sót hoặc queue chưa drain |
| Bucket/database | Số điểm theo measurement và khoảng thời gian | Thiếu hoặc thừa dữ liệu theo phạm vi |
| Series | Tag set, số series, field key | Mất tag, đổi schema hoặc tạo series ngoài ý muốn |
| Timestamp | Min/max, khoảng trống, độ chính xác và timezone | Sai precision, lệch đồng hồ hoặc thiếu cửa sổ |
| Giá trị | Min, max, mean, count và một tập điểm mẫu | Sai kiểu dữ liệu, ghi đè hoặc chuyển đổi sai |
| Ứng dụng | Dashboard, alert, API query và task/CQ | Dữ liệu có nhưng ứng dụng không sử dụng đúng |

Với dữ liệu metrics, có thể so sánh count theo từng phút hoặc từng cửa sổ năm phút. Với cảm biến, cần đối chiếu sensor ID và thời gian đo. Với sự kiện nghiệp vụ, ưu tiên event ID hoặc sequence thay vì chỉ đếm điểm vì nhiều sự kiện có thể cùng timestamp.

Một phép đối soát count đơn thuần không chứng minh giá trị đúng. Ví dụ, hai hệ thống có thể cùng 10.000 điểm nhưng một field bị ghi đè hoặc tag bị đổi khiến phân nhóm khác nhau. Hãy chọn các mẫu ở đầu, giữa và cuối khoảng replay, cộng thêm những event có giá trị biên hoặc đã từng retry.

### Điều kiện đóng cửa sổ rollback

Chỉ đóng cửa sổ rollback khi:

- Đã đạt thời gian vận hành ổn định do nhóm hệ thống quy định.
- Không còn backlog chưa được xác nhận ở các đích ghi.
- Đối soát dữ liệu, truy vấn, cảnh báo và dashboard đạt tiêu chí chấp nhận.
- Đã có backup 2.x mới và đã kiểm tra khả năng phục hồi.
- Chủ hệ thống chấp thuận ngừng duy trì đường replay về 1.x.

Sau thời điểm đó, nếu cần quay lại 1.x trong tương lai, phải mở một kế hoạch migration ngược riêng với checkpoint, mapping và kiểm thử dữ liệu mới. Không giả định snapshot cũ vẫn có thể chứa toàn bộ dữ liệu đã phát sinh nhiều tuần sau cutover.

## 10. Lỗi thường gặp khi rollback

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| 1.x khởi động lỗi sau khi dùng thư mục dữ liệu 2.x | Metadata và storage đã được nâng cấp; binary 1.x không đọc được định dạng mới | Phục hồi bản sao thư mục 1.x trước migration và dùng đúng binary/config |
| Endpoint đã về 1.x nhưng dashboard thiếu điểm mới | Điểm phát sinh sau T0 chỉ tồn tại ở 2.x | Replay event journal hoặc export delta từ 2.x |
| Import báo field type conflict | Field cùng measurement có kiểu dữ liệu không thống nhất | Kiểm tra schema, chuẩn hóa payload và nhập theo lô có kiểm soát |
| Một số điểm bị loại vì retention | Timestamp cũ hơn thời hạn lưu của RP đích | Xác minh RP và retention duration trước khi replay |
| Count đúng nhưng dashboard vẫn lệch | Tag, group, field hoặc cửa sổ tổng hợp khác | So sánh series key, timestamp và truy vấn nghiệp vụ |
| Replay tạo giá trị sai | Event cũ ghi sau event hiệu chỉnh mới, field trùng bị ghi đè | Phát lại theo thứ tự hoặc áp dụng version/sequence của nguồn |
| Replay tạo nhiều điểm mới ngoài ý muốn | Timestamp bị bỏ hoặc precision sai | Ghi timestamp gốc và khai báo đúng precision |
| 2.x restore báo bucket đã tồn tại | influx restore không restore trực tiếp vào bucket hiện hữu | Dùng --new-bucket hoặc quy trình thay thế bucket đã kiểm thử |
| Rollback làm mất lịch cảnh báo | Task/CQ và cấu hình alert của hai thế hệ không tương đương | Giữ cấu hình 1.x, CQ, Kapacitor và runbook trước cutover |

## 11. Diễn tập trước khi chuyển production

Một kế hoạch rollback chỉ đáng tin khi đã chạy thử trên môi trường có quy mô và cấu hình gần production. Diễn tập nên bao gồm:

1. Tạo bộ dữ liệu mẫu có nhiều database, RP, tag, field type và timestamp khác nhau.
2. Tạo checkpoint 1.x, chạy nâng cấp hoặc migration sang 2.10 và ghi nhận thời gian hoàn thành.
3. Phát sinh event mới sau T0, bao gồm event có cùng timestamp/series, event retry, event có nhiều field và event đến trễ.
4. Mô phỏng một output lỗi khi dual-write; xác minh event vẫn ở queue và chỉ được đánh dấu hoàn tất theo đúng chính sách ACK.
5. Kích hoạt rollback, phục hồi 1.x, phát lại delta và đo RTO thực tế.
6. So sánh event ID, số điểm, tag set, field type, timestamp và kết quả query.
7. Thử tình huống thiếu checkpoint, thiếu event journal hoặc file import hỏng để xác nhận runbook dừng ở đúng bước và không tuyên bố thành công sai.

Ghi lại thời lượng dừng ghi, dung lượng backup, tốc độ export/import, số event replay, tỷ lệ lỗi, RPO và RTO đạt được. Dùng số đo diễn tập để điều chỉnh cửa sổ bảo trì và dung lượng queue cần giữ.

## 12. Checklist vận hành

### Trước cutover

- [ ] Đã thống nhất tiêu chí rollback, RPO, RTO và người có quyền ra quyết định.
- [ ] Đã kiểm kê database, RP, bucket, retention, measurement và nguồn ghi.
- [ ] Đã dừng ingest, drain queue và ghi nhận watermark.
- [ ] Đã tạo bản sao đầy đủ data/meta/WAL và cấu hình 1.x ở vị trí độc lập.
- [ ] Đã xác minh có thể khởi động bản sao bằng binary/config 1.x trong môi trường thử.
- [ ] Đã chuẩn bị durable journal hoặc dual-write và kiểm thử ACK độc lập.
- [ ] Đã lưu cấu hình client, Telegraf, CQ, Kapacitor, dashboard, alert và secret cần cho 1.x.

### Sau cutover

- [ ] Đã xác minh write/read probe trên 2.x.
- [ ] Đã ghi T0 và giữ event sau T0 có thể phát lại.
- [ ] Đã kiểm tra DBRP mapping, bucket, retention và quyền.
- [ ] Đã so sánh dữ liệu và truy vấn theo bộ kiểm thử.
- [ ] Đã kiểm tra task, cảnh báo, dashboard và các protocol ingest.
- [ ] Đã tạo backup 2.x riêng và lưu operator token theo yêu cầu phiên bản.

### Khi rollback

- [ ] Đã dừng ghi vào 2.x và chốt T1/watermark.
- [ ] Đã cô lập 2.x để tránh hai nguồn chuẩn.
- [ ] Đã phục hồi đúng checkpoint 1.x, không dùng thư mục đã nâng cấp.
- [ ] Đã ánh xạ delta theo DB/RP, giữ timestamp và precision.
- [ ] Đã kiểm tra retention, field type và điểm trùng trước import.
- [ ] Đã replay và đối soát dữ liệu theo event ID hoặc time window.
- [ ] Đã chuyển endpoint, kiểm tra quyền và mở lại ingest.
- [ ] Đã theo dõi sau rollback và giữ bằng chứng để điều tra.

## Tài liệu tham khảo

- [Automatically upgrade from InfluxDB 1.x to 2.10](https://docs.influxdata.com/influxdb/v2/install/upgrade/v1-to-v2/automatic-upgrade/) — các bước nâng cấp tại chỗ, sao chép thư mục dữ liệu trước khi nâng cấp, dữ liệu/WAL được chuyển sang bucket và các giới hạn tương thích.
- [Manually upgrade from InfluxDB 1.x to 2.10](https://docs.influxdata.com/influxdb/v2/install/upgrade/v1-to-v2/manual-upgrade/) — xuất line protocol theo từng DBRP và ghi vào bucket 2.10.
- [Back up and restore data in InfluxDB 1.x](https://docs.influxdata.com/influxdb/v1/administration/backup_and_restore/) — định dạng backup, giới hạn restore, backup theo shard và lưu ý WAL/cache.
- [Back up data in InfluxDB OSS 2.x](https://docs.influxdata.com/influxdb/v2/admin/backup-restore/backup/) — backup 2.x và giới hạn tương thích với InfluxDB trước 2.0.
- [Restore data in InfluxDB OSS 2.x](https://docs.influxdata.com/influxdb/v2/admin/backup-restore/restore/) — restore, bucket đích và token hashing từ 2.9.0.
- [Downgrade InfluxDB](https://docs.influxdata.com/influxdb/v2/install/upgrade/downgrade/) — downgrade metadata schema giữa các bản 2.x và cảnh báo tương thích ngược.
- [influxd inspect export-lp](https://docs.influxdata.com/influxdb/v2/reference/cli/influxd/inspect/export-lp/) — xuất dữ liệu TSM trong bucket thành line protocol theo bucket ID và khoảng thời gian.
- [Handle duplicate data points](https://docs.influxdata.com/influxdb/v2/write-data/best-practices/duplicate-points/) — định danh điểm dữ liệu và quy tắc hợp nhất field khi ghi trùng.
- [Using influx - InfluxDB 1.x CLI](https://docs.influxdata.com/influxdb/v1/tools/shell/) — import line protocol, DML context, precision và giới hạn tốc độ import.

> Phạm vi ví dụ nâng cấp tự động là InfluxDB OSS 1.x lên 2.10. Những thao tác backup, restore, downgrade và export phụ thuộc phiên bản, định dạng storage, đường dẫn triển khai và cấu hình thực tế. Hãy diễn tập trên bản sao trước khi áp dụng runbook vào production.
