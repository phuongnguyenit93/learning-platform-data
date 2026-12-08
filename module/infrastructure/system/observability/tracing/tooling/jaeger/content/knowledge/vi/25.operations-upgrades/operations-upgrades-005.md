# Giới hạn của archive so với một bản sao lưu độc lập

Trong Jaeger, archive trace và backup là hai cách bảo vệ dữ liệu có mục đích khác nhau. Archive giúp giữ lại một tập trace để tra cứu lâu hơn thời gian lưu trực tuyến hoặc để phục vụ điều tra sau sự cố. Backup tạo ra bản sao có thể dùng để khôi phục dữ liệu và dịch vụ khi storage, cluster, tài khoản cloud hoặc môi trường production bị hỏng. Một archive có thể rất hữu ích cho việc tìm lại trace, nhưng không tự động trở thành bản sao lưu độc lập.

Điểm khác biệt quan trọng nằm ở **khả năng phục hồi khi failure domain chính bị mất**. Nếu archive và primary storage cùng nằm trên một cluster, cùng tài khoản quản trị hoặc cùng khóa mã hóa, một sự cố diện rộng có thể làm mất cả hai. Một bản backup chỉ đáng tin khi có thể khôi phục trong môi trường độc lập, có đủ dữ liệu và metadata cần thiết, đồng thời đã được kiểm tra bằng restore drill.

Jaeger v2 sử dụng kiến trúc component dựa trên OpenTelemetry Collector; storage backend, cách cấu hình và các tính năng archive phụ thuộc distribution cùng phiên bản triển khai. Không giả định mọi bản Jaeger v2 đều có cùng nút archive, API archive hoặc cấu hình storage archive. Trước khi vận hành, xác minh khả năng thực tế của release và backend đang dùng. Các nguyên tắc trong bài áp dụng cho việc lưu trữ trace dài hạn và backup storage, kể cả khi archive được triển khai bằng một pipeline export riêng.

## 1. Phân biệt retention, archive, export và backup

Các thuật ngữ này thường bị dùng lẫn nhau, nhưng chúng giải quyết các nhu cầu khác nhau:

| Cơ chế | Mục tiêu | Dữ liệu thường giữ | Cách sử dụng |
|---|---|---|---|
| Primary retention | Phục vụ truy vấn trace gần đây | Trace trong cửa sổ thời gian vận hành | Query thường ngày trên Jaeger |
| Archive | Giữ trace được chọn hoặc dữ liệu cũ lâu hơn | Một phần hoặc toàn bộ trace theo policy | Tra cứu, điều tra và audit theo nhu cầu |
| Export | Chuyển dữ liệu ra định dạng/kho khác | Payload trace được xuất | Phân tích ngoại tuyến hoặc chuyển hệ thống |
| Backup | Khôi phục dữ liệu sau mất mát/hỏng hóc | Snapshot/backup nhất quán của dữ liệu cần phục hồi | Restore storage hoặc toàn bộ dịch vụ |

Retention chỉ quy định thời gian dữ liệu được giữ trong storage đang hoạt động. Archive thường bổ sung một nơi lưu trữ hoặc một bản export có thời gian lưu dài hơn. Export chỉ mô tả thao tác chuyển dữ liệu; một file JSON trên laptop không tự trở thành backup có thể phục hồi. Backup cần có quy trình lưu, bảo vệ, kiểm tra và khôi phục đã được xác định.

Một archive có thể dùng một storage backend thứ hai và cho phép truy vấn lại trace theo ID. Điều đó hữu ích, nhưng chưa chứng minh rằng có thể khôi phục primary storage, index, cấu hình, quyền truy cập hoặc toàn bộ hệ thống Jaeger sau thảm họa.

## 2. Archive trong bối cảnh Jaeger

Trong một triển khai có khái niệm archive storage, archive là đích lưu trace bổ sung bên cạnh primary storage. Tùy phiên bản và cách đóng gói, trace có thể được ghi vào archive qua thao tác người dùng, API, pipeline riêng hoặc một cơ chế export. Archive có thể giúp:

- Giữ trace quan trọng lâu hơn retention của storage chính.
- Lưu trace liên quan đến incident, audit hoặc điều tra bảo mật.
- Giảm áp lực giữ mọi trace trong storage truy vấn nhanh.
- Tách dữ liệu lịch sử khỏi dữ liệu nóng.
- Cho phép truy xuất lại một trace khi cần đối chiếu.

Không phải mọi bản triển khai đều có archive UI hoặc cùng một API. Nếu Jaeger v2 release hiện tại không cung cấp archive feature tích hợp, có thể xây dựng pipeline export hoặc lưu trữ ở tầng backend. Khi đó phải ghi rõ đây là cơ chế archive do nền tảng triển khai, không gọi nhầm nó là tính năng mặc định của Jaeger.

### Archive không nhất thiết là bản sao hoàn chỉnh

Archive thường tập trung vào trace payload được chọn. Nó có thể không bao gồm:

- Toàn bộ trace của mọi service và mọi thời điểm.
- Storage index, mapping, template hoặc schema.
- Cấu hình Jaeger v2 và component pipeline.
- Cấu hình backend, topic, retention và quyền truy cập.
- Secret, certificate hoặc khóa mã hóa.
- Metadata triển khai, version, image digest và topology.
- Dashboard, alert rule, SLO hoặc tài liệu vận hành.
- Các dữ liệu phụ trợ cần để dựng lại một môi trường truy vấn.

Phạm vi thực tế phụ thuộc cách archive được tạo. Cần kiểm tra payload và manifest thay vì suy luận từ tên thư mục hoặc nút Archive.

## 3. Bản sao lưu độc lập cần bảo vệ điều gì?

Một backup được thiết kế cho disaster recovery phải trả lời câu hỏi: nếu production storage không thể sử dụng, có thể dựng lại dữ liệu và truy vấn trace trong một môi trường khác không?

Phạm vi backup thường có nhiều lớp:

1. **Trace data:** dữ liệu span và các record cần thiết trong storage.
2. **Storage metadata:** index, mapping, schema, catalog, table metadata hoặc thông tin tương ứng với backend.
3. **Configuration:** Jaeger v2 config, Collector pipeline, storage endpoints, retention và query settings.
4. **Deployment state:** manifest Kubernetes, Helm values, image digest, resource và network configuration.
5. **Security material:** secret reference, certificate, identity mapping và quy trình lấy lại encryption key.
6. **Operational metadata:** version, backup timestamp, source cluster, consistency point và restore instructions.
7. **Observability assets:** dashboard, alert rules và canary query cần cho việc xác minh sau restore.

Không phải mọi thành phần đều cần nằm trong cùng một backup artifact. Tuy nhiên, phải có inventory cho biết dữ liệu nào được backup ở đâu, ai sở hữu, thời hạn lưu bao lâu và thứ tự phục hồi như thế nào.

### Backup dữ liệu và backup cấu hình là hai việc riêng

Một snapshot storage có thể khôi phục trace nhưng không tự khôi phục cấu hình Jaeger. Ngược lại, Git repository có thể chứa đầy đủ YAML và deployment manifest nhưng không có dữ liệu trace. Kế hoạch DR phải kết hợp cả hai.

Nếu secret không được backup trực tiếp vì chính sách bảo mật, tài liệu phục hồi phải chỉ rõ secret manager, key vault hoặc quy trình cấp lại credential. Mất khóa mã hóa có thể khiến snapshot còn nguyên nhưng không thể đọc.

## 4. So sánh archive và backup độc lập

| Tiêu chí | Archive | Backup độc lập |
|---|---|---|
| Mục đích chính | Tra cứu dữ liệu lịch sử | Phục hồi sau sự cố |
| Phạm vi | Thường là trace được chọn hoặc một tập dữ liệu | Dữ liệu cần thiết để đạt mục tiêu DR |
| Tính nhất quán | Có thể export theo từng trace/thời điểm | Cần consistency point và quy trình snapshot/backup |
| Failure domain | Có thể vẫn dùng chung cluster/tài khoản | Phải tách khỏi failure domain production |
| Khôi phục storage | Không đảm bảo | Là mục tiêu chính |
| Cấu hình và schema | Có thể không bao gồm | Phải có hoặc có thể tái tạo |
| Encryption key | Có thể phụ thuộc key production | Cần bảo vệ và phục hồi key độc lập |
| Kiểm thử | Kiểm tra truy vấn trace đã archive | Restore drill vào môi trường riêng |
| RPO/RTO | Thường không xác định theo DR | Có mục tiêu RPO/RTO rõ ràng |
| Quyền xóa | Có thể cùng admin với production | Nên tách quyền và có immutable retention |

Archive có thể là một lớp trong chiến lược backup, nhưng chỉ khi nó đáp ứng các yêu cầu về độc lập, toàn vẹn, retention, bảo vệ và restore. Việc lưu thêm một bản trace ở backend thứ hai là hữu ích, song chưa đủ để tuyên bố hệ thống đã có backup độc lập.

## 5. Failure domain: archive có thể mất cùng production như thế nào?

Một bản sao chỉ thực sự độc lập khi nó không bị cùng một sự cố tác động. Hãy xem xét các tình huống:

| Failure | Archive dùng chung môi trường | Backup độc lập |
|---|---|---|
| Xóa nhầm index hoặc bucket | Có thể mất cả primary và archive | Bản immutable hoặc tài khoản riêng có thể còn |
| Tài khoản cloud bị chiếm quyền | Attacker có thể xóa cả hai | Quyền backup riêng và retention lock giảm rủi ro |
| Mất region | Cả hai storage cùng region có thể không truy cập được | Bản sao ở region khác có thể phục hồi |
| Hỏng storage cluster | Archive có thể ở cùng cluster hoặc backend phụ thuộc | Snapshot ở hệ thống riêng có thể restore |
| Encryption key bị xóa | Cả hai bản không đọc được nếu cùng key | Key escrow/backup độc lập có thể giữ khả năng giải mã |
| Lỗi schema hoặc migration | Archive có thể cũng bị biến đổi hoặc không tương thích | Snapshot bất biến và version metadata cho phép phục hồi |
| Ransomware/xóa dữ liệu | Quyền xóa chung có thể phá hủy cả hai | Immutable backup và tách credential tăng khả năng sống sót |

Tách tên bucket hoặc index chưa chắc đã tách failure domain. Nếu cả hai nằm trong cùng tài khoản, cùng region, cùng admin role và cùng key, blast radius vẫn có thể giống nhau.

### Các chiều độc lập cần đánh giá

- **Storage:** cluster, account, project hoặc subscription riêng.
- **Location:** zone/region khác khi mục tiêu DR yêu cầu.
- **Identity:** credential backup riêng, quyền xóa hạn chế.
- **Control plane:** backup admin không dùng chung quyền quản trị production.
- **Encryption:** khóa có thể phục hồi độc lập.
- **Network:** đường truy cập backup không phụ thuộc hoàn toàn vào production.
- **Retention:** bản backup không bị lifecycle production xóa cùng lúc.

Không nhất thiết phải tách mọi chiều cho mọi hệ thống. Nhưng các chiều quan trọng phải được xác định theo threat model và RPO/RTO.

## 6. Ví dụ kiến trúc archive và backup

Một thiết kế khái niệm có thể như sau:

~~~text
                        Jaeger v2
                  Query / Storage pipeline
                           |
             +-------------+-------------+
             |                           |
             v                           v
       Primary storage              Archive path
       short retention              selected traces
             |                           |
             v                           v
       Operational query            Archive repository
             |                           |
             +-------------+-------------+
                           |
                      Backup process
                           |
                           v
                 Independent backup account
                           |
                  immutable/object lock
                           |
                           v
                  Secondary region/account
                           |
                           v
                  Isolated restore environment
~~~

Sơ đồ này mô tả vai trò, không phải sơ đồ component mặc định của Jaeger v2. Archive path có thể là storage extension hoặc export pipeline do deployment cung cấp. Backup process phải dùng phương thức snapshot/backup được backend hỗ trợ để giữ tính nhất quán.

Một số nguyên tắc:

- Primary storage tối ưu cho query latency và retention vận hành.
- Archive tối ưu cho thời gian lưu và chi phí truy cập lịch sử.
- Backup repository được bảo vệ khỏi quyền ghi/xóa thường ngày của production.
- Restore environment được cô lập để kiểm tra trước khi thay thế production.
- Manifest ghi rõ nguồn dữ liệu, version, timestamp, schema và checksum nếu artifact hỗ trợ.

## 7. Chọn phương thức backup theo storage backend

Không có một lệnh backup chung cho mọi backend Jaeger. Dùng công cụ snapshot/backup chính thức của storage đang triển khai và tuân thủ yêu cầu consistency của backend.

| Backend | Phương thức thường dùng | Điểm cần chú ý |
|---|---|---|
| Elasticsearch/OpenSearch | Snapshot repository và snapshot API | Snapshot index liên quan, cluster state cần thiết, template/mapping và quyền repository |
| Cassandra | Snapshot theo node/keyspace, kèm commit log hoặc quy trình backup được hỗ trợ | Replication, consistency, schema và restore topology |
| ClickHouse | Backup công cụ/native feature hoặc snapshot volume có hỗ trợ | Table metadata, part consistency, replication và version |
| Object storage | Versioning, replication, retention lock hoặc backup copy | Bucket policy, object metadata, lifecycle và key |
| Backend khác | Công cụ backup do nhà cung cấp hỗ trợ | Transaction boundary, metadata và compatibility |

Jaeger v2 không thay thế cơ chế backup riêng của backend. Một archive export dạng JSON có thể giúp giữ trace cụ thể, nhưng không tương đương snapshot index/database có thể restore trực tiếp.

### Elasticsearch và OpenSearch

Snapshot API thường tạo bản backup nhất quán ở mức index trong repository được cấu hình. Cần xác định:

- Index hoặc data stream nào chứa trace.
- Template, mapping và alias nào cần khôi phục.
- Repository có ở failure domain độc lập không.
- Snapshot hoàn tất và trạng thái là thành công hay có shard lỗi.
- Phiên bản backend hỗ trợ restore snapshot đó.
- Quy trình restore sang cluster mới và kiểm tra index state.

Không copy trực tiếp thư mục data node khi cluster đang hoạt động rồi coi đó là snapshot hợp lệ. Dùng snapshot mechanism được backend hỗ trợ.

### Cassandra

Backup cần phối hợp schema, snapshot SSTable và commit log theo mục tiêu consistency. Một bản snapshot file đơn lẻ không đảm bảo phục hồi được toàn keyspace nếu thiếu schema hoặc commit log cần thiết. Kiểm tra quy trình backup/restore đúng phiên bản Cassandra và cách triển khai replication.

### ClickHouse

Backup phải bao gồm table metadata và data parts nhất quán. Với replicated tables, cần hiểu trạng thái replication và cách công cụ backup xử lý part. Không giả định sao chép thư mục data khi server đang ghi là bản backup có thể restore.

### Object storage

Versioning hoặc replication giúp chống một số tình huống ghi đè/xóa nhầm, nhưng không tự bảo đảm backup bất biến. Nếu cùng principal có thể xóa version hoặc tắt retention lock, dữ liệu vẫn có thể bị phá hủy. Dùng account/policy riêng và kiểm tra khả năng phục hồi object version.

## 8. Consistency point và dữ liệu đang được ghi

Backup storage trong khi hệ thống đang ingest trace cần một consistency point rõ ràng. Nếu snapshot không nhất quán, có thể xảy ra:

- Metadata index đã được snapshot nhưng data segment chưa hoàn tất.
- Một phần partition/table nằm ở thời điểm khác nhau.
- Snapshot bỏ lỡ write đang được buffer.
- Schema mới đã được áp dụng nhưng snapshot dữ liệu còn ở schema cũ.
- Backup được tạo trong lúc migration hoặc compaction.

Phương thức tạo consistency point phụ thuộc backend. Có thể cần snapshot API, flush, checkpoint hoặc cơ chế coordination do backend hỗ trợ. Không tự dừng mọi ingest hoặc copy file raw nếu chưa có hướng dẫn của storage engine.

### Ghi nhận snapshot metadata

Mỗi backup nên có manifest tối thiểu:

~~~yaml
backup:
  id: jaeger-storage-2026-12-08T020000Z
  source_environment: production
  source_cluster: tracing-primary
  created_at: "2026-12-08T02:00:00Z"
  storage_backend: opensearch
  backend_version: "record-the-deployed-version"
  jaeger_version: "record-the-deployed-version"
  config_revision: "git-commit-or-release-id"
  consistency_method: "backend-supported-snapshot"
  repository: "independent-backup-repository"
  encryption_key_reference: "key-manager-reference"
  verification:
    snapshot_state: "SUCCESS"
    restore_test: "pending"
~~~

Đây là manifest minh họa do nhóm vận hành quản lý, không phải schema cấu hình Jaeger. Không ghi secret hoặc private key vào manifest.

## 9. Backup cần bao gồm cấu hình Jaeger v2

Để dựng lại query path, backup dữ liệu storage thôi chưa đủ. Cần lưu version-controlled các thành phần:

- Jaeger v2 configuration và component pipeline.
- Receiver, processor, exporter và storage extension settings.
- Endpoint, TLS settings và network routing.
- Kubernetes manifests/Helm values hoặc deployment definitions.
- Image tag và image digest.
- Storage schema, index template, mapping hoặc migration metadata.
- Resource limits, autoscaling và scheduling constraints.
- Query Service và UI configuration.
- Dashboard, alert rules và canary definitions.

Không đưa credential thật vào Git. Dùng secret reference và tài liệu phục hồi từ secret manager. Kiểm tra rằng secret manager có bản sao/DR độc lập, và quyền truy cập có thể được cấp khi production identity provider gặp sự cố.

### Version compatibility

Một backup được tạo từ backend version mới có thể không restore trực tiếp vào version cũ. Trước upgrade, ghi rõ version của Jaeger, Collector components, storage backend, schema và format snapshot. Kế hoạch rollback phải dựa trên compatibility đã được xác nhận, không chỉ dựa vào việc giữ lại image cũ.

## 10. Encryption key và quyền truy cập backup

Backup được mã hóa nhưng mất khóa giải mã thì không thể phục hồi. Ngược lại, nếu quá nhiều người có quyền truy cập key và repository, backup có thể trở thành đường rò dữ liệu.

Thiết kế key management cần:

- Lưu key trong KMS/HSM hoặc hệ thống quản lý khóa được phê duyệt.
- Có bản sao/khả năng phục hồi key theo chính sách của tổ chức.
- Tách quyền sử dụng key khỏi quyền xóa backup.
- Kiểm soát key rotation và thời điểm hết hạn.
- Ghi lại key reference và thuật toán mã hóa trong manifest.
- Thử giải mã trong restore drill.
- Không lưu plaintext key cùng backup artifact.

Nếu dùng envelope encryption, backup metadata phải cho biết key encryption key cần thiết và cách lấy lại nó. Thử restore với danh tính DR thực tế; không chỉ thử bằng quyền admin toàn năng trong môi trường production.

## 11. Immutability và bảo vệ khỏi xóa nhầm

Một backup độc lập nên có cơ chế hạn chế sửa/xóa trong khoảng retention. Các lựa chọn có thể gồm:

- Object Lock/WORM hoặc immutable retention.
- Bucket versioning kết hợp quyền xóa version bị hạn chế.
- Tài khoản backup riêng với role chỉ ghi và không xóa.
- Cross-account hoặc cross-region replication.
- MFA hoặc approval cho hành động phá hủy.
- Audit log độc lập và cảnh báo khi policy bị thay đổi.

Chỉ bật versioning chưa chắc đủ: principal có quyền xóa tất cả versions vẫn có thể xóa dữ liệu. Chỉ đặt bucket ở region khác cũng chưa đủ nếu cùng credential quản trị có quyền xóa ở cả hai region.

Kiểm thử cả khả năng restore lẫn khả năng chống xóa. Một repository immutable nhưng không có quy trình cấp quyền đọc khi DR xảy ra cũng có thể khiến recovery bị trì hoãn.

## 12. Archive có thể được dùng trong trường hợp nào?

Archive phù hợp khi mục tiêu là giữ một tập trace có giá trị lâu hơn primary retention:

- Trace gắn với incident hoặc postmortem.
- Trace của giao dịch quan trọng cần điều tra sau nhiều tuần/tháng.
- Trace phục vụ audit theo chính sách lưu giữ.
- Một mẫu trace đại diện cho lỗi khó tái tạo.
- Trace cần chia sẻ giữa nhóm vận hành và nhóm phát triển qua kênh được kiểm soát.

Archive không nhất thiết phải giữ mọi trace. Với lưu lượng lớn, lưu tất cả trace lâu dài có thể tốn chi phí và làm tăng phạm vi dữ liệu nhạy cảm. Xác định tiêu chí chọn trace, thời hạn lưu, quyền truy vấn và quy trình xóa.

### Archive theo trace ID

Nếu archive workflow nhận trace ID:

1. Xác minh trace tồn tại trong primary storage.
2. Lấy toàn bộ trace theo API hoặc cơ chế được hỗ trợ.
3. Kiểm tra số span, resource, scope và links.
4. Ghi payload vào archive repository.
5. Ghi manifest gồm trace ID, thời gian, service và nguồn.
6. Xác minh có thể đọc lại artifact.
7. Áp dụng retention và access policy.

Một export chỉ chứa một span hoặc phần response đã được UI lọc không được ghi nhãn là toàn bộ trace. Kiểm tra schema và phạm vi trước khi xác nhận archive thành công.

## 13. Giới hạn truy vấn archive

Archive storage có thể không hỗ trợ mọi khả năng của primary storage. Ví dụ:

- Truy vấn theo service/operation/time range có thể không có.
- Chỉ truy xuất theo trace ID hoặc manifest key.
- Index không đầy đủ hoặc không được duy trì.
- Tìm kiếm tag/attribute có thể chậm hoặc không hỗ trợ.
- UI có thể không hợp nhất kết quả primary và archive.
- Archive backend có thể có API, authentication hoặc format riêng.

Vì vậy, archive không mặc nhiên là bản thay thế hoàn chỉnh cho primary storage. Nếu điều tra cần tìm theo service/time range, hãy xác định archive có index tương ứng hay cần catalog riêng.

### Catalog cho archive

Một catalog tối thiểu có thể chứa:

- Trace ID.
- Timestamp hoặc time range.
- Service names.
- Environment/tenant.
- Incident hoặc case reference.
- Storage location/object key.
- Export format và schema version.
- Jaeger/source version.
- Checksum hoặc integrity metadata.
- Retention expiry.

Catalog phải được backup cùng archive hoặc có thể tái tạo. Nếu mất catalog, payload có thể còn nguyên nhưng khó tìm lại.

## 14. RPO và RTO cho trace storage

Backup cần có mục tiêu phục hồi định lượng:

- **RPO (Recovery Point Objective):** lượng dữ liệu tối đa có thể mất, tính theo thời gian từ điểm backup gần nhất đến sự cố.
- **RTO (Recovery Time Objective):** thời gian mục tiêu để đưa dịch vụ hoặc khả năng truy vấn trở lại.

Ví dụ minh họa:

| Mức dữ liệu | RPO mục tiêu | RTO mục tiêu | Cách tiếp cận |
|---|---:|---:|---|
| Trace vận hành gần đây | 15 phút | 2 giờ | Snapshot thường xuyên và storage replica/DR |
| Trace incident được chọn | 0 sau khi archive xác minh | 4 giờ | Export có checksum và repository độc lập |
| Trace lịch sử dài hạn | 24 giờ | 1 ngày | Backup định kỳ, restore theo yêu cầu |

Các con số chỉ là ví dụ để lập kế hoạch, không phải mặc định Jaeger. RPO/RTO thực tế phải được chủ hệ thống và business owner thống nhất dựa trên chi phí, lưu lượng, yêu cầu audit và khả năng phục hồi.

### Tính khoảng mất dữ liệu

Nếu snapshot gần nhất hoàn tất lúc 02:00 UTC và sự cố xảy ra lúc 02:12 UTC, RPO quan sát được có thể là 12 phút. Nhưng nếu snapshot chưa nhất quán hoặc restore không thành công, RPO thực tế có thể lớn hơn. Chỉ tính RPO từ backup đã được xác nhận có thể phục hồi.

RTO không chỉ là thời gian copy dữ liệu. Nó bao gồm cấp quyền, dựng backend, restore snapshot, áp dụng schema, khôi phục config, kiểm tra query và chuyển traffic.

## 15. Lập lịch backup và retention

Tần suất backup cần dựa trên RPO, tốc độ thay đổi dữ liệu, dung lượng và thời gian snapshot. Một chiến lược có thể kết hợp:

- Snapshot thường xuyên cho storage chính.
- Archive trace được chọn theo incident hoặc policy.
- Backup định kỳ sang account/region độc lập.
- Immutable retention cho các bản backup quan trọng.
- Bản lưu cấu hình và metadata mỗi lần release/upgrade.
- Kiểm tra restore theo lịch.

Áp dụng retention tiers phù hợp:

| Tầng | Mục đích | Ví dụ thời hạn |
|---|---|---|
| Primary | Truy vấn nhanh | Ngày hoặc tuần |
| Archive | Điều tra/audit | Tuần, tháng hoặc theo chính sách |
| Backup gần | Khôi phục nhanh | Một số chu kỳ gần nhất |
| Backup dài hạn | Phục hồi khi lỗi phát hiện muộn | Tháng hoặc theo yêu cầu tuân thủ |

Không dùng thời hạn ví dụ làm policy mặc định. Cần tính chi phí, legal hold, data deletion request và dữ liệu nhạy cảm trong trace.

## 16. Kiểm tra tính toàn vẹn của archive và backup

Thông báo “backup job thành công” chỉ là bước đầu. Cần kiểm tra nội dung và khả năng đọc:

### Với archive

- Artifact tồn tại và có kích thước hợp lý.
- Trace ID khớp với nguồn.
- Số span và các span quan trọng còn đủ.
- Resource, scope, attributes, events, links và status được giữ theo yêu cầu.
- JSON hoặc format khác parse được.
- Checksum khớp nếu có.
- Catalog trỏ đúng object.
- Người có quyền phù hợp có thể đọc lại.

### Với backup

- Snapshot/repository state báo thành công và không có shard/table/part lỗi ngoài dự kiến.
- Manifest ghi đúng source cluster, backend version và thời điểm consistency.
- Metadata/schema cần thiết có trong phạm vi backup.
- Artifact có thể đọc từ account/region DR.
- Encryption key có thể được lấy lại.
- Restore sang môi trường cô lập thành công.
- Jaeger Query Service có thể truy vấn trace fixture sau restore.
- Dashboard/canary và access policy hoạt động ở môi trường phục hồi.

Kiểm tra checksum chỉ chứng minh byte không đổi so với checksum đã tạo; nó không chứng minh payload có thể parse hoặc storage có thể restore.

## 17. Restore drill: cách chứng minh backup dùng được

Restore drill phải chạy ở môi trường cô lập, không ghi đè production. Quy trình mẫu:

1. Chọn một backup đã hoàn tất và còn trong retention.
2. Cấp quyền DR theo quy trình break-glass hoặc role được phê duyệt.
3. Dựng storage backend tương thích trong môi trường riêng.
4. Khôi phục snapshot và metadata theo hướng dẫn của backend.
5. Khôi phục Jaeger v2 configuration cùng version tương thích.
6. Cấp lại secret/certificate từ secret manager.
7. Khởi chạy Query Service trỏ vào storage phục hồi.
8. Truy vấn một tập trace ID đã ghi trong test manifest.
9. So sánh số span, resource, timestamp và các field cần thiết.
10. Đo thời gian restore và xác nhận RPO/RTO thực tế.
11. Ghi nhận lỗi, cập nhật runbook và lặp lại sau khi sửa.

Một restore drill chỉ mở được cluster nhưng không truy vấn được trace là chưa đạt. Một restore drill chỉ khôi phục một file JSON không chứng minh storage backend hoặc Jaeger service có thể phục hồi.

### Kiểm tra sau restore

| Kiểm tra | Bằng chứng |
|---|---|
| Backend health | Cluster/node/table health |
| Schema | Index mapping/table schema tương thích |
| Data integrity | Trace ID và span count khớp |
| Query | Query Service trả trace đúng |
| UI/API | Người dùng test truy cập được theo policy |
| Security | TLS, identity và authorization hoạt động |
| Performance | Query latency nằm trong ngưỡng chấp nhận |
| Recovery timing | RTO/RPO đo được |

## 18. Nâng cấp Jaeger hoặc storage không thay thế backup

Upgrade Jaeger v2, Collector component hoặc storage backend có thể thay đổi schema, config và cách đọc dữ liệu. Trước upgrade:

1. Ghi nhận version hiện tại và image digest.
2. Lưu config revision cùng manifest triển khai.
3. Tạo backup storage theo cơ chế backend hỗ trợ.
4. Kiểm tra snapshot và encryption key.
5. Đọc release notes và compatibility requirements.
6. Thử restore hoặc migration trên môi trường staging.
7. Xác nhận query trace cũ và trace mới sau upgrade.
8. Giữ rollback plan với dữ liệu tương thích.

Archive trace riêng lẻ không đủ rollback một migration storage nếu migration thay đổi index, mapping hoặc schema toàn cục. Snapshot backup giúp quay lại consistency point trước upgrade nếu backend hỗ trợ restore tương thích.

### Không restore snapshot cũ vào production đang chạy tùy tiện

Restore có thể ghi đè dữ liệu mới hoặc thay đổi trạng thái cluster. Trước khi restore production, cần xác định:

- Phạm vi index/table sẽ bị thay thế.
- Dữ liệu phát sinh sau snapshot có bị mất không.
- Có thể restore vào cluster mới rồi chuyển traffic không.
- Có cần replay dữ liệu từ Kafka hoặc nguồn khác không.
- Ai phê duyệt và ai theo dõi cutover.

Ưu tiên phục hồi vào môi trường mới rồi xác minh trước khi chuyển query traffic nếu kiến trúc cho phép.

## 19. Bảo vệ dữ liệu và tuân thủ

Trace có thể chứa thông tin định danh, URL, query string, SQL, exception, headers và metadata nội bộ. Archive và backup kéo dài thời gian tồn tại của dữ liệu đó.

Chính sách cần quy định:

- Mục đích lưu archive/backup.
- Data classification của trace.
- Field nào phải redact trước khi export.
- Ai được truy vấn hoặc tải archive.
- Ai được đọc/xóa backup.
- Retention và legal hold.
- Cách xử lý yêu cầu xóa dữ liệu.
- Mã hóa khi truyền và khi lưu.
- Audit access và administrative changes.
- Quy trình hủy an toàn khi hết thời hạn.

Không archive mọi trace vô thời hạn chỉ vì storage còn chỗ. Cần giới hạn theo nhu cầu vận hành và yêu cầu tuân thủ. Không dùng backup làm cách né tránh policy deletion; nếu dữ liệu phải xóa, xác định cách xử lý bản backup theo chính sách pháp lý và kỹ thuật.

## 20. Monitoring cho backup và archive pipeline

Backup cũng là một pipeline cần được giám sát. Các tín hiệu nên có:

| Nhóm | Tín hiệu |
|---|---|
| Job execution | Last successful backup, job duration, failure count |
| Coverage | Index/table/partition/object được backup, snapshot completeness |
| Freshness | Age của backup gần nhất so với RPO |
| Capacity | Repository usage, growth rate, free capacity |
| Integrity | Checksum failures, snapshot warnings, restore validation |
| Security | Access denied, policy change, delete attempt, key status |
| Replication | Cross-account/region copy lag |
| Restore | Last successful restore drill, measured RTO |
| Archive | Export count, failed export, missing catalog entry |

Alert khi backup quá hạn, snapshot thiếu shard, repository không truy cập được, replication dừng hoặc encryption key sắp hết hạn. Đừng chỉ alert khi cron/job trả exit code khác zero; job có thể thành công nhưng backup không đủ phạm vi.

### Các SLO backup có thể theo dõi

- Tỷ lệ backup hoàn thành đúng lịch.
- Tuổi backup gần nhất.
- Tỷ lệ snapshot được restore thành công.
- Tỷ lệ trace fixture truy vấn được sau restore.
- Thời gian restore p50/p95.
- Tỷ lệ archive artifact vượt qua kiểm tra integrity.

SLO cần đo trên các lần chạy thực tế, đặc biệt là restore drill. Không coi snapshot success rate là chỉ số thay thế cho restore success rate.

## 21. Troubleshooting archive và backup

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Trace archive không tìm thấy | Trace không được export, sai ID hoặc catalog thiếu | So sánh primary trace ID với archive manifest |
| Archive có file nhưng không parse | Export bị cắt, format/version không khớp | Kiểm tra content type, checksum và schema |
| Archive chỉ có một phần span | Export lấy span/selection thay vì toàn trace | So sánh span count và phạm vi API response |
| Snapshot thành công nhưng restore lỗi | Thiếu metadata, version không tương thích hoặc repository lỗi | Đọc snapshot details và backend restore log |
| Restore xong nhưng Query Service không đọc được | Config/schema/credential sai hoặc endpoint khác | Kiểm tra storage config, mapping và permissions |
| Backup tồn tại nhưng không giải mã được | Mất key hoặc quyền KMS | Kiểm tra key reference và DR role |
| Backup bị xóa cùng production | Dùng chung account/credential/lifecycle | Rà soát failure domain và immutable policy |
| Snapshot thiếu shard/table | Snapshot không hoàn chỉnh hoặc backend đang lỗi | Kiểm tra trạng thái từng shard/table/part |
| Catalog không khớp artifact | Pipeline ghi catalog và object không nguyên tử | Đối soát manifest, object key và checksum |
| Restore vượt RTO | Dung lượng lớn, thiếu capacity hoặc runbook thiếu bước | Đo từng giai đoạn và tối ưu DR environment |

Không xóa backup cũ để giải phóng dung lượng trước khi xác nhận bản mới đã hoàn tất, được kiểm tra và đáp ứng retention policy. Không thử restore trực tiếp vào production để debug snapshot.

## 22. Runbook tạo backup độc lập

Một quy trình định kỳ có thể gồm:

1. Xác định storage backend, phạm vi index/table và version.
2. Xác nhận repository DR, account/region và quyền ghi.
3. Xác nhận encryption key cùng quyền phục hồi.
4. Tạo consistency point bằng công cụ backend hỗ trợ.
5. Chạy snapshot/backup và theo dõi trạng thái từng thành phần.
6. Ghi manifest, config revision và timestamp.
7. Chuyển bản backup sang immutable/independent repository nếu bước tạo chưa ở đó.
8. Kiểm tra checksum/metadata và khả năng đọc artifact.
9. Cập nhật backup catalog.
10. Alert nếu freshness vượt RPO hoặc snapshot không đầy đủ.
11. Lên lịch restore drill và lưu kết quả.

## 23. Runbook archive một trace quan trọng

Với một trace cần giữ riêng:

1. Xác định incident/case và lý do lưu.
2. Lấy trace ID từ Jaeger hoặc log tương quan.
3. Xác minh trace đầy đủ trong primary storage.
4. Export bằng API/feature được hỗ trợ của release đang chạy.
5. Kiểm tra JSON/format, span count và metadata.
6. Tính checksum nếu workflow yêu cầu.
7. Ghi artifact vào archive repository.
8. Tạo catalog entry với trace ID, service, time, incident và retention expiry.
9. Thử đọc lại bằng danh tính được cấp quyền.
10. Áp dụng access control và retention policy.

Nếu archive chỉ hỗ trợ lookup theo trace ID, ghi rõ giới hạn này cho người dùng. Nếu cần tìm kiếm theo service/time range, xây catalog/index phù hợp và backup catalog độc lập.

## 24. Bài thực hành: chứng minh archive không thay thế backup

Thực hiện trong môi trường lab với dữ liệu trace tổng hợp:

1. Gửi một tập trace có trace ID đã biết vào Jaeger.
2. Export một trace sang archive repository.
3. Xác minh archive có đủ span và có thể đọc lại.
4. Tạo backup snapshot storage theo hướng dẫn backend.
5. Sao chép backup sang account hoặc repository độc lập.
6. Dựng một storage cluster cô lập và restore snapshot.
7. Khởi chạy Query Service với cấu hình tương thích.
8. Truy vấn các trace ID fixture và so sánh span count.
9. Thử dựng lại cấu hình từ version control và secret reference.
10. Đo thời gian phục hồi, ghi nhận dữ liệu không có trong archive/backup.

Sau bài thực hành, trả lời:

- Archive có khôi phục được index hoặc schema không?
- Archive có giữ mọi trace hay chỉ trace được chọn?
- Nếu mất account production, có thể truy cập archive không?
- Nếu mất encryption key, có thể giải mã backup không?
- Có thể dựng lại Query Service và truy vấn trace trong RTO không?
- RPO đo được có đáp ứng mục tiêu không?

## 25. Checklist production

Trước khi tuyên bố đã có archive và backup an toàn, xác nhận:

- Đã phân biệt primary retention, archive, export và backup.
- Đã xác minh archive feature/API thực tế của Jaeger release.
- Đã ghi rõ phạm vi trace được archive và giới hạn query.
- Archive catalog có thể tìm lại artifact và được backup.
- Backup storage dùng cơ chế snapshot/backup được backend hỗ trợ.
- Snapshot có consistency point và trạng thái hoàn tất rõ ràng.
- Backup bao gồm metadata/schema cần để restore.
- Jaeger config, deployment version và image digest được lưu.
- Secret/certificate/encryption key có quy trình phục hồi độc lập.
- Backup repository tách failure domain khỏi production.
- Quyền xóa và retention được bảo vệ bằng immutable policy phù hợp.
- Có cross-account/region copy khi RPO/RTO yêu cầu.
- Manifest ghi source, version, timestamp, consistency và checksum.
- Có alert cho backup freshness, completeness, capacity và key expiry.
- Restore drill đã khôi phục được trace fixture qua Query Service.
- RPO/RTO được đo, ghi nhận và so sánh với mục tiêu.
- Upgrade/migration có backup và rollback plan tương thích.
- Retention, legal hold, redaction và deletion policy áp dụng cho cả archive lẫn backup.

## 26. Nguyên tắc cần nhớ

- Archive giữ trace để tra cứu lâu dài; backup tạo khả năng phục hồi sau mất mát hoặc hỏng hóc.
- Archive có thể chỉ chứa trace được chọn và không bao gồm index, schema, config, secret hoặc deployment state.
- Một archive nằm cùng cluster, account, region, credential hoặc encryption key có thể mất cùng production.
- Backup độc lập cần failure domain riêng, quyền truy cập tách biệt và retention chống xóa phù hợp.
- Dùng snapshot/backup mechanism được storage backend hỗ trợ; không coi copy file đang hoạt động là snapshot hợp lệ.
- Ghi version, consistency point, schema, config revision và key reference cùng backup.
- Checksum giúp phát hiện thay đổi byte nhưng không chứng minh restore/query thành công.
- Restore drill phải dựng backend và Query Service trong môi trường cô lập, sau đó truy vấn trace fixture.
- RPO/RTO chỉ đáng tin khi đo trên backup có thể restore.
- Archive và backup đều phải tuân thủ data classification, encryption, access audit và deletion policy.
- Trước upgrade Jaeger hoặc storage, tạo backup tương thích và kiểm tra đường rollback.

Archive là cách giữ lại bằng chứng truy vết có giá trị; backup độc lập là phương tiện khôi phục khi hệ thống lưu trữ gặp sự cố. Hãy xác định rõ phạm vi của từng cơ chế, tách chúng khỏi failure domain production, bảo vệ metadata và khóa mã hóa, rồi chứng minh khả năng phục hồi bằng restore drill. Chỉ khi trace fixture có thể được truy vấn trong môi trường độc lập và RPO/RTO đạt mục tiêu, nhóm mới có bằng chứng rằng chiến lược backup đang hoạt động.
