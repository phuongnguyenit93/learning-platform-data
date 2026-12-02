# Bảo toàn dữ liệu và xử lý migration tương thích khi nâng phiên bản

## 1. Mục tiêu và phạm vi

Nâng phiên bản ứng dụng container thường bao gồm thay image, tạo container mới, cập nhật cấu hình và đôi khi thay đổi cấu trúc dữ liệu. Image và container có thể được thay thế nhanh chóng, nhưng database, file upload, trạng thái nghiệp vụ và dữ liệu người dùng phải tồn tại xuyên suốt nhiều lần triển khai. Nếu dữ liệu chỉ nằm trong writable layer hoặc volume bị tạo lại ngoài ý muốn, một lần nâng cấp có thể biến thành sự cố mất dữ liệu.

Một rủi ro khác xuất hiện khi phiên bản ứng dụng mới yêu cầu schema database khác với phiên bản đang chạy. Trong rolling deployment, phiên bản cũ và mới có thể cùng hoạt động trong một khoảng thời gian. Nếu migration đổi tên hoặc xóa cột ngay khi phiên bản mới bắt đầu chạy, phiên bản cũ vẫn có thể truy cập cột đó và phát sinh lỗi. Ngược lại, nếu triển khai code mới trước khi schema sẵn sàng, code mới có thể truy vấn cột hoặc bảng chưa tồn tại.

Bài học thuộc chương **Vòng đời triển khai và cập nhật ứng dụng an toàn** của module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**. Module giúp người học hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups, đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Bảo toàn dữ liệu và migration tương thích kết nối vòng đời container với vòng đời dữ liệu mà ứng dụng sử dụng.

Sau bài học, người học có thể:

- Phân biệt vòng đời image/container với vòng đời database và volume.
- Giữ dữ liệu qua recreate, rolling update và rollback ứng dụng.
- Thiết kế migration theo mô hình expand-contract để phiên bản cũ và mới cùng tương thích.
- Tách migration khỏi startup của từng replica và điều phối migration một lần có kiểm soát.
- Thực hiện data backfill theo lô, có thể tiếp tục sau gián đoạn.
- Chuẩn bị backup, kiểm tra khả năng restore và xác định RPO/RTO.
- Chọn rollback ứng dụng hoặc roll-forward schema theo trạng thái dữ liệu.
- Kiểm thử nâng cấp, giám sát và dọn schema cũ sau khi hết thời gian tương thích.

## 2. Phân biệt vòng đời container và vòng đời dữ liệu

### 2.1. Container có thể thay thế, dữ liệu cần tồn tại

Container được tạo từ image và có writable layer riêng. Khi container bị xóa, writable layer cũng bị xóa. Vì vậy, dữ liệu nghiệp vụ không nên chỉ được ghi vào filesystem riêng của container.

Các vùng lưu trữ thường gặp:

| Thành phần | Vòng đời | Cách dùng phù hợp |
|---|---|---|
| Image | Theo tag/digest và registry | Mã ứng dụng, runtime, thư viện |
| Writable layer | Gắn với một container | File tạm, cache có thể tạo lại |
| Named volume | Độc lập container, do Docker quản lý | Database hoặc dữ liệu cần giữ |
| Bind mount | Theo đường dẫn trên host | Dữ liệu hoặc cấu hình được quản trị trên host |
| Object storage/database ngoài | Vòng đời độc lập với container host | File lớn, dữ liệu chia sẻ, dịch vụ dữ liệu chuyên dụng |

Khi nâng phiên bản, thông thường thay image và container nhưng giữ nguyên volume hoặc dịch vụ dữ liệu. Việc recreate container không nên kéo theo tạo một volume rỗng mới ngoài ý muốn.

### 2.2. Named volume và Compose project

Ví dụ Compose khai báo volume:

~~~yaml
services:
  db:
    image: postgres:16
    volumes:
      - db-data:/var/lib/postgresql/data

volumes:
  db-data:
~~~

Compose thường tạo tên volume thực tế có project prefix, chẳng hạn **orders_db-data**. Nếu project name thay đổi, một project mới có thể tạo volume khác và database khởi động trên thư mục rỗng. Dữ liệu cũ vẫn có thể nằm trong volume trước đó.

Trước khi nâng cấp, kiểm tra:

~~~bash
docker compose config
docker compose ps
docker volume ls
docker inspect db --format '{{json .Mounts}}'
~~~

Xác nhận volume đang gắn vào đúng thư mục dữ liệu database và project name vẫn ổn định. Với volume quản lý bên ngoài project, có thể khai báo **external: true** và tên cụ thể theo quy trình vận hành. Volume external cần được tạo và quản lý riêng.

### 2.3. Các lệnh dọn dẹp có thể xóa dữ liệu

| Lệnh | Ảnh hưởng thường gặp |
|---|---|
| docker compose stop | Dừng container, giữ volume |
| docker compose down | Xóa container/network của project, giữ named volume |
| docker compose down -v | Xóa named volume do project quản lý và anonymous volume liên quan theo phạm vi lệnh |
| docker rm -v CONTAINER | Xóa anonymous volume gắn với container; named volume được giữ |
| docker volume rm NAME | Xóa volume được chỉ định nếu không còn được sử dụng |
| docker system prune --volumes | Có thể xóa volume không được container sử dụng |

Không chạy lệnh prune hoặc **down -v** trong quy trình nâng cấp production nếu chưa xác định rõ dữ liệu bị tác động và có backup được kiểm chứng. Đặt tên volume rõ ràng và tách thao tác dọn image/container khỏi thao tác quản lý dữ liệu.

### 2.4. Volume không thay thế backup

Volume giúp dữ liệu tồn tại qua việc thay container, nhưng không bảo vệ trước xóa nhầm, lỗi ứng dụng, ransomware, hỏng filesystem hoặc migration sai. Cần backup độc lập, có retention, quyền truy cập và kiểm tra restore.

Đối với database, snapshot hoặc copy file vật lý khi database đang ghi có thể không tạo ra bản backup nhất quán. Dùng công cụ backup native, cơ chế snapshot nhất quán của nền tảng hoặc quy trình dừng/đóng băng ghi phù hợp với database.

## 3. Migration schema và tính tương thích phiên bản

### 3.1. Schema là hợp đồng giữa ứng dụng và dữ liệu

Ứng dụng truy cập database thông qua bảng, cột, index, constraint, kiểu dữ liệu và quan hệ. Một phiên bản code có thể giả định một schema cụ thể. Khi schema thay đổi, mọi phiên bản ứng dụng còn hoạt động phải tiếp tục tương thích trong khoảng thời gian triển khai.

Ví dụ:

- Phiên bản A đọc và ghi cột **full_name**.
- Phiên bản B muốn dùng hai cột **first_name** và **last_name**.
- Nếu xóa full_name ngay khi B được deploy, các replica A còn chạy có thể lỗi.
- Nếu B bắt đầu đọc first_name trước khi migration tạo cột, B cũng có thể lỗi.

Migration an toàn cần tính đến việc nhiều phiên bản có thể cùng tồn tại và dữ liệu có thể được ghi trong suốt quá trình.

### 3.2. Backward compatibility và forward compatibility

Trong ngữ cảnh triển khai ứng dụng và database:

- **Backward-compatible schema change:** schema mới vẫn cho phép phiên bản ứng dụng cũ hoạt động.
- **Forward-compatible application change:** code mới có thể hoạt động với schema cũ hoặc schema mới trong giai đoạn chuyển tiếp, tùy cách thiết kế.
- **Expand:** bổ sung cấu trúc mới mà chưa xóa cấu trúc cũ.
- **Contract:** loại bỏ cấu trúc cũ sau khi không còn phiên bản hoặc tiến trình nào phụ thuộc.

Mục tiêu là tạo một cửa sổ tương thích đủ dài để triển khai code, chuyển dữ liệu và xác nhận hệ thống ổn định.

### 3.3. Vì sao rolling deployment cần tương thích?

Trong rolling deployment, hệ thống thay từng nhóm replica thay vì dừng tất cả cùng lúc. Trong một khoảng thời gian có thể tồn tại:

~~~text
Load balancer
    |
    +-- API v1 (old)
    +-- API v1 (old)
    +-- API v2 (new)
    +-- API v2 (new)
          |
        Database
~~~

Cả v1 và v2 có thể đọc/ghi cùng database. Migration phải bảo đảm schema và dữ liệu đáp ứng cả hai phiên bản trong giai đoạn này. Cần tính thêm worker nền, cron job, consumer queue, tác vụ batch và phiên bản cũ còn chạy ở node khác; chúng cũng có thể phụ thuộc schema cũ.

## 4. Mô hình expand-contract

Expand-contract là cách chia thay đổi schema thành các bước nhỏ, duy trì tương thích trong khi chuyển ứng dụng và dữ liệu.

~~~mermaid
flowchart TD
    A["Schema cũ + App v1"] --> B["Expand: thêm cột/bảng mới, giữ cấu trúc cũ"]
    B --> C["Deploy App tương thích v1/v2"]
    C --> D["Backfill dữ liệu sang cấu trúc mới"]
    D --> E["Chuyển đọc/ghi sang cấu trúc mới"]
    E --> F["Xác nhận không còn client dùng cấu trúc cũ"]
    F --> G["Contract: xóa cấu trúc cũ trong lần phát hành sau"]
~~~

### 4.1. Giai đoạn 1: Expand

Thêm cấu trúc mới theo cách không phá vỡ code cũ:

- Thêm cột nullable hoặc có default an toàn.
- Thêm bảng mới.
- Thêm index theo cách phù hợp với database.
- Thêm constraint ở chế độ có thể triển khai dần nếu engine hỗ trợ.
- Giữ nguyên cột, bảng và hành vi cũ.

Ví dụ thêm hai cột mới:

~~~sql
ALTER TABLE customers
  ADD COLUMN first_name TEXT,
  ADD COLUMN last_name TEXT;
~~~

Phiên bản cũ vẫn đọc/ghi full_name. Các cột mới chưa bắt buộc phải được dùng ngay. Cần kiểm tra hành vi DDL và khóa bảng của database cụ thể trước khi chạy production.

### 4.2. Giai đoạn 2: Deploy code tương thích

Triển khai phiên bản ứng dụng hiểu cả cấu trúc cũ và mới. Có thể thực hiện:

- Đọc cột mới nếu đã có dữ liệu, nếu chưa thì fallback sang cột cũ.
- Ghi đồng thời hai dạng trong thời gian chuyển tiếp.
- Hoặc tiếp tục ghi cấu trúc cũ và chạy backfill trước khi đổi luồng ghi.
- Đảm bảo code có thể chạy khi một replica cũ vẫn còn hoạt động.

Ví dụ logic chuyển tiếp:

~~~text
read customer name:
  if first_name/last_name đã có dữ liệu:
      dùng first_name + last_name
  else:
      fallback sang full_name
~~~

Đây là logic minh họa. Cần xác định quy tắc xử lý dữ liệu rỗng, null, Unicode, dấu cách và tên không có cấu trúc rõ ràng. Không nên tách tên bằng một quy tắc đơn giản nếu dữ liệu thực tế không bảo đảm định dạng.

### 4.3. Giai đoạn 3: Backfill dữ liệu

Chuyển dữ liệu hiện có sang cấu trúc mới theo lô. Backfill cần:

- Có điều kiện chọn bản ghi chưa xử lý.
- Có thể chạy lại mà không tạo dữ liệu sai.
- Ghi nhận checkpoint hoặc cursor.
- Giới hạn kích thước batch và tốc độ.
- Xử lý bản ghi cập nhật đồng thời.
- Có metric về số bản ghi thành công, lỗi và còn lại.

Không nên chạy một câu UPDATE khổng lồ trên bảng lớn nếu nó gây khóa lâu, transaction log tăng mạnh hoặc ảnh hưởng traffic. Có thể dùng batch theo khóa chính, khoảng thời gian hoặc phân vùng.

### 4.4. Giai đoạn 4: Chuyển luồng đọc/ghi

Sau khi backfill đủ và dữ liệu đã được đối soát:

1. Chuyển code đọc sang cột/bảng mới.
2. Theo dõi lỗi và so sánh kết quả.
3. Duy trì ghi tương thích trong khoảng rollback cần thiết nếu thiết kế yêu cầu.
4. Xác nhận mọi replica và worker đã dùng phiên bản mới.
5. Dừng ghi cấu trúc cũ khi không còn consumer nào cần nó.

Dual-write có thể giúp duy trì tương thích, nhưng tạo nguy cơ hai bản dữ liệu lệch nhau nếu một thao tác ghi thành công ở một nơi và thất bại ở nơi khác. Cần transaction chung nếu cùng database hỗ trợ, hoặc cơ chế retry/reconciliation có kiểm soát. Không bật dual-write mà thiếu cách phát hiện và sửa sai lệch.

### 4.5. Giai đoạn 5: Contract

Chỉ xóa cột hoặc bảng cũ sau khi:

- Không còn replica ứng dụng cũ.
- Worker, scheduler, consumer và batch job cũ đã được nâng cấp.
- Không còn báo cáo hoặc tích hợp bên ngoài đọc cấu trúc cũ.
- Backfill đã hoàn tất và được đối soát.
- Hết thời gian rollback yêu cầu.
- Backup/restore và phương án roll-forward đã được chuẩn bị.

Contract thường được thực hiện trong một release riêng sau giai đoạn expand. Không gộp xóa cột cũ vào cùng lần deploy đầu tiên sử dụng schema mới.

## 5. Ví dụ migration đổi full_name thành first_name/last_name

Giả sử bảng customers đang có cột full_name. Ứng dụng mới muốn lưu tên thành hai trường.

### 5.1. Migration expand

~~~sql
ALTER TABLE customers
  ADD COLUMN first_name TEXT,
  ADD COLUMN last_name TEXT;
~~~

Cột cũ vẫn được giữ. Phiên bản ứng dụng cũ tiếp tục hoạt động. Cần xác nhận câu lệnh DDL có gây lock đáng kể hay không trên engine và phiên bản đang dùng.

### 5.2. Backfill theo batch

Một ví dụ minh họa cho dữ liệu có quy tắc tách tên đã được xác định trước:

~~~sql
UPDATE customers
SET first_name = split_part(full_name, ' ', 1),
    last_name = substring(full_name from position(' ' in full_name) + 1)
WHERE id > :lower_id
  AND id <= :upper_id
  AND first_name IS NULL
  AND full_name IS NOT NULL;
~~~

Câu lệnh trên chỉ minh họa cách xử lý một quy tắc dữ liệu đơn giản. Không dùng trực tiếp cho dữ liệu tên người nếu chưa phân tích quy tắc nghiệp vụ. Nên kiểm tra trường hợp một từ, nhiều khoảng trắng, tên có nhiều thành phần, null và dữ liệu đã được sửa trong lúc backfill.

Chia phạm vi id thành từng batch nhỏ, ghi lại batch hoàn tất và cho phép tiếp tục từ checkpoint. Điều kiện first_name IS NULL giúp tránh ghi đè những bản ghi đã được chuyển hoặc chỉnh sửa, nhưng cần thêm quy tắc bảo đảm last_name và hai trường không bị lệch.

### 5.3. Deploy code tương thích

Code mới có thể:

- Đọc first_name và last_name khi hai trường đã được điền.
- Fallback sang full_name cho bản ghi chưa backfill.
- Ghi cả trường cũ và mới trong giai đoạn chuyển tiếp theo một transaction.
- Ghi metric cho số lần phải fallback để biết còn bao nhiêu dữ liệu cũ.

Khi số lần fallback giảm về 0 và dữ liệu được đối soát, có thể lên kế hoạch bỏ phụ thuộc vào full_name.

### 5.4. Contract trong release sau

Sau khi không còn code nào dùng full_name và thời gian rollback đã kết thúc:

~~~sql
ALTER TABLE customers
  DROP COLUMN full_name;
~~~

Đây là thao tác phá hủy dữ liệu cột cũ. Trước khi chạy, cần backup, kiểm tra dependency như view, index, trigger, báo cáo và tích hợp. Sau khi drop, rollback binary về phiên bản cũ có thể không còn tương thích; thường phải roll-forward hoặc phục hồi dữ liệu theo kế hoạch riêng.

## 6. Thiết kế migration có thể chạy an toàn

### 6.1. Migration có version và lịch sử

Dùng công cụ migration quản lý phiên bản schema thay vì chạy các lệnh SQL rời rạc không có dấu vết. Công cụ thường duy trì bảng lịch sử với version, checksum, thời điểm áp dụng và trạng thái.

Ví dụ khái niệm:

~~~sql
CREATE TABLE schema_migrations (
  version VARCHAR(100) PRIMARY KEY,
  checksum VARCHAR(128) NOT NULL,
  applied_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);
~~~

Đây là cấu trúc minh họa; nhiều migration framework tạo bảng riêng với schema và metadata khác. Không tự tạo bảng trùng tên với framework đang dùng.

Bảng lịch sử giúp xác định migration nào đã chạy và phát hiện checksum thay đổi. Không sửa migration đã áp dụng trong môi trường dùng chung; tạo migration mới để sửa tiếp.

### 6.2. Chỉ chạy migration một lần có kiểm soát

Không nên để mỗi replica API tự chạy toàn bộ migration trong entrypoint khi khởi động. Trong rolling deployment, nhiều replica có thể cùng khởi động và chạy cùng migration, dẫn đến:

- Hai tiến trình cùng thêm cột hoặc index.
- Lock cạnh tranh.
- Migration chạy lặp hoặc trạng thái lịch sử không nhất quán.
- Replica khởi động chậm hoặc thất bại do DDL.
- Không rõ migration nào chịu trách nhiệm khi deploy lỗi.

Thay vào đó, chạy migration như một bước/job riêng, có khóa điều phối hoặc cơ chế lock của migration framework. Sau khi job thành công, mới cho code cần schema mới bắt đầu phục vụ.

### 6.3. Migration phải idempotent hoặc có trạng thái rõ ràng

Idempotent nghĩa là chạy lại không gây tác dụng phụ không mong muốn. Không phải mọi DDL đều có thể viết idempotent đơn giản, nhưng quy trình cần biết migration đã áp dụng đến đâu và cách xử lý khi tiến trình bị dừng giữa chừng.

Thiết kế:

- Dùng migration version duy nhất.
- Ghi nhận trạng thái sau khi transaction thành công.
- Dùng transaction nếu database và DDL hỗ trợ.
- Nếu migration không transactional, chia thành bước có thể tiếp tục.
- Dùng lock để tránh hai migration runner đồng thời.
- Kiểm tra checksum và trạng thái trước khi chạy lại.
- Không đánh dấu migration thành công nếu chỉ một phần công việc đã hoàn tất.

Một lệnh IF NOT EXISTS có thể tránh lỗi khi object đã tồn tại, nhưng không chứng minh object có đúng định nghĩa. Cần xác minh kiểu dữ liệu, constraint và index thực tế.

### 6.4. Tách schema migration khỏi data backfill dài

Schema migration thường tạo bảng/cột/index/constraint. Data backfill có thể mất nhiều phút hoặc nhiều giờ và cần throttle. Tách hai phần giúp:

- Giới hạn thời gian lock DDL.
- Theo dõi tiến độ dữ liệu độc lập.
- Tiếp tục backfill sau khi job bị gián đoạn.
- Kiểm soát tải database.
- Giữ ứng dụng phục vụ trong quá trình chuyển đổi.

Không nên giữ một transaction khổng lồ cho toàn bộ backfill nếu nó làm tăng bloat, giữ lock lâu hoặc gây áp lực replication.

## 7. Xử lý thay đổi phá vỡ tương thích

Một số thay đổi có thể phá vỡ ứng dụng cũ:

- Xóa hoặc đổi tên cột.
- Đổi kiểu dữ liệu làm code cũ không đọc được.
- Thêm NOT NULL không có giá trị mặc định phù hợp.
- Thay đổi ý nghĩa dữ liệu mà code cũ vẫn giả định.
- Đổi định dạng serialization hoặc message schema.
- Xóa enum value đang được phiên bản cũ ghi.
- Thay đổi khóa hoặc quan hệ được nhiều service sử dụng.

### 7.1. Đổi tên cột

Thay vì rename ngay:

1. Thêm cột mới.
2. Deploy code ghi tương thích cả hai cột.
3. Backfill dữ liệu cũ.
4. Chuyển code đọc sang cột mới.
5. Theo dõi fallback và xác nhận không còn truy cập cột cũ.
6. Xóa cột cũ ở release sau.

### 7.2. Thêm constraint NOT NULL

Thêm cột mới với NOT NULL ngay có thể thất bại nếu bảng đã có dữ liệu và không có default phù hợp, hoặc làm phát sinh thao tác ghi lớn. Một cách triển khai theo giai đoạn:

1. Thêm cột nullable.
2. Deploy code luôn ghi giá trị hợp lệ.
3. Backfill bản ghi cũ theo batch.
4. Kiểm tra không còn null.
5. Thêm constraint bằng cách phù hợp với database engine.
6. Cập nhật model và validation sau khi constraint có hiệu lực.

### 7.3. Đổi kiểu dữ liệu

Nếu đổi kiểu có thể làm mất độ chính xác hoặc không tương thích với code cũ, tạo cột mới với kiểu đích, chuyển dữ liệu, kiểm tra kết quả rồi chuyển ứng dụng. Giữ cột cũ cho đến khi mọi consumer đã chuyển.

Đối với kiểu tiền tệ, timestamp, timezone, JSON hoặc encoding, phải xác định rõ quy tắc chuyển đổi và kiểm tra dữ liệu biên. Không coi việc câu lệnh ALTER thành công là bằng chứng dữ liệu đã được chuyển đúng về mặt nghiệp vụ.

## 8. Data backfill an toàn

### 8.1. Chia batch và giới hạn tải

Backfill bảng lớn nên được chia thành các batch theo khóa ổn định:

~~~text
checkpoint = last_processed_id

while còn bản ghi:
    lấy một batch sau checkpoint
    chuyển đổi dữ liệu
    commit
    lưu checkpoint
    nghỉ theo throttle policy
~~~

Mỗi batch cần có giới hạn số bản ghi hoặc thời gian. Điều chỉnh tốc độ theo latency truy vấn, CPU, I/O, replication lag và tải ứng dụng.

### 8.2. Có thể tiếp tục sau gián đoạn

Lưu checkpoint bền vững, chẳng hạn khóa cuối cùng đã xử lý hoặc vùng ID đã hoàn tất. Nếu job bị dừng, lần chạy tiếp theo tiếp tục từ checkpoint và vẫn có thể kiểm tra lại batch gần nhất.

Checkpoint cần được cập nhật sau khi dữ liệu batch đã commit. Nếu ghi checkpoint trước commit dữ liệu, job có thể bỏ sót bản ghi khi crash. Nếu commit dữ liệu trước rồi crash trước khi ghi checkpoint, job có thể chạy lại batch; vì vậy thao tác chuyển đổi cần idempotent.

### 8.3. Xử lý dữ liệu thay đổi đồng thời

Trong khi backfill chạy, ứng dụng vẫn có thể cập nhật bản ghi. Cần chọn một chiến lược:

- Dual-write có transaction để cập nhật cả cấu trúc cũ và mới.
- Ghi nhận change log hoặc CDC để áp dụng các thay đổi phát sinh sau snapshot.
- Backfill theo batch rồi chạy một lượt reconciliation cuối.
- Tạm khóa một luồng ghi rất ngắn nếu nghiệp vụ cho phép và đã lập kế hoạch.

Nếu không xử lý concurrent write, backfill có thể ghi đè dữ liệu mới bằng giá trị cũ hoặc bỏ sót cập nhật. Chiến lược phải được xác định trước khi bắt đầu job.

### 8.4. Đối soát sau backfill

Đừng chỉ dựa vào số batch hoàn tất. Hãy kiểm tra:

- Tổng số bản ghi nguồn và đích.
- Số bản ghi null hoặc không chuyển đổi được.
- Số bản ghi có checksum hoặc giá trị đối chiếu khác nhau.
- Phân bố dữ liệu theo nhóm nghiệp vụ.
- Các bản ghi được cập nhật trong lúc backfill.
- Tỷ lệ fallback của code mới.
- Replication lag và lỗi truy vấn.

Giữ lại danh sách lỗi có định danh bản ghi và nguyên nhân, nhưng không ghi dữ liệu nhạy cảm vào log. Xử lý ngoại lệ theo quy trình nghiệp vụ trước khi contract schema cũ.

## 9. Backup, restore và kế hoạch phục hồi

### 9.1. Xác định mục tiêu phục hồi

Trước migration, xác định:

- **RPO (Recovery Point Objective):** mức mất dữ liệu tối đa có thể chấp nhận, tính theo thời gian.
- **RTO (Recovery Time Objective):** thời gian mục tiêu để khôi phục dịch vụ.
- Phạm vi dữ liệu cần backup: database, volume, object storage, file upload và cấu hình.
- Ai được quyền thực hiện restore và ai phê duyệt chuyển traffic.
- Nơi lưu backup, retention, encryption và quyền truy cập.

Backup phải độc lập với volume production. Nếu backup nằm cùng host hoặc cùng storage failure domain, một sự cố có thể làm mất cả dữ liệu gốc lẫn bản sao.

### 9.2. Kiểm tra backup trước migration

Quy trình tối thiểu:

1. Xác nhận backup gần nhất thành công.
2. Kiểm tra thời điểm, dung lượng và checksum nếu có.
3. Kiểm tra log của công cụ backup.
4. Xác nhận có đủ WAL/binlog hoặc log giao dịch nếu cần point-in-time recovery.
5. Thử restore vào môi trường cô lập.
6. Chạy kiểm tra integrity và truy vấn nghiệp vụ.
7. Ghi nhận thời gian restore để so sánh với RTO.

Một file backup tồn tại không chứng minh nó có thể restore. Diễn tập restore là bằng chứng quan trọng trước khi thực hiện migration phá hủy dữ liệu.

### 9.3. Snapshot và consistency

Snapshot volume có thể hữu ích, nhưng database đang ghi cần cơ chế đảm bảo tính nhất quán. Tùy database và storage, cần checkpoint, flush, freeze hoặc snapshot tích hợp. Dùng công cụ backup native hoặc dịch vụ backup hỗ trợ database để tránh bản sao chỉ chứa một phần transaction.

Với PostgreSQL, có thể dùng logical dump hoặc physical backup cùng WAL tùy yêu cầu. Với MySQL, dùng công cụ và cơ chế nhất quán phù hợp như mysqldump với tùy chọn đúng hoặc physical backup chuyên dụng. Chọn theo kích thước dữ liệu, thời gian restore và mục tiêu point-in-time recovery.

### 9.4. Không dùng rollback binary để thay thế restore

Rollback ứng dụng có thể đưa code về phiên bản cũ, nhưng không tự hoàn nguyên dữ liệu đã bị migration chuyển đổi hoặc xóa. Trước khi chạy migration phá hủy, cần xác định liệu rollback schema có an toàn hay phải phục hồi database từ backup.

Nếu migration đã ghi dữ liệu mới hoặc xóa cột cũ, khôi phục backup có thể làm mất các giao dịch phát sinh sau thời điểm backup. Cần kế hoạch replay transaction log hoặc reconciliation nếu nghiệp vụ yêu cầu giữ các ghi nhận mới hơn.

## 10. Triển khai migration trong Docker Compose

### 10.1. Tách migration thành service/job riêng

Ví dụ Compose:

~~~yaml
services:
  db:
    image: postgres:16
    environment:
      POSTGRES_DB: orders
      POSTGRES_USER: orders
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - db-data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U orders -d orders"]
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 15s

  migrate:
    image: registry.example.com/team/orders-api:2.0
    command: ["./orders-api", "migrate", "up"]
    depends_on:
      db:
        condition: service_healthy
    restart: "no"
    secrets:
      - db_password

  api:
    image: registry.example.com/team/orders-api:2.0
    depends_on:
      db:
        condition: service_healthy
      migrate:
        condition: service_completed_successfully
    secrets:
      - db_password

volumes:
  db-data:

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

Đây là cấu hình minh họa. Cần bảo đảm image và ứng dụng thực sự hỗ trợ lệnh migration, đọc secret tại đường dẫn đã cấu hình và dùng cùng database. Không commit file secret vào repository. Với Compose triển khai thực tế, cách quản lý secret phụ thuộc môi trường và phiên bản.

### 10.2. Chạy migration có chủ đích

Có thể chạy migration trước:

~~~bash
docker compose run --rm migrate
~~~

Sau khi lệnh thành công, triển khai API:

~~~bash
docker compose up -d api
~~~

Trong ví dụ, **service_completed_successfully** cho phép service API phụ thuộc vào kết quả hoàn tất thành công của service migrate khi Compose khởi tạo. Nếu migration thất bại, không nên tiếp tục deploy code yêu cầu schema mới.

Cần tránh để nhiều người hoặc pipeline cùng chạy migration một lúc. Dùng lock trong migration framework hoặc cơ chế điều phối CI/CD để chỉ có một migration runner thực hiện thay đổi schema tại một thời điểm.

### 10.3. Giữ volume qua lần cập nhật

Không đổi volume name giữa các release nếu không có kế hoạch chuyển dữ liệu. Image API có thể thay tag hoặc digest, nhưng database volume cần được tham chiếu ổn định.

Trước khi chạy docker compose down, up --force-recreate hoặc đổi project name, kiểm tra docker compose config và docker inspect để xác nhận volume. Không dùng down -v như một bước dọn dẹp mặc định của pipeline.

## 11. Triển khai trên nền tảng điều phối

### 11.1. Kubernetes Job cho migration

Trong Kubernetes, migration thường được triển khai bằng Job hoặc một bước pipeline riêng. Job dùng image của phiên bản cần phát hành, kết nối database qua Secret/ConfigMap phù hợp và kết thúc với exit code thể hiện thành công hay thất bại.

Luồng tổng quát:

1. Chuẩn bị backup và xác nhận database sẵn sàng.
2. Tạo migration Job với image digest đã chọn.
3. Chờ Job hoàn tất và đọc log/exit status.
4. Nếu thành công, cập nhật Deployment ứng dụng.
5. Theo dõi rollout và health/readiness.
6. Nếu thất bại, dừng bước triển khai ứng dụng mới và xử lý migration theo trạng thái thực tế.

Không để mọi replica tự chạy migration trong container entrypoint nếu không có cơ chế khóa và điều phối rõ ràng.

### 11.2. PersistentVolumeClaim và vòng đời Pod

Pod có thể được tạo lại hoặc chuyển node. Dữ liệu cần giữ phải nằm trên PersistentVolumeClaim hoặc dịch vụ lưu trữ ngoài có semantics phù hợp, thay vì filesystem tạm của container.

Kiểm tra storage class, access mode, reclaim policy, snapshot/backup và khả năng attach vào node mới. Một PVC tồn tại không đồng nghĩa dữ liệu đã được backup hoặc có thể khôi phục sau lỗi storage.

### 11.3. StatefulSet không thay thế migration

StatefulSet giúp quản lý danh tính và storage ổn định cho các Pod stateful theo đặc tính của workload. Nó không tự làm cho schema database tương thích với phiên bản ứng dụng mới. Migration vẫn cần kế hoạch, thứ tự, kiểm soát concurrency và phương án phục hồi riêng.

## 12. Rollback ứng dụng, rollback schema và roll-forward

### 12.1. Rollback ứng dụng

Nếu code mới có lỗi nhưng schema vẫn tương thích với code cũ, có thể rollback image về digest phiên bản trước. Điều này thường nhanh hơn phục hồi database.

Giữ cấu trúc cũ trong giai đoạn tương thích giúp rollback ứng dụng không bị chặn bởi schema mới. Cần kiểm tra cả worker, scheduled job và message consumer vì chúng có thể đã ghi dữ liệu theo format mới.

### 12.2. Rollback schema

Rollback schema có thể nguy hiểm nếu dữ liệu mới đã được ghi vào cột mới hoặc định dạng mới. Ví dụ, sau khi chỉ lưu first_name và last_name, xóa hai cột rồi quay lại code chỉ đọc full_name có thể làm mất thông tin.

Chỉ rollback schema khi:

- Migration có thao tác down được thiết kế và kiểm thử.
- Dữ liệu mới có thể chuyển ngược mà không mất thông tin.
- Không có phiên bản mới đang ghi vào schema.
- Có backup và quy trình phục hồi được xác nhận.

Không phải migration nào cũng có thể đảo ngược hoàn toàn.

### 12.3. Roll-forward

Khi schema đã thay đổi và dữ liệu mới đã phát sinh, roll-forward thường an toàn hơn: giữ schema hiện tại, sửa code hoặc thêm migration tiếp theo để khôi phục dịch vụ.

Ví dụ, nếu code mới đọc sai cột nhưng dữ liệu mới vẫn hợp lệ, phát hành bản sửa đọc đúng cấu trúc hiện tại thay vì cố đưa database về trạng thái cũ.

### 12.4. Ma trận quyết định

| Tình huống | Hướng xử lý thường phù hợp |
|---|---|
| Code lỗi, schema vẫn tương thích với phiên bản cũ | Rollback image ứng dụng |
| Migration additive thành công, code mới lỗi | Rollback code nếu code cũ chạy với schema mở rộng |
| Backfill dở dang nhưng có checkpoint | Dừng/tiếp tục job theo trạng thái, không xóa cấu trúc mới |
| Dữ liệu đã chuyển sang định dạng mới, code cũ không đọc được | Roll-forward hoặc chuyển đổi dữ liệu ngược có kiểm chứng |
| Migration xóa dữ liệu và không có cách đảo ngược | Restore backup/PITR theo kế hoạch hoặc roll-forward |
| Volume bị gắn nhầm | Dừng ghi, xác định volume/source đúng, backup rồi gắn lại |

## 13. Các rủi ro trong migration production

### 13.1. Lock kéo dài và downtime

Một câu lệnh DDL có thể khóa bảng hoặc chặn truy vấn tùy database engine, phiên bản và loại thao tác. Trước khi chạy, cần biết lock mode, thời gian dự kiến, khả năng chạy online và ảnh hưởng đến transaction đang mở.

Với PostgreSQL, một số thao tác tạo index có thể dùng CREATE INDEX CONCURRENTLY để giảm chặn ghi, nhưng có ràng buộc riêng và không chạy được trong transaction block thông thường. Với MySQL, thuật toán online DDL phụ thuộc engine, kiểu thay đổi và phiên bản. Luôn kiểm tra tài liệu và thử trên dữ liệu có kích thước gần production.

### 13.2. Migration cạnh tranh

Nhiều replica hoặc nhiều pipeline chạy cùng migration có thể tạo lock contention hoặc trạng thái không nhất quán. Cần một migration runner được điều phối, lock phân tán hoặc advisory lock phù hợp. Lock phải có timeout và cách xử lý khi runner chết bất thường.

### 13.3. Message queue và event schema

Thay đổi schema database có thể đi kèm thay đổi message được gửi qua queue. Trong rolling deploy, producer cũ và consumer mới hoặc ngược lại có thể cùng hoạt động. Dùng schema version, field mới optional, default hợp lý và consumer bỏ qua field không biết nếu giao thức hỗ trợ.

Không đổi tên hoặc xóa field message ngay khi producer mới bắt đầu phát. Chuyển đổi theo giai đoạn: consumer đọc cả hai, producer chuyển sang format mới, theo dõi queue cũ hết, rồi mới contract.

### 13.4. Cache và session

Cache có thể chứa object serialization của phiên bản cũ. Khi code mới đổi format, cần version key hoặc cơ chế fallback/eviction có kiểm soát. Session lưu trong Redis hoặc database có thể được dùng bởi nhiều replica khác phiên bản; schema session phải tương thích trong rolling window.

### 13.5. Cron, worker và tác vụ nền

API không phải thành phần duy nhất truy cập schema. Worker, cron, scheduler, consumer và tác vụ quản trị cũng cần được nâng cấp hoặc xác nhận tương thích. Một worker cũ chạy nhiều ngày có thể tiếp tục truy cập cột đã bị xóa sau khi API đã chuyển xong.

Trước contract, kiểm tra toàn bộ process, job đang chạy, deployment cũ và lịch chạy định kỳ.

## 14. Quy trình nâng phiên bản có bảo toàn dữ liệu

Một quy trình thực tế có thể chia thành các checkpoint:

### Trước triển khai

1. Ghi nhận image digest, schema version và cấu hình volume hiện tại.
2. Xác nhận database volume hoặc dịch vụ dữ liệu đúng môi trường.
3. Kiểm tra backup, WAL/binlog và kết quả restore rehearsal.
4. Đọc release notes và liệt kê thay đổi schema/data.
5. Phân loại migration additive, destructive và data backfill.
6. Xác nhận code cũ có tương thích với schema sau expand.
7. Xác định RPO, RTO, thời gian rollback và người chịu trách nhiệm.

### Trong triển khai

1. Chạy migration expand bằng một runner được điều phối.
2. Kiểm tra migration history và log.
3. Chạy data backfill theo batch, có checkpoint và throttle.
4. Đối soát dữ liệu và lỗi chuyển đổi.
5. Deploy phiên bản ứng dụng tương thích qua rolling update.
6. Theo dõi healthcheck, readiness, error rate, latency và database load.
7. Chuyển luồng đọc/ghi sang cấu trúc mới khi dữ liệu đã sẵn sàng.

### Sau triển khai

1. Xác nhận tất cả replica và worker đã ở phiên bản mới.
2. Theo dõi fallback, dual-write mismatch và truy vấn schema cũ.
3. Giữ cấu trúc cũ qua thời gian rollback đã định.
4. Xác nhận backup mới và khả năng restore.
5. Lên release riêng để contract schema cũ.
6. Xóa cấu trúc cũ sau khi mọi consumer đã chuyển.
7. Cập nhật tài liệu vận hành, migration history và kế hoạch phục hồi.

~~~mermaid
flowchart TD
    A["Preflight: backup + schema review"] --> B["Migration expand"]
    B --> C["Backfill theo batch"]
    C --> D["Đối soát dữ liệu"]
    D --> E["Rolling deploy code tương thích"]
    E --> F["Chuyển đọc/ghi"]
    F --> G["Theo dõi và giữ rollback window"]
    G --> H["Contract trong release riêng"]
~~~

## 15. Bài thực hành: nâng schema mà vẫn chạy phiên bản cũ

Bài thực hành dùng database thử nghiệm và dữ liệu giả. Không chạy migration phá hủy trên production.

### Bước 1: tạo schema ban đầu

~~~sql
CREATE TABLE customers (
  id BIGINT PRIMARY KEY,
  full_name TEXT NOT NULL
);

INSERT INTO customers (id, full_name)
VALUES
  (1, 'An Nguyen'),
  (2, 'Binh Tran'),
  (3, 'Chi Le');
~~~

Giả sử API v1 chỉ đọc và ghi full_name.

### Bước 2: expand schema

~~~sql
ALTER TABLE customers
  ADD COLUMN first_name TEXT,
  ADD COLUMN last_name TEXT;
~~~

Kiểm tra API v1 vẫn truy cập được full_name. Chưa xóa cột cũ.

### Bước 3: chạy backfill có giới hạn

Với dữ liệu lab đơn giản, chuyển một số bản ghi theo quy tắc đã biết. Ghi lại số bản ghi đã xử lý và kiểm tra giá trị đích. Trong môi trường thực, chia batch, lưu checkpoint và xử lý concurrent update.

### Bước 4: triển khai code tương thích

Chạy phiên bản ứng dụng có thể đọc cấu trúc mới và fallback sang cấu trúc cũ. Kiểm tra cả phiên bản cũ và mới cùng đọc/ghi trong giai đoạn chuyển tiếp.

### Bước 5: đối soát

So sánh số bản ghi, giá trị chuyển đổi, null và các trường hợp ngoại lệ. Chỉ chuyển code đọc hoàn toàn sang cột mới sau khi dữ liệu đạt tiêu chí.

### Bước 6: contract sau thời gian tương thích

Trong một lần phát hành riêng, sau khi không còn code dùng full_name và rollback window đã kết thúc, mới cân nhắc xóa cột cũ. Thử phục hồi backup và kiểm tra kế hoạch roll-forward trước khi thực hiện trên môi trường thật.

## 16. Checklist bảo toàn dữ liệu và migration

Trước mỗi lần nâng phiên bản, hãy xác nhận:

- Dữ liệu nghiệp vụ nằm trên named volume, bind mount đã xác minh hoặc dịch vụ dữ liệu độc lập.
- Không phụ thuộc writable layer của container cho dữ liệu cần giữ.
- Volume name, Compose project name và mount target ổn định.
- Pipeline không chạy down -v hoặc prune volume ngoài kế hoạch.
- Backup được kiểm tra và đã diễn tập restore.
- RPO/RTO và người chịu trách nhiệm phục hồi được xác định.
- Migration có version, checksum, lịch sử và cơ chế lock.
- Chỉ một migration runner thực hiện thay đổi schema tại một thời điểm.
- Schema expand tương thích với phiên bản cũ còn chạy.
- Code mới tương thích trong giai đoạn schema chuyển tiếp.
- Data backfill có batch, checkpoint, throttle và khả năng chạy lại.
- Concurrent writes được xử lý bằng chiến lược rõ ràng.
- Dữ liệu sau backfill được đối soát.
- Worker, cron, consumer và tích hợp ngoài đã được tính vào compatibility window.
- Rollback binary không bị nhầm với rollback dữ liệu.
- Contract chỉ diễn ra sau khi mọi consumer cũ đã ngừng sử dụng schema.
- Có phương án roll-forward hoặc restore cho migration phá hủy.
- Sau deploy đã theo dõi health, error rate, latency, database load và migration status.

## 17. Kết luận

Bảo toàn dữ liệu khi nâng phiên bản bắt đầu từ việc tách vòng đời dữ liệu khỏi vòng đời container. Image và container có thể được thay thế, nhưng database, upload và dữ liệu nghiệp vụ phải nằm trong volume hoặc dịch vụ lưu trữ có vòng đời độc lập, đi kèm backup và quy trình restore đã được kiểm chứng.

Migration cần duy trì tương thích khi phiên bản cũ và mới cùng hoạt động. Mô hình expand-contract giúp thêm cấu trúc mới, triển khai code tương thích, backfill dữ liệu, chuyển luồng đọc/ghi rồi mới xóa cấu trúc cũ trong một release sau. Migration nên được chạy bởi một job có điều phối, có lịch sử, lock và khả năng tiếp tục; không để mọi replica tự chạy DDL khi khởi động.

Rollback ứng dụng không tự hoàn nguyên schema hoặc dữ liệu. Giữ schema cũ trong rollback window, kiểm tra backup, xác định RPO/RTO và chuẩn bị roll-forward hoặc restore trước thao tác phá hủy. Kết hợp volume ổn định, migration theo giai đoạn, backfill có kiểm soát, đối soát và quan sát sau triển khai sẽ giúp cập nhật container mà không làm mất dữ liệu hoặc gián đoạn dịch vụ ngoài dự kiến.
