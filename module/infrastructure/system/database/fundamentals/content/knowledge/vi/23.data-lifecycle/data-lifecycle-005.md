# Chính sách lưu giữ, lưu trữ dài hạn và dọn dữ liệu

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vòng đời dữ liệu từ lúc tạo, sử dụng, lưu giữ, lưu trữ dài hạn đến khi xóa hoặc hủy an toàn.
2. Phân biệt thời hạn lưu giữ (retention), lưu trữ dài hạn (archiving), sao lưu (backup) và xóa dữ liệu (purge).
3. Xác định mốc bắt đầu tính thời hạn, chủ sở hữu, mục đích sử dụng và quy tắc xử lý cho từng nhóm dữ liệu.
4. Thiết kế quy trình chuyển dữ liệu cũ sang archive, kiểm tra khả năng đọc lại và kiểm soát quyền truy cập.
5. Thực hiện dọn dữ liệu có kiểm soát bằng partition, xóa theo lô hoặc cơ chế phù hợp với hệ quản trị.
6. Nhận diện ảnh hưởng của khóa ngoại, bản sao, replica, WAL, CDC, backup và yêu cầu legal hold đối với việc xóa.
7. Xác minh dữ liệu đã được lưu trữ hoặc loại bỏ đúng chính sách và có bằng chứng vận hành.

Bài thuộc chương **Vòng đời dữ liệu** của module DATABASE_FUNDAMENTALS. Cơ sở dữ liệu không nên giữ mọi dữ liệu mãi mãi theo mặc định. Dữ liệu cần được lưu đủ lâu để phục vụ mục đích nghiệp vụ, vận hành, kiểm toán và nghĩa vụ áp dụng; sau đó cần được chuyển sang tầng lưu trữ phù hợp hoặc loại bỏ có kiểm soát.

Các ví dụ SQL tập trung vào PostgreSQL. Thời hạn trong bảng minh họa chỉ nhằm giải thích cách thiết kế chính sách; thời hạn thực tế phải được tổ chức xác định dựa trên mục đích, hợp đồng, yêu cầu pháp lý và đánh giá rủi ro.

## 1. Vòng đời dữ liệu là gì?

Một bản ghi có thể được tạo ra khi người dùng đăng ký, phát sinh giao dịch, gửi yêu cầu hỗ trợ hoặc một thiết bị gửi sự kiện. Trong thời gian đầu, dữ liệu thường được truy cập thường xuyên. Sau đó, tần suất truy cập giảm; dữ liệu có thể vẫn cần được giữ để tra cứu, báo cáo, điều tra hoặc đáp ứng nghĩa vụ lưu giữ. Cuối cùng, khi không còn mục đích hợp lệ, dữ liệu cần được xóa hoặc hủy theo quy trình.

Vòng đời tổng quát:

```mermaid
flowchart TD
    A["Tạo và thu thập"] --> B["Dữ liệu đang hoạt động"]
    B --> C{"Còn cần truy cập thường xuyên?"}
    C -->|"Có"| B
    C -->|"Không, nhưng còn mục đích lưu giữ"| D["Archive / lưu trữ dài hạn"]
    D --> E{"Còn nghĩa vụ hoặc legal hold?"}
    E -->|"Có"| F["Giữ trong phạm vi được phê duyệt"]
    F --> E
    E -->|"Không, hết thời hạn"| G["Purge / hủy an toàn"]
    B --> H{"Hết mục đích lưu giữ?"}
    H -->|"Có"| G
    H -->|"Chưa"| B
```

Vòng đời cần được thiết kế như một quy trình có điều kiện, không chỉ là một câu lệnh DELETE chạy định kỳ.

### 1.1. Bốn khái niệm cần phân biệt

| Khái niệm | Ý nghĩa | Mục tiêu |
| --- | --- | --- |
| **Retention – lưu giữ** | Quy định dữ liệu được giữ trong bao lâu và tính từ mốc nào. | Giữ đủ dữ liệu cần thiết, tránh lưu vô thời hạn. |
| **Archive – lưu trữ dài hạn** | Chuyển dữ liệu ít truy cập sang tầng lưu trữ phù hợp, có thể rẻ hơn hoặc tối ưu cho lưu giữ lâu. | Giữ khả năng tra cứu hoặc phục hồi khi cần. |
| **Backup – sao lưu** | Tạo bản sao để khôi phục sau mất mát, lỗi hoặc sự cố. | Khôi phục hệ thống và dữ liệu. |
| **Purge – dọn/xóa** | Loại bỏ dữ liệu khỏi các hệ thống và bản sao theo chính sách. | Kết thúc việc lưu giữ khi không còn mục đích hoặc nghĩa vụ. |

Archive không đồng nghĩa với backup. Archive là một phần của chiến lược quản lý dữ liệu lâu dài; backup là cơ chế phục hồi. Một bản backup cũ không tự động là kho archive có thể tra cứu, còn một kho archive không thay thế backup vận hành.

## 2. Vì sao cần chính sách lưu giữ?

Giữ dữ liệu quá lâu tạo ra nhiều chi phí và rủi ro:

- **Chi phí:** tăng dung lượng database, backup, storage, truyền dữ liệu và thời gian bảo trì.
- **Hiệu năng:** bảng lớn hơn có thể làm tăng chi phí truy vấn, index, vacuum, replication và backup.
- **Bảo mật:** dữ liệu nhạy cảm tồn tại lâu hơn tạo thêm mục tiêu nếu tài khoản hoặc hệ thống bị xâm nhập.
- **Quyền riêng tư:** lưu dữ liệu không còn cần thiết có thể vượt quá mục đích thu thập ban đầu.
- **Vận hành:** dữ liệu cũ, trùng lặp hoặc không rõ nguồn gốc làm khó việc kiểm soát chất lượng và khôi phục.
- **Kiểm toán:** không có quy tắc rõ ràng khiến tổ chức khó giải thích vì sao dữ liệu vẫn còn hoặc đã bị xóa.

Ngược lại, xóa quá sớm có thể làm mất lịch sử giao dịch, bằng chứng kiểm toán, khả năng điều tra sự cố hoặc dữ liệu cần cho hoạt động hợp pháp. Chính sách tốt cần cân bằng cả hai phía.

## 3. Thiết kế retention policy

Chính sách nên được xác định theo **nhóm dữ liệu và mục đích sử dụng**, không chỉ theo tên bảng. Một bảng có thể chứa nhiều loại dữ liệu với thời hạn khác nhau; một loại dữ liệu cũng có thể được sao chép sang nhiều hệ thống.

### 3.1. Các câu hỏi cần trả lời

Với mỗi nhóm dữ liệu, cần xác định:

1. Dữ liệu được thu thập để làm gì?
2. Ai là chủ sở hữu nghiệp vụ và ai chịu trách nhiệm vận hành?
3. Mốc nào bắt đầu tính thời hạn: ngày tạo, ngày giao dịch hoàn tất, ngày đóng tài khoản hay ngày kết thúc hợp đồng?
4. Thời hạn lưu giữ là bao lâu và căn cứ nào phê duyệt?
5. Trong thời gian đó, dữ liệu cần truy cập nhanh hay chỉ cần tra cứu khi có yêu cầu?
6. Khi hết thời hạn, dữ liệu được archive, xóa hay ẩn danh?
7. Có nghĩa vụ pháp lý, tranh chấp hoặc legal hold đang áp dụng không?
8. Những bản sao nào cũng chứa dữ liệu: replica, cache, search index, data warehouse, export, log và backup?
9. Cách xác minh hoàn tất và lưu bằng chứng là gì?

### 3.2. Mẫu bảng chính sách

| Nhóm dữ liệu | Mốc tính thời hạn | Hành động sau thời hạn | Chủ sở hữu |
| --- | --- | --- | --- |
| Session đăng nhập hết hạn | Thời điểm hết hạn hoặc thu hồi | Xóa sau khoảng đệm vận hành ngắn | Nhóm ứng dụng |
| Log ứng dụng thông thường | Thời điểm ghi log | Xóa hoặc tổng hợp sau thời hạn được phê duyệt | Nhóm vận hành |
| Sự kiện nghiệp vụ cũ | Ngày sự kiện hoặc ngày đóng kỳ | Chuyển archive, sau đó purge theo lịch | Chủ sản phẩm/dữ liệu |
| Hồ sơ giao dịch | Ngày hoàn tất hoặc mốc theo quy định áp dụng | Giữ theo lịch được phê duyệt; archive nếu ít truy cập | Tài chính/nghiệp vụ |
| Dữ liệu thử nghiệm | Ngày kết thúc thử nghiệm | Xóa hoặc tổng hợp/ẩn danh | Nhóm dự án |
| Bản sao lưu | Ngày tạo backup | Hết hạn và loại bỏ theo backup lifecycle | Nhóm DBA/infra |

Các hàng trên chỉ minh họa cấu trúc chính sách, không đưa ra thời hạn pháp lý. Ví dụ, log vận hành và hồ sơ giao dịch thường có mục đích, chủ sở hữu và căn cứ lưu giữ khác nhau; không nên áp dụng một thời hạn chung cho cả hai.

### 3.3. Chọn đúng mốc bắt đầu

“Giữ trong 2 năm” chưa đủ rõ nếu không nói 2 năm tính từ ngày nào.

Ví dụ:

- Session: tính từ expires_at.
- Đơn hàng: tính từ ngày hoàn tất hoặc ngày kết thúc xử lý khiếu nại theo chính sách.
- Hồ sơ khách hàng: tính từ ngày quan hệ dịch vụ kết thúc nếu đó là mốc được phê duyệt.
- Log: tính từ thời điểm ghi nhận.
- Hồ sơ tranh chấp: tính theo mốc kết thúc vụ việc và thời hạn liên quan.

Không nên dùng created_at làm mốc cho mọi loại dữ liệu nếu nghiệp vụ yêu cầu tính từ một sự kiện khác. Mốc tính cần được lưu hoặc suy ra ổn định, có thể giải thích và kiểm thử.

### 3.4. Ví dụ một quy tắc có thể vận hành

Giả sử tổ chức phê duyệt chính sách cho sự kiện kỹ thuật:

- Sự kiện chi tiết được truy cập trực tuyến trong 90 ngày kể từ occurred_at.
- Sau 90 ngày, sự kiện được xuất sang archive đã mã hóa, có manifest và kiểm tra checksum.
- Bản chi tiết trong database được purge sau khi archive được xác minh thành công.
- Bản archive được giữ thêm một khoảng thời gian do chủ sở hữu dữ liệu phê duyệt.
- Khi hết hạn archive và không có legal hold, dữ liệu archive được xóa theo chính sách của storage.

Đây là ví dụ thiết kế để minh họa các bước; không phải khuyến nghị giữ log 90 ngày cho mọi tổ chức.

## 4. Phân loại dữ liệu trước khi lưu trữ hoặc xóa

Không phải mọi dữ liệu có cùng mức nhạy cảm và cùng giá trị lâu dài. Có thể phân loại theo:

- **Mục đích:** vận hành, giao dịch, phân tích, hỗ trợ, bảo mật, kiểm toán.
- **Mức nhạy cảm:** công khai, nội bộ, bí mật, dữ liệu cá nhân hoặc dữ liệu có kiểm soát đặc biệt.
- **Tần suất truy cập:** thường xuyên, định kỳ, hiếm khi hoặc chỉ khi có yêu cầu.
- **Khả năng tái tạo:** có thể tính lại từ nguồn khác hay không.
- **Tính toàn vẹn cần bảo đảm:** có cần giữ nguyên nguồn gốc, thứ tự, chữ ký hoặc lịch sử thay đổi không?

Ví dụ, bảng cache có thể được tái tạo nên thường không cần archive lâu. Hồ sơ giao dịch đã hoàn tất có thể cần giữ lịch sử đầy đủ. Log chứa token hoặc nội dung cá nhân cần được giảm thiểu ngay từ lúc thu thập, không nên trông chờ đến bước purge mới xử lý.

### 4.1. Ẩn danh và giả danh không giống nhau

- **Ẩn danh (anonymization):** biến đổi dữ liệu sao cho không còn khả năng nhận diện cá nhân một cách hợp lý trong bối cảnh sử dụng và các nguồn dữ liệu có thể kết hợp.
- **Giả danh (pseudonymization):** thay định danh trực tiếp bằng mã khác, nhưng vẫn có thể liên kết trở lại nếu còn bảng ánh xạ hoặc thông tin bổ sung.

Dữ liệu giả danh vẫn có thể là dữ liệu cá nhân và vẫn cần được bảo vệ. Xóa tên hoặc email khỏi một bảng chưa chắc đã ẩn danh nếu các thuộc tính còn lại có thể nhận diện một cá nhân.

Ẩn danh có thể là lựa chọn cho dữ liệu phân tích dài hạn khi tổ chức không còn cần định danh trực tiếp. Tuy nhiên, phương pháp cần được đánh giá nguy cơ tái nhận diện trước khi thay thế việc xóa.

## 5. Archive: lưu trữ dài hạn có thể đọc lại

Archive là chuyển dữ liệu ít truy cập sang tầng lưu trữ phù hợp hơn với yêu cầu lâu dài. Mục tiêu không chỉ là giảm dung lượng database mà còn giữ khả năng hiểu, kiểm tra và sử dụng dữ liệu sau nhiều tháng hoặc nhiều năm.

### 5.1. Các tầng lưu trữ

| Tầng | Đặc điểm | Trường hợp sử dụng |
| --- | --- | --- |
| Online / hot | Độ trễ thấp, truy vấn thường xuyên, chi phí tương đối cao. | Dữ liệu đang phục vụ ứng dụng. |
| Warm | Có thể truy cập nhưng chấp nhận độ trễ cao hơn. | Báo cáo định kỳ, tra cứu ít thường xuyên. |
| Cold archive | Chi phí lưu giữ thấp hơn, truy xuất chậm hơn hoặc cần quy trình khôi phục. | Lịch sử dài hạn, hồ sơ hiếm khi đọc. |

Không phải hệ thống nào cũng cần đủ ba tầng. Cần chọn dựa trên tần suất truy cập, thời gian khôi phục chấp nhận được, chi phí và yêu cầu toàn vẹn.

### 5.2. Archive phải giữ ngữ cảnh

Một tệp dữ liệu rời rạc có thể không còn hữu ích nếu người đọc không biết cấu trúc và ý nghĩa của nó. Mỗi gói archive nên có metadata hoặc manifest gồm:

- Tên dataset, bảng hoặc phạm vi dữ liệu.
- Khoảng thời gian bao phủ và điều kiện lọc.
- Thời điểm xuất, múi giờ và định dạng ngày giờ.
- Phiên bản schema, kiểu dữ liệu và mô tả cột.
- Số lượng bản ghi và tổng kích thước.
- Định dạng, encoding, compression và cách đọc.
- Checksum để kiểm tra tính toàn vẹn.
- Phân loại dữ liệu, thời hạn archive và chủ sở hữu.
- Tham chiếu đến quy trình hoặc công cụ phục hồi.

Đối với định dạng lâu dài, cần ưu tiên định dạng được hỗ trợ rộng, có schema rõ ràng và không phụ thuộc vào một ứng dụng đã lỗi thời. CSV dễ trao đổi nhưng cần manifest để giữ kiểu dữ liệu, encoding, quy tắc NULL và múi giờ. Parquet hoặc định dạng cột tương tự phù hợp cho nhiều workload phân tích, nhưng vẫn cần schema và công cụ đọc được duy trì.

### 5.3. Bảo vệ archive

- Mã hóa khi truyền và khi lưu.
- Phân quyền theo danh tính, mục đích và phạm vi dataset.
- Tách quyền đọc archive khỏi quyền xóa archive.
- Lưu audit log truy cập và thao tác quản trị.
- Dùng versioning hoặc object lock khi cần chống sửa/xóa trái phép trong thời hạn đã phê duyệt.
- Kiểm tra checksum sau khi ghi và định kỳ.
- Thử phục hồi thực tế; không chỉ dựa vào thông báo upload thành công.
- Quản lý khóa mã hóa và thời hạn lưu khóa tương thích với thời hạn archive.

Nếu archive cần được giữ lâu hơn thời hạn của khóa giải mã, phải có kế hoạch bảo toàn hoặc luân chuyển khóa. Mất khóa có thể khiến dữ liệu còn nguyên nhưng không thể đọc.

## 6. Quy trình archive an toàn

Không nên xóa dữ liệu nguồn ngay sau khi bắt đầu export. Một quy trình đáng tin cậy có thể gồm:

1. **Xác định tập dữ liệu:** dùng mốc thời gian và điều kiện chính sách đã phê duyệt.
2. **Chụp phạm vi nhất quán:** xác định snapshot hoặc watermark để biết chính xác các hàng thuộc lô archive.
3. **Xuất dữ liệu:** tạo file hoặc dataset ở kho archive.
4. **Tạo manifest:** ghi schema, khoảng thời gian, số hàng, kích thước và checksum.
5. **Xác minh:** đọc thử, so sánh số hàng và checksum, kiểm tra dữ liệu đại diện.
6. **Đánh dấu trạng thái archive:** ghi nhận lô đã được xác minh, thời điểm, vị trí và chủ sở hữu.
7. **Purge nguồn:** chỉ xóa dữ liệu nguồn khi điều kiện archive và legal hold đã được kiểm tra.
8. **Giám sát:** ghi nhận số hàng đã archive/purge, lỗi, thời gian và lần chạy tiếp theo.

Nếu export thất bại hoặc xác minh không đạt, giữ dữ liệu nguồn và xử lý lại lô. Quy trình cần có khả năng chạy lại mà không tạo bản archive trùng hoặc xóa nhầm hàng.

### 6.1. Ví dụ xuất một khoảng dữ liệu trong PostgreSQL

Giả sử bảng sự kiện:

```sql
CREATE TABLE su_kien (
    id BIGINT GENERATED ALWAYS AS IDENTITY,
    occurred_at TIMESTAMPTZ NOT NULL,
    loai_su_kien TEXT NOT NULL,
    payload JSONB NOT NULL,
    PRIMARY KEY (id, occurred_at)
);
```

Một truy vấn xác định phạm vi tháng đã đóng:

```sql
SELECT
    id,
    occurred_at,
    loai_su_kien,
    payload
FROM su_kien
WHERE occurred_at >= TIMESTAMPTZ '2025-01-01 00:00:00+00'
  AND occurred_at <  TIMESTAMPTZ '2025-02-01 00:00:00+00'
ORDER BY occurred_at, id;
```

Với psql, có thể xuất kết quả ra file ở máy chạy client bằng lệnh meta COPY:

```text
\copy (SELECT id, occurred_at, loai_su_kien, payload FROM su_kien WHERE occurred_at >= TIMESTAMPTZ '2025-01-01 00:00:00+00' AND occurred_at < TIMESTAMPTZ '2025-02-01 00:00:00+00' ORDER BY occurred_at, id) TO 'su_kien_2025_01.csv' WITH (FORMAT csv, HEADER true, ENCODING 'UTF8')
```

Đây là bước export minh họa, chưa phải quy trình archive hoàn chỉnh. Trong production cần ghi manifest, tính checksum bằng công cụ lưu trữ, kiểm tra file có thể đọc lại và ghi nhận watermark/snapshot. Nếu dữ liệu vẫn được ghi ngược vào khoảng thời gian cũ, phải có cơ chế chốt phạm vi hoặc chạy đối soát trước khi purge.

## 7. Backup khác archive như thế nào?

Backup phục vụ khôi phục hệ thống về một thời điểm hoặc trạng thái nhất quán sau sự cố. Archive phục vụ lưu giữ dữ liệu lịch sử và truy xuất có chọn lọc.

| Tiêu chí | Backup | Archive |
| --- | --- | --- |
| Mục tiêu | Phục hồi sau lỗi hoặc mất dữ liệu. | Lưu giữ dữ liệu ít truy cập lâu dài. |
| Phạm vi | Thường là database, cluster, volume hoặc tập dữ liệu theo lịch. | Thường là dataset, bảng, partition hoặc hồ sơ được chọn. |
| Cách truy cập | Khôi phục vào môi trường phục hồi rồi mới đọc. | Có thể đọc trực tiếp hoặc qua công cụ archive. |
| Chu kỳ | Theo RPO/RTO và chính sách backup. | Theo retention policy của từng nhóm dữ liệu. |
| Xóa | Hết thời hạn backup hoặc theo quy trình quản lý backup. | Hết thời hạn archive hoặc khi không còn căn cứ lưu giữ. |

Một bản backup có thể vẫn chứa dữ liệu đã bị purge khỏi database chính. Điều đó không tự động có nghĩa thao tác purge thất bại; backup có vòng đời riêng và cần được kiểm soát để dữ liệu không tồn tại vô thời hạn. Trong thời gian backup còn hiệu lực, cần giới hạn quyền truy cập và chỉ dùng nó cho mục đích phục hồi được phê duyệt; không dùng backup như một nguồn tra cứu nghiệp vụ thông thường. Hết thời hạn, backup và bản sao liên quan phải được loại bỏ theo lịch đã định.

### 7.1. Khôi phục backup có thể làm dữ liệu cũ xuất hiện lại

Giả sử:

1. Một khách hàng yêu cầu xóa dữ liệu.
2. Database chính đã thực hiện purge.
3. Một tuần sau, hệ thống được khôi phục từ backup tạo trước thời điểm purge.

Nếu không có bước xử lý sau restore, dữ liệu cũ có thể xuất hiện trở lại. Vì vậy, hệ thống cần một trong các cơ chế phù hợp:

- Chạy lại các yêu cầu xóa còn hiệu lực sau restore.
- Lưu deletion ledger/tombstone tối thiểu và bảo vệ nó độc lập với backup được khôi phục.
- Đồng bộ lại trạng thái xóa từ hệ thống nguồn có thẩm quyền.
- Có quy trình kiểm tra retention trước khi mở lại dịch vụ sau restore.

Deletion ledger cũng chứa metadata có thể nhạy cảm; chỉ giữ thông tin tối thiểu cần thiết để ngăn dữ liệu bị phục hồi trái chính sách và đặt thời hạn cho chính ledger.

## 8. Purge: xóa dữ liệu có kiểm soát

Purge là giai đoạn kết thúc lưu giữ. Trước khi xóa, cần kiểm tra:

- Thời hạn retention đã hết theo đúng mốc tính chưa?
- Archive đã được xác minh nếu chính sách yêu cầu chưa?
- Có legal hold, tranh chấp, điều tra hoặc nghĩa vụ khác đang ngăn xóa không?
- Có quan hệ khóa ngoại hoặc dữ liệu phụ thuộc cần xử lý không?
- Dữ liệu có bản sao trong replica, cache, search index, warehouse, export, log hoặc backup không?
- Có kế hoạch khôi phục sau lỗi trong lúc purge không?

### 8.1. Soft delete và hard delete

| Cách xóa | Cơ chế | Hạn chế |
| --- | --- | --- |
| **Soft delete** | Đánh dấu deleted_at, is_deleted hoặc trạng thái tương đương. | Dữ liệu vẫn còn trong database và có thể vẫn xuất hiện trong backup/index/log. |
| **Hard delete** | Xóa hàng khỏi bảng hoặc loại bỏ partition/dataset. | Cần xử lý phụ thuộc, bản sao và vòng đời storage. |
| **Anonymize** | Biến đổi để không còn nhận diện cá nhân theo tiêu chuẩn đã đánh giá. | Không dễ bảo đảm; dữ liệu có thể tái nhận diện khi kết hợp nguồn khác. |

Soft delete hữu ích cho khôi phục nghiệp vụ hoặc quy trình duyệt xóa, nhưng không nên gọi đó là xóa hoàn tất nếu chính sách yêu cầu loại bỏ dữ liệu.

Ví dụ soft delete:

```sql
UPDATE khach_hang
SET deleted_at = CURRENT_TIMESTAMP
WHERE id = 1001
  AND deleted_at IS NULL;
```

Sau đó, một quy trình purge riêng sẽ xóa hàng khi đã hết thời gian chờ, không còn legal hold và mọi điều kiện đã được đáp ứng.

### 8.2. Xóa theo lô cho bảng lớn

Xóa hàng triệu bản ghi trong một transaction lớn có thể tạo nhiều WAL, giữ khóa lâu, tăng replication lag và làm tăng áp lực vacuum. Với bảng không partition, có thể chia thành các lô nhỏ và commit riêng.

Ví dụ PostgreSQL, chọn tối đa 1.000 hàng mỗi lần:

```sql
WITH batch AS (
    SELECT ctid
    FROM su_kien
    WHERE occurred_at < TIMESTAMPTZ '2024-01-01 00:00:00+00'
    ORDER BY occurred_at
    LIMIT 1000
    FOR UPDATE SKIP LOCKED
)
DELETE FROM su_kien AS s
USING batch
WHERE s.ctid = batch.ctid
RETURNING s.id, s.occurred_at;
```

Ứng dụng hoặc job vận hành lặp câu lệnh theo lô, commit mỗi lần và dừng khi không còn hàng phù hợp. ctid chỉ được dùng trong cùng câu lệnh để định vị hàng vật lý; không lưu ctid làm định danh lâu dài.

Trước khi chạy thật, cần:

- Thay điều kiện ngày bằng retention cutoff đã phê duyệt.
- Kiểm tra số hàng dự kiến và khóa ngoại liên quan.
- Chọn batch size dựa trên tải, WAL và replication lag.
- Ghi metric số hàng xóa, thời gian và lỗi.
- Có giới hạn tốc độ hoặc cửa sổ chạy nếu ảnh hưởng workload chính.

SKIP LOCKED tránh chờ các hàng đang bị transaction khác khóa, nhưng cũng có thể bỏ qua chúng trong lượt hiện tại. Job cần chạy lại để xử lý phần còn lại.

### 8.3. Xóa bằng partition

Với bảng sự kiện rất lớn có retention theo thời gian, partition theo tháng hoặc quý có thể làm purge hiệu quả hơn xóa từng hàng. Khi một partition đã hết hạn và không cần giữ ở tầng online, có thể detach hoặc drop cả partition sau khi archive và kiểm tra chính sách.

Ví dụ cấu trúc partition theo tháng:

```sql
CREATE TABLE su_kien_theo_thang (
    id BIGINT GENERATED ALWAYS AS IDENTITY,
    occurred_at TIMESTAMPTZ NOT NULL,
    payload JSONB NOT NULL,
    PRIMARY KEY (id, occurred_at)
) PARTITION BY RANGE (occurred_at);

CREATE TABLE su_kien_2025_01
PARTITION OF su_kien_theo_thang
FOR VALUES FROM ('2025-01-01 00:00:00+00')
             TO ('2025-02-01 00:00:00+00');
```

Sau khi archive partition tháng 01/2025 thành công, xác minh không có legal hold và đã qua thời hạn lưu giữ:

```sql
DROP TABLE su_kien_2025_01;
```

Trong PostgreSQL, xóa bảng partition sẽ loại partition khỏi bảng cha và xóa dữ liệu của partition đó. Đây là thao tác DDL cần được lên lịch và đánh giá khóa/ảnh hưởng đến truy vấn. Không chạy lệnh trên trước khi archive và phê duyệt purge.

Nếu cần giữ partition trong kho khác hoặc cần quy trình chuyển đổi riêng, có thể xem xét ALTER TABLE ... DETACH PARTITION, sau đó export/di chuyển và xóa đối tượng đã tách. Khả năng DETACH ... CONCURRENTLY phụ thuộc phiên bản PostgreSQL và có các điều kiện riêng; cần kiểm tra tài liệu phiên bản triển khai.

### 8.4. DELETE, TRUNCATE và DROP khác nhau

| Lệnh | Phạm vi | Lưu ý |
| --- | --- | --- |
| DELETE | Xóa các hàng thỏa WHERE, hoặc toàn bảng nếu không có WHERE. | Có thể tạo nhiều dead tuples; cần vacuum. |
| TRUNCATE | Loại bỏ toàn bộ hàng của bảng. | Không có WHERE, khóa mạnh, có thể ảnh hưởng bảng tham chiếu; CASCADE cần đặc biệt thận trọng. |
| DROP TABLE | Xóa cả cấu trúc bảng và dữ liệu. | Phù hợp với partition hoặc bảng không còn cần; ảnh hưởng dependency. |

Không dùng TRUNCATE thay cho retention purge có điều kiện. Không thêm CASCADE chỉ để làm lệnh chạy qua lỗi phụ thuộc; phải xác định chính xác dữ liệu liên quan sẽ bị xóa.

## 9. Xóa trong PostgreSQL không có nghĩa byte biến mất ngay khỏi đĩa

PostgreSQL dùng MVCC. Khi DELETE một hàng, phiên bản hàng được đánh dấu đã xóa đối với các transaction mới; vùng lưu trữ vật lý thường chỉ có thể được tái sử dụng sau khi không còn transaction cần phiên bản cũ và quá trình vacuum xử lý.

Điều đó có nghĩa:

- DELETE không nhất thiết làm file bảng nhỏ lại ngay.
- VACUUM dọn các tuple không còn cần và cho phép không gian được tái sử dụng.
- VACUUM thông thường thường không trả toàn bộ không gian cuối file về hệ điều hành.
- VACUUM FULL viết lại bảng để thu hồi không gian vật lý, nhưng cần khóa mạnh và có thể gây gián đoạn; không nên chạy như phản xạ sau mỗi lần purge.

Ví dụ:

```sql
VACUUM (ANALYZE) su_kien;
```

Lệnh trên hỗ trợ thu hồi không gian có thể tái sử dụng và cập nhật thống kê cho planner. Autovacuum thường đảm nhiệm công việc bảo trì nền; cần giám sát và điều chỉnh theo tải thay vì tắt tùy tiện.

### 9.1. WAL, replica và CDC

Ngay cả khi hàng đã bị xóa khỏi bảng chính:

- WAL có thể còn chứa thông tin thay đổi trong thời gian lưu giữ WAL hoặc archive WAL.
- Replica có thể chưa áp dụng thay đổi nếu replication lag.
- Logical replication hoặc CDC consumer có thể giữ sự kiện trong queue hoặc kho đích.
- Search index, cache và data warehouse có thể còn bản sao.

Retention policy cần bao phủ các hệ thống phụ thuộc. Nếu một consumer bị ngắt kết nối lâu ngày, dữ liệu đã purge trên nguồn có thể vẫn còn trong vùng lưu sự kiện hoặc đích phân tích cho đến khi có quy trình đồng bộ.

Không thể kết luận “đã xóa hoàn toàn” chỉ từ kết quả DELETE trên một bảng.

## 10. Legal hold và ngoại lệ lưu giữ

Legal hold là chỉ thị tạm dừng xóa một phạm vi dữ liệu cụ thể vì tranh chấp, điều tra, kiểm toán hoặc nghĩa vụ được xác định. Nó có thể làm thay đổi lịch purge thông thường, nhưng không nên trở thành lý do giữ mọi dữ liệu vô thời hạn.

Một quy trình hold cần ghi nhận:

- Người hoặc bộ phận có thẩm quyền phê duyệt.
- Căn cứ và phạm vi dữ liệu được giữ.
- Thời điểm bắt đầu, người chịu trách nhiệm và hệ thống liên quan.
- Các job purge nào cần tạm dừng cho đúng phạm vi.
- Lịch rà soát lại hold và điều kiện giải phóng.
- Bằng chứng khi hold được gỡ và lịch retention được tiếp tục.

Ví dụ, một yêu cầu hold cho khách hàng A không nên tự động ngăn purge dữ liệu của mọi khách hàng khác. Cần giới hạn theo đối tượng, dataset, khoảng thời gian và căn cứ được phê duyệt.

### 10.1. Mô hình dữ liệu cho hold

Một bảng quản lý hold có thể lưu metadata:

```sql
CREATE TABLE data_legal_hold (
    hold_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    data_scope TEXT NOT NULL,
    reason_code TEXT NOT NULL,
    approved_by TEXT NOT NULL,
    started_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    review_at TIMESTAMPTZ NOT NULL,
    released_at TIMESTAMPTZ,
    CHECK (review_at >= started_at),
    CHECK (released_at IS NULL OR released_at >= started_at)
);
```

Đây chỉ là ví dụ cấu trúc metadata, chưa mô tả đầy đủ phân quyền và quy trình phê duyệt. data_scope cần được định nghĩa có cấu trúc hoặc tham chiếu đến đối tượng dữ liệu cụ thể; không nên dùng chuỗi tự do mà job purge không thể diễn giải an toàn.

Job purge phải kiểm tra hold còn hiệu lực trên phạm vi dữ liệu trước khi xóa. Việc kiểm tra cần nằm trong quy trình nhất quán, có audit và xử lý race condition nếu hold có thể được tạo đồng thời với job purge.

## 11. Dữ liệu phụ và bản sao cần được đưa vào chính sách

Một hồ sơ có thể xuất hiện ngoài bảng chính:

| Vị trí | Ví dụ | Việc cần kiểm soát |
| --- | --- | --- |
| Bảng liên quan | Chi tiết đơn hàng, địa chỉ, ghi chú. | Xác định quy tắc cascade, giữ độc lập hoặc ẩn danh. |
| Cache | Redis, cache ứng dụng. | TTL, invalidation và purge theo định danh. |
| Search index | Chỉ mục tìm kiếm hồ sơ. | Gửi lệnh xóa/update và xác minh consumer đã xử lý. |
| Data warehouse/lake | Bản sao phân tích, snapshot. | Lịch đồng bộ xóa, partition và quyền truy cập. |
| Export/file | CSV, spreadsheet, báo cáo tải xuống. | Vị trí lưu, quyền, hạn dùng và quy trình hủy. |
| Log/trace | Request payload, email, token. | Giảm thiểu dữ liệu ngay khi ghi; retention riêng. |
| Backup/WAL | Bản sao và log phục hồi. | Expiry, quyền truy cập, restore replay và crypto lifecycle. |

Nếu dữ liệu nhạy cảm không cần thiết cho log, tốt nhất là không ghi ngay từ đầu. Nếu đã ghi, log phải có chính sách riêng, có cơ chế che/redact và giới hạn truy cập.

### 11.1. Khóa ngoại và cascade

Trước khi xóa hàng cha, kiểm tra các quan hệ:

- ON DELETE CASCADE: xóa hàng cha có thể xóa hàng con liên quan.
- ON DELETE RESTRICT hoặc NO ACTION: có thể chặn xóa nếu còn hàng tham chiếu.
- ON DELETE SET NULL: giữ hàng con nhưng bỏ liên kết.

Không chọn cascade chỉ vì muốn purge thuận tiện. Một hàng con có thể có retention khác hàng cha hoặc cần giữ cho mục đích kiểm toán. Cần quyết định theo ý nghĩa nghiệp vụ và chính sách của từng nhóm dữ liệu.

## 12. Tự động hóa retention job

Job retention nên là một quy trình vận hành có thể quan sát, chạy lại và dừng an toàn.

### 12.1. Các bước đề xuất

1. Tính cutoff từ chính sách đã phê duyệt, có timezone rõ ràng.
2. Chọn phạm vi dữ liệu đến hạn và loại trừ legal hold.
3. Ước tính số hàng hoặc partition bị ảnh hưởng.
4. Ghi nhận kế hoạch và yêu cầu phê duyệt nếu phạm vi lớn hoặc nhạy cảm.
5. Archive và xác minh nếu chính sách yêu cầu.
6. Purge theo batch hoặc partition.
7. Xử lý bản sao, replica, CDC, cache và hệ thống đích.
8. Ghi audit kết quả và metric.
9. Đối soát dữ liệu còn lại, lỗi và các lô bị bỏ qua.

### 12.2. Thiết kế job có tính idempotent

Job có tính idempotent khi chạy lại không gây kết quả sai hoặc xóa thêm dữ liệu ngoài phạm vi dự kiến.

Một thiết kế tốt nên:

- Dùng cutoff cố định cho mỗi lần chạy và ghi lại cutoff đó.
- Lưu mã lô hoặc watermark để nhận biết tiến độ.
- Chỉ đánh dấu archive hoàn tất sau khi xác minh.
- Chỉ purge những hàng thuộc lô đã xác minh và không bị hold.
- Ghi nhận số lượng dự kiến, số lượng thực tế và lỗi.
- Có thể tiếp tục sau khi process dừng giữa chừng.

Không tính cutoff bằng CURRENT_TIMESTAMP độc lập ở nhiều bước nếu cần cùng một mốc. Hãy ghi lại mốc được phê duyệt cho mỗi batch để truy vết và chạy lại chính xác.

### 12.3. Audit log của retention job

Nên ghi metadata vận hành:

| Trường | Ý nghĩa |
| --- | --- |
| job_run_id | Mã lần chạy. |
| policy_id | Chính sách được áp dụng. |
| cutoff_at | Mốc dữ liệu được xét. |
| started_at, finished_at | Thời gian thực hiện. |
| archived_count | Số hàng hoặc đối tượng đã archive. |
| purged_count | Số hàng hoặc đối tượng đã purge. |
| skipped_hold_count | Số đối tượng bị loại do legal hold. |
| failed_count | Số đối tượng/lô thất bại. |
| result | Thành công, một phần hoặc thất bại. |

Audit log cũng là dữ liệu và cần retention riêng. Không ghi nguyên payload, mật khẩu hoặc dữ liệu cá nhân không cần thiết vào log chỉ để chứng minh purge đã chạy.

## 13. Kiểm tra và chứng minh việc xóa

Không nên chỉ dựa vào thông báo “job thành công”. Cần có kiểm tra độc lập phù hợp với yêu cầu.

Ví dụ kiểm tra số hàng cũ còn lại:

```sql
SELECT
    date_trunc('month', occurred_at) AS thang,
    COUNT(*) AS so_hang
FROM su_kien
WHERE occurred_at < TIMESTAMPTZ '2025-01-01 00:00:00+00'
GROUP BY 1
ORDER BY 1;
```

Nếu chính sách yêu cầu purge dữ liệu trước cutoff, kết quả cần được đối chiếu với các ngoại lệ hợp lệ như legal hold hoặc lô archive chưa xác minh. Không phải mọi hàng còn lại đều là lỗi; cần phân biệt hàng được giữ hợp lệ và hàng bị bỏ sót.

Với archive:

- Đối chiếu số lượng và phạm vi thời gian giữa nguồn và archive.
- Kiểm tra checksum và khả năng đọc.
- Thử phục hồi mẫu hoặc toàn bộ lô theo lịch.
- Kiểm tra quyền truy cập và audit.

Với purge:

- Kiểm tra hàng nguồn đã biến mất khỏi phạm vi online.
- Kiểm tra các hệ thống phụ thuộc đã nhận trạng thái xóa.
- Theo dõi replica lag, CDC backlog và cache invalidation.
- Xác minh backup hết hạn theo lịch, đồng thời có quy trình ngăn dữ liệu quay lại sau restore.

Không nên đưa nội dung dữ liệu nhạy cảm vào báo cáo chứng minh. Thường chỉ cần mã lô, số lượng, phạm vi, checksum và trạng thái kiểm tra.

## 14. Bài thực hành tổng hợp

Giả sử hệ thống có bảng sự kiện kỹ thuật và chính sách minh họa như sau: dữ liệu chi tiết trước một cutoff đã được archive và xác minh; không có legal hold; chỉ purge dữ liệu thuộc khoảng thời gian đã đóng.

### Bước 1 — Ước tính phạm vi

```sql
SELECT
    COUNT(*) AS so_hang_du_kien,
    MIN(occurred_at) AS thoi_diem_dau,
    MAX(occurred_at) AS thoi_diem_cuoi
FROM su_kien
WHERE occurred_at < TIMESTAMPTZ '2025-01-01 00:00:00+00';
```

### Bước 2 — Kiểm tra hold

Trong hệ thống thực tế, kiểm tra hold phải dựa trên phạm vi dữ liệu có cấu trúc. Pseudocode SQL dưới đây minh họa ý tưởng; điều kiện data_scope cần được thay bằng mô hình khóa/phạm vi thực tế:

```sql
-- Pseudocode: không chạy nguyên mẫu nếu data_scope là chuỗi tự do.
SELECT hold_id
FROM data_legal_hold
WHERE released_at IS NULL;
```

Job purge phải coi mọi hold chưa được giải phóng là đang có hiệu lực. review_at dùng để kích hoạt việc rà soát, không phải thời điểm tự động hết hold; hold có thể đã quá ngày rà soát nhưng chưa được giải phóng. Cần trạng thái giải phóng được phê duyệt.

### Bước 3 — Archive và xác minh

Xuất đúng phạm vi theo cutoff, tạo manifest, kiểm tra số hàng và checksum. Ghi nhận trạng thái lô VERIFIED trong metadata vận hành.

### Bước 4 — Purge theo lô

Chạy batch delete với cutoff đã ghi nhận, commit từng batch và loại trừ các đối tượng đang hold. Theo dõi WAL, thời gian, lock và replication lag.

### Bước 5 — Đối soát

Đếm lại hàng còn lại, so sánh với danh sách ngoại lệ hợp lệ, kiểm tra archive có thể đọc và ghi nhận kết quả. Chỉ đóng lần chạy khi mọi phần đã thành công hoặc các lỗi còn lại đã được chuyển xử lý.

## 15. Những sai lầm thường gặp

**Sai lầm 1 — “Cứ dữ liệu cũ là có thể xóa.”**  
Không. Cần xác định mục đích, mốc tính, thời hạn được phê duyệt và legal hold trước khi purge.

**Sai lầm 2 — “Archive và backup là một.”**  
Không. Backup phục vụ phục hồi; archive phục vụ lưu giữ và truy xuất lịch sử.

**Sai lầm 3 — “Soft delete nghĩa là dữ liệu đã bị xóa.”**  
Không. Hàng vẫn còn trong database và có thể còn trong backup, cache hoặc search index.

**Sai lầm 4 — “Export thành công là có thể xóa nguồn.”**  
Không. Phải xác minh số lượng, phạm vi, checksum và khả năng đọc lại trước khi purge.

**Sai lầm 5 — “DELETE xong là byte biến mất khỏi đĩa.”**  
Không. PostgreSQL dùng MVCC; vacuum xử lý tuple chết và không gian thường được tái sử dụng trước khi có thể thu hồi về hệ điều hành.

**Sai lầm 6 — “Chỉ cần xóa ở database chính.”**  
Không. Cần kiểm tra replica, CDC, cache, search index, warehouse, export, log và backup.

**Sai lầm 7 — “Khôi phục backup sẽ giữ nguyên trạng thái xóa mới nhất.”**  
Không. Backup cũ có thể phục hồi bản ghi đã purge sau đó; cần replay deletion ledger hoặc đồng bộ trạng thái xóa trước khi mở lại dịch vụ.

**Sai lầm 8 — “Legal hold có thể dừng toàn bộ retention vô thời hạn.”**  
Không. Hold phải có phạm vi, người phê duyệt, lịch rà soát và quy trình giải phóng.

**Sai lầm 9 — “Ẩn tên và email là dữ liệu đã ẩn danh.”**  
Không. Các thuộc tính khác hoặc nguồn dữ liệu kết hợp vẫn có thể nhận diện cá nhân.

**Sai lầm 10 — “TRUNCATE phù hợp để xóa dữ liệu cũ theo ngày.”**  
Không. TRUNCATE không có WHERE; dùng partition hoặc DELETE có điều kiện phù hợp hơn.

## 16. Bài tập tự kiểm tra

**Câu 1.** Retention policy cần xác định những yếu tố nào ngoài số ngày lưu giữ?

*Gợi ý đáp án:* Nhóm dữ liệu, mục đích, mốc bắt đầu, chủ sở hữu, hành động sau hạn, legal hold, bản sao và cách xác minh.

**Câu 2.** Backup khác archive ở mục tiêu nào?

*Gợi ý đáp án:* Backup nhằm phục hồi sau sự cố; archive nhằm lưu giữ dữ liệu lịch sử và hỗ trợ truy xuất có chọn lọc.

**Câu 3.** Vì sao phải xác minh archive trước khi xóa dữ liệu nguồn?

*Gợi ý đáp án:* Để tránh mất dữ liệu nếu export thiếu hàng, sai phạm vi, hỏng file hoặc không thể đọc lại.

**Câu 4.** Soft delete có đáp ứng yêu cầu purge hoàn tất không?

*Gợi ý đáp án:* Không tự động. Soft delete chỉ đánh dấu trạng thái; dữ liệu vẫn tồn tại và các bản sao có thể còn nguyên.

**Câu 5.** Vì sao DELETE trong PostgreSQL không nhất thiết làm file bảng nhỏ lại ngay?

*Gợi ý đáp án:* MVCC giữ phiên bản hàng cũ cho đến khi không còn transaction cần; vacuum dọn tuple chết và thường cho phép tái sử dụng không gian.

**Câu 6.** Khi nào partition phù hợp cho retention purge?

*Gợi ý đáp án:* Khi dữ liệu được chia theo khoảng thời gian hoặc phạm vi ổn định, chẳng hạn sự kiện theo tháng, và cả partition đã hết hạn.

**Câu 7.** Vì sao phải xử lý deletion sau khi restore backup?

*Gợi ý đáp án:* Backup được tạo trước thời điểm purge có thể chứa dữ liệu đã xóa; nếu không replay trạng thái xóa, dữ liệu có thể xuất hiện lại.

**Câu 8.** Legal hold cần có thông tin gì để tránh giữ dữ liệu quá rộng?

*Gợi ý đáp án:* Phạm vi, căn cứ, người phê duyệt, thời điểm bắt đầu, người chịu trách nhiệm, lịch rà soát và điều kiện giải phóng.

**Câu 9.** Pseudonymization có đồng nghĩa với anonymization không?

*Gợi ý đáp án:* Không. Dữ liệu giả danh vẫn có thể liên kết lại bằng thông tin bổ sung; dữ liệu ẩn danh phải giảm khả năng nhận diện cá nhân một cách phù hợp.

**Câu 10.** Một retention job cần có những đặc tính nào để vận hành an toàn?

*Gợi ý đáp án:* Idempotent, có cutoff cố định, loại trừ hold, xác minh archive, chạy theo lô, audit, metric, khả năng tiếp tục và đối soát.

## Tổng kết

Chính sách lưu giữ quyết định dữ liệu cần được giữ **vì mục đích nào, trong bao lâu và tính từ mốc nào**. Archive chuyển dữ liệu ít truy cập sang tầng lưu trữ dài hạn nhưng vẫn phải giữ schema, metadata, tính toàn vẹn, khóa giải mã và khả năng đọc lại. Purge kết thúc việc lưu giữ, cần kiểm tra legal hold, quan hệ phụ thuộc và mọi bản sao liên quan.

Trong PostgreSQL, bảng lớn có thể được dọn theo batch hoặc partition; cần hiểu MVCC, vacuum, WAL và replication để không nhầm việc xóa logic với việc byte lập tức biến mất khỏi mọi nơi. Backup có vòng đời riêng và có thể phục hồi dữ liệu cũ, nên quy trình restore phải áp dụng lại trạng thái xóa còn hiệu lực. Một retention job đáng tin cậy cần được phê duyệt, có thể chạy lại, có audit và có bước xác minh độc lập.
