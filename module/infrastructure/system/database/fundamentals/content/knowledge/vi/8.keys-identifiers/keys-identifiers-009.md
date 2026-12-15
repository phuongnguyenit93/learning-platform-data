# Vì sao số thứ tự hiển thị không đồng nghĩa với định danh

Trên màn hình quản lý phiếu hỗ trợ, người dùng nhìn thấy cột **STT** với các giá trị 1, 2, 3, 4. Khi lọc để chỉ xem phiếu đang mở, một phiếu trước đó ở dòng 3 bỗng trở thành dòng 2. Khi sắp xếp từ cũ đến mới, nó có thể trở thành dòng 4. **Phiếu đó không hề đổi danh tính**: chỉ có **vị trí của nó trong một kết quả hiển thị** thay đổi.

Bài học thuộc chương **Khóa và định danh** của mô-đun **DATABASE_FUNDAMENTALS**. Ta sẽ phân biệt số thứ tự hiển thị với khóa chính, mã nghiệp vụ và thuộc tính thứ tự được lưu thực sự; sử dụng `ORDER BY`, `ROW_NUMBER()`, truy vấn SQL, ràng buộc `PRIMARY KEY`/`UNIQUE`, phân trang và ví dụ cập nhật/xóa để thiết kế hệ thống truy cập đúng bản ghi. Nguyên tắc này kết nối trực tiếp với mô hình quan hệ, cấu trúc bảng, khóa, tính toàn vẹn, truy cập đồng thời, chỉ mục và tích hợp dữ liệu.

## 1. Bốn khái niệm rất dễ bị nhầm lẫn

| Khái niệm | Trả lời câu hỏi | Ví dụ | Tính chất quan trọng |
| --- | --- | --- | --- |
| **Số thứ tự hiển thị (STT)** | “Hàng này đang đứng thứ mấy trong danh sách đang xem?” | 1, 2, 3 trên giao diện | Phụ thuộc bộ lọc, cách sắp, trang hiện tại và thời điểm xem. |
| **Định danh bản ghi (identifier)** | “Đây chính xác là bản ghi nào?” | `ticket_id = 7420` | Phải đủ ổn định và duy nhất trong phạm vi thiết kế để truy cập đúng thực thể. |
| **Khóa chính (primary key)** | “Cột hoặc bộ cột nào được DBMS dùng để định danh duy nhất hàng của bảng?” | `PRIMARY KEY (ticket_id)` | Được ràng buộc duy nhất và không `NULL` ở cấp CSDL. |
| **Thuộc tính thứ tự nghiệp vụ** | “Đối tượng phải đứng ở vị trí nào theo quy tắc kinh doanh?” | `sort_position = 20` trong danh sách phát | Là dữ liệu được lưu; có thể thay đổi khi sắp xếp lại, không tự động là định danh. |

**Quy tắc thực hành:** STT để **đọc và định vị bằng mắt trong một danh sách**; khóa chính hoặc định danh thích hợp để **xem chi tiết, sửa, xóa, liên kết hay ghi nhận lịch sử của một thực thể**.

Một số giao diện có cột “Mã” là mã nghiệp vụ được lưu bền vững, chẳng hạn `ORD-2026-0042`, đồng thời có cột “STT” do giao diện tạo ra. Hai cột này có thể đều hiển thị số, nhưng vai trò rất khác.

## 2. Vì sao hàng trong mô hình quan hệ không có vị trí cố định?

Trong mô hình quan hệ, bảng biểu diễn một quan hệ gồm các bộ giá trị (tuples); **vị trí trước/sau của các hàng không phải thuộc tính logic của quan hệ**. SQL cho phép trả về các hàng đáp ứng điều kiện nhưng không bảo đảm thứ tự nếu truy vấn ngoài cùng không yêu cầu `ORDER BY`.

Hai cách trình bày sau có cùng thông tin về hai phiếu:

| ticket_id | status |
| ---: | --- |
| 7420 | open |
| 7433 | open |

| ticket_id | status |
| ---: | --- |
| 7433 | open |
| 7420 | open |

Sự thay đổi vị trí **không làm biến phiếu 7420 thành phiếu 7433**. Các giá trị định danh vẫn gắn với đúng hàng dữ liệu.

### 2.1. Thứ tự vật lý không phải thứ tự trình bày

DBMS có thể lưu hàng trên các trang dữ liệu, trong cấu trúc chỉ mục, theo các phân vùng hoặc dạng lưu trữ khác. Bộ tối ưu có thể chọn quét bảng, quét chỉ mục, nối dữ liệu, chạy song song hoặc kế hoạch khác tùy tải và thống kê.

Ngay cả khi một bảng có chỉ mục trên khóa chính hoặc một lệnh `INSERT` viết các hàng theo thứ tự tăng dần, câu:

```sql
SELECT ticket_id
FROM support_tickets;
```

**không cam kết** thứ tự tăng dần theo `ticket_id`. Muốn thứ tự đó, viết:

```sql
SELECT ticket_id
FROM support_tickets
ORDER BY ticket_id ASC;
```

Trong truy vấn không sắp xếp, kết quả có thể **trông ổn định qua nhiều lần chạy**, nhưng quan sát ấy không biến thành hợp đồng bảo đảm từ SQL.

## 3. Bộ dữ liệu mẫu: một phiếu, nhiều STT

Giả sử ứng dụng quản lý phiếu hỗ trợ có bảng sau. Các ví dụ dùng SQL phổ biến trên hệ quản trị quan hệ có hỗ trợ hàm cửa sổ, như PostgreSQL; một số cú pháp giới hạn kết quả, kiểu dữ liệu hay xử lý ngày giờ có thể khác giữa DBMS.

```sql
CREATE TABLE support_tickets (
    ticket_id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    created_at TIMESTAMP NOT NULL,
    title VARCHAR(100) NOT NULL,
    status VARCHAR(20) NOT NULL
        CHECK (status IN ('open', 'closed'))
);

INSERT INTO support_tickets
    (ticket_id, customer_id, created_at, title, status)
VALUES
    (7405, 42, '2026-12-08 08:15:00', 'Cần hỗ trợ thanh toán', 'open'),
    (7412, 77, '2026-12-09 14:10:00', 'Đổi địa chỉ nhận hàng', 'open'),
    (7420, 42, '2026-12-09 14:10:00', 'Không thể đăng nhập', 'open'),
    (7429, 91, '2026-12-10 11:30:00', 'Yêu cầu hóa đơn', 'closed'),
    (7433, 77, '2026-12-10 11:30:00', 'Thay đổi lịch giao', 'open');
```

Nếu màn hình yêu cầu “phiếu **mới nhất** trước; cùng thời điểm thì mã lớn hơn trước”, ứng dụng sắp bằng `created_at DESC, ticket_id DESC`:

| STT của danh sách | ticket_id | created_at | status |
| ---: | ---: | --- | --- |
| 1 | **7433** | 2026-12-10 11:30:00 | open |
| 2 | **7429** | 2026-12-10 11:30:00 | closed |
| 3 | **7420** | 2026-12-09 14:10:00 | open |
| 4 | **7412** | 2026-12-09 14:10:00 | open |
| 5 | **7405** | 2026-12-08 08:15:00 | open |

Khi người dùng chỉ xem những phiếu có `status = 'open'`, danh sách trở thành:

| STT trong danh sách đã lọc | ticket_id | status |
| ---: | ---: | --- |
| 1 | 7433 | open |
| 2 | **7420** | open |
| 3 | 7412 | open |
| 4 | 7405 | open |

**Phiếu 7420 đổi từ STT 3 thành STT 2**, nhưng `ticket_id` vẫn là `7420`. Nếu người dùng đổi thứ tự sắp sang cũ nhất trước, STT của phiếu 7420 lại thay đổi mà vẫn không phát sinh bản ghi mới.

### 3.1. STT là một phép ánh xạ phụ thuộc ngữ cảnh

Có thể hình dung:

```text
STT = f(tập kết quả sau lọc, quy tắc sắp xếp, trang đang xem, thời điểm đọc)

ticket_id = định danh của phiếu được lưu trong dữ liệu
```

STT không có ý nghĩa duy nhất nếu không nói rõ **danh sách nào, cách sắp nào, trang nào và thời điểm nào**. Trong khi đó, một định danh được thiết kế đúng cho phép ứng dụng chỉ ra cùng một thực thể qua những cách xem khác nhau.

```mermaid
flowchart LR
    A["Phiếu có ticket_id = 7420"] --> B["Danh sách tất cả phiếu"]
    A --> C["Danh sách status = open"]
    A --> D["Danh sách sắp cũ đến mới"]
    B --> E["STT 3"]
    C --> F["STT 2"]
    D --> G["STT 3 trong bộ dữ liệu mẫu"]
    E --> H["Cùng một ticket_id = 7420"]
    F --> H
    G --> H
```

Lưu ý: trong dữ liệu mẫu, sắp **toàn bộ** phiếu theo `created_at ASC, ticket_id ASC` cho thứ tự 7405, 7412, 7420, 7429, 7433; vì vậy phiếu 7420 cũng có STT 3 ở cách nhìn này. Điều này **không chứng minh STT ổn định**: nếu đổi bộ lọc, thêm dữ liệu hoặc sắp theo tiêu chí khác, vị trí vẫn có thể đổi.

## 4. SQL tạo STT hiển thị đúng cách

Nếu chỉ cần STT trong giao diện, ứng dụng có thể đánh số trên tập kết quả **đã sắp xếp**. Khi muốn DBMS tính STT, SQL cung cấp hàm cửa sổ `ROW_NUMBER()`.

```sql
SELECT
    ROW_NUMBER() OVER (
        ORDER BY created_at DESC, ticket_id DESC
    ) AS display_no,
    ticket_id,
    title,
    status,
    created_at
FROM support_tickets
ORDER BY created_at DESC, ticket_id DESC;
```

Trong truy vấn này:

1. `ROW_NUMBER() OVER (...)` gán các số **1, 2, 3, ...** cho hàng trong tập kết quả theo thứ tự chỉ định trong cửa sổ.
2. `ORDER BY` ở **cuối truy vấn** quy định thứ tự hiển thị của kết quả trả về.
3. `ticket_id` là tiêu chí phân xử khi hai phiếu có cùng `created_at`. Vì nó duy nhất nên thứ tự được xác định rõ cho **cùng một ảnh chụp dữ liệu**.
4. `display_no` chỉ là **cột dẫn xuất của truy vấn**, không được lưu trong bảng và không trở thành khóa chính.

### 4.1. Khi có bộ lọc, ROW_NUMBER đánh số tập đã lọc

```sql
SELECT
    ROW_NUMBER() OVER (
        ORDER BY created_at DESC, ticket_id DESC
    ) AS display_no,
    ticket_id,
    status
FROM support_tickets
WHERE status = 'open'
ORDER BY created_at DESC, ticket_id DESC;
```

Kết quả hiển thị:

| display_no | ticket_id |
| ---: | ---: |
| 1 | 7433 |
| 2 | 7420 |
| 3 | 7412 |
| 4 | 7405 |

Vị trí `7420` ở đây là 2 thay vì 3 vì tập đầu vào của phép đánh số đã được lọc còn bốn hàng.

### 4.2. Nếu bỏ khóa phân xử thì sao?

Viết:

```sql
ROW_NUMBER() OVER (ORDER BY created_at DESC)
```

thì các phiếu có cùng `created_at` không có thứ tự tương đối được xác định. Số `ROW_NUMBER` gán cho từng phiếu đồng thời điểm **có thể thay đổi** khi DBMS chọn cách thực thi khác.

Nếu cần STT ổn định trong cùng một tập dữ liệu, hãy đưa **khóa duy nhất** vào cuối danh sách cột sắp, ví dụ `ORDER BY created_at DESC, ticket_id DESC`.

### 4.3. ROW_NUMBER và RANK/DENSE_RANK không giống nhau

Với ba phiếu có cùng ngày, một kết quả sắp xếp theo ngày có thể dùng:

- `ROW_NUMBER()`: gán số khác nhau cho từng hàng, chẳng hạn 1, 2, 3; cần khóa phân xử để xác định hàng nào mang số nào.
- `RANK()`: các hàng đồng hạng có cùng thứ hạng và có thể để lại khoảng trống sau nhóm đồng hạng, ví dụ 1, 1, 3.
- `DENSE_RANK()`: các hàng đồng hạng có cùng thứ hạng nhưng không để trống số thứ hạng, ví dụ 1, 1, 2.

Đây là **các kết quả tính toán theo dữ liệu và truy vấn**, không tự động là định danh bền vững của hàng. Cũng cần chú ý: `ROW_NUMBER() OVER (PARTITION BY status ORDER BY ...)` **đánh số lại từ 1 cho từng nhóm trạng thái**, nên nhiều hàng trong toàn bộ kết quả có thể cùng STT 1 nếu thuộc các nhóm khác nhau.

## 5. Vì sao không dùng STT để xem, sửa hoặc xóa bản ghi?

Giả sử trên danh sách hiện tại, người dùng nhấn nút **“Xóa”** ở dòng số 2. Họ đang muốn xóa **phiếu 7429**, không phải bản ghi có `ticket_id = 2`, cũng không phải “phiếu nằm ở vị trí thứ hai” trong một lần truy vấn mới.

**Cách truyền thông tin sai:**

```text
Người dùng nhấn "Xóa dòng 2"
Ứng dụng gửi: DELETE /tickets/2
Hoặc ứng dụng truy vấn lại danh sách rồi lấy phần tử ở vị trí 2
```

Cách đầu có nguy cơ nhầm **STT = 2** thành **`ticket_id = 2`**. Cách sau có nguy cơ chọn sai phiếu khi danh sách đã đổi vì dữ liệu mới, bộ lọc hay thứ tự.

**Cách đúng:** thành phần giao diện hiển thị cả `display_no` và `ticket_id` trong dữ liệu nội bộ của từng hàng. Khi người dùng thao tác, ứng dụng **lấy `ticket_id` gắn với hàng đã chọn**.

```text
Hàng đang hiển thị:
{
  display_no: 2,
  ticket_id: 7429,
  title: "Yêu cầu hóa đơn"
}

Người dùng nhấn "Xem chi tiết" của hàng đó:
GET /tickets/7429

Người dùng nhấn "Xóa" sau bước xác nhận:
DELETE /tickets/7429
```

Các lời gọi trên là **ví dụ tuyến API**, không phải thao tác đã thực thi. Backend cần xác minh danh tính và quyền thao tác trước khi thực hiện.

### 5.1. Cập nhật SQL theo khóa thật

Không nên viết một lệnh cập nhật sử dụng vị trí giao diện:

```sql
-- SAI VỀ NGỮ NGHĨA: display_no không phải khóa của bảng!
UPDATE support_tickets
SET status = 'closed'
WHERE ticket_id = :display_no;
```

Phải truyền **ID thật**:

```sql
UPDATE support_tickets
SET status = 'closed'
WHERE ticket_id = :ticket_id;
```

`:ticket_id` là **tham số do ứng dụng bind**, không phải câu SQL đầy đủ có thể sao chép chạy trên mọi DBMS; ký hiệu tham số thay đổi theo thư viện/kết nối.

**Không tin tưởng ID chỉ vì nó đến từ giao diện.** Backend phải kiểm tra quyền truy cập, sự tồn tại của phiếu và điều kiện nghiệp vụ. Khóa chính giúp **tìm đúng hàng**, không chứng minh người gọi **được quyền sửa hàng ấy**.

### 5.2. Khóa không giải quyết hết xung đột đồng thời

Nếu hai người cùng sửa phiếu 7429, cả hai đều có thể dùng đúng `ticket_id` nhưng lần ghi sau đè lên thay đổi của người trước. Cần cân nhắc giao dịch, chính sách cập nhật hoặc **optimistic concurrency control** bằng cột phiên bản.

Ví dụ, nếu bảng có thêm cột `version BIGINT NOT NULL`, một bản cập nhật có điều kiện có thể là:

```sql
UPDATE support_tickets
SET status = 'closed',
    version = version + 1
WHERE ticket_id = :ticket_id
  AND version = :expected_version;
```

Nếu số hàng được cập nhật là **0**, ứng dụng cần phân biệt giữa không còn bản ghi, không đủ quyền (tùy mô hình bảo mật) và xung đột phiên bản; không nên báo “lưu thành công” vô điều kiện. Đoạn SQL là ví dụ khi **đã bổ sung cột `version`**; bảng mẫu ban đầu chưa có cột này.

## 6. Sắp xếp, lọc, phân trang và dữ liệu mới đều làm STT dịch chuyển

### 6.1. Đổi bộ lọc hoặc cách sắp

Khi chuyển từ “tất cả phiếu” sang “chỉ phiếu mở”, hoặc đổi từ “mới nhất trước” sang “cũ nhất trước”, tập và thứ tự hàng thay đổi. Gán lại STT là hành vi **đúng** cho danh sách mới, không phải đổi mã phiếu.

### 6.2. Chuyển trang: STT trang khác STT toàn danh sách

Giả sử mỗi trang có hai phiếu, có hai quy ước hiển thị:

- **STT theo trang:** trang nào cũng bắt đầu từ 1.
- **STT toàn bộ kết quả:** trang hai bắt đầu từ 3, trang ba bắt đầu từ 5, với giả định dữ liệu và thứ tự không đổi.

Nếu dùng `LIMIT` và `OFFSET`, một ví dụ SQL là:

```sql
SELECT ticket_id, created_at, status
FROM support_tickets
ORDER BY created_at DESC, ticket_id DESC
LIMIT 2 OFFSET 2;
```

Ở bộ dữ liệu đầu bài, truy vấn này lấy **7420** và **7412** (trang hai). Giao diện có thể hiển thị STT toàn kết quả là **3** và **4** theo công thức `offset + index_trong_trang + 1`, trong đó `index_trong_trang` bắt đầu từ 0.

Số 3 và 4 đó **không phải ID** của 7420 và 7412.

### 6.3. Thêm hoặc xóa bản ghi làm dịch STT

Nếu có phiếu mới `ticket_id = 7440` với `created_at = '2026-12-11 08:00:00'`, nó sẽ lên đầu danh sách sắp mới nhất trước. STT cũ của mỗi phiếu có thể tăng thêm 1; **không phiếu nào đổi ID**.

Tương tự, nếu một phiếu bị xóa hoặc chuyển trạng thái khiến nó không còn thỏa bộ lọc, các vị trí phía sau dịch chuyển.

### 6.4. Có ORDER BY vẫn chưa cố định danh sách qua thời gian

`ORDER BY created_at DESC, ticket_id DESC` với khóa phân xử duy nhất cho **thứ tự xác định trong một tập hàng được nhìn thấy tại thời điểm truy vấn**. Nó không “đóng băng” dữ liệu giữa hai yêu cầu HTTP.

Ví dụ trang một tải lúc 10:00, trang hai tải lúc 10:01. Một phiếu mới được chèn lúc 10:00:30 có thể khiến `OFFSET` trên trang hai dịch chuyển, gây lặp hoặc bỏ sót hàng giữa các trang. Nếu cần lịch sử duyệt nhất quán:

- Có thể dùng **keyset pagination** với bộ khóa sắp xếp và con trỏ phù hợp.
- Có thể cần snapshot hoặc cơ chế cố định tập dữ liệu theo hợp đồng nghiệp vụ.
- Dù dùng phương pháp nào, thao tác lên phiếu vẫn phải dựa vào **`ticket_id`**, không dựa vào STT.

Một ví dụ keyset cho thứ tự giảm dần sau phiếu cuối trang có thời điểm `:last_created_at` và ID `:last_ticket_id`:

```sql
SELECT ticket_id, created_at, status
FROM support_tickets
WHERE created_at < :last_created_at
   OR (
       created_at = :last_created_at
       AND ticket_id < :last_ticket_id
   )
ORDER BY created_at DESC, ticket_id DESC
LIMIT 2;
```

Khi sắp giảm dần, các hàng **đứng sau** con trỏ có bộ khóa nhỏ hơn theo thứ tự từ điển. Ký hiệu `:last_*` đại diện cho các tham số được bind an toàn. Với cột cho phép `NULL`, khóa sắp khác hoặc bộ lọc, điều kiện phải được thiết kế lại.

Keyset hạn chế hiện tượng dịch vị trí do chèn/xóa **trước con trỏ**, nhưng **không tự cung cấp snapshot** khi dữ liệu có thể thay đổi giữa các lần đọc.

## 7. Khóa chính định danh hàng như thế nào?

Trong bảng quan hệ, **khóa chính (PRIMARY KEY)** là một cột hoặc bộ cột được DBMS ràng buộc **duy nhất và không `NULL`**. Ví dụ:

```sql
CREATE TABLE tickets_pk_demo (
    ticket_id BIGINT PRIMARY KEY,
    title VARCHAR(100) NOT NULL
);
```

Hai dòng khác nhau không được dùng cùng `ticket_id` trong bảng. Bởi vậy:

```sql
SELECT ticket_id, title
FROM tickets_pk_demo
WHERE ticket_id = 7420;
```

có thể tìm **tối đa một hàng** trong bảng đó, bất kể nó đang xuất hiện ở STT nào trên giao diện. Nếu không có hàng nào, kết quả rỗng; khóa chính **không bảo đảm** ID được truyền luôn tồn tại.

### 7.1. Khóa ứng viên, khóa chính và khóa thay thế

Phân biệt thêm các khái niệm:

- **Khóa ứng viên (candidate key):** một tập thuộc tính tối thiểu đủ để định danh duy nhất một hàng theo các quy tắc của dữ liệu/quan hệ.
- **Khóa chính (primary key):** một khóa được chọn để làm định danh chính thức của bảng và được khai báo bằng ràng buộc DBMS.
- **Khóa thay thế (surrogate key):** giá trị định danh được tạo riêng cho mục đích nhận diện, ví dụ `ticket_id` dạng số hoặc UUID; không phải đặc tính nội tại của nghiệp vụ.
- **Khóa tự nhiên (natural key):** thuộc tính hoặc tập thuộc tính có sẵn ý nghĩa nghiệp vụ và có thể đủ điều kiện định danh, ví dụ mã quốc gia theo một bộ chuẩn đã chốt.
- **Khóa thay thế khác/khóa duy nhất bổ sung (alternate key):** một định danh khác ngoài khóa chính mà ứng dụng cũng cần duy trì tính duy nhất, thường thực thi bằng `UNIQUE` kèm xử lý `NULL` phù hợp DBMS.

Ví dụ, ứng dụng có thể dùng `ticket_id` làm khóa chính, đồng thời có `public_ticket_code` như `SUP-2026-0042` được ràng buộc duy nhất cho người dùng tra cứu. **Mã hiển thị được lưu và duy nhất** có thể là một định danh nghiệp vụ; nó không phải STT chỉ tính bằng vị trí kết quả.

### 7.2. Khóa ghép và phạm vi duy nhất

Một số thực thể có định danh chỉ duy nhất **trong một phạm vi**. Ví dụ, số dòng của hóa đơn có thể duy nhất trong cùng hóa đơn:

```sql
CREATE TABLE invoice_lines (
    invoice_id BIGINT NOT NULL,
    line_no INT NOT NULL,
    product_code VARCHAR(30) NOT NULL,
    quantity INT NOT NULL CHECK (quantity > 0),
    PRIMARY KEY (invoice_id, line_no)
);
```

`line_no = 1` có thể xuất hiện ở nhiều hóa đơn khác nhau. Chỉ **cặp `(invoice_id, line_no)`** mới định danh một dòng trong lược đồ này.

Hơn nữa, `line_no` ở đây là **giá trị được lưu** và tham gia khóa chính, không phải STT tạo tạm bằng `ROW_NUMBER()`. Nếu ứng dụng cho phép kéo-thả sắp lại dòng, việc dùng `line_no` vừa làm khóa chính vừa làm vị trí có thể dẫn đến phải đổi khóa và cập nhật quan hệ tham chiếu. Khi đó có thể cân nhắc tách `line_id` ổn định khỏi `sort_position` có thể thay đổi.

### 7.3. PRIMARY KEY không đồng nghĩa với thứ tự tự nhiên

`ticket_id` có thể nhận các giá trị 7405, 7412, 7420 nhưng điều đó **không bảo đảm** những bản ghi này được tạo theo thứ tự đó hoặc `SELECT` sẽ trả chúng theo thứ tự ấy. Khóa chính bảo vệ **định danh**, còn `ORDER BY` quy định **thứ tự kết quả**.

## 8. Vì sao ID tự tăng cũng không phải STT?

Nhiều ứng dụng dùng ID số được sinh tự động bởi `IDENTITY`, `AUTO_INCREMENT`, `SEQUENCE` hoặc cơ chế tương đương. Loại ID này có thể trông giống STT vì nhiều giá trị tăng theo thời gian. Nhưng mục đích của nó là **cấp định danh**, không phải tạo số thứ tự liên tục cho danh sách hiển thị.

Những tình huống phổ biến:

1. **Xóa hàng:** ID 102 bị xóa không buộc các ID 103, 104 giảm xuống thành 102, 103.
2. **Giao dịch bị hủy hoặc chèn lỗi:** một số cơ chế cấp số đã tiêu thụ giá trị trước khi giao dịch rollback hoặc câu lệnh thất bại; có thể xuất hiện khoảng trống.
3. **Đồng thời:** nhiều giao dịch nhận ID và hoàn tất ở thứ tự khác nhau; ID lớn hơn không đủ để khẳng định giao dịch **được commit** muộn hơn.
4. **Phân vùng hoặc nhiều nút:** cách cấp ID có thể dùng các dải khác nhau hoặc sinh ID không theo một bộ đếm chung.
5. **Nhập dữ liệu hoặc di trú:** ID có thể được giữ lại, thay đổi qua chuyển hệ thống, hoặc được gán từ nguồn cũ theo quy tắc riêng.

| Ngộ nhận | Thực tế |
| --- | --- |
| “ID 105 là hàng thứ 105.” | Có thể đã có hàng bị xóa, cấp số bị bỏ qua hoặc dữ liệu được nhập từ nguồn khác. |
| “Không có ID 104 tức dữ liệu bị mất.” | Khoảng trống có thể là hành vi bình thường của cơ chế cấp số. |
| “ID lớn hơn chắc chắn tạo sau hoặc commit sau.” | Không có bảo đảm chung, nhất là khi có đồng thời và nhiều bộ cấp số. |
| “Có ID tự tăng thì `SELECT` tự xếp tăng dần.” | Muốn xếp theo ID phải dùng `ORDER BY ticket_id`. |
| “Số ID là bí mật nên có thể dùng thay kiểm tra quyền.” | ID không phải bằng chứng người gọi có quyền truy cập. |

**Không được cố “nén” hoặc đánh số lại khóa chính để xóa khoảng trống**, vì làm vậy có thể phá khóa ngoại, URL đã lưu, nhật ký kiểm toán, bộ nhớ đệm và các tham chiếu từ hệ thống khác.

## 9. Nếu nghiệp vụ thực sự cần số thứ tự thì phải thiết kế nó như dữ liệu

Có những thứ tự **có ý nghĩa nghiệp vụ**: thứ tự bài học trong một khóa, các bước của quy trình, thứ tự bài hát trong một playlist, thứ tự ưu tiên do người dùng kéo-thả. Khi đó nên lưu một thuộc tính riêng, thay vì đồng nhất vị trí với ID.

Ví dụ:

```sql
CREATE TABLE playlist_items (
    item_id BIGINT PRIMARY KEY,
    playlist_id BIGINT NOT NULL,
    song_id BIGINT NOT NULL,
    sort_position INT NOT NULL CHECK (sort_position > 0),
    UNIQUE (playlist_id, sort_position)
);
```

Trong thiết kế này:

- `item_id` định danh mục trong playlist và nên ổn định qua thao tác đổi vị trí.
- `sort_position` là vị trí **được lưu** theo từng playlist, có thể thay đổi khi sắp xếp lại.
- `UNIQUE (playlist_id, sort_position)` giúp ngăn hai mục trong **cùng playlist** chiếm cùng một vị trí, khi DBMS áp dụng ràng buộc.
- Vẫn phải `ORDER BY sort_position, item_id` khi **hiển thị** để nêu rõ thứ tự đầu ra.

Lưu ý: **trao đổi vị trí hai hàng** khi đang có ràng buộc `UNIQUE` có thể gây xung đột tạm thời nếu cập nhật từng hàng. Ứng dụng cần chọn chiến lược đổi vị trí phù hợp, có thể sử dụng giao dịch, vị trí trung gian, khoảng cách giữa các giá trị hoặc khả năng trì hoãn kiểm tra ràng buộc nếu DBMS hỗ trợ.

### 9.1. STT được tính và vị trí được lưu khác nhau

| Trường | Sinh từ đâu? | Có tồn tại khi không chạy truy vấn? | Có nên dùng làm định danh? |
| --- | --- | --- | --- |
| `display_no = ROW_NUMBER() ...` | Từ kết quả truy vấn hiện tại. | Không. | **Không.** |
| `sort_position` | Do ứng dụng ghi, cập nhật trong bảng. | Có. | Thường **không**, vì vị trí có thể đổi. |
| `item_id` | Do hệ thống cấp và lưu. | Có. | **Có**, khi được ràng buộc duy nhất và dùng đúng phạm vi. |

Đừng dùng cùng một cột để vừa định danh đối tượng vừa biểu diễn vị trí thay đổi liên tục, trừ khi đã đánh giá kỹ các ràng buộc và tác động đến mọi tham chiếu.

## 10. Tính ổn định của ID không tự động bảo đảm tính đúng nghiệp vụ

Định danh là nền tảng cần thiết, nhưng không thay thế được các cơ chế khác:

### 10.1. Khóa chính so với khóa ngoại

Ví dụ:

```sql
CREATE TABLE ticket_comments (
    comment_id BIGINT PRIMARY KEY,
    ticket_id BIGINT NOT NULL REFERENCES support_tickets(ticket_id),
    body VARCHAR(500) NOT NULL
);
```

`comment_id` định danh mỗi bình luận, còn `ticket_id` là **khóa ngoại** liên kết bình luận với phiếu. Nếu phiếu 7420 từ STT 3 chuyển sang STT 2, các bình luận vẫn tham chiếu `ticket_id = 7420`, không cần sửa.

Nếu thay khóa ngoại bằng STT trong danh sách, chỉ một thao tác lọc/sắp xếp cũng có thể làm tham chiếu trỏ sai phiếu.

### 10.2. Dữ liệu khác nhau theo tenant hoặc hệ thống

Trong hệ thống nhiều khách thuê (*multi-tenant*), mã `ticket_id = 42` có thể duy nhất **toàn hệ thống** hoặc chỉ duy nhất **bên trong từng tenant**, tùy lược đồ.

Nếu chỉ duy nhất trong từng tenant, có thể cần định danh ghép như `(tenant_id, ticket_id)` và ràng buộc tương ứng. Đừng suy rằng mã 42 đủ để định danh toàn cục khi hệ thống đã có nhiều phạm vi dữ liệu khác nhau.

Khi tích hợp dữ liệu từ nhiều DBMS vào kho dữ liệu, việc hai nguồn cùng có mã 42 không có nghĩa hai bản ghi thuộc cùng một thực thể. Có thể phải lưu thêm `source_system` hoặc khóa ánh xạ định danh; **STT xuất từ báo cáo lại càng không thể dùng để hợp nhất thực thể**.

### 10.3. ID có thể công khai nhưng vẫn phải kiểm soát truy cập

Một mã ID tuần tự dễ đoán không nên được xem như mật khẩu hoặc mã truy cập bí mật. Ngược lại, sử dụng UUID khó đoán cũng không thay thế cơ chế xác thực và phân quyền. Với bất kỳ yêu cầu nào như `GET /tickets/7420`, backend phải kiểm tra người gọi **được phép xem phiếu 7420 hay không**.

Định danh chỉ nói **“phiếu nào?”**, trong khi xác thực và phân quyền trả lời **“ai được làm gì với phiếu này?”**.

## 11. Cách thiết kế luồng giao diện và API tránh nhầm STT với ID

Một kiến trúc triển khai đơn giản:

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant UI as Giao diện
    participant API as API nghiệp vụ
    participant DB as CSDL
    UI->>API: GET /tickets?status=open&sort=latest
    API->>DB: SELECT ticket_id, ... ORDER BY ...
    DB-->>API: Các hàng cùng ticket_id
    API-->>UI: Danh sách có ID thật
    UI->>UI: Tính STT từ vị trí hiển thị
    U->>UI: Chọn hàng STT 2
    UI->>API: GET /tickets/7420
    API->>API: Kiểm tra quyền truy cập
    API->>DB: SELECT ... WHERE ticket_id = 7420
    DB-->>API: Phiếu 7420
    API-->>UI: Chi tiết phiếu
```

Luồng này minh họa rằng **STT được tính để hiển thị**, còn mọi hành động dùng `ticket_id` thật. Khi người dùng chuyển sang bộ lọc khác, giao diện chỉ cần tính lại STT; nó không phải cập nhật mã phiếu.

Ví dụ mã giả của giao diện:

```javascript
const rows = [
  { ticket_id: 7433, title: "Thay đổi lịch giao" },
  { ticket_id: 7420, title: "Không thể đăng nhập" }
];

const displayed = rows.map((row, index) => ({
  ...row,
  displayNo: index + 1
}));

function onOpenTicket(row) {
  // Truyền ID thực của phiếu, KHÔNG truyền displayNo.
  return openTicketDetails(row.ticket_id);
}
```

Đây là mã minh họa phía giao diện; `openTicketDetails` được giả định là hàm đã định nghĩa. Trong ứng dụng thực tế, cần xử lý lỗi tải dữ liệu, cập nhật lại danh sách và quyền truy cập, cùng với cơ chế dùng khóa ổn định khi render danh sách.

**Điểm kiểm tra:** khi sắp xếp lại hoặc lọc, mỗi phần tử giao diện phải tiếp tục mang **đúng ID** của bản ghi, dù `displayNo` đã đổi.

## 12. Các ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu đúng |
| --- | --- |
| “Hàng số 3 luôn là cùng một thực thể.” | STT phụ thuộc thứ tự, bộ lọc, phân trang và thời điểm. |
| “Nếu ID là 7420 thì phiếu phải ở dòng 7420.” | ID là định danh, không phải chỉ số dòng. |
| “Chèn trước thì `SELECT` sẽ luôn trả trước.” | SQL không bảo đảm thứ tự nếu thiếu `ORDER BY` ở truy vấn ngoài cùng. |
| “Chỉ cần `ROW_NUMBER()` là có khóa chính.” | `ROW_NUMBER()` cho số của kết quả hiện tại; không tạo ràng buộc định danh bảng. |
| “Mã tự tăng không bao giờ có khoảng trống.” | Xóa, rollback, cơ chế sequence và đồng thời có thể tạo khoảng trống. |
| “ID lớn hơn luôn đồng nghĩa với thời điểm tạo muộn hơn.” | Thứ tự cấp ID và thứ tự tạo/commit không có bảo đảm chung. |
| “`PRIMARY KEY` sẽ tự động sắp dữ liệu khi truy vấn.” | Khóa chính ràng buộc tính duy nhất, `ORDER BY` mới yêu cầu thứ tự kết quả. |
| “Có `ORDER BY created_at` thì vị trí của mọi phiếu được xác định.” | Khi trùng `created_at` cần khóa phân xử, ví dụ `ticket_id`. |
| “STT hiển thị và `sort_position` là một.” | STT có thể dẫn xuất tạm; `sort_position` là thuộc tính nghiệp vụ được lưu. |
| “Khóa chính đúng thì mọi cập nhật đều an toàn.” | Vẫn cần kiểm tra quyền, điều kiện nghiệp vụ, giao dịch hoặc cơ chế chống mất cập nhật. |
| “Biết ID của người khác là được xem dữ liệu của họ.” | ID không thay thế xác thực và phân quyền. |

## 13. Bài tập áp dụng có lời giải

### Bài 1 — Phân biệt STT và ID

Một danh sách đã sắp mới nhất trước cho kết quả:

| STT | ticket_id |
| ---: | ---: |
| 1 | 7433 |
| 2 | 7429 |
| 3 | 7420 |

Hỏi: người dùng chọn STT 3 để xem chi tiết; API phải nhận mã nào?

**Đáp án:** `ticket_id = 7420`. Số 3 chỉ là vị trí của hàng trong danh sách đang xem.

### Bài 2 — Thay đổi bộ lọc

Sau khi lọc `status = 'open'`, phiếu 7420 chuyển từ STT 3 sang STT 2. Có cần cập nhật khóa chính?

**Đáp án:** Không. Không có thay đổi đối tượng; chỉ có tập kết quả/hiển thị khác. `ticket_id` vẫn là 7420.

### Bài 3 — Tạo STT bằng SQL

Viết truy vấn hiển thị những phiếu `open`, mới nhất trước, và đánh STT 1, 2, 3, ...; cùng thời điểm phải phân xử theo mã phiếu lớn hơn trước.

**Đáp án:**

```sql
SELECT
    ROW_NUMBER() OVER (
        ORDER BY created_at DESC, ticket_id DESC
    ) AS display_no,
    ticket_id,
    title
FROM support_tickets
WHERE status = 'open'
ORDER BY created_at DESC, ticket_id DESC;
```

Kết quả ID theo thứ tự là 7433, 7420, 7412, 7405; STT tương ứng là 1, 2, 3, 4.

### Bài 4 — Nhận diện lỗi cập nhật

Giao diện gửi tham số `display_no = 2`, backend chạy:

```sql
UPDATE support_tickets
SET status = 'closed'
WHERE ticket_id = 2;
```

Lỗi thiết kế là gì?

**Đáp án:** Đã đồng nhất **số vị trí giao diện** với **định danh phiếu**. Phải gửi đúng `ticket_id` của hàng đã chọn và dùng tham số bind, đồng thời kiểm tra quyền/điều kiện cập nhật.

### Bài 5 — ID tự tăng có khoảng trống

Một bảng có ID 100, 102, 103; không tìm thấy 101. Có thể kết luận một hàng 101 đã bị xóa hay không?

**Đáp án:** Không đủ căn cứ. Giá trị 101 có thể đã bị cấp nhưng giao dịch không hoàn tất, hoặc không được dùng vì cơ chế cấp số hay lịch sử dữ liệu khác. Không nên tự điền lại ID 101 nếu việc đó phá quy tắc cấp số hoặc tham chiếu.

### Bài 6 — Thứ tự nghiệp vụ và khóa chính

Trong playlist, khi kéo bài hát từ vị trí 5 lên vị trí 1, hệ thống nên đổi `item_id` hay `sort_position`?

**Đáp án:** Nên giữ `item_id` ổn định và đổi `sort_position` cùng các mục liên quan theo quy tắc. Cần xử lý tính nhất quán và ràng buộc duy nhất trong giao dịch nếu thiết kế yêu cầu.

### Bài 7 — Phân trang

Trang hai hiển thị STT 3 và 4, tương ứng phiếu 7420 và 7412. Một phiếu mới được chèn đứng đầu danh sách trước khi người dùng tải lại trang. STT trang hai còn trỏ chắc chắn tới hai phiếu cũ không?

**Đáp án:** Không. Với `OFFSET`, vị trí có thể dịch khi dữ liệu thay đổi. Có thể cân nhắc keyset và quy tắc nhất quán, nhưng **mọi thao tác xem/sửa/xóa vẫn phải dùng ID thật**.

### Bài 8 — Định danh ghép

Hai hóa đơn khác nhau đều có dòng `line_no = 1`. Khi nào `line_no` đủ để định danh một dòng?

**Đáp án:** Nếu số dòng chỉ duy nhất trong từng hóa đơn, riêng `line_no` **không đủ trên toàn bảng**; cần cặp `(invoice_id, line_no)` hoặc một `line_id` duy nhất được lưu. Nếu dòng có thể thay vị trí liên tục, cân nhắc giữ khóa riêng và dùng một cột thứ tự nghiệp vụ khác.

### Bài 9 — Định danh và quyền truy cập

Ứng dụng dùng UUID thay vì số tự tăng và gửi yêu cầu xem một phiếu bằng UUID. Có thể bỏ bước kiểm tra quyền vì UUID khó đoán không?

**Đáp án:** Không. Bất kỳ định danh nào cũng chỉ xác định đối tượng. Backend vẫn phải xác thực người dùng và kiểm tra quyền đối với bản ghi cụ thể.

## Ghi nhớ

**Số thứ tự hiển thị là vị trí của một bản ghi trong một kết quả cụ thể; định danh là cách hệ thống nhận biết bản ghi đó.** STT có thể thay đổi khi sắp xếp, lọc, phân trang hoặc khi dữ liệu được thêm/xóa; `PRIMARY KEY` hay một định danh nghiệp vụ thích hợp được dùng để tìm đúng thực thể và giữ các tham chiếu ổn định.

Trong SQL, hãy dùng `ORDER BY` để yêu cầu thứ tự, `ROW_NUMBER()` để tạo STT dẫn xuất khi cần, và luôn **giữ khóa định danh thật trong dữ liệu ứng dụng/API** khi xem, cập nhật, xóa hoặc liên kết bản ghi. Nếu thứ tự là một phần của nghiệp vụ, lưu nó thành **thuộc tính riêng** và quản lý nhất quán — **đừng nhầm nó với khóa chính**.
