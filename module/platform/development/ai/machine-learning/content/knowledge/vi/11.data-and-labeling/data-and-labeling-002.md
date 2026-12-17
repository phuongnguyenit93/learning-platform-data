# Thiết kế schema, đơn vị quan sát và mối quan hệ giữa các bảng

Một bảng có thể chứa hàng triệu dòng và hàng trăm cột mà vẫn **không sẵn sàng để huấn luyện mô hình**. Nếu một dòng là một khách hàng, dòng khác lại là một lượt truy cập; nếu hai bảng được nối làm nhân bản nhãn; hoặc nếu đặc trưng được ghi nhận sau thời điểm cần dự đoán, kết quả đánh giá mô hình có thể rất đẹp nhưng không phản ánh năng lực triển khai.

Trong chương **Dữ liệu và gán nhãn** của module **AI_MACHINE_LEARNING**, thiết kế schema và chọn **đơn vị quan sát** là bước biến vấn đề nghiệp vụ thành dữ liệu có cấu trúc. Việc này đặt nền tảng cho chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh các mô hình học máy cổ điển, phân tích sai số và kiểm tra khả năng khái quát hóa. Một schema tốt phải làm rõ **mỗi dòng nói về điều gì, khóa nào nhận diện nó, các bảng liên hệ ra sao, dữ liệu có từ khi nào và nhãn có nghĩa gì**.

Các bảng, mã tài khoản, sự kiện và số liệu bên dưới đều là **ví dụ giả định để học**, không phải dữ liệu người dùng hay doanh nghiệp thực.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Xác định **đơn vị quan sát** (*unit of observation*) và **mức hạt dữ liệu** (*grain*) trước khi chọn cột hoặc thuật toán học máy.
2. Thiết kế schema cho bảng thực thể, bảng sự kiện và bảng ảnh chụp theo thời điểm (*snapshot*), với khóa chính, khóa ngoại, kiểu dữ liệu và quy tắc thiếu dữ liệu.
3. Phân biệt quan hệ **1–1, 1–N, N–M**; tránh việc `JOIN` tạo bản ghi nhân lên ngoài ý muốn (*fan-out*).
4. Tạo một bảng đặc trưng có **một dòng trên mỗi quan sát**, giữ đúng thời điểm thông tin sẵn có và định nghĩa nhãn tương lai rõ ràng.
5. Viết và đọc được một truy vấn SQL minh họa tổng hợp dữ liệu từ nhiều bảng mà không làm sai số đếm hay rò rỉ thông tin tương lai.
6. Thiết kế bộ kiểm tra tính duy nhất, quan hệ tham chiếu, thời gian, tỷ lệ thiếu, tính đầy đủ của nhãn và tính nhất quán khi chia train/validation/test.

## 1. Bắt đầu bằng câu hỏi dự đoán, không bắt đầu bằng danh sách cột

Giả sử một dịch vụ muốn **dự đoán tài khoản nào sẽ đóng trong 30 ngày tới**, để đội hỗ trợ chủ động xem xét. Trước khi viết SQL hoặc chọn mô hình, cần xác nhận:

| Câu hỏi thiết kế | Lựa chọn minh họa |
| --- | --- |
| **Dự đoán cho đối tượng nào?** | Mỗi **tài khoản** đang hoạt động. |
| **Khi nào phải đưa ra dự đoán?** | Tại thời điểm cố định `as_of_at`, ví dụ 00:00 UTC ngày đầu tháng. |
| **Đơn vị quan sát là gì?** | Một cặp `(account_id, as_of_at)`. |
| **Nhãn mục tiêu là gì?** | Có ít nhất một **sự kiện đóng tài khoản có hiệu lực** trong 30 ngày tiếp sau `as_of_at` hay không. |
| **Biến nào có thể dùng làm đặc trưng?** | Thông tin tài khoản và các sự kiện đã xảy ra **và đã được hệ thống biết** trước hoặc đúng lúc dự đoán. |
| **Kết quả dự đoán sẽ dùng để làm gì?** | Xếp hạng tài khoản cho đội hỗ trợ, trong khả năng xử lý xác định trước. |
| **Mẫu được đưa vào bài toán là ai?** | Tài khoản thực sự đang hoạt động tại `as_of_at`, với lịch sử quan sát đủ và nhãn đã trưởng thành khi xây tập huấn luyện. |

Một dòng không chỉ có `account_id`: cùng tài khoản 101 có thể xuất hiện ở nhiều thời điểm dự đoán. Vì vậy **`account_id` riêng lẻ không phải khóa của bảng huấn luyện theo snapshot**; khóa quan sát phù hợp là `(account_id, as_of_at)`.

> **Quy tắc thực hành:** viết một câu đầy đủ theo mẫu “Mỗi dòng là **[thực thể]** tại **[thời điểm]**, nhằm dự đoán **[sự kiện và khoảng thời gian]**, sử dụng chỉ **[thông tin đã có tại thời điểm đó]**.” Nếu chưa trả lời được, chưa nên ghép tất cả bảng thành một bảng rộng.

### 1.1. Grain không đồng nghĩa kích thước dữ liệu

**Grain** là mức ý nghĩa của **một dòng**:

- Bảng `accounts`: một dòng cho **một tài khoản**.
- Bảng `account_events`: một dòng cho **một sự kiện** (một tài khoản có thể có nhiều sự kiện).
- Bảng `support_tickets`: một dòng cho **một phiếu hỗ trợ**.
- Bảng `account_snapshots`: một dòng cho **một tài khoản tại một thời điểm chụp**.
- Bảng học máy `training_rows`: một dòng cho **một tài khoản tại một thời điểm dự đoán đã gắn nhãn**.

Không có grain nào luôn tốt hơn. Nếu nhiệm vụ là dự đoán **phiếu hỗ trợ nào sẽ bị chuyển cấp**, grain có thể là `(ticket_id, prediction_time)`. Nếu nhiệm vụ là phát hiện **giao dịch gian lận ngay khi giao dịch đến**, grain có thể là `transaction_id`. Đổi grain nghĩa là đổi bài toán và cách định nghĩa nhãn.

### 1.2. Đơn vị quan sát khác đơn vị gán nhãn và đơn vị chia dữ liệu

Ba khái niệm liên quan nhưng không nhất thiết trùng nhau:

| Khái niệm | Vai trò | Ví dụ |
| --- | --- | --- |
| **Đơn vị quan sát** | Một dòng đầu vào cho mô hình. | `(account_id, as_of_at)`. |
| **Đơn vị phát sinh nhãn** | Sự kiện hoặc đối tượng làm căn cứ xác định kết quả. | Sự kiện đóng tài khoản trong bảng `account_closures`. |
| **Đơn vị độc lập/nhóm khi chia dữ liệu** | Giúp tránh để các dòng có quan hệ quá gần xuất hiện trong cả train và test một cách không phù hợp. | `account_id` nếu phải đánh giá trên tài khoản **chưa từng xuất hiện**; thời gian nếu dự đoán cho **các tháng tương lai**. |

Một tài khoản có thể góp nhiều dòng theo thời gian, và những dòng đó thường **không độc lập**. Vì vậy không thể mặc định tách ngẫu nhiên từng dòng là phép đánh giá đúng.

## 2. Thiết kế schema: cấu trúc, ý nghĩa và hợp đồng dữ liệu

**Schema** là mô tả cấu trúc dữ liệu: tên bảng/cột, kiểu dữ liệu, khóa, quan hệ và ràng buộc. Nhưng đối với ML, mô tả kỹ thuật cần được bổ sung bằng **hợp đồng ngữ nghĩa**: cột thể hiện điều gì, đo bằng đơn vị nào, áp dụng vào thời kỳ nào, có được phép thiếu không và nguồn nào tạo ra nó.

### 2.1. Các thành phần nên có trong đặc tả

| Thành phần | Ví dụ | Vì sao quan trọng |
| --- | --- | --- |
| Tên và ý nghĩa bảng | `account_events`: một dòng cho một sự kiện tài khoản. | Tránh nhầm bảng sự kiện với bảng tài khoản. |
| Khóa chính (*primary key*, PK) | `event_id`. | Phân biệt bản ghi, phát hiện trùng lặp. |
| Khóa ngoại (*foreign key*, FK) | `account_events.account_id → accounts.account_id`. | Khẳng định mối liên hệ giữa các bảng. |
| Kiểu dữ liệu | `BIGINT`, `TEXT`, `TIMESTAMPTZ`, `BOOLEAN`. | Chặn giá trị không phù hợp, tránh so sánh sai kiểu. |
| Định nghĩa thời gian | `event_at`: khi sự kiện xảy ra; `ingested_at`: khi hệ thống ghi nhận. | Ngăn sử dụng thông tin đến muộn để dự đoán quá khứ. |
| Nullability | `region_code` có thể `NULL`; `account_id` không được `NULL`. | Phân biệt “không có thông tin” với giá trị 0/không xảy ra. |
| Miền hợp lệ | `event_type ∈ {login, purchase, ...}` theo từ điển đã công bố. | Chặn sai mã và thay đổi âm thầm về ý nghĩa. |
| Đơn vị | `fee_vnd` là đồng; `duration_seconds` là giây. | Tránh ghép nhầm VND/nghìn VND hoặc giây/phút. |
| Chính sách cập nhật | Bản ghi bất biến hay có thể sửa? Có lưu lịch sử không? | Xác định điều gì đã biết ở một thời điểm trong quá khứ. |
| Người sở hữu và kiểm tra chất lượng | Nguồn phát, tần suất cập nhật, test tính duy nhất/đầy đủ. | Giúp truy nguyên thay đổi và phân tích lỗi mô hình. |

**Khóa thay thế** (*surrogate key*, ví dụ ID số nguyên) thường ổn định cho kết nối nội bộ; **khóa tự nhiên** (*natural key*, ví dụ mã hợp đồng) có thể mang ý nghĩa nghiệp vụ nhưng cần kiểm tra tính duy nhất và khả năng thay đổi. Nếu nguồn dữ liệu sử dụng các ID khác nhau, cần một bảng ánh xạ danh tính được quản lý có quy tắc, không nên `JOIN` bằng tên khách hoặc số điện thoại đã chuẩn hóa một cách tùy tiện.

### 2.2. Bảng thực thể, sự kiện và snapshot phục vụ mục đích khác nhau

- **Bảng thực thể:** biểu diễn tài khoản, khách hàng, sản phẩm hoặc thiết bị; thường có một dòng theo khóa thực thể.
- **Bảng sự kiện:** ghi lại từng hành động/biến cố với thời điểm xảy ra; thường có nhiều dòng cho một thực thể.
- **Bảng snapshot:** chụp trạng thái của một thực thể ở nhiều thời điểm; thường dùng khóa kết hợp thực thể và thời điểm.
- **Bảng quan hệ/bridge:** mô tả liên hệ nhiều–nhiều, chẳng hạn tài khoản thuộc nhiều nhóm và một nhóm có nhiều tài khoản.
- **Bảng dữ liệu cho ML:** tổng hợp các nguồn về cùng grain của nhiệm vụ dự đoán, mỗi dòng có đặc trưng, nhãn (khi có) và metadata thời gian.

Một schema quan hệ được chuẩn hóa giúp cập nhật ít trùng lặp và giữ tính toàn vẹn; một **feature table** cho ML thường lại là bảng rộng ở mức grain quan sát. Đây không phải mâu thuẫn: hai cấu trúc có **vai trò khác nhau** và nên có quy tắc biến đổi minh bạch giữa chúng.

## 3. Mối quan hệ 1–1, 1–N và N–M

### 3.1. Quan hệ một–một (1–1)

Nếu mỗi tài khoản có **tối đa một** hồ sơ thiết lập hiện hành và mỗi hồ sơ thuộc đúng một tài khoản, có thể dùng:

```text
accounts (account_id PK)
    1  ----  0..1
account_settings (account_id PK, FK -> accounts.account_id)
```

Khóa `account_id` ở bảng thiết lập vừa là PK vừa là FK, giúp ngăn nhiều hồ sơ cho cùng tài khoản. Dù quan hệ 1–1, vẫn cần quyết định hồ sơ có được phép thiếu hay không và `LEFT JOIN` hay `INNER JOIN` phù hợp.

### 3.2. Quan hệ một–nhiều (1–N)

Một tài khoản có thể có nhiều sự kiện và nhiều phiếu hỗ trợ:

```text
accounts (account_id PK)             1
   |                                  |
   +--< account_events (event_id PK)  N
   |
   +--< support_tickets (ticket_id PK) N
   |
   +--< account_snapshots (account_id, as_of_at PK) N
```

Khóa ngoại đảm bảo mỗi sự kiện tham chiếu một tài khoản tồn tại. Nó **không** bảo đảm rằng mỗi tài khoản có sự kiện, rằng timestamp đúng hay rằng dữ liệu đến kịp thời; các điều kiện đó cần kiểm tra riêng.

### 3.3. Quan hệ nhiều–nhiều (N–M)

Giả sử một tài khoản có thể thuộc nhiều chương trình hỗ trợ, và mỗi chương trình có nhiều tài khoản. Một bảng nối (*bridge table*) giải quyết quan hệ:

```text
accounts 1 -- N account_program_memberships N -- 1 programs

account_program_memberships:
  account_id | program_id | valid_from | valid_to
```

Nếu có lịch sử tham gia, một khóa có thể là `(account_id, program_id, valid_from)`. Khi tổng hợp số chương trình **đang tham gia ở thời điểm t**, phải lọc khoảng hiệu lực và kiểm tra các khoảng chồng lấn ngoài ý muốn. Chỉ dựa vào `DISTINCT` sau khi đã nối nhiều bảng không giải quyết được mọi lỗi ngữ nghĩa.

### 3.4. Sơ đồ quan hệ cho bài toán minh họa

```text
accounts (1 dòng / tài khoản)
  |--< account_events (nhiều sự kiện / tài khoản)
  |--< support_tickets (nhiều phiếu / tài khoản)
  |--< account_closures (các sự kiện đóng / tài khoản)
  `--< account_snapshots (một dòng / tài khoản / as_of_at)

                     |
                     v  JOIN + tổng hợp đúng thời điểm

training_rows: PK (account_id, as_of_at)
    login_30d, tickets_30d, churn_30d
```

Đường nối không có nghĩa mọi bảng con đều được ghép **trực tiếp** với nhau. Đối với bảng sự kiện nhiều dòng, thường phải **tổng hợp từng bảng về cùng grain** trước khi ghép vào bảng quan sát.

## 4. Khóa và ràng buộc trong schema: ví dụ SQL

Đoạn DDL dưới đây dùng cú pháp **PostgreSQL**. Nó xác định một schema minh họa đủ để phân biệt các loại bảng và tạo dữ liệu huấn luyện. Trong sản phẩm thật, cần bổ sung phân quyền, chỉ mục, chính sách cập nhật và kiểm tra giá trị theo yêu cầu cụ thể.

```sql
CREATE TABLE accounts (
    account_id   BIGINT PRIMARY KEY,
    created_at   TIMESTAMPTZ NOT NULL,
    region_code  TEXT
);

-- Grain: (tài khoản, thời điểm dự đoán).
-- active_at_as_of phải được dựng từ lịch sử thực sự biết ở as_of_at.
CREATE TABLE account_snapshots (
    account_id        BIGINT NOT NULL REFERENCES accounts(account_id),
    as_of_at          TIMESTAMPTZ NOT NULL,
    active_at_as_of   BOOLEAN NOT NULL,
    PRIMARY KEY (account_id, as_of_at)
);

-- Grain: một sự kiện.
CREATE TABLE account_events (
    event_id      BIGINT PRIMARY KEY,
    account_id    BIGINT NOT NULL REFERENCES accounts(account_id),
    event_type    TEXT NOT NULL,
    event_at      TIMESTAMPTZ NOT NULL,
    ingested_at   TIMESTAMPTZ NOT NULL
);

-- Grain: một phiếu hỗ trợ.
CREATE TABLE support_tickets (
    ticket_id     BIGINT PRIMARY KEY,
    account_id    BIGINT NOT NULL REFERENCES accounts(account_id),
    opened_at     TIMESTAMPTZ NOT NULL,
    ingested_at   TIMESTAMPTZ NOT NULL
);

-- Grain: một sự kiện đóng tài khoản có hiệu lực.
CREATE TABLE account_closures (
    closure_id    BIGINT PRIMARY KEY,
    account_id    BIGINT NOT NULL REFERENCES accounts(account_id),
    effective_at  TIMESTAMPTZ NOT NULL,
    recorded_at   TIMESTAMPTZ NOT NULL
);
```

Từ schema có thể kiểm tra:

- `accounts.account_id` là PK: không có hai dòng cùng ID tài khoản.
- `account_snapshots` có PK kết hợp: một tài khoản có nhiều snapshot nhưng không được **trùng cùng thời điểm**.
- `event_id`, `ticket_id`, `closure_id` nhận diện từng bản ghi; `account_id` trong các bảng con là FK và có thể lặp.
- `event_at` và `effective_at` là **thời gian sự kiện có hiệu lực**; `ingested_at` và `recorded_at` là **thời gian hệ thống nhận biết**. Hai nhóm thời gian không được hoán đổi.

Một khóa ngoại có thể bảo đảm tính toàn vẹn tham chiếu ở cơ sở dữ liệu thực thi constraint, nhưng kho dữ liệu hoặc tập dữ liệu xuất ra file không nhất thiết tự thực thi. Khi đó cần đưa kiểm tra tham chiếu vào pipeline.

**Các quyết định schema còn phải làm rõ:** `NULL` nghĩa là chưa biết hay không áp dụng? Những tài khoản bị xóa/ẩn ID được xử lý ra sao? Một sự kiện gửi lại nhiều lần có cùng `event_id` hay ID khác? Nếu có nhiều hệ nguồn, `account_id` có duy nhất toàn cục không? Sự kiện bị sửa có giữ lịch sử phiên bản không? Trả lời các câu này quan trọng không kém câu lệnh `CREATE TABLE`.

## 5. Cạm bẫy lớn nhất khi JOIN: thay đổi số dòng và mẫu số

### 5.1. Fan-out trong hai bảng một–nhiều

Giả sử tài khoản 101 có **2 sự kiện** và **2 phiếu hỗ trợ** trong một khoảng. Nếu nối cả hai bảng con vào `accounts` rồi đếm:

```sql
-- KHÔNG NÊN dùng để đếm từng loại sự kiện:
SELECT a.account_id,
       COUNT(e.event_id) AS event_count,
       COUNT(t.ticket_id) AS ticket_count
FROM accounts a
LEFT JOIN account_events e ON e.account_id = a.account_id
LEFT JOIN support_tickets t ON t.account_id = a.account_id
WHERE a.account_id = 101
GROUP BY a.account_id;
```

Kết quả sau join có thể có **\(2\times2=4\) dòng**. Do đó `COUNT(e.event_id)` và `COUNT(t.ticket_id)` đều bằng **4**, dù mỗi bảng thực chỉ có 2 bản ghi. Đây là lỗi **fan-out**: quan hệ giữa hai bảng con không phải một–một.

Giải pháp:

1. **Chọn bảng gốc có grain đích**, ví dụ `account_snapshots`.
2. **Tổng hợp** `account_events` và `support_tickets` riêng về một dòng cho mỗi `(account_id, as_of_at)`.
3. **Nối hai kết quả đã tổng hợp** về bảng gốc.
4. Kiểm tra số dòng và tính duy nhất **trước và sau** mỗi phép nối.

`COUNT(DISTINCT e.event_id)` đôi khi chữa được số đếm cụ thể nhưng không phải phương án thay thế tổng quát: tổng tiền/giá trị có thể bị nhân, bộ nhớ phải xử lý nhiều dòng hơn và `SUM(DISTINCT amount)` sẽ làm mất các giao dịch khác nhau có cùng số tiền.

### 5.2. Khi nào dùng INNER JOIN, LEFT JOIN hoặc EXISTS?

| Kiểu ghép | Ý nghĩa | Nguy cơ cần kiểm tra |
| --- | --- | --- |
| `INNER JOIN` | Chỉ giữ quan sát có bản ghi tương ứng ở cả hai phía. | Vô tình **loại** tài khoản không có sự kiện, gây thiên lệch chọn mẫu. |
| `LEFT JOIN` | Giữ toàn bộ dòng phía trái; phía phải thiếu thì `NULL`. | Bảng phải có nhiều dòng sẽ **nhân bản** dòng trái; không tự bảo toàn grain. |
| `EXISTS` | Kiểm tra có ít nhất một dòng phù hợp hay không. | Phù hợp nhãn nhị phân “có sự kiện”, tránh nhân bản do nhiều sự kiện. |
| Tổng hợp rồi `JOIN` | Đưa bảng con về cùng grain trước khi ghép. | Phải nhóm theo **đủ khóa**, đặc biệt có nhiều `as_of_at`. |

Ví dụ, **0 phiếu hỗ trợ** khác với **không thu thập được phiếu hỗ trợ**. Nếu nguồn dữ liệu bao phủ đầy đủ và `LEFT JOIN` không tìm được phiếu, có thể điền số đếm bằng 0. Nếu hệ thống hỗ trợ chưa tích hợp trong một tháng, số đếm thiếu không được âm thầm coi là 0.

## 6. Ngữ nghĩa thời gian: dữ liệu xảy ra khi nào và được biết khi nào?

### 6.1. Ba mốc không thể gộp làm một

Trong bài dự đoán, tối thiểu phải phân biệt:

1. **Thời gian dự đoán** `as_of_at`: mô hình phải quyết định tại mốc này.
2. **Thời gian sự kiện** `event_at`/`opened_at`/`effective_at`: điều đó xảy ra khi nào trong thế giới nghiệp vụ?
3. **Thời gian ghi nhận** `ingested_at`/`recorded_at`: hệ thống biết điều đó từ khi nào?

Một sự kiện có thể xảy ra ngày 31/12 nhưng đến ngày 02/01 mới được ghi vào hệ thống. Nếu dự đoán lúc 00:00 ngày 01/01, **không thể dùng sự kiện ấy làm đặc trưng**, dù thời gian xảy ra của nó nằm trước thời điểm dự đoán.

Đây là cơ sở của **point-in-time correctness**: bộ đặc trưng lịch sử phải mô phỏng đúng thông tin thực sự sẵn có khi quyết định được đưa ra, không phải thông tin ta biết khi xây tập dữ liệu nhiều tháng sau.

### 6.2. Định nghĩa cửa sổ thời gian chặt chẽ

Với `as_of_at = 2026-01-01 00:00:00+00` và cửa sổ 30 ngày:

- **Đặc trưng 30 ngày trước:** \([2025\text{-}12\text{-}02\ 00{:}00,\ 2026\text{-}01\text{-}01\ 00{:}00)\) theo UTC.
- **Nhãn 30 ngày sau:** \([2026\text{-}01\text{-}01\ 00{:}00,\ 2026\text{-}01\text{-}31\ 00{:}00)\) theo UTC.
- Dấu ngoặc \([a,b)\) có nghĩa là **bao gồm \(a\)**, **không bao gồm \(b\)**, giúp không đếm một sự kiện hai lần khi các cửa sổ sát nhau.

Chọn 30 **ngày liên tiếp** khác với “tháng dương lịch tiếp theo”; phải quy định rõ loại khoảng thời gian. Dùng `TIMESTAMPTZ` và chuẩn hóa timezone nhất quán (ví dụ UTC) giúp tránh nhầm ngày khi hệ thống có nhiều múi giờ. Nếu nghiệp vụ dựa trên ngày địa phương, chuyển đổi phải làm theo quy tắc được công bố chứ không đổi âm thầm.

### 6.3. Định nghĩa nhãn và thời gian nhãn trưởng thành

Nhãn được quy ước:

\[
y(a,t)=
\begin{cases}
1,&\text{nếu tài khoản }a\text{ có sự kiện đóng hiệu lực trong }[t,t+30\text{ ngày}),\\
0,&\text{nếu không có sự kiện như vậy và khoảng quan sát đầy đủ.}
\end{cases}
\]

Nếu chưa đủ 30 ngày quan sát sau \(t\), hoặc nguồn nhãn chưa cập nhật xong, **không thể gán 0 chỉ vì chưa tìm thấy sự kiện**. Trong ví dụ, giả định hệ thống đóng tài khoản có độ trễ ghi nhận tối đa **3 ngày**. Với snapshot 01/01, chỉ xây nhãn từ **03/02/2026 00:00 UTC** trở đi và khi đã xác nhận nguồn dữ liệu đầy đủ.

**Quan trọng:** “3 ngày” chỉ là một **giả định minh họa về SLA dữ liệu**, không phải bảo đảm chung. Nếu độ trễ thực tế không có cận đáng tin hoặc có backfill, phải có chính sách theo dõi độ hoàn thiện dữ liệu, loại mẫu chưa có nhãn chắc chắn hoặc xử lý nhãn kiểm duyệt/đến muộn theo thiết kế thích hợp.

### 6.4. Bảng thay đổi chậm và JOIN theo thời điểm

Giả sử khu vực phục vụ của một tài khoản có thể đổi theo thời gian. Nếu chỉ giữ `accounts.region_code` **hiện tại** rồi ghép vào snapshot cũ, mô hình có thể sử dụng khu vực được cập nhật **sau thời điểm dự đoán**.

Một cách lưu lịch sử là bảng phiên bản:

```text
account_region_history
  account_id | region_code | valid_from | valid_to | recorded_at
```

Với một snapshot tại \(t\), có thể chọn bản ghi có `valid_from <= t < valid_to` (hoặc `valid_to IS NULL`) và **đã được ghi nhận không muộn hơn t**. Cần xác định khoảng hiệu lực có được phép chồng lấn không và chọn quy tắc xử lý bản ghi sửa hồi tố. Với dữ liệu có sửa lịch sử, đôi khi cần mô hình **hai trục thời gian** (*valid time* và *system/transaction time*) để tái tạo chính xác tri thức tại thời điểm quá khứ.

## 7. Ví dụ tính tay: hai tài khoản, ba loại sự kiện

Giả sử tại thời điểm **01/01/2026 00:00 UTC**, tài khoản **101** và **102** đều đang hoạt động. Nguồn dữ liệu đầy đủ theo những giả định đã nêu.

### 7.1. Sự kiện truy cập và hỗ trợ

| Tài khoản | Loại dòng | Thời gian xảy ra | Thời gian ghi nhận | Có dùng cho đặc trưng tại 01/01? |
| --- | --- | --- | --- | --- |
| 101 | `login` | 10/12/2025 | 10/12/2025 | Có |
| 101 | `login` | 29/12/2025 | 29/12/2025 | Có |
| 101 | `login` | 31/12/2025 | **02/01/2026** | **Không**, đến muộn |
| 102 | `login` | 20/12/2025 | 20/12/2025 | Có |
| 101 | Phiếu hỗ trợ | 25/12/2025 | 26/12/2025 | Có |
| 101 | Phiếu hỗ trợ | 31/12/2025 | **02/01/2026** | **Không**, đến muộn |

Tất cả thời gian trong bảng đều được hiểu là mốc UTC. Hai loại sự kiện có thể được lưu trong các bảng riêng; mỗi dòng trong bảng thuộc về đúng một tài khoản.

### 7.2. Sự kiện đóng tài khoản ở tương lai

| Tài khoản | Sự kiện đóng có hiệu lực | Hệ thống ghi nhận |
| --- | --- | --- |
| 101 | 15/01/2026 | 16/01/2026 |
| 102 | Không có trong cửa sổ 30 ngày | — |

Theo định nghĩa nhãn và giả định dữ liệu quan sát được đầy đủ sau khi chờ nhãn trưởng thành:

| `account_id` | `as_of_at` | `login_30d` | `tickets_30d` | `churn_30d` |
| --- | --- | ---: | ---: | ---: |
| 101 | 01/01/2026 00:00 UTC | **2** | **1** | **1** |
| 102 | 01/01/2026 00:00 UTC | **1** | **0** | **0** |

**Tại thời điểm dự đoán**, hai cột `login_30d` và `tickets_30d` có thể tồn tại; `churn_30d` **chưa có** và chỉ được gắn sau khi kỳ theo dõi kết thúc. Sự kiện đóng 15/01 là căn cứ làm nhãn 101 bằng 1, **không được đưa vào đặc trưng** của ngày 01/01.

Nếu 102 có sự kiện đóng vào **31/01/2026 00:00 UTC đúng bằng ranh giới trên**, sự kiện đó **không thuộc cửa sổ \([t,t+30\text{ ngày})\)** và không làm nhãn 30 ngày của snapshot này bằng 1. Việc thống nhất ranh giới giúp tránh nhãn sai ở các mốc sát nhau.

## 8. SQL: xây dữ liệu học máy đúng grain và đúng thời điểm

Truy vấn minh họa dưới đây tương ứng schema PostgreSQL ở phần 4. Giả định:

- Snapshot được chụp tại **01/01/2026 00:00 UTC** và `active_at_as_of` được dựng chính xác từ lịch sử ở mốc đó.
- Chỉ tính sự kiện/phiếu hỗ trợ trong 30 ngày trước snapshot **đã được ghi nhận tại hoặc trước snapshot**.
- Sự kiện đóng trong 30 ngày sau snapshot là nhãn; nhãn được dựng tại **03/02/2026 00:00 UTC**, khi khoảng quan sát cùng độ trễ 3 ngày đã hoàn tất.
- Những tài khoản không có sự kiện đóng sẽ được gán 0 **chỉ khi việc thu thập nhãn được xác nhận đầy đủ**.

```sql
WITH eligible AS (
    SELECT s.account_id, s.as_of_at
    FROM account_snapshots AS s
    WHERE s.active_at_as_of = TRUE
      AND s.as_of_at = TIMESTAMPTZ '2026-01-01 00:00:00+00'
      AND s.as_of_at + INTERVAL '33 days'
          <= TIMESTAMPTZ '2026-02-03 00:00:00+00'
),
event_features AS (
    SELECT s.account_id, s.as_of_at,
           COUNT(e.event_id) FILTER (
               WHERE e.event_type = 'login'
           ) AS login_30d
    FROM eligible AS s
    LEFT JOIN account_events AS e
      ON e.account_id = s.account_id
     AND e.event_at >= s.as_of_at - INTERVAL '30 days'
     AND e.event_at <  s.as_of_at
     AND e.ingested_at <= s.as_of_at
    GROUP BY s.account_id, s.as_of_at
),
ticket_features AS (
    SELECT s.account_id, s.as_of_at,
           COUNT(t.ticket_id) AS tickets_30d
    FROM eligible AS s
    LEFT JOIN support_tickets AS t
      ON t.account_id = s.account_id
     AND t.opened_at >= s.as_of_at - INTERVAL '30 days'
     AND t.opened_at <  s.as_of_at
     AND t.ingested_at <= s.as_of_at
    GROUP BY s.account_id, s.as_of_at
),
labels AS (
    SELECT s.account_id, s.as_of_at,
           CASE WHEN EXISTS (
               SELECT 1
               FROM account_closures AS c
               WHERE c.account_id = s.account_id
                 AND c.effective_at >= s.as_of_at
                 AND c.effective_at < s.as_of_at + INTERVAL '30 days'
                 AND c.recorded_at
                     <= TIMESTAMPTZ '2026-02-03 00:00:00+00'
           ) THEN 1 ELSE 0 END AS churn_30d
    FROM eligible AS s
)
SELECT s.account_id, s.as_of_at,
       e.login_30d, t.tickets_30d, l.churn_30d
FROM eligible AS s
JOIN event_features AS e
  ON e.account_id = s.account_id AND e.as_of_at = s.as_of_at
JOIN ticket_features AS t
  ON t.account_id = s.account_id AND t.as_of_at = s.as_of_at
JOIN labels AS l
  ON l.account_id = s.account_id AND l.as_of_at = s.as_of_at
ORDER BY s.account_id;
```

### 8.1. Vì sao truy vấn này không tạo fan-out?

Mỗi CTE `event_features` và `ticket_features` có `GROUP BY s.account_id, s.as_of_at`, tạo **đúng một dòng cho mỗi snapshot hợp lệ**. `labels` dùng `EXISTS`, nên dù một tài khoản có nhiều sự kiện đóng hợp lệ thì nhãn vẫn chỉ là một số 0/1. Các phép nối cuối cùng đều theo **đủ hai thành phần của khóa grain**.

Trong một hệ thống có nhiều snapshot, không được chỉ nhóm theo `account_id`; mỗi snapshot có cửa sổ đặc trưng riêng. Nếu cần chạy hàng triệu snapshot, truy vấn có thể phải tối ưu về chỉ mục, phân vùng theo thời gian hoặc bảng tổng hợp trung gian; thay đổi cách thực thi **không được đổi định nghĩa thời gian và grain**.

### 8.2. Vì sao điều kiện thời gian đặt trong `ON`?

Với `LEFT JOIN`, nếu đặt điều kiện của bảng sự kiện vào `WHERE` một cách bất cẩn, các dòng không có sự kiện có thể bị loại khỏi kết quả, vô tình biến phép nối thành dạng hoạt động như `INNER JOIN`. Đặt bộ lọc phía bảng con trong `ON` giúp giữ tài khoản không có sự kiện và cho phép `COUNT(e.event_id)=0`.

Đặc biệt, điều kiện `ingested_at <= as_of_at` đóng vai trò **cấm dùng sự kiện đến muộn**. Chỉ kiểm tra `event_at < as_of_at` chưa đủ để ngăn rò rỉ dữ liệu khi nguồn có độ trễ.

### 8.3. Ranh giới giữa feature và label

Các CTE lấy dữ liệu tương lai trong `labels` là **hợp lệ khi dựng nhãn sau kỳ quan sát**, không hợp lệ nếu dùng các cột đó để dự đoán tại thời điểm \(t\). Một pipeline nên có ranh giới rõ:

```text
           Trước / tại as_of_at                    Sau as_of_at
  ┌──────────────────────────────────┬─────────────────────────────┐
  │ Dữ kiện và sự kiện đã được biết   │ Kết quả tương lai / nhãn    │
  │ -> X: đặc trưng                  │ -> y: chỉ để huấn luyện,   │
  │                                  │        đánh giá            │
  └──────────────────────────────────┴─────────────────────────────┘
                         Cửa sổ thời gian rõ ràng
```

Nếu pipeline tạo thêm cột như `days_until_closure` hoặc `last_status` lấy từ bảng **hiện tại** rồi vô tình đưa vào X, mô hình có thể “biết đáp án”. Điều này không được khắc phục chỉ bằng việc chia train/test ngẫu nhiên, vì cả hai tập đều có đặc trưng rò rỉ.

## 9. Kiểm tra chất lượng schema và kết quả JOIN

### 9.1. Bộ kiểm tra tối thiểu

| Phép kiểm tra | Kết quả mong đợi | Nếu sai thì sao? |
| --- | --- | --- |
| **PK duy nhất** ở bảng nguồn | Không trùng khóa chính. | Đếm sai số sự kiện, JOIN nhân dòng. |
| **Khóa quan sát duy nhất** | Mỗi `(account_id, as_of_at)` xuất hiện một lần trong bảng feature/label. | Một quan sát bị tăng trọng số ngoài ý muốn khi huấn luyện. |
| **FK hợp lệ** | Mọi sự kiện có tài khoản tham chiếu hợp lệ, hoặc nằm trong quy tắc ngoại lệ đã giải thích. | Sự kiện bị bỏ hoặc gán nhầm thực thể. |
| **Grain bảo toàn khi JOIN** | Số dòng sau ghép bằng số snapshot cần giữ, trừ khi có lọc được công bố. | Fan-out hoặc mất mẫu. |
| **Thời gian hợp lệ** | Feature đúng cửa sổ, đã được biết trước/tại prediction time. | Rò rỉ hoặc đưa dữ liệu sai kỳ. |
| **Nhãn trưởng thành** | Mọi y=0 dựa trên kỳ theo dõi hoàn tất và nguồn nhãn đủ dữ liệu. | Nhãn âm giả, thiên lệch học và đánh giá. |
| **Giá trị hợp lệ** | Đúng kiểu/miền/đơn vị; không có số âm vô nghĩa ở số đếm. | Sai đặc trưng hoặc lỗi tính mục tiêu. |
| **Tỷ lệ thiếu và nguồn bao phủ** | `NULL` được diễn giải thống nhất, nguồn mất dữ liệu được phát hiện. | Đánh đồng chưa biết với không xảy ra. |
| **Phân bố giữa các kỳ/nhóm** | Tỷ lệ sự kiện, nhãn và giá trị đặc trưng được theo dõi. | Thay đổi schema hoặc drift bị bỏ qua. |

### 9.2. Ví dụ kiểm tra bằng SQL

```sql
-- A. Trùng khóa quan sát: kỳ vọng không trả về dòng.
SELECT account_id, as_of_at, COUNT(*) AS n
FROM account_snapshots
GROUP BY account_id, as_of_at
HAVING COUNT(*) > 1;

-- B. Sự kiện không ghép được tài khoản: kỳ vọng = 0 khi FK hoàn chỉnh.
SELECT COUNT(*) AS orphan_events
FROM account_events AS e
LEFT JOIN accounts AS a ON a.account_id = e.account_id
WHERE a.account_id IS NULL;

-- C. Kiểm tra tình huống dữ liệu đến muộn để hiểu độ trễ.
SELECT COUNT(*) AS late_arriving_events
FROM account_events
WHERE ingested_at > event_at + INTERVAL '1 day';

-- D. Số snapshot theo kỳ: phát hiện tăng/giảm bất thường.
SELECT as_of_at, COUNT(*) AS snapshot_count
FROM account_snapshots
GROUP BY as_of_at
ORDER BY as_of_at;
```

Truy vấn C **đếm trường hợp trễ hơn ngưỡng giám sát 1 ngày**, không mặc định kết luận dữ liệu sai. Một nguồn có lịch đồng bộ 2 ngày vẫn có thể hợp lệ nhưng cần chính sách xử lý trễ và đánh giá ảnh hưởng tới tính sẵn có của feature.

**Hạn chế quan trọng:** câu kiểm tra A thừa trong một PostgreSQL đang **thực sự thực thi PK**, nhưng vẫn có ý nghĩa ở bước staging, dữ liệu nhập từ file hoặc hệ phân tích không bắt buộc ràng buộc. Bộ kiểm tra cần chạy ở nơi dữ liệu thực sự được biến đổi, chứ không chỉ dựa vào DDL thiết kế.

### 9.3. Kiểm tra bằng chương trình sau khi xuất feature table

Sau khi xuất bảng dữ liệu sang pandas, ta có thể kiểm tra các bất biến cơ bản. Đoạn mã dưới đây dùng lại **hai dòng mẫu ở phần 7** để chạy độc lập khi đã cài pandas; trong công việc thực tế, thay phần tạo `DataFrame` bằng kết quả pipeline:

```python
import pandas as pd

data = pd.DataFrame({
    "account_id": [101, 102],
    "as_of_at": pd.to_datetime(["2026-01-01T00:00:00Z"] * 2),
    "login_30d": [2, 1],
    "tickets_30d": [1, 0],
    "churn_30d": [1, 0],
})

grain = ["account_id", "as_of_at"]

assert not data.duplicated(subset=grain).any(), "Trùng quan sát"
assert not data[grain].isna().any().any(), "Thiếu khóa quan sát"
assert data["login_30d"].notna().all()
assert data["tickets_30d"].notna().all()
assert (data[["login_30d", "tickets_30d"]] >= 0).all().all()
assert data["churn_30d"].isin([0, 1]).all()
```

Các phép kiểm tra này **không chứng minh** nhãn đúng nghiệp vụ hoặc các sự kiện đã biết đúng thời điểm. Chúng chỉ kiểm tra một số tính chất hình thức. Với dữ liệu quan trọng, cần kiểm thử đầu–cuối bằng các tình huống dựng sẵn có nhãn dự kiến, đặc biệt ở ranh giới thời gian và các bản ghi đến muộn.

## 10. Từ schema quan hệ sang ma trận đặc trưng cho ML

### 10.1. Một hàng, một nhãn, nhiều đặc trưng

Sau khi tổng hợp về đúng grain, có thể xây bảng:

| `account_id` | `as_of_at` | `login_30d` | `tickets_30d` | `region_at_as_of` | `churn_30d` |
| --- | --- | ---: | ---: | --- | ---: |
| 101 | 01/01/2026 | 2 | 1 | Bắc | 1 |
| 102 | 01/01/2026 | 1 | 0 | Nam | 0 |

Các giá trị vùng trong bảng **chỉ minh họa** và phải được lấy từ lịch sử trạng thái ở đúng thời điểm, không từ giá trị hiện tại nếu đã đổi vùng sau ngày 01/01.

Trong scikit-learn, quy ước thường là \(X\in\mathbb R^{n\times d}\) sau khi mã hóa đặc trưng phù hợp và \(y\in\{0,1\}^{n}\): mỗi **hàng của X** khớp với **một giá trị nhãn** của cùng quan sát. Không đưa `account_id`, nhãn, thời điểm phát sinh nhãn hay các mã làm lộ danh tính/đáp án vào mô hình mà chưa có lý do và kiểm tra rủi ro. `account_id` và `as_of_at` có thể cần giữ làm **metadata** để tách tập, đối soát và phân tích sai số, dù không dùng trực tiếp làm đặc trưng.

### 10.2. Tránh lỗi chia dữ liệu và xây đặc trưng

- **Chia theo thời gian:** khi triển khai dự đoán tháng tới, dùng tháng trước để phát triển và một khoảng tương lai làm đánh giá gần sát thực tế hơn chia ngẫu nhiên toàn bộ các snapshot.
- **Chia theo nhóm:** nếu mục tiêu là tổng quát hóa sang tài khoản chưa từng gặp, phải tách theo `account_id` hoặc một nhóm độc lập phù hợp; nhiều snapshot của cùng tài khoản ở hai phía có thể làm kết quả lạc quan.
- **Nhãn chồng lấn:** hai snapshot cách nhau 7 ngày với nhãn 30 ngày có thể cùng chia sẻ sự kiện mục tiêu. Khi dùng kiểm định chuỗi thời gian, cần cân nhắc thời gian nhãn trưởng thành và khoảng cách (*gap/embargo*) phù hợp; không để thông tin nhãn từ kỳ tương lai ảnh hưởng quá trình phát triển trước thời điểm được phép.
- **Biến đổi dữ liệu:** imputation, chuẩn hóa, chọn đặc trưng, mã hóa được học từ dữ liệu phải `fit` trên **train** (hoặc từng fold train), rồi áp dụng cho validation/test theo cùng tham số.
- **Dữ liệu suy ra từ toàn bộ lịch sử:** tránh dùng giá trị thống kê, target encoding hoặc phân nhóm được tính bằng cả validation/test trước thời điểm dự đoán. Nếu tính tính năng chuẩn hóa theo quần thể, phải định nghĩa thời điểm và tập dữ liệu cho phép.

Nếu bài toán chỉ có **một lần dự đoán mỗi tài khoản**, nhiều lưu ý về snapshot lặp có thể không phát sinh; vẫn phải giữ đúng quan hệ giữa hàng, nhãn và dữ liệu sẵn có.

### 10.3. Đánh giá schema bằng cách phân tích sai số của mô hình

Trong quá trình so sánh logistic regression, cây quyết định, random forest hoặc mô hình học máy cổ điển khác, một nhóm có hiệu năng kém có thể do:

- Khu vực/vòng đời tài khoản không được lưu theo lịch sử nên đặc trưng sai thời điểm.
- Tỷ lệ sự kiện đến muộn khác nhau giữa các nhóm, làm dữ liệu quan sát bị thiếu có hệ thống.
- Nhãn “đóng tài khoản” không đồng nhất giữa các hệ nguồn.
- Hai bảng có fan-out khiến một loại khách xuất hiện nhiều lần.
- Bộ huấn luyện chỉ giữ tài khoản có phiếu hỗ trợ do dùng `INNER JOIN`.

Trước khi tăng độ phức tạp mô hình, cần kiểm tra những lỗi **schema và đơn vị quan sát** này. Một thuật toán tinh vi không thể khôi phục ý nghĩa đúng của dữ liệu đã ghép sai.

## 11. Quản trị thay đổi schema và dữ liệu nhạy cảm

### 11.1. Schema thay đổi là một phần của vòng đời mô hình

Một sản phẩm có thể đổi tên sự kiện từ `login` sang `app_open`, thay cách ghi thời gian, thêm hệ nguồn hoặc thay định nghĩa tài khoản đang hoạt động. Mỗi thay đổi phải được đánh giá tác động:

1. **Versioning:** ghi phiên bản định nghĩa bảng/cột và mốc hiệu lực.
2. **Tương thích:** xác định quy tắc dữ liệu cũ và mới có thể ghép cùng cửa sổ không.
3. **Migration/backfill:** nếu tính lại dữ liệu lịch sử, phải bảo đảm không làm lộ thông tin tương lai khi mô phỏng dự đoán quá khứ.
4. **Data contract:** đặt kiểm tra tự động cho khóa, miền giá trị, số dòng, thời gian ghi nhận và độ đầy đủ.
5. **Giám sát sau triển khai:** theo dõi feature null rate, phân bố nhãn sau khi trưởng thành, độ trễ nguồn và chất lượng dự đoán.

Với dữ liệu dùng cho kiểm toán hoặc cần tái lập, lưu cách xây feature, phiên bản code/model, khoảng thời gian dữ liệu và thời điểm trích xuất. Một bản vá dữ liệu lịch sử phải có khả năng giải thích **tại sao cùng một snapshot được tính lại khác trước**.

### 11.2. Hạn chế truy cập và dữ liệu nhận dạng

Không phải trường nào tồn tại trong schema cũng cần đưa vào mô hình:

- Chỉ lấy dữ liệu cần thiết theo mục tiêu nghiệp vụ và quyền xử lý hợp lệ.
- Hạn chế sử dụng thông tin nhận dạng trực tiếp như họ tên, số điện thoại, địa chỉ nếu không cần.
- Bảo vệ khóa ánh xạ danh tính và quyền truy cập giữa các bảng; băm ID đơn thuần không bảo đảm dữ liệu đã ẩn danh hoàn toàn.
- Thiết lập quy định lưu giữ/xóa dữ liệu và xử lý các yêu cầu liên quan, đồng thời xem xét tác động lên dữ liệu huấn luyện, log và bản sao lưu.
- Phân tích nguy cơ thiếu đại diện hoặc sai số khác biệt giữa các nhóm khi thiết kế nhãn và chọn mẫu.

Những biện pháp này bổ sung cho kiểm tra PK/FK và mô hình dữ liệu; chúng không tự được đảm bảo bởi việc bảng có tên cột đẹp hoặc kiểu dữ liệu đúng.

## 12. Bài tập tự luyện

### Đề bài

**Bài 1 — Xác định grain.** Bạn dự đoán “mỗi phiếu hỗ trợ có bị chuyển cấp trong 48 giờ sau khi mở hay không”. Đơn vị quan sát và khóa nào phù hợp nếu mỗi phiếu chỉ được dự đoán một lần khi mở? Nếu dự đoán lặp mỗi 6 giờ, khóa nên đổi thế nào?

**Bài 2 — Đọc quan hệ bảng.** Một tài khoản có 3 sự kiện truy cập và 2 phiếu hỗ trợ. `LEFT JOIN` cả hai bảng con trực tiếp với `accounts` rồi `COUNT(event_id)`, `COUNT(ticket_id)` có thể cho kết quả gì? Nêu cách sửa không làm mất tài khoản không có sự kiện.

**Bài 3 — Thời gian sẵn có.** Một sự kiện truy cập xảy ra lúc 23:00 ngày 31/12/2025 UTC nhưng được ghi nhận 09:00 ngày 02/01/2026 UTC. Có được dùng làm đặc trưng khi dự đoán lúc 00:00 ngày 01/01/2026 UTC không? Vì sao?

**Bài 4 — Nhãn trưởng thành.** Bạn dự đoán sự kiện đóng tài khoản trong 30 ngày sau 01/01/2026. Tại ngày 10/01 chưa ghi nhận sự kiện đóng. Có được gán nhãn 0 không? Khi nào mới có cơ sở gán 0?

**Bài 5 — Tính tay bảng feature.** Dùng bộ dữ liệu ở phần 7. Cho biết `login_30d`, `tickets_30d` và `churn_30d` của tài khoản 101 và 102. Vì sao sự kiện đăng nhập ngày 31/12 của 101 không được tính?

**Bài 6 — Lỗi INNER JOIN.** Pipeline chỉ giữ tài khoản có ít nhất một phiếu hỗ trợ vì dùng `INNER JOIN`. Rủi ro nào xuất hiện khi huấn luyện mô hình cho **toàn bộ** tài khoản đang hoạt động? Bạn sẽ kiểm tra gì?

**Bài 7 — Ranh giới train/test.** Mỗi tài khoản có snapshot hằng tuần, nhãn nhìn trước 30 ngày. Vì sao chia ngẫu nhiên từng dòng có thể cho đánh giá quá lạc quan? Đề xuất một cách chia phù hợp nếu mục tiêu là dự đoán các tháng tương lai, và một cách nếu mục tiêu là dự đoán tài khoản hoàn toàn mới.

**Bài 8 — Schema từ nhiều nguồn.** Hai hệ nguồn cùng có cột `customer_id`, nhưng giá trị `101` ở nguồn A và nguồn B chỉ hai khách khác nhau. Vì sao `JOIN` trực tiếp theo `customer_id` sai? Cần bổ sung gì vào thiết kế?

**Bài 9 — Sửa dữ liệu hồi tố.** Tài khoản chuyển vùng từ Bắc sang Nam vào 10/01 nhưng hệ thống cập nhật thông tin trễ đến 12/01. Truy vấn snapshot 01/01 có được dùng vùng Nam vì bảng `accounts` hiện ghi Nam không? Cần loại lịch sử/điều kiện thời gian nào để chọn đúng?

### Gợi ý đối chiếu

1. Một dòng cho **một phiếu tại thời điểm mở**, khóa có thể là `ticket_id` nếu duy nhất toàn hệ thống. Khi dự đoán lặp, grain trở thành `(ticket_id, as_of_at)`.
2. Có thể tạo \(3\times2=6\) dòng, làm cả hai `COUNT` đều bằng 6. Tổng hợp sự kiện và phiếu riêng theo grain mong muốn, rồi `LEFT JOIN` kết quả vào bảng quan sát.
3. Không. Dù sự kiện xảy ra trước prediction time, hệ thống chỉ **biết** sự kiện sau thời điểm đó; dùng nó là rò rỉ dữ liệu.
4. Không. Tại 10/01 cửa sổ 30 ngày chưa kết thúc, dữ liệu là **chưa đủ thời gian quan sát**. Chỉ gán 0 khi hết cửa sổ và đã đủ độ trễ ghi nhận, nguồn nhãn có độ bao phủ cần thiết.
5. Tài khoản 101: **2 login, 1 ticket, nhãn 1**; tài khoản 102: **1 login, 0 ticket, nhãn 0**. Login 31/12 của 101 đến ngày 02/01 mới được ghi nhận, sau prediction time.
6. Có **thiên lệch chọn mẫu**: tài khoản không liên hệ hỗ trợ bị loại, nên dữ liệu huấn luyện không còn đại diện cho toàn bộ khách hàng cần dự đoán. Kiểm tra số tài khoản bị loại, tỷ lệ nhãn/đặc trưng theo nhóm và dùng bảng quan sát gốc cùng `LEFT JOIN` khi phù hợp.
7. Các snapshot của cùng tài khoản tương quan, nhãn 30 ngày của nhiều tuần có thể chồng lấn. Dự đoán tương lai: chia theo **mốc thời gian**, bảo đảm nhãn đã trưởng thành ở thời điểm huấn luyện và cân nhắc gap thích hợp. Dự đoán tài khoản mới: chia theo **`account_id`/nhóm thực thể**, không để cùng tài khoản ở cả hai phía.
8. Hai miền ID **không chung ngữ nghĩa**; nối trực tiếp có thể ghép sai danh tính và trộn nhãn/đặc trưng. Cần khóa có namespace nguồn hoặc bảng ánh xạ danh tính được kiểm định, có quy tắc xử lý xung đột.
9. Không. Vùng Nam là trạng thái sau 01/01. Cần bảng lịch sử phiên bản và điều kiện **hiệu lực tại snapshot**, kèm thời gian **hệ thống đã ghi nhận** khi muốn tái dựng thông tin biết ở thời điểm đó.

## Ghi nhớ

- **Grain của một dòng** phải phản ánh đúng đơn vị dự đoán. Với dự đoán lặp theo thời gian, khóa quan sát thường gồm **ID thực thể và thời điểm**.
- **PK/FK và các quan hệ 1–1, 1–N, N–M** quyết định cách ghép dữ liệu; nối nhiều bảng sự kiện trực tiếp có thể gây fan-out và làm sai cả đặc trưng lẫn nhãn.
- **Đặc trưng phải đúng thời điểm**: một sự kiện chỉ được sử dụng khi đã xảy ra **và đã sẵn có** trước hoặc tại thời điểm dự đoán; nhãn tương lai chỉ được thêm sau khi kỳ quan sát hoàn tất.
- **Bảng ML là kết quả tổng hợp có kiểm soát**, không phải phép `JOIN` mọi dữ liệu thành một bảng thật rộng. Cần kiểm tra khóa, mẫu số, giá trị thiếu, cửa sổ thời gian và sự trưởng thành của nhãn.
- **Thiết kế schema là một phần của chất lượng mô hình**: phân tích lỗi dữ liệu và tính khái quát hóa trước khi tăng độ phức tạp thuật toán.
