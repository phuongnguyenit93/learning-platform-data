# Ẩn danh thay cho xóa trong trường hợp phù hợp

> **Chương:** Xóa và hủy dữ liệu  
> **Phạm vi:** Xác định khi nào và bằng cách nào có thể **biến đổi dữ liệu cá nhân thành dữ liệu không còn nhận diện được cá nhân** thay vì xóa hoàn toàn một phần kết quả xử lý; phân biệt ẩn danh thực sự với che giấu, giả danh, mã hóa hoặc tổng hợp chưa đủ an toàn. Nội dung gắn với Privacy by Design/Default, giới hạn mục đích, tối thiểu hóa, minh bạch, quyền của chủ thể, retention, sharing, đánh giá tác động quyền riêng tư và kiểm soát bản sao.
>
> **Giới hạn:** Đây là bài học kỹ thuật và quản trị, không phải ý kiến pháp lý cho một hệ thống cụ thể. **Đạt tiêu chuẩn “dữ liệu đã được ẩn danh” và việc được phép dùng ẩn danh thay thao tác xóa** phụ thuộc pháp luật, loại dữ liệu, người có khả năng liên kết, môi trường nhận và tình huống thực. Các ngưỡng k, epsilon, thời hạn hoặc tiêu chí trong ví dụ chỉ là **tham số minh họa**, không phải mức bảo vệ bắt buộc hoặc chứng nhận tuân thủ.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích bản chất của **ẩn danh hóa (anonymization)** và phân biệt với xóa (deletion), giả danh hóa (pseudonymization), masking, hashing, tokenization, encryption, aggregation và redaction.
2. Nhận biết ba dạng rủi ro: **singling out**, **linkability** và **inference**, cùng tấn công liên kết nguồn ngoài, dữ liệu nhóm nhỏ, khác biệt giữa nhiều báo cáo và sự thay đổi kỹ thuật theo thời gian.
3. Đánh giá khi nào một kết quả tổng hợp/ẩn danh có thể hỗ trợ mục đích hợp lệ **sau khi dữ liệu định danh nguồn hết cần thiết**, và khi nào phải xóa hoặc hạn chế thay vì “đổi nhãn thành anonymous”.
4. Thiết kế quy trình **source inventory → purpose/retention/legal review → threat model → transformation → re-identification assessment → approval → publication/use → ongoing monitoring**, bao gồm quyết định `REVIEW_REQUIRED` khi chưa đủ bằng chứng.
5. Hiểu những kỹ thuật như loại bỏ định danh, tổng quát hóa, suppression, k-anonymity, l-diversity, t-closeness, noise và differential privacy; nêu đúng **giới hạn** của từng cách.
6. Đánh giá dữ liệu có tính thời gian, địa điểm, hành vi, log, văn bản tự do, hình ảnh, embeddings và mô hình học máy, không chỉ bảng có cột email.
7. Thiết kế output data contract theo **mục đích, đối tượng nhận, nhóm thống kê, tần suất, thời hạn và khả năng ghép dữ liệu**; không tự công khai output vì đã loại cột tên.
8. Viết SQL PostgreSQL/Java 17/Spring Boot minh họa aggregate có giới hạn đóng góp, kiểm tra nhóm nhỏ, gate xuất bản và xử lý nguồn; biết những đoạn code nào **không tự bảo đảm ẩn danh**.
9. Xử lý bản sao, join keys, backup, search, CDC, warehouse, vendors và quyền của chủ thể; phân biệt việc tạo output ẩn danh với việc **xóa dữ liệu nguồn**.
10. Xây dựng kiểm thử, evidence, RACI, risk register và cơ chế rà soát lại khi có dữ liệu phụ, thuật toán, người nhận hoặc mục đích mới.

## 1. Tình huống mở đầu: “Bỏ email là ẩn danh rồi”

Một nền tảng học trực tuyến lưu:

```text
learner_id, email, course_id, start_time,
completed_at, quiz_score, city, device_id
```

Nhóm phân tích muốn giữ dữ liệu nhiều năm để tìm khóa học nào có tỷ lệ hoàn thành cao. Sau khi người học kết thúc tài khoản và dữ liệu gốc đến thời điểm phải disposition, nhóm đề xuất xóa cột `email`, rồi đưa bảng này vào data warehouse và giữ vô thời hạn.

Dữ liệu xuất có dạng:

```text
learner_id          course_id   completed_at         city     score
b7c9...             C-004       2026-08-17 07:31     Town-X   97
d3a2...             C-812       2026-08-19 02:19     Town-Y   62
```

Thực tế `learner_id` vẫn có thể liên kết với tài khoản, `completed_at` có thể đối chiếu sự kiện công khai, khóa học hiếm và địa điểm có thể khiến một người bị nhận ra. Nếu một lớp chỉ có một học viên, cả bảng không có email vẫn có thể cho phép suy ra điểm của người đó.

**Xóa một cột nhận diện trực tiếp không tự tạo dữ liệu ẩn danh.** Đó có thể chỉ là một mức **giả danh hóa hoặc giảm định danh**, vẫn phải áp dụng biện pháp bảo vệ dữ liệu cá nhân.

### 1.1. Một thiết kế thay thế có thể hợp lý hơn

Nếu nhu cầu là “đếm số người hoàn thành mỗi khóa trong từng tuần”, hãy cân nhắc:

1. Tính số học viên phân biệt ở nguồn, không xuất từng hồ sơ.
2. Bỏ email, ID bền vững, điểm cá nhân, timestamp chính xác khỏi **output**.
3. Xem nhóm quá nhỏ, nhiều truy vấn chồng lấp và khả năng suy ra cá nhân.
4. Đặt giới hạn người nhận, truy vấn, quyền và tần suất.
5. Đánh giá đầu ra còn có thể nhận diện trong bối cảnh nào.
6. Nếu thực sự đủ điều kiện để coi là dữ liệu không còn nhận diện theo luật và đánh giá, quản trị output cho mục đích thống kê.
7. **Xử lý dữ liệu nguồn theo retention và quyền riêng**; tạo được output tổng hợp không chứng minh source đã được xóa.

Trong một số trường hợp, rủi ro còn cao đến mức phải **không xuất bản** hoặc xóa kết quả chi tiết thay vì gọi nó “anonymous”.

## 2. Phân biệt sáu khái niệm dễ bị nhầm

| Cách làm | Điều gì xảy ra? | Có còn có thể là dữ liệu cá nhân? | Điều không nên kết luận |
| --- | --- | --- | --- |
| **Deletion** | Xóa dữ liệu khỏi nơi xử lý theo scope; bản sao được xử lý theo vòng đời | Có thể còn ở backup, downstream hoặc evidence | Một `DELETE` SQL xóa mọi byte ngay |
| **Anonymization thực sự** | Biến đổi để cá nhân không còn có thể được nhận diện bằng phương tiện hợp lý trong bối cảnh pháp lý liên quan | Nếu thật sự đạt ngưỡng áp dụng, output có thể không còn được xem là dữ liệu cá nhân | Chỉ cần tự gắn nhãn `anonymous=true` |
| **Pseudonymization** | Thay ID trực tiếp bằng mã, mapping hoặc kỹ thuật tương tự | Thường vẫn có thể liên kết hoặc nhận diện | UUID/hash là vô danh |
| **Masking/redaction** | Che bớt ký tự, trường hoặc vùng dữ liệu | Có thể vẫn nhận diện từ trường còn lại | `a***@domain` không thể nhận ra ai |
| **Encryption** | Biến dữ liệu thành ciphertext với cơ chế khóa | Khi còn khả năng giải mã hoặc liên kết, vẫn có thể là dữ liệu cá nhân | Có TLS/TDE là đã xóa/ẩn danh |
| **Aggregation** | Gộp nhiều bản ghi thành count/average/statistics | Nhóm nhỏ, truy vấn lặp, auxiliary data có thể làm lộ người | `GROUP BY` tự bảo đảm ẩn danh |

**Ẩn danh là thuộc tính của kết quả trong bối cảnh nhận diện, không chỉ là tên một thuật toán.**

### 2.1. Anonymization và pseudonymization khác nhau về khả năng đảo ngược

Nếu tổ chức giữ bảng:

```text
learner_id ↔ pseudo_id
```

thì `pseudo_id` chỉ là một bí danh. Nếu bảng mapping bị xóa nhưng hành vi, vị trí, timestamp hoặc dataset khác vẫn liên kết được, việc mất bảng mapping **chưa tự chứng minh** output đã vô danh.

Đánh giá phải xem **phương tiện có thể sử dụng một cách hợp lý** bởi các bên liên quan, không chỉ xem người phát triển hiện đang nhớ mật khẩu hay không.

### 2.2. Hash email không đủ để ẩn danh

```text
email: learner@example.test
SHA-256(email): a long deterministic string
```

Khi đầu vào từ tập email có thể đoán hoặc kiểm tra, kẻ có dữ liệu đối chiếu có thể hash lại và so sánh. Hash ổn định còn cho phép liên kết mọi sự kiện mang cùng mã.

Ngay cả hash có salt/key được bảo vệ cũng không tự xóa mối liên hệ do các trường khác hoặc metadata. Nó có thể là một biện pháp **giảm liên kết** trong threat model cụ thể, không phải bằng chứng universal anonymity.

### 2.3. Tính “không đảo ngược” cần hiểu đúng

Một phép biến đổi không thể giải ngược theo toán học **chưa chắc** làm mất khả năng suy ra người.

Ví dụ: Một giá trị `rare_disease=true` gắn với nhóm chỉ một người, dù xóa tên và ID, người biết thành viên nhóm vẫn có thể suy ra thông tin.

**Không thể đảo công thức** khác với **không thể nhận diện cá nhân bằng các phương tiện hợp lý**.

## 3. Ranh giới pháp lý và quản trị: khi nào được cân nhắc ẩn danh thay xóa?

Không có quy tắc chung rằng **mọi yêu cầu xóa** đều có thể được thay bằng ẩn danh hóa. Tổ chức cần xét:

- **Vì sao muốn giữ kết quả:** thống kê, chất lượng dịch vụ, nghiên cứu, chứng minh nghĩa vụ, vận hành hay một mục đích mới?
- **Dữ liệu cá nhân nguồn còn được dùng/giữ dựa trên điều kiện nào?** Việc tạo output không hợp thức hóa việc giữ dữ liệu gốc quá hạn.
- **Luật áp dụng và định nghĩa ẩn danh:** phương tiện nhận diện hợp lý, khả năng liên kết, mức bảo đảm và yêu cầu đối với kết quả.
- **Quyền của chủ thể:** xóa, rút đồng ý, hạn chế, phản đối hoặc các quyền khác có áp dụng? Đánh giá hậu quả ở từng giai đoạn.
- **Ngoại lệ phải giữ:** có nghĩa vụ lưu hồ sơ đúng scope không? Ẩn danh có làm mất nghĩa vụ chứng cứ không?
- **Dữ liệu nhạy cảm/trẻ em:** tác động có thể đặc biệt lớn, cần review sâu hơn.
- **Người nhận và mục đích sử dụng output:** output dùng nội bộ hay công khai, có thể ghép nguồn ngoài nào?
- **Khả năng chứng minh:** có kiểm thử, threat model, phân tích residual risk và phê duyệt thích hợp không?

### 3.1. Một nguyên tắc an toàn

> Nếu chưa chứng minh được kết quả đã đạt trạng thái không còn nhận diện được theo bối cảnh áp dụng, **tiếp tục coi nó là dữ liệu cá nhân** và giữ đầy đủ kiểm soát mục đích, truy cập, retention, chia sẻ và quyền tương ứng.

**Không lấy `anonymized_at` làm giấy phép dùng dữ liệu vô hạn** nếu còn mã bền vững, nhóm quá nhỏ hoặc khả năng liên kết.

### 3.2. GDPR và khung pháp luật tại Việt Nam

Trong khung GDPR, Recital 26 thường được tham chiếu khi đánh giá việc dữ liệu đã được ẩn danh đến mức không còn liên quan tới một cá nhân có thể nhận diện, xét các phương tiện có khả năng được sử dụng một cách hợp lý. Pseudonymized data không tự ra khỏi phạm vi bảo vệ.

Tại Việt Nam và các khu vực khác, **định nghĩa dữ liệu cá nhân, quyền, việc xóa/tiêu hủy hoặc ẩn danh và các điều kiện liên quan** cần được xem theo luật hiện hành áp dụng cho hoạt động. **Không chuyển máy móc một tiêu chí GDPR thành kết luận pháp lý ở Việt Nam**, cũng không tự tuyên bố một phương pháp kỹ thuật đủ để miễn nghĩa vụ theo văn bản khác.

Luôn đối chiếu **pháp luật có hiệu lực tại thời điểm xử lý, loại chủ thể, mục đích, dữ liệu và trách nhiệm các bên**. Bài học không đặt một mốc thời gian “xóa trong N ngày” hay “k≥N luôn được coi ẩn danh” cho mọi trường hợp.

### 3.3. Ba lựa chọn khi mục đích cá nhân đã kết thúc

| Lựa chọn | Khi nào xem xét | Điểm cần chứng minh |
| --- | --- | --- |
| **Xóa dữ liệu nguồn và bản sao trong phạm vi** | Không còn nhu cầu, không còn nghĩa vụ giữ hoặc quyền yêu cầu được áp dụng | Kế hoạch disposition và evidence toàn tuyến |
| **Ẩn danh hóa kết quả rồi xử lý/xóa nguồn theo policy** | Có mục đích thống kê hợp lệ và output có thể đạt tiêu chí không nhận diện | Re-identification assessment, pipeline, deletion source và downstream |
| **Giữ hạn chế dữ liệu cá nhân đúng phạm vi** | Có nghĩa vụ, quyền hoặc mục đích còn hiệu lực được xác minh | Căn cứ, scope, access, retention, review, không dùng tiếp ngoài purpose |

Có thể kết hợp, ví dụ giữ chứng từ theo nghĩa vụ ở khu vực hạn chế, xóa dữ liệu marketing hết hạn và xuất báo cáo aggregate đã đánh giá. **Không có một nút `DELETE_OR_ANONYMIZE_ALL` phù hợp cho mọi tập dữ liệu**.

## 4. Nhận diện là phổ: nhìn cả dữ liệu phụ và người có khả năng ghép

Một bản ghi không có tên vẫn có thể:

- Cho phép phân biệt một người với mọi người khác (**singling out**).
- Cho phép liên kết nhiều hoạt động của cùng người (**linkability**).
- Cho phép suy ra một thuộc tính chưa công khai (**inference**).
- Bị ghép với dữ liệu công khai về lớp, sự kiện, nghề nghiệp, thời gian.
- Được đối chiếu với thông tin trong tay vendor/đối tác hoặc nhân viên.
- Bị nhận diện qua những pattern hiếm, đặc biệt trong dữ liệu thời gian/vị trí.
- Bị “dò” qua nhiều truy vấn để tìm ra giá trị cá nhân.

### 4.1. Ví dụ nhóm nhỏ và dữ liệu ngoài

Một báo cáo ghi:

```text
Course A, Week 42, completed_count = 1,
average_score = 98
```

Nếu trang sự kiện công khai ghi “khóa A tuần 42 chỉ có học viên Minh đăng ký”, ai biết điều đó có thể suy ra điểm của Minh. Dữ liệu không có tên trong báo cáo **nhưng có thể nhận diện qua nguồn ngoài**.

### 4.2. Ba dạng tấn công cần thử

| Tấn công | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Singling out** | Có thể tách một cá nhân ra từ dữ liệu? | Một tổ hợp tuổi–vùng–khóa học chỉ xuất hiện một lần |
| **Linkability** | Có thể nối hai lần xuất hiện hay hai dataset? | UUID bền vững nối học tập, địa điểm, giao dịch |
| **Inference** | Có thể suy ra thông tin riêng của người? | Một nhóm nhỏ có kết quả sức khỏe giống nhau |

Cần đánh giá cả **record-level re-identification** và **group-level inference harms**, tùy khung pháp luật và yêu cầu bảo vệ.

### 4.3. Ai là kẻ có khả năng nhận diện?

Threat model có thể gồm:

- Người dùng thông thường biết thông tin về lớp/sự kiện.
- Người nhận báo cáo có database riêng.
- Data Analyst với nhiều dashboard chồng lấp.
- Nhân viên có quyền kết hợp dữ liệu nội bộ.
- Vendor/Subprocessor giữ mapping hoặc logs.
- Người tấn công có dữ liệu công khai hoặc từ sự cố khác.
- Người được chia sẻ output nhiều lần qua API.

Không nhất thiết giả định một đối tượng siêu năng lực biết mọi bí mật; nhưng cũng **không tự coi attacker không có dữ liệu phụ**. Ghi rõ assumptions và cập nhật theo thời gian.

## 5. Hai trục nguy cơ: khả năng nhận diện và tác động lên cá nhân

```mermaid
flowchart TD
    SOURCE[Dataset gốc chứa dữ liệu cá nhân] --> PURPOSE[Purpose & retention/rights/legal review]
    PURPOSE --> ALTERNATIVE{Có cần giữ output?}
    ALTERNATIVE -->|Không| DELETE[Xóa / hạn chế theo policy]
    ALTERNATIVE -->|Có| MIN[Giảm trường và độ chi tiết]
    MIN --> TRANSFORM[Biến đổi: gộp, suppression, noise...]
    TRANSFORM --> ATTACK[Re-identification & disclosure testing]
    ATTACK --> SAFE{Đủ bằng chứng phù hợp bối cảnh?}
    SAFE -->|Chưa| REDESIGN[Thiết kế lại / giảm chi tiết / không phát hành]
    REDESIGN --> MIN
    SAFE -->|Có theo review| APPROVE[Phê duyệt use case + audience + version]
    APPROVE --> OUTPUT[Output store có kiểm soát]
    OUTPUT --> RECHECK[Re-review trước chia sẻ mới hoặc nguồn ngoài đổi]
    SOURCE --> SCOPE[Source DSAR / retention disposition]
    SCOPE --> REPLICAS[Downstream, cache, backup, vendors]
    REPLICAS --> EVIDENCE[Bằng chứng và ngoại lệ]
    OUTPUT --> EVIDENCE
```

Quy trình có **hai đường song song**:

1. Đánh giá và tạo output ít nhận diện.
2. Xử lý dữ liệu nguồn và các bản sao theo retention, quyền và nghĩa vụ.

Không nối `APPROVE OUTPUT` trực tiếp tới `SOURCE DELETION COMPLETED` như thể hai việc là một.

### 5.1. Một output có nguy cơ thấp nội bộ có thể không an toàn để công khai

Khi phát hành nội bộ cho nhóm nhỏ có quyền, người nhận và khả năng kết hợp được kiểm soát hơn. Nếu đưa cùng output lên Internet, khả năng người xem có dữ liệu phụ và tái xuất bản tăng.

Không có chuyện “đã ẩn danh cho một audience nên luôn ẩn danh cho mọi audience”. **Mục đích, recipient và môi trường** là một phần của kết luận.

## 6. Cấu trúc một đánh giá ẩn danh hóa có thể kiểm toán

Một bản ghi cần trả lời:

1. **Dataset/source:** tên bảng, field, schema version, nơi lưu, data lineage.
2. **Nhóm chủ thể:** người học, trẻ em, nhân viên, người giám hộ và dữ liệu về người thứ ba.
3. **Mục đích nguồn và output:** hoạt động nào đang kết thúc, mục đích thống kê còn cần.
4. **Điều kiện pháp lý và quyền:** căn cứ, notice, retention, DSAR, ngoại lệ, processing roles.
5. **Proposed transformation:** loại bỏ, gộp, làm tròn, suppression, noise, key separation.
6. **Recipient/audience:** nội bộ, nhóm khách hàng, public, vendor, API, tải file.
7. **Auxiliary data:** nguồn bên nhận có thể kết hợp, thông tin công khai, các lần release trước.
8. **Attack scenarios:** singling out, linkage, inference, differencing, membership.
9. **Evaluation protocol:** môi trường, người test độc lập, tiêu chí, kết quả và hạn chế.
10. **Utility:** mức thông tin cần để đạt purpose, tác động của suppression/noise.
11. **Residual risk:** rủi ro còn lại và cách phản ứng nếu điều kiện đổi.
12. **Source disposition:** xóa, hạn chế, legal hold và bản sao, không gộp với output.
13. **Owner/approval/version:** người chịu trách nhiệm, ngày review, điều kiện hết hiệu lực.
14. **Monitoring/change triggers:** output mới, phạm vi công khai, dữ liệu phụ, thuật toán, vendor, luật.
15. **Evidence:** test results, truy vấn, code commit, policy version, audit được bảo vệ.

Một tài liệu chỉ ghi `method=remove_email`, `status=APPROVED` là **không đủ** để đánh giá khả năng nhận diện.

## 7. Kỹ thuật 1: loại bỏ định danh trực tiếp và giảm độ chi tiết

Những thao tác có ích ban đầu:

- Bỏ họ tên, email, số điện thoại, giấy tờ, địa chỉ chính xác, token.
- Bỏ ID bền vững hoặc mapping khi không cần; không phát pseudo ID chỉ để thuận tiện join.
- Làm tròn hoặc nhóm thời gian (giây → tuần/tháng) khi vẫn đạt mục đích.
- Làm thô địa điểm (GPS → vùng lớn) nếu thực sự đủ và an toàn.
- Gộp độ tuổi thành khoảng thích hợp thay giữ ngày sinh.
- Bỏ sự kiện hiếm hoặc những tổ hợp dễ nhận diện.
- Chỉ lấy những cột thật sự cần thiết cho báo cáo.
- Giới hạn thời gian và phạm vi thống kê thay lưu lịch sử cá nhân.

Tất cả chỉ là **ứng viên giảm rủi ro**; sau biến đổi vẫn cần đánh giá kết quả.

### 7.1. Ví dụ không đủ: xóa email, giữ ID và timestamp

```sql
-- Chưa phải anonymization:
SELECT learner_id, course_id, completed_at, quiz_score
FROM learning_completion;
```

`learner_id` tiếp tục là khóa liên kết, `completed_at` cụ thể có thể giúp nhận diện. Tên biến `export_anonymous_progress` không thay sự thật.

### 7.2. Ví dụ có khả năng giảm rủi ro: thống kê theo tuần

```sql
SELECT course_id,
       DATE_TRUNC('week', completed_at) AS week_bucket,
       COUNT(DISTINCT learner_id) AS completed_learners
FROM learning_completion
WHERE completed_at IS NOT NULL
GROUP BY course_id, DATE_TRUNC('week', completed_at);
```

Kết quả này **chưa được chứng minh ẩn danh** vì có thể có nhóm bằng 1, khóa học hiếm hoặc so sánh chồng lấp. Nó là bước đầu để đánh giá, không phải kết luận pháp lý.

### 7.3. Không giữ ID bền vững trong output nếu không cần

Một dashboard tổng hợp theo khóa/tuần không cần `learner_id`, `email_hash`, `device_fingerprint`. Để lại các trường đó làm tăng khả năng linkage và có thể làm mất mục tiêu anonymization.

## 8. Kỹ thuật 2: suppression và ngưỡng nhóm

**Suppression** nghĩa là không xuất những nhóm hoặc ô thống kê có nguy cơ cao, chẳng hạn nhóm có quá ít người.

Ví dụ một policy nội bộ **minh họa** không xuất nhóm có dưới 10 người đóng góp:

```sql
WITH one_contribution_per_learner AS (
    SELECT DISTINCT
           course_id,
           DATE_TRUNC('week', completed_at) AS week_bucket,
           learner_id
    FROM learning_completion
    WHERE completed_at IS NOT NULL
),
grouped AS (
    SELECT course_id,
           week_bucket,
           COUNT(*) AS contributor_count
    FROM one_contribution_per_learner
    GROUP BY course_id, week_bucket
)
SELECT course_id, week_bucket, contributor_count
FROM grouped
WHERE contributor_count >= 10;
```

**10 không phải ngưỡng luật hoặc mức bảo đảm ẩn danh.** Kể cả nhóm 10 người, một người biết 9 người khác hoặc có dataset phụ vẫn có thể suy ra người thứ 10; các báo cáo có ô bị ẩn cũng có thể bị suy luận bằng phép trừ.

### 8.1. Primary và complementary suppression

Giả sử báo cáo cho biết:

```text
Tổng số người: 100
Nhóm A: 95
Nhóm B: không công bố (< 10)
```

Người đọc có thể suy ra **B = 5** bằng phép trừ. Chỉ ẩn ô B là chưa đủ; có thể cần **complementary suppression** hoặc thiết kế khác.

### 8.2. Ngưỡng theo contributor, không chỉ event

Nếu một người tạo 100 event và người khác chỉ một, `COUNT(*)=101` không có nghĩa có 101 người độc lập. Với mục tiêu giới hạn nhóm nhỏ, phải xem **số chủ thể đóng góp phân biệt**, khả năng một người tạo nhiều dòng và phương pháp thống kê.

### 8.3. Không phát hành nhiều breakdown để “bù” suppress

Một dashboard có thể suppress ô nhỏ trong báo cáo theo tuổi nhưng cho phép lọc theo khu vực, khóa, ngày, giới tính và thiết bị. Kết hợp các filter có thể tạo nhóm bằng 1.

Cần kiểm soát **toàn bộ query surface**, không chỉ một SELECT đã được test.

## 9. Kỹ thuật 3: k-anonymity và giới hạn

**k-anonymity** ở mức trực giác yêu cầu mỗi tổ hợp giá trị của các **quasi-identifiers** được chọn xuất hiện ở ít nhất `k` bản ghi trong dữ liệu phát hành.

Ví dụ quasi-identifiers:

```text
age_band + city_region + enrollment_month + course_type
```

Để đạt ngưỡng minh họa `k=5`, hệ thống có thể nhóm tuổi, tăng độ rộng vùng và gộp các tháng hiếm. Nhưng cần hiểu:

1. Lựa chọn quasi-identifiers có thể **thiếu** biến vẫn liên kết được.
2. Bản ghi có thể có những thông tin nhạy cảm **giống nhau** trong cả nhóm.
3. Người tấn công có thể có dữ liệu phụ làm giảm tập ứng viên.
4. Nhiều lần phát hành có thể ghép lại để nhận diện.
5. Nếu `k=5` chỉ tính theo dòng và một người có nhiều dòng, mức bảo vệ bị hiểu sai.
6. Dữ liệu hành vi, vị trí, thời gian rất nhiều chiều khó thỏa k-anonymity mà vẫn hữu ích.
7. Thành công theo tiêu chí k không đồng nghĩa **đạt định nghĩa ẩn danh theo pháp luật**.

### 9.1. Homogeneity attack

Một nhóm 10 người không phân biệt được bằng quasi-identifiers, nhưng **cả 10 có cùng giá trị nhạy cảm**. Kẻ biết một người nằm trong nhóm có thể suy ra giá trị đó dù không xác định chính xác dòng nào.

### 9.2. Background-knowledge attack

Người ngoài biết người học đang tham gia một lớp rất hiếm và sống ở vùng nhỏ. Hai dữ kiện đó có thể đủ để khoanh một bản ghi dù output đã gộp tuổi thành khoảng.

### 9.3. Những công cụ liên quan

- **l-diversity:** nhằm yêu cầu nhóm có sự đa dạng nhất định về giá trị nhạy cảm; vẫn có giới hạn với phân bố lệch hoặc giá trị tương đồng.
- **t-closeness:** xem mức khác biệt phân bố thuộc tính nhạy cảm trong nhóm so với tổng thể; vẫn không tự giải quyết tấn công đa lần, auxiliary data, mục đích hay luật.
- **Generalization:** giảm độ chi tiết.
- **Suppression:** loại bỏ hàng/ô/tổ hợp có rủi ro.
- **Microaggregation:** gộp nhóm và đại diện bằng giá trị tóm tắt, cần đánh giá tính tiện ích và rủi ro.

Không chọn một kỹ thuật chỉ vì “đã có thư viện”. Mỗi kỹ thuật đáp ứng một threat model nhất định và cần **test trên dataset/purpose/audience cụ thể**.

## 10. Kỹ thuật 4: differential privacy và cách hiểu đúng

**Differential privacy (DP)** là một khung bảo đảm toán học về sự thay đổi phân phối kết quả khi dữ liệu của một cá nhân được thêm/bớt theo một quan hệ lân cận đã định nghĩa. Nó thường được dùng cho **các thống kê hoặc cơ chế phát hành có kiểm soát**, không tự biến mọi bảng dữ liệu gốc thành anonymous.

Các thành phần cần xác định:

- **Unit of privacy:** một event, một record hay **một người**?
- **Neighboring datasets:** khác nhau thế nào? Thêm/bớt toàn bộ đóng góp một người hay chỉ một dòng?
- **Sensitivity:** một người có thể làm thay đổi thống kê bao nhiêu?
- **Contribution bounding:** một người có thể đóng góp bao nhiêu lần?
- **Mechanism:** Laplace, Gaussian hoặc cơ chế được phân tích phù hợp.
- **Privacy parameters:** `ε` (epsilon), `δ` (delta) khi áp dụng và ý nghĩa theo cơ chế.
- **Composition/privacy budget:** nhiều truy vấn/release tiêu hao mức bảo vệ ra sao?
- **Trusted computation boundary:** ai thấy dữ liệu gốc trước khi thêm noise?
- **Disclosure channel:** chỉ output đã áp dụng DP hay có cả debug logs, raw exports?
- **Utility/privacy trade-off:** kết quả còn đủ hữu ích, sai số được hiểu và công bố đúng không?

### 10.1. Kết quả DP không xóa dữ liệu nguồn

Ngay cả khi endpoint công bố count có DP tốt, server vẫn có thể giữ full bảng nguồn, backup, event logs và training data. Phải có **retention policy và deletion/rights workflow riêng cho source**.

### 10.2. “Cộng noise ngẫu nhiên” không đủ để tuyên bố DP

Một phép:

```text
released_count = raw_count + randomNoise()
```

không tự có bảo đảm DP. Cần xác định **cơ chế được phân tích**, sensitivity, contribution bound, randomness, tham số, query budget và tính đúng đắn của implementation.

### 10.3. Differential privacy không có nghĩa rủi ro bằng 0

DP giới hạn mức thông tin mà output tiết lộ về đóng góp cá nhân theo mô hình đã định, nhưng không:

- Xóa thông tin trong hệ thống nguồn.
- Miễn một hoạt động khỏi nghĩa vụ luật chỉ bằng tham số epsilon.
- Bảo đảm thống kê không chứa thông tin suy luận về một nhóm.
- Xử lý việc vendor dùng raw records cho purpose mới.
- Ngăn một API debug hoặc endpoint khác trả raw data.
- Bảo đảm chất lượng thống kê nếu noise không được thiết kế phù hợp.

**Không có một giá trị `ε` “chuẩn toàn ngành” cho mọi trường hợp.** Các tham số cần được đội có chuyên môn thống kê/privacy review trong bối cảnh số lượng người, số lần release, độ nhạy và harm.

## 11. Synthetic data và mô hình học máy: không mặc định là ẩn danh

**Synthetic data** là dữ liệu được tạo theo quy trình mô phỏng/học phân phối. Nó có thể hữu ích khi thử phần mềm hoặc phân tích, nhưng không tự chứng minh đã ẩn danh:

- Mô hình sinh có thể **memorize** bản ghi hiếm.
- Output có thể tái tạo chuỗi văn bản, ảnh hoặc đặc trưng cụ thể.
- Membership inference có thể suy đoán một người có trong training set.
- Model inversion hoặc extraction có thể làm lộ thông tin.
- Metadata, prompt logs, labels và embeddings có thể liên kết danh tính.
- Dùng dữ liệu nguồn để huấn luyện synthetic generator vẫn là xử lý cần mục đích, điều kiện và retention.
- Model, checkpoints, datasets, backups có vòng đời riêng.

### 11.1. Ba lớp cần đánh giá với AI

| Lớp | Câu hỏi | Rủi ro |
| --- | --- | --- |
| **Training/input data** | Có dữ liệu cá nhân nào dùng để huấn luyện? | Purpose, consent khi cần, retention, vendor |
| **Model artifact** | Mô hình có ghi nhớ hoặc tiết lộ cá nhân? | Extraction, membership, inversion |
| **Output/synthetic data** | Người nhận có suy ra người thật hay ghép dữ liệu? | Reidentification, quá chi tiết, dùng tiếp |

Không khẳng định “đã xóa training data thì model hoàn toàn không chứa thông tin về nó” hoặc “chỉ cần machine unlearning là đã xóa mọi dấu vết”. Việc chứng minh xóa ảnh hưởng từ mô hình phụ thuộc kiến trúc và bài toán; cần nghiên cứu, kiểm chứng và quản trị riêng.

## 12. Dữ liệu phi cấu trúc: log, ảnh, âm thanh, văn bản, vectors

Một phép `DROP COLUMN email` không xử lý:

- Email nằm trong `support_note`.
- Tên/địa chỉ xuất hiện trong ảnh chụp màn hình hoặc PDF.
- Thông tin vị trí trong metadata ảnh (EXIF).
- Giọng nói và nội dung trong recording.
- Token và địa chỉ IP trong log.
- Nội dung riêng tư trong prompt/response AI.
- Dấu nhận diện trong embedding hoặc vector database.
- Văn bản có chi tiết hiếm dù các tên đã được thay.

### 12.1. Redaction cần kiểm tra ngữ nghĩa

Một công cụ NER có thể tìm tên, số điện thoại nhưng bỏ sót:

> “Tôi là người duy nhất học khóa X vào đêm 12/8 tại cơ sở Y.”

Ngay cả khi không có tên, tổ hợp thông tin hiếm có thể cho phép nhận diện.

Redaction cần test theo domain, ngôn ngữ, loại văn bản, dataset và threat model, không chỉ unit test regex.

### 12.2. Hình ảnh, audio và video

Làm mờ mặt hoặc làm biến dạng giọng nói có thể giảm nhận diện, nhưng:

- Trang phục, địa điểm, sự kiện và người đi cùng có thể giúp nhận ra.
- Metadata hoặc phiên bản gốc còn trong object storage.
- Thumbnail, CDN, cache và backup có bản sao.
- Model embedding/face recognition hoặc speaker fingerprint còn lưu.
- Bản export đã được chia sẻ ra ngoài khó thu hồi.

Trong một số tình huống, **không giữ hoặc không công bố media** an toàn hơn cố ẩn danh.

## 13. Thời gian và địa điểm: dữ liệu nhiều chiều rất dễ liên kết

Dữ liệu di chuyển, hành trình nhấp chuột hoặc thời điểm học có nhiều điểm đặc trưng. Dù thay tên bằng `anon_user_001`, pattern có thể duy nhất.

### 13.1. Ví dụ

```text
pseudo_id, lesson_id, event_time, geohash
A1, lesson-7, 2026-09-09T01:02:04Z, ...
A1, lesson-9, 2026-09-09T01:07:11Z, ...
```

Dữ liệu từ lịch học công khai hoặc vị trí nơi làm việc có thể nối với những timestamp cụ thể. Chuyển timestamp sang ngày/tuần và vị trí sang vùng lớn **có thể** giảm rủi ro; vẫn phải kiểm tra nhóm hiếm, số lần release và khả năng liên kết.

### 13.2. Không giữ chuỗi định danh chỉ để nối sự kiện nhiều năm

Nếu mục đích là số lượt hoàn thành theo tuần, không nên giữ `pseudo_id` bền vững trong tập xuất để dễ join về sau. Khả năng join dài hạn chính là một nguồn **privacy risk**.

### 13.3. Độ chi tiết và utility

Giảm dữ liệu quá mức có thể khiến báo cáo không còn hữu ích. Phải ghi rõ **mục đích**, tiêu chí chất lượng thống kê và giới hạn rủi ro, thay vì cố biến mọi tập dữ liệu thành “anonymous” bằng một ngưỡng cứng mà không kiểm tra.

## 14. Khi nào lựa chọn ẩn danh hóa có thể phù hợp?

| Tình huống | Phương án có thể xem | Điều kiện cần |
| --- | --- | --- |
| Báo cáo tổng hoàn thành theo khóa sau khi các hồ sơ chi tiết hết hạn | Aggregate đã đánh giá, xóa nguồn theo policy | Không suy ra cá nhân từ nhóm nhỏ/báo cáo chồng lấp |
| Thống kê xu hướng sản phẩm dài hạn | Series đã giảm chi tiết/đánh giá | Không còn ID/pattern liên kết và query surface được kiểm soát |
| Phân tích năng lực hạ tầng | Metrics không gắn user hoặc đã được đánh giá | Không giữ IP, device ID hoặc log thô không cần |
| Dữ liệu thử nghiệm | Dữ liệu giả lập hoặc synthetic đã kiểm tra | Không sao chép/memorize trường hợp thật |
| Công bố nghiên cứu | Output an toàn theo đánh giá chuyên sâu | Đạo đức, luật, disclosure testing và giới hạn audience |
| Đánh giá hiệu quả học theo nhóm | Kết quả aggregate có suppression/noise phù hợp | Không tiết lộ điểm cá nhân của nhóm nhỏ |
| Chứng từ cần lưu theo nghĩa vụ | Có thể giữ hạn chế dữ liệu cần, không nhất thiết thay xóa bằng ẩn danh | Không phá hủy chứng cứ phải lưu hoặc dùng cho purpose khác |
| Yêu cầu xóa tất cả dữ liệu cá nhân, không còn căn cứ giữ | Xóa hoặc xử lý theo quyền/ngoại lệ đã xác minh | Không tự giữ hồ sơ giả danh dưới nhãn anonymous |
| Hồ sơ sức khỏe, trẻ em hoặc hành vi hiếm | Có thể nên không phát hành dữ liệu chi tiết | Đánh giá harm và khả năng nhận diện đặc biệt nghiêm |
| Dataset dùng để training AI | Cần phương án và đánh giá riêng cho data/model | Không coi embeddings hoặc weights là đã anonymized |

**Một quyết định đúng có thể là “không thể ẩn danh đủ an toàn cho mục đích dự kiến, cần xóa hoặc không phát hành”**. Đó là kết quả đánh giá có giá trị, không phải thất bại của kỹ thuật.
## 15. Case study đầy đủ: báo cáo hoàn thành khóa học sau khi dữ liệu chi tiết hết hạn

**Bối cảnh:** Một nền tảng muốn tiếp tục biết **xu hướng hoàn thành khóa học theo tuần** để cải thiện nội dung. Hệ thống gốc có email, ID học viên, bài làm, điểm, các event và thời điểm. Thời hạn lưu từng hồ sơ cá nhân được quản trị theo mục đích; nhóm báo cáo muốn giữ kết quả tổng hợp lâu hơn khi được phép.

### 15.1. Phân rã câu hỏi

| Câu hỏi | Phân tích cần thực hiện |
| --- | --- |
| Mục đích output? | Đếm số người hoàn thành một khóa theo tuần, không xếp hạng cá nhân |
| Có cần email? | Không, nếu chỉ đếm và không liên hệ người học |
| Có cần ID người học? | Có thể cần **tạm trong vùng tính toán được bảo vệ** để đếm người phân biệt; không cần trong output |
| Có cần điểm và timestamp chính xác? | Không nếu mục tiêu chỉ là completed count theo tuần |
| Nhóm nhỏ thì sao? | Không phát hành nếu chưa xử lý nguy cơ |
| Dữ liệu nguồn đã hết hạn? | Không giữ lâu chỉ để chờ tạo aggregate; xử lý theo policy/quyền |
| Bên nhận? | BI nội bộ hoặc bên ngoài; mỗi audience làm đổi threat model |
| Có được công khai? | Chỉ khi review đúng **artifact cụ thể** và khả năng đối chiếu |
| Bằng chứng? | Query/schema version, test, risk assessment, duyệt release, source disposition |
| Có output từ nhiều lần release? | Phải đánh giá phép trừ và thông tin tích lũy |

### 15.2. Data flow đề xuất

```mermaid
flowchart TD
    SOURCE[(Learning completion source / PII)] --> GATE[Purpose, retention, rights gate]
    GATE -->|Không đủ điều kiện xử lý| HOLD[Không tạo báo cáo mới]
    GATE -->|Đủ điều kiện| QUERY[Scoped aggregate trong vùng an toàn]
    QUERY --> BOUND[Đếm đóng góp theo người, không xuất ID]
    BOUND --> SMALL[Small-group / differencing review]
    SMALL -->|Rủi ro chưa xử lý| NO[Không công bố / thiết kế lại]
    SMALL -->|Đủ bằng chứng| ARTIFACT[Immutable aggregate artifact]
    ARTIFACT --> REVIEW[Privacy risk review / approval theo digest]
    REVIEW -->|Không đủ| NO
    REVIEW -->|Phê duyệt có phạm vi| RELEASE[Approved recipient / report]
    SOURCE --> RETENTION[Retention & deletion workflow]
    RETENTION --> COPY[Replica / cache / warehouse / backup]
    COPY --> VERIFY[Disposition evidence]
    RELEASE --> RECHECK[Theo dõi disclosure và tái nhận diện]
    RECHECK --> REVIEW
```

**Điểm tinh tế:** Pipeline có thể cần dùng dữ liệu cá nhân trong giai đoạn tính toán; giai đoạn đó vẫn phải được phép theo mục đích/điều kiện áp dụng. Output không định danh không cho quyền xử lý source vô thời hạn.

### 15.3. PostgreSQL: bảng đầu vào giả định

```sql
CREATE TABLE learning_completion (
    tenant_id UUID NOT NULL,
    learner_id UUID NOT NULL,
    course_id UUID NOT NULL,
    completed_at TIMESTAMPTZ NOT NULL,
    attempt_id UUID NOT NULL,
    PRIMARY KEY (tenant_id, attempt_id)
);

CREATE INDEX learning_completion_weekly_idx
ON learning_completion (tenant_id, course_id, completed_at);
```

Đây là schema rút gọn; trong production cần thêm **object/tenant authorization, retention metadata, constraints và quyền truy cập**. `learner_id` vẫn là dữ liệu có khả năng nhận diện và không nên lọt vào artifact.

### 15.4. SQL: giới hạn một đóng góp của người theo từng nhóm

Ví dụ một report cho đúng tenant được xác thực và một khoảng thời gian đã duyệt:

```sql
WITH one_row_per_person_per_group AS (
    SELECT DISTINCT
        tenant_id,
        course_id,
        DATE_TRUNC('week', completed_at) AS week_bucket,
        learner_id
    FROM learning_completion
    WHERE tenant_id = :trusted_tenant
      AND completed_at >= :authorized_window_start
      AND completed_at <  :authorized_window_end
),
weekly_counts AS (
    SELECT
        tenant_id,
        course_id,
        week_bucket,
        COUNT(*) AS distinct_learners
    FROM one_row_per_person_per_group
    GROUP BY tenant_id, course_id, week_bucket
)
SELECT course_id, week_bucket, distinct_learners
FROM weekly_counts
WHERE distinct_learners >= :illustrative_threshold;
```

Giải thích:

- `DISTINCT` ở bước đầu hạn chế một người đóng góp **một lần trong mỗi cặp course/week**, không mặc định một người chỉ xuất hiện một nhóm trong toàn kỳ. Nếu cần bảo vệ theo **một người xuyên nhiều nhóm**, còn phải giới hạn tổng số nhóm và release.
- `:trusted_tenant`, khoảng thời gian và threshold lấy từ nguồn chính sách/server, không chấp nhận client tự chọn để tránh dò nhóm.
- `COUNT(*)` tại bước hai đếm **người phân biệt trong nhóm** do CTE đã loại trùng.
- SQL không xuất `learner_id`, nhưng đầu vào/CTE vẫn xử lý dữ liệu cá nhân.
- `>= :illustrative_threshold` là **suppression đơn giản**, không giải quyết complementary disclosure, differencing hoặc mọi reidentification.
- Output vẫn có thể chứa `course_id` và `week_bucket` làm lộ tình trạng của lớp ít người nếu có dữ liệu phụ.
- Có thể cần aggregation ở mức rộng hơn, suppression bổ sung hoặc một cơ chế khác đã được đánh giá.

### 15.5. Artifact đầu ra có dữ liệu tối thiểu

```json
{
  "artifactReference": "weekly-course-report-v12",
  "courseReference": "course-category-ref",
  "weekBucket": "2026-W47",
  "distinctLearners": 148,
  "aggregationPolicyVersion": "weekly-v3"
}
```

JSON là **ví dụ cấu trúc**, không tuyên bố dữ liệu đã hoàn toàn vô danh. Nếu `courseReference` trỏ công khai tới một lớp chỉ có một người hoặc người nhận có dữ liệu phụ, risk vẫn tồn tại. `artifactReference` và `aggregationPolicyVersion` cần được quản trị; đừng dùng định danh người học trong các metadata này.

### 15.6. Quan trọng: không thể tự biến source deletion thành một bước phụ

Nếu luật hoặc quyền yêu cầu disposition những bản ghi nguồn, việc báo cáo aggregate đã hoàn thành **không thay**:

- Xóa/hạn chế raw `learning_completion` đúng bản ghi và điều kiện.
- Làm sạch dữ liệu trong cache, search, history, CDC, ETL và warehouse.
- Theo dõi provider/subprocessor đã nhận bản sao nếu có.
- Quản lý bản backup theo vòng đời và ngăn restore tái kích hoạt dữ liệu đã xóa.
- Giữ bằng chứng tối thiểu về quá trình disposition.
- Phân biệt những phần phải giữ theo nghĩa vụ đã xác minh.

**Một artifact có thể được giữ theo mục đích khác chỉ nếu thực sự đạt trạng thái pháp lý/kỹ thuật được đánh giá và hoạt động tạo/dùng nó được phép.**

## 16. Đối chiếu nhiều release: tấn công bằng phép trừ

Một báo cáo chỉ có tổng số theo tuần có thể trông an toàn. Nhưng nếu hệ thống trả:

```text
Report 1: 20 học viên đã hoàn thành trước ngày 10
Report 2: 21 học viên đã hoàn thành trước ngày 11
```

và công khai biết ngày 11 chỉ có một người học làm bài, người đọc có thể suy ra trạng thái hoàn thành của người đó.

### 16.1. Những nguồn differencing

- `count(all)` trừ `count(group)`.
- Báo cáo trước và sau khi một người tham gia/rút lui.
- Filter `course`, `city`, `time` tạo một tập con bằng một người.
- Bản dashboard và bản CSV cung cấp các groupings khác nhau.
- API cho phép điều chỉnh tùy ý `from`, `to` tới mức một phút.
- Nhiều báo cáo chung tổng số nhưng chia nhóm chi tiết khác.
- Dữ liệu aggregate được kết hợp với thống kê của một bên thứ ba.

### 16.2. Kiểm soát cần thiết

1. Xác định **các bề mặt công bố**: API, dashboard, PDF, CSV, partner exports.
2. Duy trì danh mục release và audience, không đánh giá từng file rời rạc.
3. Hạn số lượng dimension/filter và độ hạt thời gian theo purpose.
4. Hạn truy vấn chồng lấp, cân nhắc query budget và thiết kế thống kê an toàn.
5. Tránh công khai tổng và các thành phần khiến ô bị suppress suy ra dễ dàng.
6. Đánh giá phiên bản **trước/sau** khi dữ liệu thay đổi.
7. Không dùng rate limit như kiểm soát ẩn danh duy nhất: người xem có thể lưu kết quả và kết hợp lâu dài.
8. Với DP, kiểm tra composition budget và cách định nghĩa người đóng góp.
9. Thử tấn công tái nhận diện bằng dữ liệu ngoài và phân tích các báo cáo đã công bố.
10. Khi không thể giảm đủ rủi ro, **không phát hành** mức chi tiết đó.

### 16.3. “Chỉ người nội bộ xem” vẫn phải có access control

Phân tích nội bộ có thể phù hợp trong một tập người nhận nhỏ, nhưng người quản trị hoặc analyst có thể ghép với database khác. **Ẩn danh không thay RBAC, ABAC, least privilege, audit, retention và hạn mục đích**, nhất là khi đánh giá chưa xác nhận dữ liệu không còn nhận diện.

## 17. Tiêu chí phê duyệt một artifact: không chỉ phương pháp biến đổi

Không nên có chính sách:

```text
if (removedEmail) releaseToEveryone();
```

Một artifact cần metadata:

| Nhóm metadata | Ví dụ |
| --- | --- |
| `source_dataset_version` | Version tập dữ liệu nguồn và schema |
| `processing_purpose` | Lý do tạo aggregate |
| `transformation_version` | Query/code + tham số |
| `output_artifact_digest` | Dấu toàn vẹn nội dung đã được review |
| `risk_review_ref` | Threat model và kết quả test |
| `legal_review_ref` | Đánh giá nghĩa vụ theo luật áp dụng |
| `approved_audience` | Nhóm được phép nhận hoặc public nếu đã xem xét |
| `allowed_operation` | Xem, tải, chia sẻ API, công bố |
| `approved_content_type` | Chỉ đúng dạng artifact được review |
| `release_window` | Khoảng thời gian và thời hạn cần review lại |
| `reidentification_assumptions` | Nguồn ngoài, kỹ thuật, người nhận được giả định |
| `source_disposition_ref` | Quy trình riêng của dữ liệu nguồn |
| `approval_owner` | Người quyết định theo thẩm quyền |
| `change_triggers` | Schema, audience, dimensions, auxiliary data, policy, luật |

### 17.1. Phê duyệt theo digest là một lớp kiểm soát, không phải chứng minh ẩn danh

Nếu một artifact được review và có hash nội dung, hệ thống có thể ngăn **nội dung khác** tự lấy approval cũ. Nhưng:

- Hash chỉ chứng minh **nội dung chưa đổi** theo cách tính đã chọn.
- Nó không chứng minh dữ liệu đã mất khả năng nhận diện.
- Nếu recipient hoặc nguồn dữ liệu phụ thay đổi, **cùng artifact cũ** vẫn có thể trở nên rủi ro hơn.
- Một báo cáo chỉ khác thời gian chạy có thể tạo tác động khác.
- Cần nguồn policy tin cậy, authority, version, expiry và cơ chế revoke.

**Phê duyệt artifact phải gắn với use case và audience, không chỉ với bytes.**

## 18. Dữ liệu trung gian: thời điểm rủi ro thường cao nhất

Trước khi tạo kết quả aggregate, pipeline có thể xử lý:

- Các bản ghi gốc có ID/email.
- Tập join chứa thuộc tính mới suy luận được.
- File tạm `/tmp/report.csv`.
- Staging table phục vụ group-by.
- In-memory cache hoặc notebook.
- Logs có SQL parameters.
- Container snapshots và crash dumps.
- Tracing và error reports.
- Checkpoint của ETL.
- File do nhân viên gửi cho vendor để “đánh giá anonymization”.

Chính các bản dữ liệu trung gian này có thể bị sao chép ra ngoài dù output cuối không có tên.

### 18.1. Nguyên tắc xử lý tạm thời

- Đặt transform trong môi trường có identity, network và quyền được quản trị.
- Tránh full export ra workstation hoặc vendor nếu có thể tính tại nguồn.
- Chỉ tải những cột/record cần cho thuật toán.
- Giảm thời gian sống của staging và file tạm.
- Dùng encryption và key management phù hợp nếu có dữ liệu lưu tạm.
- Không log row-level payload hoặc key mapping.
- Tách tài khoản chạy pipeline khỏi tài khoản duyệt kết quả.
- Bảo đảm fail/rollback không để lại các file không owner.
- Quản trị backup/snapshot của staging theo vòng đời riêng.
- Kiểm thử quyền data lineage qua CDC, warehouse và analytics.
- Xác minh **dữ liệu nguồn không bị giữ quá hạn** chỉ vì pipeline bị lỗi.

### 18.2. Bảng mapping và salt/secret

Nếu dùng tokenization/pseudonymization trong giai đoạn xử lý, mapping table hoặc secret có thể là **dữ liệu đặc biệt quan trọng** cho reidentification.

Cần xác định:

- Có thật sự cần mapping không?
- Ai có quyền tạo/đọc/đổi mapping?
- Có TTL/retention riêng và purpose đúng không?
- Dữ liệu có bị backfill từ backup sau khi mapping xóa?
- Có đủ biện pháp bảo vệ secret, rotation, audit và access?
- Khi mapping hết tồn tại, còn các đường liên kết khác không?

**Xóa bảng mapping không phải chứng nhận rằng mọi bản dữ liệu đã vô danh.**

## 19. Xóa source và các bản sao: quy trình song song với anonymization

Ví dụ một luồng:

```text
1. Source Data Retention Reviewer xác định dữ liệu đến hạn.
2. Nếu cần output thống kê hợp lệ, tạo/đánh giá output trong thời hạn xử lý được phép.
3. Đóng băng artifact đã review; không cho sửa nội dung sau approval.
4. Ghi decision source-disposition riêng theo dataset và quyền.
5. Xóa/hạn chế raw data trong operational DB theo policy.
6. Propagate đến cache, search, warehouse, SDK/event copies, vendor.
7. Quản lý backup/snapshot và quy trình restore reconciliation.
8. Theo dõi status và evidence; không báo completed khi mới enqueue.
9. Review output khi người nhận, dữ liệu ngoài hoặc mục đích thay đổi.
```

### 19.1. Không đảo thứ tự để “chạy một lần cho tiện”

Nếu dữ liệu nguồn đã đến hạn phải xóa, đừng cố trì hoãn xóa vô hạn vì bộ phận thống kê chưa chạy xong. Ngược lại, nếu một hồ sơ phải lưu theo nghĩa vụ, đừng xóa bất cẩn chỉ để có một aggregate đẹp.

Lập lịch, thời hạn và ngoại lệ cần được **duyệt trước**, không để operator tự chọn lúc chạy job.

### 19.2. Outbox cho cleanup downstream

```mermaid
sequenceDiagram
    participant P as Retention/Privacy Workflow
    participant DB as Database nguồn
    participant OB as Transactional Outbox
    participant DW as Warehouse / Search
    participant V as Recipient / Vendor
    participant A as Disposition Audit
    P->>DB: Kiểm tra purpose, expiry, rights, hold
    DB->>DB: Xóa hoặc hạn chế theo scope
    DB->>OB: Ghi cleanup event cùng transaction
    OB-->>A: Ghi logical deletion committed
    OB->>DW: Propagate remove/restrict (idempotent)
    DW-->>A: Success/failure/evidence
    OB->>V: Yêu cầu xử lý bản sao đúng phạm vi
    V-->>A: ACK / action evidence / exception
    A->>P: Verified / partial / pending
```

Outbox giúp giảm nguy cơ source commit nhưng downstream không nhận lệnh; nó **không làm việc xóa ở vendor trở thành atomic** với transaction database. Cần retry, idempotency, ordering, DLQ, versioned tombstone và trạng thái kiểm chứng.

### 19.3. Backup và restore

Một backup cũ có thể chứa toàn bộ dữ liệu nguồn chưa được biến đổi. Khi restore:

1. Cách ly các luồng outbound trong quá trình reconciliation khi cần.
2. Áp lại quyết định xóa, hạn chế, rút lựa chọn và policy phiên bản mới nhất.
3. Kiểm tra nguồn raw còn được phép giữ hay cần disposition lại.
4. Kiểm tra artifact công bố có đúng bản đã review, không tạo lại chi tiết hơn.
5. Ngăn job ETL/AI huấn luyện lại bằng dữ liệu đã hết hạn.
6. Đối soát cache, search, warehouse và recipient.
7. Chỉ mở dịch vụ trở lại sau kiểm chứng phạm vi quan trọng.

**Tạo được một báo cáo ẩn danh không xóa dữ liệu trong WAL, snapshot hoặc bản sao vật lý**, và restore có thể làm sống lại các nhánh dữ liệu đã được xóa logic.

## 20. YAML minh họa: một đề xuất ẩn danh hóa chưa được phê duyệt

```yaml
anonymization_activity_id: weekly-learning-completion-v1
status: DRAFT
source:
  data_owner: learning-data-owner
  system: operational-learning-db
  dataset: learning_completion
  source_schema_version: pending
  personal_data_categories:
    - learner_identifier
    - course_completion_timestamps
  source_purpose: deliver_and_track_learning_progress
  source_retention_policy_ref: PENDING
  source_disposition_workflow_ref: PENDING
output:
  proposed_purpose: aggregate_course_quality_analysis
  recipient_category: approved-internal-reporting
  allowed_operations:
    - VIEW_AGGREGATE
  proposed_fields:
    - course_category
    - week_bucket
    - distinct_learners
  prohibited_fields:
    - email
    - learner_id
    - device_id
    - precise_event_timestamp
  public_release_allowed: false
transformation:
  method: grouped_counts_with_suppression
  contributor_unit: distinct_person
  contribution_bound_review: PENDING
  illustrative_small_group_threshold: 10
  multi_release_differencing_review: PENDING
  quasi_identifier_review: PENDING
  output_schema_version: proposed-v1
risk_assessment:
  singling_out_test_ref: PENDING
  linkage_test_ref: PENDING
  inference_test_ref: PENDING
  auxiliary_data_review_ref: PENDING
  privacy_harm_review_ref: PENDING
  residual_risk_decision_ref: PENDING
  legal_classification_review_ref: PENDING
retention_and_rights:
  input_disposition_is_independent: true
  legal_hold_review_ref: PENDING
  rights_workflow_ref: learner-privacy-rights
  staging_cleanup_ref: PENDING
  backup_restore_test_ref: PENDING
  downstream_cleanup_ref: PENDING
approval:
  state: NOT_APPROVED
  artifact_digest: null
  approving_owner: null
  reviewed_at: null
  valid_until: null
  release_enabled: false
review_triggers:
  - new_output_dimension
  - new_recipient_or_public_release
  - new_auxiliary_data_source
  - new_report_version
  - changed_source_schema_or_purpose
  - change_in_reidentification_methods
  - privacy_incident
  - applicable_law_or_rights_change
```

Các field `PENDING`, `DRAFT`, `NOT_APPROVED` chỉ tình trạng hồ sơ **chưa đủ điều kiện**; không được engine coi là permit. Ngưỡng 10 và loại thống kê là ví dụ đào tạo, **không có tính pháp lý mặc định**.

## 21. PostgreSQL: registry kiểm soát artifact và bằng chứng

Có thể tách bảng **đề xuất/phê duyệt output** khỏi bảng dữ liệu cá nhân nguồn. Registry chỉ nên giữ metadata cần cho quản trị, không thêm một bản sao raw dataset.

```sql
CREATE TABLE anonymization_release (
    release_id TEXT PRIMARY KEY,
    source_dataset_reference TEXT NOT NULL,
    source_schema_version TEXT NOT NULL,
    transformation_version TEXT NOT NULL,
    output_artifact_reference TEXT NOT NULL,
    output_artifact_digest TEXT NOT NULL,
    output_purpose TEXT NOT NULL,
    approved_recipient TEXT NOT NULL,
    approved_operation TEXT NOT NULL,
    approval_state TEXT NOT NULL CHECK (
      approval_state IN (
        'DRAFT', 'UNDER_REVIEW', 'APPROVED',
        'SUSPENDED', 'RETIRED'
      )
    ),
    legal_review_ref TEXT,
    reidentification_review_ref TEXT,
    residual_risk_review_ref TEXT,
    source_disposition_ref TEXT,
    approval_owner TEXT,
    approved_at TIMESTAMPTZ,
    valid_until TIMESTAMPTZ
);

CREATE TABLE anonymization_release_evidence (
    evidence_id UUID PRIMARY KEY,
    release_id TEXT NOT NULL
      REFERENCES anonymization_release(release_id),
    test_kind TEXT NOT NULL,
    artifact_reference TEXT NOT NULL,
    tested_at TIMESTAMPTZ NOT NULL,
    reviewer_reference TEXT,
    outcome TEXT NOT NULL CHECK (
      outcome IN (
        'PASS_WITH_LIMITATIONS', 'FAIL',
        'PENDING', 'NOT_APPLICABLE_REVIEWED'
      )
    )
);

CREATE TABLE anonymization_release_event (
    event_id UUID PRIMARY KEY,
    release_id TEXT NOT NULL,
    policy_version TEXT,
    artifact_digest TEXT NOT NULL,
    recipient_reference TEXT NOT NULL,
    operation_name TEXT NOT NULL,
    decision_code TEXT NOT NULL CHECK (
      decision_code IN (
        'PERMIT_SCOPED', 'DENY', 'REVIEW_REQUIRED'
      )
    ),
    occurred_at TIMESTAMPTZ NOT NULL
);
```

### 21.1. Những giới hạn của schema

- `approval_state='APPROVED'` tự thân chưa đủ; cần authz cho người sửa, approval version và tính toàn vẹn.
- Dữ liệu ở `artifact_reference` vẫn cần bảo vệ, không phải chỉ có registry.
- `output_artifact_digest` cần được tính trên bytes/canonical representation đã xác định, lưu từ nguồn đáng tin.
- `source_disposition_ref` chỉ là tham chiếu, **không chứng minh nguồn đã xóa**.
- Có thể cần nhiều audiences hoặc versions, nhưng không nên ghi nhiều recipient vào string mơ hồ rồi cho phép mọi bên.
- Registry phải bảo vệ các reference có thể liên kết được với dữ liệu cá nhân.
- Không cho client quyết định artifact được công khai hay không.

### 21.2. Tìm artifact được đánh dấu APPROVED nhưng thiếu review

```sql
SELECT release_id, output_artifact_reference,
       approved_recipient, approved_operation
FROM anonymization_release
WHERE approval_state = 'APPROVED'
  AND (
    reidentification_review_ref IS NULL
    OR residual_risk_review_ref IS NULL
    OR approved_at IS NULL
    OR approval_owner IS NULL
  );
```

Truy vấn tìm **lỗi metadata**, không có nghĩa tự chứng minh output bị tái nhận diện hay vi phạm pháp luật. Hệ thống thật nên quản lý lý do `NOT_APPLICABLE` theo phạm vi khi thích hợp.

### 21.3. Tìm approval quá hạn

```sql
SELECT release_id, output_artifact_reference, valid_until
FROM anonymization_release
WHERE approval_state = 'APPROVED'
  AND valid_until IS NOT NULL
  AND valid_until <= CURRENT_TIMESTAMP;
```

Phải bảo đảm egress/publication service **đọc trạng thái có hiệu lực hiện hành**, không dùng cache permit cũ hoặc một `signedUrl` tồn tại lâu hơn phạm vi phê duyệt.

### 21.4. Tìm artifact có evidence đang thất bại

```sql
SELECT DISTINCT r.release_id, r.approved_recipient
FROM anonymization_release AS r
JOIN anonymization_release_evidence AS e
  ON e.release_id = r.release_id
WHERE r.approval_state = 'APPROVED'
  AND e.outcome IN ('FAIL', 'PENDING');
```

Không dùng kết quả duy nhất như một verdict: một evidence cũ đã bị supersede có thể không còn hiệu lực; cần quản trị **version và applicability** của từng test, không gom toàn bộ lịch sử vào một câu SQL không có thời gian.

## 22. Mẫu risk register cho biến đổi ẩn danh

| Risk ID | Scenario và harm | Control đề xuất | Evidence cần | Residual |
| --- | --- | --- | --- | --- |
| A1 | Nhóm khóa học bằng một người tiết lộ điểm | Suppression, gộp theo học phần lớn | Linkage & small-group tests | Chờ review |
| A2 | Các bản báo cáo liên tiếp cho phép suy ra người mới | Release catalogue, differencing test, query restrictions | Multiple-release assessment | Chờ |
| A3 | UUID ổn định nối các kho dữ liệu | Không đưa stable ID vào output | Schema diff & egress test | Giảm tùy bối cảnh |
| A4 | Bên nhận có mapping/auxiliary data nhận diện người học | Audience restriction, recipient-specific analysis | Data-sharing inventory, test | Chờ |
| A5 | Staging giữ full dữ liệu sau transform | TTL/cleanup, access, logging controls | Job evidence & staging scan | Chờ |
| A6 | Source DB vẫn còn dữ liệu quá hạn | Retention job riêng và downstream cleanup | Deletion evidence & backlog | Chờ |
| A7 | Backup restore tạo lại PII source | Rights/retention replay | Restore exercise & test | Chờ |
| A8 | Dataset AI được gắn nhãn synthetic nhưng memorize dữ liệu | Extraction/membership tests và giảm input | Independent ML privacy review | Chờ |
| A9 | Output đã duyệt nhưng thêm filter mới | Versioned artifact approval, UI/API gate | Negative API tests | Chờ |
| A10 | Public release khiến dữ liệu ngoài tăng khả năng tái nhận diện | Review theo public audience, không phát chi tiết | Threat model và disclosure tests | Chờ |

Risk register nên có **nhóm chủ thể, tác động, likelihood/severity nếu dùng, nguồn bằng chứng, owner, version và ngày rà soát**. Điểm rủi ro nội bộ không tự hợp thức hóa một hoạt động bị hạn chế hoặc miễn nghĩa vụ pháp lý.

### 22.1. Một risk assessment không có “unknown” là đáng nghi

Nếu không biết vendor có dataset phụ nào, không nên ghi `reidentificationRisk=LOW` theo cảm tính. Dùng `UNKNOWN` hoặc `REVIEW_REQUIRED` cho phần chưa xác minh; chọn phương án không công bố hoặc audience hạn chế trong khi điều tra.

### 22.2. Thay đổi công nghệ có thể làm rủi ro tăng

Một đầu ra an toàn theo giả định cũ có thể bị tái nhận diện hơn khi xuất hiện:

- Dữ liệu công khai mới.
- Nguồn đối chiếu do một đối tác mua/nhận.
- Công cụ nhận diện cải tiến.
- Nhiều bản release chồng lấp.
- Mục đích sử dụng mới.
- Công khai báo cáo từng chỉ dùng nội bộ.
- Lỗi cấu hình làm lộ các field ẩn hoặc raw dataset.

Do đó cần **trigger re-review** thay vì coi đánh giá anonymity là vĩnh viễn.

## 23. Java 17 / Spring Boot: gate phát hành artifact đã review

Mã minh họa dưới đây **chỉ làm nhiệm vụ hạn chế phát hành theo quyết định đã được chuyên gia duyệt**. Nó không tự tính “data anonymous” từ vài field, không phải dự án biên dịch độc lập và không thay đánh giá pháp luật, thống kê hay threat model.

### 23.1. Kiểu dữ liệu yêu cầu phát hành

```java
import java.time.Instant;
import java.util.Set;

public enum AnonymizedReleaseDecision {
    PERMIT_SCOPED,
    DENY,
    REVIEW_REQUIRED
}

public record AnonymizedReleaseRequest(
    String releaseId,
    String immutableArtifactDigest,
    String recipientId,
    String purposeId,
    String operation
) {}

public record AnonymizedReleaseResult(
    AnonymizedReleaseDecision decision,
    String reasonCode,
    String approvedPolicyVersion
) {}
```

Không cho client tự chọn `recipientId` hoặc `immutableArtifactDigest` rồi dùng nó làm chứng nhận. Phía server phải resolve từ **principal, artifact store và policy registry đáng tin**.

### 23.2. Policy đã có review và evidence

```java
import java.time.Instant;
import java.util.Set;
import java.util.Optional;

public record ReviewedAnonymizedArtifact(
    String releaseId,
    String artifactDigest,
    String purposeId,
    Set<String> allowedRecipients,
    Set<String> allowedOperations,
    Instant validUntil,
    boolean approvalEffective,
    boolean reidentificationAssessmentVerified,
    String policyVersion
) {}

public interface AnonymizedReleaseCatalog {
    Optional<ReviewedAnonymizedArtifact> findCurrent(
        String releaseId);
}
```

`reidentificationAssessmentVerified` là một **state đã qua workflow đánh giá**, không có nghĩa một boolean tự chứng minh vô danh. Production phải quản lý reviewer, phạm vi, phương pháp, bằng chứng, limitations và approval authority có quyền thay đổi.

### 23.3. Guard fail-closed khi thiếu approval hoặc artifact đổi

```java
import java.time.Instant;
import org.springframework.stereotype.Service;

@Service
public class AnonymizedReleaseGuard {
    private final AnonymizedReleaseCatalog catalog;

    public AnonymizedReleaseGuard(
            AnonymizedReleaseCatalog catalog) {
        this.catalog = catalog;
    }

    public AnonymizedReleaseResult evaluate(
            AnonymizedReleaseRequest req,
            Instant now) {

        if (req == null || now == null
                || isBlank(req.releaseId())
                || isBlank(req.immutableArtifactDigest())
                || isBlank(req.recipientId())
                || isBlank(req.purposeId())
                || isBlank(req.operation())) {
            return deny("INVALID_REQUEST");
        }

        var policy = catalog.findCurrent(
            req.releaseId()).orElse(null);

        if (policy == null) {
            return new AnonymizedReleaseResult(
                AnonymizedReleaseDecision.REVIEW_REQUIRED,
                "NO_REVIEWED_ARTIFACT", "none");
        }

        if (!policy.approvalEffective()
                || !policy.reidentificationAssessmentVerified()
                || policy.validUntil() == null
                || !now.isBefore(policy.validUntil())) {
            return new AnonymizedReleaseResult(
                AnonymizedReleaseDecision.REVIEW_REQUIRED,
                "ASSESSMENT_OR_APPROVAL_NOT_CURRENT",
                policy.policyVersion());
        }

        if (!req.immutableArtifactDigest().equals(
                policy.artifactDigest())) {
            return deny("ARTIFACT_DIGEST_CHANGED");
        }

        if (!req.purposeId().equals(policy.purposeId())
                || !policy.allowedRecipients().contains(
                    req.recipientId())
                || !policy.allowedOperations().contains(
                    req.operation())) {
            return deny("PURPOSE_RECIPIENT_OPERATION_OUT_OF_SCOPE");
        }

        return new AnonymizedReleaseResult(
            AnonymizedReleaseDecision.PERMIT_SCOPED,
            "REVIEWED_ARTIFACT_SCOPE_MATCHED",
            policy.policyVersion());
    }

    private static boolean isBlank(String s) {
        return s == null || s.isBlank();
    }

    private static AnonymizedReleaseResult deny(
            String reason) {
        return new AnonymizedReleaseResult(
            AnonymizedReleaseDecision.DENY, reason, "none");
    }
}
```

**Giới hạn phải giải quyết ở production:**

1. `findCurrent` phải chỉ trả policy đã được **đúng người phê duyệt, còn hiệu lực**, không phải bản DRAFT.
2. Phải đối chiếu artifact bytes đúng digest tại thời điểm phát hành; không tin digest do client khai.
3. Recipient và operation phải ràng buộc với identity/role và endpoint tin cậy, không tin request body.
4. Đánh giá anonymous có thể hết phù hợp dù artifact không đổi; cần revoke/review theo luật, audience hoặc dữ liệu phụ.
5. Nếu bảng chứa dữ liệu cá nhân mà chỉ được pseudonymize, gate này **không biến nó thành dữ liệu vô danh**.
6. Không để một SDK, BI export hoặc URL public bypass guard.
7. Cần xử lý policy cache, TOCTOU, concurrency, expiring URLs và outbound audit.
8. Cần kiểm tra source disposition/retention độc lập, không gắn `PERMIT` với `sourceDeleted=true`.
9. Nếu thuộc diện quyền của chủ thể, phải thực hiện theo workflow riêng và đúng giai đoạn.
10. Với dữ liệu có rủi ro cao, ưu tiên không phát hành cho đến khi review đủ bằng chứng.
### 23.4. Publisher chỉ gửi bản artifact bất biến đã xác minh

```java
import org.springframework.stereotype.Service;

public record VerifiedReportArtifact(
    String sha256Digest,
    byte[] content
) {}

public interface ImmutableReportArtifactStore {
    // Trong thực tế phải tự tính hash và kiểm tra bytes.
    VerifiedReportArtifact readAndVerify(
        String releaseId);
}

public interface ApprovedReportRecipient {
    // Adapter chọn endpoint từ registry tin cậy.
    void send(
        String recipientId, byte[] artifactContent);
}

public interface AuthenticatedReleaseActor {
    boolean mayPublish(
        String releaseId,
        String recipientId,
        String operation);
}

@Service
public class AnonymizedReportPublisher {
    private final ImmutableReportArtifactStore store;
    private final AnonymizedReleaseGuard guard;
    private final ApprovedReportRecipient outbound;

    public AnonymizedReportPublisher(
            ImmutableReportArtifactStore store,
            AnonymizedReleaseGuard guard,
            ApprovedReportRecipient outbound) {
        this.store = store;
        this.guard = guard;
        this.outbound = outbound;
    }

    public void publish(
            AuthenticatedReleaseActor actor,
            String releaseId,
            String reviewedRecipientId,
            java.time.Instant now) {

        if (actor == null || !actor.mayPublish(
                releaseId, reviewedRecipientId,
                "SEND_REVIEWED_REPORT")) {
            throw new SecurityException(
                "Actor not authorized to release");
        }

        // Digest được tính từ bytes thật bởi store,
        // không nhận từ JSON client.
        VerifiedReportArtifact artifact =
            store.readAndVerify(releaseId);

        var decision = guard.evaluate(
            new AnonymizedReleaseRequest(
                releaseId,
                artifact.sha256Digest(),
                reviewedRecipientId,
                "aggregate_course_quality_analysis",
                "SEND_REVIEWED_REPORT"
            ),
            now);

        if (decision.decision()
                != AnonymizedReleaseDecision.PERMIT_SCOPED) {
            throw new SecurityException(
                "Artifact release not approved");
        }

        // Recipient adapter phải chống arbitrary URL/redirect.
        outbound.send(
            reviewedRecipientId, artifact.content());
    }
}
```

**Chú ý bảo mật và tính đúng đắn:** Đây vẫn chỉ là lát cắt. Artifact store phải đọc một **phiên bản bất biến**, tính/so sánh digest thật (ví dụ SHA-256 trên bytes chuẩn hóa), ràng buộc `releaseId` với object được duyệt và bảo vệ integrity. Không giữ `byte[]` lớn chứa thông tin có rủi ro lâu hơn cần thiết, không ghi ra log. Nếu policy/review bị thu hồi giữa check và gửi, cần chiến lược **send-time revocation và TOCTOU** theo mức rủi ro. Endpoint phải được lấy từ danh mục người nhận đã duyệt ở phía server. Không tự kết luận một artifact là vô danh vì mã gọi tới class có tên `Anonymized`.

### 23.5. Không tự động làm lại artifact sau khi dữ liệu nguồn đã hết hạn

Một `releaseId` được phê duyệt cho report của tuần trước **không cấp quyền** quét lại dữ liệu nguồn mà retention đã yêu cầu xóa. Nếu chạy lại từ backup, có thể:

- Vi phạm phạm vi sử dụng nguồn theo purpose hoặc quyền đang áp dụng.
- Tạo report khác digest hoặc các nhóm nhỏ mới.
- Phát sinh tập dữ liệu mới có khả năng ghép với các release cũ.
- Đưa nguồn đã xóa trở lại pipeline.

Do đó tách **approval tạo biến đổi** và **approval phát hành artifact đã được kiểm chứng**, mỗi việc có điều kiện và evidence riêng.

## 24. JUnit 5 và Mockito: những test ngăn phát hành ngoài phạm vi

### 24.1. Không có approval phải là REVIEW_REQUIRED

```java
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;
import java.time.Instant;
import java.util.Optional;
import org.junit.jupiter.api.Test;

class AnonymizedReleaseGuardTest {
    private static final Instant NOW =
        Instant.parse("2026-12-01T00:00:00Z");

    private AnonymizedReleaseRequest request(
            String digest, String recipient) {
        return new AnonymizedReleaseRequest(
            "weekly-completion-v12",
            digest,
            recipient,
            "aggregate_course_quality_analysis",
            "SEND_REVIEWED_REPORT");
    }

    @Test
    void missingReviewNeverPermits() {
        var catalog = mock(AnonymizedReleaseCatalog.class);
        when(catalog.findCurrent("weekly-completion-v12"))
            .thenReturn(Optional.empty());

        var result = new AnonymizedReleaseGuard(catalog)
            .evaluate(request("digest-v12", "approved-bi"), NOW);

        assertEquals(
            AnonymizedReleaseDecision.REVIEW_REQUIRED,
            result.decision());
    }

    private ReviewedAnonymizedArtifact approved() {
        return new ReviewedAnonymizedArtifact(
            "weekly-completion-v12",
            "digest-v12",
            "aggregate_course_quality_analysis",
            java.util.Set.of("approved-bi"),
            java.util.Set.of("SEND_REVIEWED_REPORT"),
            NOW.plusSeconds(3600),
            true,
            true,
            "review-version-7");
    }

    @Test
    void changedArtifactDigestIsDenied() {
        var catalog = mock(AnonymizedReleaseCatalog.class);
        when(catalog.findCurrent("weekly-completion-v12"))
            .thenReturn(Optional.of(approved()));

        var result = new AnonymizedReleaseGuard(catalog)
            .evaluate(request("digest-changed", "approved-bi"), NOW);

        assertEquals(
            AnonymizedReleaseDecision.DENY,
            result.decision());
        assertEquals(
            "ARTIFACT_DIGEST_CHANGED", result.reasonCode());
    }

    @Test
    void unreviewedRecipientIsDenied() {
        var catalog = mock(AnonymizedReleaseCatalog.class);
        when(catalog.findCurrent("weekly-completion-v12"))
            .thenReturn(Optional.of(approved()));

        var result = new AnonymizedReleaseGuard(catalog)
            .evaluate(request("digest-v12", "public-internet"), NOW);

        assertEquals(
            AnonymizedReleaseDecision.DENY,
            result.decision());
    }

    @Test
    void expiredApprovalNeedsFreshAssessment() {
        var catalog = mock(AnonymizedReleaseCatalog.class);
        when(catalog.findCurrent("weekly-completion-v12"))
            .thenReturn(Optional.of(approved()));

        var result = new AnonymizedReleaseGuard(catalog)
            .evaluate(
                request("digest-v12", "approved-bi"),
                NOW.plusSeconds(7200));

        assertEquals(
            AnonymizedReleaseDecision.REVIEW_REQUIRED,
            result.decision());
    }

    @Test
    void exactReviewedScopeCanBePermitted() {
        var catalog = mock(AnonymizedReleaseCatalog.class);
        when(catalog.findCurrent("weekly-completion-v12"))
            .thenReturn(Optional.of(approved()));

        var result = new AnonymizedReleaseGuard(catalog)
            .evaluate(request("digest-v12", "approved-bi"), NOW);

        assertEquals(
            AnonymizedReleaseDecision.PERMIT_SCOPED,
            result.decision());
    }
}
```

**Đoạn test giả lập không chứng minh ẩn danh**. Nó chỉ kiểm tra một vài nhánh ra quyết định phát hành. Cần thêm test `approvalEffective=false`, `reidentificationAssessmentVerified=false`, operation/purpose khác, blank inputs, revoked version, storage digest mismatch và policy race.

### 24.2. Test quan trọng hơn: không có outbound khi DENY

Trong kiểm thử tích hợp, khi gate trả `DENY` hoặc `REVIEW_REQUIRED`, phải khẳng định:

- Không có HTTP request ra recipient.
- Không có upload tới object storage công khai.
- Không tạo signed URL để tải artifact.
- Không enqueue job gửi cho vendor.
- Không phát event khác chứa row-level data.
- Không cấp quyền BI export qua đường bypass.
- Không tạo thông báo “đã xuất báo cáo” sai sự thật.

Một unit test `result.decision() == DENY` không tự chứng minh **PEP (điểm thi hành policy)** thực sự chặn dữ liệu.

### 24.3. Ma trận kiểm thử dữ liệu, attack và vòng đời

| Kịch bản | Điều phải kiểm tra |
| --- | --- |
| Output còn `learner_id` hoặc hashed email | Không được tự gắn trạng thái anonymous; schema test fail |
| Nhóm có một người | Suppression/review không phát hành như nhóm bình thường |
| Một người tạo nhiều sự kiện | Contribution bounds/COUNT distinct đúng đơn vị người |
| Hai bản report có thể suy bằng phép trừ | Multi-release assessment phát hiện |
| Filter ngày/địa điểm quá chi tiết | Không tạo nhóm đơn lẻ |
| Có dataset phụ mới | Trigger re-review dù artifact bytes không đổi |
| Recipient chuyển từ nội bộ ra public | Approval cũ không được tái sử dụng |
| Artifact digest khác | DENY, không gửi |
| Approval expired/suspended | REVIEW_REQUIRED/DENY, không gửi |
| Report builder lỗi giữa chừng | Staging artifacts được xử lý, không giữ raw PII vô hạn |
| Pipeline log exception chứa raw row | Log privacy test fail |
| Dữ liệu raw hết hạn | Job disposition độc lập vẫn chạy theo policy |
| DSAR yêu cầu xóa nguồn | Workflow không nhầm với output đã review |
| Vendor ACK xóa | Không coi ACK là verified deletion |
| Restore bản backup cũ | Không tạo lại raw export hoặc bật sender cũ |
| AI output memorizes training example | Membership/extraction review, không gắn nhãn synthetic-anonymous tự động |
| Report được tải rồi công khai ngoài dự kiến | Access/incident workflow kích hoạt |
| SQL query không kiểm tra tenant | Object/tenant isolation negative test fail |
| Chủ thể rút lựa chọn mà biến đổi mới cần điều kiện | Không chạy theo consent snapshot cũ |
| Bảng đánh giá chỉ ghi `k=10` | Yêu cầu kiểm tra auxiliary data, output và multi-release |
| DP chỉ thêm random noise không sensitivity | Không tuyên bố DP đã được chứng minh |
| Aggregate chỉ có một contributor nhưng count nhiều event | Test phát hiện sai đơn vị bảo vệ |
| `anonymized=true` được client gửi | Backend không tin để bỏ kiểm soát |
| Xóa source nhưng materialized view còn | Partial status, cleanup tiếp |
| Quyết định giữ chứng từ theo legal hold | Không xóa sai hoặc dùng tiếp ngoài scope |

### 24.4. Dữ liệu kiểm thử cũng phải được quản trị

Dùng **synthetic fixtures** khi có thể. Không tùy ý sao chép production database thật để thử tái nhận diện trên laptop hoặc dịch vụ bên ngoài. Khi test cần data thật vì đánh giá rủi ro, phải có purpose, quyền, môi trường, retention, evidence và người duyệt phù hợp.

## 25. Quyền của chủ thể và thời điểm ẩn danh hóa

Cần tách ba giai đoạn:

1. **Trước biến đổi:** dữ liệu cá nhân nguồn đang được xử lý; điều kiện và quyền có thể áp dụng theo luật.
2. **Trong biến đổi:** pipeline vẫn đọc/có thể sao chép thông tin cá nhân; không được bỏ qua giới hạn mục đích hoặc quyền.
3. **Sau biến đổi:** output có thật sự không còn nhận diện theo pháp luật/bối cảnh không? Nếu chưa, vẫn quản trị như dữ liệu cá nhân.

### 25.1. Yêu cầu xóa đến trước khi tạo aggregate

Nếu một chủ thể đã yêu cầu xóa/hạn chế theo quyền áp dụng và hệ thống đang xem xét hoặc phải thực hiện, không nên bỏ qua trạng thái đó rồi **dùng dữ liệu của họ cho mục đích mới** chỉ vì đầu ra dự kiến sẽ tổng hợp.

Cần xác minh căn cứ xử lý của quá trình tạo output, phạm vi quyền, thời hạn và ngoại lệ. Không dùng câu “ngay sau đó chúng tôi sẽ ẩn danh” để thay phân tích pháp lý.

### 25.2. Yêu cầu đến sau khi đã có output được đánh giá

Nếu output thật sự không còn khả năng liên kết với cá nhân theo tiêu chuẩn áp dụng, có thể **không thể tìm ra đóng góp của một người** trong thống kê để xóa riêng mà không tái nhận diện. Nhưng:

- Không được tự giả định kết luận “anonymous” nếu chưa có evidence.
- Dữ liệu nguồn và bản sao chưa xóa vẫn phải được xử lý theo quyền/retention.
- Các output vẫn là dữ liệu cá nhân thì quyền vẫn cần được xem theo luật và khả năng thực hiện.
- Không tái tạo mapping cá nhân không cần thiết chỉ để “chứng minh” output ẩn danh.
- Phản hồi cho chủ thể phải đúng trạng thái, quyền và nghĩa vụ thực.

**Không hứa sẽ xóa riêng contribution từ một aggregate đã không còn liên kết với ai**, cũng không viện lý do này để giữ hồ sơ nguồn chưa được disposition.

### 25.3. Khi có nghĩa vụ giữ theo luật hoặc legal hold

Nếu phải giữ dữ liệu định danh để bảo toàn chứng cứ, ẩn danh hóa có thể làm mất giá trị cần giữ. Cần:

- Xác định từng loại record/field và mục đích giữ.
- Giới hạn truy cập vào kho chứng cứ, không dùng cho marketing/AI tự do.
- Đặt case reference, scope, người có quyền, review và điều kiện release.
- Khi nghĩa vụ hết, tính lại disposition thay vì giữ vô hạn.
- Tạo output aggregate riêng chỉ nếu hoạt động đó có điều kiện phù hợp.

Một cờ `legal_hold=true` cho toàn bộ dữ liệu của mọi người là anti-pattern nếu không có scope hợp lệ.

## 26. So sánh kỹ thuật và quyết định theo mục đích

| Kỹ thuật | Nhu cầu điển hình | Rủi ro còn lại | Khi không nên dùng một mình |
| --- | --- | --- | --- |
| Bỏ tên/email | Giảm định danh trực tiếp | Quasi-identifiers, ID bền vững | Khi muốn tuyên bố anonymous |
| Thay ID bằng UUID/token | Theo dõi nội bộ ít lộ tên | Linkability và mapping | Khi dữ liệu cần hết liên kết |
| Hash định danh | So sánh mà giảm plaintext | Dictionary/linkage | Email hay tập giá trị dễ đoán |
| Tổng hợp COUNT/AVG | Báo cáo xu hướng | Nhóm nhỏ, differencing | Khi cho phép mọi bộ lọc |
| Generalization | Giảm độ chính xác | Tổ hợp hiếm, data phụ | Nếu dataset nhiều chiều |
| Suppression | Che ô/bản ghi có nguy cơ | Complementary disclosure | Khi báo cáo khác lộ tổng |
| k-anonymity | Hạn tổ hợp quasi-ID hiếm | Homogeneity/background/multiple release | Dữ liệu nhạy cảm và nhiều nguồn ghép |
| l-diversity | Đa dạng thuộc tính trong nhóm | Phân bố và semantic similarity | Khi thiếu threat model |
| t-closeness | So sánh phân bố thuộc tính | Utility và multi-release | Khi coi một ngưỡng là chuẩn luật |
| Differential privacy | Query/stats có bảo đảm được phân tích | Budget, composition, lỗi implementation | Khi chỉ cộng noise tùy ý |
| Synthetic data | Thử nghiệm/phân tích được thiết kế | Memorization, membership | Khi chưa kiểm tra generator/output |
| Cryptographic erasure | Hủy khả năng giải mã theo phạm vi | Plaintext copies, key backups | Một khóa chung cho nhiều chủ thể |
| Hard deletion | Xử lý nguồn hết hạn | WAL, replicas, backup | Khi chỉ xóa một bảng rồi hứa toàn tuyến |

### 26.1. Một thiết kế có thể dùng nhiều lớp

Ví dụ một hệ thống báo cáo nội bộ có thể:

1. Giảm dữ liệu từ nguồn.
2. Tính thống kê với unit of contribution rõ.
3. Gộp tháng thay ngày, vùng thay địa chỉ.
4. Suppress nhóm nhỏ và kiểm tra differencing.
5. Dùng DP nếu cần và đủ năng lực thiết kế/kiểm chứng.
6. Hạn audience và truy vấn.
7. Review residual risk và tính hữu ích.
8. Xử lý nguồn và các bản sao theo retention riêng.
9. Theo dõi thay đổi dữ liệu ngoài và mục đích.

Sự phối hợp nhiều lớp **cũng không tự chứng minh** kết quả vô danh; cần đánh giá tổng thể theo thực tế phát hành.

## 27. Quy trình đánh giá khả năng tái nhận diện thực hành

Một cuộc đánh giá nên có những phép thử phù hợp:

### Bước 1 — Xác định dataset và audience

Phân biệt dataset source, staging, output, artifact version và người nhận. “Báo cáo nội bộ” không tương đương “public release”.

### Bước 2 — Xác định kẻ có thể nhận diện và dữ liệu phụ

Dự kiến data analyst, vendor, người dùng công khai, tổ chức có thông tin lớp học hoặc người có nguồn khác. Đánh giá giới hạn năng lực, thời gian, chi phí và động cơ một cách có căn cứ.

### Bước 3 — Kiểm tra trực tiếp và quasi-identifiers

Tìm names, addresses, stable IDs, unique combinations, free text, rare values, timestamps, vị trí và metadata. Chạy schema review cho cả nested JSON và file.

### Bước 4 — Singling out và linkage test

Đếm số nhóm nhỏ; thử liên kết qua tổ hợp dữ kiện công khai có quyền tiếp cận; kiểm tra các nguồn được phép dùng để thử. Không đưa dataset thô cho công cụ bên ngoài không được review.

### Bước 5 — Inference và homogeneity test

Xem một nhóm có cùng thuộc tính riêng tư không, kết hợp output với những thông tin người nhận có thể đã biết.

### Bước 6 — Multi-release và differencing test

Kiểm tra tổng và thành phần, các filter, phiên bản theo thời gian, định dạng CSV/PDF/API và số lần công bố.

### Bước 7 — Residual risk và utility

Ghi rủi ro còn lại, harm đối với cá nhân, độ chắc chắn, utility trade-off và lý do chấp nhận/không chấp nhận theo thẩm quyền và luật.

### Bước 8 — Quyết định và bằng chứng

Chọn `APPROVE_SCOPED`, `REVIEW_REQUIRED`, `REDESIGN`, `DO_NOT_RELEASE`. Lưu report, query version, data contract, reviewer, giới hạn và trigger tái đánh giá.

### Bước 9 — Theo dõi sau phát hành

Nếu thấy nguy cơ tái nhận diện mới, xem tạm dừng báo cáo, thu hồi URL/cấu hình khi có thể, thông báo theo nghĩa vụ nếu sự cố, đánh giá dữ liệu đã nhận và sửa thiết kế. Không hứa thu hồi được mọi bản sao của một output đã công khai.

## 28. RACI cho quyết định ẩn danh thay xóa

| Công việc | Product/Processing Owner | Data Owner | Privacy Owner | Legal/DPO theo vai trò | Data Science/Analytics | Engineering/Security |
| --- | --- | --- | --- | --- | --- | --- |
| Xác định nhu cầu giữ output | **A/R** | C | C | C | R use case | C |
| Kiểm kê dữ liệu gốc và bản sao | C | **A/R** | C | I | R fields | R lineage |
| Đánh giá điều kiện luật và quyền | C | C | R workflow | **A/C chuyên môn** theo thẩm quyền | C | I |
| Phân tích nhóm chủ thể và harms | C | R data scope | **A/R** privacy risk | C | R statistical evidence | R threat evidence |
| Thiết kế transform và query | C | R fields | C | I | **A/R** method | R implementation |
| Thử tái nhận diện/multi-release | C | C | **A** risk workflow | C | **R** statistical tests | **R** red-team/security |
| Phê duyệt artifact + audience | **A** nghiệp vụ theo thẩm quyền | R scope | R privacy review | C legal conditions | R utility | R release controls |
| Xóa/hạn chế dữ liệu nguồn | C | **A** dataset/purpose | R rights/retention | C obligations | I | **R** DB/downstream |
| Backup/restore và bản sao | I | C | R privacy check | C | C | **A/R** operations |
| Vendor/subprocessor và onward | C | R data map | R privacy | C | C | R technical, Vendor Owner quản lý hợp đồng |
| Incident tái nhận diện | I | R phạm vi | R privacy impact | C nghĩa vụ | R phân tích | **A/R** containment |
| Rà soát định kỳ và theo trigger | R purpose | R data | **A/R** workflow | C khi luật đổi | R re-test | R evidence |

RACI chỉ là **mẫu nội bộ**; không tự quyết vai trò pháp lý của controller/processor hay tính độc lập của DPO. Việc Product “accept risk” không thể thay các điều kiện pháp luật bắt buộc hoặc làm một dataset có thể nhận diện trở thành anonymous.

### 28.1. Khi các bên bất đồng

Ví dụ nhóm phân tích muốn giữ dữ liệu vị trí từng phút cho nghiên cứu lâu dài; nhóm Privacy thấy rủi ro tái nhận diện cao; Product nói “đã xóa email”.

Quy trình:

1. Viết mục đích nghiên cứu và điều kiện thật sự cần.
2. Xác định người nhận, nhóm chủ thể, vùng và thời hạn.
3. Chạy tests về uniqueness, linkage, inference và multi-release.
4. So sánh aggregate, giảm độ hạt, local computation và không chuyển.
5. Xem pháp luật, quyền và căn cứ xử lý nguồn.
6. Đưa residual risk và utility cho đúng cấp có thẩm quyền.
7. Không tuyên bố anonymous khi evidence chưa đủ.
8. Nếu không có phương án phù hợp, **không giữ hoặc công bố chi tiết** chỉ vì dự án đang có deadline.

## 29. KPI và evidence: không đo bằng số trường đã xóa

| Chỉ số | Cho biết | Giới hạn |
| --- | --- | --- |
| Tỷ lệ artifact có assessment còn hiệu lực | Có review đúng scope? | Giấy tờ không thay test |
| Tỷ lệ output không chứa direct/stable identifiers | Field minimization | Quasi-IDs vẫn nguy hiểm |
| Số nhóm nhỏ bị phát hiện/suppress | Exposure risk | Complementary disclosure còn có thể |
| Số multi-release differencing findings | Nguy cơ khi ghép báo cáo | Chỉ bao phủ release đã biết |
| Tỷ lệ xuất bản gắn đúng artifact digest | Chống dùng approval cũ cho bytes mới | Digest không chứng minh anonymization |
| Tỷ lệ output có recipient/purpose rõ | Kiểm soát audience | Không đo khả năng người nhận ghép dữ liệu |
| Số nguồn phụ mới đòi re-review | Bối cảnh nhận diện đổi | Không suy bằng 0 là an toàn tuyệt đối |
| Tỷ lệ source disposition hoàn tất | Retention nguồn | Chưa bao gồm backup/vendor nếu chỉ DB |
| Số cleanup downstream chưa xong | Bản sao còn tồn | ACK chưa bằng verified action |
| Tỷ lệ restore test có replay quyền | Chống hồi sinh PII | Test phải cover jobs, vendor, indexes |
| Số sự cố data bị gọi nhầm anonymous | Kiểm soát phân loại | Khuyến khích báo thật, không giấu lỗi |
| Tỷ lệ review AI/synthetic có extraction tests | Kiểm tra dữ liệu mô hình | Test không chứng minh không thể lộ |
| Thời gian xử lý review trước publication | Năng lực governance | Đừng tối ưu bằng cách bỏ bước kiểm chứng |

### 29.1. Audit là một dataset có rủi ro riêng

`subject_ref`, `user_id`, `artifact_access_log` và decision histories có thể liên kết tới người thật. Không để việc đánh giá anonymity tạo ra một kho dữ liệu cá nhân chi tiết hơn tập nguồn. Audit nên ghi **policy version, release ID, digest, recipient ref, reason code, timestamp, test outcome** và reference tối thiểu cần thiết, kèm quyền/retention phù hợp.

## 30. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| “Xóa email là anonymous” | ID/quasi-ID vẫn liên kết | Assess singling out, linkage và inference |
| “Hash email không thể đảo” | Dictionary attack/ghép hash | Đánh giá input space, key, auxiliary data |
| “UUID random nên không có PII” | Stable ID nối nhiều sự kiện | Bỏ định danh nếu không cần, scope usage |
| “Encryption là anonymization” | App/vendor vẫn có plaintext | Phân biệt confidentiality và identifiability |
| “Soft delete đã đáp ứng xóa” | Dữ liệu vẫn tồn tại | Disposition/retention thực và evidence |
| “Cứ `GROUP BY` là an toàn” | Nhóm bằng 1, phép trừ | Suppression, multi-release review |
| “Nhóm ≥10 chắc chắn anonymous” | Ngưỡng chỉ là heuristic | Attack tests theo bối cảnh |
| “`COUNT(*)` là số người” | Một người nhiều sự kiện | Định nghĩa contribution unit rõ |
| “k-anonymity đảm bảo không suy ra thuộc tính” | Homogeneity attack | Xem l-diversity/t-closeness/risks |
| “Có noise thì là DP” | Không có bảo đảm nếu thiếu sensitivity | Cơ chế DP được phân tích và test |
| “Epsilon nhỏ là tự đáp ứng luật” | Pháp luật/nguồn và các bên khác | Legal review độc lập |
| “Synthetic data chắc không có người thật” | Memorization/extraction | ML privacy tests và source governance |
| “Embedding không chứa tên nên vô danh” | Có thể liên kết, suy luận | Risk assessment và controls |
| “Báo cáo an toàn nội bộ nên có thể public” | Audience/auxiliary data đổi | Review riêng trước công khai |
| “Một report đã duyệt thì mọi report sau cũng duyệt” | Schema/filter và dataset đổi | Digest/version/expiry |
| “Bỏ một ô nhỏ đủ che thông tin” | Tổng trừ phần công khai lộ ô | Complementary suppression |
| “Rate limit đủ chống dò” | Người xem lưu và ghép nhiều lần | Query/release design và budget |
| “Dữ liệu anonymized được giữ vô hạn” | Có thể chưa anonymous; purpose khác | Retention và review cụ thể |
| “Anonymization thay mọi nghĩa vụ xóa” | Source/backup/vendor còn PII | Hai workflow độc lập |
| “Đã xóa source nên output chắc anonymous” | Output vẫn có thể nhận diện | Review artifact riêng |
| “Vừa nhận yêu cầu xóa vẫn được tạo report mới” | Có thể vượt quyền/điều kiện | Rights/process gate |
| “Vendor ACK là đã xóa” | Bản sao còn tồn | Theo dõi verified/partial |
| “Legal hold là giữ mọi thứ” | Giữ quá mức và dùng sai mục đích | Scope theo case/data |
| “Backup phục hồi không ảnh hưởng” | Hồi sinh PII và jobs | Replay deletion/rights/permissions |
| “Report không có PII nên log chi tiết được” | Audit/reference tạo dataset mới | Log minimization và TTL |
| “Thư viện anonymize nói PASS là đủ” | Threat model và nguồn khác thay đổi | Đánh giá đa lớp và reviewer |
| “Không thấy tấn công nghĩa là không có rủi ro” | Test có giới hạn | Ghi uncertainty và re-review |
| “Không có tên thì dữ liệu của trẻ em an toàn” | Nhóm hiếm và harm lớn | Risk review tăng cường |
| “Dùng công cụ AI để thử trên dữ liệu thật mà không review” | Tạo recipient/disclosure mới | Môi trường thử nghiệm được phép |

## 31. Bài tập tình huống

### Bài tập 1 — Bỏ email và giữ learner ID

**Bối cảnh:** Nhóm báo cáo xóa `email` khỏi bảng event nhưng giữ `learner_id`, timestamp và điểm học.

**Yêu cầu:** Xác định những rủi ro nhận diện còn lại, phân biệt pseudonymization/anonymization và đề xuất lại output.

*Gợi ý:* Stable ID và dữ liệu thời gian có thể liên kết với nguồn ngoài.

### Bài tập 2 — Lớp học chỉ có một người

**Bối cảnh:** Báo cáo cho `course_id + week` có `count=1` và `average_score=97`.

**Yêu cầu:** Mô tả một tấn công inference khi người ngoài biết ai đăng ký lớp. Đề xuất gộp/suppress và những test cần thêm.

*Gợi ý:* `GROUP BY` không tự làm output vô danh.

### Bài tập 3 — Complementary suppression

**Bối cảnh:** Dashboard công bố tổng 80 người, nhóm A 74 và ẩn nhóm B vì dưới 10.

**Yêu cầu:** Chứng minh vì sao việc ẩn B có thể vô hiệu, đề xuất alternative reporting hoặc suppression bổ sung.

*Gợi ý:* Lấy tổng trừ các thành phần.

### Bài tập 4 — Một người nhiều event

**Bối cảnh:** `COUNT(*)=1.500` nhưng chỉ có 27 học viên và mỗi người tạo nhiều log.

**Yêu cầu:** Viết truy vấn đếm contributor và giải thích unit of privacy/contribution bounding, đặc biệt khi một người thuộc nhiều nhóm.

*Gợi ý:* Một event không bằng một cá nhân.

### Bài tập 5 — Hash email để xuất cho vendor

**Bối cảnh:** Một đối tác đề nghị nhận `SHA256(email)` và lịch sử mua/học, nói rằng “hash không đảo nên không phải dữ liệu cá nhân”.

**Yêu cầu:** Phân tích dictionary attack, linkability, mục đích bên nhận, hợp đồng và phương án giảm/không chuyển.

*Gợi ý:* Cần xét dữ liệu mà vendor đã có.

### Bài tập 6 — Dữ liệu di chuyển nhiều chiều

**Bối cảnh:** Dataset không chứa tên nhưng có điểm GPS mỗi phút và thời điểm truy cập bài học.

**Yêu cầu:** Đề xuất threat model và phép thử uniqueness/linkage; đánh giá ưu tiên xóa, tổng hợp theo vùng hoặc bỏ location.

*Gợi ý:* Một chuỗi điểm hiếm có thể nhận diện.

### Bài tập 7 — Differential privacy được triển khai sai

**Bối cảnh:** Developer thêm `Math.random()` vào count và đặt cờ `dp=true`.

**Yêu cầu:** Liệt kê những điều kiện còn thiếu: neighboring relation, sensitivity, contribution bound, mechanism, ε/δ, composition, seed và kiểm chứng.

*Gợi ý:* “Có noise” không đồng nghĩa DP.

### Bài tập 8 — Synthetic data cho môi trường test

**Bối cảnh:** Nhà cung cấp tạo 10.000 hồ sơ synthetic từ dữ liệu học viên, nhưng một vài mẫu có ghi chú gần giống hồ sơ gốc.

**Yêu cầu:** Thiết kế kiểm thử memorization, membership/extraction và giải pháp xử lý nguồn, vendor, logs, checkpoints.

*Gợi ý:* Model artifacts có thể giữ thông tin cá nhân.

### Bài tập 9 — Retention hết hạn, báo cáo chưa chạy

**Bối cảnh:** Đến thời điểm disposition nguồn, team phân tích nói cần giữ raw dataset thêm sáu tháng để thử tạo aggregate.

**Yêu cầu:** Đánh giá purpose/retention, phương án giảm dữ liệu, trách nhiệm phê duyệt và vì sao không được tự trì hoãn.

*Gợi ý:* Một mong muốn tương lai không tự là căn cứ giữ.

### Bài tập 10 — Người dùng yêu cầu xóa sau khi báo cáo được tạo

**Bối cảnh:** Nguồn còn ID và email; output đã qua review được cho là non-identifying, nhưng cache và warehouse còn copy nguồn.

**Yêu cầu:** Lập workflow source deletion, downstream, backup, DSAR và điều kiện nào khiến output cần review lại.

*Gợi ý:* Không gộp status của source với output.

### Bài tập 11 — Artifact digest thay đổi

**Bối cảnh:** Report đã được duyệt cho một bộ dữ liệu, job chạy lại và thêm dimension `city` nhưng giữ `releaseId` cũ.

**Yêu cầu:** Thiết kế gate version/digest/recipient; liệt kê các kiểm thử chặn phát hành artifact mới theo approval cũ.

*Gợi ý:* Một tên release ổn định không bảo đảm nội dung giống nhau.

### Bài tập 12 — Công khai dashboard đang dùng nội bộ

**Bối cảnh:** Bộ phận đào tạo muốn công khai dashboard vốn chỉ cho Data Analyst xem.

**Yêu cầu:** So sánh audience threat model, data ngoài, filter/differencing, các quyền và quyết định release.

*Gợi ý:* Cùng bytes có thể mang rủi ro khác ở public audience.

### Bài tập 13 — Backups làm hồi sinh dữ liệu chi tiết

**Bối cảnh:** Sau khi xóa nguồn và giữ output aggregate, một bản restore từ snapshot cũ tạo lại raw bảng và tác vụ ETL cũ.

**Yêu cầu:** Viết runbook quarantine, replay rights/deletion, kiểm tra data lineage và criteria bật lại.

*Gợi ý:* Restore phục hồi chính sách hiện hành, không chỉ phục hồi bảng.

### Bài tập 14 — Chia sẻ bảng thống kê lớp nhỏ

**Bối cảnh:** Một đối tác nói chỉ nhận `course`, `month`, `number_of_children`. Một số khóa học hiếm có đúng hai trẻ.

**Yêu cầu:** Phân tích harms, công khai kiến thức phụ, phương án gộp/không xuất, privacy impact review và minh bạch.

*Gợi ý:* Dữ liệu về trẻ em cần chú ý tác động, không chỉ cột định danh.

### Bài tập 15 — Chọn giữa xóa và ẩn danh

**Bối cảnh:** Có ba dataset: log phiên không còn cần; chứng từ có nghĩa vụ lưu; kết quả nhóm đã kiểm tra có thể hữu ích cho thống kê.

**Yêu cầu:** Lập bảng quyết định riêng từng dataset/purpose, owner, nguồn luật, risk/evidence, retention và bản sao.

*Gợi ý:* Không có một lệnh hoặc một thuật toán phù hợp cả ba.

## 32. Checklist đánh giá ẩn danh hóa thay cho xóa

### Mục đích và điều kiện

- [ ] Đã viết rõ mục đích giữ output; không dùng “phòng khi sau này cần”.
- [ ] Xác định data category, nhóm chủ thể, độ nhạy, tuổi và bối cảnh.
- [ ] Phân biệt mục đích nguồn, biến đổi và sử dụng đầu ra.
- [ ] Đã kiểm tra luật áp dụng, điều kiện xử lý, retention và quyền.
- [ ] Không coi anonymization dự kiến là căn cứ tự giữ source quá hạn.
- [ ] Đã kiểm tra legal hold/records obligations theo scope, không xóa nhầm.
- [ ] Có phương án **xóa hoặc không công bố** nếu output không đủ an toàn.
- [ ] Review PIA/DPIA hoặc đánh giá tác động tương ứng khi cần.

### Data mapping và threat model

- [ ] Có data lineage đến field, source, temporary files và systems nhận.
- [ ] Nhận diện direct IDs, quasi-identifiers, stable tokens, free text và metadata.
- [ ] Xác định những nguồn dữ liệu phụ người nhận có thể ghép.
- [ ] Đã xem rủi ro singling out, linkability, inference và group harms.
- [ ] Có bài thử với nhóm hiếm, thông tin công khai và dữ liệu chồng lấp.
- [ ] Đã xem khả năng re-identification tăng theo thời gian.
- [ ] Đã xem audience nội bộ, vendor và public **riêng biệt**.
- [ ] Không giả định hash, UUID, encryption hoặc masking là ẩn danh.

### Thiết kế biến đổi

- [ ] Chỉ giữ field và độ chi tiết cần cho output purpose.
- [ ] Không đưa email, ID hoặc mã bền vững vào aggregate nếu không cần.
- [ ] Đếm số **chủ thể đóng góp**, không nhầm với số event.
- [ ] Có contribution bounds và kiểm tra người xuất hiện nhiều nhóm khi phù hợp.
- [ ] Ngưỡng nhóm nhỏ chỉ là một control; không gọi ngưỡng là bảo đảm pháp lý.
- [ ] Đã thử complementary suppression và differencing giữa releases.
- [ ] Nếu dùng k-anonymity, đã xem homogeneity/background knowledge.
- [ ] Nếu dùng DP, có định nghĩa privacy unit, sensitivity, ε/δ, composition và implementation review.
- [ ] Nếu dùng synthetic/AI, đã xem memorization, membership và extraction.
- [ ] Nếu dùng redaction cho media/văn bản, đã xem ngữ nghĩa và metadata.
- [ ] Đã đo utility, sai số và residual privacy risk.
- [ ] Có reviewer và evidence độc lập phù hợp mức rủi ro.

### Triển khai và phát hành

- [ ] Artifact có schema/transformation version, digest và approval theo audience.
- [ ] Release chỉ sau kiểm tra **đúng bytes, purpose, recipient, operation và hiệu lực**.
- [ ] `DRAFT`, `PENDING`, `REVIEW_REQUIRED` không được coi là permit.
- [ ] Client không thể tự đặt `anonymous=true` hoặc chọn URL recipient để bỏ gate.
- [ ] API, SDK, BI, CSV và public link đều có enforcement, không chỉ một endpoint.
- [ ] Staging/temp/ETL/logs/checkpoints có quyền và retention riêng.
- [ ] Không copy raw PII sang vendor/AI để thử anonymization khi chưa đủ điều kiện.
- [ ] Có negative tests cho direct IDs, nhóm nhỏ, differencing và digest mismatch.
- [ ] Có kiểm thử outbound thực tế: DENY không tạo request hoặc signed URL.
- [ ] Có monitoring recipient drift và review khi auxiliary data/methods thay đổi.

### Xóa nguồn và vòng đời bản sao

- [ ] Dữ liệu nguồn có retention/rights workflow **độc lập** với output.
- [ ] Có kế hoạch xử lý index, cache, CDC, warehouse, vendor, log và backups.
- [ ] Outbox/cleanup có trạng thái queued, ACK, verified/partial chính xác.
- [ ] Không báo “đã xóa mọi nơi” khi mới `DELETE` source hoặc vendor ACK.
- [ ] Backup/restore có replay quyền xóa, rút lựa chọn, hold và policy đang hiệu lực.
- [ ] Mapping/key/token và file tạm có hạn và kiểm soát phù hợp.
- [ ] Đã xem liệu output còn là dữ liệu cá nhân trong bối cảnh/luật hay không.
- [ ] Có owner, approval date, review expiry và trigger tái đánh giá.
- [ ] Audit chứng minh control mà không lưu full PII không cần thiết.
- [ ] Khi phát hiện khả năng tái nhận diện, có quy trình dừng chia sẻ/ứng phó và đánh giá nghĩa vụ.

## 33. Tổng kết

1. **Ẩn danh hóa không đồng nghĩa xóa cột tên hoặc thay email bằng hash.** Kết quả phải được đánh giá theo khả năng nhận diện thực tế, cả trực tiếp và gián tiếp.
2. **Kết quả ẩn danh và dữ liệu nguồn là hai bài toán riêng.** Tạo báo cáo tổng hợp không tự xóa, hạn chế hay hợp thức hóa việc giữ nguồn quá hạn.
3. **Không có một thuật toán/threshold bảo đảm mọi trường hợp.** Suppression, k-anonymity, l-diversity, t-closeness và differential privacy có giả định và giới hạn riêng.
4. **Xem cả singling out, linkability và inference**, cộng dữ liệu phụ, nhóm nhỏ và các lần công bố chồng lấp.
5. **Phân biệt audience:** một artifact dùng nội bộ có thể khác rủi ro khi phát public hoặc cho vendor có dữ liệu đối chiếu.
6. **Với AI và dữ liệu phi cấu trúc**, synthetic output, embeddings, audio, ảnh và model artifact có thể vẫn làm lộ thông tin cá nhân.
7. **Privacy by Design bắt đầu từ purpose và data minimization**, không chỉ xử lý sau khi đã thu thập quá nhiều.
8. **Phê duyệt theo artifact, version, recipient và bằng chứng**, đồng thời có khả năng revoke và tái đánh giá khi hoàn cảnh thay đổi.
9. **Xóa nguồn và bản sao phải có evidence toàn tuyến**: database, CDC, search, cache, vendor, backups, restore và quyền của chủ thể.
10. **Khi không thể chứng minh dữ liệu đã giảm khả năng nhận diện đủ theo bối cảnh pháp luật và rủi ro, hãy tiếp tục coi là dữ liệu cá nhân hoặc chọn không công bố/xóa phù hợp** thay vì đổi nhãn.

> **Câu hỏi thiết kế cuối bài:** “Nếu xóa tên, email và các mã định danh, **ai vẫn có thể nhận ra hoặc suy ra điều gì về một cá nhân từ dữ liệu còn lại và những nguồn bên ngoài**, việc giữ kết quả có đúng mục đích/điều kiện không, **dữ liệu nguồn được xử lý ra sao**, và bằng chứng nào cho thấy việc phát hành vẫn phù hợp sau khi thêm người nhận, thêm báo cáo hay thay đổi bối cảnh?”




