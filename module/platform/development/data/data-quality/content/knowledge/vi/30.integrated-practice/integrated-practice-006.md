# Chuẩn hóa và đối sánh hồ sơ khách hàng trùng lặp

## Mục tiêu học tập

Đây là bài **thực hành tổng hợp** của dịch vụ **DATA_QUALITY**. Một công ty có thể nhận hồ sơ khách hàng từ CRM, website, ứng dụng và cửa hàng; cùng một người xuất hiện nhiều lần do tên có dấu/không dấu, điện thoại viết theo mã quốc gia, email dùng chữ hoa, hoặc một lần tạo tài khoản mới. Ngược lại, **hai người khác nhau có thể dùng chung số liên hệ**, địa chỉ gia đình hoặc tên. Nếu chỉ dùng một trường để gộp, hệ thống có thể **hợp nhất nhầm người**, gây sai quyền truy cập, lịch sử mua hàng, phân tích khách hàng và nguy cơ lộ dữ liệu cá nhân.

Bài học xây quy trình từ **profiling → chuẩn hóa → tạo candidate pairs → so khớp và xác nhận → gom cụm → quản lý hồ sơ chuẩn → giám sát và sửa lỗi**, gắn với sáu chiều chất lượng: **độ đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời**. Học viên thực hành bằng **PostgreSQL và Java 17**, với evidence, metric contract, golden oracle, thử lỗi, quyết định AUTO/REVIEW/REJECT và publication gate.

Sau khi học, bạn có thể:

1. Xác định **grain của source profile, identity của người thực, candidate pair và entity cluster**.
2. Phân biệt **trùng bản ghi**, **cùng người có nhiều hồ sơ** và **hai người khác nhau chia sẻ thuộc tính**.
3. Định nghĩa quy tắc chuẩn hóa **Unicode/tên tiếng Việt, email, điện thoại**, bảo lưu raw values và phiên bản chuẩn hóa.
4. Thiết kế **blocking keys**, kiểm candidate recall và rủi ro bỏ sót khi blocking quá chặt.
5. Kết hợp tín hiệu **email/phone có xác minh, tên, ngày sinh**, kiểm hard contradictions; không gộp chỉ bằng shared unverified phone.
6. Tách **AUTO_MATCH / HUMAN_REVIEW / REJECT**, có xử lý thiếu bằng chứng và quyền riêng tư.
7. Tính pairwise TP/FP/FN/TN, precision/recall và đo **cluster purity, over-merge, under-merge**.
8. Biết **false merge** thường nghiêm trọng hơn việc tạm giữ hai hồ sơ tách nhau.
9. Xây golden fixture 12 hồ sơ, 7 người, 66 cặp bất kỳ, 6 cặp thật sự trùng, 8 candidates.
10. Triển khai đầy đủ SQL và Java 17 cho chuẩn hóa, so candidate, quyết định, union-find/cụm, oracle.
11. Xây policy chọn giá trị còn sống (survivorship) **theo độ tin cậy và thời điểm**, không tự lấy mới nhất/xóa provenance.
12. Thiết kế manifest, replay/idempotency, review queue, rollback/split, privacy-safe evidence và runbook vận hành.

> **Nguyên tắc:** **Chuẩn hóa để so sánh không đồng nghĩa thay đổi sự thật gốc.** Một candidate pair không phải một match đã xác nhận; một match pair cũng chưa bảo đảm cả cluster đúng. Quyết định gộp phải có bằng chứng tái hiện được, mức độ tin cậy, owner và khả năng tách lại nếu false merge.

## 1. Bài toán và hợp đồng dữ liệu

### 1.1. Những loại “trùng” khác nhau

| Hiện tượng | Ví dụ | Cách diễn giải |
|---|---|---|
| **Duplicate delivery** | Cùng event_id bị gửi hai lần | Dedup theo event identity/version, không nhân business effects |
| **Duplicate profile** | Hai profile_id khác nhau cùng một người | Entity resolution; có thể hợp nhất theo policy |
| **Household/shared contact** | Hai người dùng chung phone | Không đồng nghĩa cùng người |
| **Similar-looking name** | Hai người tên “Nguyễn Văn An” | Không đủ chứng cứ; cần tín hiệu khác |
| **Changed contact** | Một người đổi email/phone | Theo dõi lịch sử field và verified effective time |
| **Conflicting identity** | Trùng email nhưng trusted DOB khác | Hard contradiction; chặn auto merge hoặc điều tra |
| **Duplicate entity after retry** | Merge job chạy lại và tạo cluster_id mới | Lỗi idempotency/identity governance |
| **False merge** | Merge nhầm hai cá nhân rồi phải unmerge | Incident cần audit/split/rebuild downstream |

**Profile ID** là khóa của bản ghi trong nguồn; **entity ID** là khóa đại diện người theo decision version; **gold entity ID** là nhãn độc lập chỉ dành cho test. Không đưa gold entity vào feature blocking/matching production vì gây **label leakage**.

### 1.2. Hợp đồng đầu vào

~~~text
data_product          customer_identity_resolution
source_snapshot       CUST-S1
source_final          true
raw_record_grain      1 row per profile_id per source snapshot
expected_profile_ids  C001 through C012 (independent manifest)
normalization_policy  CUST-NORM-V1
matching_policy       CUST-MATCH-V1
cluster_policy        CUST-CLUSTER-V1
review_policy         CUST-REVIEW-V1
evaluation_as_of      2026-11-20T12:00:00Z
name                  Unicode human-readable; normalized for comparison
email                 raw value + verified flag from trusted source
phone                 raw value + verified flag from trusted source
birth_date            ISO date, validated by source
source_system         CRM, WEB, APP, POS
evidence              immutable source ref/verified attestation
forbidden             auto merging on unverified shared phone alone
~~~

Nguồn production phải kiểm **source_final, identity set, duplicate profile IDs, schema version, consent/access policy, key ownership và freshness** trước entity resolution. Dataset ví dụ là giả lập, dùng các địa chỉ miền **example.test**, không chứa khách hàng thực.

### 1.3. Công thức và tiêu chí nghiệm thu

Nếu 12 profile rows biểu diễn 7 người, số hồ sơ dư so với mô hình một-hồ-sơ-mỗi-người là **12−7=5**; nhưng **5 không phải số cặp trùng**.

Số cặp bất kỳ trong 12 bản ghi:

\[
\binom{12}{2}=\frac{12\cdot11}{2}=66.
\]

Với nhóm thật có kích cỡ **3,2,2,1,1,2,1**, số positive pairs:

\[
\binom{3}{2}+\binom{2}{2}+\binom{2}{2}
+\binom{2}{2}=3+1+1+1=6.
\]

Còn **60 negative pairs**. “Duplicate extra profiles” =5, “true pairwise links” =6, “distinct real entities” =7 là **ba chỉ số ở ba grain khác nhau**.

### 1.4. Các trạng thái quyết định

| Trạng thái | Nghĩa | Tác động lên cluster |
|---|---|---|
| **AUTO_MATCH** | Bằng chứng mạnh, không xung đột, policy cho phép | Union sau cluster-level guard |
| **HUMAN_REVIEW** | Có dấu hiệu giống nhưng chưa đủ proof | Chưa union, đưa queue/SLA |
| **REJECT** | Không đủ chứng cứ hoặc xung đột | Không union; ghi reason |
| **UNKNOWN_SOURCE** | Dữ liệu chưa FINAL, redacted, lookup lỗi | HOLD/retry/secure proof; không auto |
| **ERROR/NOT_RUN** | Matcher/control chưa hoàn tất | Không publish, không suy zero issues |
| **REVIEW_APPROVED** | Reviewer xác nhận cùng người | Union ở version mới, giữ reviewer evidence |
| **REVIEW_DENIED** | Reviewer xác nhận khác người | Cannot-link constraint/negative evidence |

**REJECT vì xung đột** khác **REJECT do không có tín hiệu**; reason riêng giúp phân biệt hard negative với candidate không đủ bằng chứng.

## 2. Fixture 12 hồ sơ và sự thật độc lập

### 2.1. Hồ sơ nguồn

| ID | Hệ thống | Tên hiển thị | Email (verified?) | Phone (verified?) | Ngày sinh |
|---|---|---|---|---|---|
| C001 | CRM | Nguyễn Văn An | an.nguyen@example.test (Y) | +84 912 345 678 (Y) | 1990-04-12 |
| C002 | APP | NGUYEN VAN AN | AN.NGUYEN@EXAMPLE.TEST (Y) | 0912-345-678 (Y) | 1990-04-12 |
| C003 | POS | Nguyen Van An | NULL (N) | 0912 345 678 (Y) | 1990-04-12 |
| C004 | CRM | Trần Thị Bình | binh.tran@example.test (Y) | +84 987 654 321 (Y) | 1985-09-02 |
| C005 | WEB | TRAN THI BINH | NULL (N) | 0987 654 321 (Y) | 1985-09-02 |
| C006 | CRM | Lê Minh Châu | chau.le@example.test (N) | NULL (N) | 1993-02-20 |
| C007 | APP | LE MINH CHAU | CHAU.LE@EXAMPLE.TEST (N) | NULL (N) | 1993-02-20 |
| C008 | CRM | Phạm Quốc Dũng | dung.pham@example.test (Y) | 0933 444 555 (Y) | 1988-07-07 |
| C009 | POS | Hoàng Mai | mai.hoang@example.test (Y) | 0966 777 888 (Y) | 1994-12-01 |
| C010 | CRM | Võ Thu Hà | ha.vo@example.test (Y) | 0900 000 001 (N) | 1991-01-15 |
| C011 | WEB | VO THU HA | HA.VO@EXAMPLE.TEST (Y) | +84 900 000 001 (N) | 1991-01-15 |
| C012 | POS | Đặng Kim Lan | lan.dang@example.test (Y) | 0900-000-001 (N) | 1976-03-09 |

**Y/N** mô tả trạng thái verified của thuộc tính trong fixture. Production phải có proof tin cậy/effective time; một boolean client tự gửi không đủ tin. C010,C011,C012 có cùng số phone **chưa xác minh là liên hệ cá nhân**, tạo bẫy false merge có chủ đích.

### 2.2. Gold entities độc lập matcher

| Gold person | Hồ sơ | Số hồ sơ | True pairs |
|---|---|---:|---:|
| E-A | C001,C002,C003 | 3 | 3 |
| E-B | C004,C005 | 2 | 1 |
| E-C | C006,C007 | 2 | 1 |
| E-D | C008 | 1 | 0 |
| E-E | C009 | 1 | 0 |
| E-F | C010,C011 | 2 | 1 |
| E-G | C012 | 1 | 0 |
| **Tổng** | **12** | **12** | **6** |

Gold IDs chỉ dành cho **đối chiếu kết quả và bài tập**. Một hệ thống thật cần gold labels được review từ sources độc lập, có confidence, sampling strategy và freeze time, chứ không biết sẵn đúng người.

### 2.3. Kết quả pipeline mong đợi

| Giai đoạn | Kết quả | Giải thích |
|---|---:|---|
| Input profiles | **12** | 12 profile IDs riêng, source FINAL |
| Gold entities | **7** | E-A đến E-G |
| All pairs | **66** | 12 chọn 2 |
| True-match pairs | **6** | 3+1+1+1 |
| Candidate pairs | **8** | Blocking email/phone |
| Candidate true pairs | **6** | Candidate recall=6/6 |
| Candidate false pairs | **2** | C010–C012, C011–C012 chia sẻ phone |
| **AUTO_MATCH** | **5** | Có bằng chứng xác minh mạnh |
| **HUMAN_REVIEW** | **1** | C006–C007, email chưa verified |
| **REJECT** | **2** | Shared unverified phone, name/DOB xung đột |
| Clusters sau AUTO | **8** | 4 union operations thực sự |
| Clusters sau review APPROVED | **7** | Reviewer xác minh C006–C007 |
| Published changes | **Chưa có** | Phụ thuộc approval, DQ gate và downstream |

“Blocking recall 100%” chỉ nói về 6 positive pairs trong **fixture**, không chứng minh hiệu suất production. Candidate false pairs không đồng nghĩa false auto merges nếu chính sách REJECT đúng.


## 3. Chuẩn hóa không phá hủy nguyên bản

### 3.1. Tên tiếng Việt

Các phép biến đổi dùng để **tạo search/matching key**:

1. Unicode normalize **NFD**, bỏ combining marks theo chính sách.
2. Xử lý riêng **đ/Đ → d/D**.
3. Lowercase theo Locale.ROOT.
4. Trim và gộp khoảng trắng.
5. Giữ **raw_name** riêng, không ghi đè.
6. Ghi **normalization_policy_version** để có thể replay chính xác.

~~~text
"Nguyễn Văn An"  → "nguyen van an"
"NGUYEN VAN AN"  → "nguyen van an"
"Trần Thị Bình"  → "tran thi binh"
"Lê Minh Châu"   → "le minh chau"
"Võ Thu Hà"      → "vo thu ha"
"Đặng Kim Lan"   → "dang kim lan"
~~~

Tên không dấu trùng chỉ là **candidate hint**, không phải proof danh tính. Hai người có thể trùng tên, một người có thể đổi tên, còn transliteration phụ thuộc ngôn ngữ. Không auto merge chỉ vì normalized_name bằng nhau.

### 3.2. Email

Với fixture, so sánh bằng **trim + lowercase**. Tuy nhiên, **không tự động xóa dấu cộng, dấu chấm, gộp aliases hoặc đổi domain** theo quy tắc của một nhà cung cấp cụ thể. Local-part email có semantics phụ thuộc mail system; fixture giả định các địa chỉ thuộc nguồn có case-insensitive comparison được phê duyệt.

- Raw email giữ bất biến cùng token kind, verified status và proof ref.
- Giá trị **AN.NGUYEN@EXAMPLE.TEST** chuẩn hóa thành **an.nguyen@example.test**.
- Email NULL là **thiếu evidence**, không biến thành chuỗi literal “null” hay key chung.
- Email giống nhưng chưa xác minh: **candidate và review**, không đủ auto merge.
- Ngay cả email verified trùng cũng cần DOB/name, hard contradiction check và quyền truy cập đúng.

### 3.3. Số điện thoại Việt Nam

Fixture mô phỏng kiểm dạng di động **0[35789]XXXXXXXX** (10 chữ số) hoặc **84[35789]XXXXXXXX** (11 chữ số) sau khi bỏ dấu phân cách, rồi chuẩn về **0xxxxxxxxx**. Đây **không phải parser E.164 đầy đủ** hay cam kết tất cả số Việt Nam hợp lệ.

~~~text
"+84 912 345 678" → "0912345678"
"0912-345-678"    → "0912345678"
"+84 987 654 321" → "0987654321"
"0987 654 321"    → "0987654321"
"+84 900 000 001" → "0900000001"
"0900-000-001"    → "0900000001"
~~~

Giữ flag và trusted attestation của phone verification. Số dùng chung household, số tái cấp, contact proxy hoặc tổng đài **không luôn nhận diện duy nhất một người**. Nếu phone không parse được, ghi **INVALID_PHONE_FORMAT** cùng raw evidence, không xóa profile khỏi population.

### 3.4. Các anti-pattern không được làm

- Không ghép **NULL với NULL** như tín hiệu match. Dùng COALESCE NULL→empty string để join sẽ sinh false matches.
- Không dùng **SELECT DISTINCT*** để “chữa” duplicate entity: hai hồ sơ cùng người có thể khác field, hai người khác nhau có thể trùng contact.
- Không ghi normalized key đè raw_name/email/phone; cần chứng cứ gốc cho audit và hiển thị.
- Không ghi PII thực vào alert log/dashboard phổ thông; production ưu tiên HMAC/token hóa có quản trị khóa và access controls.
- Không tin verified flag chỉ vì client gửi boolean; yêu cầu trusted proof/version.
- Không thay diacritic policy âm thầm; normalize versioned và re-evaluate trên snapshot mới.

## 4. Blocking, matching và reason-coded decisions

### 4.1. Blocking theo khóa, không phải auto merge

Candidate pair được tạo nếu **hai profile khác ID** chia sẻ ít nhất một key chuẩn hóa **không NULL**:

\[
\operatorname{candidate}(a,b)=
(e_a=e_b\ne\mathrm{NULL})\lor(p_a=p_b\ne\mathrm{NULL}).
\]

Chỉ giữ thứ tự **a.profile_id nhỏ hơn b.profile_id**, không tạo cặp hai chiều. Trong fixture:
- Email: C001–C002, C006–C007, C010–C011.
- Phone: ba cặp E-A (C001/C002/C003), C004–C005 và ba cặp C010/C011/C012.
- Hợp hai tập (dedup pairs) tạo **8 pairs**.

Blocking giảm so từ **66 xuống 8** (giảm **58 pairs = 87,88%**). Nhưng nếu hai hồ sơ cùng người đổi cả email và phone, blocking có thể bỏ sót; phải đo **candidate recall trên golden sampled positives**, theo source/cohort và lịch sử thay đổi contact.

### 4.2. Policy CUST-MATCH-V1

Một cặp được blocking đưa vào thì:

1. **Hard contradiction:** nếu cả hai DOB đáng tin nhưng khác nhau, hoặc identity authority có cannot-link, **không AUTO**. Trong fixture trả **REJECT / DOB_CONFLICT**.
2. **AUTO_MATCH** khi **normalized_name bằng nhau, DOB bằng nhau và không NULL**, đồng thời:
   - normalized email giống nhau **và cả hai email_verified=true**, hoặc
   - normalized phone giống nhau **và cả hai phone_verified=true**.
3. **HUMAN_REVIEW** khi name và DOB trùng nhưng chỉ có **unverified email/phone** làm candidate; ví dụ C006–C007, reviewer cần nguồn bổ sung.
4. **REJECT** khi candidate là shared contact nhưng name/DOB không hỗ trợ; giữ nguyên reason thay vì chỉ ghi nonmatch.
5. **UNKNOWN_SOURCE** nếu nguồn chưa FINAL, missing evidence, redaction hoặc matcher/ref service lỗi; không biến thành “REJECT thành công”.

Đây là chính sách **bảo thủ có chủ đích**, không phải luật identity phổ quát. DOB, tên hay verified contact vẫn có lỗi nhập/chiếm dụng; production phải có nguồn evidence tin cậy và cơ chế review conflict.

### 4.3. Tám candidate decisions

| Pair | Bằng chứng | Quyết định | Reason |
|---|---|---|---|
| C001–C002 | Verified email + phone, name + DOB | **AUTO_MATCH** | VERIFIED_EMAIL_AND_PHONE |
| C001–C003 | Verified phone, name + DOB | **AUTO_MATCH** | VERIFIED_PHONE |
| C002–C003 | Verified phone, name + DOB | **AUTO_MATCH** | VERIFIED_PHONE |
| C004–C005 | Verified phone, name + DOB | **AUTO_MATCH** | VERIFIED_PHONE |
| C006–C007 | Email giống nhưng chưa verified, name + DOB | **HUMAN_REVIEW** | UNVERIFIED_EMAIL_REVIEW |
| C010–C011 | Verified email, name + DOB | **AUTO_MATCH** | VERIFIED_EMAIL |
| C010–C012 | Shared unverified phone, DOB/name khác | **REJECT** | DOB_CONFLICT |
| C011–C012 | Shared unverified phone, DOB/name khác | **REJECT** | DOB_CONFLICT |

**C010–C012 và C011–C012** là false candidates nhưng được REJECT đúng, **không phải false-positive auto matches**. DOB được xem như trusted trong fixture; nếu DOB chưa verified, kết luận thực phải phân theo trạng thái evidence thay vì hard reject vô căn cứ.

### 4.4. Cluster-level guard và bắc cầu

Cùng một người là quan hệ tương đương nhưng **pair score có thể không bắc cầu**. Ví dụ A–B và B–C đều có score cao, nhưng A–C có **cannot-link** tin cậy. Union A,B,C sẽ tạo false merge cho toàn cluster. Trước mỗi union:
- Kiểm cannot-link giữa **mọi phần tử hai clusters**, không chỉ edge mới.
- Kiểm DOB/identity authority/tenant/business boundaries và effective-time conflicts.
- Chỉ dùng AUTO/APPROVED edges có source/review evidence và policy version.
- Ghi merge event, cluster member before/after, rollback/split reference.

Năm AUTO edges tạo **4 union operations** vì edge thứ ba trong tam giác C001,C002,C003 không làm thay đổi cluster. Từ 12 hồ sơ có **8 clusters sau AUTO**. Khi reviewer phê duyệt C006–C007, thêm một union thành **7 clusters**.

## 5. Đánh giá ở nhiều grain

### 5.1. Candidate blocking

Trong 66 pairs có 6 true và 60 negative. Blocking sinh 8 candidates gồm **6 true, 2 false**:

\[
\mathrm{CandidateRecall}=\frac{6}{6}=100\%,
\qquad
\mathrm{CandidatePrecision}=\frac{6}{8}=75\%.
\]

Candidate precision 75% **không phải** precision của auto merges. Blocking chỉ rút ngắn không gian tìm, matcher vẫn phải đánh giá.

### 5.2. AUTO_MATCH trước review

Nếu chỉ AUTO được coi predicted positive, REVIEW còn pending:

| | Gold cùng người | Gold khác người |
|---|---:|---:|
| Predicted AUTO | **TP5** | **FP0** |
| Không AUTO (gồm REVIEW) | **FN1** | **TN60** |

\[
\mathrm{AutoPrecision}=\frac{5}{5}=100\%,
\qquad
\mathrm{AutoRecall}=\frac{5}{6}\approx83{,}33\%.
\]

Gọi cặp REVIEW là FN chỉ khi dùng **auto-only binary evaluation**; trong workflow còn có **abstention / review queue**, nên báo riêng pending=1. **100% precision trong fixture 5 pairs không khẳng định precision thật ở production.**

### 5.3. Sau review độc lập

Reviewer xác nhận C006–C007 là cùng người từ bằng chứng ngoài email unverified, tạo quyết định **REVIEW_APPROVED** trong run/version mới. Kết quả synthetic final: **TP6 FP0 FN0 TN60**, precision/recall=100% trong fixture, **không suy thành hiệu suất deployment**.

### 5.4. Cluster, over-merge và under-merge

| Metric | Sau AUTO | Sau review | Gold |
|---|---:|---:|---:|
| Cluster count | **8** | **7** | 7 |
| Successful unions | **4** | **5** | 5 |
| Implied true pairs in same cluster | **5** | **6** | 6 |
| False cross-person pairs | **0** | **0** | 0 |
| Under-merged gold groups | **1** | **0** | 0 |

Một merge sai giữa C010 và C012 **sau khi C010–C011 đã union** khiến C012 vào cluster E-F và tạo **2 false positive pair relationships**, không chỉ 1 edge. Cần kiểm cụm toàn cục và giữ split/rollback được.

### 5.5. Sáu chiều DATA_QUALITY

| Chiều | Bài kiểm phù hợp |
|---|---|
| **Completeness** | Có đủ 12 expected IDs, trường required per source, partitions đủ? |
| **Validity** | Email/phone format, DOB, enum source, verification proof hợp lệ? |
| **Accuracy** | Cặp match đúng người theo reviewer/identity evidence độc lập? |
| **Consistency** | DOB/name/contact/reference state có xung đột giữa sources? |
| **Uniqueness** | 12 profile IDs riêng, 7 entity clusters sau review, không false merges? |
| **Timeliness** | Snapshot FINAL, review SLA, verification freshness, late corrections? |

**Nhiều account của một người không luôn là lỗi** nếu product cho phép household/multi-role/multi-tenant accounts; cần business identity contract để quyết định chỉ liên kết hay merge vật lý.


## 6. PostgreSQL: dựng fixture, source snapshot và manifest

Tất cả SQL ở mục 6–9 sử dụng **PostgreSQL**, tạo bảng/view **TEMP** trong cùng session, không cần extension. Dữ liệu giả thuộc miền **example.test**; không chạy demo trên dữ liệu khách hàng thật.

### 6.1. Manifest độc lập và trạng thái nguồn

~~~sql
CREATE TEMP TABLE dq_match_snapshot (
    snapshot_id text PRIMARY KEY,
    source_final boolean NOT NULL,
    normalization_version text NOT NULL,
    match_policy_version text NOT NULL,
    evaluated_at timestamptz NOT NULL
);

INSERT INTO dq_match_snapshot VALUES (
    'CUST-S1',true,'CUST-NORM-V1','CUST-MATCH-V1',
    '2026-11-20 12:00:00+00'
);

CREATE TEMP TABLE dq_match_expected_ids (
    snapshot_id text NOT NULL,
    profile_id text NOT NULL,
    PRIMARY KEY(snapshot_id,profile_id)
);

INSERT INTO dq_match_expected_ids
SELECT 'CUST-S1','C' || lpad(n::text,3,'0')
FROM generate_series(1,12) AS n;
~~~

Manifest có sẵn **C001..C012**, không được tự sinh từ những rows actual đã nhận. Production cần expected **business ID set/partition inventory** đáng tin: hai tập cùng COUNT=12 vẫn có thể khác danh tính.

### 6.2. Nguồn raw 12 hồ sơ

~~~sql
CREATE TEMP TABLE dq_match_profiles (
    profile_id text PRIMARY KEY,
    source_system text NOT NULL,
    raw_name text NOT NULL,
    raw_email text,
    email_verified boolean NOT NULL,
    raw_phone text,
    phone_verified boolean NOT NULL,
    birth_date date NOT NULL,
    source_updated_at timestamptz NOT NULL
);

INSERT INTO dq_match_profiles VALUES
('C001','CRM','Nguyễn Văn An',
 'an.nguyen@example.test',true,
 '+84 912 345 678',true,
 '1990-04-12','2026-11-20 08:00:00+00'),

('C002','APP','NGUYEN VAN AN',
 ' AN.NGUYEN@EXAMPLE.TEST ',true,
 '0912-345-678',true,
 '1990-04-12','2026-11-20 09:00:00+00'),

('C003','POS','Nguyen Van An',
 NULL,false,'0912 345 678',true,
 '1990-04-12','2026-11-20 10:00:00+00'),

('C004','CRM','Trần Thị Bình',
 'binh.tran@example.test',true,
 '+84 987 654 321',true,
 '1985-09-02','2026-11-20 08:05:00+00'),

('C005','WEB','TRAN THI BINH',
 NULL,false,'0987 654 321',true,
 '1985-09-02','2026-11-20 08:55:00+00'),

('C006','CRM','Lê Minh Châu',
 'chau.le@example.test',false,
 NULL,false,
 '1993-02-20','2026-11-20 08:10:00+00'),

('C007','APP','LE MINH CHAU',
 'CHAU.LE@EXAMPLE.TEST',false,
 NULL,false,
 '1993-02-20','2026-11-20 09:10:00+00'),

('C008','CRM','Phạm Quốc Dũng',
 'dung.pham@example.test',true,
 '0933 444 555',true,
 '1988-07-07','2026-11-20 08:20:00+00'),

('C009','POS','Hoàng Mai',
 'mai.hoang@example.test',true,
 '0966 777 888',true,
 '1994-12-01','2026-11-20 08:30:00+00'),

('C010','CRM','Võ Thu Hà',
 'ha.vo@example.test',true,
 '0900 000 001',false,
 '1991-01-15','2026-11-20 08:40:00+00'),

('C011','WEB','VO THU HA',
 'HA.VO@EXAMPLE.TEST',true,
 '+84 900 000 001',false,
 '1991-01-15','2026-11-20 09:40:00+00'),

('C012','POS','Đặng Kim Lan',
 'lan.dang@example.test',true,
 '0900-000-001',false,
 '1976-03-09','2026-11-20 09:50:00+00');
~~~

### 6.3. Data profiling trước khi chuẩn hóa

~~~sql
SELECT
    count(*) AS physical_rows,
    count(DISTINCT profile_id) AS distinct_ids,
    count(*) FILTER (
        WHERE raw_email IS NULL OR btrim(raw_email)=''
    ) AS missing_emails,
    count(*) FILTER (
        WHERE raw_phone IS NULL OR btrim(raw_phone)=''
    ) AS missing_phones,
    count(*) FILTER (WHERE email_verified)
        AS verified_emails,
    count(*) FILTER (WHERE phone_verified)
        AS verified_phones
FROM dq_match_profiles;
~~~

Kỳ vọng **12 rows, 12 IDs, 2 missing emails (C003/C005), 2 missing phones (C006/C007), 8 verified emails và 7 verified phones**.

### 6.4. SQL canonicalization có phiên bản

Để tránh cài extension, ví dụ dùng PostgreSQL **translate()** cho các ký tự tiếng Việt *precomposed* trong fixture. SQL minh họa **không xử lý mọi Unicode normalization forms/locale**; production cần test parity với thư viện canonicalization Java hoặc dịch vụ chuẩn hóa chung đã version hóa.

~~~sql
CREATE TEMP VIEW dq_match_normalized AS
WITH base AS (
    SELECT
        p.*,
        regexp_replace(
            btrim(
                translate(
                    lower(p.raw_name),
                    'àáảãạăằắẳẵặâầấẩẫậèéẻẽẹêềếểễệìíỉĩịòóỏõọôồốổỗộơờớởỡợùúủũụưừứửữựỳýỷỹỵđ',
                    'aaaaaaaaaaaaaaaaaeeeeeeeeeeeiiiiiooooooooooooooooouuuuuuuuuuuyyyyyd'
                )
            ),
            '[[:space:]]+',' ','g'
        ) AS norm_name,
        CASE
            WHEN p.raw_email IS NULL
              OR btrim(p.raw_email)=''
            THEN NULL
            ELSE lower(btrim(p.raw_email))
        END AS norm_email,
        regexp_replace(
            coalesce(p.raw_phone,''),
            '[^0-9]','','g'
        ) AS phone_digits
    FROM dq_match_profiles AS p
)
SELECT
    profile_id,source_system,raw_name,raw_email,
    email_verified,raw_phone,phone_verified,
    birth_date,source_updated_at,
    norm_name,norm_email,
    CASE
        WHEN phone_digits ~ '^84[35789][0-9]{8}$'
            THEN '0' || substr(phone_digits,3)
        WHEN phone_digits ~ '^0[35789][0-9]{8}$'
            THEN phone_digits
        ELSE NULL
    END AS norm_phone
FROM base;
~~~

~~~sql
SELECT
    profile_id,norm_name,norm_email,norm_phone,
    email_verified,phone_verified,birth_date
FROM dq_match_normalized
ORDER BY profile_id;
~~~

Expected canonical keys: C001/C002/C003 cùng **nguyen van an**, phone **0912345678**; C004/C005 cùng **tran thi binh**, phone **0987654321**; C006/C007 cùng **le minh chau**, email **chau.le@example.test**, phone=NULL; C010/C011 cùng **vo thu ha**, email **ha.vo@example.test**; C010/C011/C012 chia sẻ **0900000001** chưa xác minh.

### 6.5. Source population gate

~~~sql
CREATE TEMP VIEW dq_match_source_guard AS
WITH expected AS (
    SELECT count(*)::integer AS expected_count
    FROM dq_match_expected_ids
    WHERE snapshot_id='CUST-S1'
),
observed AS (
    SELECT
        count(*)::integer AS observed_count,
        count(DISTINCT profile_id)::integer
            AS distinct_count
    FROM dq_match_profiles
),
missing AS (
    SELECT count(*)::integer AS missing_count
    FROM dq_match_expected_ids AS m
    WHERE m.snapshot_id='CUST-S1'
      AND NOT EXISTS (
          SELECT 1
          FROM dq_match_profiles AS p
          WHERE p.profile_id=m.profile_id
      )
),
extra AS (
    SELECT count(*)::integer AS extra_count
    FROM dq_match_profiles AS p
    WHERE NOT EXISTS (
        SELECT 1
        FROM dq_match_expected_ids AS m
        WHERE m.snapshot_id='CUST-S1'
          AND m.profile_id=p.profile_id
    )
)
SELECT
    s.snapshot_id,s.source_final,
    e.expected_count,
    o.observed_count,o.distinct_count,
    m.missing_count,x.extra_count,
    CASE
        WHEN NOT s.source_final
            THEN 'HOLD_SOURCE_NOT_FINAL'
        WHEN e.expected_count<>12
          OR o.observed_count<>e.expected_count
          OR o.distinct_count<>o.observed_count
          OR m.missing_count>0
          OR x.extra_count>0
            THEN 'BLOCKED_SOURCE_POPULATION'
        ELSE 'READY_FOR_MATCHING'
    END AS source_gate
FROM dq_match_snapshot AS s
CROSS JOIN expected AS e
CROSS JOIN observed AS o
CROSS JOIN missing AS m
CROSS JOIN extra AS x
WHERE s.snapshot_id='CUST-S1';
~~~

~~~sql
SELECT * FROM dq_match_source_guard;
~~~

Expected **expected12/observed12/distinct12/missing0/extra0/READY_FOR_MATCHING**. Một error thực thi, partition chưa FINAL hay schema/reference chưa xác minh phải trả **ERROR/UNKNOWN/HOLD**, không được suy READY chỉ vì SQL query chưa báo lỗi.


## 7. PostgreSQL: candidate pairs và reason-coded decisions

### 7.1. Tạo candidates bằng normalized email hoặc phone

~~~sql
CREATE TEMP VIEW dq_match_candidate_features AS
SELECT
    a.profile_id AS left_id,
    b.profile_id AS right_id,
    (
        a.norm_email IS NOT NULL
        AND a.norm_email=b.norm_email
    ) AS email_same,
    (
        a.norm_phone IS NOT NULL
        AND a.norm_phone=b.norm_phone
    ) AS phone_same,
    (
        a.norm_name IS NOT NULL
        AND a.norm_name=b.norm_name
    ) AS name_same,
    (
        a.birth_date IS NOT NULL
        AND a.birth_date=b.birth_date
    ) AS dob_same,
    (
        a.birth_date IS NOT NULL
        AND b.birth_date IS NOT NULL
        AND a.birth_date<>b.birth_date
    ) AS dob_conflict,
    (a.email_verified AND b.email_verified)
        AS both_email_verified,
    (a.phone_verified AND b.phone_verified)
        AS both_phone_verified
FROM dq_match_normalized AS a
JOIN dq_match_normalized AS b
  ON a.profile_id<b.profile_id
 AND (
      (a.norm_email IS NOT NULL
       AND a.norm_email=b.norm_email)
   OR (a.norm_phone IS NOT NULL
       AND a.norm_phone=b.norm_phone)
 );
~~~

JOIN trên dùng **blocking**, không tự gộp hồ sơ. Một unverified shared phone xuất hiện ở 1.000 profiles có thể tạo \(1000\times999/2\) pairs; production cần quản lý key skew, cap/overflow evidence, phân rã block và đo candidate recall, không bỏ cặp im lặng.

### 7.2. Policy phân loại theo reason

~~~sql
CREATE TEMP VIEW dq_match_pair_decisions AS
SELECT
    f.*,
    CASE
        WHEN f.dob_conflict
            THEN 'REJECT'
        WHEN f.name_same AND f.dob_same
         AND (
              (f.email_same AND f.both_email_verified)
           OR (f.phone_same AND f.both_phone_verified)
         )
            THEN 'AUTO_MATCH'
        WHEN f.name_same AND f.dob_same
            THEN 'HUMAN_REVIEW'
        ELSE 'REJECT'
    END AS decision,
    CASE
        WHEN f.dob_conflict
            THEN 'DOB_CONFLICT'
        WHEN f.name_same AND f.dob_same
         AND f.email_same AND f.both_email_verified
         AND f.phone_same AND f.both_phone_verified
            THEN 'VERIFIED_EMAIL_AND_PHONE'
        WHEN f.name_same AND f.dob_same
         AND f.phone_same AND f.both_phone_verified
            THEN 'VERIFIED_PHONE'
        WHEN f.name_same AND f.dob_same
         AND f.email_same AND f.both_email_verified
            THEN 'VERIFIED_EMAIL'
        WHEN f.name_same AND f.dob_same
         AND f.email_same
            THEN 'UNVERIFIED_EMAIL_REVIEW'
        WHEN f.name_same AND f.dob_same
         AND f.phone_same
            THEN 'UNVERIFIED_PHONE_REVIEW'
        ELSE 'INSUFFICIENT_EVIDENCE'
    END AS reason_code,
    'CUST-MATCH-V1'::text AS policy_version,
    'CUST-S1'::text AS source_snapshot_id
FROM dq_match_candidate_features AS f;
~~~

~~~sql
SELECT
    left_id,right_id,email_same,phone_same,
    name_same,dob_same,
    both_email_verified,both_phone_verified,
    decision,reason_code
FROM dq_match_pair_decisions
ORDER BY left_id,right_id;
~~~

Kỳ vọng **8 rows**: AUTO là C001–C002, C001–C003, C002–C003, C004–C005, C010–C011; HUMAN_REVIEW là C006–C007; REJECT là C010–C012 và C011–C012.

### 7.3. Đếm decision reasons

~~~sql
SELECT
    decision,reason_code,count(*) AS pairs
FROM dq_match_pair_decisions
GROUP BY decision,reason_code
ORDER BY decision,reason_code;
~~~

Expected:

~~~text
AUTO_MATCH    VERIFIED_EMAIL_AND_PHONE   1
AUTO_MATCH    VERIFIED_PHONE             3
AUTO_MATCH    VERIFIED_EMAIL             1
HUMAN_REVIEW  UNVERIFIED_EMAIL_REVIEW    1
REJECT        DOB_CONFLICT               2
~~~

Tổng **1+3+1+1+2=8**; ratio AUTO 5/8 khác pairwise precision 5/5 vì không có gold info ở bước này.


## 8. PostgreSQL: independent oracle, review và precision/recall

### 8.1. Gold entity labels tách hẳn matcher

~~~sql
CREATE TEMP TABLE dq_match_gold_entities (
    profile_id text PRIMARY KEY,
    gold_person_id text NOT NULL
);

INSERT INTO dq_match_gold_entities VALUES
('C001','E-A'),('C002','E-A'),('C003','E-A'),
('C004','E-B'),('C005','E-B'),
('C006','E-C'),('C007','E-C'),
('C008','E-D'),
('C009','E-E'),
('C010','E-F'),('C011','E-F'),
('C012','E-G');

CREATE TEMP VIEW dq_match_gold_positive_pairs AS
SELECT
    a.profile_id AS left_id,
    b.profile_id AS right_id
FROM dq_match_gold_entities AS a
JOIN dq_match_gold_entities AS b
  ON a.profile_id<b.profile_id
 AND a.gold_person_id=b.gold_person_id;
~~~

**Gold không xuất hiện trong blocking/matcher**. Đây là oracle được chuẩn bị độc lập từ fixture. Production cần reference label đã review, sampling cả negative pairs và proof rằng reviewer không chỉ xem kết quả của model rồi chấp nhận.

### 8.2. Kiểm recall của blocking

~~~sql
SELECT
    (SELECT count(*)
     FROM dq_match_profiles) AS profiles,
    (SELECT count(DISTINCT gold_person_id)
     FROM dq_match_gold_entities) AS gold_entities,
    (SELECT count(*)
     FROM dq_match_gold_positive_pairs) AS true_pairs,
    (SELECT count(*)
     FROM dq_match_candidate_features) AS candidates,
    (SELECT count(*)
     FROM dq_match_gold_positive_pairs AS g
     JOIN dq_match_candidate_features AS c
       ON g.left_id=c.left_id
      AND g.right_id=c.right_id) AS true_candidates;
~~~

Expected **profiles12, entities7, true_pairs6, candidates8, true_candidates6**. Candidate precision 6/8=75%, candidate recall 6/6=100% trên fixture.

### 8.3. Per-pair golden outcomes có reason

~~~sql
CREATE TEMP TABLE dq_match_golden_decisions (
    left_id text NOT NULL,
    right_id text NOT NULL,
    expected_decision text NOT NULL,
    expected_reason text NOT NULL,
    PRIMARY KEY(left_id,right_id)
);

INSERT INTO dq_match_golden_decisions VALUES
('C001','C002','AUTO_MATCH','VERIFIED_EMAIL_AND_PHONE'),
('C001','C003','AUTO_MATCH','VERIFIED_PHONE'),
('C002','C003','AUTO_MATCH','VERIFIED_PHONE'),
('C004','C005','AUTO_MATCH','VERIFIED_PHONE'),
('C006','C007','HUMAN_REVIEW','UNVERIFIED_EMAIL_REVIEW'),
('C010','C011','AUTO_MATCH','VERIFIED_EMAIL'),
('C010','C012','REJECT','DOB_CONFLICT'),
('C011','C012','REJECT','DOB_CONFLICT');

CREATE TEMP VIEW dq_match_golden_decision_mismatches AS
SELECT
    coalesce(g.left_id,a.left_id) AS left_id,
    coalesce(g.right_id,a.right_id) AS right_id,
    g.expected_decision,a.decision,
    g.expected_reason,a.reason_code
FROM dq_match_golden_decisions AS g
FULL JOIN dq_match_pair_decisions AS a
  ON g.left_id=a.left_id
 AND g.right_id=a.right_id
WHERE g.expected_decision IS DISTINCT FROM a.decision
   OR g.expected_reason IS DISTINCT FROM a.reason_code;
~~~

~~~sql
SELECT *
FROM dq_match_golden_decision_mismatches
ORDER BY left_id,right_id;
~~~

Expected **0 rows**. FULL JOIN phát hiện cả expected pair biến mất do đổi normalization/blocking và actual pair mới phát sinh ngoài gold, không chỉ so counts.

### 8.4. Review ledger độc lập với gold

Reviewer có thẩm quyền đã kiểm chứng **C006/C007 là cùng một người** bằng bằng chứng riêng ngoài email chưa verified. Reviewer decision được ghi trực tiếp, **không truy vấn gold để tự cho APPROVED**:

~~~sql
CREATE TEMP TABLE dq_match_review_ledger (
    left_id text NOT NULL,
    right_id text NOT NULL,
    review_decision text NOT NULL CHECK (
        review_decision IN ('APPROVED','DENIED')
    ),
    reviewer_role text NOT NULL,
    evidence_ref text NOT NULL,
    reviewed_at timestamptz NOT NULL,
    review_policy_version text NOT NULL,
    PRIMARY KEY(left_id,right_id)
);

INSERT INTO dq_match_review_ledger VALUES (
    'C006','C007','APPROVED',
    'identity-reviewer',
    'evidence://synthetic-review/C006-C007',
    '2026-11-20 12:30:00+00',
    'CUST-REVIEW-V1'
);
~~~

Review quyết định APPROVED có thể là input của **một phiên bản entity graph mới**; không UPDATE lại output của bản chạy AUTO trước đó. Cần reviewer authorization, evidence, confidence và cơ chế audit/unmerge khi phát hiện sai.

### 8.5. Pairwise scores trên toàn bộ 66 pairs

~~~sql
CREATE TEMP VIEW dq_match_all_pair_predictions AS
SELECT
    a.profile_id AS left_id,
    b.profile_id AS right_id,
    (ga.gold_person_id=gb.gold_person_id)
        AS same_person_gold,
    (d.decision='AUTO_MATCH') IS TRUE
        AS auto_positive,
    (
        (d.decision='AUTO_MATCH')
        OR (
            d.decision='HUMAN_REVIEW'
            AND r.review_decision='APPROVED'
        )
    ) IS TRUE AS post_review_positive
FROM dq_match_profiles AS a
JOIN dq_match_profiles AS b
  ON a.profile_id<b.profile_id
JOIN dq_match_gold_entities AS ga
  ON ga.profile_id=a.profile_id
JOIN dq_match_gold_entities AS gb
  ON gb.profile_id=b.profile_id
LEFT JOIN dq_match_pair_decisions AS d
  ON d.left_id=a.profile_id
 AND d.right_id=b.profile_id
LEFT JOIN dq_match_review_ledger AS r
  ON r.left_id=a.profile_id
 AND r.right_id=b.profile_id;
~~~

~~~sql
CREATE TEMP VIEW dq_match_pair_scores AS
SELECT
    count(*) FILTER (
        WHERE same_person_gold AND auto_positive
    ) AS auto_tp,
    count(*) FILTER (
        WHERE NOT same_person_gold AND auto_positive
    ) AS auto_fp,
    count(*) FILTER (
        WHERE same_person_gold AND NOT auto_positive
    ) AS auto_fn,
    count(*) FILTER (
        WHERE NOT same_person_gold AND NOT auto_positive
    ) AS auto_tn,
    count(*) FILTER (
        WHERE same_person_gold AND post_review_positive
    ) AS final_tp,
    count(*) FILTER (
        WHERE NOT same_person_gold AND post_review_positive
    ) AS final_fp,
    count(*) FILTER (
        WHERE same_person_gold AND NOT post_review_positive
    ) AS final_fn,
    count(*) FILTER (
        WHERE NOT same_person_gold AND NOT post_review_positive
    ) AS final_tn
FROM dq_match_all_pair_predictions;
~~~

~~~sql
SELECT * FROM dq_match_pair_scores;
~~~

Expected **AUTO TP5 FP0 FN1 TN60; FINAL TP6 FP0 FN0 TN60**. Đây là pairwise scores **tính trên all pairs** và golden labels synthetic. Để đánh giá thực tế, cần đo cả **review abstention, cluster-level impact, confidence intervals và labeled-negative coverage**.

### 8.6. Golden assertions cho expected counts

~~~sql
SELECT
    CASE
        WHEN (SELECT count(*)
              FROM dq_match_gold_entities)=12
         AND (SELECT count(*)
              FROM dq_match_gold_positive_pairs)=6
         AND (SELECT count(*)
              FROM dq_match_candidate_features)=8
         AND (SELECT count(*)
              FROM dq_match_pair_decisions
              WHERE decision='AUTO_MATCH')=5
         AND (SELECT count(*)
              FROM dq_match_pair_decisions
              WHERE decision='HUMAN_REVIEW')=1
         AND (SELECT count(*)
              FROM dq_match_pair_decisions
              WHERE decision='REJECT')=2
         AND (SELECT count(*)
              FROM dq_match_golden_decision_mismatches)=0
         AND (SELECT auto_tp FROM dq_match_pair_scores)=5
         AND (SELECT auto_fp FROM dq_match_pair_scores)=0
         AND (SELECT auto_fn FROM dq_match_pair_scores)=1
         AND (SELECT final_tp FROM dq_match_pair_scores)=6
         AND (SELECT final_fp FROM dq_match_pair_scores)=0
        THEN 'PASS_GOLDEN_MATCHING_FIXTURE'
        ELSE 'FAIL_GOLDEN_MATCHING_FIXTURE'
    END AS result;
~~~

**PASS_GOLDEN_MATCHING_FIXTURE không đồng nghĩa một product production được phép publish.** Nó chỉ cho thấy các queries trên dữ liệu fixture và oracle phù hợp kỳ vọng. DQ release gate vẫn cần kiểm quality rules, source status, consent, reviewer evidence, cluster safety và downstream.


## 9. PostgreSQL: gom cụm, kiểm xung đột và gate

### 9.1. Thành phần liên thông từ AUTO edges

Dùng recursive CTE với **UNION distinct** để tránh lặp vô hạn trên chu trình (tam giác C001,C002,C003).

~~~sql
CREATE TEMP VIEW dq_match_auto_clusters AS
WITH RECURSIVE reach(root_id,profile_id) AS (
    SELECT profile_id,profile_id
    FROM dq_match_profiles
    UNION
    SELECT
        r.root_id,
        CASE
            WHEN e.left_id=r.profile_id THEN e.right_id
            ELSE e.left_id
        END
    FROM reach AS r
    JOIN dq_match_pair_decisions AS e
      ON e.decision='AUTO_MATCH'
     AND (
         e.left_id=r.profile_id
         OR e.right_id=r.profile_id
     )
)
SELECT
    profile_id,min(root_id) AS cluster_anchor
FROM reach
GROUP BY profile_id;
~~~

~~~sql
SELECT
    cluster_anchor,
    array_agg(profile_id ORDER BY profile_id) AS members,
    count(*) AS profiles
FROM dq_match_auto_clusters
GROUP BY cluster_anchor
ORDER BY cluster_anchor;
~~~

Kỳ vọng **8 clusters**: (C001,C002,C003), (C004,C005), (C006), (C007), (C008), (C009), (C010,C011), (C012). Có 5 AUTO pair edges nhưng chỉ 4 successful unions do tam giác đầu có một cạnh thừa.

### 9.2. Graph sau reviewed decisions

~~~sql
CREATE TEMP VIEW dq_match_final_edges AS
SELECT
    left_id,right_id,
    'AUTO_MATCH'::text AS edge_source
FROM dq_match_pair_decisions
WHERE decision='AUTO_MATCH'
UNION ALL
SELECT
    d.left_id,d.right_id,
    'REVIEW_APPROVED'::text
FROM dq_match_pair_decisions AS d
JOIN dq_match_review_ledger AS r
  ON r.left_id=d.left_id
 AND r.right_id=d.right_id
WHERE d.decision='HUMAN_REVIEW'
  AND r.review_decision='APPROVED';
~~~

~~~sql
CREATE TEMP VIEW dq_match_final_clusters AS
WITH RECURSIVE reach(root_id,profile_id) AS (
    SELECT profile_id,profile_id
    FROM dq_match_profiles
    UNION
    SELECT
        r.root_id,
        CASE
            WHEN e.left_id=r.profile_id THEN e.right_id
            ELSE e.left_id
        END
    FROM reach AS r
    JOIN dq_match_final_edges AS e
      ON e.left_id=r.profile_id
      OR e.right_id=r.profile_id
)
SELECT
    profile_id,min(root_id) AS cluster_anchor
FROM reach
GROUP BY profile_id;
~~~

~~~sql
SELECT
    cluster_anchor,
    array_agg(profile_id ORDER BY profile_id) AS members,
    count(*) AS profiles
FROM dq_match_final_clusters
GROUP BY cluster_anchor
ORDER BY cluster_anchor;
~~~

Kỳ vọng **7 clusters**, với anchors C001,C004,C006,C008,C009,C010,C012. **MIN(profile_id)** chỉ dùng làm nhãn tạm trong fixture. Production cần entity ID ổn định có versioned mapping; không tự đổi business identity do hồ sơ mới đến hoặc cluster split.

### 9.3. Guard xung đột ngày sinh toàn cụm

~~~sql
CREATE TEMP VIEW dq_match_cluster_conflicts AS
SELECT
    a.profile_id AS left_id,
    b.profile_id AS right_id,
    ca.cluster_anchor,
    a.birth_date AS birth_left,
    b.birth_date AS birth_right
FROM dq_match_normalized AS a
JOIN dq_match_normalized AS b
  ON a.profile_id<b.profile_id
JOIN dq_match_final_clusters AS ca
  ON ca.profile_id=a.profile_id
JOIN dq_match_final_clusters AS cb
  ON cb.profile_id=b.profile_id
 AND cb.cluster_anchor=ca.cluster_anchor
WHERE a.birth_date IS NOT NULL
  AND b.birth_date IS NOT NULL
  AND a.birth_date<>b.birth_date;
~~~

~~~sql
SELECT * FROM dq_match_cluster_conflicts;
~~~

Kỳ vọng **0 rows**. Đây chỉ là consistency constraint về DOB. Hai người có thể trùng DOB, tên và contact; production cần thêm **cannot-link authoritative evidence**, privacy/tenant boundaries và reviewer audit.


### 9.4. Review completeness và lineage

~~~sql
CREATE TEMP VIEW dq_match_review_guard AS
SELECT
    (
        SELECT count(*)
        FROM dq_match_pair_decisions AS d
        WHERE d.decision='HUMAN_REVIEW'
          AND NOT EXISTS (
              SELECT 1
              FROM dq_match_review_ledger AS r
              WHERE r.left_id=d.left_id
                AND r.right_id=d.right_id
          )
    ) AS pending_reviews,
    (
        SELECT count(*)
        FROM dq_match_review_ledger AS r
        WHERE NOT EXISTS (
            SELECT 1
            FROM dq_match_pair_decisions AS d
            WHERE d.left_id=r.left_id
              AND d.right_id=r.right_id
              AND d.decision='HUMAN_REVIEW'
        )
    ) AS unauthorized_review_edges;
~~~

Nếu reviewer chưa xử lý C006–C007, **pending=1**, chỉ có 8 clusters. Một ledger ghi APPROVED cho cặp bị REJECT không được vượt policy nhờ ghi trực tiếp một dòng review.

### 9.5. Gate vận hành không phụ thuộc gold truth

~~~sql
CREATE TEMP VIEW dq_match_operational_gate AS
SELECT
    CASE
        WHEN (SELECT source_gate
              FROM dq_match_source_guard)
             <> 'READY_FOR_MATCHING'
            THEN (SELECT source_gate
                  FROM dq_match_source_guard)
        WHEN EXISTS (
            SELECT 1 FROM dq_match_profiles
            WHERE (raw_email IS NOT NULL
                   AND btrim(raw_email)='')
               OR (raw_phone IS NOT NULL
                   AND btrim(raw_phone)='')
        )
            THEN 'BLOCKED_INVALID_SOURCE_FIELDS'
        WHEN EXISTS (
            SELECT 1
            FROM dq_match_normalized
            WHERE norm_name IS NULL OR norm_name=''
               OR (raw_phone IS NOT NULL
                   AND norm_phone IS NULL)
        )
            THEN 'BLOCKED_NORMALIZATION'
        WHEN (SELECT unauthorized_review_edges
              FROM dq_match_review_guard)>0
            THEN 'BLOCKED_UNAUTHORIZED_REVIEW'
        WHEN (SELECT pending_reviews
              FROM dq_match_review_guard)>0
            THEN 'HOLD_REVIEW_PENDING'
        WHEN EXISTS (
            SELECT 1 FROM dq_match_cluster_conflicts
        )
            THEN 'BLOCKED_CLUSTER_CONFLICT'
        ELSE 'READY_FOR_GOVERNANCE_REVIEW'
    END AS gate_state;
~~~

~~~sql
SELECT * FROM dq_match_operational_gate;
~~~

Kỳ vọng **READY_FOR_GOVERNANCE_REVIEW**. Đây **không phải quyết định publish**: còn cần consent, quyền truy cập/tenant boundary, identity authority, trường cần hợp nhất, downstream permissions, trạng thái checker, approval và privacy policy. Gold labels **không xuất hiện** trong operational gate.

### 9.6. Oracle cluster và audit hai thời điểm

~~~sql
SELECT
    (SELECT count(DISTINCT cluster_anchor)
     FROM dq_match_auto_clusters) AS auto_clusters,
    (SELECT count(DISTINCT cluster_anchor)
     FROM dq_match_final_clusters) AS final_clusters,
    (SELECT count(*)
     FROM dq_match_cluster_conflicts) AS conflicts,
    (SELECT count(*)
     FROM dq_match_golden_decision_mismatches)
        AS decision_oracle_mismatches;
~~~

Expected **auto8/final7/conflicts0/oracle_mismatches0**. **Cluster count bằng 7 không tự chứng minh đúng**: một over-merge và một under-merge có thể bù nhau về số cụm. Phải so membership/set và pairwise oracle.

~~~text
graph_snapshot=CUST-GRAPH-R1
source_snapshot=CUST-S1
rule_version=CUST-MATCH-V1
included_edges=5_AUTO
pending_review=1
clusters=8
state=HOLD_REVIEW_PENDING

graph_snapshot=CUST-GRAPH-R2
source_snapshot=CUST-S1
review_version=CUST-REVIEW-V1
included_edges=5_AUTO+1_REVIEW_APPROVED
clusters=7
state=READY_FOR_GOVERNANCE_REVIEW
supersedes=CUST-GRAPH-R1
~~~

Không UPDATE lịch sử R1 thành 7 clusters; lưu hai graph snapshots và merge event/evidence history để tái hiện identity link tại từng thời điểm.

## 10. Fault injection: phát hiện false merges và mất evidence

Mỗi SQL mutation chạy trong transaction **BEGIN → truy vấn → ROLLBACK**. Chúng chỉ dùng bảng TEMP của fixture.

### 10.1. Mutation A — shared phone nhưng không cùng người

~~~sql
SELECT
    left_id,right_id,
    phone_same,both_phone_verified,
    name_same,dob_same,
    decision,reason_code
FROM dq_match_pair_decisions
WHERE (left_id='C010' AND right_id='C012')
   OR (left_id='C011' AND right_id='C012');
~~~

Kỳ vọng cả hai là **REJECT/DOB_CONFLICT**. Nếu thay policy bằng **phone_equal => AUTO** sẽ phát sinh 2 false links. Khi đã union C010/C011, chỉ một false edge nối C012 cũng đủ làm **cả cluster 3 người sai**.

### 10.2. Mutation B — nguồn thiếu C003

~~~sql
BEGIN;

DELETE FROM dq_match_profiles
WHERE profile_id='C003';

SELECT * FROM dq_match_source_guard;
SELECT count(*) FROM dq_match_candidate_features;

ROLLBACK;
~~~

Kỳ vọng source_gate **BLOCKED_SOURCE_POPULATION**, observed11, missing1. Nếu chỉ đo candidate AUTO sau khi đã làm mất C003, số match giảm có thể bị diễn giải sai là “ít hồ sơ trùng hơn”. Source population phải kiểm **trước**.

### 10.3. Mutation C — email chưa verified biến mất

~~~sql
BEGIN;

UPDATE dq_match_profiles
SET raw_email=NULL
WHERE profile_id='C006';

SELECT *
FROM dq_match_golden_decision_mismatches
WHERE left_id='C006' AND right_id='C007';

SELECT * FROM dq_match_review_guard;

ROLLBACK;
~~~

C006/C007 không còn shared candidate key, nên **gold review pair mất khỏi actual**; FULL JOIN oracle phát hiện expected-only pair. Review ledger trở thành orphan đối với matcher → **unauthorized_review_edges=1**, operational gate BLOCKED_UNAUTHORIZED_REVIEW.

### 10.4. Mutation D — reviewer chưa kết luận

~~~sql
BEGIN;

DELETE FROM dq_match_review_ledger
WHERE left_id='C006' AND right_id='C007';

SELECT * FROM dq_match_review_guard;
SELECT count(DISTINCT cluster_anchor)
FROM dq_match_final_clusters;
SELECT * FROM dq_match_operational_gate;

ROLLBACK;
~~~

Kỳ vọng **pending_reviews1, clusters8, gate HOLD_REVIEW_PENDING**. Không “tự APPROVE” do email giống nhau hoặc đếm 8 clusters là lỗi cần sửa bằng cách bỏ qua người duyệt.

### 10.5. Mutation E — source chưa FINAL

~~~sql
BEGIN;

UPDATE dq_match_snapshot
SET source_final=false
WHERE snapshot_id='CUST-S1';

SELECT * FROM dq_match_source_guard;
SELECT * FROM dq_match_operational_gate;

ROLLBACK;
~~~

Kỳ vọng **HOLD_SOURCE_NOT_FINAL**. Tập 12 rows có mặt không đảm bảo source snapshot đã qua watermark, reference và correction-window.

### 10.6. Mutation F — reviewer phê duyệt cặp bị REJECT

~~~sql
BEGIN;

INSERT INTO dq_match_review_ledger VALUES (
    'C010','C012','APPROVED',
    'identity-reviewer',
    'evidence://synthetic-review/WRONG',
    '2026-11-20 12:40:00+00',
    'CUST-REVIEW-V1'
);

SELECT * FROM dq_match_review_guard;
SELECT * FROM dq_match_operational_gate;

ROLLBACK;
~~~

Kỳ vọng **unauthorized_review_edges=1**, gate **BLOCKED_UNAUTHORIZED_REVIEW**. Review không hợp thức hóa một hard contradiction bằng cách ghi trực tiếp vào ledger của matcher.

### 10.7. Mutation G — giả mạo verified status và thuộc tính nguồn

~~~sql
BEGIN;

UPDATE dq_match_profiles
SET raw_name='VO THU HA',
    birth_date=date '1991-01-15',
    phone_verified=true
WHERE profile_id='C012';

UPDATE dq_match_profiles
SET phone_verified=true
WHERE profile_id IN ('C010','C011');

SELECT left_id,right_id,decision,reason_code
FROM dq_match_pair_decisions
WHERE right_id='C012';

SELECT *
FROM dq_match_golden_decision_mismatches
ORDER BY left_id,right_id;

ROLLBACK;
~~~

Trong fixture sau mutation, hai cặp C010–C012/C011–C012 **có thể bị AUTO_MATCH** do name,DOB,verified phone đều bị sửa đồng bộ. Golden oracle độc lập phải bắt false merges. Operational checks chỉ so **tính nhất quán nội tại các field đã đọc**, không tự biết một nguồn bị sửa sai có chủ ý. Production cần immutable raw snapshot, signed identity proofs, access controls và independent cannot-link/reference evidence; đây là giới hạn của rule-based matching.

### 10.8. Mutation H — sai định dạng phone

~~~sql
BEGIN;

UPDATE dq_match_profiles
SET raw_phone='not-a-phone'
WHERE profile_id='C004';

SELECT profile_id,raw_phone,norm_phone
FROM dq_match_normalized
WHERE profile_id='C004';

SELECT * FROM dq_match_operational_gate;
SELECT * FROM dq_match_golden_decision_mismatches;

ROLLBACK;
~~~

C004 norm_phone=NULL, gate **BLOCKED_NORMALIZATION**, C004–C005 mất candidate, golden mismatch. Không nên chuyển invalid phone thành null rồi tuyên bố không có duplicate nữa.

### 10.9. Mutation I — duplicate delivery khác duplicate customer

~~~sql
CREATE TEMP VIEW dq_match_attempts_demo AS
SELECT profile_id FROM dq_match_profiles
UNION ALL
SELECT 'C001'::text;

SELECT
    count(*) AS received_attempts,
    count(DISTINCT profile_id) AS logical_profiles
FROM dq_match_attempts_demo;
~~~

Kỳ vọng **13 attempts, 12 unique logical profiles**. Đừng giải quyết duplicate delivery bằng việc gộp C001 với người khác hoặc cộng attempts vào population. Cần stable event ID, ingestion idempotency và nguồn đã FINAL.

### 10.10. Mutation J — blocking bỏ sót vì liên hệ đổi

~~~text
Source correction C003:
  email=NULL
  phone đổi sang số mới đã xác minh
  name=Nguyen Van An
  DOB=1990-04-12

Nếu chỉ block bằng email/phone:
  C001–C003 và C002–C003 có thể biến mất khỏi candidates,
  dù gold cùng người.
  Một ngày score đẹp hơn vì ít candidates không phải
  là bằng chứng matching chính xác hơn.
~~~

Bài này là **mutation reasoning**, không UPDATE fixture thật. Giải pháp: theo dõi historical verified contact, trusted cross-system ID, policy-approved secondary blocks, candidate recall tests và source correction lineage; không auto merge chỉ bằng tên+DOB.


## 11. Java 17: matching có kiểu và cluster guard

Chương trình sau **tự chứa**, dùng Java 17 standard library, không cần Maven/Gradle. Hãy ghép **ba đoạn Java ở 11.1, 11.2 và 11.3** theo thứ tự thành một file **CustomerProfileResolutionInspector.java**. Đoạn thứ nhất mở class, đoạn cuối đóng class. Chương trình là **giả lập offline**; không tự gọi hệ thống khách hàng hay publish merged identities.

### 11.1. Domain records, fixture và canonicalization

~~~java
import java.text.Normalizer;
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;

public final class CustomerProfileResolutionInspector {

    enum Decision {
        AUTO_MATCH, HUMAN_REVIEW, REJECT
    }

    record Profile(
        String id,
        String system,
        String rawName,
        String rawEmail,
        boolean emailVerified,
        String rawPhone,
        boolean phoneVerified,
        LocalDate birthDate
    ) {}

    record Canonical(
        Profile raw,
        String nameKey,
        String emailKey,
        String phoneKey
    ) {
        String id() {
            return raw.id();
        }
    }

    record PairDecision(
        String left,
        String right,
        Decision decision,
        String reason
    ) {
        String key() {
            return left+"|"+right;
        }
    }

    record Expected(
        Decision decision,
        String reason
    ) {}

    record Score(
        int tp,int fp,int fn,int tn
    ) {
        int total() {
            return tp+fp+fn+tn;
        }
    }

    static final String SOURCE_SNAPSHOT = "CUST-S1";
    static final String NORM_VERSION = "CUST-NORM-V1";
    static final String MATCH_VERSION = "CUST-MATCH-V1";

    static void check(boolean condition,String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    static Profile p(
        String id,String system,String name,
        String email,boolean emailVerified,
        String phone,boolean phoneVerified,
        String birthDate
    ) {
        return new Profile(
            id,system,name,email,emailVerified,
            phone,phoneVerified,LocalDate.parse(birthDate)
        );
    }

    static List<Profile> fixture() {
        return List.of(
            p("C001","CRM","Nguyễn Văn An",
              "an.nguyen@example.test",true,
              "+84 912 345 678",true,"1990-04-12"),

            p("C002","APP","NGUYEN VAN AN",
              " AN.NGUYEN@EXAMPLE.TEST ",true,
              "0912-345-678",true,"1990-04-12"),

            p("C003","POS","Nguyen Van An",
              null,false,"0912 345 678",true,
              "1990-04-12"),

            p("C004","CRM","Trần Thị Bình",
              "binh.tran@example.test",true,
              "+84 987 654 321",true,"1985-09-02"),

            p("C005","WEB","TRAN THI BINH",
              null,false,"0987 654 321",true,
              "1985-09-02"),

            p("C006","CRM","Lê Minh Châu",
              "chau.le@example.test",false,
              null,false,"1993-02-20"),

            p("C007","APP","LE MINH CHAU",
              "CHAU.LE@EXAMPLE.TEST",false,
              null,false,"1993-02-20"),

            p("C008","CRM","Phạm Quốc Dũng",
              "dung.pham@example.test",true,
              "0933 444 555",true,"1988-07-07"),

            p("C009","POS","Hoàng Mai",
              "mai.hoang@example.test",true,
              "0966 777 888",true,"1994-12-01"),

            p("C010","CRM","Võ Thu Hà",
              "ha.vo@example.test",true,
              "0900 000 001",false,"1991-01-15"),

            p("C011","WEB","VO THU HA",
              "HA.VO@EXAMPLE.TEST",true,
              "+84 900 000 001",false,"1991-01-15"),

            p("C012","POS","Đặng Kim Lan",
              "lan.dang@example.test",true,
              "0900-000-001",false,"1976-03-09")
        );
    }

    static String nameKey(String input) {
        if (input==null) {
            return null;
        }
        // NFD removes combining marks on vowels.
        // Đ/đ is not decomposed by NFD.
        String decomposed=Normalizer.normalize(
            input,Normalizer.Form.NFD);

        String withoutMarks=decomposed.replaceAll(
            "\\p{M}+","");

        String key=withoutMarks
            .replace('Đ','D').replace('đ','d')
            .toLowerCase(Locale.ROOT)
            .strip().replaceAll("\\s+"," ");

        return key.isEmpty() ? null : key;
    }

    static String emailKey(String input) {
        if (input==null) {
            return null;
        }
        String key=input.strip()
            .toLowerCase(Locale.ROOT);
        return key.isEmpty() ? null : key;
    }

    static String phoneKey(String input) {
        if (input==null) {
            return null;
        }
        String digits=input.replaceAll("[^0-9]","");

        if (digits.matches("84[35789][0-9]{8}")) {
            return "0"+digits.substring(2);
        }
        if (digits.matches("0[35789][0-9]{8}")) {
            return digits;
        }
        return null; // Explicit invalid format for rule.
    }

    static Canonical normalize(Profile row) {
        return new Canonical(
            row,nameKey(row.rawName()),
            emailKey(row.rawEmail()),
            phoneKey(row.rawPhone()));
    }

    static Map<String,Canonical> canonicalMap(
            List<Profile> profiles) {
        Map<String,Canonical> result=new TreeMap<>();

        for (Profile p : profiles) {
            check(result.put(p.id(),normalize(p))==null,
                "Duplicate profile ID: "+p.id());
        }
        return Map.copyOf(result);
    }

    static Set<String> expectedIds() {
        // Independent fixture manifest, not derived from raw.
        return Set.of(
            "C001","C002","C003","C004","C005",
            "C006","C007","C008","C009","C010",
            "C011","C012");
    }

    static boolean matchesManifest(
            List<Profile> profiles,Set<String> manifest) {
        Set<String> seen=new HashSet<>();
        for (Profile p : profiles) {
            if (!seen.add(p.id())) {
                return false;
            }
        }
        return seen.size()==profiles.size()
            && seen.equals(manifest);
    }

    static Map<String,String> gold() {
        // Test-only independent labels; NEVER feed to matcher.
        return Map.ofEntries(
            Map.entry("C001","E-A"),
            Map.entry("C002","E-A"),
            Map.entry("C003","E-A"),
            Map.entry("C004","E-B"),
            Map.entry("C005","E-B"),
            Map.entry("C006","E-C"),
            Map.entry("C007","E-C"),
            Map.entry("C008","E-D"),
            Map.entry("C009","E-E"),
            Map.entry("C010","E-F"),
            Map.entry("C011","E-F"),
            Map.entry("C012","E-G")
        );
    }
~~~

**Giới hạn:** chuẩn hóa tên NFD+strip combining marks có thể gây false positives giữa từ/tên có dấu nghĩa khác. Email lowercase trong bài chỉ là policy fixture, phone regex chỉ hỗ trợ một dạng di động Việt Nam. Production phải xử lý international phone, Unicode peculiarities, homonyms, verified contact ownership và chính sách riêng theo locale.

### 11.2. Candidate generation, reason-coded classifier và oracle

~~~java
    static boolean sameNonNull(String a,String b) {
        return a!=null && a.equals(b);
    }

    static boolean isCandidate(Canonical a,Canonical b) {
        return sameNonNull(a.emailKey(),b.emailKey())
            || sameNonNull(a.phoneKey(),b.phoneKey());
    }

    static PairDecision decide(Canonical a,Canonical b) {
        check(a.id().compareTo(b.id())<0,
            "Pair IDs must be ordered");

        boolean emailSame=sameNonNull(
            a.emailKey(),b.emailKey());
        boolean phoneSame=sameNonNull(
            a.phoneKey(),b.phoneKey());
        boolean nameSame=sameNonNull(
            a.nameKey(),b.nameKey());

        boolean dobSame=a.raw().birthDate()!=null
            && a.raw().birthDate().equals(
                b.raw().birthDate());

        boolean dobConflict=a.raw().birthDate()!=null
            && b.raw().birthDate()!=null
            && !a.raw().birthDate().equals(
                b.raw().birthDate());

        boolean verifiedEmail=emailSame
            && a.raw().emailVerified()
            && b.raw().emailVerified();

        boolean verifiedPhone=phoneSame
            && a.raw().phoneVerified()
            && b.raw().phoneVerified();

        if (dobConflict) {
            return new PairDecision(
                a.id(),b.id(),Decision.REJECT,
                "DOB_CONFLICT");
        }

        if (nameSame && dobSame
                && verifiedEmail && verifiedPhone) {
            return new PairDecision(
                a.id(),b.id(),Decision.AUTO_MATCH,
                "VERIFIED_EMAIL_AND_PHONE");
        }
        if (nameSame && dobSame && verifiedPhone) {
            return new PairDecision(
                a.id(),b.id(),Decision.AUTO_MATCH,
                "VERIFIED_PHONE");
        }
        if (nameSame && dobSame && verifiedEmail) {
            return new PairDecision(
                a.id(),b.id(),Decision.AUTO_MATCH,
                "VERIFIED_EMAIL");
        }
        if (nameSame && dobSame && emailSame) {
            return new PairDecision(
                a.id(),b.id(),Decision.HUMAN_REVIEW,
                "UNVERIFIED_EMAIL_REVIEW");
        }
        if (nameSame && dobSame && phoneSame) {
            return new PairDecision(
                a.id(),b.id(),Decision.HUMAN_REVIEW,
                "UNVERIFIED_PHONE_REVIEW");
        }
        return new PairDecision(
            a.id(),b.id(),Decision.REJECT,
            "INSUFFICIENT_EVIDENCE");
    }

    static List<PairDecision> candidates(
            Map<String,Canonical> profiles) {
        List<String> ids=new ArrayList<>(
            profiles.keySet());
        ids.sort(Comparator.naturalOrder());
        List<PairDecision> result=new ArrayList<>();

        for (int i=0;i<ids.size();i++) {
            for (int j=i+1;j<ids.size();j++) {
                Canonical a=profiles.get(ids.get(i));
                Canonical b=profiles.get(ids.get(j));

                if (isCandidate(a,b)) {
                    result.add(decide(a,b));
                }
            }
        }
        return List.copyOf(result);
    }

    static Map<String,Expected> goldenDecisions() {
        return Map.ofEntries(
            Map.entry("C001|C002",new Expected(
                Decision.AUTO_MATCH,
                "VERIFIED_EMAIL_AND_PHONE")),
            Map.entry("C001|C003",new Expected(
                Decision.AUTO_MATCH,"VERIFIED_PHONE")),
            Map.entry("C002|C003",new Expected(
                Decision.AUTO_MATCH,"VERIFIED_PHONE")),
            Map.entry("C004|C005",new Expected(
                Decision.AUTO_MATCH,"VERIFIED_PHONE")),
            Map.entry("C006|C007",new Expected(
                Decision.HUMAN_REVIEW,
                "UNVERIFIED_EMAIL_REVIEW")),
            Map.entry("C010|C011",new Expected(
                Decision.AUTO_MATCH,"VERIFIED_EMAIL")),
            Map.entry("C010|C012",new Expected(
                Decision.REJECT,"DOB_CONFLICT")),
            Map.entry("C011|C012",new Expected(
                Decision.REJECT,"DOB_CONFLICT"))
        );
    }

    static void checkGolden(
            List<PairDecision> actual,
            Map<String,Expected> expected) {
        Map<String,PairDecision> found=new HashMap<>();

        for (PairDecision d : actual) {
            check(found.put(d.key(),d)==null,
                "Duplicate pair decision");
        }
        check(found.keySet().equals(expected.keySet()),
            "Blocking candidates differ from golden set");

        for (Map.Entry<String,Expected> item :
                expected.entrySet()) {
            PairDecision d=found.get(item.getKey());
            Expected gold=item.getValue();

            check(d.decision()==gold.decision()
                  && d.reason().equals(gold.reason()),
                  "Golden mismatch: "+item.getKey());
        }
    }

    static Score score(
            Map<String,Canonical> profiles,
            List<PairDecision> decisions,
            Map<String,String> gold,
            Set<String> reviewApproved) {

        Map<String,PairDecision> byPair=new HashMap<>();
        for (PairDecision d : decisions) {
            byPair.put(d.key(),d);
        }

        List<String> ids=new ArrayList<>(
            profiles.keySet());
        ids.sort(Comparator.naturalOrder());

        int tp=0,fp=0,fn=0,tn=0;
        for (int i=0;i<ids.size();i++) {
            for (int j=i+1;j<ids.size();j++) {
                String key=ids.get(i)+"|"+ids.get(j);
                PairDecision d=byPair.get(key);

                boolean predicted=d!=null
                    && (
                        d.decision()==Decision.AUTO_MATCH
                        || (d.decision()
                            ==Decision.HUMAN_REVIEW
                          && reviewApproved.contains(key))
                    );

                boolean samePerson=gold.get(
                    ids.get(i)).equals(gold.get(ids.get(j)));

                if (predicted && samePerson) {
                    tp++;
                } else if (predicted) {
                    fp++;
                } else if (samePerson) {
                    fn++;
                } else {
                    tn++;
                }
            }
        }
        return new Score(tp,fp,fn,tn);
    }
~~~

**Lưu ý:** score tính trên **66 pairs**, không chỉ 8 candidates. Chỉ có gold labels để tính TP/FP/FN/TN trong **bài test**; production phải lấy nhãn từ nguồn kiểm chứng độc lập và không dùng gold để ra match decisions. Đối với graph thực, còn phải tính **pair relationships suy ra từ cluster transitive closure**, không chỉ các edges trực tiếp.


### 11.3. Union-find, guard, mutations và main

~~~java
    static final class Groups {
        final Map<String,String> parent=new TreeMap<>();

        Groups(Set<String> ids) {
            for (String id : ids) {
                parent.put(id,id);
            }
        }

        String find(String id) {
            String p=parent.get(id);
            check(p!=null,"Unknown cluster member "+id);

            if (!p.equals(id)) {
                String root=find(p);
                parent.put(id,root);
                return root;
            }
            return p;
        }

        boolean union(String a,String b) {
            String rootA=find(a);
            String rootB=find(b);

            if (rootA.equals(rootB)) {
                return false;
            }

            // Chọn root nhỏ nhất chỉ cho fixture.
            if (rootA.compareTo(rootB)<0) {
                parent.put(rootB,rootA);
            } else {
                parent.put(rootA,rootB);
            }
            return true;
        }

        int count() {
            Set<String> roots=new HashSet<>();
            for (String id : parent.keySet()) {
                roots.add(find(id));
            }
            return roots.size();
        }
    }

    static boolean canUnionWithoutDobConflict(
            Groups groups,
            String left,String right,
            Map<String,Canonical> profiles) {

        String rootLeft=groups.find(left);
        String rootRight=groups.find(right);

        if (rootLeft.equals(rootRight)) {
            return true;
        }

        // Kiểm mọi cặp thành viên giữa hai clusters.
        for (Canonical a : profiles.values()) {
            if (!groups.find(a.id()).equals(rootLeft)) {
                continue;
            }
            for (Canonical b : profiles.values()) {
                if (!groups.find(b.id()).equals(rootRight)) {
                    continue;
                }
                LocalDate da=a.raw().birthDate();
                LocalDate db=b.raw().birthDate();
                if (da!=null && db!=null
                        && !da.equals(db)) {
                    return false;
                }
            }
        }
        return true;
    }

    static int unionAuto(
            Groups groups,
            List<PairDecision> decisions,
            Map<String,Canonical> profiles) {

        int merged=0;
        for (PairDecision d : decisions) {
            if (d.decision()!=Decision.AUTO_MATCH) {
                continue;
            }

            check(canUnionWithoutDobConflict(
                    groups,d.left(),d.right(),profiles),
                "Cluster-level contradiction for "
                  + d.key());

            if (groups.union(d.left(),d.right())) {
                merged++;
            }
        }
        return merged;
    }

    static int unionReviewed(
            Groups groups,
            List<PairDecision> decisions,
            Set<String> approved,
            Map<String,Canonical> profiles) {

        int merged=0;
        for (PairDecision d : decisions) {
            if (d.decision()!=Decision.HUMAN_REVIEW
                || !approved.contains(d.key())) {
                continue;
            }

            check(canUnionWithoutDobConflict(
                    groups,d.left(),d.right(),profiles),
                "Review cannot override cluster conflict");

            if (groups.union(d.left(),d.right())) {
                merged++;
            }
        }
        return merged;
    }

    static int clusterPairCount(
            Groups groups,
            Map<String,String> gold,
            boolean countCrossPerson) {

        List<String> ids=new ArrayList<>(gold.keySet());
        ids.sort(Comparator.naturalOrder());
        int total=0;

        for (int i=0;i<ids.size();i++) {
            for (int j=i+1;j<ids.size();j++) {
                String a=ids.get(i);
                String b=ids.get(j);

                boolean sameCluster=groups.find(a)
                    .equals(groups.find(b));
                boolean samePerson=gold.get(a)
                    .equals(gold.get(b));

                if (sameCluster
                    && (countCrossPerson != samePerson)) {
                    total++;
                }
            }
        }
        return total;
    }

    static void assertScore(
            Score score,int tp,int fp,int fn,int tn,
            String label) {
        check(
            score.tp()==tp && score.fp()==fp
            && score.fn()==fn && score.tn()==tn
            && score.total()==66,
            label + " score=" + score);
    }

    public static void main(String[] args) {
        List<Profile> raw=fixture();
        Set<String> manifest=expectedIds();

        check(matchesManifest(raw,manifest),
            "Source must include all 12 logical IDs");
        check(raw.size()==12,
            "12 synthetic profiles");

        Map<String,Canonical> profiles=
            canonicalMap(raw);
        Map<String,String> truth=gold();

        check(profiles.get("C001").nameKey()
                .equals("nguyen van an"),
            "Vietnamese diacritics must normalize");
        check(profiles.get("C001").emailKey()
                .equals(profiles.get("C002").emailKey()),
            "Email case and whitespace normalize");
        check(profiles.get("C001").phoneKey()
                .equals("0912345678")
              && profiles.get("C004").phoneKey()
                .equals("0987654321"),
            "Country code and punctuation normalize");
        check(profiles.get("C006").phoneKey()==null
              && profiles.get("C003").emailKey()==null,
            "Missing attributes stay missing");

        List<PairDecision> pairs=candidates(profiles);
        check(pairs.size()==8,
            "Blocking yields 8 candidate pairs");
        checkGolden(pairs,goldenDecisions());

        long autoCount=pairs.stream().filter(
            p -> p.decision()==Decision.AUTO_MATCH
        ).count();
        long reviewCount=pairs.stream().filter(
            p -> p.decision()==Decision.HUMAN_REVIEW
        ).count();
        long rejectCount=pairs.stream().filter(
            p -> p.decision()==Decision.REJECT
        ).count();

        check(autoCount==5 && reviewCount==1
              && rejectCount==2,
            "5 AUTO / 1 REVIEW / 2 REJECT");

        Score autoScore=score(
            profiles,pairs,truth,Set.of());
        assertScore(autoScore,5,0,1,60,
            "AUTO-only pairwise");

        // Reviewer approval là fixture độc lập
        // với gold table; không tự đọc gold để duyệt.
        Set<String> approved=Set.of("C006|C007");
        Score finalScore=score(
            profiles,pairs,truth,approved);
        assertScore(finalScore,6,0,0,60,
            "Post-review pairwise");

        Groups autoGroups=new Groups(manifest);
        int successfulAuto=unionAuto(
            autoGroups,pairs,profiles);

        check(successfulAuto==4
              && autoGroups.count()==8,
            "AUTO graph has 8 clusters");
        check(clusterPairCount(
                autoGroups,truth,false)==5,
            "AUTO graph implies 5 true pairs");
        check(clusterPairCount(
                autoGroups,truth,true)==0,
            "AUTO graph must have no cross-person pair");

        Groups finalGroups=new Groups(manifest);
        int mergedAuto=unionAuto(
            finalGroups,pairs,profiles);
        int mergedReview=unionReviewed(
            finalGroups,pairs,approved,profiles);

        check(mergedAuto==4 && mergedReview==1,
            "4 automatic + 1 reviewed successful unions");
        check(finalGroups.count()==7,
            "Final graph has 7 clusters");
        check(clusterPairCount(
                finalGroups,truth,false)==6,
            "Final graph implies 6 true pairs");
        check(clusterPairCount(
                finalGroups,truth,true)==0,
            "Final graph has no false co-membership");

        // Shared unverified contact cannot auto-match.
        for (PairDecision d : pairs) {
            if (d.right().equals("C012")
                && (d.left().equals("C010")
                    || d.left().equals("C011"))) {
                check(d.decision()==Decision.REJECT
                      && d.reason().equals("DOB_CONFLICT"),
                    "Shared phone must not cause false merge");
            }
        }

        // Mutation: ngắt C003 khỏi expected source.
        List<Profile> dropped=raw.stream()
            .filter(p -> !p.id().equals("C003"))
            .toList();
        check(!matchesManifest(dropped,manifest),
            "Dropped profile must fail manifest gate");

        // Mutation: bypass cluster policy with a bad edge.
        Groups falseBridge=new Groups(manifest);
        unionAuto(falseBridge,pairs,profiles);
        check(!canUnionWithoutDobConflict(
                falseBridge,"C010","C012",profiles),
            "DOB conflict stops C012 from joining E-F");

        // Deliberately bypass guard to show harm.
        falseBridge.union("C010","C012");
        check(clusterPairCount(
                falseBridge,truth,true)==2,
            "One bad bridge creates two false pairs");

        // Mutation: source fields and verification are
        // falsified coherently. Only independent oracle
        // can reveal that truth labels did not change.
        List<Profile> tampered=new ArrayList<>();
        for (Profile p : raw) {
            if (p.id().equals("C012")) {
                tampered.add(new Profile(
                    p.id(),p.system(),
                    "VO THU HA",p.rawEmail(),
                    p.emailVerified(),p.rawPhone(),true,
                    LocalDate.parse("1991-01-15")));
            } else if (p.id().equals("C010")
                    || p.id().equals("C011")) {
                tampered.add(new Profile(
                    p.id(),p.system(),p.rawName(),
                    p.rawEmail(),p.emailVerified(),
                    p.rawPhone(),true,p.birthDate()));
            } else {
                tampered.add(p);
            }
        }

        Map<String,Canonical> tamperedNorm=
            canonicalMap(tampered);
        List<PairDecision> tamperedPairs=
            candidates(tamperedNorm);
        Score tamperedAuto=score(
            tamperedNorm,tamperedPairs,truth,Set.of());

        assertScore(tamperedAuto,5,2,1,58,
            "Falsified verified phone must add FP2");

        System.out.println(
            "SOURCE=12 PROFILES GOLD_ENTITIES=7");
        System.out.println(
            "ALL_PAIRS=66 GOLD_POSITIVES=6");
        System.out.println(
            "CANDIDATES=8 AUTO=5 REVIEW=1 REJECT=2");
        System.out.println(
            "AUTO_SCORE=TP5_FP0_FN1_TN60");
        System.out.println(
            "REVIEWED_SCORE=TP6_FP0_FN0_TN60");
        System.out.println(
            "AUTO_CLUSTERS=8 FINAL_CLUSTERS=7");
        System.out.println(
            "FALSE_BRIDGE_CROSS_PERSON_PAIRS=2");
        System.out.println(
            "MUTATIONS=DROPPED_RECORD_AND_TAMPERING_DETECTED");
        System.out.println(
            "GOLDEN_PAIR_ORACLE=PASS");
    }
}
~~~

### 11.4. Expected console output

~~~text
SOURCE=12 PROFILES GOLD_ENTITIES=7
ALL_PAIRS=66 GOLD_POSITIVES=6
CANDIDATES=8 AUTO=5 REVIEW=1 REJECT=2
AUTO_SCORE=TP5_FP0_FN1_TN60
REVIEWED_SCORE=TP6_FP0_FN0_TN60
AUTO_CLUSTERS=8 FINAL_CLUSTERS=7
FALSE_BRIDGE_CROSS_PERSON_PAIRS=2
MUTATIONS=DROPPED_RECORD_AND_TAMPERING_DETECTED
GOLDEN_PAIR_ORACLE=PASS
~~~

Đây là **kết quả kỳ vọng từ fixture**, không phải chứng nhận chương trình đã được biên dịch/chạy hay đạt hiệu năng production. Mô hình Java không sử dụng PII thật, không làm bất kỳ merge vật lý nào; muốn sản xuất phải bổ sung IAM, secure evidence, typed input parser, lookup consistency, reviewer API, event history, transactional publication và rollback.

### 11.5. Lưu ý về union-find trong sản phẩm thật

- Union-find chỉ giải bài toán connected components khi **tập edges đáng tin và được phép bắc cầu**. Không thay cluster-level policy/authority.
- **Entity ID** trong production không nên mặc định là min profile ID vì khi tách/merge/correction nó có thể thay đổi hoặc lộ thông tin nguồn.
- Khi review DENIED, lưu cannot-link để không bị một edge khác nối gián tiếp vào cluster.
- Khi có false merge, **undo union-find trên bản đồ đã mutate không đơn giản**; cần rebuild từ immutable approved edges, event-sourcing và versioned entity mappings.
- Cần kiểm **member-level consent, tenant boundaries, ownership, DOB conflict và identity proof** trước mỗi union, không chỉ so ngày sinh.
- **Pairwise scores** chỉ đo direct predictions; khi graph có nhiều transitive edges, phải đo pairwise co-membership của tất cả members như code clusterPairCount.


## 12. Sau đối sánh: survivor record và field-level provenance

### 12.1. Match đúng không có nghĩa được phép xóa các profiles cũ

Ngay cả khi C001/C002/C003 cùng người, các hồ sơ có thể giữ vai trò khác nhau: một account dùng để đăng nhập, một tài khoản bán hàng, một hệ thống tích điểm. **Entity linking logic** và **physical merge** là hai quyết định khác biệt.

Một product an toàn có thể xuất:

~~~text
entity_id                 ENTITY-0001 (stable, versioned)
entity_graph_snapshot     CUST-GRAPH-R2
member_profiles           [C001,C002,C003]
link_reason               VERIFIED_PHONE / VERIFIED_EMAIL
link_policy_version       CUST-MATCH-V1
source_snapshot           CUST-S1
review_state              RESOLVED
entity_visibility_policy  TENANT-SCOPED
published_at              only after explicit governance approval
~~~

Các source profile giữ nguyên profile_id và nguyên bản. Mapping **(profile_id, entity_id, graph_revision)** có thể cập nhật qua versioned event log; downstream consumers phải biết revision và hành vi khi unmerge.

### 12.2. Không dùng “latest wins” cho mọi field

| Field | Ưu tiên theo ví dụ | Vì sao |
|---|---|---|
| Preferred display name | Verified/trusted CRM identity source | C001 có dấu, dễ hiển thị đúng |
| Email contact | Verified email có consent/freshness, chưa bị revoke | C001/C002 có email giống canonical |
| Phone | Verified ownership và effective time | Không dùng C010/C011/C012 unverified shared phone làm unique ID |
| Birth date | Trusted identity proof, theo quy tắc mâu thuẫn | DOB có thể bị sửa sai; cần provenance |
| Address | Shipping address thuộc từng order/effective period | Không tự gộp mọi địa chỉ thành một “địa chỉ đúng” |
| Consent | Theo scope/source/purpose và thời điểm | Merge không nâng quyền hoặc tạo consent giả |
| Risk/fraud flag | Có owner, retention, legal basis và policy | Không tự lan cờ nhạy cảm vì graph match uncertain |

**Survivorship** là một bước **field-by-field** với owner, version và provenance; không tự dùng max(updated_at) vì nguồn mới hơn có thể không đáng tin hơn, hoặc đã bị mask/redacted.

### 12.3. SQL minh họa chọn email có provenance

Chỉ trên fixture synthetic, chọn email theo verified status và source priority. Với dữ liệu thật, phải kiểm contact ownership, consent, use-case, revocation và quyền hiển thị.

~~~sql
CREATE TEMP VIEW dq_match_survivor_email_demo AS
WITH ranked AS (
    SELECT
        c.cluster_anchor,
        p.profile_id,
        p.source_system,
        p.raw_email,
        p.email_verified,
        p.source_updated_at,
        row_number() OVER (
            PARTITION BY c.cluster_anchor
            ORDER BY
                p.email_verified DESC,
                CASE p.source_system
                    WHEN 'CRM' THEN 0
                    WHEN 'APP' THEN 1
                    WHEN 'WEB' THEN 2
                    ELSE 3
                END,
                p.source_updated_at DESC,
                p.profile_id
        ) AS source_rank
    FROM dq_match_final_clusters AS c
    JOIN dq_match_profiles AS p
      ON p.profile_id=c.profile_id
    WHERE p.raw_email IS NOT NULL
      AND btrim(p.raw_email)<>''
)
SELECT
    cluster_anchor,
    profile_id AS chosen_source_profile,
    raw_email AS chosen_raw_email,
    email_verified,
    CASE
        WHEN email_verified
            THEN 'VERIFIED_EMAIL_CANDIDATE'
        ELSE 'PENDING_VERIFICATION'
    END AS verification_state
FROM ranked
WHERE source_rank=1;
~~~

~~~sql
SELECT
    cluster_anchor,
    chosen_source_profile,
    email_verified,
    verification_state
FROM dq_match_survivor_email_demo
ORDER BY cluster_anchor;
~~~

**Không in email thực** trong dashboard; fixture query chỉ hiển thị profile IDs và trạng thái. Với cluster E-C, C006/C007 có email trùng nhưng chưa verified, nên status là **PENDING_VERIFICATION**. Không nâng nó thành verified email chỉ vì reviewer đã APPROVE **identity match**.

### 12.4. Provenance phải giữ từng trường

~~~text
entity_snapshot / entity_id / field_name
canonical_value_ref / source_profile_id / source_field_path
source_record_version / verification_proof_ref
business_effective_at / source_updated_at / evaluated_at
normalization_version / survivorship_policy_version
selection_reason / confidence_or_state
consumer_scope / consent_policy_version / retention_class
reviewer_id / approval_id / supersedes_selection_id
~~~

Một câu trả lời “đã gộp xong” không đủ nếu consumer không biết **email đến từ hồ sơ nào, vào lúc nào và có được phép dùng cho mục đích nào**.

## 13. Vận hành pipeline và quản trị thay đổi

### 13.1. End-to-end workflow

~~~mermaid
flowchart TD
    A["Independent source manifest + FINAL snapshot"] --> B["Raw profiling and schema checks"]
    B --> C["Versioned normalization, preserve raw"]
    C --> D["Blocking + candidate coverage"]
    D --> E["Pair features + reason-coded decisions"]
    E --> F["AUTO edges and cluster guard"]
    E --> G["HUMAN_REVIEW queue"]
    G --> H["Approved / Denied signed decisions"]
    H --> I["Versioned graph components"]
    F --> I
    I --> J["Cluster conflicts and provenance QA"]
    J --> K{"Consent / safety / release gates?"}
    K -->|No| L["HOLD, quarantine, incident"]
    K -->|Yes| M["Publish mapping + consumer contracts"]
    L --> N["Correction, replay, unmerge"]
    N --> A
~~~

### 13.2. Giữ nhiều lớp trạng thái, không gộp thành một boolean

- **Data state:** source FINAL/NOT_FINAL, expected-ID coverage, raw field validity.
- **Pair state:** AUTO/REVIEW/REJECT/UNKNOWN_SOURCE, reason, evidence.
- **Review state:** pending/approved/denied/error, reviewer, reference version.
- **Cluster state:** provisional/validated/conflict/unmerge-pending.
- **Governance decision:** approved/restricted/held/denied, consent/privacy purpose.
- **Publication state:** not published/published/superseded/rollback, consumer acknowledgments.

Một pair AUTO được đánh giá đúng không tự mở quyền truy cập dữ liệu của profile khác. **Identity resolution là quan hệ dữ liệu, không phải authorization decision**.

### 13.3. Idempotency, late updates và snapshot isolation

- Ingestion dedup theo **source event ID, profile ID và event version**; giữ delivery attempts riêng.
- Batch/replay phải có **run_id, source snapshot, rule/normalization version, input digest và output entity graph revision**.
- Khi C003 đổi phone, **không ghi đè CUST-S1**; tạo CUST-S2 rồi tính candidate/graph revision mới.
- Khi verified proof bị thu hồi, phải **revalidate edges phụ thuộc proof**, không chỉ giữ AUTO vì đã từng đúng.
- Khi một hồ sơ chuyển tenant/purpose, không để graph link xuyên boundary mà không có policy và quyền.
- Dùng atomic publish của complete graph/mapping revision, tránh consumer đọc nửa graph cũ, nửa graph mới.
- Idempotent merge effect cần key theo graph revision/decision ID; alert và downstream updates cũng phải chống replay.

### 13.4. False merge cần runbook riêng

**Tình huống:** C012 bị nối nhầm vào cluster C010/C011 do cùng phone chưa xác minh. Đây là rủi ro nghiêm trọng hơn một đơn review chậm vì có thể làm lộ giao dịch hoặc quyền truy cập.

1. Đóng băng **graph revision, input snapshot, decision edges, verified proof refs**.
2. Chặn publish/cấp quyền mới cho affected entities; phân loại mức độ nhạy cảm.
3. Xác minh original trusted identity và cannot-link evidence có authority.
4. Đánh dấu edge sai là **REVOKED** trong immutable decision ledger; không DELETE lịch sử.
5. Rebuild affected connected components từ **approved edges còn hợp lệ**, không chỉ xóa một row khỏi current summary.
6. Phát graph revision mới; có mapping **old entity IDs → new entity IDs**, scoped impact analysis.
7. Thu hồi/cache invalidation các derived permissions, segments, outbound communications nếu cần.
8. Đối soát downstream systems và consumer acknowledgments; tránh duplicate or missing business effects.
9. Xác định root cause: phone verification giả, normalization bug, transitive bridge hoặc reviewer/error policy.
10. Thêm golden + mutation/regression test, owner, deadline, audit và hướng xử lý privacy incident theo quy định áp dụng.

### 13.5. Under-merge cần xử lý khác

Nếu C006/C007 đang HUMAN_REVIEW, nên giữ hai profile tách nhau trước khi có proof. Tác hại có thể là trải nghiệm phân mảnh hoặc đếm unique customers cao giả, nhưng **không nên tự merge để đạt chỉ số 7 entities nhanh hơn**. Cần review evidence, SLA, queue ưu tiên theo business impact và phép đo **pending age**.

### 13.6. Unknown không phải REJECT đã chứng minh

Khi verification service không sẵn có, một profile bị policy redacted hoặc source partition chưa FINAL:
- Không tính là “hai người khác nhau” trong ground truth.
- Không tự đưa vào negative examples để train model, vì tạo label bias.
- Lưu source/reference maturity, reason, retry/recheck deadline.
- Khi hết cutoff, có thể **HOLD hoặc escalation theo timeliness policy**; không đổi lý do lịch sử thành confirmed negative.
- Khi matcher crash, ghi **ERROR/NOT_RUN** và kiểm expected rule inventory; zero result rows không chứng minh không có duplicate.

### 13.7. Security, privacy và access control

- Raw email, phone, tên và DOB là **PII**; tránh log rõ chữ/đưa vào support chat.
- Tạo privacy-safe blocking tokens bằng **keyed HMAC/secure tokenization** có quyền quản trị khóa, kiểm collision/domain separation; raw unsalted SHA hashes của email/phone dễ bị dictionary attack.
- Phân quyền theo tenant, purpose, data subject, retention, minimization, audit, consent và quyền chỉnh sửa.
- Không dùng graph identity match làm lý do tự động gộp tài khoản đăng nhập, role hay credentials.
- Khi cần xác minh từ bên ngoài, dùng reference đã được phép và lưu proof/version, tránh tải hàng loạt PII ra hệ thống không được phê duyệt.
- Thêm quyền **unmerge/correction/redaction** và propagation khi legal basis hoặc consent thay đổi.

## 14. Monitoring, SLA và chất lượng theo thời gian

| Metric | Công thức / grain | Fixture |
|---|---|---:|
| **SOURCE_ID_COVERAGE** | matched expected IDs / expected IDs | 12/12 |
| **SOURCE_DUPLICATE_IDS** | attempts hoặc physical duplicates ngoài logical identity | 0 trong accepted snapshot |
| **MISSING_EMAIL_RATE** | 2 / 12 raw profiles | 16,67% |
| **MISSING_PHONE_RATE** | 2 / 12 raw profiles | 16,67% |
| **VERIFIED_EMAIL_COUNT** | verified raw profile email | 8 |
| **VERIFIED_PHONE_COUNT** | verified raw profile phone | 7 |
| **TOTAL_POSSIBLE_PAIRS** | n(n−1)/2 | 66 |
| **CANDIDATE_PAIRS** | normalized block union | 8 |
| **CANDIDATE_RECALL** | included true pairs / all true pairs | 6/6 |
| **CANDIDATE_PRECISION** | true pairs / all candidates | 6/8 |
| **AUTO_PRECISION** | TP/(TP+FP) auto-only | 5/5 |
| **AUTO_RECALL** | TP/(TP+FN) auto-only | 5/6 |
| **REVIEW_BACKLOG** | pending review pairs | 1 trước review, 0 sau |
| **AUTO_CLUSTERS** | connected components with AUTO | 8 |
| **FINAL_CLUSTERS** | components after review | 7 |
| **CROSS_PERSON_CLUSTER_PAIRS** | false co-memberships theo gold | 0 |
| **REVIEW_AGING** | evaluated_at → reviewed_at | Theo policy, đo từ events thực |
| **MERGE_REVOKE_RATE** | revoked edges / approved edges theo thời gian | Không suy từ một fixture |
| **UNMERGE_IMPACT** | affected entities/consumers per correction | Không suy từ một fixture |

Không gộp confusion matrix của các cohorts khi labels/denominators không tương thích. Với production, cần **confidence intervals và representative labeled samples**, đặc biệt negative pairs trong không gian \(O(n^2)\) rất lớn; chọn chỉ các candidate pairs làm bộ test sẽ đánh giá recall/false negatives thiếu.

### 14.1. Alert đáng quan tâm

- Source expected-ID coverage giảm, duplicate delivery tăng.
- Phone/email invalid hoặc unverified tăng sau deploy.
- Một shared-phone block sinh lượng pairs bất thường (blocking skew).
- AUTO rate tăng nhưng reviewer disagreement/false merges tăng.
- Cluster có DOB/authoritative identity contradiction.
- REVIEW backlog và tuổi queue vượt SLA.
- Mất verification reference, source không FINAL, matcher ERROR/NOT_RUN.
- Cluster count thay đổi bất thường sau normalization-policy rollout.
- Graph revision publish thiếu downstream acknowledgement.
- False-merge incident, access mismatch, revoked proof chưa được xử lý.
- Implied cross-person pairs tăng dù edge-level precision có vẻ tốt.

### 14.2. Tối ưu hiệu năng nhưng không đổi nghĩa

- Normalize một lần theo **snapshot+policy version**, cache canonical keys có TTL/invalidations theo correction.
- Index/block theo email/phone token có phân quyền; theo dõi key skew và overflow.
- Phân vùng theo tenant/purpose khi hợp đồng yêu cầu; không vô ý match xuyên khu vực cấm.
- Chỉ so **mỗi unordered pair một lần**, dedupe candidate pair keys.
- Tính review priority theo risk/impact, không tự loại low-confidence pairs khỏi mẫu số DQ.
- Union-find hoặc connected-components chạy trên approved edges; kiểm cannot-links ở cluster-level.
- Chạy incremental matching trên affected profiles **và láng giềng graph**, không bỏ qua một cạnh cũ phụ thuộc proof đã bị revoke.
- Tách computing actual edge decisions khỏi publication side effects, dùng versioned/atomic swap.
- Quan sát memory/spill, latency, index cardinality và queue age, nhưng không hy sinh recall bằng cách im lặng cắt overflow.

## 15. Một số sai lầm cần tránh

1. **Gộp theo phone đơn lẻ:** C010/C011/C012 chia sẻ phone chưa xác minh; có thể kéo hai người vào cùng cluster.
2. **Gộp theo tên chuẩn hóa:** tên không dấu có collisions; không phải identity key duy nhất.
3. **Bỏ dấu/case rồi ghi đè raw:** mất khả năng audit, hiển thị và giải thích conflict.
4. **Nhầm NULL với cùng giá trị:** nhiều profile cùng NULL không phải một cluster.
5. **Tin verified boolean không có authority:** client có thể tự khai đã verified; cần proof.
6. **Chỉ kiểm pair score:** một false bridge làm hỏng nhiều quan hệ implied.
7. **Chỉ đếm cluster count:** số 7 vẫn có thể che một over-merge + under-merge đồng thời.
8. **Chỉ gán label cho candidates:** không đo false negatives từ noncandidates.
9. **Dùng gold trong matcher:** leakage khiến kết quả test đẹp giả.
10. **Tự phê duyệt REVIEW từ email giống:** review phải có source evidence độc lập.
11. **Thay edge history bằng một master row:** không unmerge/replay được sau sự cố.
12. **Latest wins cho mọi field:** nguồn mới nhất có thể sai hoặc không có consent.
13. **Coi data-link là quyền đăng nhập:** identity resolution không cấp authentication/authorization.
14. **Đổi policy không đổi version:** khiến old/new scores và clusters không tái hiện được.
15. **Không giữ UNKNOWN/ERROR:** matcher không chạy có thể bị báo là không có duplicates.
16. **Không chặn delayed corrections:** stale replay có thể ghi đè verified proof mới.
17. **Đưa PII vào logs:** privacy risk không giảm chỉ vì kết quả DQ được kiểm tra.
18. **Quarantine rồi giảm denominator:** profile lỗi vẫn thuộc expected source population.


## 16. Bài tập thực hành

### Bài 1 — Profile và người thực

Có 12 profile IDs nhưng chỉ 7 gold persons. Số hồ sơ dư là bao nhiêu? Có được dùng số dư đó làm số true pairs không?

### Bài 2 — All-pair space

Với 12 hồ sơ, có bao nhiêu cặp không thứ tự? Vì sao không tạo cả (C001,C002) và (C002,C001)?

### Bài 3 — True pairs

Gold groups có kích cỡ 3,2,2,1,1,2,1. Tính positive pairs và negative pairs.

### Bài 4 — Profile ID và entity ID

Giải thích profile_id=C001 và gold_entity=E-A. Production có thể dùng gold E-A làm matching feature không?

### Bài 5 — Tên tiếng Việt

Chuẩn hóa “Nguyễn Văn An”, “NGUYEN VAN AN”, “Đặng Kim Lan” theo NFD, bỏ dấu, đ→d, lowercase.

### Bài 6 — Phone Việt Nam

Chuẩn hóa +84 912 345 678 và 0912-345-678 theo fixture. Vì sao raw strings không giống nhau?

### Bài 7 — Email plus alias

Có được tự coi an+promo@example.test và an@example.test là cùng một mailbox bằng cách bỏ +promo không?

### Bài 8 — NULL blocking key

Hai hồ sơ đều thiếu email nhưng tên khác. Có được COALESCE NULL→chuỗi rỗng để tạo một shared email candidate không?

### Bài 9 — Profiling

Đếm source rows, missing emails, missing phones, verified emails và verified phones.

### Bài 10 — Candidate blocking

Liệt kê tám candidate pairs. Pair nào là false candidates do shared phone?

### Bài 11 — Pair reduction

Tính so sánh giảm từ 66 xuống 8 và percentage reduction.

### Bài 12 — Candidate quality

Blocking lấy 6 trong 6 true pairs trên 8 candidates. Tính recall, precision và phân biệt hai khái niệm.

### Bài 13 — C006/C007

Vì sao C006–C007 là HUMAN_REVIEW dù normalized name/email/DOB giống?

### Bài 14 — C010/C011/C012

Ba hồ sơ có phone key 0900000001. Vì sao không được gộp cả ba?

### Bài 15 — C001/C003

C003 thiếu email. Vì sao vẫn AUTO_MATCH với C001 theo policy?

### Bài 16 — AUTO reason đầy đủ

C001–C002 có name, DOB, verified email và verified phone giống. Reason cụ thể là gì?

### Bài 17 — Decision count

Tám candidates có bao nhiêu AUTO_MATCH, HUMAN_REVIEW và REJECT?

### Bài 18 — Confusion matrix AUTO-only

Coi chỉ AUTO_MATCH là predicted positive. Tính TP/FP/FN/TN trên all 66 pairs.

### Bài 19 — AUTO precision/recall

Tính precision/recall, và giải thích tại sao HUMAN_REVIEW bị tính FN trong phép đo binary auto-only.

### Bài 20 — Sau review APPROVED

Reviewer xác nhận C006–C007 là cùng người. Tính pairwise score final; cần nguồn evidence/approval gì?


### Bài 21 — AUTO unions

Vì sao 5 AUTO pair edges chỉ tạo 4 successful union operations?

### Bài 22 — Cụm sau AUTO

Liệt kê các clusters sau khi union AUTO và số cụm.

### Bài 23 — Cụm sau review

Khi C006/C007 được APPROVED, số clusters và successful unions?

### Bài 24 — False bridge

Nếu ép C012 vào cluster C010/C011, có bao nhiêu implied cross-person pairs sai? Vì sao không chỉ một?

### Bài 25 — Cluster count bằng gold

Nếu một cụm over-merge, một cụm under-merge, cluster count vẫn có thể bằng gold count không? Cần metric bổ sung?

### Bài 26 — Source thiếu C003

C003 mất nhưng manifest vẫn kỳ vọng 12 IDs. Operational gate phải trả gì?

### Bài 27 — Hai ID sets cùng COUNT

Mất C003 nhưng thêm C999, actual vẫn 12 IDs. Vì sao chỉ COUNT=12 không bảo đảm completeness?

### Bài 28 — Review chưa kết luận

Xóa ledger C006/C007. Pending count, clusters và gate sẽ như thế nào?

### Bài 29 — Review trái hard contradiction

Nếu một reviewer tạo APPROVED cho C010/C012 dù policy REJECT do DOB conflict, gate cần làm gì?

### Bài 30 — Verified flag giả mạo

Nếu phone_verified của C010,C011,C012 đều bị đặt true và name/DOB của C012 bị đổi giống C010, những cặp nào có thể AUTO sai? Kiểm nào bắt?

### Bài 31 — Invalid phone

C004 có raw phone “not-a-phone”. Norm_phone ra gì và gate nào phải chặn?

### Bài 32 — Duplicate delivery

C001 được gửi thêm một lần nhưng accepted profiles vẫn 12 unique IDs. Count attempts và logical IDs?

### Bài 33 — Contact change

C003 cùng người nhưng đổi phone và vẫn thiếu email. Nếu chỉ block email/phone hiện tại sẽ ra sao? Cần kỹ thuật nào?

### Bài 34 — Survivorship E-A

Với C001,C002,C003, policy ưu tiên verified email CRM trước APP/POS. Chọn email source nào? Có được xóa raw email C002 không?

### Bài 35 — Unverified email E-C

Sau khi reviewer APPROVE C006/C007 cùng người, email chau.le@example.test đã tự trở thành verified chưa?

### Bài 36 — Quyền truy cập

Hợp nhất logical entity có đồng nghĩa tự động chuyển credentials, roles, permissions và consent giữa accounts không?

### Bài 37 — Revoked verified proof

Một verification proof của C010–C011 bị thu hồi. Cần làm gì với edges, graph revisions và consumers?

### Bài 38 — Hash PII

Vì sao SHA-256 không salt của số phone/email có thể bị dictionary attack? Phương án thay thế phù hợp?

### Bài 39 — Sáu chiều DQ

Nêu một phép kiểm thuộc mỗi chiều completeness, validity, accuracy, consistency, uniqueness, timeliness trong identity resolution.

### Bài 40 — Capstone production

Thiết kế pipeline DATA_QUALITY cho hàng chục triệu hồ sơ đa nguồn, tenant, delayed corrections, unverified shared contacts, household identity, privacy redaction, reviewer queues và false-merge incidents. Mô tả contracts, SQL/Java, independent labels, monitoring, release gate, audit và rollback.


### Đáp án và giải thích

1. **12−7=5 hồ sơ dư** trong mô hình một hồ sơ/người. Không đồng nghĩa số cặp trùng, vì một nhóm ba hồ sơ sinh ba cặp chứ không chỉ hai.
2. **12×11/2=66 unordered pairs**. Chỉ lưu left_id nhỏ hơn right_id để không đếm hai chiều như hai kết quả khác nhau.
3. **6 positive pairs** = 3+1+1+1; **60 negative pairs** =66−6.
4. C001 nhận diện một raw profile; E-A là gold person trong fixture. **Không dùng E-A làm matching feature**, vì production không biết gold và sẽ bị label leakage.
5. “Nguyễn Văn An” và “NGUYEN VAN AN” cùng **nguyen van an**; “Đặng Kim Lan” thành **dang kim lan**. Chữ đ cần xử lý riêng vì Unicode NFD không tự biến nó thành d.
6. Cả hai thành **0912345678**; raw khác dấu cách, dấu gạch và prefix 84. Chuẩn hóa so sánh phải lưu cả raw và parser version.
7. **Không tự động.** Dấu cộng có semantics phụ thuộc mail provider/domain; alias removal có thể gộp hai địa chỉ khác nghĩa hoặc che shared mailbox.
8. **Không.** NULL/empty là thiếu evidence chứ không phải shared identifier. COALESCE cả hai thành chuỗi rỗng sẽ sinh false candidates trên mọi hồ sơ thiếu email.
9. **12 raw rows /12 distinct IDs; missing email2, missing phone2, verified email8, verified phone7**. Những số này chưa nói có 7 người.
10. **8 pairs:** C001–C002, C001–C003, C002–C003, C004–C005, C006–C007, C010–C011, C010–C012, C011–C012. Hai cuối là false candidates do phone 0900000001 chưa verified.
11. **Giảm 58 pairs**, tỷ lệ **58/66≈87,88%**. Performance tốt hơn trên fixture, nhưng chưa chứng minh candidate recall production.
12. **Recall 6/6=100%; precision 6/8=75%**. Recall đo positive pairs được blocking đưa vào; precision đo tỷ lệ candidate thật cùng người, không phải precision AUTO.
13. Email của C006/C007 **chưa verified**, phone đều NULL. Name và DOB giống chỉ đủ HUMAN_REVIEW theo policy; reviewer phải dùng proof ngoài hai thuộc tính.
14. Phone của cả ba **unverified shared contact**. C010/C011 là cùng người nhờ verified email+name+DOB, nhưng C012 có DOB/name khác và không có verified shared identity; hai candidates với C012 là REJECT/DOB_CONFLICT.
15. C001/C003 trùng normalized name, DOB và **phone cùng verified ở cả hai**, đủ AUTO_MATCH với reason VERIFIED_PHONE, dù C003 thiếu email.
16. **AUTO_MATCH / VERIFIED_EMAIL_AND_PHONE** vì đồng thời verified email/phone, name và DOB giống.
17. **5 AUTO_MATCH, 1 HUMAN_REVIEW, 2 REJECT**; tổng 8 candidates.
18. **TP5 FP0 FN1 TN60** trên **66** pairs. C006–C007 là gold positive nhưng chưa AUTO.
19. Precision **5/5=100%**; recall **5/6≈83,33%**. Một reviewed positive được coi FN chỉ theo metric auto-only binary; thực tế cần theo dõi riêng abstention/review backlog1.
20. **TP6 FP0 FN0 TN60**, pairwise precision/recall100% trong fixture. APPROVED cần reviewer được ủy quyền, trusted independent evidence, decision timestamp, policy version và audit; không tự dùng gold oracle để duyệt.
21. Nhóm E-A là triangle có **ba pair edges nhưng chỉ hai union làm đổi graph**. Cộng E-B một union, E-F một union → **4** successful unions từ 5 AUTO edges.
22. **8 clusters:** {C001,C002,C003}, {C004,C005}, {C006}, {C007}, {C008}, {C009}, {C010,C011}, {C012}.
23. APPROVED C006/C007 thêm một union thành **7 clusters**; tổng **5 successful unions** (4 AUTO+1 reviewed).
24. C012 nhập cluster {C010,C011} tạo **hai false co-membership pairs**, C010–C012 và C011–C012. Một false edge có thể làm sai nhiều implied pair links.
25. **Có.** Over-merge giảm cluster count, under-merge tăng count, hai lỗi bù nhau. Cần membership set comparison, pairwise precision/recall, false cross-person pairs, cannot-link conflicts và cluster purity.
26. **BLOCKED_SOURCE_POPULATION**: expected12, observed11, missing C003. Không tính ít duplicate hơn từ một nguồn mất hồ sơ.
27. COUNT=12 vẫn đúng dù expected C003 thiếu và extra C999. Cần **set equality/anti-join expected IDs** và duplicate check, không chỉ COUNT.
28. **pending_reviews1, final cluster count8, HOLD_REVIEW_PENDING**. Nếu chưa có proof, không tự xem E-C là resolved.
29. **BLOCKED_UNAUTHORIZED_REVIEW** vì APPROVED được ghi cho pair mà matcher không đưa HUMAN_REVIEW; vẫn giữ REJECT/DOB_CONFLICT, đòi investigation/exception governance riêng.
30. C010–C012 và C011–C012 có thể thành **AUTO_MATCH sai** sau tampering; independent gold oracle phát hiện hai FP, trong khi chỉ kiểm tính nhất quán nội tại field có thể bỏ sót. Cần immutable raw snapshot, trusted verification proofs và cannot-link evidence.
31. Phone key **NULL do sai format** và operational gate **BLOCKED_NORMALIZATION**. Không biến invalid phone thành absent rồi loại C004–C005 khỏi candidate mà báo không trùng.
32. **13 delivery attempts, 12 accepted logical profile IDs**. Idempotency theo source event/profile version, không nhân business effects.
33. C001–C003/C002–C003 có thể bị **blocking bỏ sót** nếu phone hiện tại thay và email thiếu. Cần historical verified contacts theo effective time, trusted cross-system identity keys, secondary approved blocking và sampling recall; không auto merge chỉ bằng tên+DOB.
34. Với source priority đã khai báo, chọn **email verified của C001 CRM** làm contact candidate có provenance; giữ raw email C002 và lịch sử của tất cả profile, không DELETE.
35. **Chưa.** Reviewer APPROVED identity match không tự xác minh ownership/email. Email của E-C vẫn **PENDING_VERIFICATION**, cần proof riêng.
36. **Không.** Identity link khác authentication/authorization và consent. Cần access policy theo account/tenant/purpose, quyền dữ liệu và security approvals.
37. Ghi proof REVOKED thành event mới, revalidate các edges phụ thuộc, rebuild affected components trên graph revision mới, giữ prior history, kiểm consent/access, atomically publish mapping correction và reconcile downstream/caches.
38. Email/phone có không gian tìm kiếm nhỏ hoặc đoán được, unsalted hash có thể bị dictionary attack. Ưu tiên **keyed HMAC/tokenization với key management và access controls**, giảm lộ metadata, kiểm bảo vệ khi key rotate/compromise.
39. **Completeness:** expected profile IDs và required fields; **Validity:** phone/email format; **Accuracy:** match đúng người qua trusted review; **Consistency:** DOB/identity conflicts; **Uniqueness:** logical ID và entity duplicate controls; **Timeliness:** source/ref FINAL, review SLA và correction latency.
40. Thiết kế: nguồn/manifest/partition IDs versioned; schema+PII classifiers; normalize Unicode/phone/email có policy version; blocking key index/HMAC có skew guard; pair model explainable AUTO/REVIEW/REJECT/UNKNOWN, evidence và trusted proof; cannot-link/cluster-level guard; independent labeled sample cả candidate/noncandidate, pairwise+cluster metrics và mutation tests; reviewer queue có IAM/SLA; survivorship field-level với provenance/consent; event-sourced graph revisions, stable entity IDs, idempotent publication, privacy-safe downstream API; alert false merges/unknowns/backlog, audit và runbook unmerge/rollback.

## 17. Checklist thực hành tổng hợp

- [ ] Xác định **mục đích kinh doanh**, rủi ro false merge và nhóm consumer.
- [ ] Phân biệt source profile_id với logical person/entity_id.
- [ ] Có **independent expected-ID manifest** và source snapshot FINAL.
- [ ] Có kiểm duplicate source IDs, missing/extra IDs và partition inventory.
- [ ] Giữ source_system, source_updated_at, raw token kind và field provenance.
- [ ] Không chuẩn hóa raw đè lên giá trị gốc.
- [ ] Có normalization policy **versioned**, đặc biệt Unicode tiếng Việt/đ.
- [ ] Có test parser phone/email theo quốc gia/provider, invalid formats và NULL.
- [ ] Không gán NULL, whitespace hoặc placeholder làm shared contact key.
- [ ] Không tự loại email plus alias/chấm nếu chưa có domain policy.
- [ ] Verified status có **trusted authority/proof**, không tin client boolean.
- [ ] Phân biệt contact thuộc cá nhân với shared household/contact proxy.
- [ ] Blocking so mỗi unordered pair một lần, có dedup candidate pair keys.
- [ ] Theo dõi candidate counts, overflow/skew và missing evidence.
- [ ] Có sampling positive pairs ngoài blocking để đo recall.
- [ ] Không dùng independent gold labels trong production features.
- [ ] Matching rule giải thích được từng **reason code**.
- [ ] AUTO đòi đủ bằng chứng mạnh và hard-contradiction check.
- [ ] HUMAN_REVIEW là trạng thái pending, không tự union.
- [ ] REJECT do conflict khác REJECT do thiếu evidence.
- [ ] UNKNOWN/ERROR/NOT_RUN không tự coi là confirmed negative.
- [ ] Review ledger có reviewer role, authorization, proof và timestamp.
- [ ] Không cho unauthorized review override hard REJECT.
- [ ] Có source/ref/normalization/match/review/cluster policy versions.
- [ ] Có independent pair-level golden oracle gồm cả false candidates.
- [ ] Có tests absent/null, invalid format, accents, case và phone prefix.
- [ ] Có tests false merge từ shared unverified phone.
- [ ] Có tests missing source ID, duplicate delivery và stale correction.
- [ ] Có tests tampering với name/DOB/verified flags làm false positives.
- [ ] Đo TP/FP/FN/TN trên **all pairs** hoặc representative labeled sample.
- [ ] Đo AUTO precision/recall khác blocking precision/recall.
- [ ] Đo review coverage, queue age, reviewer disagreement và appeal.
- [ ] Cluster union chỉ dùng AUTO/REVIEW_APPROVED edges được phép.
- [ ] Kiểm cannot-link và trusted conflicts ở **toàn hai clusters** trước union.
- [ ] Đo over-merge, under-merge và implied cross-person pairs.
- [ ] Không dựa riêng vào final cluster count để xác nhận đúng.
- [ ] Entity ID ổn định, mapping có graph revision và lịch sử.
- [ ] Survivor fields chọn theo source trust/verification/consent, không latest wins.
- [ ] Mọi canonical field có source_profile_id/proof/version/selection reason.
- [ ] Merge logical entity không tự nâng quyền accounts/credentials.
- [ ] Privacy-sensitive raw PII không xuất vào log/ticket phổ thông.
- [ ] Blocking tokens có key management và scoped access.
- [ ] Có quy trình revoked proof, source correction và unmerge.
- [ ] Có idempotency keys/replay safeguards, atomic publication/swap.
- [ ] Có consumer ack và cache invalidation khi graph revision thay đổi.
- [ ] Release gate kiểm source maturity, review, cluster safety và governance.
- [ ] Có monitoring đủ **sáu chiều DATA_QUALITY** và incident owner.
- [ ] Có cảnh báo false merge, sudden cluster changes, review backlog, PII exposure.
- [ ] Không gọi PASS production chỉ vì synthetic fixture đạt 100%.

**Kết luận:** **Chuẩn hóa và đối sánh hồ sơ khách hàng trùng lặp** là bài toán tích hợp **chuẩn hóa an toàn, tập dữ liệu đủ, bằng chứng identity, chính sách matching, review, graph clustering và governance**. Trên fixture **12 hồ sơ/7 người**, blocking từ 66 xuống **8 candidate pairs**; matcher chọn **5 AUTO_MATCH, 1 HUMAN_REVIEW và 2 REJECT**, không gộp C012 chỉ vì shared unverified phone. Sau review, graph đi từ **8 xuống 7 clusters**, đúng bộ nhãn độc lập nhưng chỉ trong phạm vi fixture. SQL và Java 17 giúp kiểm từng bước; **source manifests, reason codes, independent gold tests, cluster-level constraints, field provenance, privacy và unmerge** mới giúp quy trình vận hành đủ khả năng phát hiện và xử lý sai lệch mà không tạo false merge nguy hiểm.
