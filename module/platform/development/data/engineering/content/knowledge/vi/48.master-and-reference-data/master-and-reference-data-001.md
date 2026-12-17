# Xác định khóa nguồn và mã khách hàng chung khi một người có nhiều hồ sơ

## Mục tiêu của bài học

Trong một nền tảng dữ liệu, một người có thể xuất hiện ở CRM, cửa hàng trực tuyến và nhiều hệ thống khác. Bài toán không chỉ là loại bỏ các dòng giống nhau: cần biết hồ sơ nào thực sự thuộc cùng một người, giữ được nguồn gốc của từng dòng và có thể sửa một quyết định ghép sai mà không làm mất giao dịch.

Sau bài này, bạn có thể:

- Chọn khóa nhận diện hồ sơ trong từng hệ thống nguồn.
- Phân biệt mã khách hàng chung với mã xác minh, thông tin liên lạc và khóa kỹ thuật của kho dữ liệu.
- Thiết kế bảng ánh xạ hồ sơ nguồn sang khách hàng chung, bao gồm trạng thái chờ xác minh.
- Áp dụng quy tắc ghép, tách và chọn thuộc tính đại diện có thể giải thích được.
- Tìm giao dịch bị đổi chủ sở hữu, tính lại dữ liệu phụ thuộc và đối soát một lần sửa.
- Chạy lại cùng một quyết định mà không sinh thêm khách hàng hoặc lặp lịch sử thay đổi.

Đây là nền tảng của dữ liệu chủ trong hệ thống data engineering. Trong kho dữ liệu hay lakehouse, cùng một ánh xạ có thể được dùng bởi mô hình dbt, tác vụ Spark, báo cáo và các luồng xử lý theo lô hoặc thời gian thực. Vì vậy, một lỗi nhận diện cần được xử lý như thay đổi dữ liệu có kiểm soát, không phải một lệnh cập nhật tên đơn lẻ.

## 1. Ba câu hỏi nhận diện khác nhau

### 1.1. Đây là hồ sơ nào ở hệ thống nguồn?

Một khóa nguồn nên trả lời chính xác câu hỏi này:

> Dòng này thuộc hệ thống nào, với mã hồ sơ cục bộ nào?

Trong bài, khóa nguồn là cặp `(source, local_id)`. Ví dụ:

| source | local_id | Khóa nguồn |
|---|---|---|
| CRM | A1 | (CRM, A1) |
| SHOP | B8 | (SHOP, B8) |

Không dùng riêng `local_id` làm khóa liên hệ xuyên hệ thống. Hai hệ thống có thể cùng phát sinh mã `A1` mà không nói đến cùng một hồ sơ. Nếu nguồn còn có nhiều tenant hoặc tái sử dụng mã sau khi xóa hồ sơ, cần bổ sung tenant hay định danh phiên bản thích hợp vào phạm vi khóa. Đây phải là hợp đồng với nguồn, không phải suy đoán khi xây bảng đích.

Không cần nối chuỗi để lưu khóa: hai cột và một ràng buộc duy nhất thường rõ ràng hơn. Nếu phải tạo khóa băm trong lakehouse, cần chuẩn hóa cách mã hóa, xử lý giá trị rỗng và giữ lại hai cột gốc. Băm chỉ biểu diễn khóa, không chứng minh hai hồ sơ thuộc cùng một người.

### 1.2. Hồ sơ này thuộc người nào?

Mã khách hàng chung, chẳng hạn `C1`, là định danh ổn định do hệ thống dữ liệu chủ quản lý cho một thực thể khách hàng. Nhiều khóa nguồn có thể cùng ánh xạ về một mã này:

```text
(CRM, A1)  ─┐
           ├──> C1
(SHOP, B8) ─┘
```

Mã chung không nên được tính từ tên, số điện thoại hoặc vị trí của một dòng trong tệp. Các thuộc tính đó có thể thay đổi, dùng chung hoặc trùng nhau. Không đổi mã chung chỉ vì tên hiển thị đổi.

Mối quan hệ mong muốn ở một thời điểm là:

- Một hồ sơ nguồn có tối đa một khách hàng chung đang có hiệu lực.
- Một khách hàng chung có thể chứa nhiều hồ sơ nguồn.
- Một hồ sơ chưa đủ bằng chứng có thể chưa thuộc khách hàng chung nào.

Điều cuối cùng rất quan trọng: chưa xác định không có nghĩa là đã xác định một khách hàng mới.

### 1.3. Căn cứ nào cho quyết định đó?

`verified_id` là bằng chứng nhận diện trong tình huống học tập, không phải chính mã khách hàng chung. Bài này giả định các mã V1 và V2 đã được xác minh trong cùng một miền định danh và khác nhau tương ứng với hai người khác nhau.

Trong hệ thống thực tế, cần biết mã được tổ chức nào cấp, thuộc loại nào, còn hiệu lực không và có được tái cấp không. Hai chuỗi bằng nhau nhưng đến từ hai miền định danh khác nhau chưa đủ để kết luận cùng người. Có thể cần một bảng riêng với khóa `(identifier_type, issuer, identifier_value)`.

Ngược lại, `contact` và `display_name` là thuộc tính có ích cho tìm kiếm hoặc tạo ứng viên, nhưng không phải khóa chắc chắn:

- Gia đình có thể dùng chung số liên lạc.
- Hai người có thể cùng tên.
- Một người có thể dùng nhiều tên hoặc sửa tên.
- Một mã nguồn có thể có lịch sử cập nhật thuộc tính.

Tách rõ **khóa hồ sơ**, **mã thực thể chung** và **bằng chứng nhận diện** giúp tránh dùng một giá trị thuận tiện làm cả ba vai trò.

## 2. Bảng ánh xạ là cầu nối, không phải bảng xóa trùng

Một mô hình tối thiểu có các thành phần sau:

| Thành phần | Mức hạt của một dòng | Trách nhiệm |
|---|---|---|
| Hồ sơ nguồn | Một cặp source, local_id | Giữ dữ kiện và thời điểm cập nhật từ nguồn |
| Khách hàng chung | Một customer_id | Giữ định danh ổn định và thuộc tính đại diện |
| Ánh xạ nhận diện | Một khóa nguồn đang có hiệu lực | Trỏ tới customer_id hoặc ghi trạng thái chờ |
| Quyết định nhận diện | Một decision_id | Ghi căn cứ, quy tắc và nội dung quyết định |
| Lịch sử đổi ánh xạ | Một khóa nguồn trong một quyết định làm đổi chủ | Giữ mã trước và sau để truy ngược |
| Đơn hàng | Một order_id | Giữ khóa hồ sơ nguồn và các dữ kiện giao dịch |

Trong kho dữ liệu, khóa thay thế của một phiên bản dimension khách hàng có thể còn khác `customer_id`. Khi dùng dimension có lịch sử, cần phân biệt “người nào” với “phiên bản thuộc tính nào tại một thời điểm”. Không dùng khóa phiên bản để thay thế định danh thực thể.

### Những ràng buộc đáng có

1. Khóa chính của hồ sơ và ánh xạ là `(source, local_id)`.
2. Ánh xạ đã gán phải tham chiếu một khách hàng tồn tại.
3. Ánh xạ chờ không được chứa một mã khách hàng như thể đã xác minh.
4. Một đơn hàng phải giữ được khóa nguồn để có thể tra lại ánh xạ.
5. Mã quyết định phải duy nhất; phát lại cùng nội dung không được tạo thêm tác động.
6. Có thể tìm được các đơn bị ảnh hưởng trước khi phát hành kết quả sửa.

Không gộp tất cả hồ sơ chờ vào một khách hàng chủ tên “Unknown”. Có thể dùng một thành viên kỹ thuật “chưa xác định” trong báo cáo, nhưng thành viên đó không đại diện cho một người và không được trở thành bằng chứng để ghép hồ sơ.

## 3. Quy tắc nhận diện và quy tắc chọn tên là hai việc khác nhau

### 3.1. Ghép theo bằng chứng đủ mạnh

Với dữ liệu của bài, chính sách là:

- Cùng mã xác minh đã có: có thể tự động ánh xạ vào cùng khách hàng chung.
- Hai mã xác minh khác nhau: không ghép chỉ vì cùng thông tin liên lạc.
- Thiếu mã xác minh: đưa vào hàng chờ nếu không có bằng chứng khác được phép sử dụng.
- Mâu thuẫn ngoài chính sách: dừng quyết định tự động và chuyển người phụ trách dữ liệu xem xét.

Tên gần giống và số liên lạc chung không được phép “bắc cầu” vượt qua xung đột mã xác minh. Một thuật toán nhóm các dòng theo tính liên thông có thể ghép sai cả nhóm nếu coi mọi liên kết là mạnh như nhau.

### 3.2. Chọn thuộc tính đại diện sau khi đã xác định thành viên

Quy tắc chọn tên trong bài:

1. Ưu tiên tên từ CRM.
2. Nếu nhiều dòng có cùng mức tin cậy, chọn dòng có `updated_on` mới nhất.
3. Nếu vẫn hòa, cần một thứ tự ổn định để kết quả chạy lại không dao động.

Như vậy, tên mới hơn từ SHOP không tự động thắng tên từ CRM. Đây là quy tắc ưu tiên thuộc tính, không phải quy tắc chứng minh danh tính.

Nên lưu được tên thắng đến từ khóa nguồn nào và quy tắc nào đã chọn nó. Không ghi ngược tên đại diện lên dữ liệu thô của nguồn. Nếu mọi tên đều thiếu hoặc không hợp lệ, cần chính sách riêng; không bịa một tên để làm đủ dimension.

## 4. Sửa một lần ghép sai như thế nào?

Một quy trình an toàn có thể thực hiện theo các bước:

1. **Khoanh vùng và chụp trạng thái trước sửa.** Lưu tập hồ sơ, ánh xạ và đơn liên quan; đo số lượng, tổng tiền, trạng thái chờ.
2. **Lập quyết định tách có căn cứ.** Nêu mã nào được giữ, mã nào cần tạo, hồ sơ nào chuyển và hồ sơ nào vẫn chờ.
3. **Kiểm tra xung đột mã.** Không tái sử dụng một mã khách hàng đã thuộc thực thể khác.
4. **Áp dụng nguyên tử.** Ghi khách hàng mới, đổi ánh xạ, chọn lại thuộc tính và ghi nhật ký trong cùng giao dịch hoặc một cơ chế công bố nhất quán.
5. **Tìm dữ liệu phụ thuộc.** Xác định đơn nào đổi chủ; tính lại các dimension, fact được làm giàu và bảng tổng hợp bị ảnh hưởng.
6. **Đối soát và phát hành.** Chỉ phát hành khi các bất biến và kết quả mong đợi đều đạt.
7. **Thử phát lại.** Cùng `decision_id` và cùng nội dung phải không tạo thêm khách hàng hay lặp bản ghi lịch sử.

Trong một lakehouse, cập nhật nhiều bảng không phải lúc nào cũng có một giao dịch chung. Có thể cần ghi một phiên bản quyết định, dựng kết quả đích, kiểm tra rồi đổi phiên bản được phục vụ. Không để báo cáo nhìn thấy ánh xạ mới nhưng bảng tổng hợp vẫn theo ánh xạ cũ.

Nếu hệ thống hỗ trợ cả góc nhìn “đã biết vào thời điểm báo cáo” và “danh tính đã được sửa hiện nay”, phải tách hai cách truy vấn. Bài này dùng góc nhìn đã sửa: đơn cũ được tra theo ánh xạ nhận diện hiện tại. Việc sửa một nhận diện sai không mặc nhiên có nghĩa là một sự kiện đổi chủ thực tế vừa xảy ra tại ngày chạy tác vụ.

## 5. Bài thực hành: tách hai người bị ghép nhầm

### 5.1. Dữ liệu đầu vào

Các mã dưới đây là dữ liệu giả. `amount` là số tiền theo cùng một đơn vị của bộ dữ liệu; không cần đổi đơn vị.

Hồ sơ nguồn:

```csv
source,local_id,verified_id,contact,display_name,updated_on
CRM,A1,V1,P7,An,2026-01-03
SHOP,B8,V1,P7,An Nguyen,2026-01-10
CRM,A2,V2,P7,Binh,2026-01-04
SHOP,B9,,P7,Binh Tran,2026-01-11
```

Đơn hàng:

```csv
order_id,source,local_id,day,region_code,amount
O1,CRM,A1,2026-01-09,N,80
O2,SHOP,B8,2026-01-10,N,20
O3,CRM,A2,2026-01-11,N,50
O4,SHOP,B9,2026-01-11,N,10
```

Trước sửa, A1, B8 và A2 cùng thuộc C1 do một lần nạp cũ dùng số liên lạc gia đình làm tiêu chí ghép. B9 chưa gán. Tổng tiền theo ánh xạ cũ là C1 = 150 và chờ xác minh = 10.

### 5.2. Chính sách cần thực hiện

- Giữ các hồ sơ có V1 ở C1.
- Tách hồ sơ có V2 sang C2.
- B9 vẫn chờ vì chưa có mã xác minh. Tên “Binh Tran” và số liên lạc P7 chưa đủ để ghép vào C2.
- Chọn tên theo thứ tự CRM trước, mới nhất trong cùng độ tin cậy sau.
- Giữ mã vùng nguồn trên đơn. Với mã nguồn N, ngày trước 10/01/2026 dùng vùng chuẩn R1; từ đầu ngày 10/01/2026 dùng R2.
- Dùng `day` làm ngày nghiệp vụ của đơn, không dùng ngày chạy tác vụ để chọn vùng.

Trong bộ dữ liệu chỉ có ngày, nên mốc được biểu diễn bằng `DATE '2026-01-10'`. Nếu nguồn thực tế gửi timestamp, cần thống nhất múi giờ trước khi xác định ngày nghiệp vụ.

### 5.3. Sản phẩm cần nộp

1. Bảng ánh xạ trước và sau, có cả hai thành phần khóa nguồn.
2. Lý do tách và nguồn tên đại diện của C1, C2.
3. Hàng chờ xác minh, nêu rõ bằng chứng còn thiếu.
4. Truy vấn tìm các đơn có chủ sở hữu thay đổi.
5. Đối soát theo khách hàng, theo vùng và tổng thể.
6. Kết quả phát lại cùng quyết định: số khách hàng và lịch sử đổi chủ không tăng.

Hãy tự giải các mục trên trước khi đọc phần tự đối chiếu.

## 6. Tự đối chiếu kết quả

### 6.1. Ánh xạ trước và sau

| source | local_id | verified_id | Trước sửa | Sau sửa | Căn cứ |
|---|---|---|---|---|---|
| CRM | A1 | V1 | C1 | C1 | Giữ mã chung cho V1 |
| SHOP | B8 | V1 | C1 | C1 | Cùng mã xác minh V1 với A1 |
| CRM | A2 | V2 | C1 | C2 | V2 khác V1, tách khỏi lần ghép theo P7 |
| SHOP | B9 | thiếu | Chờ | Chờ | Không có mã xác minh, P7 không đủ mạnh |

C1 có tên đại diện **An**, lấy từ CRM/A1. C2 có tên đại diện **Binh**, lấy từ CRM/A2. Tên An Nguyen ở SHOP/B8 mới hơn nhưng không vượt thứ hạng tin cậy của CRM.

Hàng chờ chỉ có SHOP/B9. Có thể lưu lý do `MISSING_VERIFIED_ID` và ứng viên cần kiểm tra, nhưng không điền C2 vào cột khách hàng chính thức. Bằng chứng bổ sung cần được xác minh theo chính sách, không chỉ dựa vào tên hoặc số liên lạc.

### 6.2. Tác động lên đơn và vùng

| order_id | Chủ trước | Chủ sau | Mã vùng gốc | Ngày nghiệp vụ | Vùng chuẩn | amount |
|---|---|---|---|---|---|---:|
| O1 | C1 | C1 | N | 2026-01-09 | R1 | 80 |
| O2 | C1 | C1 | N | 2026-01-10 | R2 | 20 |
| O3 | C1 | C2 | N | 2026-01-11 | R2 | 50 |
| O4 | Chờ | Chờ | N | 2026-01-11 | R2 | 10 |

Chỉ **O3** đổi chủ, từ C1 sang C2. O4 tiếp tục được tính trong tổng nhưng nằm ở nhóm chờ xác minh.

Đối soát sau sửa:

| Chiều đối soát | Nhóm | Tổng amount |
|---|---|---:|
| Khách hàng | C1 | 100 |
| Khách hàng | C2 | 50 |
| Khách hàng | Chờ xác minh | 10 |
| Vùng chuẩn | R1 | 80 |
| Vùng chuẩn | R2 | 80 |
| Toàn bộ | 4 đơn duy nhất | 160 |

Sửa ánh xạ phân phối lại số tiền theo khách hàng, không tạo hoặc xóa đơn. Hai mốc O1 và O2 kiểm tra đúng biên chuyển vùng: O1 còn ở R1; O2 đã ở R2.

## 7. SQL minh họa có thể chạy trong một phiên PostgreSQL

Ví dụ dùng bảng tạm để không đụng tới dữ liệu nghiệp vụ. Phần khởi tạo chạy **một lần** trong một phiên mới. Để thử tính chạy lại an toàn, chỉ chạy lại khối áp dụng quyết định, không chạy lại phần khởi tạo. Đây là ví dụ logic, chưa phải gói triển khai cho môi trường nhiều tiến trình ghi đồng thời.

### 7.1. Khởi tạo hồ sơ, đơn và ánh xạ sai ban đầu

```sql
CREATE TEMP TABLE source_profile (
    source text NOT NULL,
    local_id text NOT NULL,
    verified_id text,
    contact text,
    display_name text NOT NULL,
    updated_on date NOT NULL,
    PRIMARY KEY (source, local_id)
);

INSERT INTO source_profile VALUES
('CRM',  'A1', 'V1', 'P7', 'An',         DATE '2026-01-03'),
('SHOP', 'B8', 'V1', 'P7', 'An Nguyen',  DATE '2026-01-10'),
('CRM',  'A2', 'V2', 'P7', 'Binh',       DATE '2026-01-04'),
('SHOP', 'B9', NULL, 'P7', 'Binh Tran',  DATE '2026-01-11');

CREATE TEMP TABLE source_order (
    order_id text PRIMARY KEY,
    source text NOT NULL,
    local_id text NOT NULL,
    day date NOT NULL,
    region_code text NOT NULL,
    amount numeric(12, 2) NOT NULL,
    FOREIGN KEY (source, local_id)
        REFERENCES source_profile (source, local_id)
);

INSERT INTO source_order VALUES
('O1', 'CRM',  'A1', DATE '2026-01-09', 'N', 80),
('O2', 'SHOP', 'B8', DATE '2026-01-10', 'N', 20),
('O3', 'CRM',  'A2', DATE '2026-01-11', 'N', 50),
('O4', 'SHOP', 'B9', DATE '2026-01-11', 'N', 10);

CREATE TEMP TABLE customer_master (
    customer_id text PRIMARY KEY,
    anchor_verified_id text NOT NULL UNIQUE,
    display_name text NOT NULL
);

-- C1 được giữ cho V1 theo quyết định của bài.
INSERT INTO customer_master VALUES ('C1', 'V1', 'An');

CREATE TEMP TABLE identity_assignment (
    source text NOT NULL,
    local_id text NOT NULL,
    customer_id text REFERENCES customer_master (customer_id),
    resolution_state text NOT NULL,
    decision_id text NOT NULL,
    PRIMARY KEY (source, local_id),
    FOREIGN KEY (source, local_id)
        REFERENCES source_profile (source, local_id),
    CHECK (
        (resolution_state = 'ASSIGNED' AND customer_id IS NOT NULL)
        OR
        (resolution_state = 'PENDING' AND customer_id IS NULL)
    )
);

INSERT INTO identity_assignment VALUES
('CRM',  'A1', 'C1', 'ASSIGNED', 'D_OLD_LOAD'),
('SHOP', 'B8', 'C1', 'ASSIGNED', 'D_OLD_LOAD'),
('CRM',  'A2', 'C1', 'ASSIGNED', 'D_OLD_LOAD'),
('SHOP', 'B9', NULL, 'PENDING',  'D_PENDING');

CREATE TEMP TABLE assignment_before AS
SELECT * FROM identity_assignment;

CREATE TEMP TABLE identity_decision (
    decision_id text PRIMARY KEY,
    payload text NOT NULL
);

CREATE TEMP TABLE assignment_change (
    decision_id text NOT NULL,
    source text NOT NULL,
    local_id text NOT NULL,
    old_customer_id text,
    new_customer_id text,
    PRIMARY KEY (decision_id, source, local_id)
);
```

`anchor_verified_id` chỉ là cách rút gọn phù hợp với giả định V1/V2 của bài. Nếu một người có nhiều loại mã xác minh, không ép tất cả vào một cột “mã duy nhất”; hãy tách bảng bằng chứng và quy định cách xử lý xung đột.

### 7.2. Áp dụng quyết định tách có mã ổn định

Khối này dùng một mã quyết định cố định và nội dung cố định. Nếu cùng mã xuất hiện với nội dung khác, nó báo lỗi thay vì coi đó là lần phát lại hợp lệ.

```sql
BEGIN;

DO $$
DECLARE
    d_id constant text := 'D_SPLIT_V1_V2';
    d_payload constant text :=
        'keep:V1=C1;move:V2=C2;pending:SHOP/B9;name:CRM_then_latest';
BEGIN
    IF EXISTS (
        SELECT 1 FROM identity_decision
        WHERE decision_id = d_id AND payload <> d_payload
    ) THEN
        RAISE EXCEPTION 'Decision id reused with a different payload';
    END IF;

    IF EXISTS (
        SELECT 1 FROM identity_decision WHERE decision_id = d_id
    ) THEN
        RAISE NOTICE 'Decision already applied; no changes';
        RETURN;
    END IF;

    IF NOT EXISTS (
        SELECT 1 FROM customer_master
        WHERE customer_id = 'C1' AND anchor_verified_id = 'V1'
    ) THEN
        RAISE EXCEPTION 'C1 is not anchored to V1';
    END IF;

    IF EXISTS (
        SELECT 1 FROM customer_master
        WHERE (customer_id = 'C2' AND anchor_verified_id <> 'V2')
           OR (anchor_verified_id = 'V2' AND customer_id <> 'C2')
    ) THEN
        RAISE EXCEPTION 'C2 or V2 conflicts with an existing identity';
    END IF;

    INSERT INTO customer_master VALUES ('C2', 'V2', 'Binh')
    ON CONFLICT (customer_id) DO NOTHING;

    -- Chỉ ghi lịch sử khi chủ sở hữu thật sự thay đổi.
    INSERT INTO assignment_change
        (decision_id, source, local_id,
         old_customer_id, new_customer_id)
    SELECT d_id, a.source, a.local_id, a.customer_id,
           CASE p.verified_id WHEN 'V1' THEN 'C1' ELSE 'C2' END
    FROM identity_assignment a
    JOIN source_profile p USING (source, local_id)
    WHERE p.verified_id IN ('V1', 'V2')
      AND a.customer_id IS DISTINCT FROM
          CASE p.verified_id WHEN 'V1' THEN 'C1' ELSE 'C2' END;

    UPDATE identity_assignment a
    SET customer_id =
            CASE p.verified_id WHEN 'V1' THEN 'C1' ELSE 'C2' END,
        resolution_state = 'ASSIGNED',
        decision_id = d_id
    FROM source_profile p
    WHERE a.source = p.source AND a.local_id = p.local_id
      AND p.verified_id IN ('V1', 'V2');

    -- B9 không thuộc tập tự động ghép và vẫn PENDING.
    -- Chọn tên sau khi đã sửa thành viên của từng khách hàng.
    WITH ranked_names AS (
        SELECT a.customer_id, p.display_name,
               row_number() OVER (
                   PARTITION BY a.customer_id
                   ORDER BY
                       CASE WHEN p.source = 'CRM' THEN 0 ELSE 1 END,
                       p.updated_on DESC,
                       p.source,
                       p.local_id
               ) AS rn
        FROM identity_assignment a
        JOIN source_profile p USING (source, local_id)
        WHERE a.resolution_state = 'ASSIGNED'
          AND a.customer_id IN ('C1', 'C2')
    )
    UPDATE customer_master c
    SET display_name = r.display_name
    FROM ranked_names r
    WHERE c.customer_id = r.customer_id AND r.rn = 1;

    INSERT INTO identity_decision VALUES (d_id, d_payload);
END $$;

COMMIT;
```

Nếu một câu lệnh lỗi, cần `ROLLBACK` giao dịch đang lỗi trước khi thử lại sau khi xử lý nguyên nhân. Không đánh dấu quyết định thành công bên ngoài giao dịch trong khi ánh xạ chưa được ghi đủ.

Ví dụ chỉ cho phép một bên áp dụng quyết định trong phiên thực hành. Ở môi trường nhiều tác vụ ghi, phải thêm cơ chế khóa hoặc tranh quyền ghi theo `decision_id`, cùng xử lý xung đột và thử lại giao dịch. Một lần kiểm tra “chưa tồn tại” riêng lẻ không đủ chống hai tiến trình chạy đồng thời.

### 7.3. Tìm đơn đổi chủ bằng khóa nguồn

```sql
SELECT o.order_id, o.source, o.local_id,
       b.customer_id AS old_customer_id,
       a.customer_id AS new_customer_id,
       o.amount
FROM source_order o
JOIN assignment_before b USING (source, local_id)
JOIN identity_assignment a USING (source, local_id)
WHERE b.customer_id IS DISTINCT FROM a.customer_id
ORDER BY o.order_id;
```

Kết quả có đúng một dòng: O3, CRM/A2, C1 → C2, amount = 50. Dùng `IS DISTINCT FROM` thay cho `<>` để vẫn nhận ra các trường hợp chuyển từ NULL sang có mã hoặc ngược lại. Trong bài này O4 không đổi vì cả trước và sau đều NULL.

Có thể truy trực tiếp nhật ký theo `decision_id` rồi nối với đơn để xác định phạm vi tính lại trong một pipeline, thay vì so sánh toàn bộ dữ liệu sau mỗi lần chạy.

### 7.4. Chuẩn hóa vùng nhưng giữ nguyên mã gốc

Khác với mã khách hàng chung, R1/R2 là dữ liệu tham chiếu: chuyển một mã nguồn thành mã chuẩn theo khoảng hiệu lực.

```sql
CREATE TEMP TABLE region_reference (
    source_region_code text NOT NULL,
    canonical_region_code text NOT NULL,
    valid_from date,
    valid_to date
);

-- NULL ở đầu/cuối biểu diễn khoảng không có cận đó.
-- Các khoảng là [valid_from, valid_to).
INSERT INTO region_reference VALUES
('N', 'R1', NULL,              DATE '2026-01-10'),
('N', 'R2', DATE '2026-01-10', NULL);

CREATE TEMP VIEW resolved_order AS
SELECT o.order_id, o.source, o.local_id, o.day, o.amount,
       o.region_code AS source_region_code,
       r.canonical_region_code,
       a.customer_id, a.resolution_state
FROM source_order o
JOIN identity_assignment a USING (source, local_id)
LEFT JOIN region_reference r
  ON r.source_region_code = o.region_code
 AND (r.valid_from IS NULL OR o.day >= r.valid_from)
 AND (r.valid_to IS NULL OR o.day < r.valid_to);
```

Với dữ liệu nhiều hệ thống, khóa tra vùng còn cần mã hệ thống nguồn hoặc miền mã tương ứng. Ví dụ chỉ có một quy ước mã N nên dùng một cột mã nguồn là đủ.

Bảng vùng không được có hai khoảng chồng lấn cho cùng một mã nguồn. Nếu chồng lấn, phép nối có thể nhân đôi đơn và làm tăng tổng tiền. Nếu thiếu khoảng, vùng chuẩn sẽ rỗng; cần phát hiện thay vì tự gán tùy ý.

### 7.5. Đối soát kết quả và hàng chờ

```sql
-- Trước sửa: C1 = 150, CHO_XAC_MINH = 10.
SELECT coalesce(b.customer_id, 'CHO_XAC_MINH') AS customer_group,
       sum(o.amount) AS total_amount
FROM source_order o
JOIN assignment_before b USING (source, local_id)
GROUP BY b.customer_id
ORDER BY customer_group;

-- Sau sửa: C1 = 100, C2 = 50, CHO_XAC_MINH = 10.
SELECT coalesce(customer_id, 'CHO_XAC_MINH') AS customer_group,
       sum(amount) AS total_amount
FROM resolved_order
GROUP BY customer_id
ORDER BY customer_group;

-- Vùng: R1 = 80, R2 = 80.
SELECT canonical_region_code, sum(amount) AS total_amount
FROM resolved_order
GROUP BY canonical_region_code
ORDER BY canonical_region_code;

-- Tổng: 4 dòng, 4 mã đơn duy nhất, 160 tiền, 0 vùng thiếu.
SELECT count(*) AS row_count,
       count(DISTINCT order_id) AS distinct_order_count,
       sum(amount) AS total_amount,
       count(*) FILTER (
           WHERE canonical_region_code IS NULL
       ) AS missing_region_count
FROM resolved_order;

-- Hàng chờ: SHOP/B9, thiếu mã xác minh, tiền đang chờ = 10.
SELECT p.source, p.local_id, p.verified_id, p.contact,
       p.display_name,
       'MISSING_VERIFIED_ID' AS review_reason,
       coalesce(sum(o.amount), 0) AS pending_amount
FROM source_profile p
JOIN identity_assignment a USING (source, local_id)
LEFT JOIN source_order o USING (source, local_id)
WHERE a.resolution_state = 'PENDING'
GROUP BY p.source, p.local_id, p.verified_id, p.contact, p.display_name;

-- Xem cả nguồn và đích để kiểm tra biên ngày.
SELECT order_id, day, source_region_code, canonical_region_code
FROM resolved_order
WHERE order_id IN ('O1', 'O2')
ORDER BY order_id;

-- Sau lần áp dụng đầu tiên và sau lần phát lại:
-- customer_count = 2, decision_count = 1, changed_mapping_count = 1.
SELECT
    (SELECT count(*) FROM customer_master) AS customer_count,
    (SELECT count(*) FROM identity_decision) AS decision_count,
    (SELECT count(*) FROM assignment_change) AS changed_mapping_count;
```

Phát lại toàn bộ khối ở mục 7.2 rồi chạy lại các truy vấn kiểm tra. Kết quả phải giữ nguyên; thông báo “Decision already applied” không thay thế việc đối soát số liệu. Trong hệ thống thật, mã quyết định còn cần đi kèm phiên bản quy tắc, bằng chứng và người hoặc tác vụ phê duyệt. Nội dung đã áp dụng phải bất biến; muốn sửa tiếp thì tạo quyết định mới có liên hệ tới quyết định cũ.

## 8. Đưa logic vào pipeline kho dữ liệu hoặc lakehouse

Có thể tổ chức các tầng dữ liệu như sau:

```text
Hồ sơ và đơn thô, giữ khóa nguồn
            │
            ▼
Chuẩn hóa kiểu và kiểm tra khóa
            │
            ├──> Hàng chờ nhận diện
            ▼
Ánh xạ khách hàng + lịch sử quyết định
            │
            ▼
Đơn làm giàu theo khách hàng và vùng hiệu lực
            │
            ▼
Tổng hợp, đối soát, công bố cho báo cáo
```

Các điểm cần thực hiện khi vận hành:

- **dbt:** kiểm thử duy nhất và không rỗng cho khóa nguồn, quan hệ ánh xạ tới khách hàng, trạng thái chờ hợp lệ, tính duy nhất của đơn sau phép nối. Đối soát tổng tiền và tập thay đổi bằng kiểm thử riêng của bài toán.
- **Spark:** phân biệt phép nối với bảng ánh xạ hiện tại và phép nối theo lịch sử hiệu lực. Phát hiện nhiều ánh xạ phù hợp trước khi nối dữ liệu lớn; không dùng việc loại trùng tùy tiện để che lỗi nhân dòng.
- **Điều phối:** chỉ cho tác vụ tổng hợp dùng phiên bản ánh xạ đã kiểm tra. Thất bại ở bước đối soát phải chặn công bố, không chỉ phát cảnh báo rồi tiếp tục.
- **Tính lại dữ liệu:** nếu fact đã vật lý hóa customer_id, cần cập nhật hoặc dựng lại phần bị ảnh hưởng. Chỉ sửa bảng khách hàng sẽ không sửa được C1 = 150 đang nằm sẵn trong bảng tổng hợp.
- **Luồng thời gian thực:** một sửa ánh xạ có thể ảnh hưởng cả sự kiện đã xử lý trước đây. Cần phát sự kiện sửa hoặc tái xử lý tập liên quan, không chỉ chờ các đơn mới.
- **Nguồn gốc dữ liệu:** giữ đường đi từ order_id → (source, local_id) → ánh xạ → decision_id → bằng chứng. Với tên đại diện, giữ cả khóa hồ sơ đã cung cấp tên.
- **Bảo vệ dữ liệu:** giới hạn quyền truy cập bằng chứng xác minh và thông tin liên lạc; không sao chép chúng không cần thiết vào log hay mọi bảng báo cáo.

Trong ca này, đơn đổi chủ là O3, nhưng việc chuẩn hóa vùng R1/R2 được kiểm tra cho cả bốn đơn. Phạm vi dữ liệu bị ảnh hưởng phụ thuộc loại thay đổi, không phải mọi thay đổi đều có cùng tập bản ghi.

## 9. Những lỗi dễ mắc

| Lỗi | Hậu quả | Cách tránh |
|---|---|---|
| Dùng P7 làm khóa khách hàng | Ghép hai người trong gia đình | Dùng làm thuộc tính liên lạc hoặc tín hiệu ứng viên, không tự động ghép |
| Dùng riêng local_id | Đụng mã giữa các hệ thống | Giữ source cùng local_id trong mọi phép nối |
| Ghép B9 theo tên gần giống | Biến suy đoán thành danh tính chính thức | Giữ hàng chờ và yêu cầu bằng chứng được phép |
| Chọn tên mới nhất toàn cục | An Nguyen thắng dù CRM được ưu tiên | Xếp độ tin cậy trước thời gian cập nhật |
| Phát sinh mã mới mỗi lần chạy | Một V2 có nhiều khách hàng | Ràng buộc nhận diện, mã quyết định ổn định và xử lý phát lại |
| Xóa A2 khỏi C1 nhưng không ghi lịch sử | Không giải thích được O3 đổi chủ | Lưu ánh xạ trước/sau và lý do tách |
| Ghi đè N bằng R1/R2 | Mất mã gốc để truy ngược | Giữ mã nguồn và thêm mã chuẩn |
| Lọc bỏ hồ sơ chờ khỏi báo cáo tổng | Tổng giảm từ 160 xuống 150 | Có nhóm chờ riêng và luôn đối soát tổng |
| Chỉ kiểm tra tổng 160 | Không thấy tiền vẫn ở nhầm C1 | Kiểm tra cả phân bổ C1/C2/chờ và các đơn đổi chủ |

## 10. Checklist hoàn thành

- [ ] Khóa nguồn chứa đủ phạm vi định danh của hệ thống phát sinh.
- [ ] Mã khách hàng chung không phụ thuộc tên hoặc số liên lạc có thể đổi.
- [ ] Quy tắc ghép và quy tắc chọn thuộc tính được tách riêng.
- [ ] A1 và B8 ở C1; A2 ở C2; B9 vẫn chờ.
- [ ] C1 tên An từ CRM/A1; C2 tên Binh từ CRM/A2.
- [ ] Truy vấn đổi chủ trả về đúng O3, C1 → C2.
- [ ] O1 thuộc R1, O2 thuộc R2, mã vùng gốc N còn nguyên.
- [ ] C1 = 100, C2 = 50, chờ = 10; R1 = 80 và R2 = 80.
- [ ] Tổng vẫn 160 và bốn mã đơn vẫn duy nhất.
- [ ] Chạy lại cùng quyết định không tăng số khách hàng hoặc lịch sử đổi chủ.
- [ ] Các bảng phụ thuộc đã được tính lại và công bố nhất quán.

Điểm cốt lõi: **khóa nguồn cho biết hồ sơ đến từ đâu; mã khách hàng chung cho biết hồ sơ thuộc thực thể nào; bằng chứng và lịch sử quyết định giải thích vì sao hai điều đó được nối với nhau**.
