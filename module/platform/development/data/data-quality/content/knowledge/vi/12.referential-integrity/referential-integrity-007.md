# Kiểm tra khoảng thời gian chồng lấn và khoảng trống hiệu lực

Trong **DATA_QUALITY**, một bảng lịch sử giá có thể có khóa phiên bản duy nhất, giá tiền hợp lệ và không thiếu trường bắt buộc, nhưng vẫn khiến đơn hàng **không xác định được giá nào có hiệu lực tại thời điểm giao dịch**. Nếu hai bản giá cùng hiệu lực ngày 09/12, một giao dịch có thể ghép được **hai phiên bản**. Nếu không có bản giá nào trong ngày 13/12, giao dịch có thể **không tìm được tham chiếu** dù mã sản phẩm có tồn tại.

Đây là vấn đề **toàn vẹn liên kết theo thời gian (temporal referential integrity)**. Muốn kiểm soát phải tách hai câu hỏi: các khoảng hiệu lực có **chồng lấn hoặc bị gián đoạn** trái hợp đồng không, và từng sự kiện nghiệp vụ có **đúng số phiên bản tham chiếu được cho phép** tại thời điểm của nó không?

Bài thuộc chương **Toàn vẹn liên kết**, trong module **DATA_QUALITY**, hướng dẫn dùng khoảng nửa mở, kiểm tra **overlap/gap** trên lịch sử kiểu SCD Type 2, xác định phạm vi được yêu cầu bao phủ, đối chiếu giao dịch theo `event_at`, thực hành **PostgreSQL/Java 17** và giám sát các sai lệch. Cách đánh giá liên hệ đến sáu chiều **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời**, chứ không chỉ kiểm tra khóa ngoại thông thường.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích `[valid_from,valid_to)`, biên thời gian, khoảng mở và timezone.
2. Phân biệt khoảng **tiếp giáp**, **chồng lấn**, **trống** và **ngoài phạm vi bắt buộc**.
3. Xác định **grain, business key, coverage horizon, continuity policy** trước khi chạy rule.
4. Phát hiện toàn bộ cặp interval overlap bằng PostgreSQL `tstzrange` và toán tử `&&`.
5. Tìm khoảng trống dựa trên **hợp các interval** và **running maximum end**, tránh kết luận sai khi có khoảng lồng nhau.
6. Kiểm tra một giao dịch có **đúng một** phiên bản cha hiệu lực theo `event_at`; phân biệt thiếu master, gap và tham chiếu mơ hồ.
7. Viết ví dụ PostgreSQL và Java 17 có thể tái lập với dữ liệu và kết quả kiểm chứng được.
8. Áp dụng ràng buộc ngăn chồng lấn, lưu metadata, phân loại PASS/FAIL/UNKNOWN, hỗ trợ late arrival, sửa hồi tố và backfill.

## 2. Toàn vẹn liên kết theo thời gian là gì?

Khóa ngoại truyền thống xác minh **mã cha tồn tại**. Liên kết theo thời gian còn yêu cầu **phiên bản cha phù hợp lúc sự kiện xảy ra**.

Giả sử:

- `sku_catalog(tenant_id,sku)`: danh mục mã hàng.
- `price_periods(tenant_id,sku,price_vnd,valid_from,valid_to)`: lịch sử giá theo khoảng hiệu lực.
- `orders(order_id,tenant_id,sku,event_at)`: đơn hàng cần xác định giá hiệu lực lúc đặt hàng.

| Kiểm tra | Câu hỏi | Ví dụ lỗi |
|---|---|---|
| Khóa cha tồn tại | `(tenant_id,sku)` có trong catalog? | T1/P999 chưa được tạo |
| Hiệu lực theo thời gian | SKU có giá tại `order.event_at`? | T1/P100 không có giá ngày 13/12 |
| Không chồng lấn | Có nhiều giá cùng hiệu lực trên cùng key? | P100-B và P100-C đều có hiệu lực ngày 09/12 |
| Đầy đủ khoảng yêu cầu | Có đoạn nào không được bao phủ trong horizon? | P200 thiếu giá ngày 04–06/12 |
| Có thể tái lập | Kiểm tra lịch sử tại một snapshot có cho lại kết quả cũ? | Phiên bản giá được sửa hồi tố nhưng không lưu audit |

**Cùng SKU chưa chắc cùng đối tượng**: T1/P100 và T2/P100 là hai khóa khác nhau. Cùng một SKU cũng có thể có nhiều loại giá như `RETAIL` và `WHOLESALE`; khi đó khóa hiệu lực đúng có thể phải là `(tenant_id,sku,price_type,channel)`.

Không phải mọi lần overlap đều sai. Ví dụ **nhiều chương trình khuyến mại đồng thời** có thể được cho phép nếu có quy tắc kết hợp/ưu tiên. Trong bài, giả định **mỗi `(tenant_id,sku)` được phép có chính xác một giá niêm yết tại mọi thời điểm bắt buộc**.

## 3. Chuẩn biểu diễn: khoảng nửa mở

Khoảng hiệu lực của một phiên bản được định nghĩa:

\[
[\text{valid\_from},\ \text{valid\_to})
\]

Nghĩa là **bao gồm thời điểm bắt đầu**, **không bao gồm thời điểm kết thúc**. Quy tắc ghép event `t`:

\[
\text{valid\_from}\le t
\quad\land\quad
(\text{valid\_to là open end}\ \lor\ t<\text{valid\_to})
\]

| Hai khoảng | Quan hệ | Kết luận |
|---|---|---|
| A `[01/12,05/12)`, B `[05/12,10/12)` | **Tiếp giáp** | Không overlap, không có gap |
| B `[05/12,10/12)`, C `[09/12,12/12)` | **Overlap** | Đoạn giao `[09/12,10/12)` |
| C `[09/12,12/12)`, D `[14/12,+∞)` | **Gap** | Chưa được bao phủ `[12/12,14/12)` |
| A `[01/12,15/12)`, B `[05/12,10/12)` | **Bao chứa** | Toàn bộ B thuộc phần chồng lấn |
| A `[10/12,10/12)` | **Khoảng rỗng** | Không có thời điểm hiệu lực |
| A `[11/12,10/12)` | **Khoảng ngược** | Dữ liệu khoảng không hợp lệ |

**Ví dụ biên:** tại đúng 05/12 00:00, A `[01,05)` đã hết và B `[05,10)` bắt đầu, nên chỉ B được chọn. Không dùng `BETWEEN valid_from AND valid_to` với cả hai biên bao gồm, vì nó sẽ ghép hai bản ghi ở điểm tiếp giáp.

Trong bài, `valid_to=NULL` có nghĩa là **upper bound không xác định (open end)**. Đây là **quy ước bắt buộc ghi vào hợp đồng**; nếu NULL nghĩa là “chưa biết ngày hết hạn” thì không được mặc nhiên xem hiệu lực kéo dài vô hạn.

Các khoảng phải thỏa `valid_from IS NOT NULL` và `valid_to > valid_from` nếu end có giá trị. Khoảng rỗng, ngược, parse lỗi hoặc mốc timezone không rõ nên bị loại/quarantine trước khi chạy temporal join.

### 3.1. Ngày nghiệp vụ khác thời điểm tuyệt đối

Nếu giá đổi theo **ngày lịch**, có thể dùng `daterange` kết hợp múi giờ nghiệp vụ. Nếu có thể thay đổi lúc 13:30, dùng `timestamptz`/`tstzrange`.

- `timestamptz` là thời điểm tuyệt đối; PostgreSQL hiển thị theo timezone session.
- `timestamp without time zone` không tự xác định được một thời điểm tuyệt đối nếu thiếu quy tắc timezone.
- `event_at` dùng để tra phiên bản nghiệp vụ; `ingested_at` chỉ cho biết lúc pipeline nhận event.
- Các ví dụ dùng **Asia/Ho_Chi_Minh (UTC+07)** và ghi offset rõ ràng.

Không biến khoảng nửa mở thành khoảng hai biên đóng bằng cách trừ **1 giây hoặc 1 microsecond** ở cuối. Cách đó làm phụ thuộc độ phân giải và tạo lỗi ở các biên.

## 4. Gap chỉ được coi là lỗi khi phạm vi được cam kết phải liên tục

Một nguồn có thể không có dữ liệu vì **nghiệp vụ cho phép không hiệu lực**, không phải vì thiếu dữ liệu. Cần các policy:

| Policy | Điều kiện | Ví dụ |
|---|---|---|
| **CONTINUOUS_REQUIRED** | Mỗi thời điểm trong horizon phải có đúng một phiên bản | Giá niêm yết của sản phẩm đang bán |
| **SPARSE_ALLOWED** | Khoảng rỗng hợp lệ | Lịch ưu đãi chỉ có hiệu lực ngày có chiến dịch |
| **EVENT_DEPENDENT** | Không cần liên tục; chỉ phải có tham chiếu lúc phát sinh event cần tra | Chế độ giá chỉ cần cho giao dịch thực tế |
| **OUT_OF_SCOPE** | Không chấm trước khi sản phẩm hoạt động hoặc ngoài kỳ giám sát | SKU mở bán từ 05/12, không yêu cầu giá ngày 01–04/12 |

Horizon không được tự suy từ `MIN(valid_from)` và `MAX(valid_to)` trong dữ liệu quan sát, vì như thế sẽ **che mất gap đầu hoặc cuối**. Nguồn xác định thời gian kỳ vọng phải là catalog, chính sách sản phẩm hoặc manifest có thẩm quyền.

Hợp đồng minh họa:

| Thuộc tính | Giá trị |
|---|---|
| `rule_id` | `dq.price.temporal_reference.v1` |
| Grain bản giá | Một khoảng hiệu lực trên `(tenant_id,sku)` |
| Đối tượng bắt buộc | T1/P100, T1/P200, T2/P100 |
| Horizon | `[01/12/2026 00:00+07,16/12/2026 00:00+07)` |
| Overlap policy | Không có hai phiên bản hiệu lực đồng thời trên cùng key |
| Gap policy | `CONTINUOUS_REQUIRED` trên ba key trong horizon |
| Event join | Từng giao dịch phải có đúng một phiên bản tại `event_at` |
| `NULL valid_to` | Không có kết thúc xác định |
| `event_at=NULL` | UNKNOWN vì thiếu thời điểm để tra |
| Event ngoài horizon | NOT_APPLICABLE |
| Thời điểm đánh giá | Snapshot/as-of có lưu phiên bản |
| Output | PASS, FAIL, UNKNOWN, NOT_APPLICABLE + reason_code |

**Điểm quan trọng:** cùng một kiểm tra cần phân biệt **lỗi tính hợp lệ của interval**, **lỗi không bao phủ liên tục**, **lỗi overlap**, và **lỗi tham chiếu của event**. Chúng có thể liên quan nhưng không hoàn toàn tương đương.

## 5. Dữ liệu mẫu: chín phiên bản giá thuộc ba khóa

Mỗi mốc dưới đây là **00:00 giờ Việt Nam (UTC+07)**, trừ khi có ghi khác. Mọi bản giá đều hợp lệ về định dạng và có `valid_from < valid_to` nếu có end.

| period_id | Tenant/SKU | valid_from | valid_to | price_vnd |
|---|---|---|---|---:|
| **P100-A** | T1/P100 | 01/12 | 05/12 | 100000 |
| **P100-B** | T1/P100 | 05/12 | 10/12 | 110000 |
| **P100-C** | T1/P100 | 09/12 | 12/12 | 120000 |
| **P100-D** | T1/P100 | 14/12 | NULL (open) | 130000 |
| **P200-A** | T1/P200 | 01/12 | 04/12 | 200000 |
| **P200-B** | T1/P200 | 06/12 | 09/12 | 210000 |
| **P200-C** | T1/P200 | 09/12 | 11/12 | 220000 |
| **P200-D** | T1/P200 | 11/12 | NULL (open) | 230000 |
| **T2-A** | T2/P100 | 01/12 | NULL (open) | 300000 |

Sơ đồ theo trục thời gian rút gọn (ký hiệu `[)` biểu diễn khoảng nửa mở):

~~~text
T1/P100
  A: [01 -------- 05)
  B:              [05 ------------ 10)
  C:                         [09 ---------- 12)
  D:                                        [14 ---------->
                 overlap B/C: [09,10)   gap: [12,14)

T1/P200
  A: [01 -------- 04)
  B:                   [06 ------- 09)
  C:                                [09 --- 11)
  D:                                       [11 ---------->
                 gap: [04,06)      B/C và C/D tiếp giáp

T2/P100
  T2-A: [01 ----------------------------------------------> 
~~~

**Kết quả cần phát hiện:**

- **Một cặp overlap:** P100-B và P100-C của T1/P100, giao `[09/12,10/12)` = **24 giờ**.
- **Hai gap:** T1/P100 `[12/12,14/12)` và T1/P200 `[04/12,06/12)`, mỗi đoạn **48 giờ**.
- **Các đoạn tiếp giáp không phải overlap:** P100-A/B, P200-B/C và P200-C/D.
- **T2/P100 không lỗi**, vì là một tenant khác với bản giá liên tục từ 01/12.

| Chỉ số theo interval | Kết quả |
|---|---:|
| Tổng phiên bản giá | **9** |
| Cặp interval chồng lấn | **1** |
| Độ dài overlap | **24 giờ** |
| Số đoạn gap | **2** |
| Tổng gap-duration cộng theo khóa | **96 giờ** |
| Khóa có ít nhất một overlap hoặc gap | **2/3 = 66,67%** |
| Khóa không có lỗi trong horizon | **1/3 = 33,33%** |

**Tổng gap-duration theo khóa** không phải số giờ thực tế mà “cả hệ thống thiếu dữ liệu”; các khóa có thể thiếu trong những khoảng trùng nhau. Muốn đếm các giờ mà **ít nhất một** SKU thiếu, phải lấy hợp theo trục thời gian thay vì cộng từng SKU.

## 6. Kiểm tra mười giao dịch bằng temporal join

Giao dịch tham chiếu giá của cùng `tenant_id,sku` tại thời điểm `event_at`.

| Đơn | Tenant/SKU | event_at | Số giá hợp lệ khớp | Outcome |
|---|---|---|---:|---|
| **Q01** | T1/P100 | 04/12 12:00 | 1, P100-A | **PASS** |
| **Q02** | T1/P100 | **05/12 00:00** | 1, P100-B | **PASS** |
| **Q03** | T1/P100 | 09/12 12:00 | 2, B và C | **FAIL: AMBIGUOUS_REFERENCE** |
| **Q04** | T1/P100 | 13/12 12:00 | 0 | **FAIL: EFFECTIVE_REFERENCE_GAP** |
| **Q05** | T1/P100 | **14/12 00:00** | 1, P100-D | **PASS** |
| **Q06** | T1/P200 | 05/12 12:00 | 0 | **FAIL: EFFECTIVE_REFERENCE_GAP** |
| **Q07** | T1/P200 | **09/12 00:00** | 1, P200-C | **PASS** |
| **Q08** | T2/P100 | 09/12 12:00 | 1, T2-A | **PASS** |
| **Q09** | T1/P200 | **01/12 00:00** | 1, P200-A | **PASS** |
| **Q10** | T1/P999 | 09/12 12:00 | 0; không có master | **FAIL: MISSING_MASTER_KEY** |

Có **6 PASS và 4 FAIL** trên 10 giao dịch được chấm: **1 mơ hồ do overlap**, **2 không có phiên bản hiệu lực dù master tồn tại**, **1 không có mã master**.

**Không được dùng `LIMIT 1`, `MIN(price_vnd)` hay `ORDER BY updated_at DESC LIMIT 1` để biến Q03 thành PASS.** Đó chỉ là cách chọn tùy ý một trong hai giá; nếu chưa có chính sách ưu tiên và chứng cứ, kết luận đúng là **AMBIGUOUS_REFERENCE**.

Nếu `event_at` thiếu hoặc không đáng tin → UNKNOWN. Nếu event ngoài horizon hợp đồng → NOT_APPLICABLE của KPI này. Nếu một giá chính thức được sửa hồi tố, phải xét snapshot/as-of thay vì tự dùng phiên bản mới nhất để chứng minh kết luận cũ.

## 7. PostgreSQL: dựng dữ liệu thử nghiệm

Mã sau dùng bảng **TEMP** trong một session PostgreSQL; không thay đổi bảng sản xuất. Offset `+07` được ghi rõ để tránh phụ thuộc timezone mặc định của kết nối.

~~~sql
CREATE TEMP TABLE dq_demo_skus (
    tenant_id TEXT NOT NULL,
    sku TEXT NOT NULL,
    PRIMARY KEY (tenant_id, sku)
);

INSERT INTO dq_demo_skus VALUES
    ('T1','P100'), ('T1','P200'), ('T2','P100');

CREATE TEMP TABLE dq_demo_price_periods (
    period_id TEXT PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    sku TEXT NOT NULL,
    valid_from TIMESTAMPTZ NOT NULL,
    valid_to TIMESTAMPTZ,
    price_vnd BIGINT NOT NULL CHECK (price_vnd >= 0),
    FOREIGN KEY (tenant_id, sku)
        REFERENCES dq_demo_skus (tenant_id, sku),
    CHECK (valid_to IS NULL OR valid_to > valid_from)
);

INSERT INTO dq_demo_price_periods
    (period_id,tenant_id,sku,valid_from,valid_to,price_vnd)
VALUES
('P100-A','T1','P100',
 TIMESTAMPTZ '2026-12-01 00:00+07',
 TIMESTAMPTZ '2026-12-05 00:00+07',100000),
('P100-B','T1','P100',
 TIMESTAMPTZ '2026-12-05 00:00+07',
 TIMESTAMPTZ '2026-12-10 00:00+07',110000),
('P100-C','T1','P100',
 TIMESTAMPTZ '2026-12-09 00:00+07',
 TIMESTAMPTZ '2026-12-12 00:00+07',120000),
('P100-D','T1','P100',
 TIMESTAMPTZ '2026-12-14 00:00+07',NULL,130000),
('P200-A','T1','P200',
 TIMESTAMPTZ '2026-12-01 00:00+07',
 TIMESTAMPTZ '2026-12-04 00:00+07',200000),
('P200-B','T1','P200',
 TIMESTAMPTZ '2026-12-06 00:00+07',
 TIMESTAMPTZ '2026-12-09 00:00+07',210000),
('P200-C','T1','P200',
 TIMESTAMPTZ '2026-12-09 00:00+07',
 TIMESTAMPTZ '2026-12-11 00:00+07',220000),
('P200-D','T1','P200',
 TIMESTAMPTZ '2026-12-11 00:00+07',NULL,230000),
('T2-A','T2','P100',
 TIMESTAMPTZ '2026-12-01 00:00+07',NULL,300000);

CREATE TEMP TABLE dq_demo_orders (
    order_id TEXT PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    sku TEXT NOT NULL,
    event_at TIMESTAMPTZ
);

INSERT INTO dq_demo_orders
    (order_id,tenant_id,sku,event_at)
VALUES
('Q01','T1','P100',TIMESTAMPTZ '2026-12-04 12:00+07'),
('Q02','T1','P100',TIMESTAMPTZ '2026-12-05 00:00+07'),
('Q03','T1','P100',TIMESTAMPTZ '2026-12-09 12:00+07'),
('Q04','T1','P100',TIMESTAMPTZ '2026-12-13 12:00+07'),
('Q05','T1','P100',TIMESTAMPTZ '2026-12-14 00:00+07'),
('Q06','T1','P200',TIMESTAMPTZ '2026-12-05 12:00+07'),
('Q07','T1','P200',TIMESTAMPTZ '2026-12-09 00:00+07'),
('Q08','T2','P100',TIMESTAMPTZ '2026-12-09 12:00+07'),
('Q09','T1','P200',TIMESTAMPTZ '2026-12-01 00:00+07'),
('Q10','T1','P999',TIMESTAMPTZ '2026-12-09 12:00+07');
~~~

Bảng demo đã chặn `valid_to <= valid_from` bằng `CHECK`. Với **bảng staging chưa kiểm tra** (ví dụ `stg_price_periods` thực tế), phải lọc/quarantine các khoảng không hợp lệ **trước** kiểm tra overlap và gap:

~~~sql
-- Truy vấn tham khảo nếu đã có bảng staging:
SELECT *
FROM stg_price_periods
WHERE valid_from IS NULL
   OR (valid_to IS NOT NULL AND valid_to <= valid_from);
~~~

Nếu `valid_from` sai định dạng, phải bắt lỗi ngay từ quá trình parse/ingestion; một truy vấn trên `timestamptz` đã được parse không còn tìm được raw input bất hợp lệ.

## 8. PostgreSQL: tìm mọi cặp interval overlap

`tstzrange(valid_from, valid_to, '[)')` mô tả khoảng hiệu lực nửa mở. Toán tử **`&&`** kiểm tra hai range giao nhau. Toán tử **`*`** trả về phần giao của hai range.

~~~sql
SELECT
    a.tenant_id, a.sku,
    a.period_id AS left_id,
    b.period_id AS right_id,
    tstzrange(a.valid_from, a.valid_to, '[)')
      * tstzrange(b.valid_from, b.valid_to, '[)')
      AS overlap_window
FROM dq_demo_price_periods AS a
JOIN dq_demo_price_periods AS b
  ON a.tenant_id = b.tenant_id
 AND a.sku = b.sku
 AND a.period_id < b.period_id
 AND tstzrange(a.valid_from, a.valid_to, '[)')
       && tstzrange(b.valid_from, b.valid_to, '[)')
ORDER BY a.tenant_id, a.sku, a.period_id, b.period_id;
~~~

Kết quả chỉ một cặp:

| Key | left_id | right_id | Phần giao |
|---|---|---|---|
| T1/P100 | P100-B | P100-C | `[09/12 00:00+07,10/12 00:00+07)` |

Điều kiện `a.period_id < b.period_id` ngăn so cùng một dòng với chính nó và ngăn đếm (A,B) cùng (B,A) hai lần. Khi bảng lớn, cần index/range operator và đánh giá chi phí; self-join trực tiếp trên nhiều năm lịch sử có thể rất nặng.

### 8.1. Vì sao chỉ kiểm tra hàng kề nhau chưa đủ?

Một khóa có:

- A `[01/12,20/12)`
- B `[03/12,05/12)`
- C `[06/12,08/12)`

B và C không overlap, nhưng **A/B và A/C đều overlap**. Nếu chỉ dùng `LAG(valid_to)` trong thứ tự `valid_from`, C có thể chỉ nhìn end=05/12 của B và **bỏ qua** A vẫn kéo dài tới 20/12.

Muốn liệt kê **tất cả cặp overlap**, dùng self-join/range query. Khi dò **gap của vùng được bao phủ**, phải dùng **max(end) của mọi khoảng phía trước** chứ không chỉ end của dòng ngay trước.

## 9. PostgreSQL: tìm gap bằng running maximum và coverage horizon

Truy vấn sau giả định cả ba khóa cần được bao phủ trong **`[01/12 00:00+07,16/12 00:00+07)`**. Các interval được **cắt về horizon** rồi sắp theo đầu. `previous_covered_to` chứa **điểm cuối xa nhất của tất cả khoảng trước dòng hiện tại**.

~~~sql
WITH expected AS (
    SELECT
        s.tenant_id, s.sku,
        TIMESTAMPTZ '2026-12-01 00:00+07' AS required_from,
        TIMESTAMPTZ '2026-12-16 00:00+07' AS required_to
    FROM dq_demo_skus AS s
),
clipped AS (
    SELECT
        e.tenant_id, e.sku,
        e.required_from, e.required_to, p.period_id,
        GREATEST(p.valid_from, e.required_from) AS segment_from,
        LEAST(
            COALESCE(p.valid_to, e.required_to),
            e.required_to
        ) AS segment_to
    FROM expected AS e
    JOIN dq_demo_price_periods AS p
      ON p.tenant_id = e.tenant_id AND p.sku = e.sku
     AND p.valid_from < e.required_to
     AND (p.valid_to IS NULL OR p.valid_to > e.required_from)
),
ordered AS (
    SELECT c.*,
        MAX(segment_to) OVER (
            PARTITION BY tenant_id, sku
            ORDER BY segment_from, segment_to, period_id
            ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
        ) AS previous_covered_to
    FROM clipped AS c
),
gaps_before_segments AS (
    SELECT
        tenant_id, sku,
        COALESCE(previous_covered_to, required_from) AS gap_from,
        segment_from AS gap_to
    FROM ordered
    WHERE segment_from >
          COALESCE(previous_covered_to, required_from)
),
gaps_at_end AS (
    SELECT
        e.tenant_id, e.sku,
        COALESCE(MAX(c.segment_to), e.required_from) AS gap_from,
        e.required_to AS gap_to
    FROM expected AS e
    LEFT JOIN clipped AS c
      ON c.tenant_id = e.tenant_id AND c.sku = e.sku
    GROUP BY e.tenant_id,e.sku,e.required_from,e.required_to
    HAVING COALESCE(MAX(c.segment_to), e.required_from)
           < e.required_to
),
all_gaps AS (
    SELECT * FROM gaps_before_segments
    UNION ALL
    SELECT * FROM gaps_at_end
)
SELECT
    tenant_id, sku, gap_from, gap_to,
    EXTRACT(EPOCH FROM gap_to - gap_from) / 3600.0 AS gap_hours
FROM all_gaps
ORDER BY tenant_id, sku, gap_from;
~~~

Kết quả mong đợi:

| tenant_id | sku | gap_from | gap_to | gap_hours |
|---|---|---|---|---:|
| T1 | P100 | 12/12 00:00+07 | 14/12 00:00+07 | **48** |
| T1 | P200 | 04/12 00:00+07 | 06/12 00:00+07 | **48** |

**Lý do dùng running maximum:** nếu một interval dài bao phủ interval ngắn, `MAX(segment_to)` vẫn giữ biên xa nhất của các khoảng đã xem và không báo một gap giả giữa hai khoảng ngắn.

Truy vấn cũng phát hiện:

- **Gap đầu horizon**: phiên bản đầu bắt đầu sau `required_from`.
- **Gap cuối horizon**: phiên bản cuối kết thúc trước `required_to`.
- **Khóa không có interval nào**: `gaps_at_end` báo toàn bộ horizon bị thiếu.

Horizon **phải do nghiệp vụ định nghĩa**. Nếu SKU chỉ được yêu cầu có giá từ lúc mở bán `launched_at`, đặt `required_from` cho từng SKU theo mốc này; không đánh dấu các ngày trước mở bán là lỗi.

**Cảnh báo timezone:** ví dụ UTC+07 không đổi DST nên 2 ngày đúng 48 giờ. Với timezone có thay đổi giờ mùa hè, số **giờ thực tế** của một khoảng hai ngày lịch có thể không bằng 48. Đặt KPI theo giờ hay ngày lịch phải rõ ràng.

## 10. PostgreSQL: temporal join một event với phiên bản hiệu lực

Điều kiện tham chiếu tại `event_at`:

~~~sql
o.tenant_id = p.tenant_id
AND o.sku = p.sku
AND o.event_at >= p.valid_from
AND (p.valid_to IS NULL OR o.event_at < p.valid_to)
~~~

Cần dùng `LEFT JOIN` để giữ cả những đơn không khớp; đếm **số phiên bản**, không chỉ lấy một dòng.

~~~sql
WITH horizon AS (
    SELECT
        TIMESTAMPTZ '2026-12-01 00:00+07' AS from_at,
        TIMESTAMPTZ '2026-12-16 00:00+07' AS to_at
),
matched AS (
    SELECT
        o.order_id, o.tenant_id, o.sku, o.event_at,
        (s.sku IS NOT NULL) AS master_exists,
        COUNT(p.period_id) AS matching_versions,
        STRING_AGG(p.period_id, ', ' ORDER BY p.period_id)
            AS matching_period_ids
    FROM dq_demo_orders AS o
    LEFT JOIN dq_demo_skus AS s
      ON s.tenant_id = o.tenant_id AND s.sku = o.sku
    LEFT JOIN dq_demo_price_periods AS p
      ON p.tenant_id = o.tenant_id
     AND p.sku = o.sku
     AND o.event_at >= p.valid_from
     AND (p.valid_to IS NULL OR o.event_at < p.valid_to)
    GROUP BY o.order_id,o.tenant_id,o.sku,o.event_at,s.sku
),
classified AS (
    SELECT m.*,
        CASE
            WHEN m.event_at IS NULL THEN 'UNKNOWN'
            WHEN m.event_at < h.from_at
              OR m.event_at >= h.to_at THEN 'NOT_APPLICABLE'
            WHEN NOT m.master_exists THEN 'FAIL'
            WHEN m.matching_versions <> 1 THEN 'FAIL'
            ELSE 'PASS'
        END AS outcome,
        CASE
            WHEN m.event_at IS NULL THEN 'EVENT_TIME_MISSING'
            WHEN m.event_at < h.from_at
              OR m.event_at >= h.to_at THEN 'OUTSIDE_HORIZON'
            WHEN NOT m.master_exists THEN 'MISSING_MASTER_KEY'
            WHEN m.matching_versions = 0
                THEN 'EFFECTIVE_REFERENCE_GAP'
            WHEN m.matching_versions > 1
                THEN 'AMBIGUOUS_REFERENCE'
            ELSE 'MATCH'
        END AS reason_code
    FROM matched AS m CROSS JOIN horizon AS h
)
SELECT
    order_id, matching_versions, matching_period_ids,
    outcome, reason_code
FROM classified
ORDER BY order_id;
~~~

Kết quả:

| order_id | matches | period IDs | outcome | reason |
|---|---:|---|---|---|
| Q01 | 1 | P100-A | PASS | MATCH |
| Q02 | 1 | P100-B | PASS | MATCH |
| Q03 | 2 | P100-B, P100-C | FAIL | AMBIGUOUS_REFERENCE |
| Q04 | 0 | NULL | FAIL | EFFECTIVE_REFERENCE_GAP |
| Q05 | 1 | P100-D | PASS | MATCH |
| Q06 | 0 | NULL | FAIL | EFFECTIVE_REFERENCE_GAP |
| Q07 | 1 | P200-C | PASS | MATCH |
| Q08 | 1 | T2-A | PASS | MATCH |
| Q09 | 1 | P200-A | PASS | MATCH |
| Q10 | 0 | NULL | FAIL | MISSING_MASTER_KEY |

**Không dùng INNER JOIN** rồi tính tỷ lệ hợp lệ trên những dòng còn lại: các giao dịch không tìm được tham chiếu sẽ biến mất, khiến tỷ lệ PASS tăng giả tạo. `LEFT JOIN` và `COUNT(p.period_id)` cho phép giữ cả các trường hợp không khớp.

### 10.1. Tổng hợp đúng tử số, mẫu số và độ phủ

Giữ nguyên ba CTE `horizon`, `matched`, `classified` ở trên, thay `SELECT` cuối bằng:

~~~sql
SELECT
    COUNT(*) FILTER (
        WHERE outcome <> 'NOT_APPLICABLE'
    ) AS attempted_checks,
    COUNT(*) FILTER (WHERE outcome = 'PASS') AS passed,
    COUNT(*) FILTER (WHERE outcome = 'FAIL') AS failed,
    COUNT(*) FILTER (WHERE outcome = 'UNKNOWN') AS unknown,
    COUNT(*) FILTER (
        WHERE reason_code = 'EFFECTIVE_REFERENCE_GAP'
    ) AS gap_events,
    COUNT(*) FILTER (
        WHERE reason_code = 'AMBIGUOUS_REFERENCE'
    ) AS ambiguous_events,
    COUNT(*) FILTER (
        WHERE reason_code = 'MISSING_MASTER_KEY'
    ) AS missing_master_events,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE outcome = 'PASS')
        / NULLIF(COUNT(*) FILTER (
            WHERE outcome IN ('PASS','FAIL')
        ), 0), 2
    ) AS exactly_one_match_pct,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE outcome IN ('PASS','FAIL')
        ) / NULLIF(COUNT(*) FILTER (
            WHERE outcome IN ('PASS','FAIL','UNKNOWN')
        ), 0), 2
    ) AS evaluation_coverage_pct
FROM classified;
~~~

Kết quả: **attempted_checks=10**, **passed=6**, **failed=4**, **unknown=0**, **gap_events=2**, **ambiguous_events=1**, **missing_master_events=1**, **exactly_one_match_pct=60.00**, **evaluation_coverage_pct=100.00**.

Khi thiếu `event_at`, event được ghi **UNKNOWN**, không lấy timestamp nạp để thay thế mà không có chính sách. Nếu mẫu số PASS+FAIL bằng 0, tỷ lệ là **N/A**; không tự báo 100%. Event ngoài horizon thuộc NOT_APPLICABLE và không góp vào mẫu số.

## 11. PostgreSQL: ngăn overlap ngay tại lúc ghi

Tìm lỗi sau khi ghi dữ liệu là cần thiết, nhưng có thể **ngăn chồng lấn** khi bảng nghiệp vụ chỉ cho phép **một** bản giá hiệu lực trên mỗi `(tenant_id,sku)` nhờ **exclusion constraint**.

~~~sql
-- Chạy trên database thử nghiệm có quyền phù hợp.
CREATE EXTENSION IF NOT EXISTS btree_gist;

CREATE TABLE dq_demo_price_periods_protected (
    period_id TEXT PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    sku TEXT NOT NULL,
    valid_from TIMESTAMPTZ NOT NULL,
    valid_to TIMESTAMPTZ,
    price_vnd BIGINT NOT NULL CHECK (price_vnd >= 0),
    CHECK (valid_to IS NULL OR valid_to > valid_from),
    EXCLUDE USING gist (
        tenant_id WITH =,
        sku WITH =,
        tstzrange(valid_from, valid_to, '[)') WITH &&
    ) DEFERRABLE INITIALLY IMMEDIATE
);
~~~

Ràng buộc bảo đảm:

- Cùng `tenant_id,sku`: hai phiên bản **không có phần giao** khác rỗng.
- Hai phiên bản **tiếp giáp** được phép.
- `valid_to=NULL` là range mở về phía trên, nên không thể thêm phiên bản khác cùng key bắt đầu bên trong khoảng còn mở.
- Có thể lên kế hoạch transaction thay nhiều interval cùng lúc bằng ràng buộc `DEFERRABLE`, nhưng trạng thái cuối transaction vẫn phải không overlap.

**Không áp constraint này lên bảng mẫu `dq_demo_price_periods` còn overlap P100-B/C**: dữ liệu lỗi sẽ khiến việc thêm constraint thất bại. Trong production, phải profiling, đối soát chứng cứ và migration trước.

**Ràng buộc chống overlap không kiểm tra gap**. A `[01/12,04/12)` và B `[06/12,09/12)` đều không vi phạm EXCLUDE, nhưng có gap `[04/12,06/12)`. Coverage liên tục cần một rule riêng dựa trên horizon kỳ vọng.

Nếu có nhiều giá hợp lệ theo `price_type`, `channel` hoặc `region`, thêm đúng các thuộc tính ấy vào business key/exclusion policy. Không mở rộng tùy ý chỉ để constraint ngừng phát hiện xung đột thật.

## 12. Java 17: quét interval và kiểm tra giao dịch

Java nên dùng `Instant` hoặc `OffsetDateTime` để so sánh **thời điểm tuyệt đối**; không so chuỗi ngày hoặc trừ 1 giây ở biên. Ví dụ dưới dùng **chính 9 phiên bản và 10 giao dịch**, và quét các interval theo từng khóa.

~~~java
import java.time.Instant;
import java.time.Duration;
import java.time.OffsetDateTime;
import java.util.Comparator;
import java.util.List;
import java.util.Set;
import java.util.TreeSet;

public final class TemporalReferenceCheck {
    record Key(String tenant, String sku) implements Comparable<Key> {
        @Override
        public int compareTo(Key other) {
            int first = tenant.compareTo(other.tenant);
            return first != 0 ? first : sku.compareTo(other.sku);
        }
    }

    record Period(
        String id, Key key, Instant from,
        Instant toExclusive, long priceVnd
    ) {}

    record OrderEvent(
        String id, Key key, Instant eventAt
    ) {}

    record Result(String outcome, String reason, int matches) {}

    static Instant at(int day, String time) {
        return OffsetDateTime.parse(String.format(
            "2026-12-%02dT%s:00+07:00", day, time)).toInstant();
    }

    static Period period(
            String id, String tenant, String sku,
            int fromDay, Integer toDay, long price) {
        return new Period(
            id, new Key(tenant, sku), at(fromDay, "00:00"),
            toDay == null ? null : at(toDay, "00:00"), price);
    }

    static OrderEvent order(
            String id, String tenant, String sku,
            int day, String time) {
        return new OrderEvent(
            id, new Key(tenant, sku), at(day, time));
    }

    static boolean contains(Period p, Instant t) {
        return !t.isBefore(p.from())
            && (p.toExclusive() == null || t.isBefore(p.toExclusive()));
    }

    static Result check(
            OrderEvent o, Set<Key> catalog,
            List<Period> periods, Instant start, Instant end) {
        if (o.eventAt() == null) {
            return new Result("UNKNOWN", "EVENT_TIME_MISSING", 0);
        }
        if (o.eventAt().isBefore(start)
                || !o.eventAt().isBefore(end)) {
            return new Result("NOT_APPLICABLE", "OUTSIDE_HORIZON", 0);
        }
        if (!catalog.contains(o.key())) {
            return new Result("FAIL", "MISSING_MASTER_KEY", 0);
        }
        int n = (int) periods.stream()
            .filter(p -> p.key().equals(o.key()))
            .filter(p -> contains(p, o.eventAt()))
            .count();
        if (n == 0) {
            return new Result("FAIL", "EFFECTIVE_REFERENCE_GAP", 0);
        }
        if (n > 1) {
            return new Result("FAIL", "AMBIGUOUS_REFERENCE", n);
        }
        return new Result("PASS", "MATCH", 1);
    }

    // Xét vùng đã được bao phủ; khi có interval lồng nhau,
    // cursor là max(end) đã thấy, không phải end của dòng trước.
    static void scanCoverage(
            Key key, List<Period> periods,
            Instant start, Instant end) {
        List<Period> relevant = periods.stream()
            .filter(p -> p.key().equals(key))
            .filter(p -> p.from().isBefore(end))
            .filter(p -> p.toExclusive() == null
                || p.toExclusive().isAfter(start))
            .sorted(Comparator.comparing(Period::from))
            .toList();

        Instant cursor = start;
        for (Period p : relevant) {
            Instant a = p.from().isAfter(start) ? p.from() : start;
            Instant b = p.toExclusive() == null
                || p.toExclusive().isAfter(end)
                ? end : p.toExclusive();

            if (!b.isAfter(a)) continue;

            if (a.isAfter(cursor)) {
                System.out.printf("GAP %s/%s hours=%d%n",
                    key.tenant(), key.sku(),
                    Duration.between(cursor, a).toHours());
            } else if (a.isBefore(cursor)) {
                Instant overlapEnd = b.isBefore(cursor) ? b : cursor;
                if (overlapEnd.isAfter(a)) {
                    System.out.printf("OVERLAP %s/%s hours=%d%n",
                        key.tenant(), key.sku(),
                        Duration.between(a, overlapEnd).toHours());
                }
            }
            if (b.isAfter(cursor)) cursor = b;
        }
        if (cursor.isBefore(end)) {
            System.out.printf("GAP %s/%s hours=%d%n",
                key.tenant(), key.sku(),
                Duration.between(cursor, end).toHours());
        }
    }

    public static void main(String[] args) {
        Instant start = at(1, "00:00");
        Instant end = at(16, "00:00");

        Set<Key> catalog = new TreeSet<>(Set.of(
            new Key("T1","P100"),
            new Key("T1","P200"),
            new Key("T2","P100")
        ));

        List<Period> periods = List.of(
            period("P100-A","T1","P100",1,5,100000),
            period("P100-B","T1","P100",5,10,110000),
            period("P100-C","T1","P100",9,12,120000),
            period("P100-D","T1","P100",14,null,130000),

            period("P200-A","T1","P200",1,4,200000),
            period("P200-B","T1","P200",6,9,210000),
            period("P200-C","T1","P200",9,11,220000),
            period("P200-D","T1","P200",11,null,230000),

            period("T2-A","T2","P100",1,null,300000)
        );

        List<OrderEvent> events = List.of(
            order("Q01","T1","P100",4,"12:00"),
            order("Q02","T1","P100",5,"00:00"),
            order("Q03","T1","P100",9,"12:00"),
            order("Q04","T1","P100",13,"12:00"),
            order("Q05","T1","P100",14,"00:00"),
            order("Q06","T1","P200",5,"12:00"),
            order("Q07","T1","P200",9,"00:00"),
            order("Q08","T2","P100",9,"12:00"),
            order("Q09","T1","P200",1,"00:00"),
            order("Q10","T1","P999",9,"12:00")
        );

        for (Key key : catalog) {
            scanCoverage(key, periods, start, end);
        }

        int passed = 0, failed = 0, unknown = 0;
        for (OrderEvent o : events) {
            Result r = check(o, catalog, periods, start, end);
            System.out.printf("%s matches=%d %s %s%n",
                o.id(), r.matches(), r.outcome(), r.reason());
            switch (r.outcome()) {
                case "PASS" -> passed++;
                case "FAIL" -> failed++;
                case "UNKNOWN" -> unknown++;
                default -> { } // NOT_APPLICABLE
            }
        }
        System.out.printf("pass=%d fail=%d unknown=%d%n",
            passed, failed, unknown);
    }
}
~~~

Kết quả mong đợi:

~~~text
OVERLAP T1/P100 hours=24
GAP T1/P100 hours=48
GAP T1/P200 hours=48
Q01 matches=1 PASS MATCH
Q02 matches=1 PASS MATCH
Q03 matches=2 FAIL AMBIGUOUS_REFERENCE
Q04 matches=0 FAIL EFFECTIVE_REFERENCE_GAP
Q05 matches=1 PASS MATCH
Q06 matches=0 FAIL EFFECTIVE_REFERENCE_GAP
Q07 matches=1 PASS MATCH
Q08 matches=1 PASS MATCH
Q09 matches=1 PASS MATCH
Q10 matches=0 FAIL MISSING_MASTER_KEY
pass=6 fail=4 unknown=0
~~~

Giới hạn:

- Mã giả định interval hợp lệ và catalog đầy đủ theo hợp đồng. Production phải chặn `from=NULL`, `end<=from`, khóa sai và timestamp parse lỗi.
- `scanCoverage` báo overlap so với **phần thời gian đã bao phủ**, không nhằm liệt kê tất cả **cặp chứng cứ overlap**. Dùng pairwise check như SQL mục 8 khi cần danh sách cặp.
- `Duration.toHours()` chỉ trả giờ nguyên; nếu có phút/giây, phải dùng đơn vị/phép làm tròn không làm mất độ chính xác.
- Mỗi nguồn thực cần **snapshot/as-of** và quy trình version để không phân loại dựa vào dữ liệu đã sửa trong lúc đang kiểm tra.
- Nếu nghiệp vụ cho phép nhiều giá, phải đổi grain/selection policy, không ép mọi giao dịch có một bản giá.

## 13. Các tình huống thực tế dễ gây sai lệch

### 13.1. Khoảng trống ở đầu và cuối

Nếu sản phẩm chỉ mở bán ngày 05/12, khoảng [01/12,05/12) không cần có giá theo chính sách từ ngày mở bán. Hợp đồng phải đặt **`required_from=launched_at`**, thay vì tự áp horizon chung 01/12.

Ngược lại, nếu SKU đã hoạt động từ 01/12 nhưng bản giá đầu bắt đầu 05/12, đây là **leading gap**. Nếu một bản giá hết hạn 12/12 mà quy tắc yêu cầu tới 16/12, đó là **trailing gap**. Không tự chuyển `valid_to` sang NULL để che vấn đề.

### 13.2. Khoảng lồng nhau

A `[01/12,16/12)`, B `[04/12,06/12)`, C `[08/12,10/12)`: **không có gap** trong horizon, vì A bao phủ toàn bộ. Tuy nhiên có overlap **A/B và A/C**. Dùng `LAG(end)` của B để kiểm tra C sẽ báo giả gap [06/12,08/12); chạy **MAX(end) theo lịch sử trước đó** sẽ tránh lỗi này.

### 13.3. Sửa hiệu lực hồi tố

Bảng giá có thể được sửa ngày 11/12 với `valid_from=09/12`, tác động giao dịch 09–10/12. Nếu chỉ lưu bảng hiện hành, khi chạy lại một báo cáo chốt ngày 10/12, dữ liệu được tham chiếu **khác bản đã dùng lúc chốt**.

Cần phân biệt:

- **Valid time:** thời điểm giá được tuyên bố có hiệu lực trong nghiệp vụ.
- **System/transaction time:** thời điểm phiên bản/correction thực sự được ghi nhận.
- **Evaluated at:** snapshot mà quy tắc DATA_QUALITY nhìn thấy khi kết luận.

Lưu `reference_version`, `committed_at`, `snapshot_id`, `rule_version` và `result_version`. Nếu correction được duyệt khiến số liệu đã công bố đổi, có thể phát hành bản **RESTATED** có chứng cứ, không sửa lặng lẽ kết luận cũ.

### 13.4. Nguồn giá mâu thuẫn và thời gian đến muộn

Một nguồn có thể copy giá từ nguồn khác; hai giá giống nhau không chứng minh cả hai chính xác. Khi nguồn có thẩm quyền gửi bản điều chỉnh nhưng lịch sử hiệu lực chồng lấn, phải đối chiếu chứng từ và quan hệ **SUPERSEDES/REVOKED**. Không chọn giá khớp sẵn với đơn chỉ để tăng KPI.

Sự kiện hoặc bản giá đến muộn có thể khiến gap **tạm thời** trước khi backfill. Vì vậy:

- Chấm **PROVISIONAL** khi chưa đủ manifest/checkpoint/watermark và thời hạn chờ.
- Chỉ chốt **FINAL** theo hợp đồng hoàn tất của nguồn.
- Nếu có late event sau chốt, tính lại và lưu **result_version/RESTATED**.
- Đo riêng **timeliness** của sự kiện/phiên bản và **completeness** của lịch sử; không coi mọi gap ngay lập tức là bằng chứng mất dữ liệu vĩnh viễn.

### 13.5. NULL, sentinel và thời gian hiệu lực

Một số nguồn dùng `9999-12-31` làm giá trị kết thúc “vô hạn”. Việc chuẩn hóa thành NULL phải có contract/version và bảo vệ lỗi timezone. Nếu NULL nghĩa là **chưa xác định ngày hết hạn**, temporal join vượt mốc đã phê duyệt có thể là **UNKNOWN**, không phải PASS.

Khoảng thời gian xét theo UTC, giờ địa phương và **ngày nghiệp vụ** có thể có kết quả khác nhau nếu nguồn định nghĩa không đồng nhất. Phải chốt timezone ở tầng parse, không tự trừ cộng offset vì tưởng dữ liệu đến từ cùng khu vực.

## 14. Tách chỉ số để giám sát đúng nguyên nhân

| Chỉ số | Công thức | Ý nghĩa |
|---|---|---|
| **Overlap pair count** | Số cặp interval cùng key có giao khác rỗng | Số xung đột khoảng |
| **Overlap-affected key rate** | Số key có ít nhất một overlap / key đủ điều kiện | Phạm vi key bị ảnh hưởng |
| **Required gap segment count** | Số đoạn không được bao phủ trong horizon bắt buộc | Mức đứt quãng của lịch sử |
| **Gap-duration per key** | Tổng độ dài gap sau clip/hợp khoảng | Thời lượng thiếu theo key |
| **Exactly-one temporal match rate** | Event PASS / (event PASS + FAIL) | Tỷ lệ giao dịch có đúng một cha hiệu lực |
| **Temporal evaluation coverage** | (PASS+FAIL) / (PASS+FAIL+UNKNOWN) | Mức có đủ thông tin để chấm |
| **Missing master count** | Số event không có khóa cha | Lỗi danh mục, khác lỗi gap |
| **Gap-affected event count** | Event có master nhưng không có bản tham chiếu hiệu lực | Tác động của các đoạn trống |
| **Ambiguous event count** | Event ghép nhiều hơn một bản giá khi policy yêu cầu một | Rủi ro chọn nhầm giá |
| **Invalid interval count** | Số khoảng rỗng/ngược/thiếu biên bắt buộc | Lỗi validity ở tầng phiên bản |
| **Retroactive correction count** | Bản sửa lịch sử có valid time trước mốc commit | Rủi ro thay đổi báo cáo đã chốt |

Trong ví dụ, **1 cặp overlap** nhưng **1 event Q03** bị mơ hồ; **2 gap**, **2 event** rơi vào gap. Một overlap chỉ kéo dài vài phút nhưng trùng thời điểm hàng nghìn giao dịch có thể có rủi ro cao hơn overlap dài nhiều ngày không có giao dịch.

Dashboard phải công bố **mẫu số, gian thời gian, timezone, dataset, snapshot, rule version và loại lỗi**. Không công bố 100% PASS trong nhóm đã chấm khi còn phần lớn event thiếu `event_at`; phải báo **coverage**.

### 14.1. Gợi ý cảnh báo

- **CRITICAL:** một giao dịch tài chính có hai giá/điều khoản cùng có thẩm quyền trong cùng thời điểm, không có quy tắc lựa chọn.
- **HIGH:** có gap bắt buộc trên SKU đang bán và đã phát sinh giao dịch không ghép được giá.
- **WARNING:** overlap/gap mới phát hiện ở kỳ PROVISIONAL hoặc nguồn gửi muộn đang chờ SLA.
- **UNKNOWN:** thiếu event time, snapshot hoặc chứng cứ để chấm.

Ngưỡng và hành động cần được chủ nghiệp vụ phê duyệt, không mặc định mọi overlap phải chặn toàn pipeline.

## 15. Metadata, bằng chứng và reason_code

Lưu kết quả kiểm tra có thể tái lập theo từng khóa và event:

| Nhóm | Trường minh họa |
|---|---|
| Định danh | `finding_id`, `run_id`, `tenant_id`, `sku`, `order_id/event_id` |
| Khoảng | `valid_from`, `valid_to`, `gap_from/to`, `overlap_from/to` |
| Nguồn | `period_id`, `source_system`, `reference_ids`, `lineage_ref` |
| Hợp đồng | `coverage_policy`, `required_from/to`, `rule_id/version`, `price_type` |
| Thời gian | `event_at`, `ingested_at`, `evaluated_at`, `snapshot_id`, `timezone` |
| Kết quả | `matching_versions`, `outcome`, `reason_code`, `gap_seconds` |
| Xử lý | `owner`, `review_status`, `approved_by`, `result_version` |

Reason code gợi ý:

- `INVALID_INTERVAL`: end <= start hoặc parse timestamp lỗi.
- `OVERLAPPING_EFFECTIVE_PERIODS`: có hai khoảng chồng lấn.
- `REQUIRED_COVERAGE_GAP`: thiếu khoảng trong horizon bắt buộc.
- `EFFECTIVE_REFERENCE_GAP`: event không có phiên bản tham chiếu hợp lệ.
- `AMBIGUOUS_REFERENCE`: event ghép nhiều hơn một phiên bản không được phép.
- `MISSING_MASTER_KEY`: thiếu mã cha trong catalog.
- `EVENT_TIME_MISSING`: event không có timestamp để tra.
- `OUTSIDE_HORIZON`: sự kiện ngoài tập áp dụng.
- `REFERENCE_SNAPSHOT_UNAVAILABLE`: thiếu lịch sử để tái lập kết luận.

Không ghi thông tin khách hàng nhạy cảm nguyên văn vào log chỉ để lưu một finding; có thể dùng hash, ID và tham chiếu bằng chứng được kiểm soát quyền truy cập.

## 16. Quy trình xử lý khi phát hiện bất thường

~~~mermaid
flowchart TD
    A["Raw phiên bản hiệu lực + catalog expected"] --> B["Kiểm tra khóa, thời gian và grain"]
    B --> C{"Interval hợp lệ?"}
    C -- "Không" --> X["Quarantine INVALID_INTERVAL"]
    C -- "Có" --> D["Clip vào horizon và nhóm theo key"]
    D --> E["Dò overlap và gap"]
    E --> F["Temporal join theo event_at"]
    F --> G{"Số phiên bản hợp lệ"}
    G -- "0" --> H["MISSING_MASTER / EFFECTIVE_GAP"]
    G -- ">1" --> I["AMBIGUOUS_REFERENCE / REVIEW"]
    G -- "1" --> J["PASS"]
    X --> K["Ghi finding và evidence"]
    H --> K
    I --> K
    J --> K
    K --> L["Owner xác minh và sửa có phiên bản"]
    L --> M["Đối soát downstream, backfill, giám sát"]
~~~

Cách xử lý:

1. **Xác nhận grain và policy**: một giá trên mỗi SKU hay nhiều giá theo kênh? Có thực sự yêu cầu liên tục không?
2. **Đối chiếu tính hợp lệ** của interval, timezone và các biên nửa mở; bảo đảm dữ liệu đã được decode/parse đúng.
3. **Kiểm tra nguồn có thẩm quyền**, approval, phiên bản, quan hệ supersession và lý do sửa hồi tố.
4. **Tạm giữ tác động nhạy cảm** nếu temporal join trả 0 hoặc >1 trong nghiệp vụ cần chính xác một tham chiếu.
5. **Không tự chọn MIN/MAX price hoặc tự kéo dài end để lấp gap** khi chưa có bằng chứng.
6. **Sửa có phê duyệt**, tạo correction version, giữ raw/source evidence và audit.
7. **Dò các đơn bị ảnh hưởng**, tính lại thống kê và các báo cáo đã dùng giá cũ nếu cần.
8. **Phát hành kết quả mới có version**, giữ snapshot và finding cũ để tái lập.
9. **Ngăn tái diễn** bằng ràng buộc overlap, giám sát gap và kiểm thử các điểm biên.

## 17. Lỗi thiết kế thường gặp

| Cách làm sai | Vì sao sai | Cách thay thế |
|---|---|---|
| `BETWEEN from AND to` khi hai interval tiếp giáp | Cả hai biên đóng làm một event khớp hai dòng | Dùng khoảng `[)` |
| `valid_to=NULL` tự hiểu là hết hiệu lực | Có thể là upper bound mở | Chính sách NULL được xác nhận |
| Chỉ dùng `LAG(end)` để tìm gap | Có thể tạo gap giả khi interval lồng nhau | Running MAX end |
| Chỉ xét các dòng kề nhau để tìm overlap | Bỏ cặp không kề nhưng chồng lấn | Self-join với `&&` |
| Lấy horizon từ dữ liệu thực có | Che gap đầu và cuối | Expected coverage từ hợp đồng |
| JOIN chỉ theo SKU | Lẫn tenant/price type | Business key đầy đủ |
| INNER JOIN để chấm temporal FK | Bỏ dòng không ghép được | LEFT JOIN và COUNT matches |
| `LIMIT 1` với tham chiếu mơ hồ | Che xung đột, có thể lấy giá sai | Gắn AMBIGUOUS và review |
| Mọi gap đều là lỗi | Có thể SPARSE_ALLOWED | Đặt continuity policy |
| Chọn giá cũ lấp gap tự động | Có thể tạo dữ liệu không chính xác | Nguồn có thẩm quyền phê duyệt |
| Dùng phiên bản hiện tại để sửa kết luận quá khứ | Mất khả năng tái lập | Snapshot/as-of, bitemporal |
| Chỉ dùng UNIQUE hoặc FK thường | Không nhận biết khoảng | EXCLUDE + coverage/temporal join |

## 18. Bài tập thực hành

Một nền tảng bảo hành lưu các phiên bản điều khoản theo `(tenant_id,plan_id)`. Trong **[01/12,16/12)**, mỗi plan đang bán phải có **đúng một phiên bản có hiệu lực tại mọi thời điểm**, và các khoảng dùng kiểu **nửa mở** theo giờ UTC+07.

| Version | Tenant/plan | Khoảng hiệu lực |
|---|---|---|
| A1 | T1/C1 | `[01/12,04/12)` |
| A2 | T1/C1 | `[04/12,07/12)` |
| A3 | T1/C1 | `[06/12,08/12)` |
| A4 | T1/C1 | `[10/12,+∞)` |
| B1 | T1/C2 | `[01/12,03/12)` |
| B2 | T1/C2 | `[05/12,09/12)` |
| B3 | T1/C2 | `[09/12,+∞)` |

Catalog có hai plan T1/C1 và T1/C2. Xét các sự kiện:

| Event | Tenant/plan | event_at |
|---|---|---|
| S1 | T1/C1 | 04/12 00:00 |
| S2 | T1/C1 | 06/12 12:00 |
| S3 | T1/C1 | 09/12 12:00 |
| S4 | T1/C2 | 04/12 12:00 |
| S5 | T1/C2 | 09/12 00:00 |
| S6 | T2/C1 | 06/12 12:00 |
| S7 | T1/C1 | NULL |
| S8 | T1/C1 | 17/12 00:00 |

**Yêu cầu**

1. Xác định các cặp interval overlap, khoảng giao và độ dài theo giờ.
2. Tìm tất cả gap trong horizon của hai plan.
3. Chấm S1–S8 theo PASS, FAIL, UNKNOWN hoặc NOT_APPLICABLE; ghi lý do.
4. Tính **verified pass rate** (PASS / PASS+FAIL) và **evaluation coverage** (PASS+FAIL / PASS+FAIL+UNKNOWN).
5. Vì sao S1, S5 ở đúng biên vẫn chỉ ghép một phiên bản?
6. Viết ý tưởng SQL phát hiện overlap/gap và giải thích tại sao `LAG(end)` có thể cho kết luận sai.
7. Nếu C2 có chính sách SPARSE_ALLOWED, gap còn là lỗi của bản điều khoản không?
8. Nếu A3 được nhận ngày 12/12 nhưng hiệu lực hồi tố từ 06/12, báo cáo chốt ngày 10/12 xử lý thế nào?
9. Tại sao S7 không thể bị kết luận EFFECTIVE_REFERENCE_GAP ngay?

### Đáp án gợi ý

1. **A2/A3 overlap `[06/12,07/12)`**, dài **24 giờ**. A1/A2, B2/B3 là hai cặp **tiếp giáp**.
2. **T1/C1 gap `[08/12,10/12)` = 48 giờ**; **T1/C2 gap `[03/12,05/12)` = 48 giờ**. Không có gap đầu/cuối horizon.
3. **S1 PASS** (A2); **S2 FAIL AMBIGUOUS_REFERENCE** (A2 và A3); **S3 FAIL EFFECTIVE_REFERENCE_GAP**; **S4 FAIL EFFECTIVE_REFERENCE_GAP**; **S5 PASS** (B3); **S6 FAIL MISSING_MASTER_KEY**; **S7 UNKNOWN EVENT_TIME_MISSING**; **S8 NOT_APPLICABLE OUTSIDE_HORIZON**.
4. Có **2 PASS, 4 FAIL, 1 UNKNOWN** và 1 NOT_APPLICABLE; pass rate **2/6 = 33,33%**; evaluation coverage **6/7 ≈ 85,71%**.
5. Vì phiên bản trước **không chứa thời điểm kết thúc** và phiên bản sau **chứa thời điểm bắt đầu**. `[)` làm biên rõ nghĩa.
6. Overlap: self-join cùng key với `tstzrange(...,'[)') && tstzrange(...,'[)')`. Gap: clip theo horizon, sắp đầu đoạn, dùng running MAX của các end trước đó; `LAG(end)` không nhớ interval dài bao phủ các interval con.
7. Không nếu chính sách cho phép khoảng trống. Tuy nhiên S4 tại thời điểm không có điều khoản phải được giải quyết riêng: có thể không được bán hoặc cần rule nghiệp vụ khác, **không tự PASS**.
8. Giữ snapshot/as-of đã chốt, lưu phiên bản correction hồi tố, đối soát các giao dịch bị ảnh hưởng; phát hành **RESTATED** nếu được phê duyệt.
9. Không biết `event_at` nên không xác định được phiên bản cần dùng; đây là lỗi completeness/validity của timestamp, còn temporal check là UNKNOWN.

## 19. Ghi nhớ

- **`[valid_from,valid_to)`** giúp các phiên bản tiếp giáp không overlap tại biên.
- **Overlap** là các khoảng cùng hiệu lực; **gap** là phần không được bao phủ trong **horizon yêu cầu**.
- **Horizon, grain, khóa và chính sách liên tục** phải có trước khi tính lỗi; không suy kỳ vọng từ dữ liệu quan sát.
- Dò **mọi cặp overlap** bằng `tstzrange` và `&&`; dò **gap** bằng running maximum sau khi clip interval.
- Một event có đúng số tham chiếu mà hợp đồng cho phép tại `event_at`; với bài này là **chính xác một**.
- PostgreSQL `EXCLUDE` có thể **ngăn overlap** nhưng không bảo đảm **không có gap**.
- Công bố PASS/FAIL/UNKNOWN/N/A, reason_code, độ phủ, snapshot và phiên bản; không tự lấp gap hoặc chọn một tham chiếu tùy tiện.

Trong **DATA_QUALITY**, kiểm tra khoảng thời gian chồng lấn và khoảng trống hiệu lực bảo vệ các phép tham chiếu theo **đúng đối tượng, đúng phiên bản và đúng thời điểm nghiệp vụ**. Kết hợp data profiling, SQL/Java, ràng buộc cơ sở dữ liệu, chính sách sửa hồi tố và giám sát có thể kiểm toán giúp bảo vệ **tính đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời** của pipeline.
