# Xử lý bản ghi trùng và giữ nguyên quan hệ theo nhóm

Trong dữ liệu thực tế, cùng một sự kiện có thể được ghi nhận nhiều lần do hệ thống gửi lại yêu cầu, đồng bộ chậm, nhập dữ liệu từ nhiều nguồn hoặc cập nhật một bản ghi cũ. Nếu xóa trùng tùy tiện, ta có thể làm mất lịch sử hợp lệ, gộp nhầm hai học viên khác nhau hoặc phá vỡ quan hệ giữa học viên, khóa học, nhóm và sự kiện.

**Xử lý bản ghi trùng (duplicate handling)** vì vậy không chỉ là gọi hàm drop_duplicates. Trước hết cần xác định **một dòng đại diện cho điều gì**, khóa nào nhận diện cùng một thực thể/sự kiện, phạm vi duy nhất của khóa và những quan hệ nào phải được giữ nguyên. Sau đó mới chọn cách loại bản sao, hợp nhất phiên bản, giữ nhiều sự kiện hợp lệ hoặc tổng hợp dữ liệu.

Trong module AI và ML, công việc này thuộc bước chuẩn bị dữ liệu trước khi xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển. Dữ liệu trùng có thể làm một số người hoặc nhóm xuất hiện quá nhiều, khiến thống kê và đánh giá sai lệch; ngược lại, xóa nhầm bản ghi có thể làm mất tín hiệu quan trọng và thay đổi quan hệ theo nhóm.

Sau bài học, người học có thể:

1. Phân biệt bản ghi trùng hoàn toàn, trùng theo khóa nghiệp vụ, trùng thực thể và sự kiện lặp hợp lệ.
2. Xác định **grain** (đơn vị ý nghĩa của một dòng) và khóa chính/khóa ghép trước khi loại trùng.
3. Phát hiện bản sao, bản ghi xung đột và khóa không duy nhất bằng pandas.
4. Chọn quy tắc giữ bản ghi có căn cứ, có tính tái lập và lưu được nguồn gốc xử lý.
5. Giữ nguyên quan hệ cha–con, quan hệ nhiều–nhiều và ranh giới nhóm khi làm sạch dữ liệu.
6. Phân biệt khử trùng lặp với tổng hợp theo nhóm, đồng thời tránh làm mất sự kiện hợp lệ.
7. Ngăn rò rỉ dữ liệu khi chia train/validation/test theo học viên, nhóm hoặc thời gian.

## 1. Vì sao bản ghi trùng cần được xử lý cẩn thận?

Giả sử nền tảng học tập lưu các sự kiện học viên mở bài, nộp bài và nhận kết quả. Một học viên có thể có nhiều sự kiện trong một khóa học; cùng một sự kiện có thể được gửi lại do lỗi mạng; một bản ghi có thể được cập nhật khi máy chủ nhận dữ liệu muộn.

Một bảng ví dụ:

| event_id | student_id | cohort_id | event_type | occurred_at | minutes | source_version |
| --- | --- | --- | --- | --- | ---: | ---: |
| E001 | S01 | C01 | open | 09:00 | 5 | 1 |
| E001 | S01 | C01 | open | 09:00 | 5 | 1 |
| E002 | S01 | C01 | quiz | 09:15 | 12 | 1 |
| E002 | S01 | C01 | quiz | 09:15 | 15 | 2 |
| E003 | S02 | C01 | open | 09:00 | 3 | 1 |
| E004 | S01 | C02 | open | 10:00 | 4 | 1 |
| E005 | S02 | C02 | quiz | 10:20 | 9 | 1 |

Bảng có bảy dòng, nhưng không có nghĩa bảy dòng đều là bảy sự kiện độc lập:

- Hai dòng E001 giống hệt nhau có thể là một sự kiện được gửi hai lần.
- Hai dòng E002 có cùng mã sự kiện nhưng thời lượng khác nhau và phiên bản khác nhau; có thể đây là **hai phiên bản của cùng sự kiện**, trong đó phiên bản 2 cập nhật dữ liệu.
- E004 và E001 cùng thuộc học viên S01 nhưng ở hai cohort khác nhau. Chúng là hai sự kiện khác nhau, không được xóa chỉ vì cùng học viên.
- S01 có nhiều sự kiện trong C01; không được giữ một dòng duy nhất cho mỗi học viên nếu mục tiêu là phân tích lịch sử sự kiện.

Nếu xử lý sai, hệ quả có thể gồm:

- **Đếm quá nhiều:** một sự kiện bị gửi lặp làm tăng số lượt học hoặc thời gian học.
- **Mất thông tin:** xóa các sự kiện hợp lệ vì chúng có cùng học viên hoặc cùng thời điểm.
- **Sai thống kê theo nhóm:** một cohort có vẻ hoạt động nhiều hơn chỉ vì nguồn của nhóm đó gửi lại sự kiện nhiều lần.
- **Sai nhãn hoặc đặc trưng:** bản ghi trùng có thể xuất hiện ở cả train và test, làm đánh giá mô hình quá lạc quan.
- **Gãy quan hệ:** xóa bản ghi cha nhưng không cập nhật khóa ngoại của bản ghi con.

Nguyên tắc xuyên suốt: **chỉ xóa một dòng khi có căn cứ cho thấy dòng đó không đại diện cho một thực thể hoặc sự kiện riêng biệt theo định nghĩa dữ liệu**.

## 2. Xác định grain: một dòng đang đại diện cho điều gì?

Trước khi tìm bản ghi trùng, cần xác định **grain** — đơn vị nhỏ nhất mà mỗi dòng trong bảng đại diện. Đây là câu hỏi quan trọng hơn việc chọn hàm pandas.

| Grain có thể có | Một dòng đại diện cho | Ví dụ khóa nhận diện |
| --- | --- | --- |
| Hồ sơ học viên | Một học viên | student_id |
| Lần đăng ký | Một học viên đăng ký một cohort | (student_id, cohort_id) |
| Sự kiện học tập | Một sự kiện xảy ra | event_id hoặc khóa ghép theo phạm vi |
| Bản ghi điểm | Một học viên trong một bài kiểm tra/lần thi | (student_id, assessment_id, attempt_no) |
| Kết quả tổng hợp | Một học viên trong một khóa và kỳ báo cáo | (student_id, course_id, report_period) |

Nếu grain là **sự kiện học tập**, một học viên xuất hiện 50 dòng có thể hoàn toàn đúng. Nếu grain là **hồ sơ học viên**, 50 dòng cùng student_id có thể là lỗi trùng. Vì thế, không có quy tắc chung “mỗi ID chỉ được xuất hiện một lần” cho mọi bảng.

### 2.1. Khóa chính và khóa ghép

- **Khóa chính (primary key):** định danh duy nhất một dòng/thực thể trong bảng theo thiết kế dữ liệu.
- **Khóa ứng viên (candidate key):** một tập thuộc tính có thể nhận diện duy nhất thực thể.
- **Khóa ghép (composite key):** kết hợp nhiều cột để tạo khóa, ví dụ (student_id, cohort_id, assessment_id, attempt_no).
- **Khóa ngoại (foreign key):** cột tham chiếu tới khóa của bảng khác, dùng để duy trì quan hệ.

Một mã event_id có thể chỉ duy nhất **trong từng nguồn** hoặc **trong từng cohort**. Nếu vậy, dùng riêng event_id sẽ gộp nhầm các sự kiện khác nhau. Khóa phù hợp có thể là (source_id, event_id) hoặc (cohort_id, event_id), tùy hợp đồng dữ liệu.

### 2.2. Kiểm tra tính duy nhất là kiểm tra giả định

Một khóa ghép không tự nhiên trở thành đúng chỉ vì nó không trùng trong một mẫu nhỏ. Cần kiểm tra:

1. Các cột khóa có được điền đầy đủ không?
2. Khóa có duy nhất trên toàn bộ phạm vi được quy định không?
3. Hai dòng cùng khóa nhưng khác giá trị không phải là hai sự kiện hợp lệ theo nghiệp vụ chứ?
4. Có nguồn nào tái sử dụng mã sau một khoảng thời gian không?
5. Quy tắc có thay đổi giữa phiên bản hệ thống hoặc cohort không?

Nên ghi lại **grain và khóa nghiệp vụ** trong tài liệu dữ liệu để các bước EDA, feature engineering và đánh giá mô hình dùng cùng một định nghĩa.

## 3. Phân loại các trường hợp trùng

Không phải mọi dòng giống nhau đều cùng một loại vấn đề.

| Loại | Dấu hiệu | Hướng xử lý thường gặp |
| --- | --- | --- |
| **Exact duplicate** | Tất cả cột được so sánh đều giống nhau | Giữ một dòng nếu các dòng thực sự là bản sao ngoài ý muốn |
| **Duplicate theo khóa nghiệp vụ** | Cùng khóa nhận diện nhưng một số thuộc tính khác nhau | Xác định phiên bản chuẩn hoặc quy tắc hợp nhất |
| **Duplicate thực thể** | Nhiều mã hồ sơ có thể cùng chỉ một người/tổ chức | Entity resolution; xác minh và hợp nhất có kiểm soát |
| **Duplicate sự kiện** | Cùng một sự kiện được ghi qua nhiều lần gửi hoặc nhiều nguồn | Dùng event ID, idempotency key hoặc quy tắc đối chiếu sự kiện |
| **Near duplicate** | Gần giống về tên, địa chỉ, thời điểm hoặc nội dung | Sinh ứng viên và kiểm tra bằng quy tắc/đánh giá, không tự động xóa |
| **Lặp hợp lệ** | Cùng người, nhóm hoặc loại hành động nhưng xảy ra nhiều lần | Giữ các lần xảy ra nếu chúng là sự kiện riêng |

### 3.1. Exact duplicate

Hai dòng có tất cả các giá trị giống nhau theo tập cột được xét. Đây là trường hợp dễ phát hiện nhất, nhưng vẫn cần biết **các cột nào có ý nghĩa**. Nếu bảng chứa ingestion_time khác nhau do hai lần nạp cùng một sự kiện, hai dòng không còn là exact duplicate dù cùng nội dung nghiệp vụ.

### 3.2. Cùng khóa nhưng khác nội dung

Ví dụ E002 có minutes=12 ở phiên bản 1 và minutes=15 ở phiên bản 2. Đây không phải exact duplicate. Nếu hợp đồng nguồn quy định phiên bản lớn hơn là bản cập nhật mới nhất, có thể giữ phiên bản 2. Nếu không có quy tắc phiên bản, **không được tự chọn dòng cuối cùng** rồi giả định nó đúng.

### 3.3. Trùng thực thể không đồng nghĩa trùng sự kiện

Một người có thể có nhiều tài khoản do lỗi tạo hồ sơ, nhưng cũng có thể có hai tài khoản hợp lệ theo chính sách. Việc phát hiện cùng người qua tên, email, số điện thoại hoặc dữ liệu gần giống là bài toán **entity resolution**. Nó cần quy tắc nhận diện, ngưỡng tin cậy, xử lý trường hợp mơ hồ và đôi khi cần xác minh của con người.

### 3.4. Lặp hợp lệ

Học viên mở một bài vào buổi sáng và mở lại vào buổi chiều có thể là hai sự kiện hợp lệ. Hai bài nộp cùng điểm nhưng khác lần thử cũng không phải bản sao nếu attempt_no là một phần của grain. **Giống giá trị không chứng minh giống sự kiện**.

## 4. Phạm vi nhóm: không được xóa trùng xuyên nhóm

Trong dữ liệu có cấu trúc nhóm, một khóa có thể chỉ duy nhất **bên trong một nhóm**. Ví dụ, record_no=17 có thể tồn tại ở cả cohort C01 và C02. Nếu chỉ khử trùng theo record_no, ta có thể xóa nhầm một bản ghi hợp lệ.

| Khóa cần xét | Phạm vi | Ví dụ |
| --- | --- | --- |
| student_id | Toàn hệ thống nếu ID toàn cục | Một hồ sơ học viên |
| (student_id, cohort_id) | Một lần đăng ký theo cohort | Học viên S01 ở C01 khác S01 ở C02 |
| (cohort_id, event_id) | Một sự kiện trong cohort | Event ID có thể tái sử dụng giữa cohort |
| (course_id, assessment_id, attempt_no) | Một lần thi | Các lần thử khác nhau được giữ lại |

### 4.1. Phân biệt nhóm định danh và nhóm phân tích

- **Nhóm định danh:** thành phần của khóa, xác định phạm vi duy nhất; ví dụ cohort_id.
- **Nhóm phân tích:** dùng để so sánh hoặc tổng hợp; ví dụ course_type, device, region.
- **Nhóm chia dữ liệu:** đơn vị cần giữ cùng một partition để tránh rò rỉ; ví dụ student_id hoặc school_id.

Ba vai trò này có thể dùng cùng một cột nhưng **không mặc nhiên giống nhau**. Không nên đưa device vào khóa sự kiện chỉ vì muốn phân tích theo thiết bị; một sự kiện có thể được ghi qua hai thiết bị do đồng bộ hoặc thay đổi phiên.

### 4.2. Khi nào cần khử trùng trong từng nhóm?

Chỉ đưa group_id vào khóa nếu nghiệp vụ quy định khóa con **chỉ duy nhất trong nhóm đó**. Nếu event_id đã duy nhất toàn cục, thêm group_id có thể che giấu lỗi một event ID bị gán sang hai nhóm khác nhau. Ngược lại, nếu mã chỉ duy nhất trong từng cohort, bỏ cohort_id sẽ gộp nhầm.

Hãy chọn phạm vi dựa trên hợp đồng dữ liệu và kiểm tra tính duy nhất, không chọn theo việc làm cho số lượng duplicate giảm nhiều nhất.

## 5. Quy trình phát hiện bản ghi trùng

Một quy trình có thể áp dụng:

1. **Đọc định nghĩa dữ liệu:** grain, khóa, nhóm, nguồn và ý nghĩa từng cột.
2. **Đo exact duplicate:** so sánh toàn bộ dòng hoặc tập cột nghiệp vụ phù hợp.
3. **Đo duplicate theo khóa:** đếm số dòng trên mỗi khóa hoặc khóa ghép.
4. **Kiểm tra xung đột:** cùng khóa nhưng khác giá trị nào? Khác do cập nhật, nguồn hay lỗi?
5. **Phân tầng theo nhóm:** xem số lượng trùng và xung đột trong từng cohort/nguồn/thời kỳ.
6. **Xác định hành động:** giữ một dòng, hợp nhất, giữ lịch sử phiên bản, gắn cờ hoặc chuyển xác minh.
7. **Kiểm tra quan hệ:** khóa ngoại, số nhóm, số học viên, số sự kiện và các tổng hợp trước/sau.
8. **Ghi nhận nguồn gốc:** số dòng đầu vào, số dòng bị loại, lý do, quy tắc và thời điểm xử lý.

### 5.1. Các phép đo cơ bản

Với tập dòng D, có thể ghi nhận:

- N_raw: tổng số dòng ban đầu.
- N_exact: số dòng dư do exact duplicate theo tiêu chí đã chọn.
- N_key: số dòng dư khi giữ một dòng cho mỗi khóa nghiệp vụ.
- N_conflict: số khóa có nhiều phiên bản với nội dung mâu thuẫn.
- N_out: số dòng sau xử lý.

Không nên trộn các chỉ số trên thành một con số “duplicate rate” duy nhất mà không nói rõ cách tính. Một khóa có 3 dòng thì số dòng dư là 2, nhưng số **nhóm khóa trùng** chỉ là 1.

### 5.2. Xem các bản sao cùng nhau

Khi kiểm tra, nên hiển thị **toàn bộ các dòng thuộc khóa bị trùng**, sắp xếp theo nguồn, phiên bản và thời gian cập nhật. Chỉ xem một dòng đầu tiên có thể bỏ lỡ xung đột hoặc bản ghi mới hơn.

Không dùng keep=first hay keep=last như một quy tắc nghiệp vụ nếu thứ tự đầu vào không được bảo đảm. Thứ tự dòng trong file có thể thay đổi giữa hai lần chạy.

## 6. Chọn quy tắc giữ, hợp nhất hoặc loại

Không có một quy tắc duy nhất phù hợp cho tất cả trường hợp.

| Tình huống | Hướng xử lý | Điều kiện cần xác nhận |
| --- | --- | --- |
| Dòng giống hệt do nạp lặp | Giữ một bản | Dòng thực sự cùng sự kiện và các cột so sánh không chứa thông tin riêng cần giữ |
| Cùng event key, có version | Giữ version chuẩn theo hợp đồng nguồn | Version lớn hơn đại diện cập nhật mới hơn; có xử lý thời gian đến muộn |
| Cùng key, hai nguồn khác nhau | Chọn nguồn ưu tiên hoặc hợp nhất trường | Có quy tắc tin cậy theo trường, không chỉ theo tên nguồn |
| Cùng hồ sơ nhưng nhiều sự kiện | Giữ tất cả sự kiện | Grain của bảng là event, không phải entity |
| Hai hồ sơ có khả năng cùng người | Entity resolution và kiểm tra | Có tiêu chí khớp và quy trình xử lý mơ hồ |
| Cùng key, dữ liệu xung đột chưa giải thích | Gắn cờ/đưa vào hàng chờ xử lý | Không đủ căn cứ chọn một phiên bản |
| Hai dòng gần giống nhưng khác timestamp | Giữ hoặc phân tích theo cửa sổ nghiệp vụ | Có quy tắc xác định hai sự kiện gần nhau là một hay hai |

### 6.1. Quy tắc chọn bản ghi chuẩn phải xác định trước

Một quy tắc có thể ưu tiên:

1. Bản ghi có trạng thái xác minh hợp lệ.
2. Nguồn dữ liệu được quy định là nguồn chuẩn cho trường đó.
3. Phiên bản cao nhất theo thứ tự phiên bản đáng tin cậy.
4. Thời điểm cập nhật từ hệ thống nguồn mới nhất.
5. Nếu vẫn hòa, dùng tie-breaker ổn định và ghi nhận rằng đây là quy tắc kỹ thuật.

Không nên chọn theo “dòng mới nhất được nạp vào kho” nếu thời điểm nạp khác thời điểm sự kiện hoặc thời điểm cập nhật tại nguồn. **Event time**, **update time** và **ingestion time** là ba khái niệm khác nhau.

### 6.2. Hợp nhất trường không phải lúc nào cũng là giữ một dòng

Hai nguồn có thể bổ sung các trường khác nhau. Có thể tạo bản ghi chuẩn bằng cách chọn giá trị theo **quy tắc tin cậy từng trường**, nhưng phải:

- Lưu nguồn của từng giá trị hoặc nguồn của bản ghi chuẩn.
- Không ghép các trường tạo ra một tổ hợp chưa từng tồn tại mà không ghi rõ.
- Xử lý xung đột thay vì tùy tiện lấy giá trị không rỗng đầu tiên.
- Lưu được liên kết tới các bản ghi nguồn để truy vết.

Nếu không đủ căn cứ để hợp nhất, giữ nguyên các bản ghi và đánh dấu cần kiểm tra thường an toàn hơn việc âm thầm xóa.

## 7. Giữ nguyên quan hệ cha–con và nhiều–nhiều

Dữ liệu thường không phải một bảng phẳng. Ví dụ:

```mermaid
erDiagram
    STUDENT ||--o{ ENROLLMENT : registers
    COHORT ||--o{ ENROLLMENT : contains
    ENROLLMENT ||--o{ LEARNING_EVENT : records
    STUDENT {
        string student_id PK
    }
    COHORT {
        string cohort_id PK
    }
    ENROLLMENT {
        string enrollment_id PK
        string student_id FK
        string cohort_id FK
    }
    LEARNING_EVENT {
        string event_id PK
        string enrollment_id FK
        string event_type
    }
```

Trong mô hình này:

- Một học viên có thể có nhiều lần đăng ký.
- Một cohort có nhiều học viên.
- Một lần đăng ký có thể có nhiều sự kiện học tập.
- Mỗi sự kiện tham chiếu đến lần đăng ký bằng khóa ngoại.

### 7.1. Không xóa bản ghi cha khi còn bản ghi con tham chiếu

Giả sử hai dòng trong bảng ENROLLMENT được xác minh là cùng một lần đăng ký:

| enrollment_id | student_id | cohort_id |
| --- | --- | --- |
| EN10 | S01 | C01 |
| EN99 | S01 | C01 |

Trong bảng sự kiện:

| event_id | enrollment_id | event_type |
| --- | --- | --- |
| E01 | EN10 | open |
| E02 | EN99 | submit |

Nếu chọn EN10 làm bản ghi chuẩn và xóa EN99 mà không sửa sự kiện E02, khóa ngoại của E02 sẽ trỏ tới bản ghi không còn tồn tại. Quy trình hợp nhất phải:

1. Xác định bản ghi đăng ký chuẩn, ví dụ EN10.
2. Tạo ánh xạ EN99 → EN10.
3. Cập nhật mọi khóa ngoại của bản ghi con theo ánh xạ.
4. Kiểm tra không còn tham chiếu tới ID cũ.
5. Chỉ sau đó mới loại bản ghi cha trùng nếu chính sách lưu trữ cho phép.

Nếu hệ thống cần giữ lịch sử, có thể **đánh dấu bản ghi cũ đã hợp nhất** thay vì xóa vật lý.

### 7.2. Quan hệ nhiều–nhiều cần giữ bảng liên kết

Một học viên có thể tham gia nhiều nhóm, và một nhóm có nhiều học viên. Bảng liên kết student_group có grain là **một quan hệ thành viên**; khóa ghép có thể là (student_id, group_id) nếu mỗi học viên chỉ có một quan hệ thành viên trong một nhóm.

Nếu thành viên có thể rời rồi tham gia lại, khóa ghép cần thêm thời gian hoặc membership_id; không được xóa lịch sử chỉ vì student_id và group_id giống nhau. Nếu hệ thống có vai trò hoặc trạng thái thành viên, chúng cũng có thể ảnh hưởng định nghĩa grain.

### 7.3. Bảo toàn số lượng và quan hệ

Sau khi deduplicate/hợp nhất, cần kiểm tra:

- Không có khóa ngoại mồ côi.
- Số học viên, cohort và lần đăng ký không giảm ngoài dự kiến.
- Các nhóm vẫn giữ được thành viên đúng.
- Tổng số sự kiện hợp lệ được bảo toàn, ngoại trừ bản sao đã xác nhận.
- Các sự kiện con vẫn thuộc đúng lần đăng ký sau khi remap ID.

**Bảo toàn quan hệ không đồng nghĩa giữ nguyên số dòng.** Có thể số dòng giảm nhưng số thực thể, số sự kiện hợp lệ và các liên kết nghiệp vụ phải phù hợp với quy tắc xử lý đã chọn.

## 8. Xử lý trùng trong từng nhóm bằng pandas

Ví dụ sau dùng bảng sự kiện ở mục 1. Khóa sự kiện được giả định là (cohort_id, event_id); source_version lớn hơn là bản cập nhật mới hơn theo hợp đồng dữ liệu minh họa. Ta xử lý exact duplicate trước, sau đó chọn phiên bản chuẩn theo khóa nghiệp vụ.

### 8.1. Tạo dữ liệu và đếm bản ghi trùng

```python
import pandas as pd

rows = [
    ("E001", "S01", "C01", "open", "09:00", 5, 1),
    ("E001", "S01", "C01", "open", "09:00", 5, 1),  # exact duplicate
    ("E002", "S01", "C01", "quiz", "09:15", 12, 1),
    ("E002", "S01", "C01", "quiz", "09:15", 15, 2), # updated version
    ("E003", "S02", "C01", "open", "09:00", 3, 1),
    ("E004", "S01", "C02", "open", "10:00", 4, 1),
    ("E005", "S02", "C02", "quiz", "10:20", 9, 1),
]

columns = [
    "event_id", "student_id", "cohort_id",
    "event_type", "occurred_at", "minutes", "source_version",
]
events = pd.DataFrame(rows, columns=columns)

print("Rows:", len(events))
print("Exact duplicate rows:", events.duplicated().sum())

event_key = ["cohort_id", "event_id"]
duplicate_key_mask = events.duplicated(
    subset=event_key,
    keep=False,
)
print("Rows belonging to repeated event keys:",
      int(duplicate_key_mask.sum()))
print(events.loc[duplicate_key_mask].sort_values(event_key))
```

Kết quả cần hiểu:

- Có **7 dòng** ban đầu.
- Có **1 dòng dư exact duplicate** nếu giữ một bản của mỗi dòng giống hệt.
- Có **4 dòng thuộc các khóa sự kiện xuất hiện nhiều lần**: C01/E001 và C01/E002, mỗi khóa có hai dòng.
- Trong bốn dòng đó, E001 là bản sao hoàn toàn; E002 có xung đột thời lượng và phiên bản.

duplicated với keep=False đánh dấu **tất cả các dòng trong nhóm trùng**, giúp xem các bản ghi cạnh nhau. Nếu chỉ dùng keep=first, dòng đầu tiên được giữ và các dòng sau được đánh dấu; điều đó chưa giải quyết câu hỏi dòng nào đúng.

### 8.2. Loại exact duplicate và chọn phiên bản chuẩn

```python
# Bước 1: loại dòng giống hệt trên toàn bộ cột.
exact_clean = events.drop_duplicates().copy()

# Bước 2: sắp xếp theo quy tắc nghiệp vụ đã xác nhận.
# Version cao hơn là bản cập nhật chuẩn trong ví dụ này.
ordered = exact_clean.sort_values(
    ["source_version"],
    ascending=[False],
    kind="stable",
)

deduped = ordered.drop_duplicates(
    subset=["cohort_id", "event_id"],
    keep="first",
).copy()

deduped = deduped.sort_values(
    ["cohort_id", "occurred_at", "event_id"],
    kind="stable",
).reset_index(drop=True)

print("After exact dedup:", len(exact_clean))
print("After business-key dedup:", len(deduped))
print(deduped)
```

Với dữ liệu minh họa, kết quả:

| cohort_id | event_id | student_id | event_type | minutes | source_version |
| --- | --- | --- | --- | ---: | ---: |
| C01 | E001 | S01 | open | 5 | 1 |
| C01 | E002 | S01 | quiz | 15 | 2 |
| C01 | E003 | S02 | open | 3 | 1 |
| C02 | E004 | S01 | open | 4 | 1 |
| C02 | E005 | S02 | quiz | 9 | 1 |

Kết quả còn **5 sự kiện**. E002 dùng phiên bản 2; E001 giữ một bản. E004 vẫn còn vì thuộc cohort C02, khác với E001 ở C01.

Lưu ý: sort_values rồi drop_duplicates(keep=first) chỉ an toàn vì ví dụ **đã khai báo** version cao nhất là chuẩn. Nếu có nhiều dòng cùng version nhưng giá trị khác nhau, cần phát hiện xung đột thay vì để thứ tự dòng quyết định âm thầm.

### 8.3. Kiểm tra số lượng theo nhóm sau xử lý

```python
print("Events by cohort before:")
print(events.groupby("cohort_id").size())

print("Events by cohort after:")
print(deduped.groupby("cohort_id").size())

print("Unique students by cohort after:")
print(deduped.groupby("cohort_id")["student_id"].nunique())

print("Duplicate event keys after:")
print(
    deduped.duplicated(
        subset=["cohort_id", "event_id"]
    ).sum()
)
```

Kết quả theo cohort:

| Cohort | Trước xử lý | Sau xử lý |
| --- | ---: | ---: |
| C01 | 5 | 3 |
| C02 | 2 | 2 |

Việc giữ cohort_id trong khóa đảm bảo một mã sự kiện tái sử dụng ở cohort khác không bị xóa nhầm. Trong ví dụ, event ID vốn khác nhau giữa hai cohort; quy tắc khóa ghép vẫn biểu diễn đúng phạm vi nghiệp vụ đã chọn.

## 9. Khóa thiếu, xung đột và dữ liệu gần trùng

### 9.1. Khóa thiếu không phải một khóa hợp lệ chung

Nếu event_id bị thiếu, nhiều dòng có thể có giá trị null. Không nên coi mọi dòng null là cùng một sự kiện. Trước khi deduplicate, cần:

- Đếm tỷ lệ thiếu của từng cột khóa.
- Kiểm tra nguồn nào tạo ra khóa thiếu và tại thời điểm nào.
- Dùng một khóa thay thế có căn cứ nếu có thể.
- Đưa những dòng không thể nhận diện vào hàng chờ xử lý nếu không đủ bằng chứng.

Trong pandas, duplicated(subset=...) có quy tắc xử lý giá trị thiếu riêng; hành vi đó **không thay thế định nghĩa nghiệp vụ**. Cần quyết định rõ dòng có khóa thiếu được giữ riêng, đối chiếu bằng khóa thay thế hay loại theo chính sách chất lượng.

### 9.2. Phát hiện cùng khóa nhưng khác giá trị

Có thể kiểm tra số phiên bản và số giá trị khác nhau theo từng trường:

```python
key_cols = ["cohort_id", "event_id"]
value_cols = ["student_id", "event_type", "occurred_at", "minutes"]

conflicts = (
    events.groupby(key_cols, dropna=False)[value_cols]
    .nunique(dropna=False)
)

conflicting_keys = conflicts[
    conflicts.gt(1).any(axis=1)
]
print("Keys with conflicting values:")
print(conflicting_keys)
```

Với dữ liệu minh họa, C01/E002 có nhiều giá trị minutes khác nhau; C01/E001 không xung đột nội dung. Cách kiểm tra này giúp tách **bản sao hoàn toàn** khỏi **cùng khóa nhưng khác dữ liệu**.

Không phải xung đột nào cũng cần xóa. Nếu version là một phần của lịch sử cập nhật, có thể lưu bảng lịch sử và tạo một view “bản mới nhất” cho tác vụ cần trạng thái hiện tại. Nếu nghiên cứu hành vi theo thời gian, việc giữ phiên bản có thể rất quan trọng.

### 9.3. Near duplicate và entity resolution

Hai hồ sơ có tên gần giống hoặc email viết hoa/thừa khoảng trắng có thể là cùng người, nhưng so khớp chuỗi đơn giản có thể gộp nhầm:

- Nguyen Van An và Nguyen Van Anh không nhất thiết cùng người.
- Hai người cùng tên có thể có email và mã học viên khác nhau.
- Một email có thể được chia sẻ trong gia đình hoặc dùng chung cho tài khoản tổ chức.

Quy trình entity resolution nên:

1. Chuẩn hóa trường so sánh theo quy tắc đã biết (ví dụ trim khoảng trắng, chuẩn hóa chữ hoa/thường khi phù hợp).
2. Sinh cặp ứng viên bằng blocking/indexing để không so sánh mọi cặp nếu dữ liệu lớn.
3. Tính độ tương đồng trên nhiều trường, xét cả thông tin phủ định/xung đột.
4. Dùng ngưỡng **khớp**, **không khớp**, **cần xác minh**.
5. Ghi nhận quyết định hợp nhất, ID chuẩn và các ID nguồn.

Không nên tự động hợp nhất chỉ dựa trên một trường gần giống, nhất là khi dữ liệu có liên quan đến quyền truy cập, điểm số hoặc hồ sơ cá nhân.

## 10. Tổng hợp theo nhóm khác với loại trùng

groupby().agg() thường dùng để tạo một dòng tổng hợp cho mỗi nhóm. Đây là **thay đổi grain có chủ đích**, không đồng nghĩa các dòng trong nhóm là bản sao.

Ví dụ, từ các sự kiện học tập, có thể tính tổng số phút và số sự kiện cho mỗi học viên trong cohort:

```python
student_summary = (
    deduped.groupby(
        ["cohort_id", "student_id"],
        as_index=False,
    )
    .agg(
        event_count=("event_id", "nunique"),
        total_minutes=("minutes", "sum"),
    )
)
print(student_summary)
```

Kết quả minh họa:

| cohort_id | student_id | event_count | total_minutes |
| --- | --- | ---: | ---: |
| C01 | S01 | 2 | 20 |
| C01 | S02 | 1 | 3 |
| C02 | S01 | 1 | 4 |
| C02 | S02 | 1 | 9 |

S01 có hai sự kiện ở C01; sau tổng hợp còn một dòng cho (C01,S01), nhưng **hai sự kiện nguồn vẫn là hai sự kiện hợp lệ**. Không được dùng bảng tổng hợp thay cho bảng sự kiện nếu tác vụ sau cần trình tự hoặc thời điểm của từng hành động.

Một lưu ý quan trọng: nếu một sự kiện hợp lệ có thể có nhiều dòng chi tiết, sum(minutes) chỉ đúng khi minutes là đại lượng cộng được ở grain đó. Nếu cùng một phiên được ghi theo từng đoạn thời gian chồng lấp, cần xử lý khoảng thời gian trước để tránh cộng trùng.

## 11. Giữ nguyên quan hệ theo nhóm khi chia dữ liệu ML

Sau khi xử lý bản ghi trùng, dữ liệu thường được chia thành train, validation và test. Nếu các dòng của cùng học viên, nhóm học tập hoặc thực thể liên quan xuất hiện ở nhiều tập, mô hình có thể **ghi nhớ đặc điểm nhóm** thay vì học quy luật tổng quát.

### 11.1. Chọn group key theo mục tiêu triển khai

| Mục tiêu đánh giá | Đơn vị nên giữ cùng partition | Ví dụ |
| --- | --- | --- |
| Dự đoán cho học viên mới | Học viên | Mọi bản ghi của một student_id nằm trong một tập |
| Dự đoán cho cohort mới | Cohort | Không chia dòng của cùng cohort_id qua train/test |
| Dự đoán cho trường mới | Trường/tổ chức | Tách theo school_id hoặc organization_id |
| Dự đoán tương lai cho cùng người | Thời gian, có thể kết hợp nhóm | Train ở giai đoạn trước, test ở giai đoạn sau; xác định rõ lịch sử được phép dùng |

Không phải lúc nào cũng cần tách theo học viên. Nếu mục tiêu triển khai là **dự đoán phiên tiếp theo của một học viên đã có lịch sử**, việc để lịch sử cũ trong train và sự kiện tương lai trong test có thể phù hợp, nhưng phải dùng time split và bảo đảm không dùng tương lai. Cách chia phải phản ánh câu hỏi thực tế.

### 11.2. Dùng GroupShuffleSplit

Ví dụ sau tạo một lần chia dữ liệu mà mọi dòng cùng student_id chỉ thuộc một phía:

```python
from sklearn.model_selection import GroupShuffleSplit

splitter = GroupShuffleSplit(
    n_splits=1,
    test_size=0.25,
    random_state=42,
)

X = deduped[["minutes", "event_type", "cohort_id"]]
groups = deduped["student_id"]

# Bảng ví dụ chưa có nhãn; chỉ minh họa group assignment.
train_idx, test_idx = next(
    splitter.split(X, groups=groups)
)

train_groups = set(groups.iloc[train_idx])
test_groups = set(groups.iloc[test_idx])
assert train_groups.isdisjoint(test_groups)
```

Trong dự án thật, X phải là đặc trưng, y là **nhãn mục tiêu thực tế**, còn groups là đơn vị cần giữ cùng partition. Nếu nhiều bản ghi của một học viên, tất cả phải được truyền vào splitter cùng mảng groups có cùng số dòng.

### 11.3. Deduplicate trước hay sau khi chia tập?

Không có câu trả lời duy nhất nếu chưa xác định loại trùng và cách đánh giá:

- **Exact duplicate do nạp lặp trong cùng nguồn dữ liệu đã biết:** thường xử lý theo khóa sự kiện trước khi chia, vì đó là lỗi chất lượng dữ liệu toàn cục.
- **Entity resolution cần học ngưỡng hoặc mô hình khớp:** chỉ fit quy tắc/mô hình từ train hoặc dữ liệu tham chiếu được phép; không dùng nhãn test để quyết định hợp nhất.
- **Dữ liệu theo thời gian:** không để thông tin cập nhật trong tương lai thay đổi bản ghi mà hệ thống ở thời điểm quá khứ chưa thể biết. Cần tạo snapshot theo thời điểm hoặc xử lý event-time phù hợp.
- **Bản ghi lặp giữa các partition:** kiểm tra lại theo khóa nghiệp vụ. Nếu là cùng sự kiện bị nhân bản do pipeline, cần ngăn nó xuất hiện như hai quan sát độc lập và báo cáo rõ cách xử lý.

Mục tiêu là **không để cùng một đơn vị thông tin rò rỉ qua các tập**, đồng thời mô phỏng đúng dữ liệu hệ thống sẽ có khi triển khai.

## 12. Lưu vết xử lý và kiểm tra sau deduplication

Một pipeline làm sạch nên có thể trả lời: dòng nào bị loại, bị gộp vì sao, dòng nào được giữ làm bản chuẩn và các quan hệ đã được cập nhật thế nào.

### 12.1. Giữ provenance

Các trường có thể lưu trong bảng audit hoặc log pipeline:

| Trường | Ý nghĩa |
| --- | --- |
| source_record_id | ID của dòng ở nguồn |
| canonical_record_id | ID bản ghi chuẩn sau hợp nhất |
| dedup_rule | Quy tắc phát hiện/giữ bản ghi |
| decision | kept, removed, merged, review |
| decision_reason | Lý do, ví dụ exact duplicate hoặc version thấp |
| processed_at | Thời điểm xử lý |
| pipeline_version | Phiên bản quy tắc/pipeline |

Không nhất thiết phải thêm tất cả các cột này vào bảng mô hình cuối cùng. Có thể lưu chúng ở **bảng audit riêng** để giữ dữ liệu phân tích gọn mà vẫn truy vết được.

### 12.2. Các kiểm tra sau xử lý

| Kiểm tra | Kỳ vọng |
| --- | --- |
| Khóa nghiệp vụ | Không còn khóa trùng ngoài những trường hợp được phép |
| Khóa thiếu | Được đếm và xử lý theo chính sách rõ ràng |
| Quan hệ khóa ngoại | Không có bản ghi con trỏ tới bản ghi cha không tồn tại |
| Quan hệ theo nhóm | Số nhóm và thành viên phù hợp trước/sau với quy tắc |
| Tổng số sự kiện | Chỉ giảm do bản sao đã xác nhận, không mất sự kiện hợp lệ |
| Phân phối theo nhóm | Không có nhóm bị giảm bất thường do chọn sai phạm vi khóa |
| Thời gian | Không dùng bản cập nhật tương lai trong snapshot quá khứ |
| Tái lập | Chạy lại cùng dữ liệu và quy tắc cho cùng kết quả |

Nên so sánh thống kê **trước và sau** theo từng nhóm: số dòng, số khóa duy nhất, số thực thể, số sự kiện, tỷ lệ missing, nhãn và các tổng hợp quan trọng. Một tỷ lệ giảm dòng cao không tự động chứng minh pipeline tốt; cần giải thích được từng loại dòng bị loại.

## 13. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách sửa |
| --- | --- | --- |
| Dùng drop_duplicates trên toàn bộ bảng mà chưa xác định grain | Có thể xóa nhầm lịch sử hoặc sự kiện hợp lệ | Xác định đơn vị dòng và khóa nghiệp vụ trước |
| Dùng mỗi student_id làm khóa cho bảng sự kiện | Chỉ giữ một sự kiện của mỗi học viên | Thêm event key hoặc composite key đúng grain |
| Bỏ cohort_id khỏi khóa khi ID chỉ duy nhất trong cohort | Gộp nhầm bản ghi giữa nhóm | Dùng phạm vi khóa đúng theo hợp đồng dữ liệu |
| Thêm mọi cột nhóm vào khóa | Che giấu bản sao hoặc xung đột thực sự | Chỉ dùng các cột thuộc định nghĩa định danh |
| Luôn giữ first hoặc last | Kết quả phụ thuộc thứ tự dòng | Sắp xếp theo version/timestamp có ý nghĩa và tie-breaker ổn định |
| Coi hai dòng gần giống là cùng thực thể | Hợp nhất nhầm người hoặc sự kiện | Entity resolution với ngưỡng, xung đột và bước xác minh |
| Xóa bản ghi cha mà không remap khóa ngoại | Quan hệ cha–con bị gãy | Tạo bảng ánh xạ ID và cập nhật tham chiếu trước |
| Dùng tổng hợp thay cho dedup | Mất lịch sử và thứ tự sự kiện | Giữ bảng chi tiết, tạo bảng aggregate riêng |
| Không kiểm tra null trong khóa | Các dòng không định danh bị gộp sai hoặc bỏ sót | Đo missingness và có chính sách riêng |
| Chia train/test theo dòng khi cùng người có nhiều dòng | Rò rỉ thông tin giữa các tập | Chia theo nhóm phù hợp mục tiêu hoặc theo thời gian |
| Dùng dữ liệu tương lai để chọn bản ghi chuẩn | Đánh giá quá lạc quan | Snapshot theo thời điểm và tách event/update/ingestion time |
| Không lưu audit | Không thể giải thích dữ liệu đã mất hoặc bị gộp | Lưu ID nguồn, ID chuẩn, lý do và phiên bản quy tắc |

## 14. Bài tập thực hành và tự đối chiếu

### Bài tập 1 — Xác định grain và khóa

Một bảng điểm có các cột student_id, course_id, assessment_id, attempt_no, score, updated_at.

1. Nếu một dòng đại diện cho **một lần làm bài**, hãy đề xuất khóa ghép.
2. Hai dòng có cùng học viên, khóa học và bài đánh giá nhưng attempt_no khác nhau có phải duplicate không?
3. Nếu cùng khóa ghép nhưng score khác và updated_at khác, cần xác minh quy tắc nào trước khi giữ một dòng?

### Bài tập 2 — Phạm vi nhóm

Cho các dòng:

| record_no | cohort_id | student_id | event |
| --- | --- | --- | --- |
| 17 | C01 | S01 | open |
| 17 | C02 | S01 | open |
| 18 | C01 | S01 | submit |
| 18 | C01 | S01 | submit |

1. Nếu record_no chỉ duy nhất trong mỗi cohort, khóa ghép nào phù hợp?
2. Dòng nào là exact duplicate theo toàn bộ cột?
3. Vì sao không được xóa dòng thứ hai chỉ vì student_id giống nhau?

### Bài tập 3 — Quan hệ cha–con

Hai bản ghi đăng ký EN10 và EN99 được xác minh là cùng lần đăng ký của học viên S01 trong cohort C01. Các sự kiện E01 tham chiếu EN10, E02 tham chiếu EN99.

Hãy mô tả các bước hợp nhất sao cho cả hai sự kiện vẫn tham chiếu tới lần đăng ký chuẩn, và nêu một kiểm tra để phát hiện khóa ngoại mồ côi.

### Bài tập 4 — Chia tập theo nhóm

Một học viên có 30 phiên học; mục tiêu là đánh giá mô hình trên **học viên chưa từng xuất hiện trong train**. Vì sao random split từng dòng không phù hợp? Nên dùng group key nào và cần kiểm tra gì sau chia?

### Gợi ý tự đối chiếu

**Bài 1:** Khóa ứng viên phù hợp là (student_id, course_id, assessment_id, attempt_no) nếu mỗi lần thử được nhận diện trong phạm vi đó. Hai attempt_no khác nhau là hai lần làm bài khác nhau, cần giữ. Nếu cùng khóa nhưng điểm khác, phải xác minh updated_at là thời điểm cập nhật đáng tin hay chỉ là thời điểm nạp; đồng thời kiểm tra có quy tắc sửa điểm, chấm lại hoặc lưu phiên bản không.

**Bài 2:** Khóa ghép là (cohort_id, record_no) theo giả định đề bài. Dòng thứ tư là exact duplicate của dòng thứ ba theo toàn bộ các cột. Dòng ở C01 và C02 khác nhóm nên phải giữ cả hai; một học viên có thể tạo nhiều sự kiện hợp lệ.

**Bài 3:** Chọn ID chuẩn, ví dụ EN10; tạo mapping EN99 → EN10; cập nhật mọi khóa ngoại từ EN99 sang EN10; xác nhận cả E01 và E02 còn tồn tại và tham chiếu tới EN10; sau đó đánh dấu/hợp nhất bản ghi EN99 theo chính sách lưu trữ. Kiểm tra orphan bằng cách đối chiếu khóa ngoại của bảng sự kiện với tập ID đăng ký còn tồn tại, hoặc dùng ràng buộc foreign key trong cơ sở dữ liệu.

**Bài 4:** Random split theo dòng có thể đưa một số phiên của cùng học viên vào train và phiên khác vào test, khiến mô hình đã thấy đặc điểm cá nhân. Dùng student_id làm groups với GroupShuffleSplit/GroupKFold phù hợp mục tiêu; sau chia, kiểm tra giao giữa tập student ID của train và test phải rỗng. Nếu mục tiêu còn là dự đoán tương lai, cần xét thêm thứ tự thời gian.

## 15. Ghi nhớ

Trước khi xóa hoặc hợp nhất dữ liệu, hãy trả lời:

1. **Một dòng đại diện cho điều gì?** Xác định grain trước khi chọn khóa.
2. **Trùng theo nghĩa nào?** Exact duplicate, cùng khóa nhưng khác phiên bản, cùng thực thể hay lặp hợp lệ?
3. **Khóa duy nhất trong phạm vi nào?** Toàn hệ thống, theo nguồn, theo cohort hay theo thời gian?
4. **Giữ bản ghi nào và vì sao?** Quy tắc cần dựa trên version, thời gian nguồn, chất lượng hoặc xác minh nghiệp vụ, không phụ thuộc thứ tự dòng.
5. **Quan hệ nào phải bảo toàn?** Khóa ngoại, nhóm thành viên, lịch sử sự kiện và bảng liên kết.
6. **Dữ liệu sẽ được dùng để đánh giá mô hình ra sao?** Chia theo nhóm/thời gian đúng mục tiêu và ngăn một thực thể rò rỉ qua các tập.
7. **Có thể truy vết không?** Ghi lại dòng nguồn, bản ghi chuẩn, quyết định và lý do.

Khử trùng lặp đúng giúp dữ liệu phản ánh **đúng số thực thể và sự kiện**, còn giữ quan hệ theo nhóm giúp bảo toàn cấu trúc mà mô hình cần học. Mục tiêu không phải làm bảng ngắn nhất, mà là tạo dữ liệu **nhất quán, có thể giải thích, có thể tái lập và phù hợp với câu hỏi học máy thực tế**.
