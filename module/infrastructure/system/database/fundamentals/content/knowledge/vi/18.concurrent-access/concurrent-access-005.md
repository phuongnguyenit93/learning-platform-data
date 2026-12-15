# Khóa chia sẻ, khóa độc quyền và phạm vi khóa: khái niệm cơ bản

Hai nhân viên cùng xử lý đăng ký lớp học. Một người đang xác nhận thông tin lớp; người kia cần sửa sức chứa. Nếu cả hai thao tác đồng thời mà không có cơ chế phối hợp, một người có thể đọc dữ liệu cũ trong khi người kia thay đổi, hoặc hai yêu cầu cùng chiếm một chỗ cuối cùng.

Hệ quản trị cơ sở dữ liệu (DBMS) dùng **khóa (lock)** để điều phối những thao tác đồng thời có thể xung đột. Hai khái niệm nền tảng là:

- **Khóa chia sẻ (shared lock, thường ký hiệu S):** cho phép nhiều giao dịch cùng giữ khóa tương thích để đọc hoặc kiểm tra dữ liệu; thường ngăn giao dịch khác sửa/xóa đối tượng đang bị khóa.
- **Khóa độc quyền (exclusive lock, thường ký hiệu X):** dành quyền thao tác độc quyền trên đối tượng theo phạm vi khóa; thường ngăn các khóa xung đột khác được cấp cho giao dịch khác.

Khóa còn có **phạm vi (granularity/scope)**: có thể áp dụng trên hàng, trang dữ liệu, bảng hoặc đối tượng rộng hơn. Phạm vi càng rộng thường càng dễ điều phối nhưng càng có thể hạn chế những giao dịch không liên quan; phạm vi càng hẹp thường cho phép nhiều giao dịch song song hơn nhưng cần quản lý nhiều khóa hơn.

Bài học thuộc chương **Truy cập đồng thời** của module **DATABASE_FUNDAMENTALS**. Nội dung dùng PostgreSQL để minh họa cú pháp khóa hàng và khóa bảng; cách đặt tên, tương thích khóa và hành vi chờ có thể khác giữa các DBMS.

Sau bài học, bạn có thể:

- Giải thích mục đích của khóa trong truy cập đồng thời.
- Phân biệt ý nghĩa cơ bản của khóa chia sẻ và khóa độc quyền.
- Hiểu phạm vi khóa theo hàng, trang, bảng, phạm vi khóa chỉ mục và khóa ứng dụng.
- Dùng PostgreSQL `SELECT ... FOR SHARE`, `SELECT ... FOR UPDATE` và `LOCK TABLE`.
- Phân biệt khóa hàng với MVCC và truy vấn đọc thông thường.
- Nhận diện tranh chấp khóa, chờ khóa, deadlock và rủi ro khi giữ khóa lâu.
- Chọn chiến lược khóa phù hợp với giao dịch và biết giới hạn khác nhau giữa các hệ quản trị.

## 1. Vì sao cơ sở dữ liệu cần khóa?

Một hệ thống có thể nhận nhiều yêu cầu cùng lúc:

- Học viên đăng ký lớp.
- Nhân viên cập nhật sức chứa.
- Tác vụ nền hủy đăng ký hết hạn.
- Báo cáo đọc danh sách học viên.
- Quản trị viên chỉnh sửa thông tin khóa học.

Nếu mỗi giao dịch thao tác như thể mình là người duy nhất đang dùng dữ liệu, các thao tác có thể xen kẽ theo cách tạo ra kết quả sai.

Ví dụ một kho hàng còn 1 sản phẩm. Hai nhân viên cùng đọc số lượng bằng 1, rồi mỗi người xử lý một đơn hàng. Nếu không có phối hợp, cả hai có thể cùng nghĩ sản phẩm vẫn còn và xác nhận hai đơn.

**Khóa giúp điều phối quyền truy cập vào dữ liệu đang có khả năng xung đột.** Khi một giao dịch giữ khóa, giao dịch khác có thể phải chờ, được cấp một khóa tương thích, hoặc bị từ chối tùy chế độ khóa và DBMS.

Khóa không tự thay thế:

- Ràng buộc dữ liệu như `CHECK`, `UNIQUE`, `PRIMARY KEY`, `FOREIGN KEY`.
- Giao dịch `BEGIN`/`COMMIT`/`ROLLBACK`.
- Mức cô lập giao dịch.
- Quy tắc nghiệp vụ như “một học viên chỉ có một đăng ký đang hoạt động trong một lớp”.

Những cơ chế này phối hợp với nhau để bảo vệ tính đúng đắn của dữ liệu.

## 2. Tình huống minh họa: hai giao dịch cùng cập nhật số chỗ

Giả sử lớp `SQL101` có sức chứa 30 chỗ và hiện có 29 người đăng ký. Hai yêu cầu A và B cùng muốn đăng ký người học mới.

Nếu cả hai giao dịch đều đọc `remaining_seats = 1` trước khi cập nhật, chúng có thể cùng đưa ra quyết định “còn chỗ”. Nếu thao tác kiểm tra và giảm số chỗ không được phối hợp nguyên tử, hệ thống có nguy cơ xác nhận vượt sức chứa.

Một lịch xen kẽ đơn giản:

```text
Giao dịch A                         Giao dịch B
-----------                         -----------
Đọc remaining_seats = 1
                                    Đọc remaining_seats = 1
Quyết định: còn chỗ
                                    Quyết định: còn chỗ
Giảm số chỗ
                                    Giảm số chỗ
Commit
                                    Commit
```

Đây là ví dụ về **race condition**: kết quả phụ thuộc vào cách các thao tác xen kẽ theo thời gian.

Khóa có thể buộc hai giao dịch cập nhật cùng một hàng phải tuần tự hóa ở điểm cần thiết. Khi A đang giữ khóa độc quyền trên hàng lớp, B phải chờ trước khi lấy khóa xung đột. Sau khi A commit, B tiếp tục và đọc trạng thái đã được cập nhật theo quy tắc của mức cô lập.

**Điều quan trọng:** chỉ thêm một câu `SELECT` để kiểm tra còn chỗ chưa đủ. Phải bảo đảm kiểm tra và thay đổi được phối hợp trong cùng một giao dịch với cơ chế khóa hoặc cập nhật nguyên tử phù hợp.

## 3. Khóa chia sẻ và khóa độc quyền

Hai loại khóa cơ bản thường được giới thiệu như sau:

### 3.1. Khóa chia sẻ (S)

Khóa chia sẻ biểu thị quyền truy cập theo chế độ đọc/kiểm tra mà nhiều giao dịch có thể cùng giữ nếu chúng tương thích.

Ví dụ khái niệm:

- Giao dịch A lấy khóa chia sẻ trên một hàng.
- Giao dịch B cũng lấy khóa chia sẻ trên chính hàng đó.
- Hai giao dịch có thể cùng giữ khóa chia sẻ.
- Giao dịch C muốn lấy khóa độc quyền để sửa hàng có thể phải chờ cho đến khi các khóa chia sẻ xung đột được giải phóng.

Khóa chia sẻ hữu ích khi cần bảo vệ dữ liệu khỏi bị thay đổi trong khoảng thời gian một giao dịch thực hiện một chuỗi thao tác phụ thuộc vào dữ liệu đã đọc.

### 3.2. Khóa độc quyền (X)

Khóa độc quyền cho phép một giao dịch thao tác trên đối tượng theo chế độ độc quyền. Các khóa khác xung đột với X thường phải chờ.

Ví dụ:

- Giao dịch A lấy khóa độc quyền trên hàng tồn kho.
- Giao dịch B muốn lấy khóa chia sẻ hoặc khóa độc quyền xung đột trên cùng hàng phải chờ.
- Khi A commit hoặc rollback và khóa được giải phóng, B mới có thể tiếp tục.

### 3.3. Bảng tương thích khái niệm

Ma trận đơn giản dưới đây mô tả hai chế độ S/X trong mô hình cơ bản:

| Khóa đang được giữ | Yêu cầu S | Yêu cầu X |
| --- | --- | --- |
| S | Tương thích | Xung đột |
| X | Xung đột | Xung đột |

Diễn giải:

- Nhiều giao dịch có thể cùng giữ S trên cùng đối tượng.
- Một X thường không thể cùng tồn tại với S hoặc X khác trên cùng đối tượng.
- Khi có xung đột, giao dịch yêu cầu khóa thường phải **chờ** hoặc nhận lỗi timeout/deadlock tùy tình huống.

**Đây là mô hình nhập môn.** DBMS thực tế có nhiều chế độ khóa chi tiết hơn, chẳng hạn khóa ý định (intention), khóa chia sẻ cập nhật, khóa khóa chính và khóa phạm vi chỉ mục. Không nên dùng ma trận S/X đơn giản để suy luận mọi tình huống trên mọi hệ quản trị.

## 4. Khóa được giữ trong bao lâu?

Phạm vi khóa trả lời câu hỏi “khóa đối tượng nào”; **thời hạn khóa (lock duration)** trả lời “khóa được giữ đến khi nào”.

Trong nhiều thao tác khóa tường minh, khóa được giữ cho đến:

- Giao dịch `COMMIT`.
- Giao dịch `ROLLBACK`.
- Giao dịch kết thúc do lỗi hoặc bị hủy theo quy tắc DBMS.

Ví dụ:

```sql
BEGIN;

SELECT course_id, title
FROM courses
WHERE course_id = 'SQL101'
FOR SHARE;

-- Các thao tác phụ thuộc vào thông tin khóa học
-- được thực hiện trong cùng giao dịch.

COMMIT;
```

Trong PostgreSQL, khóa hàng do `FOR SHARE` lấy được giữ đến cuối giao dịch. Nếu chạy câu `SELECT ... FOR SHARE` trong chế độ autocommit, giao dịch thường kết thúc ngay sau câu lệnh nên khóa cũng được giải phóng ngay. Khi cần bảo vệ một chuỗi thao tác, phải mở giao dịch tường minh.

### Khóa câu lệnh và khóa giao dịch

Một số DBMS có chế độ khóa hoặc gợi ý khóa với thời gian giữ khác nhau; có khóa được giữ đến cuối câu lệnh, có khóa được giữ đến cuối giao dịch. Hành vi cụ thể còn phụ thuộc mức cô lập và loại khóa.

Khi đọc tài liệu DBMS, hãy xác định:

1. Khóa được lấy lúc nào?
2. Được giữ đến cuối câu lệnh hay cuối giao dịch?
3. Điều gì giải phóng khóa?
4. Có thể nâng cấp từ S lên X không?
5. Khi chờ khóa, giao dịch có timeout hoặc bị hủy không?

Đừng giả định mọi câu `SELECT` đều giữ khóa cho đến `COMMIT`. Trong PostgreSQL, một `SELECT` thông thường dựa trên MVCC và không lấy khóa chia sẻ hàng theo cách `SELECT ... FOR SHARE` thực hiện.

## 5. Phạm vi khóa (lock granularity)

DBMS có thể khóa ở những mức khác nhau. Các khái niệm phổ biến:

| Phạm vi | Đối tượng được khóa | Ví dụ tác động |
| --- | --- | --- |
| **Hàng (row)** | Một hàng cụ thể. | Khóa hàng đăng ký 501 trong khi cập nhật trạng thái. |
| **Trang (page/block)** | Một khối chứa nhiều hàng hoặc bản ghi chỉ mục. | Một số DBMS có thể khóa cả trang, làm các hàng cùng trang bị ảnh hưởng. |
| **Bảng (table)** | Toàn bộ bảng. | Ngăn một số thao tác ghi hoặc DDL trong thời gian giữ khóa. |
| **Phạm vi khóa (key range)** | Một khoảng giá trị khóa trong chỉ mục. | Ngăn chèn/sửa bản ghi vào khoảng được bảo vệ trong một số mức cô lập. |
| **Đối tượng rộng hơn** | Schema, database hoặc tài nguyên logic. | DDL hoặc tác vụ quản trị cần bảo vệ cấu trúc. |
| **Khóa ứng dụng (advisory)** | Một định danh logic do ứng dụng quy ước. | Chỉ một tiến trình thực hiện tác vụ tổng hợp cho cùng một khóa công việc. |

Không phải DBMS nào cũng hỗ trợ tất cả các mức theo cùng cách. PostgreSQL có khóa bảng, khóa hàng, khóa advisory và cơ chế predicate lock cho Serializable Snapshot Isolation; khóa trang nội bộ có thể xuất hiện trong hoạt động của hệ thống nhưng không phải giao diện khóa hàng phổ biến mà ứng dụng thường thao tác trực tiếp.

### 5.1. Phạm vi càng rộng, càng nhiều thao tác có thể bị ảnh hưởng

Nếu chỉ khóa hàng `enrollments.enrollment_id = 501`, giao dịch khác vẫn có thể cập nhật hàng 502 nếu không có ràng buộc hoặc khóa rộng hơn gây xung đột.

Nếu khóa toàn bộ bảng `enrollments`, những thao tác trên các hàng không liên quan cũng có thể bị chặn tùy chế độ khóa.

Vì vậy, khóa hẹp thường tăng khả năng chạy song song, còn khóa rộng có thể đơn giản hóa một số thao tác nhất quán nhưng giảm concurrency.

### 5.2. Phạm vi khóa và số lượng khóa

Khóa hàng giúp nhiều giao dịch làm việc trên các hàng khác nhau cùng lúc. Đổi lại, một câu lệnh cập nhật hàng triệu hàng có thể cần quản lý rất nhiều khóa hoặc trạng thái khóa.

Khóa bảng có thể giảm số đối tượng khóa cần quản lý, nhưng tác động rộng hơn. Một số DBMS có cơ chế **lock escalation**: khi số khóa nhỏ tăng vượt ngưỡng, hệ thống có thể nâng phạm vi lên bảng hoặc phạm vi rộng hơn. Không được mặc định mọi DBMS đều escalation giống nhau.

## 6. Khóa hàng trong PostgreSQL: FOR SHARE và FOR UPDATE

PostgreSQL hỗ trợ khóa hàng tường minh thông qua các mệnh đề khóa ở cuối câu `SELECT`.

Hai dạng cơ bản:

- `FOR SHARE`: lấy khóa chia sẻ trên các hàng được chọn.
- `FOR UPDATE`: lấy khóa mạnh hơn, thường dùng khi giao dịch dự định sửa hoặc xóa các hàng đó.

Ví dụ bảng:

```sql
CREATE TABLE courses (
    course_id VARCHAR(20) PRIMARY KEY,
    title VARCHAR(200) NOT NULL,
    is_open BOOLEAN NOT NULL DEFAULT TRUE
);

INSERT INTO courses (course_id, title, is_open)
VALUES ('SQL101', 'Nhập môn SQL', TRUE);
```

### 6.1. Lấy khóa chia sẻ

```sql
BEGIN;

SELECT course_id, title, is_open
FROM courses
WHERE course_id = 'SQL101'
FOR SHARE;

-- Thực hiện các bước cần bảo đảm hàng khóa học
-- không bị giao dịch khác sửa/xóa trước khi kết thúc.

COMMIT;
```

Trong PostgreSQL, `FOR SHARE` khóa các hàng được trả về theo chế độ chia sẻ. Một giao dịch khác cũng có thể lấy khóa chia sẻ tương thích trên cùng hàng. Giao dịch muốn cập nhật hoặc xóa hàng đó thường phải chờ.

Khóa chia sẻ hữu ích khi một giao dịch cần bảo đảm dữ liệu tham chiếu không thay đổi trong khi nó thực hiện một chuỗi thao tác phụ thuộc vào dữ liệu ấy.

### 6.2. Lấy khóa độc quyền

```sql
BEGIN;

SELECT course_id, title, is_open
FROM courses
WHERE course_id = 'SQL101'
FOR UPDATE;

UPDATE courses
SET is_open = FALSE
WHERE course_id = 'SQL101';

COMMIT;
```

`FOR UPDATE` lấy khóa hàng mạnh, ngăn các giao dịch khác lấy khóa hàng xung đột hoặc sửa/xóa hàng đó cho đến khi giao dịch kết thúc.

### 6.3. Không có hàng thì không có khóa hàng tương ứng

Nếu câu truy vấn không tìm thấy hàng nào:

```sql
SELECT *
FROM courses
WHERE course_id = 'UNKNOWN'
FOR UPDATE;
```

thì không có hàng kết quả để lấy khóa hàng. Nếu nghiệp vụ cần bảo vệ cả trường hợp **một hàng chưa tồn tại**, cần xem xét khóa phạm vi, khóa advisory, ràng buộc duy nhất hoặc một chiến lược khác. Không thể trông cậy vào `FOR UPDATE` trên một kết quả rỗng để khóa “khoảng trống” trong mọi DBMS.

## 7. Các chế độ khóa hàng của PostgreSQL chi tiết hơn S/X

PostgreSQL không chỉ có đúng hai chế độ khóa hàng S và X. Nó cung cấp bốn chế độ thường thấy qua `SELECT ... FOR ...`:

| Cú pháp | Mục đích khái quát |
| --- | --- |
| `FOR KEY SHARE` | Bảo vệ khóa tham chiếu của hàng; cho phép một số cập nhật không đổi khóa. |
| `FOR SHARE` | Khóa chia sẻ mạnh hơn `KEY SHARE`; ngăn cập nhật/xóa xung đột. |
| `FOR NO KEY UPDATE` | Khóa cập nhật nhưng yếu hơn `FOR UPDATE` khi không thay đổi khóa được tham chiếu. |
| `FOR UPDATE` | Chế độ khóa hàng mạnh nhất trong nhóm này. |

Một số tương thích quan trọng trong PostgreSQL:

- Hai giao dịch cùng lấy `FOR SHARE` trên một hàng có thể tương thích.
- `FOR UPDATE` xung đột với các chế độ khóa hàng khác trên cùng hàng.
- `FOR NO KEY UPDATE` xung đột với `FOR SHARE` và các chế độ cập nhật mạnh hơn.
- `FOR KEY SHARE` có thể tương thích với một số cập nhật không làm thay đổi khóa.

Chi tiết tương thích phụ thuộc chế độ chính xác; khi cần phân tích sâu, dùng bảng xung đột khóa hàng trong tài liệu PostgreSQL của phiên bản triển khai.

**Đừng đồng nhất `FOR SHARE` với `FOR KEY SHARE`.** `KEY SHARE` được thiết kế hẹp hơn để bảo vệ các khóa được tham chiếu, còn `SHARE` ngăn nhiều loại cập nhật hơn.

## 8. Khóa hàng không giống việc chặn mọi truy vấn đọc

PostgreSQL dùng **MVCC (Multi-Version Concurrency Control)** để cho phép nhiều giao dịch đọc các phiên bản dữ liệu phù hợp với snapshot của chúng.

Vì vậy, nếu giao dịch A đang giữ `FOR UPDATE` trên một hàng, một truy vấn `SELECT` thông thường của giao dịch B thường vẫn có thể đọc phiên bản phù hợp với snapshot, thay vì phải chờ khóa hàng như một khóa đọc chia sẻ truyền thống.

Ví dụ:

```sql
-- Phiên A
BEGIN;
SELECT *
FROM courses
WHERE course_id = 'SQL101'
FOR UPDATE;

-- Giữ giao dịch chưa COMMIT.
```

```sql
-- Phiên B
SELECT *
FROM courses
WHERE course_id = 'SQL101';
```

Trong PostgreSQL, `SELECT` thông thường của B thường không bị khóa hàng do A giữ chặn. Nhưng nếu B cũng yêu cầu khóa hàng xung đột:

```sql
-- Phiên B
SELECT *
FROM courses
WHERE course_id = 'SQL101'
FOR SHARE;
```

thì B có thể phải chờ A kết thúc.

Đây là khác biệt quan trọng giữa:

- **Đọc thông thường:** lấy phiên bản dữ liệu theo MVCC snapshot.
- **Đọc có khóa:** yêu cầu DBMS khóa hàng để điều phối với giao dịch ghi/khóa khác.

Hành vi đọc và khóa ở DBMS khác có thể khác, đặc biệt theo isolation level và storage engine.

## 9. Khóa bảng trong PostgreSQL

Ngoài khóa hàng, PostgreSQL có các chế độ khóa bảng. Ví dụ:

```sql
BEGIN;

LOCK TABLE courses IN SHARE MODE;

-- Các thao tác trong giao dịch

COMMIT;
```

`LOCK TABLE ... IN SHARE MODE` lấy khóa bảng ở chế độ `SHARE`. Chế độ này cho phép các truy vấn đọc thông thường, nhưng xung đột với các khóa bảng ghi như `ROW EXCLUSIVE` mà các câu `INSERT`, `UPDATE`, `DELETE` thông thường lấy.

Một số chế độ khóa bảng PostgreSQL thường gặp:

| Chế độ | Ý nghĩa khái quát |
| --- | --- |
| `ACCESS SHARE` | Khóa bảng nhẹ, thường được `SELECT` lấy. |
| `ROW SHARE` | Thường được `SELECT ... FOR UPDATE/SHARE` lấy trên bảng. |
| `ROW EXCLUSIVE` | Thường được `INSERT`, `UPDATE`, `DELETE` lấy. |
| `SHARE` | Cho phép đọc đồng thời nhưng chặn nhiều thao tác ghi. |
| `ACCESS EXCLUSIVE` | Chế độ mạnh nhất, xung đột với mọi chế độ khóa bảng khác; nhiều thao tác DDL cần nó. |

Tên `ROW EXCLUSIVE` dễ gây hiểu nhầm: đây là **tên chế độ khóa bảng** trong PostgreSQL, không có nghĩa câu lệnh chỉ khóa độc quyền một hàng.

### Khi nào khóa bảng hợp lý?

- Một thao tác bảo trì cần ngăn ghi đồng thời vào toàn bảng.
- Một quy trình cần bảo vệ cấu trúc hoặc dữ liệu ở phạm vi bảng.
- Một tác vụ bulk có lý do rõ ràng để chặn các thao tác khác.

Trước khi dùng khóa bảng, hãy cân nhắc liệu khóa hàng hoặc ràng buộc có thể giải quyết vấn đề với phạm vi nhỏ hơn không. Khóa bảng quá rộng có thể làm nghẽn toàn bộ luồng ghi của ứng dụng.

## 10. Khóa hàng, khóa bảng và khóa chỉ mục: ví dụ so sánh

Giả sử có bảng `inventory` với 10.000 sản phẩm.

| Thao tác | Phạm vi khóa thường liên quan | Tác động dự kiến |
| --- | --- | --- |
| Cập nhật tồn kho sản phẩm 1001 | Hàng sản phẩm được cập nhật, cùng các khóa bảng cần thiết. | Giao dịch khác có thể vẫn cập nhật sản phẩm 1002. |
| `SELECT ... FOR UPDATE` với điều kiện trả 10 hàng | Các hàng được chọn và khóa bảng liên quan. | Giao dịch khác có thể bị chặn khi khóa các hàng đó. |
| `LOCK TABLE inventory IN SHARE MODE` | Toàn bảng ở chế độ SHARE. | Có thể chặn thao tác ghi trên nhiều hàng. |
| Truy vấn theo khoảng chỉ mục ở mức cô lập đặc biệt | Có thể có predicate/range locks tùy DBMS. | Ngăn một số phantom hoặc thao tác chèn vào phạm vi. |
| Khóa advisory theo ID công việc | Tài nguyên logic do ứng dụng quy ước. | Điều phối công việc ngay cả khi không khóa một hàng cụ thể. |

**Không suy luận phạm vi khóa chỉ từ điều kiện `WHERE`.** DBMS có thể khóa thêm đối tượng liên quan; loại chỉ mục, isolation level, kế hoạch truy vấn, cascade và cách triển khai storage engine đều có thể ảnh hưởng.

## 11. Khóa phạm vi và phantom: vì sao khóa các hàng hiện có đôi khi chưa đủ?

Giả sử giao dịch A kiểm tra:

```sql
SELECT *
FROM enrollments
WHERE course_code = 'SQL101'
  AND status = 'active';
```

A thấy 29 hàng. Trong khi đó, giao dịch B thêm một đăng ký mới cho `SQL101`. Nếu A chỉ khóa những hàng đã tồn tại, hàng mới do B chèn có thể chưa nằm trong tập khóa ban đầu.

Một hàng mới xuất hiện thỏa điều kiện truy vấn được gọi là **phantom row** trong bối cảnh concurrency.

Một số DBMS và mức cô lập dùng **key-range lock**, predicate lock hoặc cơ chế khác để bảo vệ cả phạm vi điều kiện, không chỉ từng hàng đã có. Trong PostgreSQL, Serializable Snapshot Isolation dùng predicate locks để phát hiện xung đột đọc/ghi có thể gây bất thường; chúng không hoạt động giống khóa hàng chặn thông thường.

Không nên giả định `SELECT ... FOR UPDATE` trên các hàng hiện tại tự khóa mọi hàng tương lai có thể thỏa điều kiện. Nếu cần bảo vệ một quy tắc dạng “tổng số đăng ký cho lớp không được vượt sức chứa”, phải chọn chiến lược giao dịch và ràng buộc thích hợp.

## 12. Ví dụ giao dịch: dùng FOR UPDATE để bảo vệ số chỗ

Một cách đơn giản để minh họa là duy trì số chỗ còn lại trên hàng lớp. Giả sử:

```sql
CREATE TABLE class_offerings (
    offering_id BIGINT PRIMARY KEY,
    remaining_seats INTEGER NOT NULL CHECK (remaining_seats >= 0)
);

INSERT INTO class_offerings (offering_id, remaining_seats)
VALUES (100, 1);
```

Giao dịch đăng ký:

```sql
BEGIN;

SELECT remaining_seats
FROM class_offerings
WHERE offering_id = 100
FOR UPDATE;

-- Sau khi lấy được khóa, ứng dụng kiểm tra giá trị.
-- Nếu còn chỗ thì thực hiện cập nhật:
UPDATE class_offerings
SET remaining_seats = remaining_seats - 1
WHERE offering_id = 100
  AND remaining_seats > 0;

-- Ứng dụng cần kiểm tra số hàng được UPDATE.
-- Nếu không có hàng nào, không còn chỗ; rollback/không tạo đăng ký.

COMMIT;
```

`FOR UPDATE` làm các giao dịch khác muốn khóa/sửa cùng hàng phải chờ. Khi A commit, B tiếp tục và kiểm tra giá trị đã cập nhật.

Tuy nhiên, ví dụ này chỉ minh họa khóa hàng. Một ứng dụng thật phải bảo đảm:

- Chỉ tạo hàng `enrollments` nếu cập nhật số chỗ thành công.
- Cả hai thao tác nằm trong **cùng giao dịch**.
- Nếu chèn đăng ký thất bại, cập nhật số chỗ cũng rollback.
- Không có đường ghi khác bỏ qua quy trình này.
- Có xử lý retry, timeout và lỗi khóa.

### Một cách cập nhật nguyên tử khác

Nếu chỉ cần giảm bộ đếm khi còn chỗ, có thể dùng một câu `UPDATE` có điều kiện:

```sql
UPDATE class_offerings
SET remaining_seats = remaining_seats - 1
WHERE offering_id = 100
  AND remaining_seats > 0
RETURNING remaining_seats;
```

Trong PostgreSQL, câu lệnh này cập nhật hàng phù hợp theo cơ chế đồng thời của DBMS. Ứng dụng kiểm tra có hàng trả về hay không. Nếu không có hàng, không còn chỗ hoặc ID không tồn tại.

Cách cập nhật nguyên tử có thể đơn giản hơn việc đọc rồi quyết định ở ứng dụng. Dù vậy, nếu cần thêm bản ghi đăng ký, hai bước vẫn phải nằm trong một giao dịch để bảo đảm tính nhất quán.

## 13. Chờ khóa (lock wait) và timeout

Khi một giao dịch yêu cầu khóa đang bị giao dịch khác giữ ở chế độ xung đột, nó có thể phải **chờ**.

Ví dụ:

```text
Phiên A:
  BEGIN
  SELECT ... FOR UPDATE  -- lấy khóa hàng
  (chưa COMMIT)

Phiên B:
  BEGIN
  SELECT ... FOR UPDATE  -- chờ A
```

Chờ khóa không nhất thiết là lỗi. Nếu A hoàn tất trong thời gian ngắn, B có thể tiếp tục bình thường. Nhưng nếu A bị treo, giữ transaction lâu hoặc chờ người dùng, B có thể bị chặn rất lâu.

### 13.1. Vì sao cần timeout?

Timeout giúp giới hạn thời gian chờ và bảo vệ hệ thống khỏi các giao dịch treo.

PostgreSQL có tham số:

```sql
SET lock_timeout = '3s';
```

Nếu thao tác cần chờ khóa quá thời gian cấu hình, PostgreSQL phát sinh lỗi. Phạm vi thiết lập có thể là session hoặc transaction tùy cách dùng `SET`/`SET LOCAL`.

Ví dụ chỉ áp dụng trong giao dịch:

```sql
BEGIN;
SET LOCAL lock_timeout = '3s';

SELECT *
FROM courses
WHERE course_id = 'SQL101'
FOR UPDATE;

COMMIT;
```

Nếu bị timeout, ứng dụng phải xử lý lỗi và quyết định retry hoặc trả thông báo phù hợp. Không nên retry vô hạn vì có thể làm tải hệ thống nặng hơn.

### 13.2. Timeout khác deadlock

- **Lock timeout:** giao dịch chờ quá thời gian cho phép.
- **Deadlock:** các giao dịch tạo thành vòng chờ lẫn nhau; DBMS thường phát hiện và hủy một giao dịch để phá vòng.

Cả hai đều cần được xử lý ở tầng ứng dụng.

## 14. Deadlock: khi các giao dịch chờ lẫn nhau

Ví dụ hai hàng A và B:

```text
Giao dịch T1                    Giao dịch T2
-------------                   -------------
Khóa hàng A
                                Khóa hàng B
Yêu cầu khóa hàng B
                                Yêu cầu khóa hàng A
Chờ T2                          Chờ T1
```

T1 giữ A và chờ B; T2 giữ B và chờ A. Không giao dịch nào có thể tiếp tục. Đây là **deadlock (khóa chết)**.

DBMS thường phát hiện chu trình chờ và hủy một giao dịch làm nạn nhân. Giao dịch còn lại có thể tiếp tục sau khi khóa được giải phóng.

### Cách giảm nguy cơ deadlock

1. **Khóa theo cùng thứ tự:** mọi giao dịch cập nhật nhiều hàng nên lấy khóa theo thứ tự ID nhất quán.
2. **Giữ giao dịch ngắn:** không mở transaction rồi chờ người dùng nhập liệu hoặc gọi dịch vụ mạng.
3. **Lấy khóa đúng phạm vi:** không khóa cả bảng nếu chỉ cần một số hàng.
4. **Dùng chỉ mục phù hợp:** tránh quét và khóa nhiều hàng ngoài ý định khi dùng thao tác khóa.
5. **Xử lý retry:** deadlock victim có thể chạy lại toàn bộ giao dịch nếu thao tác có tính idempotent và nghiệp vụ cho phép.
6. **Theo dõi truy vấn:** tìm những luồng có thứ tự cập nhật khác nhau hoặc giữ khóa quá lâu.

Không thể bảo đảm tuyệt đối không bao giờ có deadlock trong hệ thống nhiều giao dịch phức tạp. Mục tiêu là giảm khả năng xảy ra và xử lý đúng khi DBMS báo lỗi.

## 15. Phạm vi khóa liên quan đến chỉ mục và điều kiện truy vấn

Khóa không chỉ phụ thuộc bảng mà còn phụ thuộc cách DBMS tìm dữ liệu.

Ví dụ:

```sql
SELECT *
FROM enrollments
WHERE enrollment_id = 501
FOR UPDATE;
```

Nếu `enrollment_id` là khóa chính, DBMS có thể tìm nhanh hàng mục tiêu qua chỉ mục tương ứng.

Ngược lại, nếu điều kiện không có chỉ mục phù hợp, DBMS có thể phải quét nhiều hàng để tìm các hàng thỏa điều kiện. Tác động khóa thực tế phụ thuộc DBMS và kế hoạch truy vấn; một số hệ có thể khóa nhiều bản ghi hoặc phạm vi chỉ mục trong quá trình tìm.

### InnoDB và next-key locks

MySQL InnoDB có khái niệm record lock, gap lock và next-key lock. Ở một số mức cô lập và loại truy vấn, khóa có thể bao phủ khoảng chỉ mục để ngăn chèn phantom vào phạm vi.

Đây là lý do cùng một câu SQL có thể có phạm vi khóa khác nhau giữa PostgreSQL và MySQL InnoDB. Không được mang mô hình khóa của một DBMS sang hệ khác mà không kiểm tra tài liệu.

### PostgreSQL không tự động escalation khóa hàng thành khóa bảng

PostgreSQL có khóa bảng và khóa hàng riêng. Nó không thực hiện lock escalation tự động theo cách một số DBMS khác có thể làm. Tuy nhiên, một thao tác có thể đồng thời giữ khóa bảng cần thiết và nhiều khóa hàng; lượng khóa lớn vẫn tạo chi phí quản lý và có thể gây nghẽn.

## 16. Khóa tường minh và khóa ngầm định

Không phải mọi khóa đều xuất hiện từ cú pháp `FOR SHARE` hoặc `LOCK TABLE`.

### Khóa ngầm định

DBMS tự lấy khóa khi thực hiện thao tác:

- `INSERT`.
- `UPDATE`.
- `DELETE`.
- Thao tác DDL.
- Truy vấn đọc hoặc ghi có yêu cầu khóa đặc biệt.

Ví dụ, PostgreSQL lấy khóa bảng `ROW EXCLUSIVE` cho các thao tác ghi thông thường, đồng thời khóa hàng tương ứng khi cập nhật/xóa.

### Khóa tường minh

Ứng dụng hoặc người quản trị yêu cầu rõ:

- `SELECT ... FOR UPDATE`.
- `SELECT ... FOR SHARE`.
- `LOCK TABLE ...`.
- Khóa advisory của DBMS.

Khóa tường minh hữu ích khi cần bảo vệ một chuỗi thao tác đọc–kiểm tra–ghi. Tuy nhiên, nó tăng trách nhiệm của người viết ứng dụng: phải mở/đóng transaction đúng, chọn phạm vi phù hợp và xử lý chờ.

## 17. Khóa advisory: khóa tài nguyên logic do ứng dụng định nghĩa

Có những công việc không gắn với một hàng cụ thể nhưng vẫn cần chỉ một tiến trình thực hiện tại một thời điểm, ví dụ:

- Chỉ một worker chạy tác vụ tổng hợp doanh thu tháng.
- Chỉ một tiến trình phát hành báo cáo cho cùng một kỳ.
- Chỉ một tiến trình xử lý một khóa công việc logic.

PostgreSQL hỗ trợ **advisory locks**. Đây là khóa theo mã số do ứng dụng quy ước, không tự gắn với hàng dữ liệu.

Ví dụ:

```sql
BEGIN;

-- Khóa độc quyền theo mã tài nguyên do ứng dụng quy ước.
SELECT pg_advisory_xact_lock(202612, 1);

-- Thực hiện tác vụ tổng hợp trong giao dịch.

COMMIT;
```

`pg_advisory_xact_lock` giữ khóa đến cuối giao dịch. PostgreSQL cũng có các hàm advisory lock ở cấp session, nhưng cần giải phóng đúng cách khi dùng loại đó.

**Advisory lock là cơ chế hợp tác (cooperative):** chỉ những luồng ứng dụng cùng tuân thủ quy ước khóa mới bị điều phối. Nó không tự ngăn một câu `UPDATE` bất kỳ sửa bảng liên quan.

Cần thiết kế mã khóa ổn định, tránh hai tài nguyên khác nhau vô tình dùng cùng một mã và tài liệu hóa quy ước cho mọi worker.

## 18. Khóa và mức cô lập giao dịch

Khóa là một phần của cách DBMS thực thi concurrency; **mức cô lập (isolation level)** xác định những hiện tượng đọc/ghi nào được phép quan sát giữa các giao dịch.

Các mức thường được nhắc đến:

- `READ UNCOMMITTED`.
- `READ COMMITTED`.
- `REPEATABLE READ`.
- `SERIALIZABLE`.

Cách thực thi khác nhau theo DBMS. PostgreSQL dùng MVCC; mức `READ UNCOMMITTED` được xử lý như `READ COMMITTED`, còn `SERIALIZABLE` dùng cơ chế phát hiện xung đột để bảo đảm kết quả tương đương một thứ tự tuần tự, có thể yêu cầu ứng dụng retry giao dịch bị hủy.

### Không phải cứ khóa nhiều là có mức cô lập cao hơn

Một giao dịch có thể dùng khóa tường minh ở `READ COMMITTED` để bảo vệ một hàng cụ thể. Một giao dịch khác có thể dùng `SERIALIZABLE` mà không viết `FOR UPDATE`; DBMS vẫn theo dõi các xung đột cần thiết.

Cần phân biệt:

| Khái niệm | Trả lời câu hỏi |
| --- | --- |
| **Lock mode** | Giao dịch đang giữ/yêu cầu loại khóa nào? |
| **Lock scope** | Khóa áp dụng lên hàng, bảng, phạm vi hay tài nguyên nào? |
| **Lock duration** | Khóa được giữ trong bao lâu? |
| **Isolation level** | Những hiện tượng đồng thời nào được phép quan sát? |
| **Transaction boundary** | Thay đổi nào commit hoặc rollback cùng nhau? |

Không nên dùng khóa tường minh để thay thế việc hiểu isolation level và ngược lại.

## 19. Khóa bi quan và kiểm soát lạc quan

Hai chiến lược thường gặp khi nhiều người cùng cập nhật:

### 19.1. Khóa bi quan (pessimistic locking)

Giả định xung đột có thể xảy ra và lấy khóa trước khi sửa.

Ví dụ:

```sql
BEGIN;

SELECT quantity
FROM inventory
WHERE product_id = 1001
FOR UPDATE;

UPDATE inventory
SET quantity = quantity - 1
WHERE product_id = 1001;

COMMIT;
```

Giao dịch khác muốn sửa cùng hàng phải chờ. Cách này phù hợp khi xung đột thường xuyên hoặc cần đọc trạng thái mới nhất rồi quyết định thay đổi.

### 19.2. Kiểm soát lạc quan (optimistic concurrency)

Đọc dữ liệu cùng một phiên bản hoặc cột version; khi cập nhật, chỉ ghi nếu phiên bản chưa đổi.

Ví dụ bảng có `version`:

```sql
UPDATE inventory
SET quantity = quantity - 1,
    version = version + 1
WHERE product_id = 1001
  AND version = 7
  AND quantity > 0;
```

Nếu không có hàng được cập nhật, có thể dữ liệu đã bị giao dịch khác thay đổi hoặc điều kiện nghiệp vụ không còn đúng. Ứng dụng đọc lại và quyết định xử lý.

Chiến lược này thường tránh giữ khóa tường minh trong suốt thời gian người dùng chỉnh sửa. Tuy nhiên, câu `UPDATE` vẫn dùng cơ chế khóa nội bộ của DBMS khi ghi; “optimistic” không có nghĩa không có khóa nào.

### So sánh

| Tiêu chí | Bi quan | Lạc quan |
| --- | --- | --- |
| Giả định | Xung đột có thể xảy ra; khóa trước. | Xung đột ít; kiểm tra phiên bản lúc ghi. |
| Thời điểm phát hiện | Khi lấy khóa hoặc trong lúc thao tác. | Khi điều kiện cập nhật không còn khớp. |
| Ưu điểm | Quy trình đọc–sửa được bảo vệ rõ ràng. | Tránh giữ khóa lâu trong thời gian người dùng suy nghĩ. |
| Đánh đổi | Có thể chờ khóa, timeout hoặc deadlock. | Có thể phải tải lại và yêu cầu người dùng thử lại. |
| Phù hợp | Tác vụ ngắn, xung đột cao, cần khóa tài nguyên cụ thể. | Chỉnh sửa ít xung đột, dữ liệu có version. |

## 20. Theo dõi khóa và phiên đang chờ trong PostgreSQL

Khi hệ thống chậm bất thường, cần xác định phiên nào đang giữ khóa và phiên nào đang chờ.

PostgreSQL cung cấp view hệ thống `pg_locks` và `pg_stat_activity`. Ví dụ:

```sql
SELECT
    a.pid,
    a.usename,
    a.state,
    a.wait_event_type,
    a.wait_event,
    a.query,
    l.locktype,
    l.mode,
    l.granted
FROM pg_stat_activity AS a
JOIN pg_locks AS l
  ON l.pid = a.pid
WHERE a.datname = current_database()
ORDER BY a.pid, l.locktype, l.mode;
```

Các cột quan trọng:

- `pid`: mã tiến trình/phiên backend.
- `state`: trạng thái phiên.
- `wait_event_type` và `wait_event`: loại sự kiện đang chờ.
- `locktype`: loại tài nguyên bị khóa.
- `mode`: chế độ khóa.
- `granted`: khóa đã được cấp hay đang chờ.

Để xem phiên nào đang chặn phiên nào, có thể dùng:

```sql
SELECT
    blocked.pid AS blocked_pid,
    blocked.query AS blocked_query,
    blocker.pid AS blocker_pid,
    blocker.query AS blocker_query
FROM pg_stat_activity AS blocked
CROSS JOIN LATERAL unnest(pg_blocking_pids(blocked.pid)) AS p(blocker_pid)
JOIN pg_stat_activity AS blocker
  ON blocker.pid = p.blocker_pid;
```

Các truy vấn giám sát có thể cần quyền phù hợp để thấy đầy đủ thông tin phiên khác. Cẩn thận khi chia sẻ nội dung `query`, vì câu SQL có thể chứa dữ liệu nhạy cảm nếu ứng dụng không dùng tham số đúng cách.

## 21. Các lỗi thiết kế và vận hành thường gặp

| Lỗi | Hậu quả | Cách phòng tránh |
| --- | --- | --- |
| Mở transaction rồi chờ người dùng | Khóa bị giữ lâu, nhiều phiên phải chờ. | Chỉ mở transaction sát thời điểm ghi; không chờ thao tác bên ngoài trong lúc giữ khóa. |
| Dùng khóa bảng khi chỉ cần một hàng | Chặn cả thao tác không liên quan. | Dùng khóa hàng hoặc cập nhật có điều kiện nếu phù hợp. |
| Đọc rồi cập nhật nhưng không khóa/kiểm tra version | Lost update hoặc quyết định dựa trên dữ liệu cũ. | `FOR UPDATE`, version column hoặc cập nhật nguyên tử. |
| Tin `FOR UPDATE` khóa cả hàng chưa tồn tại | Giao dịch khác vẫn có thể chèn hàng mới. | Dùng unique constraint, range/predicate lock hoặc advisory lock theo nghiệp vụ. |
| Khóa nhiều hàng theo thứ tự khác nhau | Tăng nguy cơ deadlock. | Lấy khóa theo thứ tự nhất quán. |
| Không xử lý timeout/deadlock | Người dùng thấy lỗi ngẫu nhiên hoặc request treo. | Xử lý mã lỗi, retry có giới hạn và idempotency. |
| Giữ khóa trong lúc gọi API ngoài | Khóa lâu, nghẽn hệ thống. | Dùng outbox/worker sau commit. |
| Giả định SELECT thường luôn bị khóa hàng chặn | Hiểu sai MVCC và nguyên nhân chờ. | Phân biệt đọc thường với đọc có khóa và tra tài liệu DBMS. |
| Giả định mọi DBMS dùng cùng lock granularity | Hành vi khác môi trường triển khai. | Kiểm thử đúng engine, phiên bản và isolation level. |
| Không có chỉ mục cho điều kiện khóa | Quét nhiều dữ liệu, thời gian xử lý dài. | Thiết kế chỉ mục theo truy vấn và đo kế hoạch. |
| Dùng advisory lock nhưng không thống nhất quy ước | Một số luồng bỏ qua khóa và vẫn xung đột. | Tài liệu hóa, dùng chung hàm/thư viện lấy khóa. |
| Coi khóa là ràng buộc dữ liệu | Dữ liệu sai vẫn có thể được ghi qua đường khác. | Kết hợp PK, FK, UNIQUE, CHECK và giao dịch. |

## 22. Quy trình thiết kế thao tác có khóa

Khi một yêu cầu nghiệp vụ cần khóa, hãy làm theo các bước:

1. **Xác định bất biến cần bảo vệ:** ví dụ không vượt sức chứa, không sửa cùng bản ghi đồng thời, chỉ một worker chạy cùng tác vụ.
2. **Xác định đơn vị dữ liệu:** một hàng, nhiều hàng, cả bảng hay tài nguyên logic.
3. **Chọn chiến lược:** ràng buộc, cập nhật nguyên tử, khóa bi quan, version lạc quan, advisory lock hoặc isolation level.
4. **Chọn phạm vi nhỏ nhất đủ đúng:** tránh khóa rộng hơn mức cần thiết.
5. **Xác định thời gian giữ khóa:** chỉ giữ trong giao dịch ngắn cần thiết.
6. **Quy định thứ tự lấy khóa:** nhất quán khi thao tác nhiều hàng/tài nguyên.
7. **Xử lý chờ, timeout và deadlock:** retry có giới hạn, ghi log và phản hồi rõ.
8. **Kiểm thử nhiều phiên:** mô phỏng hai hoặc nhiều giao dịch chạy đồng thời, không chỉ kiểm thử tuần tự.
9. **Kiểm tra DBMS mục tiêu:** cú pháp, lock mode, MVCC, isolation và escalation.
10. **Theo dõi production:** lock waits, transaction lâu, deadlock, truy vấn chậm và chỉ mục.

### Checklist trước khi triển khai

- [ ] Đã viết rõ bất biến nghiệp vụ cần bảo vệ.
- [ ] Đã xác định đúng hàng/tài nguyên phải khóa.
- [ ] Đã phân biệt shared lock và exclusive lock.
- [ ] Đã chọn row/table/range/advisory scope phù hợp.
- [ ] Đã xác định khóa được giữ đến cuối câu lệnh hay giao dịch.
- [ ] Đã đặt ranh giới `BEGIN`/`COMMIT`/`ROLLBACK` đúng.
- [ ] Đã kiểm tra MVCC và isolation level của DBMS.
- [ ] Đã có xử lý lock timeout, deadlock và retry.
- [ ] Đã kiểm thử nhiều phiên kết nối đồng thời.
- [ ] Đã tránh gọi mạng/chờ người dùng khi giữ khóa.
- [ ] Đã kiểm tra chỉ mục và kế hoạch truy vấn.
- [ ] Đã xác nhận mọi đường ghi tuân thủ cùng quy tắc.

## 23. Khác biệt giữa các hệ quản trị cơ sở dữ liệu

Tên gọi và phạm vi khóa không hoàn toàn giống nhau giữa các DBMS.

| Hệ quản trị | Điểm cần lưu ý |
| --- | --- |
| **PostgreSQL** | MVCC; khóa hàng qua `FOR UPDATE`, `FOR SHARE`, `FOR NO KEY UPDATE`, `FOR KEY SHARE`; nhiều chế độ khóa bảng; không tự động escalation khóa hàng lên bảng như một số DBMS khác. |
| **MySQL InnoDB** | Khóa bản ghi chỉ mục, gap lock và next-key lock tùy isolation level/truy vấn; cú pháp `FOR SHARE` và `FOR UPDATE` được hỗ trợ ở các phiên bản hiện đại. |
| **SQL Server** | Có lock mode S/X, intent locks, key/page/table locks và cơ chế lock escalation; có thể dùng hints nhưng phải thận trọng. |
| **Oracle Database** | Có khóa hàng và khóa bảng; `SELECT ... FOR UPDATE` thường dùng để khóa hàng cần cập nhật; nhiều chi tiết phụ thuộc isolation và cơ chế Oracle. |
| **SQLite** | Mô hình ghi đồng thời khác các DBMS client-server; có cơ chế khóa file/database và chỉ một writer tại một thời điểm theo cách vận hành thông thường. |

Không nên sao chép nguyên câu lệnh khóa giữa các DBMS. Hãy đọc tài liệu chính thức của đúng phiên bản, kiểm thử với storage engine và isolation level đang dùng, đặc biệt nếu ứng dụng phụ thuộc vào khóa phạm vi hoặc khóa hàng.

## 24. Bài tập tự kiểm tra

### Bài 1 — Tương thích S/X

Hai giao dịch cùng giữ khóa chia sẻ S trên một hàng. Giao dịch thứ ba muốn lấy khóa độc quyền X trên cùng hàng. Điều gì thường xảy ra trong mô hình S/X cơ bản?

**Gợi ý:** X xung đột với S, nên giao dịch thứ ba phải chờ cho đến khi các khóa chia sẻ xung đột được giải phóng hoặc nhận lỗi theo cơ chế timeout/deadlock.

### Bài 2 — Nhiều người đọc

Hai giao dịch chỉ cần đọc cùng một hàng và dùng khóa chia sẻ. Có nhất thiết phải chặn nhau không?

**Gợi ý:** Không. Khóa chia sẻ thường tương thích với khóa chia sẻ, cho phép nhiều giao dịch cùng giữ khóa.

### Bài 3 — Khóa độc quyền

Giao dịch A đang giữ `FOR UPDATE` trên một hàng trong PostgreSQL. Giao dịch B cũng chạy `SELECT ... FOR UPDATE` trên đúng hàng đó. B có thể tiếp tục ngay không?

**Gợi ý:** Thông thường B phải chờ A kết thúc giao dịch vì hai yêu cầu khóa hàng xung đột.

### Bài 4 — Đọc thường và MVCC

Trong PostgreSQL, A giữ `FOR UPDATE` trên một hàng. B chạy `SELECT` thông thường trên hàng đó. B có nhất thiết phải chờ không?

**Gợi ý:** Không nhất thiết. Đọc thường dùng MVCC và thường có thể đọc phiên bản phù hợp với snapshot; B yêu cầu khóa hàng xung đột mới phải chờ.

### Bài 5 — Phạm vi khóa

Một giao dịch chỉ cập nhật sản phẩm ID 1001. Một giao dịch khác cập nhật sản phẩm ID 1002. Với khóa hàng và không có ràng buộc rộng hơn gây xung đột, hai giao dịch có thể chạy đồng thời không?

**Gợi ý:** Có thể. Hai hàng khác nhau thường không xung đột ở phạm vi khóa hàng.

### Bài 6 — Khóa hàng không tồn tại

`SELECT * FROM courses WHERE course_id = 'NEW' FOR UPDATE` không trả hàng. Câu lệnh có khóa một hàng “NEW” chưa tồn tại không?

**Gợi ý:** Không có hàng kết quả để lấy khóa hàng. Dùng unique constraint, range/predicate lock hoặc advisory lock phù hợp nếu cần bảo vệ trường hợp chưa tồn tại.

### Bài 7 — Thời hạn khóa

Trong PostgreSQL, giao dịch đã chạy `SELECT ... FOR SHARE` rồi chưa commit. Khóa hàng được giữ đến khi nào?

**Gợi ý:** Đến khi giao dịch kết thúc bằng `COMMIT` hoặc `ROLLBACK` (hoặc bị hủy theo quy tắc DBMS).

### Bài 8 — Deadlock

T1 khóa A rồi chờ B; T2 khóa B rồi chờ A. Đây là tình huống gì? Nêu một cách giảm nguy cơ.

**Gợi ý:** Deadlock. Có thể yêu cầu mọi giao dịch khóa hàng theo cùng thứ tự, chẳng hạn ID tăng dần.

### Bài 9 — Khóa bảng

Trong PostgreSQL, `LOCK TABLE courses IN SHARE MODE` có phạm vi rộng hơn `SELECT ... FOR SHARE` trên một hàng không?

**Gợi ý:** Có. Một khóa bảng áp dụng lên toàn bảng ở chế độ SHARE, còn `FOR SHARE` khóa các hàng được truy vấn trả về cùng các khóa bảng cần thiết.

### Bài 10 — Cập nhật nguyên tử

Với bộ đếm `remaining_seats`, vì sao câu `UPDATE ... WHERE remaining_seats > 0 RETURNING ...` có thể an toàn hơn việc đọc số chỗ ở ứng dụng rồi cập nhật sau?

**Gợi ý:** Điều kiện kiểm tra và thay đổi được thực hiện trong cùng một câu lệnh ghi; DBMS điều phối cập nhật đồng thời trên hàng. Ứng dụng kiểm tra có hàng trả về hay không.

### Bài 11 — Advisory lock

Một worker lấy `pg_advisory_xact_lock(202612, 1)`. Khóa này tự động ngăn mọi câu `UPDATE` vào bảng `courses` không?

**Gợi ý:** Không. Advisory lock là khóa tài nguyên logic theo quy ước; chỉ các luồng hợp tác dùng cùng quy ước mới bị điều phối.

### Bài 12 — Khác biệt DBMS

Vì sao không nên giả định `SELECT ... FOR UPDATE` khóa đúng cùng phạm vi trên PostgreSQL và MySQL InnoDB?

**Gợi ý:** Cơ chế lưu trữ, chỉ mục, gap/next-key lock, isolation level và triển khai lock khác nhau. Phải kiểm tra tài liệu và kiểm thử trên DBMS đích.

---

**Ghi nhớ:** **Khóa chia sẻ (S)** cho phép nhiều giao dịch giữ khóa tương thích để đọc/kiểm tra; **khóa độc quyền (X)** ngăn các khóa xung đột trên cùng phạm vi. Phạm vi khóa có thể là hàng, trang, bảng, khoảng chỉ mục hoặc tài nguyên logic; phạm vi rộng thường giảm khả năng chạy song song, còn phạm vi hẹp cần quản lý chi tiết hơn. Trong PostgreSQL, `FOR SHARE` và `FOR UPDATE` khóa các hàng được chọn đến cuối giao dịch, trong khi `SELECT` thông thường vẫn có thể đọc phiên bản theo MVCC. Muốn truy cập đồng thời an toàn, hãy xác định đúng bất biến, khóa đúng phạm vi, giữ giao dịch ngắn, lấy khóa theo thứ tự nhất quán và xử lý timeout/deadlock; đồng thời kiểm tra khác biệt của DBMS triển khai.
