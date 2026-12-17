# Kiểm chứng quy tắc bằng SQL chỉ đọc trên dữ liệu mẫu đã ẩn danh

Một truy vấn trả về con số không có nghĩa con số đó đã đúng về nghiệp vụ. BA cần biết mỗi dòng biểu thị đối tượng gì, điều kiện nào được xác nhận và dữ kiện nào còn chưa biết. SQL hữu ích khi biến quy tắc thành phép đối chiếu có thể lặp lại, tìm những dòng trái kỳ vọng và cung cấp bằng chứng có phạm vi.

Trong bài, mọi mã và dữ liệu là **giả lập hoàn toàn**, không lấy từ khách hàng hoặc hệ thống thật. Các mã như P01, ORD-01 và VD-01 chỉ giữ quan hệ trong bài tập, không đại diện cho người hay tổ chức thực tế. Bài không thực hiện kết nối tới một cơ sở dữ liệu thật.

Các truy vấn dùng **cú pháp PostgreSQL 18** làm phương tiện giảng dạy. Đây là phiên bản tham chiếu cụ thể, không phải khuyến nghị phải chọn hệ quản trị đó. Khi chuyển sang hệ khác, cần đối chiếu kiểu dữ liệu, xử lý thời gian, phép so sánh null và hàm tương ứng.

## 1. Kết quả học tập

Sau bài học, người học có thể:

- Chuyển quy tắc đã xác nhận thành điều kiện kiểm chứng và phản ví dụ.
- Đọc đúng hạt dữ liệu: phiếu, lần truyền, khoản nghiệp vụ hay sự kiện.
- Dùng SELECT, CTE và VALUES để kiểm tra dữ liệu mẫu mà không tạo bảng hoặc sửa dữ liệu.
- Xử lý null, mẫu số bằng 0 và dữ liệu chưa xác minh có chủ ý.
- Đối soát khóa ghép, nhận diện truyền lặp và tách xung đột nội dung.
- Tính tỷ lệ sai cấp và thời gian chờ đúng định nghĩa.
- Báo kết quả cùng phạm vi, căn cứ, giới hạn và các dòng cần làm rõ.

## 2. SQL chỉ đọc: nói đúng phạm vi

### 2.1. Truy vấn trong bài không sửa dữ liệu

Các khối SQL dùng CTE chứa VALUES hoặc SELECT, rồi SELECT kết quả. Chúng không có INSERT, UPDATE, DELETE, MERGE, tạo bảng, SELECT INTO hoặc gọi thủ tục/hàm có tác động bên ngoài.

VALUES tạo một tập hằng dùng ngay trong truy vấn mà không cần tạo và nạp bảng trên đĩa. CTE giúp chia phép kiểm chứng thành các bước có tên trong phạm vi một câu truy vấn. [PostgreSQL — VALUES Lists](https://www.postgresql.org/docs/18/queries-values.html), [PostgreSQL — WITH Queries](https://www.postgresql.org/docs/18/queries-with.html)

Chỉ nhìn chữ SELECT ở cuối chưa đủ để kết luận một truy vấn bất kỳ chỉ đọc. PostgreSQL cho phép CTE chứa lệnh sửa dữ liệu; SELECT cũng có thể gọi hàm có tác động. Vì vậy, khi dùng truy vấn ngoài bài, cần xem toàn bộ nội dung và quyền thực tế.

### 2.2. Chế độ đọc và quyền truy cập là những điều kiện riêng

Trong công việc, nên dùng nguồn mẫu/ảnh chụp hoặc môi trường và tài khoản được cho phép đọc đúng phạm vi. Chế độ giao dịch READ ONLY là một cơ chế hỗ trợ của hệ quản trị, không thay cho việc giới hạn quyền và hiểu truy vấn. PostgreSQL mô tả riêng chế độ truy cập và mức cô lập của giao dịch. [PostgreSQL — SET TRANSACTION](https://www.postgresql.org/docs/18/sql-set-transaction.html)

Bài không yêu cầu tạo tài khoản, thay cấu hình hay chạy lệnh giao dịch trên hệ thống của người học. Các ví dụ đã tự chứa dữ liệu để tập trung vào logic.

“Chỉ đọc” cũng không có nghĩa truy vấn không tiêu tốn tài nguyên hoặc mọi dữ liệu đều được phép xuất. Khi làm thật, chọn đúng cột, phạm vi và cơ chế sử dụng đã được xác nhận; không cần đọc toàn bộ kho để kiểm tra một quy tắc hẹp.

## 3. Chuẩn bị dữ liệu mẫu có thể kiểm chứng

### 3.1. Dữ liệu mẫu phải giữ được các quan hệ cần kiểm tra

Cần có:

- Hạt dữ liệu: một dòng là gì.
- Khóa và phạm vi duy nhất.
- Nghĩa, kiểu, đơn vị và nguồn từng cột.
- Mốc chốt và phiên bản quy tắc.
- Các giá trị thiếu, trùng, sai hoặc chưa xác minh có ý nghĩa.
- Quan hệ giữa các tập dữ liệu.
- Kết quả mong đợi để đối chiếu.

Không chỉ giữ các dòng đẹp. Dữ liệu mẫu cần có trường hợp bằng ngưỡng, thiếu chứng từ, tiền không hợp lệ, truyền lặp hoặc chưa xác minh khi chúng thuộc câu hỏi.

### 3.2. Mã thay thế chưa tự chứng minh dữ liệu thật đã ẩn danh

Với dữ liệu thực tế, thay tên bằng mã không tự loại mọi khả năng nhận diện. Trường tự do, địa chỉ, thời điểm chi tiết hoặc quan hệ đặc biệt vẫn có thể chứa thông tin nhạy cảm. Cần quy trình chuẩn bị và xác nhận phù hợp với bối cảnh.

Bài tránh vấn đề này bằng cách dùng dữ kiện dựng hoàn toàn, chỉ giữ các quan hệ cần để giải. Không có tuyên bố rằng một tập dữ liệu thật đã đạt tiêu chuẩn ẩn danh nào.

Khi làm việc trên dữ liệu được cung cấp, cần biết ai xác nhận phạm vi sử dụng và cách chuẩn bị. Không tự xuất dữ liệu thật rồi xem việc đổi mã trong truy vấn là đã hoàn tất ẩn danh.

### 3.3. Chọn hạt dữ liệu trước phép đếm

| Một dòng biểu thị | Phép đếm có thể nói gì? | Không tự nói gì? |
|---|---|---|
| Một phiếu | Số phiếu trong tập | Số lần phân công hoặc phê duyệt |
| Một lần truyền hoàn tiền | Số lần gửi/nhận | Số khoản hoàn duy nhất |
| Một khoản nghiệp vụ | Số khoản theo khóa được xác nhận | Số lần truyền |
| Một lần nhận sự kiện | Số quan sát ở chặng nhận | Số sự kiện duy nhất hoặc trạng thái cuối |
| Một sự kiện đã nhận diện | Số khóa nghiệp vụ | Mọi tác động đã hoàn tất |

Nhầm hạt dữ liệu là nguyên nhân khiến một SUM hoặc COUNT chạy đúng cú pháp nhưng sai ý nghĩa.

## 4. Biến quy tắc thành phép kiểm chứng

Một quy trình gọn:

1. Viết quy tắc nguồn và điều kiện áp dụng bằng lời.
2. Xác định dữ kiện nào biểu thị từng điều kiện.
3. Xác định kết quả kỳ vọng.
4. So với kết quả thực tế có bằng chứng.
5. Tách không đủ dữ kiện khỏi đúng/sai.
6. Trả các dòng phản ví dụ trước khi tổng hợp.
7. Tính chỉ số với mẫu số được định nghĩa rõ.
8. Ghi giới hạn và câu hỏi cần xác minh.

### 4.1. Tìm phản ví dụ trước khi kết luận

Một quy tắc “mọi phiếu đủ điều kiện từ 20 triệu phải giao giám đốc” có thể được kiểm tra bằng cách tìm phiếu thuộc miền áp dụng nhưng cấp giao đầu thực tế khác kỳ vọng.

Không có phản ví dụ trong mẫu chỉ nghĩa chưa thấy vi phạm trong **mẫu và điều kiện đã kiểm tra**. Nó không chứng minh toàn bộ dữ liệu vận hành hoặc mọi trường hợp tương lai đều đúng.

### 4.2. So sánh thực tế phải có nguồn

Kết quả do CASE tính từ quy tắc là **kỳ vọng**. Không được vừa tính kỳ vọng rồi dùng lại chính nó làm “thực tế” để chứng minh hệ thống đúng.

Cần một cột hoặc tập bằng chứng độc lập cho hành vi quan sát. Tương tự, một giá trị “đã đầy đủ” cần nguồn xác nhận, không tự suy từ số tệp đính kèm.

Nếu dữ kiện không có, kết luận là chưa kiểm chứng được phần tương ứng. Không tự điền theo kỳ vọng để phép so sánh hết lỗi.

### 4.3. Null cần được xử lý rõ

Trong SQL, phép so sánh thông thường với null không trả true/false như với giá trị đã biết. Dùng IS NULL để kiểm tra thiếu; khi cần so khác có tính đến null trong PostgreSQL, có thể dùng IS DISTINCT FROM. [PostgreSQL — Comparison Functions and Operators](https://www.postgresql.org/docs/18/functions-comparison.html)

Không dùng COALESCE để biến mọi null thành 0 hoặc một cấp mặc định chỉ vì muốn phép tính chạy. Cần biết null biểu thị thiếu dữ liệu, chưa có hành động hay chưa xác minh.

## 5. Ca chính: kiểm chứng quy tắc phê duyệt chi phí

### 5.1. Quy tắc nguồn của bài

Tình huống giả lập xác định:

1. **Kiểm tra số tiền là số nguyên dương trước tiên.**
2. Nếu tiền hợp lệ nhưng phiếu thiếu chứng từ, **trả bổ sung trước khi chọn cấp duyệt**.
3. Với phiếu hợp lệ, đủ chứng từ:
   - Dưới **20.000.000 đồng:** trưởng bộ phận duyệt.
   - Từ **20.000.000 đồng**, bao gồm đúng ngưỡng: giám đốc duyệt.
4. Đo thời gian chờ và tỷ lệ sai cấp.

Chưa có danh mục chứng từ, SLA, mục tiêu, lịch hiệu lực, nguồn thật xác nhận đầy đủ hoặc quyền thay quy tắc. Các truy vấn không tự bổ sung những nội dung đó.

### 5.2. Nghĩa dữ liệu mẫu

Mỗi dòng requests là **một phiếu**, không phải một sự kiện phân công. Mẫu đã dựng sẵn các dữ kiện cần thiết để phân tích; trong dữ liệu thật phải truy vết chúng về nguồn.

| Cột | Nghĩa trong mẫu |
|---|---|
| request_id | Mã phiếu giả lập |
| amount_vnd | Giá trị số VND; dùng numeric để giữ cả ca không nguyên |
| docs_state | COMPLETE: đã xác nhận đầy đủ; MISSING: thiếu; UNKNOWN: chưa xác minh |
| first_level_verified | Có xác minh được cấp giao đầu thực tế không |
| first_actual_level | HEAD: trưởng bộ phận; DIRECTOR: giám đốc; null không tự nghĩa chưa giao |
| first_assigned_at | Mốc phân công lần đầu theo bằng chứng của mẫu |
| first_started_at | Mốc người nhận lần đầu bắt đầu, nếu đã xác minh |
| start_evidence | STARTED, CONFIRMED_NOT_STARTED hoặc UNKNOWN |
| cutoff | Mốc chốt quan sát 10:00 cùng ngày |

Các giờ trong mẫu cùng ngày/cùng quy ước. start_evidence không phải trạng thái phê duyệt cuối. Dữ liệu chưa có một dòng thì không tự được gán là 0 hoặc chưa bắt đầu.

### 5.3. Truy vấn A: phân loại và trả bằng chứng theo phiếu

Khối sau tự chạy độc lập trên PostgreSQL 18, không cần bảng có sẵn.

```sql
WITH
params AS (
    SELECT timestamp '2030-01-15 10:00:00' AS cutoff
),
requests (
    request_id, amount_vnd, docs_state,
    first_level_verified, first_actual_level,
    first_assigned_at, first_started_at, start_evidence
) AS (
    VALUES
    ('P01', 19999999::numeric, 'COMPLETE', true, 'HEAD',
     timestamp '2030-01-15 09:00:00',
     timestamp '2030-01-15 09:06:00', 'STARTED'),
    ('P02', 20000000::numeric, 'COMPLETE', true, 'HEAD',
     timestamp '2030-01-15 09:00:00',
     timestamp '2030-01-15 09:04:00', 'STARTED'),
    ('P03', 25000000::numeric, 'MISSING', true, 'DIRECTOR',
     timestamp '2030-01-15 09:10:00',
     timestamp '2030-01-15 09:15:00', 'STARTED'),
    ('P04', 0::numeric, 'COMPLETE', true, 'HEAD',
     timestamp '2030-01-15 09:15:00',
     timestamp '2030-01-15 09:20:00', 'STARTED'),
    ('P05', 30000000::numeric, 'COMPLETE', true, 'DIRECTOR',
     timestamp '2030-01-15 09:20:00',
     NULL::timestamp, 'CONFIRMED_NOT_STARTED'),
    ('P06', 5000000::numeric, 'COMPLETE', true, 'HEAD',
     timestamp '2030-01-15 09:30:00',
     NULL::timestamp, 'UNKNOWN'),
    ('P07', 30000000::numeric, 'COMPLETE', false, NULL::text,
     timestamp '2030-01-15 09:40:00',
     NULL::timestamp, 'UNKNOWN'),
    ('P08', NULL::numeric, 'COMPLETE', true, 'HEAD',
     timestamp '2030-01-15 09:20:00',
     NULL::timestamp, 'UNKNOWN'),
    ('P09', 1.5::numeric, 'COMPLETE', true, 'DIRECTOR',
     timestamp '2030-01-15 09:25:00',
     NULL::timestamp, 'UNKNOWN'),
    ('P10', 5000000::numeric, 'UNKNOWN', true, 'HEAD',
     timestamp '2030-01-15 09:30:00',
     NULL::timestamp, 'UNKNOWN')
),
expected AS (
    SELECT
        r.*,
        p.cutoff,
        CASE
            WHEN amount_vnd IS NULL THEN 'AMOUNT_UNKNOWN'
            WHEN amount_vnd <= 0
              OR amount_vnd <> trunc(amount_vnd)
                THEN 'INVALID_AMOUNT'
            WHEN docs_state = 'MISSING' THEN 'RETURN_FOR_DOCUMENTS'
            WHEN docs_state IS DISTINCT FROM 'COMPLETE'
                THEN 'DOCUMENTS_UNKNOWN'
            WHEN amount_vnd < 20000000 THEN 'HEAD'
            ELSE 'DIRECTOR'
        END AS expected_outcome
    FROM requests r
    CROSS JOIN params p
),
classified AS (
    SELECT
        e.*,
        (
            expected_outcome IN ('HEAD', 'DIRECTOR')
            AND first_level_verified IS TRUE
            AND first_actual_level IN ('HEAD', 'DIRECTOR')
        ) IS TRUE AS in_wrong_level_denominator,
        CASE
            WHEN expected_outcome IN ('AMOUNT_UNKNOWN', 'INVALID_AMOUNT')
                 AND first_assigned_at IS NOT NULL
                THEN 'ASSIGNED_WITHOUT_VALID_AMOUNT'
            WHEN expected_outcome = 'RETURN_FOR_DOCUMENTS'
                 AND first_assigned_at IS NOT NULL
                THEN 'ASSIGNED_WITH_MISSING_DOCUMENTS'
            WHEN expected_outcome = 'DOCUMENTS_UNKNOWN'
                 AND first_assigned_at IS NOT NULL
                THEN 'ASSIGNED_WITH_DOCUMENTS_UNVERIFIED'
            WHEN expected_outcome IN ('HEAD', 'DIRECTOR')
                 AND (
                     first_level_verified IS NOT TRUE
                     OR first_actual_level IS NULL
                     OR first_actual_level NOT IN ('HEAD', 'DIRECTOR')
                 )
                THEN 'FIRST_LEVEL_UNVERIFIED'
            WHEN expected_outcome IN ('HEAD', 'DIRECTOR')
                 AND first_actual_level IS DISTINCT FROM expected_outcome
                THEN 'WRONG_FIRST_LEVEL'
            WHEN expected_outcome IN ('HEAD', 'DIRECTOR')
                THEN 'MATCHED_FIRST_LEVEL'
            ELSE 'NOT_IN_LEVEL_CHECK'
        END AS routing_check
    FROM expected e
)
SELECT
    request_id,
    expected_outcome,
    first_actual_level,
    in_wrong_level_denominator,
    routing_check
FROM classified
ORDER BY request_id;
```

CASE tính kỳ vọng giữ thứ tự tiền → chứng từ → ngưỡng. AMOUNT_UNKNOWN và DOCUMENTS_UNKNOWN là nhãn phân tích cho dữ kiện chưa biết, không phải quy tắc nghiệp vụ mới cho xử lý một phiếu thật.

Kiểm tra miền mã cấp trong truy vấn là lựa chọn của dữ liệu mẫu. Nếu thực tế có mã khác hoặc cơ chế ánh xạ, phải xác nhận trước khi dùng. Không gộp mọi mã chưa biết vào “sai cấp” vì chưa có căn cứ hiểu nó.

### 5.4. Kết quả cần đối chiếu

| Phiếu | Kỳ vọng | Kiểm tra theo dữ kiện |
|---|---|---|
| P01 | HEAD | Khớp cấp đầu |
| P02 | DIRECTOR | Sai cấp đầu: thực tế HEAD |
| P03 | Trả bổ sung | Đã phân công khi thiếu chứng từ |
| P04 | Tiền không hợp lệ | Đã phân công dù tiền 0 |
| P05 | DIRECTOR | Khớp cấp đầu |
| P06 | HEAD | Khớp cấp đầu |
| P07 | DIRECTOR | Chưa xác minh được cấp giao đầu |
| P08 | Tiền chưa biết | Có phân công nhưng chưa chứng minh điều kiện tiền |
| P09 | Tiền không hợp lệ | Đã phân công dù giá trị 1,5 không nguyên |
| P10 | Chứng từ chưa xác minh | Có phân công nhưng chưa chứng minh điều kiện đầy đủ |

P10 không được gọi là “chắc chắn thiếu chứng từ”: trạng thái của nó là chưa xác minh. P08 không được gọi là tiền bằng 0: dữ kiện là null. Cả hai cần làm rõ điều kiện trước khi đánh giá như phiếu đủ điều kiện.

P03 không trở thành hợp lệ chỉ vì tiền 25 triệu và cấp giám đốc đúng ngưỡng. Thiếu chứng từ làm nó chưa được chọn cấp theo nguồn.

### 5.5. Tìm phản ví dụ trước tổng hợp

Để xem đúng những dòng sai cấp lần đầu, giữ nguyên các CTE của truy vấn A và **thay SELECT cuối** bằng:

```sql
SELECT
    request_id,
    amount_vnd,
    docs_state,
    expected_outcome,
    first_actual_level
FROM classified
WHERE in_wrong_level_denominator
  AND first_actual_level IS DISTINCT FROM expected_outcome
ORDER BY request_id;
```

Đây là đoạn thay phần cuối, không phải truy vấn độc lập: CTE chỉ tồn tại trong câu truy vấn đó. Kết quả là **P02**. Bản chi tiết giúp người đọc kiểm tra mẫu số và lỗi trước khi tin một tỷ lệ.

Không sửa giá trị trong CTE để làm hết lỗi rồi xem đó là sửa dữ liệu hệ thống. Việc điều chỉnh dữ liệu thật hoặc logic thực thi là một công việc khác, có nguồn và quyền riêng.

## 6. Tính tỷ lệ sai cấp với mẫu số rõ

### 6.1. Định nghĩa được dùng

- **Mẫu số:** phiếu tiền nguyên dương, chứng từ đã xác nhận đầy đủ và cấp giao đầu thực tế đã xác minh.
- **Tử số:** các phiếu trong mẫu số có cấp giao đầu khác cấp đúng theo quy tắc.
- Giữ lỗi lần đầu dù sau đó chuyển đúng.
- Tiền không hợp lệ hoặc thiếu chứng từ nhưng đã chọn cấp là vi phạm điều kiện định tuyến, báo riêng.
- Mẫu số bằng 0 không phải 0% sai.

P07 thiếu bằng chứng cấp đầu nên không thuộc mẫu số. Trạng thái chưa biết của P08/P10 cũng không được tự gán đạt để đưa vào.

### 6.2. SQL tổng hợp từ cùng bộ phân loại

Giữ các CTE của truy vấn A và thay SELECT cuối bằng:

```sql
SELECT
    count(*) FILTER (
        WHERE in_wrong_level_denominator
    ) AS denominator,
    count(*) FILTER (
        WHERE in_wrong_level_denominator
          AND first_actual_level IS DISTINCT FROM expected_outcome
    ) AS wrong_first_level_count,
    round(
        100.0 * count(*) FILTER (
            WHERE in_wrong_level_denominator
              AND first_actual_level IS DISTINCT FROM expected_outcome
        )
        / NULLIF(
            count(*) FILTER (WHERE in_wrong_level_denominator),
            0
        ),
        2
    ) AS wrong_first_level_pct
FROM classified;
```

Mẫu số là **P01, P02, P05, P06 = 4**; tử số **P02 = 1**; kết quả **25,00%**.

NULLIF giữ kết quả tỷ lệ là null khi mẫu số 0. Khi báo cáo, diễn giải là không tính được do không có phiếu đủ điều kiện đo, không đổi thành 0%.

Các dòng P03/P04/P08/P09/P10 cần bảng chi tiết/nhóm riêng, không cộng hết vào tử số rồi vẫn chia cho 4. Tử số phải là tập con của mẫu số đã định nghĩa.

### 6.3. Sửa cấp sau đó không thay cấp đầu

**Dữ kiện bổ sung giả lập cho P02:** chuyển sang giám đốc lúc 09:10, giám đốc bắt đầu 09:18. Trong mẫu, cấp đầu vẫn là HEAD và người nhận đầu bắt đầu 09:04.

Không cập nhật cột first_actual_level thành DIRECTOR để làm mất lỗi. Nếu dữ liệu thật có nhiều sự kiện, cần lấy đúng lần phân công đầu bằng căn cứ sự kiện và thứ tự đã xác nhận, không tự chọn mã nhỏ nhất hoặc dùng trạng thái hiện tại.

## 7. Tính thời gian chờ mà không biến thiếu dữ liệu thành 0

### 7.1. Định nghĩa và phạm vi

Trong bài:

**Chờ hoàn tất = lúc người nhận lần đầu bắt đầu xử lý − lúc phân công lần đầu.**

Để ví dụ có cùng phạm vi, phép đo chờ dưới đây dùng **cùng nhóm phiếu thuộc mẫu số ở mục 6**. Đây là lựa chọn phạm vi phân tích của bài, không khẳng định mọi tổ chức phải dùng cùng nhóm cho mọi chỉ số.

- Có hai mốc đã xác minh và hợp lệ tại mốc chốt: chờ hoàn tất.
- Có mốc giao, xác nhận chưa bắt đầu tại mốc chốt: tuổi chờ đang mở.
- Chưa xác minh tình trạng bắt đầu: chưa xác định.
- Mốc hoặc bằng chứng mâu thuẫn: cần kiểm tra dữ liệu, không tự sửa.

Người nhận sai cấp bắt đầu vẫn là mốc của người nhận đầu. Nếu muốn đo tới lúc đúng cấp bắt đầu, cần một phép đo có tên và mốc khác.

### 7.2. SQL phân loại thời gian

Giữ CTE của truy vấn A, thay SELECT cuối bằng khối sau:

```sql
SELECT
    request_id,
    wait_state,
    CASE
        WHEN wait_state = 'COMPLETED_WAIT'
        THEN extract(epoch FROM (
            first_started_at - first_assigned_at
        )) / 60.0
    END AS completed_wait_minutes,
    CASE
        WHEN wait_state = 'OPEN_WAIT'
        THEN extract(epoch FROM (
            cutoff - first_assigned_at
        )) / 60.0
    END AS open_age_minutes
FROM (
    SELECT
        c.*,
        CASE
            WHEN NOT in_wrong_level_denominator
                THEN 'OUTSIDE_MEASURE_SCOPE'
            WHEN first_assigned_at IS NULL
                THEN 'ASSIGNMENT_UNKNOWN'
            WHEN first_assigned_at > cutoff
                THEN 'DATA_REQUIRES_REVIEW'
            WHEN start_evidence = 'STARTED'
                 AND first_started_at IS NOT NULL
                 AND first_started_at >= first_assigned_at
                 AND first_started_at <= cutoff
                THEN 'COMPLETED_WAIT'
            WHEN start_evidence = 'CONFIRMED_NOT_STARTED'
                 AND first_started_at IS NULL
                THEN 'OPEN_WAIT'
            WHEN start_evidence = 'UNKNOWN'
                 AND first_started_at IS NULL
                THEN 'START_UNKNOWN'
            ELSE 'DATA_REQUIRES_REVIEW'
        END AS wait_state
    FROM classified c
) w
ORDER BY request_id;
```

Quy tắc kiểm tra mốc trong truy vấn giúp không tạo khoảng âm hoặc gọi một mốc sau cutoff là đã hoàn tất trong phạm vi chốt. DATA_REQUIRES_REVIEW không tự là hồ sơ đang mở; cần xác minh nguồn.

### 7.3. Kết quả của nhóm đo

| Phiếu | Nhóm | Phút |
|---|---|---:|
| P01 | Chờ hoàn tất | 6 |
| P02 | Chờ hoàn tất của người nhận đầu | 4 |
| P05 | Tuổi chờ đang mở tại 10:00 | 40 |
| P06 | Chưa xác định bắt đầu | Không gán |
| Các phiếu khác | Ngoài nhóm đo đã chọn | Không gộp |

Trung bình chờ hoàn tất là **(6 + 4)/2 = 5 phút** cho **2 phiếu**. Phải báo cùng 1 phiếu đang mở và 1 phiếu chưa xác định trong nhóm 4; không lấy 5 phút làm mô tả rằng cả nhóm đã bắt đầu.

AVG bỏ qua null về mặt tính toán không có nghĩa được bỏ qua nhóm chưa biết trong diễn giải. Nếu dùng COALESCE thành 0, trung bình có thể giảm giả tạo.

P02 tới đúng cấp bắt đầu lúc 09:18 không thay mốc 09:04 trong phép đo người nhận đầu. Từ giao đầu tới đúng cấp bắt đầu là **18 phút**; từ giao lại 09:10 tới đúng cấp bắt đầu là **8 phút**. Ba phép đo có mốc và ý nghĩa khác nhau.

Không có SLA, mục tiêu hoặc kết quả phê duyệt cuối trong dữ kiện. Không kết luận đạt SLA, mọi phiếu đã xong hoặc thay đổi đã giảm chờ.

## 8. Ca giao hàng: kiểm tra truyền lặp và xung đột

### 8.1. Dữ kiện đã cho

Sự kiện API giao hàng có thể **sai thứ tự, gửi trùng hoặc thất lạc**. Đối soát theo **mã vận đơn + mã sự kiện**.

Dữ kiện chưa có quy tắc trạng thái, SLA, nguồn truy vấn lại hoặc cơ chế hiệu chỉnh. Các bảng sau là dữ liệu mở rộng giả lập, không xác nhận khả năng của một nhà vận chuyển thật.

### 8.2. Truy vấn B: số lần nhận và nội dung theo cặp khóa

payload ở đây là một ký hiệu nội dung nghiệp vụ đã được chuẩn bị để so trong bài, không phải cách băm hoặc chuẩn hóa payload thật.

```sql
WITH
params AS (
    SELECT timestamp '2030-02-10 09:16:00' AS cutoff
),
receipts (
    receipt_seq, tracking_number, event_id,
    occurred_at, received_at, payload
) AS (
    VALUES
    (1, 'VD-01', 'E-B',
     timestamp '2030-02-10 09:05:00',
     timestamp '2030-02-10 09:06:00', 'P-B'),
    (2, 'VD-01', 'E-B',
     timestamp '2030-02-10 09:05:00',
     timestamp '2030-02-10 09:07:00', 'P-B'),
    (3, 'VD-02', 'E-A',
     timestamp '2030-02-10 09:02:00',
     timestamp '2030-02-10 09:09:00', 'Q-A'),
    (4, 'VD-01', 'E-A',
     timestamp '2030-02-10 09:00:00',
     timestamp '2030-02-10 09:12:00', 'P-A'),
    (5, 'VD-01', 'E-C',
     timestamp '2030-02-10 09:08:00',
     timestamp '2030-02-10 09:15:00', 'P-C'),
    (6, 'VD-01', 'E-B',
     timestamp '2030-02-10 09:05:00',
     timestamp '2030-02-10 09:18:00', 'P-B2')
),
observed AS (
    SELECT r.*
    FROM receipts r
    CROSS JOIN params p
    WHERE r.received_at <= p.cutoff
),
grouped AS (
    SELECT
        tracking_number,
        event_id,
        count(*) AS receipt_count,
        count(DISTINCT payload) AS payload_variants,
        count(*) FILTER (WHERE payload IS NULL) AS null_payload_count,
        min(received_at) AS first_received_at,
        max(received_at) AS last_received_at
    FROM observed
    GROUP BY tracking_number, event_id
)
SELECT
    *,
    CASE
        WHEN null_payload_count > 0 THEN 'PAYLOAD_UNVERIFIED'
        WHEN payload_variants > 1 THEN 'KEY_CONTENT_CONFLICT'
        WHEN receipt_count > 1 THEN 'REPEATED_SAME_CONTENT'
        ELSE 'ONE_OBSERVED_RECEIPT'
    END AS observation_class
FROM grouped
ORDER BY tracking_number, event_id;
```

receipt_seq chỉ nhận diện thứ tự nhận quan sát trong mẫu, không là thứ tự nghiệp vụ. Truy vấn nhóm theo **hai cột**, không ghép chuỗi tùy ý; nối mã thiếu phân cách hoặc phân cách có thể xuất hiện trong mã dễ tạo khóa ghép sai.

### 8.3. Kết quả theo mốc

Tại 09:16 có 5 lần nhận, 4 cặp khóa duy nhất:

- VD-01/E-B có 2 lần, một nội dung P-B → truyền lặp cùng nội dung trong mẫu.
- VD-01/E-A và VD-01/E-C mỗi cặp một lần.
- VD-02/E-A khác VD-01/E-A, không gộp.

Đổi cutoff thành 09:19 trong dữ liệu mẫu sẽ đưa lần 6 vào phạm vi. VD-01/E-B có **3 lần nhận, 2 nội dung khác nhau**, nên nhóm là KEY_CONTENT_CONFLICT. Không được gọi cả nhóm là ba sự kiện mới hoặc ba lần lặp bình thường.

COUNT(DISTINCT payload) không tính null. Vì vậy truy vấn có kiểm tra null riêng; không để một payload thiếu bị coi như cùng nội dung đã xác minh. Trong dữ liệu thật, phép so nội dung còn cần xác nhận trường nào mang nghĩa nghiệp vụ và phép ánh xạ nào được phép.

### 8.4. Không dùng DISTINCT để che xung đột

SELECT DISTINCT tracking_number, event_id chỉ giữ một dòng khóa nhưng làm mất thông tin nội dung khác nhau. Nó có thể hữu ích để so tập khóa, nhưng chưa đủ kiểm tra dữ kiện.

Tương tự, MIN(payload) hoặc lấy dòng nhận cuối có thể chọn một giá trị về mặt kỹ thuật, không tự là quyết định bản nào đúng. Cần nguồn và cơ chế hiệu chỉnh để giải quyết xung đột.

## 9. Đối soát thiếu theo cùng phạm vi và mốc

### 9.1. Giả định nguồn của phép đối soát

Trong ví dụ tiếp theo, **giả định học tập** nguồn đã xác nhận đủ ba sự kiện **VD-01 phát sinh đến 09:10**: E-A/P-A, E-B/P-B, E-C/P-C.

Nguồn không xác nhận tập VD-02 và không nói về sự kiện phát sinh sau 09:10. Đây là điều kiện để kết luận có giới hạn, không phải cam kết của một nguồn thật.

### 9.2. Truy vấn C: so nguồn với tập nhận tại 09:10

```sql
WITH
params AS (
    SELECT timestamp '2030-02-10 09:10:00' AS cutoff
),
source_events (tracking_number, event_id, payload) AS (
    VALUES
    ('VD-01', 'E-A', 'P-A'),
    ('VD-01', 'E-B', 'P-B'),
    ('VD-01', 'E-C', 'P-C')
),
receipts (tracking_number, event_id, received_at, payload) AS (
    VALUES
    ('VD-01', 'E-B', timestamp '2030-02-10 09:06:00', 'P-B'),
    ('VD-01', 'E-B', timestamp '2030-02-10 09:07:00', 'P-B'),
    ('VD-02', 'E-A', timestamp '2030-02-10 09:09:00', 'Q-A'),
    ('VD-01', 'E-A', timestamp '2030-02-10 09:12:00', 'P-A'),
    ('VD-01', 'E-C', timestamp '2030-02-10 09:15:00', 'P-C')
),
received_in_scope AS (
    SELECT r.*
    FROM receipts r
    CROSS JOIN params p
    WHERE r.received_at <= p.cutoff
      AND r.tracking_number = 'VD-01'
),
received_grouped AS (
    SELECT
        tracking_number,
        event_id,
        count(*) AS receipt_count,
        count(DISTINCT payload) AS payload_variants,
        count(*) FILTER (WHERE payload IS NULL) AS null_payload_count,
        min(payload) AS comparable_payload
    FROM received_in_scope
    GROUP BY tracking_number, event_id
)
SELECT
    coalesce(s.tracking_number, r.tracking_number) AS tracking_number,
    coalesce(s.event_id, r.event_id) AS event_id,
    s.payload AS source_payload,
    r.receipt_count,
    CASE
        WHEN s.event_id IS NULL THEN 'ONLY_IN_RECEIVED_SCOPE'
        WHEN r.event_id IS NULL THEN 'NOT_RECEIVED_AT_CUTOFF'
        WHEN r.null_payload_count > 0 THEN 'PAYLOAD_UNVERIFIED'
        WHEN r.payload_variants > 1 THEN 'KEY_CONTENT_CONFLICT'
        WHEN s.payload IS DISTINCT FROM r.comparable_payload
            THEN 'CONTENT_DIFFERENCE'
        ELSE 'MATCHED_CONTENT'
    END AS reconciliation_result
FROM source_events s
FULL OUTER JOIN received_grouped r
    ON r.tracking_number = s.tracking_number
   AND r.event_id = s.event_id
ORDER BY tracking_number, event_id;
```

Trong mẫu, source_events được dựng có khóa duy nhất và payload khác null. MIN(payload) chỉ được dùng để so nội dung sau khi đã kiểm tra không null và không có nhiều phiên bản. Nó không được dùng để chọn bên thắng khi xung đột.

Nguồn thật cũng phải được kiểm tra chất lượng khóa, nội dung và phạm vi; nếu nguồn có nhiều dòng cùng khóa, phép join có thể nhân bản kết quả. Không tự áp truy vấn mẫu mà bỏ điều kiện dữ liệu này.

### 9.3. Diễn giải kết quả

Tại cutoff 09:10:

- E-B khớp nội dung, có 2 lần nhận trong phạm vi.
- E-A và E-C chưa nhận tại mốc chốt so với nguồn đã xác nhận.
- VD-02 bị loại khỏi phạm vi đối soát vì nguồn chỉ bao phủ VD-01; không bị gọi là dư/sai.

Đổi cutoff sang 09:16 sẽ thấy ba cặp VD-01 khớp với tập nguồn **phát sinh đến 09:10**. Điều này không chứng minh mọi sự kiện tương lai đã đủ hoặc trạng thái giao hàng cuối đúng.

NOT_RECEIVED_AT_CUTOFF không tự là “mất vĩnh viễn”. Cần bằng chứng khác để xác định nguyên nhân hoặc việc cung cấp lại.

## 10. Ca hoàn tiền độc lập: tổng nghiệp vụ khác tổng lần truyền

### 10.1. Dữ kiện cần giữ

Đơn hàng **900.000 đồng** có hai khoản hoàn **300.000** và **200.000 đồng**; yêu cầu thứ hai gửi trùng.

Kết quả duy nhất phải là **500.000 đồng** đã hoàn và **400.000 đồng** còn lại. Lần truyền lại không tạo khoản thứ ba.

Để viết truy vấn tự chứa, bài dùng mã giả lập RF-A/RF-B biểu thị hai yêu cầu nghiệp vụ được cho là riêng biệt. Đây là **nhãn học tập**, không phải khóa kỹ thuật đã được đề bài xác nhận cho một dịch vụ thật. Trong công việc, cần làm rõ cơ chế nhận diện yêu cầu mới/lặp từ nguồn phù hợp.

### 10.2. Truy vấn D: kiểm tra trước khi cộng theo khóa nghiệp vụ

```sql
WITH
orders (order_id, order_amount_vnd) AS (
    VALUES ('ORD-01', 900000::numeric)
),
refund_transmissions (
    transmission_no, order_id, refund_id, amount_vnd
) AS (
    VALUES
    (1, 'ORD-01', 'RF-A', 300000::numeric),
    (2, 'ORD-01', 'RF-B', 200000::numeric),
    (3, 'ORD-01', 'RF-B', 200000::numeric)
),
grouped AS (
    SELECT
        order_id,
        refund_id,
        count(*) AS transmission_count,
        count(DISTINCT amount_vnd) AS amount_variants,
        count(*) FILTER (WHERE amount_vnd IS NULL) AS null_amount_count,
        min(amount_vnd) AS single_amount_candidate
    FROM refund_transmissions
    GROUP BY order_id, refund_id
),
checked AS (
    SELECT
        *,
        (
            amount_variants = 1
            AND null_amount_count = 0
        ) AS comparable_refund
    FROM grouped
),
summary AS (
    SELECT
        order_id,
        sum(transmission_count) AS transmission_count,
        count(*) AS unique_refund_key_count,
        count(*) FILTER (
            WHERE NOT comparable_refund
        ) AS unresolved_key_count,
        CASE
            WHEN count(*) FILTER (WHERE NOT comparable_refund) = 0
            THEN sum(single_amount_candidate)
        END AS unique_refund_total
    FROM checked
    GROUP BY order_id
)
SELECT
    o.order_id,
    s.transmission_count,
    s.unique_refund_key_count,
    s.unresolved_key_count,
    s.unique_refund_total,
    o.order_amount_vnd - s.unique_refund_total AS remaining_vnd
FROM orders o
JOIN summary s ON s.order_id = o.order_id;
```

Kết quả:

| Lần truyền | Khóa hoàn duy nhất | Khóa còn chưa đối chiếu được | Hoàn duy nhất | Còn lại |
|---:|---:|---:|---:|---:|
| 3 | 2 | 0 | 500.000 | 400.000 |

MIN(amount_vnd) ở đây chỉ là ứng viên dùng sau khi kiểm tra mọi giá trị của cùng khóa đã biết và giống nhau. Nếu có xung đột/thiếu, tổng trong mẫu được để null để không công bố một tổng một phần như tổng hoàn chỉnh.

Truy vấn minh họa đúng dữ kiện của bài, chưa bao phủ mọi ràng buộc của dịch vụ hoàn tiền thật như nguồn kết quả thực hiện, trạng thái, quyền hoặc giao dịch đảo. Không tự coi những chi tiết đó đã được kiểm chứng.

### 10.3. Vì sao không dùng SUM(DISTINCT amount_vnd)?

DISTINCT theo số tiền loại các giá trị bằng nhau, không nhận diện ý định nghiệp vụ. Hai khoản khác nhau có thể cùng số tiền, nên cách đó có thể làm thiếu tổng.

Trong mẫu này nó tình cờ ra 500.000, nhưng kết quả tình cờ đúng không chứng minh truy vấn đúng quy tắc. Cần nhóm theo nhận diện nghiệp vụ có căn cứ, kiểm tra nội dung và nguồn kết quả trước khi cộng.

Ngược lại, SUM trên mọi lần truyền ra **700.000 đồng**, sai vì đếm lặp RF-B. Nó có thể đúng nếu mục đích là cộng giá trị của các bản tin, nhưng không được gắn nhãn tổng hoàn nghiệp vụ.

## 11. Những kiểm tra dữ liệu phải làm trước phép tổng hợp

### 11.1. Khóa không được giả định đúng chỉ vì tên cột

Cần hỏi:

- Khóa nào được xác nhận duy nhất ở hạt đang xét?
- Thành phần khóa có null hoặc rỗng không?
- Một khóa có nhiều nội dung khác nhau không?
- Khóa có phạm vi theo đơn hàng/vận đơn/nguồn nào?
- Dữ liệu liên quan có cùng phiên bản và mốc chốt không?

Một truy vấn GROUP BY chạy được vẫn có thể gom những dòng sai đối tượng nếu chọn thiếu khóa.

### 11.2. Join có thể nhân số dòng

Nếu một phiếu có nhiều chứng từ hoặc nhiều sự kiện, nối trực tiếp rồi COUNT(*) có thể đếm cùng phiếu nhiều lần. Trước khi tính tỷ lệ, xác định hạt của từng tập và cách đưa về một dòng/phiếu theo quy tắc có căn cứ.

Có thể dùng EXISTS khi chỉ cần kiểm tra sự tồn tại, hoặc tổng hợp quan hệ nhiều dòng theo nghĩa đã xác nhận. Không dùng DISTINCT cuối cùng để che mọi hiện tượng nhân dòng: nó có thể làm mất một khác biệt cần điều tra.

Mẫu requests ở truy vấn A đã có một dòng/phiếu và bằng chứng đầu tiên dựng sẵn. Truy vấn không minh họa cách tự lấy lần đầu từ một log thật chưa biết cấu trúc.

### 11.3. Đầu tiên theo cái gì?

Muốn lấy phân công đầu, nhận đầu hoặc sự kiện trước, cần căn cứ thứ tự. MIN(id) chưa tự nghĩa thời điểm nghiệp vụ sớm nhất; ORDER BY received_at chưa tự là thứ tự xảy ra.

Nếu dùng ROW_NUMBER hoặc LAG trong dữ liệu thật, phải có phạm vi PARTITION BY và thứ tự đủ xác định, cùng cách xử lý đồng mốc/xung đột. Không để thứ tự dòng vật lý của bảng trở thành quy tắc nghiệp vụ.

Với ca giao hàng, mốc xảy ra cần nguồn xác nhận. Sắp được các bản tin theo mốc nhận không tự cho phép chọn trạng thái nghiệp vụ cuối.

### 11.4. Kết quả rỗng cần được giải thích

Một truy vấn phản ví dụ trả 0 dòng có thể do:

- Không có vi phạm trong mẫu.
- Mẫu không có dòng đủ điều kiện.
- Bộ lọc bỏ sai dữ liệu.
- Join làm mất những dòng cần kiểm tra.
- Dữ liệu chưa xác minh bị loại mà không được báo riêng.

Vì vậy, báo cùng số dòng gốc, số đủ điều kiện, số chưa biết và số phản ví dụ theo mục đích. Không chỉ gửi ảnh “0 rows” rồi kết luận quy tắc đúng.

### 11.5. Kiểm tra các nhóm chưa xác minh

Null không phải nhóm duy nhất cần chú ý. Một mã ngoài miền, mốc bắt đầu trước mốc giao hoặc cờ “đã xác minh” mâu thuẫn với dữ kiện cũng cần làm rõ.

Nhóm DATA_REQUIRES_REVIEW nên giữ chi tiết để người có trách nhiệm kiểm tra. Không đổi mọi bất thường thành một giá trị mặc định nhằm giữ số liệu tổng hợp liên tục.

## 12. Từ SQL tới hồ sơ bằng chứng BA

### 12.1. Trình bày kết quả đủ để người khác đánh giá

Một ghi nhận nên có:

| Thành phần | Nội dung |
|---|---|
| Câu hỏi | Quy tắc hoặc kết quả nào đang được kiểm chứng |
| Nguồn | Dữ liệu mẫu/ảnh chụp, cách chuẩn bị và phạm vi được phép dùng |
| Hạt và khóa | Một dòng là gì; join/group theo gì |
| Căn cứ | Quy tắc, phiên bản và điều kiện áp dụng |
| Truy vấn | Nội dung dùng, hệ quản trị/cú pháp, tham số/mốc |
| Kết quả | Dòng chi tiết, nhóm đủ điều kiện, phản ví dụ và tổng hợp |
| Chưa biết | Dữ kiện thiếu, xung đột, phạm vi không bao phủ |
| Kết luận | Điều được bằng chứng hỗ trợ |
| Việc tiếp theo | Câu hỏi/đề nghị và bên cần xác nhận |

Không cần xuất mọi cột chỉ để chứng minh truy vấn đã chạy. Giữ đúng thông tin cần kiểm tra và cơ chế chia sẻ đã được xác nhận.

### 12.2. Ví dụ kết luận cho truy vấn A

> Trong mẫu 10 phiếu của bài, 4 phiếu đủ điều kiện đo sai cấp lần đầu và có cấp đầu đã xác minh. P02 giao HEAD thay DIRECTOR ở đúng 20 triệu, tỷ lệ 1/4 = 25%. Có các nhóm riêng về tiền không hợp lệ/chưa biết, thiếu/chưa xác minh chứng từ và cấp đầu chưa xác minh. Kết quả không đại diện cho dữ liệu vận hành thật hoặc toàn bộ vòng đời phê duyệt.

Kết luận chỉ ra phản ví dụ và giới hạn. Nó không tự quy nguyên nhân cho UI, DMN hoặc phân công; cần điều tra điểm nối nếu dữ liệu thật có sai lệch tương tự.

### 12.3. Truy vấn không tự cho quyền hiệu chỉnh

Phát hiện P02 sai không cho phép chạy UPDATE để đổi cấp đầu trong lịch sử. Cấp đầu là bằng chứng điều đã xảy ra. Nếu cần chuyển lại hoặc sửa dữ kiện, phải phân biệt hành động nghiệp vụ với hiệu chỉnh thông tin sai và theo cơ chế thực tế.

Bài chỉ đọc dữ liệu giả lập. Không có bước sửa dữ liệu thật, chạy lại giao dịch hay gửi yêu cầu tới đối tác.

### 12.4. Kiểm tra lặp lại sau thay đổi

Nếu quy tắc, bộ lọc, ánh xạ hoặc nguồn thay đổi, cần biết phép kiểm chứng nào bị ảnh hưởng. Giữ phiên bản truy vấn và mẫu để giải thích chênh lệch.

Không âm thầm thay mẫu số, lấy cấp cuối hoặc đổi mốc thời gian rồi so tỷ lệ mới với cũ như cùng một chỉ số. Khác biệt phải được nêu và có căn cứ.

## 13. Hai bài lựa chọn cần tập dữ liệu riêng

Fit-Gap so sánh **hai phương án CRM**. Bài lựa chọn nhà cung cấp dùng **ba hồ sơ độc lập**, loại bên **chưa chứng minh đủ điều kiện trước chấm điểm**.

Nếu SQL hỗ trợ kiểm tra bảng đánh giá, cần xác định đúng bộ hồ sơ, tiêu chí/phiên bản, nguồn bằng chứng điều kiện và hạt dữ liệu. Một điểm số không chứng minh hồ sơ đã đủ điều kiện.

Không dùng CASE tự gán “đạt” khi bằng chứng null. Không cộng điểm giá để bù điều kiện bắt buộc. Nếu được phép bổ sung, phải hoàn tất xác minh điều kiện trước khi chấm ở vòng tương ứng.

Bài không cung cấp tính năng CRM thật, nội dung điều kiện, trọng số hoặc điểm hồ sơ. Không tự tạo dữ liệu đó để đưa hai bài vào cùng phép tính.

## 14. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Bắt đầu viết SQL khi chưa biết quy tắc | Truy vấn phản ánh suy đoán | Viết điều kiện, kết quả và nguồn trước |
| Một dòng truyền là một nghiệp vụ | Đếm/cộng trùng | Xác định hạt và khóa |
| Tính kỳ vọng rồi dùng làm thực tế | Tự chứng minh bằng chính quy tắc | Có bằng chứng thực tế độc lập |
| Dùng > thay >= tại ngưỡng | Sai đúng 20 triệu | Có ca bằng ranh giới |
| Bỏ chứng từ khỏi điều kiện | Chọn cấp cho phiếu chưa đủ | Giữ thứ tự và miền áp dụng |
| Dùng cấp cuối cho lỗi đầu | Che sai lệch đã được sửa | Giữ bằng chứng phân công đầu |
| Null đổi thành 0 | Báo cáo đẹp giả | Tách nhóm chưa xác minh |
| COUNT(DISTINCT) bỏ mất null | Thiếu bị coi đã biết | Kiểm tra thiếu riêng |
| DISTINCT che khác nội dung | Mất xung đột | Phân loại trước khi so/cộng |
| SUM(DISTINCT số tiền) thay khóa | Gộp hai khoản khác nhau cùng giá trị | Theo nhận diện nghiệp vụ |
| Join nhiều-nhiều không kiểm soát | Mẫu số/tổng bị nhân | Kiểm tra hạt và quan hệ trước |
| Chỉ gửi kết quả 0 dòng | Không biết phạm vi đủ điều kiện | Báo tập gốc, mẫu số và chưa biết |
| Dùng SELECT là mặc định an toàn | Có thể có tác động trong CTE/hàm | Xem toàn truy vấn, quyền và phạm vi |
| Đổi mã là coi dữ liệu thật đã ẩn danh | Bỏ thông tin còn nhận diện | Dùng dữ liệu đã được chuẩn bị/xác nhận đúng mục đích |
| Truy vấn đúng là coi tích hợp hoàn tất | Bỏ giới hạn nguồn/chặng/môi trường | Kết luận theo bằng chứng thực tế |

## 15. Bài tập tự thực hành

Các câu SQL trong bài là chỉ đọc trên dữ liệu dựng trong CTE/VALUES. Không truy cập hay sửa dữ liệu thật. Dùng cú pháp PostgreSQL 18 trong phạm vi bài; nếu chuyển hệ quản trị, phải kiểm tra khác biệt cú pháp và kiểu dữ liệu.

### Bài 1. Tìm phản ví dụ quy tắc phê duyệt

Dùng quy tắc:

- Tiền nguyên dương kiểm tra trước.
- Tiền hợp lệ nhưng thiếu chứng từ trả bổ sung trước chọn cấp.
- Phiếu đủ điều kiện dưới 20 triệu tới trưởng bộ phận; từ 20 triệu tới giám đốc.

Dữ liệu mẫu:

| ID | Tiền | Chứng từ | Cấp đầu xác minh |
|---|---:|---|---|
| P01 | 19.999.999 | COMPLETE | HEAD |
| P02 | 20.000.000 | COMPLETE | HEAD |
| P03 | 25.000.000 | MISSING | DIRECTOR |
| P04 | 0 | COMPLETE | HEAD |
| P05 | 30.000.000 | COMPLETE | DIRECTOR |
| P06 | 5.000.000 | COMPLETE | HEAD |
| P07 | 30.000.000 | COMPLETE | chưa xác minh |

Yêu cầu:

1. Viết CTE/VALUES chỉ đọc tạo mẫu.
2. Tính kỳ vọng theo thứ tự điều kiện.
3. Tìm phản ví dụ sai cấp trong mẫu số.
4. Tách P03/P04 và P07 khỏi tỷ lệ, nêu lý do.
5. Tính tỷ lệ sai cấp.

### Bài 2. Tính chờ có nhóm chưa biết

Dùng bốn phiếu đủ điều kiện đo:

- P01: giao 09:00, bắt đầu 09:06.
- P02: giao 09:00, bắt đầu 09:04.
- P05: giao 09:20, xác nhận chưa bắt đầu tại 10:00.
- P06: giao 09:30, chưa xác minh tình trạng bắt đầu.

Yêu cầu:

- Viết phân loại COMPLETED_WAIT, OPEN_WAIT, START_UNKNOWN.
- Tính phút chờ hoàn tất và tuổi chờ đang mở.
- Tính trung bình chỉ nhóm hoàn tất.
- Nêu vì sao không COALESCE null thành 0.

### Bài 3. Đối soát sự kiện giao hàng

Nguồn VD-01 tại 09:10: E-A/P-A, E-B/P-B, E-C/P-C. Lịch sử nhận trước 09:16:

- VD-01/E-B/P-B lúc 09:06.
- VD-01/E-B/P-B lúc 09:07.
- VD-02/E-A/Q-A lúc 09:09.
- VD-01/E-A/P-A lúc 09:12.
- VD-01/E-C/P-C lúc 09:15.

Yêu cầu:

1. Dùng GROUP BY **cặp** tracking_number + event_id.
2. Tìm số lần nhận, số payload khác nhau và nhóm lặp.
3. So nguồn VD-01 với tập nhận tại cutoff 09:10.
4. Diễn giải NOT_RECEIVED_AT_CUTOFF.
5. Nêu vì sao không SELECT DISTINCT rồi coi mọi cặp khớp.

### Bài 4. Xung đột cùng khóa

Thêm VD-01/E-B/P-B2 lúc 09:18.

Hãy sửa truy vấn phân loại để tách:

- REPEATED_SAME_CONTENT.
- KEY_CONTENT_CONFLICT.
- PAYLOAD_UNVERIFIED.
- ONE_OBSERVED_RECEIPT.

Nêu vì sao không lấy MIN(payload), MAX(payload) hoặc dòng nhận cuối làm giá trị chuẩn khi chưa có quy tắc.

### Bài 5. Ca hoàn tiền

Dữ liệu truyền:

- ORD-01/RF-A/300.000.
- ORD-01/RF-B/200.000.
- ORD-01/RF-B/200.000.

Viết truy vấn:

- Đếm lần truyền.
- Đếm khóa hoàn duy nhất.
- Phát hiện khóa có nhiều số tiền hoặc null.
- Tính tổng hoàn duy nhất chỉ khi các khóa so sánh được.
- Tính còn lại từ 900.000.
- Nêu vì sao SUM(DISTINCT amount_vnd) không thay khóa nghiệp vụ.

### Bài 6. Kiểm tra truy vấn có thể sai hạt

Giả sử một phiếu có hai dòng chứng từ và một dòng phân công trong các bảng khác nhau. Một truy vấn join ba bảng rồi COUNT(*) để tính số phiếu sai cấp.

Hãy:

1. Nêu vì sao số dòng có thể bị nhân.
2. Chỉ ra cách xác định hạt trước khi join.
3. Nêu khi nào EXISTS hoặc tổng hợp con có thể phù hợp.
4. Nêu vì sao DISTINCT cuối truy vấn không tự chứng minh số liệu đúng.
5. Viết câu hỏi cần xác nhận về khóa/liên hệ.

### Bài 7. Ba nhóm lựa chọn riêng

Một bảng đánh giá chứa cả:

- Hai phương án CRM.
- Ba hồ sơ nhà cung cấp.
- Một hồ sơ nhà cung cấp chưa chứng minh điều kiện nhưng có điểm giá.

Hãy nêu điều kiện lọc và mã bộ hồ sơ cần có trước khi tính điểm. Không tự gán giá trị điều kiện, điểm hoặc trọng số. Giải thích vì sao cùng kiểu numeric không làm hai bài thành một tập.

## 16. Gợi ý tự đối chiếu

### Bài 1

Kỳ vọng:

- P01 HEAD khớp.
- P02 DIRECTOR nhưng cấp đầu HEAD → 1 lỗi.
- P03 RETURN_FOR_DOCUMENTS, báo riêng vì đã chọn cấp.
- P04 INVALID_AMOUNT, báo riêng.
- P05 DIRECTOR khớp.
- P06 HEAD khớp.
- P07 DIRECTOR nhưng cấp đầu chưa xác minh, ngoài mẫu số.

Mẫu số P01/P02/P05/P06 = 4; tử số P02 = 1; tỷ lệ **25%**. Cần trả chi tiết P03/P04/P07 thay vì đưa vào tử số.

### Bài 2

- P01 6 phút.
- P02 4 phút.
- P05 tuổi chờ mở 40 phút tại 10:00.
- P06 START_UNKNOWN.

Trung bình hoàn tất **5 phút** trên 2 phiếu. COALESCE null thành 0 sẽ làm trung bình giảm giả; nhóm chưa biết phải được báo riêng.

### Bài 3

Trước 09:16 có 5 lần nhận, 4 cặp khóa duy nhất toàn tập: VD-01/E-B (lặp), VD-02/E-A, VD-01/E-A, VD-01/E-C. Riêng VD-01 có 4 lần nhận, 3 cặp duy nhất.

Tại cutoff 09:10, chỉ VD-01/E-B đã nhận; E-A/E-C NOT_RECEIVED_AT_CUTOFF so với nguồn đã xác nhận. Chưa kết luận mất vĩnh viễn.

DISTINCT chỉ giữ khóa, có thể che số lần lặp và nội dung xung đột; nó không chứng minh cặp khóa đủ hoặc payload đúng.

### Bài 4

Sau thêm P-B2:

- VD-01/E-B: 3 lần nhận, 2 payload → KEY_CONTENT_CONFLICT.
- Không chọn MIN/MAX/dòng cuối nếu chưa có nguồn hiệu chỉnh.
- Nếu payload null xuất hiện, phải báo PAYLOAD_UNVERIFIED riêng; null không tự bằng payload khác.

### Bài 5

Kết quả:

- 3 lần truyền.
- 2 khóa hoàn duy nhất.
- Không khóa có nhiều số tiền/null trong dữ liệu mẫu.
- Tổng duy nhất = 300.000 + 200.000 = **500.000**.
- Còn **400.000**.
- SUM(DISTINCT amount_vnd) chỉ trùng kết quả trong mẫu; nếu hai khoản khác nhau cùng 200.000, nó sẽ bỏ một khoản. Phải nhóm theo khóa nghiệp vụ đã được xác nhận.

### Bài 6

Join nhiều dòng chứng từ với nhiều dòng phân công tạo tích Descartes theo phiếu, làm COUNT và tổng bị nhân. Cần biết hạt từng bảng và đưa mỗi quan hệ về hạt phiếu bằng tổng hợp con hoặc dùng EXISTS khi chỉ cần kiểm tra tồn tại.

DISTINCT cuối có thể xóa dòng trùng do join nhưng cũng che khác biệt, không sửa logic chọn dòng đầu hay nguồn. Cần xác nhận khóa phiếu, quan hệ một-nhiều và định nghĩa “phân công đầu”.

### Bài 7

Tách bộ hồ sơ bằng cột loại/bộ định danh và phiên bản. Lọc điều kiện bắt buộc của **nhà cung cấp** trước khi chấm; hồ sơ chưa chứng minh đủ không vào điểm ở vòng hiện tại. Lọc nhu cầu/tiêu chí Fit-Gap riêng cho **hai CRM**.

Numeric chỉ là kiểu dữ liệu, không nói hai tập có cùng nghĩa hoặc quy tắc. Không tự tạo trọng số, điểm hay điều kiện từ đề chưa cung cấp.

## 17. Bảng kiểm SQL chỉ đọc

- Câu hỏi và quy tắc nguồn được viết trước truy vấn.
- Dữ liệu mẫu hoàn toàn giả lập/được cho phép và có hạt rõ.
- Khóa, đơn vị, phạm vi và mốc chốt được xác định.
- Truy vấn không có tác động sửa dữ liệu trong toàn bộ câu lệnh/hàm.
- CTE/VALUES được đặt tên và phân bước dễ đọc.
- Kỳ vọng và thực tế không lấy từ cùng một phép tính.
- Null/UNKNOWN/ngoài miền được tách khỏi đúng/sai.
- Mẫu số, tử số và nhóm báo riêng có định nghĩa.
- Join được kiểm tra hạt và khả năng nhân dòng.
- DISTINCT không được dùng để che xung đột.
- Lặp cùng khóa và xung đột nội dung có phân loại riêng.
- Đối soát sự kiện dùng mã vận đơn + mã sự kiện.
- Kết quả NOT_RECEIVED_AT_CUTOFF gắn với mốc/tập nguồn, không gọi mất vĩnh viễn.
- Không dùng cấp cuối/mốc nhấn nút thay sự kiện đúng nghĩa.
- Kết luận ghi phạm vi, phiên bản, nguồn và giới hạn.
- Không chạy UPDATE/DELETE/INSERT hoặc truy cập dữ liệu thật khi chưa có quyền và mục đích.

SQL là công cụ để làm cho câu hỏi nghiệp vụ có thể kiểm tra bằng bằng chứng. Nó không tự chọn nguồn đúng, không tự sửa dữ liệu và không biến một tập mẫu thành đại diện cho toàn bộ vận hành.

## Tài liệu tham khảo

- [PostgreSQL — SET TRANSACTION](https://www.postgresql.org/docs/18/sql-set-transaction.html): tham chiếu chế độ truy cập và mức cô lập giao dịch.
- [PostgreSQL — VALUES Lists](https://www.postgresql.org/docs/18/queries-values.html): tham chiếu tạo bảng hằng trong truy vấn.
- [PostgreSQL — WITH Queries](https://www.postgresql.org/docs/18/queries-with.html): tham chiếu CTE.
- [PostgreSQL — Comparison Functions and Operators](https://www.postgresql.org/docs/18/functions-comparison.html): tham chiếu phép so sánh và xử lý null.

Các mã, bảng và kết quả trong bài là dữ liệu giảng dạy giả lập. Khi kiểm chứng hệ thống thật, cần xác nhận quyền, phạm vi dữ liệu, hạt, nguồn và quy định sử dụng dữ liệu trước khi chạy truy vấn.
