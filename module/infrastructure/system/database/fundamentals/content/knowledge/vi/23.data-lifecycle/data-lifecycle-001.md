# Dữ liệu hiện tại, dữ liệu lịch sử và dữ liệu dẫn xuất

Một hệ thống bán hàng cần biết đơn hàng đang ở trạng thái nào, đơn hàng đã trải qua những thay đổi gì và doanh thu theo tháng là bao nhiêu. Ba câu hỏi này thường cần ba cách biểu diễn dữ liệu khác nhau:

- **Dữ liệu hiện tại (current data)** mô tả trạng thái được xem là mới nhất của một đối tượng tại thời điểm truy vấn.
- **Dữ liệu lịch sử (historical data)** lưu lại trạng thái hoặc sự kiện trong quá khứ để có thể giải thích điều gì đã xảy ra và khi nào.
- **Dữ liệu dẫn xuất (derived data)** được tính hoặc tạo ra từ dữ liệu nguồn, ví dụ tổng doanh thu, số đơn theo ngày, chỉ mục tìm kiếm hoặc cache.

Nếu chỉ lưu trạng thái hiện tại, hệ thống khó trả lời câu hỏi “đơn hàng đã đổi từ PENDING sang PAID khi nào?”. Nếu chỉ lưu mọi sự kiện mà không có cách truy vấn trạng thái mới nhất, ứng dụng có thể phải tính lại quá nhiều. Nếu tạo bảng tổng hợp nhưng không theo dõi nguồn và thời điểm cập nhật, người dùng có thể hiểu nhầm số liệu cũ là số liệu mới nhất.

Bài học này thuộc chương **Vòng đời dữ liệu** của học phần **DATABASE_FUNDAMENTALS**. Trong phạm vi học phần xây dựng nền tảng về hệ quản trị cơ sở dữ liệu, mô hình quan hệ và phi quan hệ, cấu trúc bảng, khóa, ràng buộc, chuẩn hóa, SQL, giao dịch, truy cập đồng thời, chỉ mục và kho dữ liệu, bài học cho thấy dữ liệu thay đổi và được sử dụng như thế nào qua thời gian. Nội dung giải thích vai trò, cách thiết kế, truy vấn, cập nhật và quản lý ba nhóm dữ liệu trong hệ thống quan hệ, đồng thời chỉ ra cách chúng liên hệ với kho dữ liệu và ứng dụng. Ví dụ SQL tập trung vào PostgreSQL; các hệ quản trị khác có thể có cú pháp và cơ chế lưu lịch sử khác.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt dữ liệu hiện tại, dữ liệu lịch sử, sự kiện và dữ liệu dẫn xuất.
2. Xác định nguồn dữ liệu chuẩn (source of truth) cho từng loại thông tin.
3. Chọn giữa lưu trạng thái hiện tại, lịch sử thay đổi, nhật ký sự kiện và snapshot.
4. Phân biệt thời gian hiệu lực trong nghiệp vụ (valid time) với thời điểm hệ thống ghi nhận (transaction/recorded time).
5. Thiết kế bảng lịch sử theo khoảng thời gian và truy vấn trạng thái tại một thời điểm.
6. Giải thích mô hình lưu lịch sử kiểu SCD Type 1 và Type 2 trong kho dữ liệu.
7. Nhận diện view, materialized view, bảng tổng hợp, cache và projection là các dạng dữ liệu dẫn xuất.
8. Đánh giá freshness, consistency, lineage và chi phí làm mới dữ liệu dẫn xuất.
9. Chọn chiến lược tính lại, cập nhật đồng bộ hoặc cập nhật bất đồng bộ phù hợp.
10. Thiết kế quy trình lưu trữ, lưu giữ, xóa và kiểm tra dữ liệu theo vòng đời.

## 2. Ba nhóm dữ liệu và câu hỏi chúng trả lời

### 2.1. Dữ liệu hiện tại: trạng thái mới nhất

Dữ liệu hiện tại mô tả giá trị đang có hiệu lực theo cách nhìn của ứng dụng. Ví dụ:

- Đơn hàng 100 đang ở trạng thái PAID.
- Tài khoản khách hàng đang có địa chỉ email mới nhất.
- Sản phẩm đang được bán với giá hiện tại.
- Tài khoản ngân hàng có số dư được ghi nhận hiện thời.

Một bảng current thường giữ một hàng cho mỗi thực thể hoặc khóa nghiệp vụ. Khi thông tin thay đổi, hàng hiện tại được cập nhật.

~~~sql
CREATE TABLE customers_current (
    customer_id BIGINT PRIMARY KEY,
    full_name TEXT NOT NULL,
    email TEXT NOT NULL,
    status TEXT NOT NULL,
    version BIGINT NOT NULL DEFAULT 1,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp()
);
~~~

Bảng này thuận tiện cho thao tác ứng dụng: tìm khách hàng, hiển thị hồ sơ, kiểm tra trạng thái. Tuy nhiên, nếu UPDATE ghi đè email cũ thì chỉ bảng này không thể cho biết email trước đó là gì.

### 2.2. Dữ liệu lịch sử: điều gì đã xảy ra trong quá khứ?

Dữ liệu lịch sử giữ thông tin cũ hoặc ghi lại những thay đổi theo thời gian. Nó phục vụ:

- Kiểm toán và truy vết thay đổi.
- Báo cáo “as of” tại một thời điểm trong quá khứ.
- Điều tra sự cố hoặc tranh chấp nghiệp vụ.
- Phân tích xu hướng và hành vi.
- Khôi phục trạng thái hoặc tái dựng dữ liệu khi cần.

Ví dụ, lịch sử trạng thái đơn hàng có thể ghi:

| order_id | status | changed_at | changed_by |
|---:|---|---|---|
| 100 | PENDING | 2026-12-01 09:00 | checkout_api |
| 100 | CONFIRMED | 2026-12-01 09:02 | payment_worker |
| 100 | PAID | 2026-12-01 09:03 | payment_worker |
| 100 | SHIPPED | 2026-12-02 14:10 | warehouse_app |

Đây là lịch sử chuyển trạng thái dạng sự kiện. Nó khác với bảng hiện tại chỉ lưu SHIPPED.

### 2.3. Dữ liệu dẫn xuất: kết quả được tính từ dữ liệu khác

Dữ liệu dẫn xuất được tạo từ một hoặc nhiều nguồn:

- Tổng tiền đơn hàng từ chi tiết đơn hàng.
- Số đơn theo ngày từ bảng orders.
- Điểm xếp hạng khách hàng từ doanh thu và tần suất mua.
- Search index từ tên, mô tả sản phẩm.
- Cache kết quả truy vấn hoặc cấu hình.
- Feature phục vụ mô hình phân tích từ nhiều bảng.

Dữ liệu dẫn xuất có thể được tính ngay khi truy vấn, lưu sẵn trong bảng/materialized view, hoặc lưu ngoài database như cache/search engine/data warehouse.

### 2.4. Bảng so sánh

| Đặc điểm | Hiện tại | Lịch sử | Dẫn xuất |
|---|---|---|---|
| Câu hỏi chính | Bây giờ trạng thái là gì? | Trước đây trạng thái/sự kiện ra sao? | Tính toán từ nguồn cho kết quả gì? |
| Cách cập nhật | Thường UPDATE/UPSERT | Thường append hoặc đóng khoảng hiệu lực | Refresh, recompute hoặc incremental update |
| Ví dụ | customers_current | customer_history | customer_order_summary |
| Nguồn chân lý | Thường là nguồn nghiệp vụ hiện hành | Nguồn truy vết theo chính sách | Thường phụ thuộc nguồn khác |
| Rủi ro chính | Ghi đè, mất lịch sử, lost update | Thiếu sự kiện, sai thời gian, sửa/xóa ngoài ý muốn | Stale data, lệch nguồn, sai công thức |

Một hệ thống có thể dùng cả ba. Chúng không phải ba bản sao tương đương: mỗi nhóm phục vụ một câu hỏi và có quy tắc cập nhật riêng.

## 3. Source of truth và trách nhiệm dữ liệu

### 3.1. Nguồn dữ liệu chuẩn

**Source of truth** là nơi được chỉ định làm nguồn chuẩn cho một sự kiện hoặc thuộc tính nghiệp vụ. Ví dụ:

- Dịch vụ đơn hàng là nguồn chuẩn cho trạng thái đơn.
- Dịch vụ thanh toán là nguồn chuẩn cho kết quả giao dịch thanh toán.
- Hệ thống danh tính là nguồn chuẩn cho danh tính người dùng.
- Bảng giao dịch sổ cái là nguồn chuẩn cho biến động số dư; số dư hiện tại có thể là số dư được tính hoặc lưu tăng tốc từ sổ cái.

Không phải mọi bảng có cùng một cột đều có quyền quyết định giá trị chuẩn. Nếu hai hệ thống đều tự cập nhật “trạng thái thanh toán”, chúng có thể mâu thuẫn mà không có quy tắc phân xử.

### 3.2. Phân biệt bản ghi chuẩn và bản sao phục vụ đọc

Một ứng dụng có thể sao chép dữ liệu từ dịch vụ nguồn sang:

- Read replica.
- Bảng projection phục vụ màn hình.
- Materialized view.
- Search engine.
- Data warehouse.

Những bản sao này có thể được tối ưu cho truy vấn nhưng không mặc nhiên trở thành nguồn chuẩn. Khi có sai lệch, cần biết dữ liệu nào phải được đối chiếu và xây dựng lại từ đâu.

### 3.3. Data ownership và lineage

Với mỗi dữ liệu quan trọng, nên ghi nhận:

- Chủ sở hữu nghiệp vụ và nhóm chịu trách nhiệm kỹ thuật.
- Hệ thống/bảng nguồn.
- Quy tắc biến đổi và phiên bản logic tính toán.
- Hệ thống nhận dữ liệu và mục đích sử dụng.
- Tần suất đồng bộ, watermark hoặc thời điểm cập nhật cuối.
- Chính sách lưu giữ, phân loại nhạy cảm và xóa dữ liệu.

**Data lineage** mô tả đường đi của dữ liệu từ nguồn qua các bước biến đổi tới bảng dẫn xuất hoặc báo cáo. Lineage giúp điều tra số liệu sai, đánh giá tác động khi đổi schema và tái tạo kết quả.

## 4. Dữ liệu lịch sử: các cách lưu khác nhau

### 4.1. Nhật ký sự kiện (event log)

Event log lưu từng sự kiện đã xảy ra, thường theo kiểu append-only:

~~~sql
CREATE TABLE order_events (
    event_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    order_id BIGINT NOT NULL,
    aggregate_version BIGINT NOT NULL,
    event_type TEXT NOT NULL,
    event_at TIMESTAMPTZ NOT NULL,
    recorded_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    actor TEXT,
    details JSONB,
    UNIQUE (order_id, aggregate_version)
);
~~~

Ví dụ event:

~~~sql
INSERT INTO order_events
    (order_id, aggregate_version, event_type, event_at, actor, details)
VALUES
    (100, 3, 'STATUS_CHANGED', clock_timestamp(),
     'payment_worker',
     '{"from":"CONFIRMED","to":"PAID"}'::jsonb);
~~~

Event log trả lời câu hỏi “đã xảy ra sự kiện nào?”. Một event nên mô tả sự kiện đã xảy ra, có định danh ổn định và thông tin đủ để giải thích hoặc xử lý lại theo mục đích đã định.

aggregate_version cho biết thứ tự phiên bản trong một order; không nên chỉ sắp xếp event theo event_at vì hai sự kiện có thể cùng timestamp hoặc đến hệ thống không theo thứ tự nghiệp vụ. event_at là thời điểm sự kiện có hiệu lực/xảy ra theo nguồn; recorded_at là lúc database ghi nhận. Với event log cần tính toàn vẹn cao, hạn chế quyền UPDATE/DELETE và quản lý retention bằng quy trình riêng.

Không nên lưu mọi thứ vào một cột JSONB mà không có schema hoặc quy ước version. Các thuộc tính cần truy vấn, ràng buộc hoặc liên kết thường xuyên nên có cột quan hệ phù hợp.

### 4.2. Bảng audit thay đổi

Audit log thường ghi nhận ai thay đổi đối tượng nào, vào lúc nào, thay đổi gì và qua đường truy cập nào. Nó có thể lưu:

- Giá trị trước và sau.
- Actor/service identity.
- Thời điểm ghi nhận.
- Lý do hoặc mã request.
- Nguồn thao tác.

Audit phục vụ trách nhiệm giải trình và điều tra. Không phải audit log nào cũng là event sourcing: audit có thể chỉ là bằng chứng thay đổi, không đủ thông tin để dựng lại trạng thái nghiệp vụ.

### 4.3. Snapshot lịch sử

Snapshot ghi lại trạng thái của đối tượng tại các mốc thời gian. Ví dụ chụp số dư tài khoản vào cuối ngày hoặc trạng thái tồn kho mỗi giờ.

Ưu điểm:

- Truy vấn trạng thái tại các mốc có thể nhanh.
- Không cần phát lại toàn bộ event từ đầu.
- Phù hợp báo cáo theo kỳ hoặc đối soát.

Giới hạn:

- Không thể biết chính xác mọi thay đổi xảy ra giữa hai snapshot.
- Tần suất snapshot quyết định độ chi tiết và dung lượng.
- Nếu snapshot sai, cần nguồn để xác minh hoặc tái tạo.

Snapshot không thay thế event log nếu nghiệp vụ cần đầy đủ từng lần thay đổi.

### 4.4. Lịch sử theo khoảng hiệu lực (validity interval)

Một cách phổ biến là lưu mỗi phiên bản dữ liệu cùng khoảng thời gian nó có hiệu lực:

- valid_from: thời điểm bắt đầu hiệu lực.
- valid_to: thời điểm kết thúc hiệu lực.
- Hàng hiện hành có valid_to NULL hoặc một quy ước “vô hạn”.

Khoảng nửa mở [valid_from, valid_to) giúp một thời điểm chuyển tiếp chỉ thuộc về đúng một phiên bản: phiên bản cũ kết thúc tại T, phiên bản mới bắt đầu tại T.

~~~sql
CREATE TABLE customer_history (
    history_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    full_name TEXT NOT NULL,
    email TEXT NOT NULL,
    status TEXT NOT NULL,
    valid_from TIMESTAMPTZ NOT NULL,
    valid_to TIMESTAMPTZ,
    recorded_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    change_reason TEXT,
    CHECK (valid_to IS NULL OR valid_to > valid_from)
);
~~~

Trong mô hình lưu mọi phiên bản ở một bảng, hàng hiện hành có valid_to NULL theo quy ước này. Trong ví dụ tiếp theo, current và history tách thành hai bảng: customer_history chỉ nhận phiên bản đã kết thúc, còn customers_current giữ phiên bản đang hiệu lực. Cần bảo đảm transaction chuyển phiên bản không tạo khoảng trống hoặc chồng lấn.

Ràng buộc CHECK ở trên chỉ bảo đảm mỗi khoảng có độ dài dương; nó không tự ngăn hai phiên bản của cùng customer_id bị chồng lấn. Khi tất cả phiên bản nằm trong một bảng, có thể cân nhắc exclusion constraint trên customer_id và range thời gian (PostgreSQL cần kiểu operator class phù hợp, thường qua extension btree_gist). Khi current và history nằm ở hai bảng riêng, phải kiểm soát cả hai bảng trong cùng transaction hoặc cân nhắc lưu mọi phiên bản trong một bảng để áp dụng ràng buộc thống nhất.

### 4.5. Cập nhật current và history trong cùng transaction

Giả sử bảng hiện tại cũng lưu thời điểm bắt đầu hiệu lực:

~~~sql
ALTER TABLE customers_current
ADD COLUMN valid_from TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp();
~~~

Khi đổi email, ứng dụng cần khóa hàng hiện tại, ghi phiên bản cũ vào history rồi cập nhật current trong **cùng transaction**:

~~~sql
BEGIN;

SELECT customer_id
FROM customers_current
WHERE customer_id = $1
FOR UPDATE;

INSERT INTO customer_history (
    customer_id, full_name, email, status,
    valid_from, valid_to, recorded_at, change_reason
)
SELECT
    customer_id, full_name, email, status,
    valid_from, $2, clock_timestamp(), $3
FROM customers_current
WHERE customer_id = $1;

UPDATE customers_current
SET email = $4,
    valid_from = $2,
    updated_at = clock_timestamp(),
    version = version + 1
WHERE customer_id = $1;

COMMIT;
~~~

Các placeholder $1...$4 là tham số bind của prepared statement/driver PostgreSQL; cùng một $2 được dùng làm mốc hiệu lực của phiên bản cũ và mới. Ứng dụng phải kiểm tra hàng có tồn tại và UPDATE đúng một hàng. Nếu bất kỳ bước nào thất bại, ROLLBACK để không tạo ra history mà current chưa đổi hoặc current đổi nhưng history chưa được lưu.

Trong hệ thống có cập nhật đồng thời, việc khóa hàng và cập nhật trong một transaction ngăn hai request cùng đọc một phiên bản cũ rồi ghi lịch sử không nhất quán. Có thể bổ sung kiểm soát version/optimistic locking để phát hiện request dùng dữ liệu đã cũ.

Ví dụ trên giả định effective_at không sớm hơn valid_from hiện tại. Nếu cần sửa hồi tố vào giữa một khoảng hiệu lực đã tồn tại, phải xác định phiên bản nào bị ảnh hưởng, đóng hoặc tách khoảng liên quan và ghi nhận thời điểm hệ thống thực hiện sửa; không chỉ thay valid_from của hàng current.

### 4.6. Truy vấn trạng thái tại một thời điểm

Nếu current và history ở hai bảng riêng, truy vấn “email có hiệu lực tại thời điểm T” có thể kết hợp hai nguồn:

~~~sql
SELECT customer_id, full_name, email, status
FROM customer_history
WHERE customer_id = $1
  AND valid_from <= $2
  AND $2 < valid_to

UNION ALL

SELECT customer_id, full_name, email, status
FROM customers_current
WHERE customer_id = $1
  AND valid_from <= $2;
~~~

Điều kiện khoảng nửa mở đảm bảo thời điểm đúng bằng valid_to của phiên bản cũ sẽ thuộc phiên bản mới nếu phiên bản mới bắt đầu tại cùng mốc. Với current có valid_to NULL, nhánh hiện tại chỉ cần kiểm tra valid_from.

Đây là mẫu đơn giản. Trước khi dùng trong nghiệp vụ, cần xác định timezone, quy tắc hiệu lực, cách xử lý backdate và đảm bảo không có hai phiên bản cùng hiệu lực cho một khách hàng.

### 4.7. Valid time và transaction time

Hai khái niệm thời gian thường bị nhầm:

- **Valid time (thời gian hiệu lực):** thời điểm một sự kiện hoặc giá trị đúng trong thế giới nghiệp vụ.
- **Transaction time / system time (thời gian hệ thống ghi nhận):** thời điểm database ghi nhận hoặc biết về giá trị đó.

Ví dụ: ngày 10/12, nhân viên nhận được thông báo rằng khách hàng đã đổi địa chỉ từ ngày 01/12. Valid time bắt đầu ngày 01/12; recorded/transaction time bắt đầu ngày 10/12.

Nếu chỉ có một cột updated_at, hệ thống có thể biết lúc ghi nhận nhưng không biết giá trị có hiệu lực từ khi nào. Với dữ liệu pháp lý, hợp đồng, giá bán hoặc thông tin cần sửa hồi tố, hai mốc thời gian có thể rất quan trọng.

### 4.8. Bitemporal data

**Bitemporal** lưu cả hai chiều thời gian:

1. Valid-time interval: giá trị đúng trong nghiệp vụ từ khi nào đến khi nào.
2. System-time interval: database tin rằng phiên bản đó là sự thật từ khi nào đến khi nào.

Ví dụ, ngày 10/12 hệ thống phát hiện một mức giá áp dụng từ 01/12 đã nhập sai. Bitemporal model có thể giữ lại điều hệ thống từng tin trước 10/12 và ghi nhận phiên bản sửa từ 10/12, trong khi valid time của giá mới bắt đầu từ 01/12.

Một schema minh họa:

~~~sql
CREATE TABLE product_price_bitemporal (
    row_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    product_id BIGINT NOT NULL,
    price NUMERIC(12, 2) NOT NULL,
    valid_from TIMESTAMPTZ NOT NULL,
    valid_to TIMESTAMPTZ,
    system_from TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    system_to TIMESTAMPTZ,
    CHECK (valid_to IS NULL OR valid_to > valid_from),
    CHECK (system_to IS NULL OR system_to > system_from)
);
~~~

Hai khoảng thời gian cho phép hỏi:

- “Giá có hiệu lực trong nghiệp vụ tại ngày X là bao nhiêu?”
- “Tại ngày Y, hệ thống đang ghi nhận giá nào là đúng cho ngày X?”

Bitemporal model hữu ích khi cần giải thích cả sự thật nghiệp vụ và lịch sử nhận thức của hệ thống. Nó phức tạp hơn vì mỗi lần sửa hồi tố có thể cần đóng khoảng system-time cũ và tạo một hoặc nhiều phiên bản mới. Không nên thêm hai chiều thời gian nếu nghiệp vụ không cần truy vấn đó.

Hai CHECK trong ví dụ chỉ xác thực từng khoảng thời gian; chúng không tự ngăn các phiên bản của cùng product_id chồng lấn ở valid time hoặc system time. Logic cập nhật phải đóng khoảng cũ và mở khoảng mới một cách nguyên tử, đồng thời cần ràng buộc/kiểm tra không chồng lấn phù hợp. Cột recorded_at đơn lẻ trong bảng history trước đó chỉ ghi thời điểm sự kiện được ghi nhận, chưa tạo thành mô hình bitemporal.

### 4.9. Lịch sử không phải lúc nào cũng là event sourcing

Phân biệt ba thiết kế:

| Thiết kế | Lưu gì? | Có dựng lại trạng thái được không? |
|---|---|---|
| Audit log | Bằng chứng ai thay đổi gì | Có thể không; tùy mức chi tiết và quy tắc |
| Event log | Sự kiện nghiệp vụ đã xảy ra | Có, nếu event đầy đủ, đúng thứ tự và logic reducer/version được quản lý |
| Snapshot/history row | Phiên bản trạng thái hoặc ảnh chụp | Có thể truy vấn trực tiếp trạng thái theo thời gian; không nhất thiết có đủ sự kiện trung gian |

**Event sourcing** dùng chuỗi event làm nguồn chuẩn để dựng trạng thái; current state là projection/snapshot để truy vấn nhanh. Chỉ ghi thêm audit row sau mỗi UPDATE không tự biến ứng dụng thành event-sourced system.

## 5. Dữ liệu lịch sử trong kho dữ liệu: Slowly Changing Dimensions

### 5.1. SCD giải quyết vấn đề gì?

Trong kho dữ liệu, dimension mô tả thuộc tính của thực thể như khách hàng, sản phẩm hoặc cửa hàng. Khi thuộc tính thay đổi, báo cáo có thể cần:

- Chỉ giữ giá trị mới nhất.
- Giữ lại lịch sử để báo cáo quá khứ theo thuộc tính có hiệu lực khi đó.

Các chiến lược thường được gọi là **Slowly Changing Dimensions (SCD)**.

### 5.2. SCD Type 1 – ghi đè

Type 1 cập nhật giá trị cũ bằng giá trị mới:

~~~sql
UPDATE dim_customer
SET city = 'Da Nang'
WHERE customer_id = 42;
~~~

Ưu điểm:

- Thiết kế đơn giản.
- Không tăng số hàng do lịch sử thay đổi.
- Báo cáo luôn dùng thuộc tính mới nhất.

Giới hạn:

- Không giữ được thành phố trước đó.
- Báo cáo lịch sử có thể thay đổi khi dimension được cập nhật.

Type 1 phù hợp với sửa lỗi chính tả hoặc thuộc tính không cần phân tích lịch sử, tùy chính sách dữ liệu.

### 5.3. SCD Type 2 – thêm phiên bản mới

Type 2 giữ mỗi phiên bản dimension thành một hàng, thường có surrogate key, natural/business key và khoảng hiệu lực:

~~~sql
CREATE TABLE dim_customer (
    customer_sk BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    city TEXT NOT NULL,
    valid_from DATE NOT NULL,
    valid_to DATE,
    is_current BOOLEAN NOT NULL,
    CHECK (valid_to IS NULL OR valid_to > valid_from)
);
~~~

Khi khách hàng chuyển thành phố, ETL đóng phiên bản cũ rồi thêm phiên bản mới:

~~~sql
BEGIN;

UPDATE dim_customer
SET valid_to = DATE '2026-12-01',
    is_current = FALSE
WHERE customer_id = 42
  AND is_current = TRUE;

INSERT INTO dim_customer
    (customer_id, city, valid_from, valid_to, is_current)
VALUES
    (42, 'Da Nang', DATE '2026-12-01', NULL, TRUE);

COMMIT;
~~~

Trong thực tế cần bảo đảm mỗi business key chỉ có một phiên bản current, xử lý thay đổi đến muộn và tránh hai ETL job cùng đóng/mở phiên bản. Có thể dùng unique partial index cho phiên bản current:

~~~sql
CREATE UNIQUE INDEX uq_dim_customer_current
ON dim_customer (customer_id)
WHERE is_current;
~~~

ETL cần kiểm tra UPDATE đã đóng đúng một phiên bản trước khi INSERT phiên bản mới; nếu không tìm thấy hàng current hoặc tìm thấy trạng thái bất thường, cần dừng batch và xử lý thay vì âm thầm tạo thêm phiên bản. Type 2 giúp báo cáo doanh thu lịch sử theo thành phố có hiệu lực tại thời điểm giao dịch. Khi fact table tham chiếu dimension, ETL phải tìm đúng phiên bản dimension theo ngày hiệu lực, không luôn lấy phiên bản current.

### 5.4. SCD Type 3 và các biến thể

Type 3 giữ một số giá trị cũ trong các cột riêng, ví dụ current_city và previous_city. Cách này chỉ giữ một lượng lịch sử giới hạn và không phù hợp khi cần nhiều lần thay đổi.

Ngoài Type 1/2/3, hệ thống kho dữ liệu có thể kết hợp các kiểu xử lý theo từng thuộc tính: một số cột ghi đè, một số cột tạo phiên bản. Hãy chọn theo câu hỏi phân tích và chính sách nghiệp vụ thay vì áp dụng cùng một kiểu cho mọi dimension.

## 6. Dữ liệu dẫn xuất và các hình thức lưu trữ

### 6.1. View – tính tại thời điểm truy vấn

View lưu định nghĩa truy vấn; khi đọc view, DBMS thực thi logic trên các bảng nguồn theo semantics của hệ quản trị:

~~~sql
CREATE VIEW customer_order_totals AS
SELECT
    customer_id,
    COUNT(*) AS order_count,
    SUM(total_amount) AS total_spent
FROM app.orders
WHERE status IN ('PAID', 'SHIPPED', 'COMPLETED')
GROUP BY customer_id;
~~~

Ưu điểm:

- Không phải duy trì một bản tổng hợp riêng.
- Kết quả phản ánh dữ liệu nguồn tại thời điểm truy vấn theo transaction snapshot.
- Logic tập trung trong database và có thể tái sử dụng.

Giới hạn:

- Truy vấn view có thể tốn chi phí tính toán mỗi lần.
- Join/aggregate phức tạp có thể chậm khi dữ liệu lớn.
- View thông thường không tự lưu kết quả và không phải snapshot cố định.

### 6.2. Materialized view – lưu kết quả tính toán

Materialized view lưu kết quả truy vấn tại thời điểm refresh:

~~~sql
CREATE MATERIALIZED VIEW customer_order_totals_mv AS
SELECT
    customer_id,
    COUNT(*) AS order_count,
    SUM(total_amount) AS total_spent
FROM app.orders
WHERE status IN ('PAID', 'SHIPPED', 'COMPLETED')
GROUP BY customer_id;
~~~

Truy vấn materialized view thường nhanh hơn khi phép tính nguồn đắt, nhưng kết quả có thể cũ hơn bảng nguồn vì chỉ được cập nhật khi refresh:

~~~sql
REFRESH MATERIALIZED VIEW customer_order_totals_mv;
~~~

PostgreSQL hỗ trợ:

~~~sql
CREATE UNIQUE INDEX uq_customer_order_totals_mv
ON customer_order_totals_mv (customer_id);

REFRESH MATERIALIZED VIEW CONCURRENTLY customer_order_totals_mv;
~~~

Refresh CONCURRENTLY cần materialized view đã được populate và có unique index phù hợp bao phủ tất cả hàng, dùng cột thật và không phải partial/expression index. Nó cho phép đọc view trong lúc refresh nhưng có yêu cầu và chi phí riêng; không phải cơ chế incremental refresh tự động.

### 6.3. Bảng tổng hợp (summary table)

Summary table là bảng thường được ứng dụng hoặc ETL cập nhật để lưu kết quả tổng hợp:

~~~sql
CREATE TABLE daily_sales_summary (
    sales_date DATE NOT NULL,
    store_id BIGINT NOT NULL,
    order_count BIGINT NOT NULL,
    gross_amount NUMERIC(14, 2) NOT NULL,
    calculated_at TIMESTAMPTZ NOT NULL,
    source_watermark TIMESTAMPTZ,
    source_position TEXT,
    PRIMARY KEY (sales_date, store_id)
);
~~~

Summary table cho phép kiểm soát incremental update, lịch làm mới và metadata freshness. Nhưng ứng dụng phải bảo đảm số liệu không bị cộng trùng khi job chạy lại hoặc xử lý sự kiện đến muộn.

### 6.4. Cache

Cache lưu bản sao dữ liệu để giảm độ trễ hoặc tải lên nguồn:

- In-process cache trong ứng dụng.
- Distributed cache như Redis.
- CDN hoặc cache ở tầng API.
- Cache kết quả truy vấn.

Cache thường không phải nguồn chuẩn. Cần có chính sách expiration, invalidation, key version và xử lý dữ liệu cũ. Cache có thể trả dữ liệu cũ ngay cả khi database đã commit thay đổi mới.

### 6.5. Projection và read model

Projection là biểu diễn dữ liệu được xây dựng từ một hoặc nhiều sự kiện/bảng nguồn để hỗ trợ một cách đọc cụ thể. Ví dụ màn hình quản lý đơn hàng có thể cần:

- Thông tin đơn hiện tại.
- Tên khách hàng.
- Tổng tiền.
- Trạng thái thanh toán.
- Trạng thái giao hàng gần nhất.

Một read model có thể ghép các thông tin đó thành một bảng/collection dễ truy vấn. Nếu cập nhật bất đồng bộ, projection có độ trễ so với nguồn. Nếu cập nhật đồng bộ trong cùng transaction, chi phí ghi có thể tăng và tạo coupling giữa các thành phần.

## 7. Freshness, consistency và độ trễ dữ liệu

### 7.1. Freshness là gì?

**Freshness** mô tả mức độ mới của dữ liệu dẫn xuất so với dữ liệu nguồn. Cần ghi rõ:

- Thời điểm dữ liệu nguồn mới nhất đã được xử lý.
- Thời điểm phép tính/refresh hoàn tất.
- Độ trễ tối đa chấp nhận được.
- Phạm vi nguồn đã xử lý đầy đủ hay chỉ một phần.

Một cột calculated_at chỉ cho biết lúc phép tính chạy, không chứng minh tất cả nguồn đã được cập nhật đến thời điểm đó. source_watermark giúp mô tả mốc nguồn đã xử lý.

### 7.2. Freshness không đồng nghĩa consistency

Một bảng dẫn xuất có thể được cập nhật rất gần thời gian thực nhưng vẫn sai nếu xử lý event trùng, bỏ sót hoặc sai thứ tự. Ngược lại, báo cáo cuối ngày có thể cũ vài giờ nhưng nhất quán theo snapshot đã chốt.

| Khái niệm | Câu hỏi |
|---|---|
| Freshness | Dữ liệu mới tới đâu? |
| Consistency | Các giá trị có tuân thủ quy tắc và phản ánh cùng một trạng thái nguồn không? |
| Completeness | Đã xử lý đủ bản ghi/sự kiện trong phạm vi chưa? |
| Accuracy | Công thức và biến đổi có đúng không? |
| Lineage | Có thể truy ra nguồn và cách tính không? |

### 7.3. Chọn độ trễ theo mục đích sử dụng

Ví dụ:

- Kiểm tra số dư để cho phép thanh toán cần nguồn chuẩn và transaction nhất quán.
- Dashboard vận hành có thể chấp nhận độ trễ vài giây hoặc vài phút nếu hiển thị thời điểm cập nhật.
- Báo cáo tổng hợp ngày có thể chỉ cần hoàn tất sau khi ETL chốt dữ liệu.
- Cache trang sản phẩm có thể chấp nhận dữ liệu cũ trong một khoảng ngắn nếu giá và tồn kho được xác minh lại khi checkout.

Không dùng dữ liệu dẫn xuất eventual-consistent làm căn cứ cho quyết định tài chính hoặc quyền truy cập nếu nghiệp vụ yêu cầu trạng thái nguồn mới nhất.

### 7.4. Ghi nhận watermark và trạng thái xử lý

Một bảng metadata đơn giản:

~~~sql
CREATE TABLE derivation_runs (
    derivation_name TEXT NOT NULL,
    run_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    started_at TIMESTAMPTZ NOT NULL,
    completed_at TIMESTAMPTZ,
    source_watermark TIMESTAMPTZ,
    status TEXT NOT NULL,
    rows_processed BIGINT,
    error_message TEXT
);
~~~

Trong ví dụ summary, source_watermark lưu mốc thời gian; source_position có thể lưu offset, sequence hoặc mã batch của nguồn khác. Cách biểu diễn cần giữ đúng semantics và thứ tự của nguồn, không so sánh chuỗi tùy tiện. Watermark phải phản ánh mốc nguồn đã xử lý liên tục; chỉ lấy MAX(event_time) có thể bỏ qua sự kiện đến muộn có event_time cũ hơn.

## 8. Cách cập nhật dữ liệu dẫn xuất

### 8.1. Tính lại toàn bộ (full recompute)

Đọc toàn bộ dữ liệu nguồn rồi tạo lại kết quả:

~~~sql
REFRESH MATERIALIZED VIEW customer_order_totals_mv;
~~~

Phù hợp khi:

- Dữ liệu nguồn vừa phải.
- Phép tính không quá tốn kém.
- Cần logic đơn giản và dễ kiểm chứng.
- Có thể chấp nhận thời gian refresh.

Nhược điểm là chi phí tăng theo quy mô dữ liệu và có thể tạo tải đọc lớn.

### 8.2. Cập nhật tăng dần (incremental update)

Chỉ xử lý phần dữ liệu thay đổi kể từ watermark trước:

- Event mới làm tăng order_count và total_spent.
- Đơn bị hủy làm giảm tổng.
- Sửa đơn có thể cần trừ giá trị cũ rồi cộng giá trị mới.
- Sự kiện đến muộn có thể buộc tính lại một khoảng thời gian cũ.

Incremental update tiết kiệm công tính lại nhưng phức tạp hơn: cần xử lý event trùng, thứ tự, cập nhật/xóa, late-arriving data và retry.

### 8.3. Idempotency khi xử lý lại

Một job có thể chạy lại sau timeout hoặc crash. Nếu mỗi lần chạy đều cộng thêm tổng doanh thu, cùng một event có thể được tính hai lần.

Một cách là lưu event ID đã xử lý:

~~~sql
CREATE TABLE processed_events (
    consumer_name TEXT NOT NULL,
    event_source TEXT NOT NULL,
    event_id BIGINT NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (consumer_name, event_source, event_id)
);
~~~

Consumer ghi nhận event và cập nhật projection trong cùng transaction. Nếu insert event ID bị conflict, consumer biết event đó đã được xử lý và không áp dụng lần nữa. Chi tiết xử lý cần bảo đảm kiểm tra duplicate và update projection cùng atomic boundary.

Ví dụ bước claim event trong transaction:

~~~sql
BEGIN;

INSERT INTO processed_events (consumer_name, event_source, event_id)
VALUES ($1, $2, $3)
ON CONFLICT DO NOTHING
RETURNING event_id;
~~~

Ứng dụng chỉ áp dụng delta lên projection nếu INSERT trả về một hàng; nếu không có hàng trả về, event đã được xử lý. Việc claim event và cập nhật projection phải cùng transaction; nếu cập nhật projection thất bại thì rollback cả marker để lần retry có thể xử lý lại.

### 8.4. Outbox pattern và cập nhật bất đồng bộ

Khi dịch vụ nghiệp vụ ghi dữ liệu nguồn và cần phát sự kiện để hệ thống khác cập nhật projection:

1. Cập nhật dữ liệu nghiệp vụ.
2. Ghi outbox event trong cùng transaction database.
3. Commit.
4. Worker đọc outbox và gửi event tới message broker.
5. Consumer cập nhật dữ liệu dẫn xuất, có xử lý idempotency.

Outbox tránh tình huống database commit thành công nhưng ứng dụng crash trước khi gửi message. Worker có thể gửi lại message; consumer vẫn phải idempotent.

### 8.5. Rebuild projection

Nếu projection bị sai hoặc đổi logic tính toán:

- Xác định nguồn chuẩn và mốc dữ liệu cần rebuild.
- Tạo projection mới ở version/schema mới.
- Chạy backfill từ event/snapshot nguồn.
- So sánh số hàng, tổng kiểm tra và các chỉ số nghiệp vụ.
- Chuyển đọc sang projection mới sau khi xác minh.
- Giữ khả năng rollback và ghi nhận phiên bản logic.

Không sửa projection thủ công mà không có nguồn tái tạo; lần rebuild tiếp theo có thể ghi đè sửa chữa đó.

## 9. Chọn mô hình theo yêu cầu nghiệp vụ

### 9.1. Ma trận quyết định

| Nhu cầu | Mô hình phù hợp | Lưu ý |
|---|---|---|
| Hiển thị trạng thái mới nhất nhanh | Current table | Dùng khóa, constraint và kiểm soát cập nhật đồng thời. |
| Biết ai sửa và sửa lúc nào | Audit log | Ghi actor, thời điểm, before/after và request context cần thiết. |
| Dựng lại trạng thái từ sự kiện | Event sourcing | Event phải đầy đủ, bất biến theo quy tắc và có version. |
| Xem trạng thái tại một thời điểm | History theo valid-time | Đảm bảo khoảng thời gian không chồng lấn. |
| Xem hệ thống đã biết gì tại thời điểm quá khứ | Bitemporal | Lưu cả valid time và system time. |
| Báo cáo thuộc tính dimension theo lịch sử | SCD Type 2 | Fact phải liên kết đúng phiên bản dimension. |
| Truy vấn tổng hợp ít thay đổi | Materialized view | Có lịch refresh và theo dõi freshness. |
| Đọc nhanh cho một màn hình cụ thể | Projection/read model | Theo dõi lineage, version và độ trễ. |
| Giảm tải truy vấn lặp | Cache | Có TTL/invalidation và chấp nhận stale theo nghiệp vụ. |

### 9.2. Không phải mọi dữ liệu đều cần giữ mọi phiên bản

Lưu mọi thay đổi làm tăng dung lượng, chi phí index, backup, truy vấn và bảo vệ dữ liệu nhạy cảm. Cần xác định:

- Thuộc tính nào cần lịch sử?
- Cần giữ bao lâu?
- Cần mức chi tiết từng event hay snapshot theo kỳ?
- Có cần chứng minh ai đã thay đổi?
- Có yêu cầu pháp lý, hợp đồng hoặc kiểm toán?
- Có dữ liệu cá nhân cần sửa/xóa theo chính sách?

Chỉ lưu những gì có mục đích rõ và thời hạn lưu giữ được phê duyệt.

### 9.3. Không dùng derived data làm nguồn chuẩn ngoài ý muốn

Một bảng tổng hợp có thể trở nên quan trọng vì ứng dụng đọc nó thường xuyên. Điều đó không tự biến bảng tổng hợp thành nguồn chuẩn. Cần quy định:

- Nguồn nào được quyền ghi?
- Có thể rebuild từ đâu?
- Nếu nguồn và projection lệch nhau, bên nào thắng?
- Ai sở hữu logic tính toán?
- Làm sao xác minh kết quả sau rebuild?

## 10. Lưu giữ, lưu trữ và xóa dữ liệu

### 10.1. Retention policy

Retention policy xác định loại dữ liệu được giữ trong bao lâu, vì sao và cách xử lý sau thời hạn:

- Current operational data có thể phải giữ khi quan hệ nghiệp vụ còn hiệu lực.
- Audit/event log có thể có thời hạn theo yêu cầu kiểm toán.
- Snapshot báo cáo có thể giữ theo kỳ.
- Cache thường có TTL ngắn.
- Dữ liệu dẫn xuất có thể được xóa và dựng lại từ nguồn.

Thời hạn phải căn cứ mục đích, quy định áp dụng, hợp đồng và khả năng khôi phục. Không mặc định “càng lưu lâu càng tốt”.

### 10.2. Archive và partition

Lịch sử lớn có thể được phân vùng theo thời gian để:

- Giới hạn phạm vi truy vấn.
- Quản lý retention theo partition.
- Tách dữ liệu nóng và dữ liệu cũ.
- Archive hoặc detach partition theo quy trình.

Partitioning không tự làm truy vấn nhanh hơn nếu điều kiện truy vấn không cho phép partition pruning. Cần thiết kế khóa phân vùng, index và truy vấn tương thích.

### 10.3. Xóa dữ liệu nguồn và dữ liệu dẫn xuất

Khi một khách hàng yêu cầu xóa dữ liệu, cần xem toàn bộ lineage:

- Current table.
- History/audit theo chính sách và yêu cầu lưu giữ.
- Event log.
- Materialized view và summary table.
- Cache, search index, export và data warehouse.
- Backup và bản sao phục hồi.

Không thể xóa một hàng trong bảng current rồi mặc định dữ liệu đã biến mất khỏi mọi bản sao. Cần quy trình lan truyền yêu cầu xóa, xử lý backup theo chính sách, ghi nhận kết quả và cân bằng với nghĩa vụ lưu giữ hợp pháp.

### 10.4. Xóa, ẩn danh và lưu bằng chứng

Tùy mục đích và quy định, hệ thống có thể:

- Xóa dữ liệu khỏi hệ thống phục vụ nghiệp vụ.
- Ẩn danh hoặc giả danh hóa các thuộc tính nhận diện trong dữ liệu phân tích.
- Giữ một số bản ghi tối thiểu theo nghĩa vụ lưu giữ.
- Hạn chế truy cập và đánh dấu dữ liệu không còn được sử dụng.

Ẩn danh hóa phải đánh giá nguy cơ tái nhận diện từ dữ liệu kết hợp. Hash email hoặc số điện thoại không tự động làm dữ liệu trở thành anonymous nếu vẫn có thể đối chiếu hoặc suy ra danh tính.

## 11. Ví dụ thiết kế end-to-end: quản lý khách hàng và doanh thu

### 11.1. Xác định câu hỏi trước khi tạo bảng

Một hệ thống cần:

1. Hiển thị email và trạng thái khách hàng mới nhất.
2. Trả lời email nào có hiệu lực tại một ngày trong quá khứ.
3. Biết ai đã thay đổi email và lý do.
4. Hiển thị tổng số đơn và tổng tiền đã thanh toán theo khách hàng.
5. Cung cấp dashboard có thể chậm vài phút nhưng phải cho biết dữ liệu đã cập nhật tới đâu.

Các yêu cầu này không nên ép vào một bảng duy nhất. Có thể thiết kế:

| Yêu cầu | Biểu diễn |
|---|---|
| Hồ sơ hiện tại | customers_current |
| Phiên bản email theo hiệu lực | customer_history |
| Người thực hiện và lý do | audit/event metadata |
| Tổng đơn và tổng chi | view hoặc summary/projection |
| Thời điểm nguồn đã xử lý | derivation_runs/source_watermark |

### 11.2. Luồng cập nhật hồ sơ

Khi email đổi:

1. Xác thực quyền của actor.
2. Bắt đầu transaction.
3. Khóa hàng khách hàng hiện tại.
4. Ghi phiên bản cũ vào history.
5. Cập nhật current và version.
6. Ghi audit event/outbox nếu hệ thống cần phát sự kiện.
7. Commit.

Các bước thay đổi current và history cần atomic. Nếu gửi message cho hệ thống khác, ghi outbox trong transaction rồi gửi sau commit; không giữ transaction mở trong lúc gọi broker hoặc HTTP.

### 11.3. Luồng cập nhật tổng hợp

Khi đơn hàng được thanh toán:

1. Dịch vụ đơn hàng/thanh toán cập nhật nguồn chuẩn và ghi event/outbox.
2. Worker đọc event, kiểm tra event ID đã xử lý chưa.
3. Worker cập nhật projection/summary trong transaction.
4. Worker lưu watermark hoặc trạng thái xử lý.
5. Dashboard hiển thị tổng hợp cùng thời điểm dữ liệu nguồn đã được xử lý.

Nếu event đến hai lần, consumer phải không cộng doanh thu hai lần. Nếu event đến muộn hoặc đơn hàng bị điều chỉnh, logic tổng hợp cần biết cách sửa giá trị cũ, cộng giá trị mới hoặc rebuild khoảng thời gian bị ảnh hưởng.

### 11.4. Kiểm tra đối soát

Định kỳ so sánh projection với phép tính trực tiếp từ nguồn trong một phạm vi có thể kiểm soát:

~~~sql
SELECT
    customer_id,
    COUNT(*) AS order_count,
    SUM(total_amount) AS total_spent
FROM app.orders
WHERE status IN ('PAID', 'SHIPPED', 'COMPLETED')
GROUP BY customer_id;
~~~

So sánh kết quả với summary/projection theo cùng snapshot hoặc cùng watermark. Nếu dữ liệu nguồn thay đổi trong lúc đối soát, kết quả có thể lệch dù projection đúng ở watermark trước đó; cần xác định phạm vi và mốc dữ liệu so sánh.

## 12. Checklist thiết kế dữ liệu theo vòng đời

Trước khi triển khai, hãy trả lời:

1. Dữ liệu hiện tại nào là nguồn chuẩn cho mỗi thuộc tính?
2. Có cần biết giá trị trước đây hay chỉ cần giá trị mới nhất?
3. Lịch sử cần ghi event, audit, snapshot hay phiên bản theo khoảng hiệu lực?
4. Có cần phân biệt valid time và transaction/system time không?
5. Ai được phép cập nhật current và ai được phép ghi history?
6. Current và history có được cập nhật trong cùng transaction không?
7. Có ràng buộc ngăn khoảng hiệu lực chồng lấn hoặc nhiều phiên bản current không?
8. Derived data được tính bằng view, materialized view, summary table, cache hay projection?
9. Độ trễ tối đa chấp nhận được là bao nhiêu?
10. Dữ liệu dẫn xuất có watermark, lineage và version logic không?
11. Job có idempotent khi retry hoặc xử lý event trùng không?
12. Có cách rebuild và đối soát từ nguồn chuẩn không?
13. Dữ liệu nào được archive, partition, xóa hoặc ẩn danh sau retention?
14. Khi xóa dữ liệu, những bản sao và hệ thống downstream nào phải xử lý?
15. Ai sở hữu và chịu trách nhiệm vận hành mỗi dataset?

## 13. Những lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách cải thiện |
|---|---|---|
| Chỉ lưu current rồi cần truy vấn lịch sử | Không thể khôi phục giá trị đã bị ghi đè. | Xác định thuộc tính cần history và lưu theo event/version phù hợp. |
| Gọi audit log là event sourcing | Không đủ dữ liệu để dựng lại trạng thái. | Xác định rõ event contract và reducer nếu dùng event sourcing. |
| Trộn valid time với updated_at | Không phân biệt ngày nghiệp vụ và ngày hệ thống ghi nhận. | Lưu riêng valid time và recorded/system time khi cần. |
| Cập nhật current và history ở hai transaction | Có thể xuất hiện current mới nhưng history thiếu hoặc ngược lại. | Ghi cả hai trong cùng transaction. |
| Không xử lý backdated change | Khoảng hiệu lực bị chồng lấn hoặc truy vấn quá khứ sai. | Có quy tắc sửa hồi tố và xử lý phiên bản liên quan. |
| Không giới hạn một phiên bản current | Một business key có nhiều hàng current. | Constraint/index phù hợp và transaction kiểm soát. |
| Coi materialized view luôn mới | Dashboard có thể hiển thị số liệu cũ. | Hiển thị refreshed_at/watermark và đặt SLA freshness. |
| Cộng projection mỗi lần nhận event | Event retry làm tổng bị nhân đôi. | Dùng event ID, idempotency và transaction atomic. |
| Cập nhật summary bằng logic khó đảo ngược | Sửa/hủy giao dịch làm số liệu sai. | Lưu delta, xử lý bù hoặc rebuild khoảng bị ảnh hưởng. |
| Không quản lý lineage | Không biết báo cáo lấy từ nguồn nào và tính thế nào. | Ghi metadata nguồn, phiên bản logic và pipeline. |
| Xóa current nhưng quên bản sao | Dữ liệu vẫn tồn tại trong cache, event, warehouse hoặc backup. | Quy trình xóa theo lineage và retention. |
| Lưu mọi lịch sử vô thời hạn | Tăng chi phí và rủi ro dữ liệu nhạy cảm. | Retention rõ ràng theo mục đích và nghĩa vụ. |

## 14. Bài tập tự kiểm tra

### Câu 1. Phân loại dữ liệu

Một bảng customers chỉ có một hàng cho mỗi khách hàng và được UPDATE khi email đổi. Đây là loại dữ liệu nào?

**Đáp án:** dữ liệu hiện tại. Nếu không lưu phiên bản cũ ở nơi khác, email trước đó sẽ bị mất khỏi mô hình truy vấn.

### Câu 2. Event log và snapshot

Một hệ thống chụp trạng thái tồn kho mỗi đêm. Có thể biết chính xác tất cả lần nhập/xuất hàng trong ngày không?

**Đáp án:** không. Snapshot chỉ ghi trạng thái tại thời điểm chụp; cần event/transaction log nếu phải biết từng lần biến động.

### Câu 3. Valid time và recorded time

Ngày 10/12 hệ thống ghi nhận địa chỉ mới, nhưng khách hàng cho biết địa chỉ có hiệu lực từ 01/12. Hai mốc thời gian nào cần lưu?

**Đáp án:** valid_from là 01/12; recorded/system time là 10/12. Hai mốc phục vụ hai câu hỏi khác nhau.

### Câu 4. Khoảng hiệu lực

Vì sao nên dùng khoảng nửa mở [valid_from, valid_to) cho các phiên bản liên tiếp?

**Đáp án:** tại thời điểm chuyển tiếp T, phiên bản cũ không còn hiệu lực ở T và phiên bản mới bắt đầu ở T, tránh hai phiên bản cùng khớp.

### Câu 5. Cập nhật current và history

Vì sao phải ghi phiên bản cũ và cập nhật bảng current trong cùng transaction?

**Đáp án:** bảo đảm atomicity. Nếu một bước thất bại, rollback cả hai để current và history không mâu thuẫn.

### Câu 6. Bitemporal

Khi nào chỉ có valid time là chưa đủ?

**Đáp án:** khi cần biết tại một thời điểm trong quá khứ hệ thống đã ghi nhận điều gì, nhất là khi dữ liệu được sửa hồi tố. Khi đó cần system/transaction-time interval riêng.

### Câu 7. SCD Type 1 và Type 2

Một dimension cần báo cáo doanh thu theo thành phố mà khách hàng đang sống tại thời điểm mua hàng. Nên cân nhắc kiểu nào?

**Đáp án:** SCD Type 2 để giữ phiên bản thành phố theo khoảng hiệu lực và liên kết fact với đúng phiên bản dimension.

### Câu 8. View và materialized view

Điểm khác biệt chính giữa view thông thường và materialized view là gì?

**Đáp án:** view lưu định nghĩa truy vấn và tính khi đọc; materialized view lưu kết quả tại lần refresh gần nhất nên có thể stale.

### Câu 9. Freshness

Một materialized view vừa refresh lúc 10:00. Có thể kết luận dữ liệu nguồn đã được xử lý đầy đủ tới 10:00 không?

**Đáp án:** không. Thời điểm refresh không nhất thiết là watermark của nguồn. Cần metadata thể hiện mốc dữ liệu đã xử lý và phạm vi đầy đủ.

### Câu 10. Idempotency

Một event thanh toán được gửi lại hai lần. Projection cộng doanh thu mỗi lần nhận. Vấn đề là gì và cách sửa?

**Đáp án:** projection bị cộng trùng. Lưu event ID đã xử lý với unique key và cập nhật processed marker cùng projection trong một transaction.

### Câu 11. Rebuild

Logic tính tổng doanh thu bị sai và cần sửa. Vì sao không nên chỉ UPDATE thủ công summary?

**Đáp án:** sửa tay không có nguồn tái tạo; lần chạy ETL tiếp theo có thể ghi đè. Cần sửa logic, rebuild từ nguồn chuẩn và đối soát.

### Câu 12. Retention và xóa

Khách hàng được xóa khỏi bảng current. Những nơi nào khác cần kiểm tra?

**Đáp án:** history/audit, event log, materialized view, summary, cache, search index, export, warehouse và backup theo retention policy.

## 15. Ghi nhớ

1. **Current data** trả lời trạng thái mới nhất; **historical data** lưu phiên bản hoặc sự kiện quá khứ; **derived data** là kết quả tính từ dữ liệu nguồn.
2. Xác định source of truth và owner cho từng thuộc tính. Bản sao phục vụ đọc, cache và báo cáo không tự trở thành nguồn chuẩn.
3. Chọn đúng dạng lịch sử: audit log, event log, snapshot hoặc version theo khoảng hiệu lực. Chúng không thay thế lẫn nhau.
4. Valid time mô tả thời gian nghiệp vụ; transaction/system time mô tả thời gian hệ thống ghi nhận. Bitemporal lưu cả hai khi cần truy vấn hồi tố.
5. Ghi current và history trong cùng transaction; xử lý cập nhật đồng thời, khoảng hiệu lực và thay đổi đến muộn.
6. SCD Type 1 ghi đè; SCD Type 2 tạo phiên bản để phân tích lịch sử dimension.
7. View tính tại lúc truy vấn; materialized view và summary lưu kết quả, vì vậy cần refresh, watermark và kiểm soát freshness.
8. Projection bất đồng bộ cần idempotency, xử lý event trùng/đến muộn, lineage và khả năng rebuild.
9. Retention, archive và xóa phải bao phủ cả bản sao dẫn xuất, cache, warehouse và backup theo chính sách.
10. Mỗi dữ liệu cần mục đích, nguồn, owner, thời hạn lưu và quy trình đối soát rõ ràng.

## 16. Tài liệu tham khảo chính thức

1. [PostgreSQL – CREATE VIEW](https://www.postgresql.org/docs/current/sql-createview.html): định nghĩa view.
2. [PostgreSQL – CREATE MATERIALIZED VIEW](https://www.postgresql.org/docs/current/sql-creatematerializedview.html): lưu kết quả truy vấn thành materialized view.
3. [PostgreSQL – REFRESH MATERIALIZED VIEW](https://www.postgresql.org/docs/current/sql-refreshmaterializedview.html): refresh thường và concurrently, yêu cầu unique index.
4. [PostgreSQL – Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html): snapshot và isolation semantics.
5. [PostgreSQL – Constraints](https://www.postgresql.org/docs/current/ddl-constraints.html): primary key, unique, check và các ràng buộc dữ liệu.
6. [PostgreSQL – Partitioning](https://www.postgresql.org/docs/current/ddl-partitioning.html): partitioning và quản lý dữ liệu lớn theo phạm vi.
