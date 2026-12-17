# Thiết lập thời gian lưu, chia sẻ và xóa dữ liệu phù hợp bối cảnh

> **Nguyên tắc cốt lõi:** Chỉ giữ dữ liệu trong thời gian cần thiết cho một mục đích đã xác định; chỉ chia sẻ cho đúng người, đúng dữ liệu và đúng mục đích; và chỉ coi việc xóa là hoàn tất khi các bản sao, bản dẫn xuất và hệ thống nhận dữ liệu đã được xử lý theo chính sách có thể kiểm chứng.

Bài học thuộc chương **Trách nhiệm với dữ liệu** của module **DATA_ANALYTICS**. Module chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng **Python hoặc R** để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ. Trong công việc phân tích, trách nhiệm với dữ liệu tiếp tục sau khi đã thu thập và tính KPI: nhóm cần quyết định dữ liệu nào còn cần, ai được tiếp cận, khi nào phải xóa và làm sao chứng minh các quyết định đó đã được thực hiện.

**Phạm vi ví dụ:** Các bảng, tên trường, thời hạn, số lượng và tình huống trong bài đều là **giả định phục vụ học tập**, không phải chính sách hoặc thời hạn pháp lý của Rental App hay của bất kỳ tổ chức nào. Không có một số ngày lưu trữ áp dụng cho mọi loại dữ liệu. Thời hạn thực tế phải được xác định theo mục đích, nghĩa vụ pháp lý/hợp đồng đang áp dụng, yêu cầu vận hành, mức rủi ro và chính sách được tổ chức phê duyệt.

## 1. Mục tiêu học tập

Sau bài, người học có thể:

1. Giải thích vì sao thời gian lưu, chia sẻ và xóa phải được thiết kế theo **mục đích và bối cảnh**.
2. Lập danh mục dữ liệu gồm chủ sở hữu, mục đích, nguồn, người nhận, độ nhạy, nơi lưu và bản sao.
3. Phân biệt dữ liệu định danh, dữ liệu cá nhân, dữ liệu nhạy cảm, dữ liệu nghiệp vụ, dữ liệu tổng hợp và dữ liệu đã khử định danh.
4. Xác định **điểm bắt đầu tính thời hạn**: lúc thu thập, kết thúc hợp đồng, đóng hồ sơ, sự kiện cuối cùng hay khi hết mục đích.
5. Thiết kế retention schedule có thời hạn, trigger, ngoại lệ, owner và cách xử lý khi hết hạn.
6. Áp dụng chính sách nhất quán cho raw data, staging, warehouse, feature store, notebook, log, export và backup.
7. Đánh giá rủi ro khi chia sẻ nội bộ, chia sẻ với nhà cung cấp hoặc công bố ra ngoài.
8. Chọn biện pháp giảm dữ liệu như aggregation, masking, tokenization, pseudonymization hoặc anonymization phù hợp.
9. Thiết kế quy trình xóa có kiểm soát, bao gồm bản sao, dữ liệu dẫn xuất, downstream systems và backup.
10. Tạo bằng chứng audit cho yêu cầu xóa, ngoại lệ legal hold và lần rà soát quyền truy cập.
11. Viết truy vấn kiểm tra dữ liệu hết hạn và minh họa thao tác xóa có transaction, dry run và kiểm soát.
12. Xác định khi nào cần dừng xử lý và chuyển cho data owner, privacy/security, pháp chế hoặc người có thẩm quyền.

## 2. Vì sao cần chính sách theo bối cảnh?

Dữ liệu có giá trị khi nó phục vụ một mục đích cụ thể. Nhưng giữ dữ liệu lâu hơn mức cần thiết làm tăng:

- **Rủi ro truy cập trái phép:** có thêm bản sao, tài khoản và hệ thống cần bảo vệ.
- **Rủi ro sử dụng sai mục đích:** dữ liệu thu cho vận hành có thể bị dùng cho marketing hoặc profiling mà chưa được đánh giá.
- **Chi phí và độ phức tạp:** backup, catalog, quyền truy cập, kiểm tra chất lượng và phản hồi yêu cầu trở nên khó quản lý.
- **Rủi ro chia sẻ:** bản export cũ có thể còn trong email, notebook, máy cá nhân hoặc nhà cung cấp.
- **Rủi ro kết luận sai:** dữ liệu cũ, không còn đúng ngữ cảnh có thể bị coi là hiện trạng.

Ngược lại, xóa quá sớm cũng có thể gây mất hồ sơ cần cho vận hành, đối soát, giải quyết tranh chấp, bảo mật hoặc nghĩa vụ lưu trữ. Chia sẻ quá hạn chế có thể cản trở một mục đích hợp lệ; chia sẻ quá rộng làm tăng bề mặt rủi ro.

Do đó, câu hỏi không đơn giản là “giữ bao lâu?” mà là:

1. **Mục đích nào** cần dữ liệu?
2. **Dữ liệu tối thiểu nào** đủ để hoàn thành mục đích?
3. **Ai chịu trách nhiệm** và ai thực sự cần truy cập?
4. **Điều kiện nào** kết thúc nhu cầu sử dụng?
5. **Nghĩa vụ hoặc ngoại lệ nào** có thể yêu cầu giữ lại?
6. **Làm sao chứng minh** dữ liệu được xóa hoặc chia sẻ đúng cách?

## 3. Bốn nguyên tắc thiết kế

### 3.1. Giới hạn mục đích

Mỗi tập dữ liệu phải gắn với mục đích cụ thể, dễ hiểu và được phê duyệt. Tránh mô tả chung như “phân tích trong tương lai” hoặc “cải thiện dịch vụ” nếu không chỉ ra hoạt động, người dùng kết quả và giới hạn sử dụng.

Nếu muốn dùng dữ liệu đã thu cho mục đích mới, cần đánh giá lại:
- mục đích mới có tương thích với mục đích ban đầu không;
- có cơ sở xử lý phù hợp và thông báo/đồng ý cần thiết không;
- có dữ liệu ít nhạy cảm hơn hoặc dữ liệu tổng hợp thay thế được không;
- có cần đánh giá tác động, phê duyệt hoặc cập nhật hợp đồng không.

**Có dữ liệu trong warehouse không đồng nghĩa được quyền dùng cho mọi phân tích.**

### 3.2. Tối thiểu hóa dữ liệu

Chỉ thu thập, sao chép, chia sẻ và giữ các trường cần thiết. Nếu báo cáo theo tháng chỉ cần số booking theo vùng, không cần đưa tên, số điện thoại, địa chỉ chi tiết hoặc nội dung trao đổi vào dataset báo cáo.

Tối thiểu hóa cần áp dụng ở mọi bước:
- **Collect:** không thu trường không có mục đích.
- **Transform:** bỏ hoặc thay định danh khi không cần.
- **Share:** gửi đúng cột và đúng hàng cho người nhận.
- **Retain:** không giữ bản chi tiết khi chỉ còn cần tổng hợp.
- **Delete:** xóa cả bản sao và dẫn xuất có thể liên kết lại.

### 3.3. Giới hạn lưu trữ

Thời hạn phải gắn với mục đích và một **trigger có thể xác định**. Ví dụ, “24 tháng sau khi hồ sơ đóng” rõ hơn “giữ khoảng hai năm”. Nếu mục đích kết thúc sớm hơn, chính sách có thể yêu cầu xóa sớm; nếu có nghĩa vụ lưu hoặc legal hold hợp lệ, phải áp dụng ngoại lệ có phạm vi và người phê duyệt.

### 3.4. Trách nhiệm giải trình

Mỗi quyết định cần có người chịu trách nhiệm và bằng chứng:
- ai xác định mục đích và retention period;
- ai phê duyệt chia sẻ;
- ai thực hiện hoặc giám sát xóa;
- hệ thống nào đã xử lý;
- khi nào hoàn tất, phần nào chưa thể xóa ngay và tại sao;
- ai rà soát ngoại lệ và quyền truy cập.

Một chính sách chỉ nằm trong tài liệu nhưng không gắn với lịch chạy, owner và log sẽ khó thực thi.

## 4. Lập danh mục dữ liệu trước khi đặt thời hạn

Không thể lập retention schedule đáng tin nếu chưa biết dữ liệu nằm ở đâu và có những bản sao nào.

### 4.1. Các trường của data inventory

| Trường | Câu hỏi cần trả lời |
|---|---|
| **Dataset/table** | Tên tập dữ liệu, bảng hoặc vùng lưu là gì? |
| **Business owner** | Ai chịu trách nhiệm về mục đích và nội dung? |
| **Technical owner** | Nhóm nào vận hành hệ thống? |
| **Purpose** | Dữ liệu phục vụ tác vụ cụ thể nào? |
| **Data subjects** | Dữ liệu liên quan đến ai hoặc tổ chức nào? |
| **Fields** | Có định danh trực tiếp, gián tiếp, nhạy cảm hay bí mật không? |
| **Source** | Thu từ đâu, theo luồng nào? |
| **Legal/contract basis** | Căn cứ xử lý, thông báo, đồng ý hoặc điều khoản nào được áp dụng? |
| **Recipients** | Vai trò nội bộ, bên xử lý hoặc bên nhận nào có thể truy cập? |
| **Storage locations** | Database, object storage, warehouse, notebook, export, backup? |
| **Retention trigger** | Sự kiện nào bắt đầu đếm thời hạn? |
| **Retention rule** | Thời hạn và ngoại lệ được phê duyệt là gì? |
| **Derived data** | Feature, segment, score, aggregate hoặc model artifact nào được tạo? |
| **Deletion method** | Xóa, purge, crypto-erase, expire hay chuyển trạng thái? |
| **Evidence** | Log, ticket, manifest hoặc xác nhận nào chứng minh thực hiện? |

### 4.2. Phân loại dữ liệu theo rủi ro

Một phân loại minh họa:

| Nhóm | Ví dụ | Cách xử lý thường cần cân nhắc |
|---|---|---|
| **Công khai** | Báo cáo đã được duyệt để công bố | Kiểm tra nội dung, bản quyền và nguy cơ suy ngược |
| **Nội bộ** | KPI tổng hợp không có định danh | Chỉ chia sẻ trong nhóm có nhu cầu |
| **Bảo mật** | Giá hợp đồng, hiệu suất đối tác, kế hoạch kinh doanh | Quyền theo vai trò, audit và hạn chế export |
| **Dữ liệu cá nhân** | Email, số điện thoại, địa chỉ, định danh tài khoản | Mục đích/căn cứ rõ, tối thiểu hóa, retention và quyền truy cập chặt |
| **Nhạy cảm/rủi ro cao** | Thông tin có thể gây tổn hại đáng kể nếu lộ | Phê duyệt chuyên biệt, kiểm soát tăng cường, hạn chế xử lý/chia sẻ |

Tên phân loại có thể khác giữa các tổ chức. Phải dùng taxonomy nội bộ đã phê duyệt nếu có; không tự gắn nhãn pháp lý chỉ dựa trên tên cột.

### 4.3. Định danh trực tiếp và gián tiếp

- **Định danh trực tiếp:** tên, email, số điện thoại, số giấy tờ, ID tài khoản.
- **Định danh gián tiếp:** ngày giờ chi tiết, vị trí nhỏ, thiết bị, tổ hợp đặc điểm hiếm hoặc lịch sử hành vi.
- **Dữ liệu nhạy cảm:** tùy bối cảnh và quy định áp dụng; không thể suy ra đầy đủ chỉ bằng việc nhìn một cột riêng lẻ.

Một bảng không có tên vẫn có thể nhận diện một người khi kết hợp timestamp, khu vực, giá trị giao dịch hoặc dữ liệu từ nguồn khác. Hãy đánh giá **khả năng liên kết cả tổ hợp dữ liệu**, không chỉ tìm cột tên.

## 5. Xác định mục đích và thời điểm bắt đầu retention

Retention period không có ý nghĩa nếu không biết nó bắt đầu từ đâu.

### 5.1. Trigger thường gặp

| Trigger | Ví dụ bối cảnh |
|---|---|
| **Thu thập/ghi nhận** | Event log, telemetry hoặc yêu cầu hỗ trợ |
| **Sự kiện cuối cùng** | Lần hoạt động cuối, lần tương tác cuối |
| **Hoàn tất giao dịch** | Booking đã hoàn tất và đối soát |
| **Đóng hồ sơ** | Ticket hỗ trợ được đóng |
| **Kết thúc hợp đồng** | Hồ sơ nhà cung cấp sau khi hợp đồng kết thúc |
| **Hết mục đích** | Dataset thử nghiệm không còn cần cho phân tích đã duyệt |
| **Mốc định kỳ** | Kết thúc năm tài chính hoặc chu kỳ audit |

Không chọn trigger chỉ vì trường timestamp tiện truy vấn. Ví dụ, `updated_at` có thể thay đổi khi hệ thống đồng bộ lại một bản ghi; nó không nhất thiết phản ánh thời điểm kết thúc mục đích.

### 5.2. Phân biệt các mốc thời gian

- `event_at`: thời điểm sự kiện nghiệp vụ xảy ra.
- `collected_at`: thời điểm hệ thống thu nhận.
- `ingested_at`: thời điểm dữ liệu vào pipeline/warehouse.
- `closed_at`: thời điểm hồ sơ hoặc quy trình đóng.
- `purpose_ended_at`: thời điểm mục đích xử lý kết thúc, nếu được xác định.
- `deletion_due_at`: ngày đến hạn xóa theo policy đã duyệt.

Các mốc có thể khác nhau. Data contract nên mô tả trường nào là nguồn sự thật cho từng retention rule.

### 5.3. Công thức tính ngày đến hạn

Nếu policy quy định giữ trong \(R\) ngày kể từ trigger \(T\):

\[
\text{deletion\_due\_at}=T+R.
\]

Công thức chỉ là cách tính kỹ thuật. Cần xác định:
- tính theo ngày lịch hay tháng/năm lịch;
- timezone nào áp dụng;
- tính ngày bắt đầu/kết thúc inclusive hay exclusive;
- ngày đến hạn rơi vào ngày nghỉ có ảnh hưởng quy trình không;
- có thời gian chờ để kiểm tra legal hold hoặc yêu cầu hợp lệ không.

Không tự làm tròn một thời hạn “24 tháng” thành 730 ngày nếu chính sách hoặc quy định dùng tháng lịch.

## 6. Thiết kế retention schedule

Một retention schedule biến nguyên tắc thành quy tắc có thể vận hành. Mỗi dòng cần gắn loại dữ liệu, mục đích, trigger, thời hạn, nơi áp dụng, ngoại lệ, owner và phương pháp xử lý.

### 6.1. Ví dụ schedule giả định cho sản phẩm đặt dịch vụ

| Nhóm dữ liệu | Mục đích | Trigger giả định | Thời hạn minh họa | Khi hết hạn |
|---|---|---|---|---|
| **Event chi tiết** | Debug và đo hành vi sản phẩm | `event_at` | 90 ngày | Xóa hoặc aggregate nếu còn mục đích được duyệt |
| **Session identifiers** | Phân tích funnel ngắn hạn | Kết thúc session | 30 ngày | Xóa ID và bảng liên kết |
| **Hồ sơ booking vận hành** | Hoàn tất dịch vụ, hỗ trợ, đối soát | Booking đóng | Theo policy nghiệp vụ/pháp lý được duyệt | Archive hoặc xóa theo rule riêng |
| **Ticket hỗ trợ** | Xử lý yêu cầu và kiểm soát chất lượng | Ticket đóng | Theo policy hỗ trợ được duyệt | Xóa nội dung không còn cần |
| **Bảng phân tích có pseudonym** | Cohort/retention analysis | Mục đích phân tích kết thúc | Ví dụ 12 tháng | Xóa bảng chi tiết hoặc chuyển sang aggregate phù hợp |
| **KPI tổng hợp** | Theo dõi xu hướng dài hạn | Kỳ báo cáo đóng | Có thể giữ dài hơn nếu đã đánh giá rủi ro và không thể suy ngược hợp lý | Rà soát lại nguy cơ liên kết |
| **Log bảo mật** | Phát hiện và điều tra sự cố | Log được tạo | Theo policy an ninh | Expire/purge sau khi hết nhu cầu |
| **Backup** | Khôi phục hệ thống | Snapshot tạo | Theo chu kỳ backup được duyệt | Expire; áp dụng deletion ledger khi restore |

Các con số 30/90/12 tháng trong bảng chỉ minh họa cách viết policy, **không phải khuyến nghị thời hạn chung**. Hồ sơ booking, chứng từ, dữ liệu tài chính, log bảo mật và dữ liệu marketing có thể chịu mục đích và nghĩa vụ lưu khác nhau. Không lấy thời hạn của một nhóm áp cho toàn bộ database.

### 6.2. Mỗi dataset có thể cần nhiều retention rule

Một bảng event có thể chứa:
- event payload cần cho debug trong thời gian ngắn;
- pseudonymous user key cần cho cohort;
- thông tin định danh trực tiếp được join từ bảng khác;
- bản aggregate có thể dùng cho trend dài hạn.

Có thể cần tách bảng hoặc tách cột để áp dụng thời hạn khác nhau. Nếu tất cả nằm chung một bản ghi, việc xóa một trường có thể làm hỏng mục đích khác; hãy thiết kế data model và lineage để có thể xử lý theo từng lớp.

### 6.3. Không mặc định “archive” là được giữ mãi

Archive vẫn là lưu trữ và vẫn cần:
- mục đích hợp lệ;
- thời hạn và trigger;
- giới hạn truy cập;
- bảo vệ và audit;
- cách xóa khi hết thời hạn.

Chuyển dữ liệu sang bucket “cold”, đổi tên bảng hoặc thu hồi quyền truy cập **không đồng nghĩa đã xóa**.

## 7. Chuyển retention thành quy trình vận hành

Retention schedule cần được chuyển thành policy có phiên bản, job thực thi và luồng ngoại lệ.

### 7.1. Các bước cho một retention rule

1. Data owner xác nhận mục đích, loại dữ liệu và trigger.
2. Privacy/legal/security hoặc vai trò được giao đánh giá nghĩa vụ, rủi ro và ngoại lệ.
3. Technical owner xác định mọi bản sao, hệ thống downstream và phương thức xóa.
4. Đưa rule vào policy registry có version, owner, ngày hiệu lực và ngày rà soát.
5. Job tính ứng viên hết hạn theo cutoff rõ ràng.
6. Kiểm tra legal hold, yêu cầu hợp lệ và dependency trước khi xóa.
7. Thực hiện xóa; chỉ giữ aggregate thay thế nếu mục đích, căn cứ và rủi ro tái nhận diện đã được đánh giá, phê duyệt.
8. Ghi số lượng, hệ thống, thời điểm, policy version và kết quả.
9. Đối soát các hệ thống nhận dữ liệu và xử lý lỗi còn tồn.
10. Rà soát định kỳ rule, quyền truy cập và ngoại lệ.

### 7.2. Ví dụ cấu trúc policy registry

```sql
CREATE TABLE governance.retention_policy (
    policy_id              text PRIMARY KEY,
    dataset_name           text NOT NULL,
    purpose_code           text NOT NULL,
    trigger_column         text NOT NULL,
    retention_days         integer,
    retention_months       integer,
    effective_from         date NOT NULL,
    policy_version         text NOT NULL,
    owner_team             text NOT NULL,
    deletion_method        text NOT NULL,
    exception_required     boolean NOT NULL DEFAULT true,
    review_due_date        date NOT NULL,
    approved_by_role       text NOT NULL,
    CHECK (
      (retention_days IS NOT NULL AND retention_months IS NULL)
      OR
      (retention_days IS NULL AND retention_months IS NOT NULL)
    ),
    CHECK (retention_days IS NULL OR retention_days > 0),
    CHECK (retention_months IS NULL OR retention_months > 0)
);
```

Schema trên là **ví dụ khái niệm**. Trong hệ thống thực tế, `trigger_column` và `deletion_method` phải được kiểm tra theo allowlist; không ghép trực tiếp tên cột do người dùng nhập vào dynamic SQL. Cần thêm bảng lưu ngoại lệ, policy history, approval và execution log; không ghi đè lịch sử policy cũ.

### 7.3. Tách policy khỏi code

Không hardcode một thời hạn trong nhiều script khác nhau. Nếu policy đổi, các job có thể áp dụng lệch nhau. Tốt hơn:
- policy registry hoặc configuration có version;
- job đọc đúng version đã được phê duyệt;
- manifest ghi `policy_id` và `policy_version`;
- thay đổi policy đi qua review;
- test kiểm ngày đến hạn ở các trường hợp ranh giới.

## 8. Xử lý ngoại lệ và legal hold

Có thể có trường hợp cần tạm dừng xóa, chẳng hạn hồ sơ đang tranh chấp, điều tra sự cố hoặc nghĩa vụ lưu giữ được xác nhận. Ngoại lệ phải **có phạm vi hẹp, có người phê duyệt, có lý do và ngày rà soát**.

Một exception record tối thiểu:

| Trường | Mục đích |
|---|---|
| `exception_id` | ID duy nhất |
| `dataset_scope` | Dataset, record group hoặc subject được áp dụng |
| `purpose_or_case` | Lý do/loại vụ việc |
| `approved_by` | Người có thẩm quyền |
| `approved_at` | Thời điểm duyệt |
| `effective_from` | Ngày bắt đầu |
| `review_due_at` | Ngày xem xét lại |
| `release_condition` | Điều kiện kết thúc |
| `released_at` | Thời điểm gỡ hold |
| `evidence_ref` | Hồ sơ phê duyệt |

**Legal hold không phải lý do chung để giữ mọi dữ liệu.** Chỉ giữ phần nằm trong phạm vi cần thiết; hạn chế người truy cập; không dùng dữ liệu hold cho mục đích phân tích mới; rà soát và gỡ hold khi điều kiện kết thúc. Khi chưa rõ có nghĩa vụ giữ hay không, chuyển người có thẩm quyền xác nhận trước khi xóa hoặc chia sẻ.

## 9. Áp dụng retention trên toàn bộ vòng đời analytics

Dữ liệu không chỉ nằm trong bảng nguồn. Một pipeline analytics có thể tạo ra nhiều bản sao và dữ liệu dẫn xuất.

| Lớp | Ví dụ | Kiểm soát retention |
|---|---|---|
| **Source/OLTP** | Booking, user profile, support ticket | Rule nghiệp vụ gốc; event và hồ sơ có thể khác nhau |
| **Raw landing** | Event payload, CDC, file import | Giữ ngắn theo nhu cầu replay/debug; xóa theo lineage |
| **Staging** | Bảng tạm, intermediate files | TTL ngắn, job dọn dẹp, không giữ bản thừa |
| **Warehouse/mart** | Fact, dimension, aggregate | Policy theo purpose và grain; xóa hoặc rebuild khi cần |
| **Feature store** | Feature theo user/time | Xóa key/feature theo subject hoặc hết mục đích |
| **Notebook/export** | CSV, XLSX, local extracts | Hạn chế tải; thư mục có TTL; cấm lưu vào nơi cá nhân không quản lý |
| **Model/segment** | Score, audience, embedding | Đánh giá khả năng liên kết và mục đích tiếp tục |
| **Dashboard/cache** | Extract cache, scheduled report | Expire cache, refresh access và xóa artifact |
| **Logs/monitoring** | Query log, audit event | Tách log vận hành khỏi payload; giới hạn retention riêng |
| **Backup/replica** | Snapshot, replica, disaster recovery | Lịch expire, restore controls và deletion replay |

Nếu xóa user trong bảng nguồn nhưng feature store, export và audience list vẫn còn key liên kết được, quy trình chưa hoàn tất theo phạm vi đã cam kết.

## 10. Chia sẻ dữ liệu: bắt đầu từ người nhận và mục đích

Trước khi chia sẻ, trả lời **ai nhận, nhận để làm gì, cần trường nào, trong bao lâu, qua kênh nào và ai chịu trách nhiệm**.

### 10.1. Phân biệt các tình huống chia sẻ

- **Trong cùng nhóm:** vẫn cần quyền theo vai trò và nhu cầu công việc; không phải mọi nhân viên đều được xem mọi bảng.
- **Giữa nhóm nội bộ:** xác định owner nguồn, owner mục đích mới, data contract và thời hạn quyền.
- **Nhà cung cấp xử lý dữ liệu:** xác định vai trò các bên, hướng dẫn xử lý, bảo mật, subprocessors, nơi lưu, sự cố, audit, retention và xóa khi kết thúc.
- **Bên nhận độc lập:** cần đánh giá mục đích, căn cứ, trách nhiệm và thỏa thuận phù hợp.
- **Công bố công khai:** cần kiểm nội dung, quyền công bố, khả năng tái nhận diện, nhóm nhỏ và thông tin bí mật.

### 10.2. Ma trận quyết định chia sẻ

| Câu hỏi | Nếu câu trả lời là “chưa rõ” |
|---|---|
| Người nhận có mục đích được phê duyệt? | Dừng chia sẻ, yêu cầu owner làm rõ |
| Căn cứ xử lý/điều khoản có cho phép? | Chuyển privacy/legal xác nhận |
| Có thể gửi aggregate hoặc ít cột hơn? | Thiết kế lại dataset tối thiểu |
| Người nhận có cần từng dòng hay chỉ KPI? | Chọn mức dữ liệu thấp nhất đáp ứng nhu cầu |
| Kênh truyền và nơi lưu đã được duyệt? | Không gửi qua kênh không được kiểm soát |
| Thời hạn truy cập và xóa đã rõ? | Đặt expiry trước khi cấp quyền |
| Có audit và quy trình thu hồi? | Hoàn thiện kiểm soát trước khi cấp quyền |

### 10.3. Chia sẻ theo nguyên tắc least privilege

Cấp quyền:
- cho nhóm hoặc service account cụ thể;
- trên đúng schema, view, file hoặc report;
- với thao tác tối thiểu (read-only nếu chỉ cần đọc);
- trong thời hạn xác định;
- có owner và quy trình thu hồi;
- được log và rà soát định kỳ.

Tránh gửi file dữ liệu gốc qua email cá nhân, link công khai hoặc thư mục ai có link cũng xem được. Khi cần chia sẻ file, dùng nơi lưu được phê duyệt, quyền người nhận rõ, mã hóa phù hợp và expiry.

## 11. Chọn mức dữ liệu an toàn trước khi chia sẻ

Giảm mức chi tiết thường là biện pháp hiệu quả nhất.

| Kỹ thuật | Làm gì | Giới hạn |
|---|---|---|
| **Column minimization** | Chỉ giữ cột cần thiết | Cột còn lại vẫn có thể nhận diện |
| **Masking** | Che một phần giá trị | Có thể khôi phục hoặc liên kết nếu còn phần đủ đặc trưng |
| **Tokenization** | Thay ID bằng token, khóa mapping riêng | Token vẫn là pseudonymous nếu có thể map ngược |
| **Pseudonymization** | Thay định danh trực tiếp bằng mã giả | Không đồng nghĩa anonymization |
| **Aggregation** | Tổng hợp theo ngày, nhóm hoặc vùng | Nhóm nhỏ và tổ hợp hiếm có thể suy ngược |
| **Anonymization** | Giảm khả năng nhận diện một cách bền vững trong bối cảnh cụ thể | Cần đánh giá rủi ro liên kết và nguồn phụ trợ; không có phép biến đổi đơn giản bảo đảm tuyệt đối |

### 11.1. Pseudonymization không phải anonymization

Ví dụ thay email bằng `user_8f31` là pseudonymization nếu tổ chức còn bảng mapping hoặc có thể liên kết lại bằng dữ liệu khác. Bảng đã thay tên nhưng giữ timestamp chính xác, địa chỉ nhỏ và hành vi hiếm vẫn có thể bị nhận diện.

Hash email không tự động làm dữ liệu ẩn danh:
- email có không gian giá trị dễ đoán;
- hash không có salt hoặc secret phù hợp có thể bị dò;
- cùng một hash dùng ở nhiều dataset tạo khả năng liên kết;
- người nhận có thể có nguồn ngoài để suy ra danh tính.

Nếu cần pseudonymization, giữ mapping riêng, giới hạn người truy cập, quản lý key và áp dụng retention cho cả bảng mapping.

### 11.2. Aggregation và nhóm nhỏ

Ví dụ, báo cáo số booking theo quận/tháng có thể vô tình lộ thông tin khi một ô chỉ có một hoặc hai booking. Có thể:
- gộp các nhóm nhỏ vào vùng rộng hơn;
- áp dụng ngưỡng số lượng tối thiểu đã được policy phê duyệt;
- suppress ô nhỏ và kiểm cả phép trừ từ tổng;
- giảm độ chi tiết thời gian/địa lý;
- đánh giá nguy cơ liên kết với dữ liệu công khai.

Ngưỡng k (ví dụ k=10) chỉ là một quy tắc giảm rủi ro, không phải bảo đảm anonymization. Nhiều truy vấn có thể kết hợp để suy ra ô đã bị suppress. Khi công bố thống kê nhạy cảm hoặc có rủi ro cao, cân nhắc phương pháp privacy-preserving như differential privacy với người có chuyên môn.

## 12. Quy trình xử lý yêu cầu xóa

Yêu cầu xóa có thể đến từ chủ thể dữ liệu, owner nghiệp vụ, lịch retention hoặc quy trình đóng dịch vụ. Cách xử lý phụ thuộc bối cảnh và nghĩa vụ áp dụng. Không tự động xóa mọi hồ sơ ngay khi nhận một email; cũng không bỏ qua yêu cầu chỉ vì dữ liệu đã được sao chép vào analytics.

### 12.1. Luồng xử lý có kiểm soát

1. **Tiếp nhận:** tạo request ID, ghi thời điểm, kênh nhận và loại yêu cầu; hạn chế nội dung nhạy cảm trong ticket.
2. **Xác minh:** xác nhận người yêu cầu có quyền đưa ra yêu cầu và xác định đúng tài khoản/hồ sơ. Không thu thêm giấy tờ nếu không cần cho xác minh.
3. **Xác định phạm vi:** tìm các định danh liên quan trong source systems và mapping được quản lý; làm rõ yêu cầu áp dụng cho dữ liệu nào.
4. **Kiểm tra nghĩa vụ/hold:** kiểm tra retention bắt buộc, tranh chấp, điều tra hoặc legal hold đã được phê duyệt.
5. **Lập deletion plan:** dùng data inventory và lineage để xác định bảng, file, cache, export, feature, model, vendor và backup.
6. **Phê duyệt:** data owner và vai trò privacy/legal/security phê duyệt trường hợp cần thiết, nhất là ngoại lệ hoặc xóa trên hệ thống quan trọng.
7. **Thực thi:** xóa theo policy; chỉ chuyển sang dữ liệu đã khử định danh nếu policy/căn cứ cho phép và rủi ro liên kết đã được đánh giá; truyền yêu cầu tới downstream và nhà cung cấp.
8. **Đối soát:** kiểm tra hệ thống trả kết quả, số lượng ứng viên, bản sao còn tồn và trạng thái backup.
9. **Thông báo:** cập nhật kết quả theo quy trình đã được tổ chức phê duyệt; nêu rõ phần hoàn tất và phần còn chờ nếu có.
10. **Đóng và lưu bằng chứng:** lưu request ID, policy version, phạm vi, thời điểm, kết quả và người chịu trách nhiệm; không giữ lại nội dung đã xóa trong log.

### 12.2. Xác minh không có nghĩa là thu thập quá mức

Nếu yêu cầu gắn với tài khoản đã đăng nhập, có thể có cách xác minh ít xâm lấn hơn việc yêu cầu bản sao giấy tờ. Nếu không đủ thông tin để tìm đúng dữ liệu, yêu cầu làm rõ ở mức tối thiểu. Không gửi dữ liệu tài khoản cho người yêu cầu trước khi xác minh họ có quyền nhận.

### 12.3. Phân biệt xóa, hạn chế và ẩn

- **Delete:** loại bỏ dữ liệu khỏi hệ thống theo quy trình xóa đã định.
- **Restrict:** khóa hoặc hạn chế xử lý/truy cập trong thời gian xác minh hoặc hold.
- **Suppress:** không hiển thị hoặc không đưa vào báo cáo; dữ liệu gốc có thể vẫn tồn tại.
- **Archive:** chuyển sang vùng lưu trữ; dữ liệu vẫn còn và vẫn cần retention/access control.
- **Anonymize:** biến đổi để giảm khả năng nhận diện theo bối cảnh; phải đánh giá khả năng liên kết còn lại.

Không ghi “đã xóa” nếu chỉ ẩn trên giao diện hoặc thu hồi quyền truy cập.

## 13. Xóa dữ liệu trong analytics: theo lineage, không chỉ theo bảng nguồn

Một yêu cầu có thể tác động tới nhiều loại dữ liệu dẫn xuất:
- raw events và CDC;
- bảng staging, intermediate và temporary;
- fact/dimension/mart trong warehouse;
- session, cohort và segment;
- feature store, embedding, score và prediction;
- notebook, cached query, exported CSV/XLSX;
- dashboard extracts, scheduled reports và file đính kèm;
- data share, API consumer, subprocessors và vendor;
- replicas, snapshots, backups và disaster recovery.

### 13.1. Xây dựng deletion map

| Từ nguồn | Bản sao/dẫn xuất | Hành động cần xác định |
|---|---|---|
| User profile | Identity map, customer dimension | Xóa hoặc cập nhật mapping theo policy |
| Booking | Fact booking, support analytics | Xác định hồ sơ nào phải giữ, dữ liệu phân tích nào cần xóa |
| Event log | Session/funnel table | Xóa event-level và tính lại aggregate nếu cần |
| Feature | Feature store, score | Xóa key, rebuild partition hoặc vô hiệu hóa score |
| Segment | Audience export, campaign list | Gửi lệnh xóa/loại khỏi audience và nhận xác nhận |
| Notebook/export | File cá nhân, shared drive | Thu hồi quyền, xóa bản sao được quản lý |
| Vendor copy | Cloud workspace, support tool | Gửi instruction theo thỏa thuận và lấy evidence |
| Backup | Snapshot/replica | Áp dụng expiry và deletion replay khi restore |

Deletion map phải có owner của từng hệ thống và trạng thái. Một hệ thống không xác nhận không được tự đánh dấu hoàn tất chỉ vì lệnh gửi đi đã thành công.

### 13.2. Dữ liệu dẫn xuất cần đánh giá riêng

Không phải mọi aggregate đều còn nhận diện được một cá nhân; cũng không phải mọi feature hay score đều vô hại. Đánh giá:
- có giữ subject key hoặc mapping không;
- có thể tái tạo dữ liệu gốc từ feature không;
- nhóm nhỏ có làm lộ hành vi hiếm không;
- score/segment có còn tác động tới quyết định về một người không;
- có thể rebuild từ nguồn đã loại bỏ subject hay không.

Nếu feature có thể liên kết tới một user, xóa bảng nguồn mà không xóa feature có thể vẫn để lại dữ liệu thuộc phạm vi yêu cầu. Nếu aggregate thực sự không còn liên kết hợp lý và policy cho phép giữ, ghi rõ đánh giá và phiên bản phương pháp.

## 14. Backup, replica và khôi phục sau xóa

Backup cần được xử lý rõ trong retention schedule vì thường không thể xóa từng record ngay lập tức.

### 14.1. Quy tắc cho backup

- Đặt chu kỳ expire và thời hạn tối đa cho từng loại backup.
- Hạn chế quyền đọc/restore; backup không phải vùng phân tích.
- Không dùng backup để phục hồi dữ liệu đã đến hạn xóa vào môi trường hoạt động.
- Duy trì deletion ledger/tombstone tối thiểu để phát lại các yêu cầu xóa sau khi restore.
- Khi restore, chạy reconciliation trước khi mở truy cập hoặc chạy pipeline downstream.
- Nếu backup bất biến không hỗ trợ selective deletion, ghi rõ thời điểm hết hạn, biện pháp cô lập và cách ngăn dữ liệu được dùng trong thời gian chờ.

### 14.2. Deletion ledger và restore replay

Deletion ledger có thể lưu request ID, subject token nội bộ, scope, thời điểm và trạng thái. Phải giới hạn quyền, không lưu payload đã xóa và có retention riêng. Nếu ledger chứa token có thể map ngược, ledger cũng là dữ liệu cần bảo vệ.

Quy trình restore:
1. Khôi phục backup vào vùng cách ly.
2. Kiểm tra snapshot, thời điểm và phiên bản.
3. Áp dụng lại deletion ledger còn hiệu lực.
4. Kiểm tra các yêu cầu/hold mới phát sinh sau snapshot.
5. Chạy validation và reconciliation.
6. Chỉ mở môi trường khi các kiểm tra bắt buộc đạt.

### 14.3. Crypto-erasure

Crypto-erasure có thể phù hợp khi dữ liệu được mã hóa bằng key riêng theo phạm vi có thể xóa và key đó được hủy an toàn. Tuy nhiên:
- hủy một key dùng chung có thể làm mất dữ liệu của nhiều người;
- bản plaintext, export hoặc key backup có thể còn;
- key rotation không tự động xóa ciphertext;
- cần chứng minh key không thể khôi phục từ escrow/backup.

Không gọi việc xóa một row hoặc xóa key chung là crypto-erasure nếu chưa kiểm kiến trúc mã hóa.

## 15. SQL: tìm ứng viên hết hạn trước khi xóa

Ví dụ sau giả định bảng `analytics.raw_events` có `event_id`, `subject_key`, `purpose_code` và `event_at`; bảng `governance.active_legal_hold` lưu phạm vi hold đang hiệu lực. Tên bảng và cột là **minh họa**, không phải schema đã xác nhận.

### 15.1. Dry run

```sql
SELECT
    e.purpose_code,
    COUNT(*) AS candidate_rows,
    MIN(e.event_at) AS oldest_event,
    MAX(e.event_at) AS newest_event
FROM analytics.raw_events AS e
WHERE e.event_at < :cutoff
  AND e.purpose_code = :purpose_code
  AND NOT EXISTS (
      SELECT 1
      FROM governance.active_legal_hold AS h
      WHERE h.subject_key = e.subject_key
        AND h.active = TRUE
        AND h.scope_code = e.purpose_code
  )
GROUP BY e.purpose_code;
```

Dry run chỉ tạo **ước lượng ứng viên**, không xóa dữ liệu. Trước khi chạy thật, đối chiếu:
- cutoff và timezone;
- purpose code và policy version;
- row count có hợp lý so với lịch sử;
- phạm vi legal hold;
- khóa và quan hệ downstream;
- người phê duyệt và cửa sổ thực thi.

### 15.2. Minh họa xóa trong transaction

```sql
BEGIN;

WITH candidates AS (
    SELECT e.event_id
    FROM analytics.raw_events AS e
    WHERE e.event_at < :cutoff
      AND e.purpose_code = :purpose_code
      AND NOT EXISTS (
          SELECT 1
          FROM governance.active_legal_hold AS h
          WHERE h.subject_key = e.subject_key
            AND h.active = TRUE
            AND h.scope_code = e.purpose_code
      )
)
DELETE FROM analytics.raw_events AS e
USING candidates AS c
WHERE e.event_id = c.event_id
RETURNING e.event_id;

-- Ứng dụng điều phối đọc số dòng bị xóa, không ghi event_id vào log.
-- Client kiểm tra số dòng, phạm vi và ngưỡng đã phê duyệt trước khi kết thúc.
-- Nếu kiểm tra đạt: COMMIT;
-- Nếu vượt ngưỡng hoặc sai phạm vi: ROLLBACK;
```

Đây là ví dụ minh họa cho PostgreSQL-like SQL. Trong môi trường thật, cần kiểm schema, khóa ngoại, cascade, partition, quyền, isolation level và cơ chế transaction. Tùy khối lượng, có thể xóa theo batch có checkpoint để tránh transaction quá lớn. Nếu bước downstream chưa hoàn tất, trạng thái yêu cầu phải là **đang xử lý**, không phải completed.

Không chạy block trên như một batch mù với COMMIT tự động. Ứng dụng điều phối phải giữ transaction mở, đọc kết quả RETURNING, đối chiếu số lượng/phạm vi rồi mới phát lệnh COMMIT hoặc ROLLBACK.

**Không chạy lệnh DELETE diện rộng chỉ dựa trên một cutoff tự chọn.** Chỉ thực thi khi policy đã được duyệt, dry run đã đối soát, hold đã kiểm tra, có backup/recovery phù hợp và người có thẩm quyền cho phép.

## 16. Python: lập kế hoạch và ghi nhận kết quả xóa

Python có thể điều phối dry run, kiểm soát tham số và ghi metadata. Ví dụ dưới đây chỉ **đếm ứng viên**, chưa thực hiện xóa. Credentials lấy từ secret manager/runtime; không đưa vào notebook.

```python
from dataclasses import dataclass
from datetime import datetime
import os

from sqlalchemy import create_engine, text


@dataclass(frozen=True)
class DeletionPlan:
    request_id: str
    purpose_code: str
    cutoff: datetime
    policy_id: str
    policy_version: str


DRY_RUN_SQL = text("""
SELECT COUNT(*) AS candidate_rows
FROM analytics.raw_events AS e
WHERE e.event_at < :cutoff
  AND e.purpose_code = :purpose_code
  AND NOT EXISTS (
      SELECT 1
      FROM governance.active_legal_hold AS h
      WHERE h.subject_key = e.subject_key
        AND h.active = TRUE
        AND h.scope_code = e.purpose_code
  )
""")


def preview_deletion(engine, plan: DeletionPlan) -> int:
    if plan.cutoff.tzinfo is None:
        raise ValueError("cutoff must include timezone")
    if not plan.request_id or not plan.policy_version:
        raise ValueError("request and approved policy are required")

    with engine.connect() as connection:
        row = connection.execute(
            DRY_RUN_SQL,
            {
                "cutoff": plan.cutoff,
                "purpose_code": plan.purpose_code,
            },
        ).mappings().one()

    return int(row["candidate_rows"])


if __name__ == "__main__":
    engine = create_engine(
        os.environ["ANALYTICS_READONLY_DSN"],
        pool_pre_ping=True,
    )
    try:
        plan = DeletionPlan(
            request_id=os.environ["DELETION_REQUEST_ID"],
            purpose_code=os.environ["PURPOSE_CODE"],
            cutoff=datetime.fromisoformat(os.environ["DELETION_CUTOFF"]),
            policy_id=os.environ["RETENTION_POLICY_ID"],
            policy_version=os.environ["RETENTION_POLICY_VERSION"],
        )
        count = preview_deletion(engine, plan)
        print({
            "request_id": plan.request_id,
            "policy_id": plan.policy_id,
            "policy_version": plan.policy_version,
            "candidate_rows": count,
            "mode": "DRY_RUN",
        })
    finally:
        engine.dispose()
```

Kết quả dry run là đầu vào cho bước phê duyệt. Không dùng account read-only để xóa; nếu cần job thực thi, dùng service identity riêng với quyền tối thiểu, allowlist dataset và transaction được kiểm soát. Không log subject key hoặc payload.

## 17. Chia sẻ với nhà cung cấp và đối tác

Chia sẻ ra ngoài tổ chức làm phát sinh thêm một điểm lưu, một nhóm người có thể truy cập và một chuỗi trách nhiệm. Trước khi chuyển dữ liệu, cần xác định vai trò các bên và thỏa thuận xử lý tương ứng. Việc một nhà cung cấp có công cụ phù hợp không tự tạo quyền nhận dữ liệu.

### 17.1. Nội dung cần có trong data-sharing agreement

Tùy vai trò và bối cảnh, thỏa thuận hoặc phụ lục xử lý nên xác định:
- mục đích và chỉ dẫn xử lý;
- loại dữ liệu, nhóm chủ thể và trường được phép chuyển;
- vai trò của bên chia sẻ, bên nhận và subprocessor;
- vị trí xử lý/lưu trữ và điều kiện chuyển tiếp;
- biện pháp bảo mật, mã hóa và phân quyền;
- giới hạn sử dụng, không dùng lại cho mục đích riêng nếu chưa được phép;
- quy trình thông báo và phối hợp khi có sự cố;
- quyền audit hoặc bằng chứng kiểm soát;
- thời hạn, điều kiện trả lại/xóa và xác nhận khi kết thúc;
- hỗ trợ yêu cầu hợp lệ và yêu cầu điều tra;
- quy trình chấm dứt, thu hồi quyền và xử lý dữ liệu còn sót.

Đội phân tích cần cung cấp data inventory, field list, flow diagram và retention rule để người phê duyệt đánh giá. Không tự diễn giải hợp đồng hoặc nghĩa vụ pháp lý khi vai trò chưa được giao.

### 17.2. Checklist trước khi gửi file

1. File có đúng dataset, kỳ và phiên bản không?
2. Có cột định danh hoặc trường không cần thiết không?
3. Người nhận và mục đích đã được phê duyệt chưa?
4. Link/file có expiry, access control và audit không?
5. Có giới hạn tải xuống hoặc onward sharing phù hợp không?
6. Dữ liệu có được mã hóa khi truyền và lưu theo yêu cầu không?
7. Người nhận đã cam kết retention và deletion chưa?
8. Có đầu mối xác nhận khi kết thúc hợp đồng hoặc khi có yêu cầu xóa không?

Nếu một điều kiện trọng yếu chưa rõ, tạm dừng chuyển dữ liệu và chuyển owner/pháp chế/privacy xác nhận. Không dùng email cá nhân hay public link làm đường vòng.

### 17.3. Ví dụ data-sharing manifest

```yaml
share_id: partner-weekly-kpi-2026w50
purpose: aggregated_service_performance
recipient_role: approved_service_partner
dataset: weekly_channel_summary
fields:
  - week_start
  - broad_region
  - channel_group
  - booking_count
  - session_count
data_level: aggregated
period: 2026-W50
access_expires_at: 2027-01-15T00:00:00+07:00
download_allowed: false
owner_team: analytics
approval_ref: approved-workflow-reference
retention_policy: partner-report-v1
deletion_confirmation_required: true
```

Đây là metadata minh họa, không phải hợp đồng hay phê duyệt thật. Không đưa subject ID, token, email hoặc secret vào manifest chia sẻ.

## 18. Quản lý quyền truy cập theo vòng đời

Quyền truy cập cũng cần thời hạn và trigger, giống dữ liệu. Quyền cấp cho một dự án tạm thời không nên tồn tại vô thời hạn sau khi dự án kết thúc.

### 18.1. Quy trình cấp quyền

- Yêu cầu nêu mục đích, dataset, thao tác cần thiết và khoảng thời gian.
- Owner dữ liệu xác nhận mục đích và mức dữ liệu.
- Cấp quyền theo nhóm/role hoặc service identity; ưu tiên read-only.
- Đặt expiry hoặc ngày review ngay khi cấp.
- Ghi approval reference, người cấp và phạm vi quyền.
- Khi đổi vai trò, rời dự án hoặc kết thúc hợp đồng, thu hồi quyền.
- Rà soát định kỳ tài khoản, group membership, service accounts và quyền export.

### 18.2. Access review

| Câu hỏi rà soát | Dấu hiệu cần xử lý |
|---|---|
| Người dùng còn thuộc nhóm/dự án? | Tài khoản đã chuyển nhóm hoặc nghỉ việc |
| Mục đích còn tồn tại? | Dự án kết thúc hoặc KPI không còn dùng |
| Quyền có quá rộng? | Có quyền admin/write dù chỉ cần đọc |
| Có hoạt động bất thường? | Truy vấn lượng lớn, export ngoài giờ, tải dữ liệu lặp lại |
| Service account có owner? | Không rõ người chịu trách nhiệm hoặc secret quá hạn |
| Quyền bên ngoài còn hiệu lực? | Vendor/partner không còn hợp đồng hoặc nhiệm vụ |

Không chỉ kiểm tra người dùng con người. Service account, API key, scheduled job, BI extract và quyền truy cập của nhà cung cấp cũng là access surface.

### 18.3. Log truy cập và giám sát

Log cần ghi actor/service, resource, action, timestamp, request/run ID và outcome. Hạn chế ghi query literal hoặc payload nếu chúng có thể chứa dữ liệu cá nhân. Log cũng phải có retention riêng; không thể giữ vô hạn chỉ vì mục đích audit.

## 19. Sơ đồ vòng đời dữ liệu có kiểm soát

```mermaid
flowchart TD
  A["Xác định mục đích và căn cứ"] --> B["Inventory, classification, owner"]
  B --> C["Chọn dữ liệu tối thiểu"]
  C --> D["Thu thập và xử lý có kiểm soát"]
  D --> E["Phân tích / tạo dữ liệu dẫn xuất"]
  E --> F["Chia sẻ theo recipient, scope, expiry"]
  F --> G["Rà soát mục đích và retention trigger"]
  G --> H{"Còn mục đích hoặc nghĩa vụ giữ?"}
  H -->|Có| I["Giữ trong scope, access và thời hạn được duyệt"]
  I --> G
  H -->|Không| J["Kiểm tra hold và dependency"]
  J --> K{"Có ngoại lệ hợp lệ?"}
  K -->|Có| L["Giữ đúng scope, review và expiry hold"]
  L --> J
  K -->|Không| M["Xóa source, copies, derived data, vendor"]
  M --> N["Xử lý backup / deletion replay"]
  N --> O["Đối soát và lưu evidence tối thiểu"]
```

Sơ đồ mô tả vòng đời lặp lại. Một dataset có thể quay lại bước review nếu mục đích đổi; việc đó phải được đánh giá và phê duyệt lại thay vì tự động mở rộng quyền sử dụng.

## 20. Tình huống xuyên suốt: dữ liệu booking của một ứng dụng đặt dịch vụ

Giả sử nhóm analytics cần:
- phân tích funnel theo ngày/kênh;
- theo dõi tỷ lệ hoàn tất booking;
- cung cấp báo cáo tổng hợp cho đối tác;
- hỗ trợ vận hành và đối soát booking;
- xử lý một yêu cầu xóa dữ liệu hợp lệ.

Các số ngày dưới đây chỉ là **giả định trong bài tập**, không phải thời hạn thực tế.

### 20.1. Tách dữ liệu theo mục đích

| Dataset | Mục đích | Mức dữ liệu | Ví dụ policy |
|---|---|---|---|
| Event telemetry | Debug/funnel | Event time, event type, pseudonymous session key | 90 ngày minh họa |
| Session map | Nối event trong một phiên | Session key và mapping ngắn hạn | 30 ngày minh họa |
| Booking record | Hoàn tất dịch vụ, hỗ trợ, đối soát | Booking details và thông tin cần thiết | Theo policy riêng đã được duyệt |
| Analytics mart | Trend theo ngày/kênh | Count, date, channel | Rà soát khả năng suy ngược; có thể giữ dài hơn nếu phù hợp |
| Partner report | Theo dõi hiệu suất dịch vụ | Aggregate theo tuần/vùng rộng | Quyền truy cập có expiry; retention theo thỏa thuận |

Không gộp tất cả thành một bảng “customer data” với cùng thời hạn. Event và booking record có mục đích, trigger, người nhận và nghĩa vụ khác nhau.

### 20.2. Một yêu cầu xóa đến

Một khách hàng gửi yêu cầu qua kênh hỗ trợ đã được xác minh. Nhóm thực hiện:

1. Tạo request ID và xác minh đúng tài khoản theo quy trình.
2. Dùng identity mapping có quyền hạn chế để tìm các subject key liên quan.
3. Tạo deletion map: profile, session mapping, raw events, feature store, notebook export, segment/audience và vendor copy.
4. Kiểm tra hồ sơ booking có nghĩa vụ lưu hoặc hold đang hiệu lực không; chuyển owner có thẩm quyền xác nhận phần cần giữ.
5. Xóa dữ liệu analytics không còn mục đích, xóa mapping/session data theo policy và gửi lệnh tới vendor.
6. Ghi nhận backup snapshot nào còn chứa bản cũ và thời điểm expire; bảo đảm restore sẽ replay deletion ledger.
7. Đối soát downstream; chỉ đóng request khi các phần bắt buộc đã xác nhận hoặc trạng thái chờ được ghi rõ theo quy trình.
8. Lưu evidence tối thiểu: request ID, policy version, hệ thống, thời điểm, số lượng xử lý và kết quả; không giữ lại payload đã xóa.

Nếu một bản ghi booking phải tiếp tục lưu theo nghĩa vụ đã được xác nhận, giới hạn người truy cập và mục đích sử dụng vào phần cần thiết. Không dùng ngoại lệ đó để giữ lại mọi event, feature hoặc bản export liên quan.

### 20.3. Chia sẻ báo cáo tuần cho đối tác

Đối tác chỉ cần biết số booking theo tuần và vùng rộng. Dataset chia sẻ không cần tên, email, điện thoại, địa chỉ cụ thể, booking ID hoặc session ID. Trước khi gửi:
- kiểm tra nhóm nhỏ và tổ hợp có thể suy ngược;
- chỉ đưa kỳ, vùng rộng, channel group và KPI đã duyệt;
- dùng link có quyền, expiry và audit;
- ghi manifest chia sẻ và retention;
- khi hết hợp đồng, thu hồi quyền, yêu cầu xóa và lấy xác nhận.

### 20.4. Điều gì được giữ lại để phân tích xu hướng?

Nếu KPI aggregate không còn liên kết hợp lý tới cá nhân, không cho phép suy ngược trong bối cảnh chia sẻ và policy cho phép, tổ chức có thể giữ nó cho trend. Đánh giá này phải xét cả độ chi tiết, nhóm nhỏ, nguồn phụ trợ và khả năng truy vấn kết hợp; không chỉ dựa trên việc bảng đã bỏ cột tên.

## 21. Bằng chứng, audit và trạng thái xóa

Bằng chứng phải đủ để chứng minh kiểm soát đã chạy, nhưng không tạo một bản sao mới chứa chính dữ liệu cần xóa.

### 21.1. Deletion execution record

| Trường | Ví dụ |
|---|---|
| execution_id | ID lần chạy |
| request_id | ID yêu cầu hoặc retention batch |
| policy_id, policy_version | Rule được áp dụng |
| scope_code | Nhóm dữ liệu/hệ thống |
| cutoff_at | Cutoff đã dùng |
| started_at, completed_at | Thời gian thực thi |
| candidate_count | Số ứng viên trước xóa |
| deleted_count | Số bản ghi đã xử lý |
| held_count | Số bản ghi bị loại vì hold |
| downstream_status | Trạng thái hệ thống nhận dữ liệu |
| backup_expiry_ref | Tham chiếu lịch backup |
| approved_by, executed_by | Người phê duyệt và thực thi |
| result, evidence_ref | Kết quả và bằng chứng |

Tránh lưu subject key, payload, email hoặc bản ghi đầy đủ vào execution log. Nếu cần liên kết request để audit, dùng ID tham chiếu được kiểm soát và retention riêng.

### 21.2. Trạng thái workflow gợi ý

- **RECEIVED:** đã nhận yêu cầu.
- **VERIFYING:** đang xác minh và xác định phạm vi.
- **HOLD_REVIEW:** đang kiểm tra nghĩa vụ/ngoại lệ.
- **APPROVED:** phạm vi và phương án đã được duyệt.
- **IN_PROGRESS:** đang xử lý source/downstream.
- **BACKUP_PENDING:** backup còn trong chu kỳ xử lý/expire hoặc chờ replay.
- **PARTIALLY_COMPLETED:** có hệ thống chưa xác nhận.
- **COMPLETED:** các bước bắt buộc trong phạm vi đã được xác minh.
- **REJECTED_OR_LIMITED:** không thể thực hiện toàn bộ; lý do và người duyệt được ghi nhận.

Tên trạng thái phải phản ánh sự thật. Gửi yêu cầu cho vendor chưa phải bằng chứng vendor đã xóa; xóa source chưa có nghĩa xóa mọi bản sao; backup chưa expire cần được mô tả minh bạch.

## 22. Sự cố và tình huống cần escalation

Dừng luồng tự động và chuyển đúng owner khi gặp các tình huống:

- không xác minh được chủ thể hoặc phạm vi yêu cầu;
- phát hiện legal hold hoặc nghĩa vụ lưu chưa được giải quyết;
- không biết bảng/file nào có bản sao;
- số ứng viên xóa lớn bất thường so với lịch sử;
- retention policy thiếu owner, approval hoặc version;
- vendor không phản hồi hoặc không xác nhận xóa;
- backup restore làm dữ liệu đã xóa quay lại;
- có file export công khai hoặc chia sẻ sai người nhận;
- log chứa payload/PII không nên lưu;
- phát hiện dữ liệu nhạy cảm được dùng cho mục đích chưa được phê duyệt.

Không tự ý xóa để “dọn cho xong”, không che giấu sự cố bằng cách chỉ xóa file chia sẻ, và không gửi thêm dữ liệu nhạy cảm trong ticket báo lỗi. Ghi lại sự kiện tối thiểu, hạn chế truy cập, bảo toàn bằng chứng cần thiết và làm theo quy trình incident response của tổ chức.

## 23. Checklist nghiệm thu retention, sharing và deletion

### 23.1. Mục đích và thời hạn

1. **Purpose:** Mỗi dataset có mục đích cụ thể và owner?
2. **Basis:** Căn cứ xử lý/hợp đồng/thông báo được người có thẩm quyền xác nhận?
3. **Minimization:** Chỉ thu và giữ trường cần thiết?
4. **Classification:** Có nhận diện định danh trực tiếp/gián tiếp và độ nhạy?
5. **Trigger:** Điểm bắt đầu retention được định nghĩa rõ?
6. **Period:** Thời hạn và đơn vị ngày/tháng được phê duyệt?
7. **Scope:** Rule áp dụng đúng bảng, bản sao và dữ liệu dẫn xuất?
8. **Exception:** Legal hold có scope, approver, review date và release condition?

### 23.2. Chia sẻ và truy cập

9. **Recipient:** Người nhận và vai trò được xác định?
10. **Purpose:** Mục đích nhận dữ liệu có được phê duyệt?
11. **Minimum fields:** Có thể chia sẻ aggregate hoặc ít cột hơn?
12. **Channel:** Kênh truyền/lưu trữ có được kiểm soát?
13. **Expiry:** Quyền truy cập có thời hạn và owner?
14. **Vendor:** Có điều khoản xử lý, subprocessor, sự cố và xóa khi kết thúc?
15. **Review:** Có rà soát user, service account, API key và quyền export?
16. **Disclosure risk:** Có kiểm nhóm nhỏ, liên kết và suy ngược?

### 23.3. Xóa và bằng chứng

17. **Inventory/lineage:** Đã tìm source, staging, warehouse, feature, export, cache và vendor?
18. **Verification:** Yêu cầu và subject đã được xác minh ở mức tối thiểu?
19. **Hold check:** Legal hold/retention obligation đã được kiểm?
20. **Dry run:** Ứng viên và cutoff được đối soát trước khi xóa?
21. **Execution:** Xóa theo scope, batch/transaction và quyền tối thiểu?
22. **Downstream:** Hệ thống nhận dữ liệu đã xác nhận?
23. **Backup:** Có expiry và deletion replay sau restore?
24. **Evidence:** Log lưu đủ metadata nhưng không tái lưu payload?
25. **Closure:** Trạng thái hoàn tất phản ánh đúng những phần đã xác minh?

## 24. Bài tập thực hành

**Quy ước:** Các tình huống và thời hạn dưới đây đều giả định. Dùng ví dụ ở mục 6 và 20; không coi các ngày 30, 90 hoặc 12 tháng là chuẩn pháp lý.

**Bài 1 — Mục đích.** Vì sao “giữ để phân tích sau này” chưa phải mô tả mục đích đủ cụ thể?

**Bài 2 — Trigger.** Một event được ghi lúc 10:00, ingest vào warehouse lúc 10:20. Nếu policy tính từ event time, mốc nào dùng để tính retention?

**Bài 3 — Hồ sơ đóng.** Ticket hỗ trợ đóng ngày 01/03; policy giả định giữ 180 ngày sau khi đóng. Nêu trigger và công thức ngày đến hạn, đồng thời nói rõ cần xác định quy ước tháng/ngày nào.

**Bài 4 — Tách dataset.** Vì sao không nên áp cùng một retention period cho raw telemetry, booking record và KPI tổng hợp?

**Bài 5 — Inventory.** Kể sáu trường cần có trong data inventory trước khi thiết lập retention.

**Bài 6 — Archive.** Chuyển bảng vào cold storage có đồng nghĩa xóa không? Giải thích.

**Bài 7 — Legal hold.** Một record đang nằm trong hold. Có nên giữ mọi dữ liệu khác của cùng user không? Vì sao?

**Bài 8 — Pseudonym.** Thay email bằng hash có tự động biến dữ liệu thành anonymous không?

**Bài 9 — Nhóm nhỏ.** Báo cáo một booking ở một phường trong một giờ có rủi ro gì?

**Bài 10 — Chia sẻ.** Đối tác cần KPI theo tuần và vùng rộng. Hãy nêu tối thiểu năm trường có thể chia sẻ và ba trường nên loại bỏ nếu không cần.

**Bài 11 — Vendor.** Nêu năm điều khoản/kiểm soát cần xác định khi thuê bên xử lý dữ liệu.

**Bài 12 — Access expiry.** Vì sao quyền đọc cấp cho một dự án cần expiry hoặc ngày review?

**Bài 13 — Deletion map.** Một event có bản sao trong raw, mart, feature store và CSV export. Kể các hệ thống phải đưa vào deletion plan.

**Bài 14 — Backup.** Backup bất biến chưa hết hạn. Làm sao tránh dữ liệu đã xóa quay lại sau restore?

**Bài 15 — Dry run.** Trước khi chạy xóa theo cutoff, cần kiểm tra ít nhất năm điều gì?

**Bài 16 — Transaction.** Vì sao cần transaction hoặc batch checkpoint khi xóa dữ liệu lớn?

**Bài 17 — Evidence.** Nêu sáu trường có thể lưu trong deletion execution record mà không cần lưu payload.

**Bài 18 — Crypto-erasure.** Vì sao hủy một key dùng chung có thể gây mất dữ liệu ngoài phạm vi cần xóa?

**Bài 19 — Phần phải giữ.** Một booking record phải tiếp tục được lưu theo nghĩa vụ đã xác nhận, nhưng event analytics không còn mục đích. Hành động nào có thể khác nhau giữa hai dataset?

**Bài 20 — Vendor chưa xác nhận.** Source đã xóa nhưng nhà cung cấp chưa xác nhận. Có thể đóng yêu cầu là completed không? Cần làm gì?

**Bài 21 — Restore incident.** Sau disaster recovery, một user record đã xóa xuất hiện lại. Hãy nêu thứ tự xử lý.

**Bài 22 — Quyết định chia sẻ.** Một analyst muốn gửi raw data qua link công khai để tiết kiệm thời gian. Những câu hỏi nào cần được trả lời trước khi chia sẻ?

**Bài 23 — Policy version.** Vì sao execution log cần policy ID/version?

**Bài 24 — Phân biệt trạng thái.** Giải thích sự khác nhau giữa BACKUP_PENDING, PARTIALLY_COMPLETED và COMPLETED.

**Bài 25 — Tình huống tổng hợp.** Viết kế hoạch ngắn cho báo cáo booking hàng tuần gửi đối tác: dữ liệu nào được dùng, mức tổng hợp, người nhận, expiry, retention và bằng chứng xóa.

## 25. Đáp án và ghi nhớ

### 25.1. Đáp án

1. Mô tả đó không xác định hoạt động, người nhận kết quả, dữ liệu cần thiết, giới hạn sử dụng hoặc thời điểm kết thúc. Cần mô tả mục đích cụ thể để đánh giá tính tương thích và retention.
2. Dùng event_at vì đề bài nói policy tính từ event time; ingested_at chỉ là lúc dữ liệu vào warehouse.
3. Trigger là ngày ticket đóng. Ngày đến hạn = closed_at + 180 ngày theo quy ước đã phê duyệt; phải xác định ngày lịch/timezone và cách tính ngày bắt đầu/kết thúc.
4. Mục đích, trigger, nghĩa vụ, mức định danh và giá trị vận hành khác nhau; áp một thời hạn dễ giữ quá lâu hoặc xóa quá sớm.
5. Ví dụ: dataset/table, owner, purpose, fields/classification, source, recipients, storage locations, trigger, retention rule, derived data, deletion method, evidence.
6. Không. Cold storage vẫn là lưu trữ; cần mục đích, thời hạn, access control, audit và cách xóa.
7. Không. Hold chỉ áp dụng đúng scope được phê duyệt; phần khác phải được đánh giá theo mục đích và policy riêng.
8. Không. Hash có thể bị dò, liên kết giữa dataset hoặc kết hợp nguồn ngoài để tái nhận diện; pseudonymization không đồng nghĩa anonymization.
9. Nhóm quá nhỏ và độ chi tiết thời gian/địa lý có thể làm lộ một booking hoặc suy ra danh tính bằng nguồn phụ trợ.
10. Có thể gồm tuần, vùng rộng, channel group, booking count và session count. Loại tên, email, điện thoại, địa chỉ chi tiết, booking ID hoặc session ID nếu không cần.
11. Mục đích/chỉ dẫn; loại dữ liệu; subprocessor; vị trí lưu; bảo mật; sự cố; audit; retention; return/delete khi kết thúc; xác nhận và trách nhiệm.
12. Dự án có thể kết thúc hoặc người dùng đổi vai trò. Expiry giúp thu hồi quyền cũ và giảm truy cập không còn nhu cầu.
13. Raw source, mart/warehouse, feature store, notebook/cache, CSV export, dashboard extract, vendor/API consumer và backup/replica.
14. Khôi phục vào vùng cách ly, phát lại deletion ledger, kiểm tra yêu cầu/hold phát sinh sau snapshot, chạy validation/reconciliation rồi mới mở truy cập.
15. Cutoff/timezone; policy ID/version; purpose/scope; số ứng viên so lịch sử; legal hold; khóa ngoại/downstream; owner approval; backup/recovery.
16. Giới hạn transaction size, khóa và tải hệ thống; checkpoint giúp retry có kiểm soát và tránh xóa dở không biết trạng thái.
17. Request/run ID, policy ID/version, scope, cutoff, started/completed time, candidate/deleted/held count, downstream status, approver/executor, evidence reference.
18. Một key dùng chung có thể giải mã nhiều subject hoặc nhiều dataset. Phải xác định key scope và tất cả bản plaintext/key backup trước khi gọi là crypto-erasure.
19. Booking record có thể được giữ trong phạm vi cần thiết theo nghĩa vụ đã xác nhận, với quyền truy cập hạn chế; raw event, session map và feature không còn mục đích có thể bị xóa theo policy riêng.
20. Chưa. Ghi PARTIALLY_COMPLETED hoặc trạng thái chờ phù hợp, tiếp tục follow-up theo thỏa thuận, lưu evidence và chỉ đóng khi đã xác minh hoặc xử lý theo quy trình ngoại lệ được duyệt.
21. Cô lập môi trường restore; xác định snapshot; áp deletion ledger và holds mới; chạy validation; kiểm tra downstream; chỉ mở môi trường sau khi reconciliation đạt.
22. Ai nhận, mục đích, căn cứ, trường tối thiểu, khả năng aggregate, rủi ro disclosure, kênh truyền, access control, expiry, audit và nghĩa vụ xóa.
23. Để chứng minh lần chạy áp dụng đúng policy tại thời điểm đó, tái tạo quyết định và điều tra sai lệch khi policy thay đổi.
24. BACKUP_PENDING: backup còn trong chu kỳ xử lý/expire; PARTIALLY_COMPLETED: ít nhất một hệ thống bắt buộc chưa xác nhận; COMPLETED: mọi bước bắt buộc trong scope đã được xác minh.
25. Một kế hoạch tốt chỉ dùng aggregate booking/session theo tuần và vùng đủ rộng; chia sẻ cho partner đã được duyệt qua link có access control và expiry; ghi purpose, field list, owner, policy version và ngày hết quyền; yêu cầu xóa/thu hồi khi kết thúc; lưu manifest, log truy cập và xác nhận xóa mà không lưu lại payload cá nhân.

### 25.2. Ghi nhớ

- **Mục đích quyết định thời hạn:** không chọn retention chỉ vì dung lượng hoặc sự tiện lợi.
- Xác định trigger rõ ràng; event time, ingestion time và thời điểm kết thúc mục đích có thể khác nhau.
- Lập inventory và lineage để thấy cả source, warehouse, feature, export, vendor, cache và backup.
- Legal hold phải có phạm vi, người duyệt, ngày review và điều kiện kết thúc.
- Chia sẻ cần đúng recipient, purpose, field, channel, access expiry và deletion obligation.
- Pseudonymization, masking và aggregation giảm rủi ro nhưng không tự bảo đảm anonymization.
- Xóa phải lan tới dữ liệu dẫn xuất và downstream; backup cần expiry và deletion replay sau restore.
- Dry run, transaction/batch, least privilege và audit giúp giảm lỗi khi thực thi.
- Bằng chứng xóa nên lưu metadata tối thiểu, không tạo thêm bản sao của payload đã xóa.
- Khi nghĩa vụ, phạm vi hoặc hệ thống chưa rõ, dừng bước tự động và chuyển người có thẩm quyền xác nhận.



