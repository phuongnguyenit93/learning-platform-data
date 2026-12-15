# Mục tiêu mất dữ liệu và thời gian phục hồi: RPO và RTO

Một cửa hàng trực tuyến đang xử lý đơn hàng thì máy chủ cơ sở dữ liệu gặp sự cố. Nhóm vận hành phải trả lời hai câu hỏi: **có thể mất tối đa bao nhiêu dữ liệu đã ghi nhận**, và **mất bao lâu để dịch vụ hoạt động trở lại**? Hai câu hỏi này là nền tảng của kế hoạch khôi phục sau sự cố.

- **RPO (Recovery Point Objective)** là mức mất dữ liệu tối đa mà tổ chức chấp nhận, thường đo bằng khoảng thời gian từ thời điểm sự cố tới điểm dữ liệu gần nhất có thể khôi phục nhất quán.
- **RTO (Recovery Time Objective)** là khoảng thời gian gián đoạn tối đa mà tổ chức chấp nhận trước khi dịch vụ cần được khôi phục về mức hoạt động đã xác định.

RPO và RTO là **mục tiêu nghiệp vụ**. Backup, WAL archive, replication, standby, hạ tầng dự phòng và quy trình vận hành là các biện pháp kỹ thuật để đáp ứng mục tiêu đó. Có bản backup chưa đủ để chứng minh hệ thống đạt RPO/RTO; phải đo được điểm phục hồi, thời gian khôi phục và kiểm thử định kỳ.

Bài học thuộc chương **Vận hành cơ bản** của mô-đun **DATABASE_FUNDAMENTALS**, kết nối kiến thức giao dịch, lưu trữ, backup, replication, bảo mật và vận hành DBMS. Ví dụ dùng PostgreSQL; tên cấu hình, công cụ và khả năng cụ thể có thể khác giữa các hệ quản trị.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Định nghĩa RPO và RTO, phân biệt mục tiêu mất dữ liệu với mục tiêu thời gian gián đoạn.
2. Tính lượng dữ liệu có thể mất dựa trên điểm khôi phục gần nhất.
3. Xây dựng chiến lược backup và Point-in-Time Recovery (PITR) phù hợp với RPO.
4. Phân biệt replication đồng bộ, bất đồng bộ, failover và khôi phục từ backup.
5. Ước lượng RTO theo từng giai đoạn của quy trình phục hồi.
6. Theo dõi WAL archive, replication lag và trạng thái backup của PostgreSQL.
7. Viết runbook khôi phục có bước xác minh dữ liệu và chuyển hướng traffic.
8. Đánh giá RPO/RTO bằng diễn tập restore và disaster recovery (DR drill).

## 2. RPO và RTO có ý nghĩa gì?

### 2.1. Recovery Point Objective (RPO)

RPO trả lời: **nếu sự cố xảy ra bây giờ, tổ chức chấp nhận phải quay về thời điểm nào?**

Ví dụ:

- RPO = 24 giờ: có thể chấp nhận mất tối đa khoảng một ngày thay đổi dữ liệu.
- RPO = 1 giờ: cần có một điểm khôi phục nhất quán không cũ hơn giới hạn một giờ so với thời điểm sự cố.
- RPO = 5 phút: cần bảo vệ thay đổi dữ liệu với độ trễ và khoảng trống khôi phục rất nhỏ.
- RPO gần 0: cần kiến trúc bảo vệ dữ liệu gần như liên tục; không có nghĩa là không còn rủi ro trong mọi tình huống.

RPO không nhất thiết bằng chu kỳ tạo full backup. Nếu có base backup và WAL được archive liên tục, PostgreSQL có thể khôi phục tới một thời điểm nằm giữa hai lần tạo base backup. Ngược lại, nếu WAL archive bị gián đoạn, có backup mới nhưng thiếu WAL cần thiết thì điểm khôi phục thực tế có thể cũ hơn mong muốn.

### 2.2. Recovery Time Objective (RTO)

RTO trả lời: **từ lúc dịch vụ gián đoạn, mất bao lâu để khôi phục hoạt động ở mức được chấp nhận?**

RTO thường bao gồm:

- Phát hiện và xác nhận sự cố.
- Quyết định kích hoạt phương án phục hồi.
- Cấp phát hoặc mở hạ tầng thay thế.
- Restore backup hoặc promote standby.
- Replay WAL và kiểm tra tính nhất quán.
- Khôi phục kết nối ứng dụng, secret, chứng thư và mạng.
- Kiểm thử nghiệp vụ, chuyển traffic và theo dõi sau phục hồi.

Chỉ khởi động được tiến trình PostgreSQL chưa chắc đã hoàn thành RTO. Nếu ứng dụng chưa kết nối được, dữ liệu chưa xác minh hoặc giao dịch quan trọng chưa hoạt động, dịch vụ chưa được khôi phục theo mục tiêu nghiệp vụ.

### 2.3. So sánh nhanh

| Tiêu chí | RPO | RTO |
|---|---|---|
| Câu hỏi | Chấp nhận mất dữ liệu tới mức nào? | Chấp nhận gián đoạn trong bao lâu? |
| Đơn vị thường dùng | Giây, phút, giờ | Phút, giờ |
| Phụ thuộc chính | Backup interval, WAL/archive lag, replication lag, tính nhất quán bản sao | Hạ tầng dự phòng, tốc độ restore/replay, runbook, nhân sự và kiểm thử |
| Bằng chứng | Điểm dữ liệu khôi phục gần nhất có thể xác minh | Thời gian từ lúc gián đoạn tới khi dịch vụ đạt tiêu chí hoạt động |

Hai mục tiêu độc lập nhưng có liên hệ. Kiến trúc có thể đạt RPO rất nhỏ nhưng RTO dài nếu phải restore một database lớn từ backup. Ngược lại, standby có thể được promote nhanh để giảm RTO, nhưng nếu replication bất đồng bộ bị trễ thì RPO có thể lớn hơn.

### 2.4. Hình dung điểm phục hồi và thời gian gián đoạn

```mermaid
flowchart LR
    A["Điểm dữ liệu gần nhất có thể phục hồi"] --> B["Sự cố xảy ra"]
    B --> C["Phát hiện và khởi động khôi phục"]
    C --> D["Database và ứng dụng hoạt động lại"]
    A ---|"Khoảng mất dữ liệu: RPO thực tế"| B
    B ---|"Khoảng gián đoạn đến khi dịch vụ sẵn sàng: RTO thực tế"| D
```

RPO nhìn về phía dữ liệu trước sự cố; RTO đo thời gian cần để dịch vụ trở lại sau sự cố. Hai khoảng đo có điểm bắt đầu/kết thúc khác nhau.

## 3. Cách tính RPO và RTO

### 3.1. Tính mức mất dữ liệu thực tế

Gọi:

- T_failure: thời điểm sự cố làm hệ thống ngừng hoạt động hoặc mất dữ liệu.
- T_recovery_point: thời điểm mới nhất mà dữ liệu có thể khôi phục nhất quán.

Khoảng mất dữ liệu thực tế:

```text
Actual data loss window = T_failure - T_recovery_point
```

Hệ thống đạt mục tiêu nếu:

```text
Actual data loss window <= RPO target
```

Ví dụ, hệ thống gặp sự cố lúc 10:30. WAL archive đầy đủ tới 10:27 và có thể replay tới điểm đó. Khoảng mất dữ liệu là khoảng 3 phút. Nếu RPO mục tiêu là 5 phút, ví dụ này đáp ứng mục tiêu, với điều kiện WAL chain và base backup thực sự khôi phục được.

Không lấy thời điểm file backup được tạo làm điểm khôi phục nếu hệ thống có WAL hoặc log liên tục. Điểm phục hồi phải dựa trên dữ liệu nhất quán cuối cùng có thể restore, không chỉ dựa vào timestamp của một file.

### 3.2. Tính thời gian phục hồi thực tế

Một mô hình đơn giản:

```text
Actual RTO =
    detection and declaration
  + infrastructure preparation
  + backup restore or standby promotion
  + WAL replay
  + validation
  + application cutover
```

Ví dụ:

| Giai đoạn | Thời gian giả định |
|---|---:|
| Phát hiện và tuyên bố sự cố | 5 phút |
| Cấp phát/mở máy chủ thay thế | 8 phút |
| Restore base backup | 25 phút |
| Replay WAL | 7 phút |
| Kiểm tra dữ liệu và ứng dụng | 8 phút |
| Chuyển traffic và xác nhận | 5 phút |
| **Tổng thời gian** | **58 phút** |

Nếu RTO mục tiêu là 60 phút, ví dụ đạt mục tiêu với biên dự phòng rất nhỏ. Khi triển khai thực tế cần dùng số liệu đo nhiều lần, xét tải cao điểm và thêm thời gian dự phòng; không dùng tốc độ restore lý thuyết để cam kết RTO.

## 4. Chuyển yêu cầu nghiệp vụ thành thiết kế kỹ thuật

Trước khi chọn công cụ, hãy hỏi chủ hệ thống:

1. Dữ liệu nào quan trọng nhất: đơn hàng, thanh toán, tồn kho, log hay báo cáo?
2. Mất bao nhiêu phút dữ liệu có thể chấp nhận?
3. Dịch vụ có thể ngừng bao lâu?
4. Có thời gian bảo trì được phép hay phải phục hồi mọi thời điểm?
5. Một số chức năng có thể hoạt động ở chế độ hạn chế trong khi DB chính phục hồi không?
6. Dữ liệu có yêu cầu lưu trữ, audit hoặc khôi phục theo quy định riêng không?

Không nhất thiết mọi database hoặc mọi bảng có cùng RPO/RTO. Hệ thống thanh toán có thể cần RPO/RTO nghiêm ngặt hơn kho dữ liệu phân tích có thể tái tạo từ nguồn.

### 4.1. Ví dụ phân loại dịch vụ

| Dịch vụ | RPO mục tiêu minh họa | RTO mục tiêu minh họa | Biện pháp có thể cân nhắc |
|---|---:|---:|---|
| Đơn hàng và thanh toán | 1 phút | 15 phút | WAL liên tục, standby phù hợp, failover được diễn tập, backup độc lập |
| Quản lý nội dung | 15 phút | 2 giờ | Base backup định kỳ, WAL archive, standby hoặc máy chủ restore sẵn |
| Kho báo cáo có thể tái tạo | 24 giờ | 24 giờ | Backup theo lịch, dữ liệu nguồn có thể nạp lại |

Đây chỉ là ví dụ để minh họa cách phân loại, không phải chuẩn chung. RPO/RTO phải được chủ nghiệp vụ, vận hành và bảo mật thống nhất dựa trên tác động của sự cố và chi phí.

## 5. Backup, WAL và Point-in-Time Recovery

```mermaid
flowchart TB
    P["PostgreSQL Primary"] -->|"Streaming replication"| S["Standby"]
    P -->|"Base backup"| B["Backup repository"]
    P -->|"WAL archive liên tục"| W["WAL archive storage"]
    B --> R["Recovery host"]
    W -->|"Replay tới recovery target"| R
    S -->|"Promote khi failover phù hợp"| R
    R --> V["Validate dữ liệu và ứng dụng"]
```

Sơ đồ mô tả hai đường phục hồi khác nhau: promote standby để khôi phục khả năng phục vụ nhanh, hoặc restore base backup và replay WAL để quay về một recovery target. Không nên coi hai đường này thay thế lẫn nhau trong mọi sự cố.

### 5.1. Base backup

Base backup là bản sao vật lý đủ để làm nền cho việc khôi phục một PostgreSQL cluster. Nó có thể được tạo bằng công cụ như pg_basebackup hoặc giải pháp backup tương thích với PostgreSQL.

Base backup định kỳ giúp khôi phục nhanh hơn so với việc chỉ có một chuỗi log rất dài. Tuy nhiên, nó chỉ đại diện cho một điểm dữ liệu trong quá trình backup; để khôi phục tới thời điểm sau đó, cần có WAL đầy đủ.

### 5.2. WAL archive

WAL (Write-Ahead Log) ghi lại các thay đổi cần thiết để phục hồi database. Với archive mode, PostgreSQL có thể chuyển các WAL segment đã hoàn tất sang nơi lưu trữ riêng.

Một chuỗi phục hồi PITR cần:

- Một base backup hợp lệ.
- WAL liên tục từ khoảng thời gian cần thiết để phục hồi base backup tới recovery target.
- Đúng timeline và metadata cần thiết.
- Quyền truy cập, khóa mã hóa và hạ tầng để đọc backup/WAL.

Nếu thiếu một WAL segment bắt buộc, không thể replay vượt qua khoảng trống đó bằng cách chỉ có các segment sau.

### 5.3. Point-in-Time Recovery (PITR)

PITR cho phép phục hồi database tới một thời điểm cụ thể trước sự cố, ví dụ ngay trước khi một thao tác DELETE nhầm được commit.

Luồng tổng quát:

1. Chọn base backup phù hợp.
2. Khôi phục base backup vào một môi trường đích.
3. Cấu hình nơi lấy WAL archive.
4. Replay WAL tới thời điểm hoặc transaction target đã chọn.
5. Dừng recovery tại điểm mong muốn.
6. Kiểm tra dữ liệu và mở database cho ứng dụng theo quy trình.

PITR đặc biệt hữu ích khi dữ liệu bị xóa nhầm, cập nhật sai hoặc hỏng logic nhưng cần quay về thời điểm trước khi lỗi xảy ra. Cần lưu ý rằng restore PITR thường tạo một cluster phục hồi riêng; không đơn giản là đảo ngược một câu SQL trên production.

### 5.4. Backup interval không phải lúc nào cũng bằng RPO

Giả sử tạo base backup mỗi ngày nhưng archive WAL liên tục và được giám sát, hệ thống vẫn có thể khôi phục tới một thời điểm gần sự cố. Trong trường hợp đó, RPO phụ thuộc độ trễ archive và tính đầy đủ của WAL chain, không chỉ chu kỳ base backup.

Nếu chỉ tạo backup mỗi 24 giờ và không có log liên tục, RPO có thể gần 24 giờ. Nếu WAL archive bị trễ 20 phút trong khi mục tiêu là 5 phút, hệ thống không đạt RPO tại thời điểm đó dù lịch base backup vẫn chạy thành công.

## 6. Replication và ảnh hưởng tới RPO

Replication duy trì bản sao dữ liệu trên một máy chủ khác. Nó có thể hỗ trợ tính sẵn sàng cao và giảm thời gian chuyển đổi, nhưng không thay thế backup.

### 6.1. Asynchronous replication

Với replication bất đồng bộ, primary có thể xác nhận transaction commit trước khi standby nhận hoặc replay WAL tương ứng.

Ưu điểm:

- Primary không phải chờ standby xác nhận mỗi commit.
- Độ trễ ghi thường thấp hơn synchronous replication.
- Phù hợp khi chấp nhận một khoảng mất dữ liệu nhỏ trong một số tình huống lỗi.

Rủi ro:

- Nếu primary hỏng đột ngột, standby có thể chưa nhận hoặc replay các commit gần nhất.
- Khi promote standby bị trễ, những thay đổi chưa có trên standby có thể mất.
- Replication lag thay đổi theo tải, mạng và tốc độ replay.

Với async replication, cần đo lag liên tục và xác định hành vi khi lag vượt RPO. Một con số lag thấp ở thời điểm bình thường không bảo đảm không có khoảng trễ lớn đúng lúc sự cố.

### 6.2. Synchronous replication

Với synchronous replication, primary có thể chờ standby xác nhận một mức độ ghi WAL trước khi báo commit thành công cho client. Trong PostgreSQL, hành vi cụ thể phụ thuộc synchronous_standby_names và synchronous_commit.

Các mức chờ có ý nghĩa khác nhau:

- remote_write: standby đã ghi WAL tới hệ điều hành nhưng chưa nhất thiết flush bền vững xuống storage.
- on (mặc định): chờ standby xác nhận WAL đã flush bền vững.
- remote_apply: chờ standby replay WAL, nhờ đó thay đổi đã được áp dụng ở standby.

Synchronous replication có thể giảm nguy cơ mất các transaction đã được xác nhận, nếu failover chọn đúng standby đã xác nhận và hệ thống duy trì các giả định về quorum/consistency. Đổi lại, latency commit tăng và nếu không có standby đáp ứng, khả năng ghi có thể bị ảnh hưởng.

Synchronous replication không tự bảo vệ trước mọi lỗi logic. Một câu DELETE sai được commit vẫn có thể được replicate tới standby.

### 6.3. Replication không phải backup

Nếu người dùng xóa nhầm một bảng trên primary:

- Thay đổi có thể được replicate sang standby.
- Failover sang standby không khôi phục dữ liệu trước khi xóa.
- Cần backup/PITR hoặc bản sao lịch sử độc lập để quay về trước thời điểm thao tác sai.

Vì vậy, kiến trúc tốt thường kết hợp replication cho availability với backup/PITR để phục hồi dữ liệu lịch sử.

## 7. Các mô hình khôi phục sau thảm họa

| Mô hình | Đặc điểm | Tác động tới RTO | Chi phí tương đối |
|---|---|---|---|
| Cold site | Hạ tầng thay thế chưa chạy hoặc cần chuẩn bị nhiều bước | Thường dài | Thấp hơn |
| Warm standby | Có máy chủ/hạ tầng đã chuẩn bị, cần đồng bộ hoặc hoàn tất một số bước | Trung bình | Trung bình |
| Hot standby | Standby đang chạy và nhận replication liên tục | Có thể ngắn | Cao hơn |
| Active-active | Nhiều site cùng phục vụ theo kiến trúc hỗ trợ ghi/định tuyến | Có thể giảm gián đoạn nhưng xử lý xung đột phức tạp | Cao và phức tạp |

Không có mô hình nào tự động đạt một RPO/RTO cụ thể. Cần tính thời gian phát hiện, quyết định, fencing primary cũ, promote, chuyển DNS/load balancer, xác minh và khả năng của ứng dụng.

### 7.1. Failover cần tránh split-brain

Khi primary cũ bị cô lập mạng, không được mặc định rằng nó đã tắt. Nếu promote standby trong khi primary cũ vẫn nhận ghi, hai node có thể cùng nhận dữ liệu mới và tạo ra hai lịch sử khác nhau.

Runbook cần có bước **fencing**: bảo đảm primary cũ không còn nhận ghi trước hoặc trong quá trình chuyển vai trò theo thiết kế. Việc này có thể dựa trên hạ tầng, quyền điều khiển, lease, watchdog hoặc cơ chế quản lý cluster đã được kiểm chứng.

### 7.2. Phụ thuộc ngoài database

Khôi phục DB chưa đủ nếu thiếu:

- Network, DNS, firewall và load balancer.
- Secret, certificate, KMS và quyền truy cập khóa.
- Phiên bản ứng dụng, schema migration và cấu hình.
- Message broker, object storage, cache và dịch vụ thanh toán.
- Nhân sự có quyền phê duyệt failover hoặc restore.

RTO dịch vụ cần tính các phụ thuộc này, không chỉ thời gian PostgreSQL khởi động.

## 8. Quy trình khôi phục (Recovery Runbook)

Một runbook có thể tổ chức theo các bước sau:

1. **Phát hiện và phân loại:** xác định đây là lỗi máy chủ, hỏng storage, xóa nhầm, lỗi logic, mất site hay sự cố mạng.
2. **Kích hoạt:** ghi nhận thời điểm bắt đầu gián đoạn, tuyên bố incident và chỉ định người điều phối.
3. **Bảo toàn hiện trạng:** tránh thao tác phá hủy backup/WAL; cô lập node có nguy cơ ghi sai.
4. **Chọn recovery point:** xác định base backup, WAL chain, standby hoặc PITR target có thể sử dụng.
5. **Chuẩn bị môi trường:** cấp phát máy chủ, storage, mạng, quyền và khóa.
6. **Khôi phục dữ liệu:** restore base backup và replay WAL, hoặc promote standby theo runbook.
7. **Xác minh:** kiểm tra trạng thái DB, dữ liệu quan trọng, constraint, sequence, replication và quyền.
8. **Khôi phục ứng dụng:** kiểm tra kết nối, secret, TLS, DNS, background job và dịch vụ phụ thuộc.
9. **Chuyển traffic:** chuyển ứng dụng sang endpoint phục hồi theo kế hoạch; tránh để primary cũ tiếp tục nhận ghi.
10. **Theo dõi và đối soát:** theo dõi lỗi, latency, dữ liệu phát sinh trong thời gian gián đoạn và thực hiện failback khi đủ điều kiện.

### 8.1. Tiêu chí hoàn tất phục hồi

Không đánh dấu hoàn tất chỉ vì tiến trình DB đang chạy. Cần xác nhận tối thiểu:

- DB nhận kết nối từ ứng dụng đúng role và TLS.
- Các bảng, schema và constraint quan trọng tồn tại.
- Dữ liệu đạt recovery point đã tuyên bố.
- Các truy vấn đọc/ghi nghiệp vụ chính chạy thành công.
- Job nền và replication hoạt động theo trạng thái mong muốn.
- Không có hai primary cùng nhận ghi.
- Người phụ trách nghiệp vụ chấp nhận mức dữ liệu phục hồi.

## 9. Theo dõi RPO và replication trong PostgreSQL

Giám sát cần kết hợp trạng thái backup, WAL archive, replication lag và kiểm thử restore. Một câu SQL đơn lẻ không chứng minh toàn bộ hệ thống đạt RPO.

### 9.1. Theo dõi standby trên primary

```sql
SELECT
    application_name,
    state,
    sync_state,
    pg_size_pretty(
        pg_wal_lsn_diff(pg_current_wal_lsn(), replay_lsn)::bigint
    ) AS replay_lag_bytes,
    write_lag,
    flush_lag,
    replay_lag
FROM pg_stat_replication;
```

Truy vấn hiển thị trạng thái standby và khoảng cách LSN giữa WAL hiện tại trên primary với vị trí replay của standby. Số byte chênh lệch không trực tiếp bằng số phút mất dữ liệu; cần kết hợp tốc độ sinh WAL, thời gian và trạng thái mạng. Các trường lag có thể là NULL khi không có hoạt động tương ứng trong khoảng đo.

### 9.2. Theo dõi replay trên standby

```sql
SELECT
    pg_last_wal_receive_lsn() AS last_received_lsn,
    pg_last_wal_replay_lsn() AS last_replayed_lsn,
    pg_last_xact_replay_timestamp() AS last_replayed_commit,
    now() - pg_last_xact_replay_timestamp() AS time_since_last_commit;
```

time_since_last_commit có thể lớn khi hệ thống không có transaction ghi mới, dù standby đã theo kịp primary. Vì vậy không nên dùng riêng timestamp này làm cảnh báo replication lag; cần đối chiếu LSN, tải ghi và trạng thái sender/receiver.

### 9.3. Theo dõi WAL archive

```sql
SELECT
    archived_count,
    failed_count,
    last_archived_wal,
    last_archived_time,
    last_failed_wal,
    last_failed_time,
    stats_reset
FROM pg_stat_archiver;
```

Theo dõi số lần archive thành công/thất bại, thời điểm archive gần nhất, dung lượng backlog ở nơi lưu trữ và cảnh báo khi archive chậm hơn ngưỡng RPO. failed_count tăng hoặc thời điểm archive gần nhất quá cũ cần được điều tra ngay.

### 9.4. Theo dõi backup độc lập

Nên có hệ thống catalog hoặc báo cáo cho biết:

- Thời điểm bắt đầu/kết thúc base backup.
- Backup thành công hay thất bại.
- Kích thước, vị trí và checksum/validation theo công cụ.
- WAL segment cần thiết đã được lưu đầy đủ chưa.
- Thời hạn retention và trạng thái immutable/offsite.
- Kết quả restore test gần nhất và thời gian hoàn thành.

Một job backup báo SUCCESS nhưng không thể restore hoặc thiếu WAL vẫn không đáp ứng yêu cầu phục hồi.

## 10. Đo RTO bằng restore drill

Không thể biết RTO thực tế chỉ bằng cách đọc cấu hình. Cần diễn tập trong môi trường tách biệt, với dữ liệu và kích thước gần production.

### 10.1. Quy trình diễn tập

1. Chọn một backup đã tạo và xác định recovery target.
2. Tạo môi trường khôi phục tương đương về CPU, RAM, storage và network.
3. Ghi thời điểm bắt đầu.
4. Restore base backup và replay WAL.
5. Khởi động DB, chạy kiểm tra dữ liệu và ứng dụng.
6. Ghi thời điểm dịch vụ đạt tiêu chí phục hồi.
7. Tính actual RTO và actual recovery point.
8. Ghi các bước chờ, lỗi, thao tác thủ công và phụ thuộc chưa sẵn sàng.
9. Cập nhật runbook và diễn tập lại sau thay đổi kiến trúc.

### 10.2. Đo cả RPO lẫn RTO

Trong môi trường thử nghiệm, tạo một chuỗi giao dịch có timestamp hoặc ID tăng dần. Sau khi giả lập sự cố và restore:

- Xác định giao dịch cuối cùng có mặt trong bản phục hồi.
- So sánh với giao dịch cuối cùng đã xác nhận trước sự cố.
- Tính khoảng thời gian hoặc số giao dịch bị mất.
- Đo thời gian từ lúc bắt đầu sự cố tới khi ứng dụng vượt qua smoke test.

Không dùng dữ liệu khách hàng thật hoặc gây gián đoạn production chỉ để diễn tập. Thực hiện theo lịch, phạm vi và quy trình phê duyệt của tổ chức.

### 10.3. Đặt ngưỡng cảnh báo

Ví dụ với mục tiêu RPO 5 phút:

- Cảnh báo khi WAL archive age vượt 2 phút.
- Cảnh báo mức nghiêm trọng khi archive age hoặc standby lag tiến gần 5 phút.
- Cảnh báo ngay khi archive thất bại hoặc WAL backlog tăng liên tục.
- Tự động chuyển sang quy trình xử lý khi không còn điểm phục hồi hợp lệ trong giới hạn mục tiêu.

Ngưỡng 2 phút/5 phút chỉ là ví dụ. Cần chọn theo tải, chu kỳ archive, thời gian phát hiện và biên an toàn; không chờ vượt RPO mới hành động.

## 11. Những hiểu lầm thường gặp

| Hiểu nhầm | Cách hiểu đúng |
|---|---|
| “RPO là thời gian restore database.” | RPO đo mức mất dữ liệu chấp nhận được; thời gian restore thuộc RTO. |
| “RTO chỉ là thời gian PostgreSQL khởi động.” | RTO còn gồm phát hiện, quyết định, restore/replay, kiểm tra và chuyển ứng dụng. |
| “Backup mỗi ngày thì RPO chắc chắn là 24 giờ.” | Nếu có WAL archive liên tục và đầy đủ, PITR có thể khôi phục tới điểm gần hơn; nếu WAL thiếu, điểm phục hồi có thể cũ hơn. |
| “Có standby là không mất dữ liệu.” | Async standby có thể trễ; synchronous standby còn phụ thuộc cấu hình, quorum và lựa chọn node khi failover. |
| “Replication thay thế backup.” | Replication cũng truyền DELETE hoặc corruption; backup/PITR giữ khả năng quay về lịch sử. |
| “Backup SUCCESS nghĩa là restore được.” | Cần xác minh tính toàn vẹn, WAL chain, khóa và thử restore thực tế. |
| “RPO gần 0 là không có rủi ro.” | Lỗi logic, xóa nhầm, lỗi ứng dụng và sự cố đồng thời ở nhiều site vẫn có thể gây mất dữ liệu. |
| “Tăng số lần backup luôn giảm RTO.” | RTO còn phụ thuộc kích thước dữ liệu, tốc độ storage, WAL replay, hạ tầng và quy trình. |
| “Promote standby là hoàn tất DR.” | Cần fencing primary cũ, kiểm tra dữ liệu, chuyển traffic và xác minh phụ thuộc. |
| “Một lần diễn tập thành công đủ đảm bảo mãi mãi.” | Dữ liệu tăng, phiên bản đổi và kiến trúc đổi; cần diễn tập định kỳ. |

## 12. Bài tập vận dụng

### Bài 1. Tính RPO

Một hệ thống gặp sự cố lúc 14:00. Bản phục hồi nhất quán gần nhất có thể replay tới 13:54.

1. Actual data loss window là bao nhiêu?
2. Hệ thống có đạt RPO mục tiêu 5 phút không?
3. Cần cải thiện điều gì nếu mục tiêu là 2 phút?

### Bài 2. Tính RTO

Một quy trình phục hồi có các bước:

- Phát hiện và tuyên bố sự cố: 4 phút.
- Chuẩn bị hạ tầng: 6 phút.
- Restore backup: 18 phút.
- Replay WAL: 5 phút.
- Kiểm tra và chuyển traffic: 7 phút.

Tính actual RTO. Nếu mục tiêu là 45 phút, còn bao nhiêu phút dự phòng?

### Bài 3. Backup và WAL

Một PostgreSQL cluster tạo base backup mỗi đêm nhưng archive WAL liên tục. Vì sao có thể khôi phục tới một thời điểm gần sự cố hơn thời điểm base backup? Điều kiện nào khiến PITR thất bại?

### Bài 4. Replication

Primary dùng asynchronous replication. Khi primary hỏng, standby còn thiếu WAL của một số transaction đã được client nhận commit.

1. Vì sao tình huống này xảy ra?
2. Điều gì có thể giảm nguy cơ mất các commit đã xác nhận?
3. Vì sao synchronous replication vẫn không thay thế backup?

### Bài 5. Runbook

Một primary mất kết nối mạng nhưng chưa xác định đã tắt hay chưa. Nhóm vận hành định promote standby ngay.

Vì sao cần fencing? Nêu các bước cần xác nhận trước khi chuyển traffic để tránh split-brain.

### Bài 6. Diễn tập

Một tổ chức công bố RTO 30 phút nhưng chưa từng restore backup. Hãy thiết kế một restore drill và liệt kê số liệu cần ghi để xác minh RPO/RTO.

<details>
<summary>Gợi ý đáp án</summary>

**Bài 1.** Khoảng mất dữ liệu là 14:00 - 13:54 = 6 phút. Không đạt RPO 5 phút. Cần giảm độ trễ WAL archive/replication, tăng khả năng lưu WAL liên tục, giám sát backlog và kiểm thử chuỗi WAL.

**Bài 2.** Actual RTO = 4 + 6 + 18 + 5 + 7 = 40 phút. So với mục tiêu 45 phút, còn 5 phút dự phòng. Nên kiểm thử nhiều lần và có biên an toàn lớn hơn nếu thời gian restore dao động.

**Bài 3.** Base backup tạo nền; WAL liên tục ghi lại thay đổi sau điểm backup, cho phép replay tới recovery target. PITR thất bại nếu thiếu base backup hợp lệ, thiếu WAL segment cần thiết, sai timeline, WAL bị hỏng, không có quyền/khóa giải mã hoặc recovery target không khả dụng.

**Bài 4.** Async primary không chờ standby nhận/replay WAL trước khi xác nhận commit, nên standby có thể trễ khi primary hỏng. Synchronous replication với cấu hình và failover đúng có thể giảm nguy cơ mất commit đã xác nhận, đổi lại latency/availability. Nó vẫn replicate lỗi logic và thao tác xóa nhầm; backup/PITR cần để phục hồi lịch sử.

**Bài 5.** Nếu primary cũ vẫn nhận ghi trong khi standby được promote, hai node có thể cùng nhận ghi và tạo ra hai lịch sử khác nhau. Cần xác định trạng thái node cũ, fence/tắt quyền ghi hoặc cô lập nó, xác nhận standby có recovery point chấp nhận được, promote đúng node, cập nhật endpoint và chỉ cho ứng dụng ghi vào một primary.

**Bài 6.** Chọn backup và WAL chain, dựng môi trường có cấu hình tương đương, đo từ lúc bắt đầu tới khi ứng dụng vượt smoke test, ghi từng mốc phát hiện/khai báo/provision/restore/replay/validate/cutover. Tạo dữ liệu kiểm thử có timestamp/ID để xác định giao dịch cuối cùng được phục hồi, so với giao dịch cuối trước sự cố để tính actual RPO. Lưu lỗi, thao tác thủ công, tốc độ restore, thời gian replay và kết quả ứng dụng; lặp lại sau thay đổi.

</details>

## 13. Tổng kết

- RPO xác định mức mất dữ liệu tối đa chấp nhận được; RTO xác định thời gian tối đa để khôi phục dịch vụ theo tiêu chí nghiệp vụ.
- RPO thực tế phụ thuộc điểm phục hồi nhất quán gần nhất, tính đầy đủ của base backup/WAL và replication lag; không chỉ phụ thuộc lịch full backup.
- RTO thực tế gồm phát hiện, quyết định, chuẩn bị hạ tầng, restore/promote, replay, xác minh và chuyển traffic.
- Base backup kết hợp WAL archive cho phép PostgreSQL PITR tới thời điểm cụ thể nếu WAL chain và timeline đầy đủ.
- Async replication có thể mất các commit chưa tới standby; synchronous replication giảm rủi ro đó nhưng tăng độ trễ và không thay thế backup.
- Failover cần fencing để tránh split-brain; restore/PITR cần kiểm tra dữ liệu và các phụ thuộc ứng dụng.
- Giám sát pg_stat_replication, pg_stat_archiver, backup catalog và restore test để phát hiện sớm nguy cơ vượt RPO/RTO.
- Restore drill là bằng chứng quan trọng nhất cho khả năng phục hồi; backup chưa từng được restore chưa thể coi là phương án đã được xác minh.

Khi chọn kiến trúc vận hành, hãy hỏi hai câu song song: **“Nếu dừng ngay lúc này, dữ liệu mới nhất có thể khôi phục là thời điểm nào?”** và **“Từ lúc sự cố được phát hiện tới khi người dùng làm việc trở lại mất bao lâu?”**. Đo được hai con số đó mới biết hệ thống có thực sự đáp ứng RPO và RTO đã cam kết hay không.
