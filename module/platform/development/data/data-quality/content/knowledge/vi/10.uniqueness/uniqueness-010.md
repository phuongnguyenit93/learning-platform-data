# Ngăn ngừa trùng lặp bằng ràng buộc và tính lũy đẳng

Trong **DATA_QUALITY**, phát hiện hai dòng trùng nhau sau khi chúng đã đi vào kho dữ liệu là cần thiết, nhưng **ngăn không để cùng một thao tác tạo tác động hai lần** còn quan trọng hơn. Một yêu cầu tạo đơn có thể bị gửi lại khi mạng chập chờn; một consumer nhận lại cùng thông điệp vì chưa kịp xác nhận; một batch có thể được chạy lại sau lỗi. Nếu mỗi lần thử đều chèn thêm một bản ghi, dữ liệu sẽ vi phạm **tính duy nhất (uniqueness)**, tổng doanh thu có thể bị tính hai lần và các hệ thống downstream có thể thực hiện hành động lặp.

Hai cơ chế bảo vệ cần phối hợp:

- **Ràng buộc duy nhất (UNIQUE / PRIMARY KEY)** bảo đảm một **bất biến về dữ liệu đã lưu**: không thể có hai dòng cùng khóa trong phạm vi được định nghĩa.
- **Tính lũy đẳng (idempotency)** bảo đảm **thử lại cùng một thao tác logic** không tiếp tục tạo thêm tác động nghiệp vụ, đồng thời trả về kết quả có thể nhận biết cho bên gọi.

Bài thuộc chương **Tính duy nhất** này đi từ định nghĩa grain và khóa, thiết kế idempotency key, xử lý cạnh tranh giữa các giao dịch, đến thực hành **PostgreSQL/Java 17**, mô hình **inbox/outbox**, giám sát số lần retry và quy trình điều tra. Phạm vi toàn module **DATA_QUALITY** vẫn gồm sáu chiều **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời**: một giải pháp chống trùng tốt phải giữ đúng dữ liệu, không làm mất bản ghi hợp lệ hoặc biến lỗi nguồn thành kết quả “thành công” giả.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **trùng dữ liệu**, **lặp yêu cầu**, **phát lại thông điệp** và **bản cập nhật hợp lệ của cùng đối tượng**.
2. Xác định **grain**, phạm vi khóa và lựa chọn `PRIMARY KEY`, `UNIQUE`, chỉ mục duy nhất có điều kiện hay khóa kết hợp.
3. Giải thích vì sao **SELECT kiểm tra tồn tại rồi INSERT** không an toàn khi có nhiều request đồng thời.
4. Thiết kế một **idempotency contract** gồm phạm vi khóa, fingerprint payload, trạng thái xử lý, kết quả trả về, TTL và quy tắc dùng lại khóa.
5. Dùng **PostgreSQL** bảo vệ bất biến dữ liệu bằng giao dịch và `INSERT ... ON CONFLICT`; triển khai logic tạo đơn có thể retry bằng **Java 17 + JDBC**.
6. Xử lý phát lại trong event consumer bằng **inbox**, và phối hợp ghi dữ liệu với phát sự kiện bằng **transactional outbox**, hiểu rõ giới hạn của bảo đảm “exactly once”.
7. Đo **duplicate prevention**, replay, business-key conflict, độ phủ khóa và sự cố retry mà không làm đẹp số liệu bằng cách âm thầm xóa dữ liệu.

## 2. Trùng lặp ở những tầng nào?

Giả sử khách hàng nhấn “Đặt hàng” một lần, ứng dụng gọi API tạo đơn. Phản hồi bị mất vì mạng, nên ứng dụng gửi lại đúng yêu cầu đó.

~~~mermaid
sequenceDiagram
    participant C as Ứng dụng
    participant A as API tạo đơn
    participant D as PostgreSQL
    C->>A: POST /orders, key=K01
    A->>D: Claim key K01, tạo O101, commit
    D-->>A: Commit thành công
    Note over A,C: Phản hồi lần đầu bị mất trên mạng
    C->>A: Retry POST /orders, key=K01
    A->>D: Tra idempotency receipt K01
    D-->>A: Kết quả đã lưu: O101
    A-->>C: Trả lại kết quả O101, không tạo thêm đơn
~~~

Có ít nhất bốn loại “lặp” cần phân biệt:

| Hiện tượng | Đơn vị bị lặp | Ví dụ | Biện pháp phù hợp |
|---|---|---|---|
| **Trùng dòng snapshot** | Bản ghi trong bảng có grain một đơn | Hai dòng `(tenant_id, order_id) = (T1, O101)` | Khóa duy nhất ở DB và kiểm tra dữ liệu lịch sử |
| **Lặp cùng thao tác API** | Một ý định tạo đơn được gửi nhiều lần | Retry với cùng `Idempotency-Key: K01` | Idempotency key + lưu kết quả xử lý |
| **Phát lại sự kiện** | Cùng event được consumer xử lý nhiều lần | Broker gửi lại `event_id=EV10` | Inbox/dedup theo consumer và event identity |
| **Cập nhật hợp lệ** | Một đối tượng có nhiều phiên bản | O101 chuyển CREATED → PAID | Model history/version, không cấm mọi dòng cùng order_id |

**Không được gọi mọi lần lặp khóa nghiệp vụ là lỗi.** Với bảng `order_events`, một đơn có thể có hàng chục sự kiện khác nhau; khóa là `event_id` hoặc `(order_id, event_seq)`, không chỉ `order_id`. Với bảng `orders_current`, mỗi đơn thường chỉ có một dòng hiện hành. **Grain quyết định khóa** và do đó quyết định quy tắc uniqueness.

## 3. Ràng buộc ở cơ sở dữ liệu là tuyến phòng vệ cuối

Một dịch vụ có thể kiểm tra duplicate ở API, cache hoặc batch ETL, nhưng các lớp đó không thay thế **ràng buộc tại nơi ghi dữ liệu có thẩm quyền**. Hai request đồng thời có thể cùng vượt qua kiểm tra “chưa tồn tại” trước khi một request chèn dữ liệu.

### 3.1. PRIMARY KEY và UNIQUE khác nhau thế nào?

| Cơ chế | Bảo đảm | Ví dụ |
|---|---|---|
| `PRIMARY KEY` | Khóa duy nhất và **không NULL**, một khóa chính cho bảng | `PRIMARY KEY (tenant_id, order_id)` |
| `UNIQUE` | Cấm hai dòng có tổ hợp giá trị khóa bằng nhau theo ngữ nghĩa của PostgreSQL | `UNIQUE (source_system, event_id)` |
| **Partial unique index** | Chỉ cấm trùng trong tập dòng khớp predicate | Một subscription ACTIVE trên mỗi cặp khách hàng/gói |
| **Unique trên nhiều cột** | Phân biệt cùng ID ở hai tenant/source | `UNIQUE (tenant_id, external_order_id)` |
| `NOT NULL` và kiểm tra miền | Ngăn khóa thiếu, rỗng/không hợp lệ theo rule | `order_id TEXT NOT NULL`, thêm rule không rỗng |

Trong PostgreSQL, `UNIQUE` thông thường cho phép nhiều giá trị `NULL` vì NULL được coi là khác nhau khi kiểm tra uniqueness; từ **PostgreSQL 15**, `UNIQUE NULLS NOT DISTINCT` có thể yêu cầu NULL không phân biệt trong constraint/index. Tuy nhiên, nếu khóa nghiệp vụ **bắt buộc phải có**, thường cần **NOT NULL** chứ không chỉ thay cách so sánh NULL.

### 3.2. Phạm vi và thời gian của khóa

Không phải lúc nào `order_id` cũng duy nhất toàn cầu:

- Với **multi-tenant**: có thể cần `(tenant_id, order_id)`.
- Với **ID do từng nhà cung cấp cấp**: có thể cần `(source_system, external_id)`.
- Với **lịch sử phiên bản**: `(order_id, version)`; mỗi `order_id` được phép có nhiều phiên bản.
- Với **một bản ghi hiện hành**: chỉ một dòng `is_current = TRUE` trên mỗi `(tenant_id, order_id)`.
- Với **event streaming**: dùng `event_id` có phạm vi nguồn rõ ràng; nếu ID chỉ duy nhất trong một partition/source, phải đưa namespace vào khóa.

**Cùng chuỗi khóa không chứng minh cùng thực thể.** Nếu đơn O101 ở T1 và đơn O101 ở T2 là hai đơn khác nhau, ràng buộc `UNIQUE(order_id)` sẽ từ chối sai một đơn hợp lệ.

## 4. Thực hành PostgreSQL: bảo vệ khóa nghiệp vụ

Giả sử cần lưu **một đơn hiện hành trên mỗi cặp `tenant_id, order_id`**. Đây là schema minh họa cho cơ sở dữ liệu thử nghiệm; không chạy DDL tùy tiện trên bảng sản xuất.

~~~sql
CREATE TABLE dq_demo_orders (
    tenant_id TEXT NOT NULL,
    order_id TEXT NOT NULL,
    customer_id TEXT NOT NULL,
    amount_vnd BIGINT NOT NULL CHECK (amount_vnd >= 0),
    status TEXT NOT NULL DEFAULT 'CREATED',
    created_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (tenant_id, order_id),
    CHECK (length(btrim(tenant_id)) > 0),
    CHECK (length(btrim(order_id)) > 0)
);

-- Ghi lần đầu.
INSERT INTO dq_demo_orders
    (tenant_id, order_id, customer_id, amount_vnd)
VALUES ('T1', 'O101', 'C01', 100000);

-- Cùng tenant + order_id: PostgreSQL từ chối nếu dùng INSERT thường.
-- INSERT INTO dq_demo_orders
--     (tenant_id, order_id, customer_id, amount_vnd)
-- VALUES ('T1', 'O101', 'C01', 100000);

-- Tenant khác: được phép nếu hợp đồng coi đây là đối tượng khác.
INSERT INTO dq_demo_orders
    (tenant_id, order_id, customer_id, amount_vnd)
VALUES ('T2', 'O101', 'C99', 150000);

SELECT tenant_id, order_id, amount_vnd
FROM dq_demo_orders
ORDER BY tenant_id, order_id;
~~~

Kết quả hai dòng hợp lệ:

| tenant_id | order_id | amount_vnd |
|---|---|---:|
| T1 | O101 | 100000 |
| T2 | O101 | 150000 |

`PRIMARY KEY` ngăn hai dòng `(T1, O101)` nhưng không cấm `(T2, O101)`. Ràng buộc này đảm bảo **duy nhất theo khóa**, không đảm bảo **số tiền chính xác** hoặc trạng thái nghiệp vụ hợp lệ với mọi chuyển đổi. Cần các phép đo accuracy, consistency, timeliness riêng.

### 4.1. Chỉ cho phép một phiên bản hiện hành

Nếu giữ lịch sử thay đổi, một đơn có thể có nhiều bản ghi, nhưng chỉ một bản được gắn `is_current=TRUE`:

~~~sql
CREATE TABLE dq_demo_order_versions (
    tenant_id TEXT NOT NULL,
    order_id TEXT NOT NULL,
    entity_version INTEGER NOT NULL CHECK (entity_version > 0),
    status TEXT NOT NULL,
    is_current BOOLEAN NOT NULL,
    effective_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (tenant_id, order_id, entity_version)
);

CREATE UNIQUE INDEX dq_demo_one_current_version
    ON dq_demo_order_versions (tenant_id, order_id)
    WHERE is_current = TRUE;
~~~

Chỉ mục này **không cấm phiên bản lịch sử** cùng `order_id`; nó cấm **hai bản cùng được đánh dấu hiện hành**. Khi chuyển phiên bản, nên dùng **transaction** để đánh dấu phiên bản cũ không còn hiện hành và tạo phiên bản mới, đồng thời bảo vệ cạnh tranh bằng khóa/phiên bản; nếu giao dịch thất bại, rollback để không để trạng thái nửa vời.

### 4.2. Bẫy của partial unique và NULL

Ví dụ, chỉ có một subscription ACTIVE trên mỗi cặp `(tenant_id, customer_id, plan_id)`:

~~~sql
CREATE TABLE dq_demo_subscriptions (
    subscription_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    customer_id TEXT NOT NULL,
    plan_id TEXT NOT NULL,
    status TEXT NOT NULL
);

CREATE UNIQUE INDEX dq_one_active_subscription
    ON dq_demo_subscriptions (tenant_id, customer_id, plan_id)
    WHERE status = 'ACTIVE';
~~~

Chỉ mục trên cho phép nhiều dòng `CANCELLED` với cùng tổ hợp khóa, và chỉ ngăn trùng **ACTIVE**. Nếu hệ thống thêm trạng thái `TRIAL` cũng phải được tính là “đang sử dụng một slot”, predicate cần được sửa **theo phiên bản quy tắc nghiệp vụ**. Chỉ mục cũ không tự biết chính sách mới.

**Lưu ý kỹ thuật:** với bảng partitioned theo ngày trong PostgreSQL, việc áp uniqueness **toàn cục** có ràng buộc về cột partition key; không thể giả định mọi unique index trên từng partition sẽ chặn ID lặp **giữa các partition**. Nếu nghiệp vụ yêu cầu khóa duy nhất toàn lịch sử, cần kiến trúc khóa toàn cục hoặc bảng đăng ký khóa nhất quán; không chỉ chạy `UNIQUE` riêng từng partition.

## 5. Vì sao SELECT-then-INSERT không ngăn được đua tranh?

Một cách làm dễ sai:

~~~sql
-- Mã ý tưởng không an toàn khi chạy đồng thời:
SELECT COUNT(*)
FROM dq_demo_orders
WHERE tenant_id = 'T1' AND order_id = 'O200';

-- Nếu count = 0 thì INSERT...
INSERT INTO dq_demo_orders
    (tenant_id, order_id, customer_id, amount_vnd)
VALUES ('T1', 'O200', 'C02', 200000);
~~~

Giả sử hai request **A** và **B** chạy cùng lúc:

| Thời điểm | A | B |
|---|---|---|
| t1 | SELECT trả 0 | — |
| t2 | — | SELECT trả 0 |
| t3 | INSERT O200 | — |
| t4 | — | INSERT O200 |
| t5 | Một giao dịch thành công | Giao dịch còn lại **vi phạm khóa duy nhất** |

Nếu bảng **không có ràng buộc UNIQUE**, **cả hai có thể ghi thành công**, tạo duplicate. Nếu có UNIQUE, DB bảo vệ dữ liệu, nhưng ứng dụng vẫn cần **xử lý lỗi hợp lý** thay vì trả lỗi 500 chung. Không được cố “chữa” race chỉ bằng thêm `synchronized` trong một tiến trình Java: hệ thống có thể chạy nhiều instance, nhiều worker và nhiều kết nối DB.

Một lựa chọn rõ ràng là `INSERT ... ON CONFLICT` **trong một giao dịch**, hoặc dùng cơ chế locking/serialization phù hợp. `ON CONFLICT DO NOTHING` tránh lỗi duplicate bằng cách bỏ qua lần chèn xung đột; nhưng bản thân nó **chưa đủ** để xử lý đúng một yêu cầu API có thể được thử lại, vì client còn cần biết thao tác trước đã tạo gì, với payload nào và phản hồi ra sao.

## 6. Tính lũy đẳng: cùng một thao tác logic, không tạo tác động lặp

Với phép biến đổi trạng thái `f`, tính lũy đẳng thường được diễn tả:

\[
f(f(x)) = f(x)
\]

Trong API có retry, mục tiêu thực tiễn là **xử lý cùng một yêu cầu logic nhiều lần không làm phát sinh tác động nghiệp vụ mới**. Điều này không nhất thiết có nghĩa mọi log, metric hay lần gọi mạng đều giống hệt: **số lần nhận request** có thể tăng, nhưng số đơn được tạo hoặc số tiền được trừ không được tăng chỉ vì retry.

| Thao tác | Có tự lũy đẳng? | Lý do |
|---|---|---|
| `SET status = 'PAID'` | Có thể ở mức giá trị cuối | Nhưng vẫn phải kiểm tra workflow và side effects |
| `SET amount_vnd = 100000` | Có thể ở mức trạng thái của trường | Tránh lặp notification hoặc version increment ngoài ý muốn |
| `INCREMENT stock_sold BY 1` | **Không** | Thử lại sẽ cộng tiếp một lần |
| `INSERT new order` với ID ngẫu nhiên mỗi lần | **Không** | Retry sinh nhiều đơn |
| `INSERT order` với business key duy nhất | Bảo vệ trùng bản ghi | Nhưng thiếu cách trả lại kết quả/thẩm định payload retry |
| `POST /orders` với idempotency key và receipt lưu bền | Có thể thiết kế lũy đẳng theo hợp đồng | Cần giao dịch, fingerprint, phạm vi và kết quả đã lưu |

**Idempotency key không tự động bảo đảm đúng một giao dịch nghiệp vụ trên mọi hệ thống.** Nó chỉ xác định **cùng một thao tác yêu cầu** trong một phạm vi đã định. Nếu hai key khác nhau cùng yêu cầu tạo **một business order ID**, vẫn phải có **ràng buộc business key** để ngăn hai đơn cùng khóa.

## 7. Thiết kế idempotency contract

Một hợp đồng API ví dụ cho `POST /orders`:

| Thành phần | Quy tắc minh họa |
|---|---|
| **Phạm vi khóa** | `(tenant_id, operation, idempotency_key)` |
| **Operation** | `CREATE_ORDER`; các thao tác CANCEL/REFUND có phạm vi riêng |
| **Bên cấp key** | Client hoặc tầng orchestration, **ổn định qua mọi lần retry** của cùng một ý định |
| **Fingerprint** | Hash của payload **đã canonicalize theo phiên bản quy tắc**, gồm order_id, customer_id, amount_vnd và thuộc tính ảnh hưởng kết quả |
| **Replay đúng** | Cùng key + cùng fingerprint → trả **kết quả đã lưu**, không chạy lại mutation |
| **Key bị dùng lại sai** | Cùng key nhưng khác fingerprint → `409 KEY_REUSE_MISMATCH`, không thay receipt cũ |
| **Business uniqueness** | `PRIMARY KEY (tenant_id, order_id)` tại bảng đơn |
| **Thời gian giữ key** | Theo cửa sổ retry và rủi ro nghiệp vụ; với hiệu ứng không được lặp lâu dài phải có bất biến bền vững khác |
| **Trạng thái / kết quả lưu** | `CREATED`/business conflict, HTTP status, order ID, phiên bản phản hồi và thời điểm |
| **Lỗi tạm thời** | Nếu giao dịch DB rollback, lần retry được phép thử lại; nếu hệ thống có PENDING đã commit thì cần lease/recovery |
| **Owner / SLA** | Chủ API chốt quy tắc, mức lỗi, thời gian lưu và chính sách hỗ trợ |

### 7.1. Fingerprint cần đại diện đúng ý định

Không nên chỉ hash **raw JSON text** nếu hai JSON tương đương có thể khác thứ tự field hoặc khoảng trắng:

~~~json
{"order_id":"O101","amount_vnd":100000}
~~~

và:

~~~json
{ "amount_vnd": 100000, "order_id": "O101" }
~~~

Hai chuỗi byte khác nhau nhưng có thể biểu diễn **cùng ý định** theo contract. Ngược lại, không được coi hai payload là giống nhau nếu thay `amount_vnd` hoặc `customer_id`. Nên canonicalize **theo schema và phiên bản**, xử lý kiểu số/đơn vị, NULL, trường mặc định, encoding và trường có ý nghĩa nghiệp vụ, rồi tính fingerprint từ chuỗi byte ổn định.

Nếu dữ liệu cho phép thuộc tính **không ảnh hưởng tác động** (ví dụ correlation ID hay metadata tracing), chính sách có thể loại chúng khỏi fingerprint, nhưng phải nêu rõ. Hash mật mã mạnh như SHA-256 giúp phát hiện thay đổi với xác suất va chạm cực thấp; với nghiệp vụ cần độ bảo đảm cao có thể lưu tham chiếu payload canonical để kiểm tra lại. **Hash không tự xác minh tính chính xác của yêu cầu.**

### 7.2. Vòng đời một idempotency key

Các trạng thái thường dùng là:

- **NEW / CLAIMED:** phiên xử lý vừa chiếm quyền thực hiện yêu cầu.
- **PROCESSING:** đang xử lý; nếu trạng thái này đã được commit riêng, cần cơ chế khóa/lease và khôi phục.
- **COMPLETED:** có kết quả bền vững; retry khớp key/fingerprint trả lại kết quả.
- **FAILED_TERMINAL:** thất bại theo nghiệp vụ đã xác định (ví dụ business key conflict); tùy contract có thể lưu và replay đúng kết quả lỗi.
- **EXPIRED:** key vượt thời gian giữ; không được tự suy một lần thử lại rất muộn là thao tác mới an toàn nếu hiệu ứng nghiệp vụ cũ vẫn tồn tại.

Với thao tác **chỉ thay đổi trong một PostgreSQL database**, cách đơn giản và an toàn là **chiếm key, thay đổi dữ liệu và lưu receipt trong cùng một transaction**, rồi COMMIT một lần. Nếu crash **trước COMMIT**, cả claim và mutation rollback; nếu COMMIT thành công nhưng HTTP response bị mất, retry đọc receipt và **không thực thi lại**.

Đối với thao tác gọi hệ thống thanh toán, gửi email hoặc dịch vụ ngoài DB, giao dịch DB **không bao trùm được hệ thống ngoài**. Phải bổ sung chính sách idempotency tại nhà cung cấp, outbox/inbox hoặc đối soát; không được hứa “exactly once” chỉ nhờ bảng receipt.

## 8. Tình huống tám lần gọi API: bảo vệ hai loại khóa

Giả sử API `CREATE_ORDER` nhận `tenant_id`, `order_id`, `customer_id`, `amount_vnd` và idempotency key. Ban đầu bảng chưa có đơn. Mỗi dòng dưới đây là một lần gọi theo **thứ tự đã liệt kê**; `F1`… là ký hiệu fingerprint minh họa:

| Lần gọi | Tenant | Idempotency key | Fingerprint | Business order ID | Kết quả mong đợi |
|---|---|---|---|---|---|
| **A1** | T1 | K01 | F1 | O101 | **CREATED**: tạo đơn T1/O101 |
| **A2** | T1 | K01 | F1 | O101 | **REPLAY** kết quả A1, không tạo thêm |
| **A3** | T1 | K01 | F2 | O999 | **KEY_REUSE_MISMATCH**; không được đổi ý định của K01 |
| **A4** | T1 | K02 | F3 | O101 | **BUSINESS_KEY_CONFLICT**: key mới nhưng đơn T1/O101 đã có |
| **A5** | T1 | K03 | F4 | O102 | **CREATED**: đơn mới |
| **A6** | T2 | K01 | F5 | O101 | **CREATED**: tenant khác, phạm vi key khác |
| **A7** | T1 | K03 | F4 | O102 | **REPLAY** kết quả A5 |
| **A8** | T1 | K04 | F6 | O103 | **CREATED**: đơn mới |

Tổng hợp:

- **8** lần gọi API; **2** lần replay đúng ý định (A2, A7).
- **1** lần cố dùng lại key với payload khác (A3), phải báo conflict.
- **1** lần key request mới nhưng **business key đã tồn tại** (A4).
- **4** lần tạo đơn thành công (A1, A5, A6, A8): T1/O101, T1/O102, T2/O101, T1/O103.
- Có **5 key mới được claim** (A1, A4, A5, A6, A8); một key mới có thể kết thúc bằng kết quả xung đột nghiệp vụ đã được lưu.

**Hai lớp duy nhất làm hai việc khác nhau.** Idempotency key nhận ra A2 và A7 là **cùng ý định**; business primary key ngăn A4 tạo lại T1/O101 dù A4 dùng một idempotency key khác.

### 8.1. Tính chỉ số sao cho không che lỗi

Trong bộ ví dụ:

| Chỉ số | Giá trị | Cách hiểu |
|---|---|---|
| **Same-key replay rate** | 2/8 = **25,00%** | Bao nhiêu request được xử lý bằng kết quả cũ |
| **Key reuse mismatch rate** | 1/8 = **12,50%** | Có một request dùng cùng key cho payload khác |
| **Business-key conflict rate** | 1/8 = **12,50%** | Có một ý định mới đụng khóa nghiệp vụ đã có |
| **Newly created business objects** | **4 đơn** | Không dùng 8 request làm số đơn |
| **Created object key uniqueness** | 4/4 = **100%** trong trạng thái sau chốt | DB giữ bất biến; không có nghĩa request đầu vào đều đúng |

**Replay không nhất thiết là lỗi**: với hệ thống at-least-once, retry có thể là hành vi bình thường. Nhưng tỷ lệ replay tăng đột biến có thể báo hiệu mạng mất phản hồi, client retry sai hoặc broker re-deliver quá nhiều. Ngược lại, business-key conflict có thể là hành vi bị từ chối đúng đắn, nhưng vẫn cần điều tra xem client đang tạo trùng nghiệp vụ hay đổi key không đúng quy trình.

## 9. PostgreSQL: bảng dữ liệu và bảng receipt lũy đẳng

Để triển khai có thể chạy trong database thử nghiệm, dùng bảng đơn từ mục 4 và thêm bảng receipt. **Bảng này dùng cho bài học, không phải DDL migration sản xuất**.

~~~sql
CREATE TABLE dq_demo_commands (
    tenant_id TEXT NOT NULL,
    operation TEXT NOT NULL,
    idempotency_key TEXT NOT NULL,
    payload_fingerprint TEXT NOT NULL,
    response_order_id TEXT NOT NULL,
    response_code INTEGER,
    result_code TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    completed_at TIMESTAMPTZ,
    PRIMARY KEY (tenant_id, operation, idempotency_key),
    CHECK (length(btrim(idempotency_key)) > 0),
    CHECK (length(btrim(payload_fingerprint)) > 0),
    CHECK (
        (response_code IS NULL AND result_code IS NULL
            AND completed_at IS NULL)
        OR
        (response_code IS NOT NULL AND result_code IS NOT NULL
            AND completed_at IS NOT NULL)
    )
);

CREATE INDEX dq_demo_commands_created_idx
    ON dq_demo_commands (created_at);
~~~

Hai bất biến DB được bảo vệ:

1. `dq_demo_orders`: mỗi `(tenant_id, order_id)` có tối đa một đơn hiện hành.
2. `dq_demo_commands`: mỗi `(tenant_id, operation, idempotency_key)` có tối đa một receipt.

Trong thiết kế minh họa, ứng dụng **không COMMIT receipt đang PROCESSING**. Khi một request chiếm được key, nó phải **ghi đơn hoặc ghi kết quả business conflict và cập nhật receipt trước khi COMMIT**. Nếu thất bại giữa chừng, transaction rollback và key lại có thể được một retry nhận.

### 9.1. Quy trình SQL trong một transaction

Quy trình **phải có nhánh theo kết quả bước claim**; không chỉ dán toàn bộ câu INSERT rồi chạy vô điều kiện:

~~~sql
BEGIN;

-- Bước 1: thử chiếm quyền xử lý idempotency key.
INSERT INTO dq_demo_commands
    (tenant_id, operation, idempotency_key,
     payload_fingerprint, response_order_id)
VALUES
    ('T1', 'CREATE_ORDER', 'K01', 'fingerprint-canonical-v1', 'O101')
ON CONFLICT (tenant_id, operation, idempotency_key)
DO NOTHING
RETURNING tenant_id, operation, idempotency_key;

-- Nếu RETURNING trả một dòng:
--   Request này claim thành công; CHỈ NÓ được tới bước 2.
-- Nếu RETURNING không trả dòng:
--   KHÔNG ghi đơn. Thực hiện SELECT riêng để lấy receipt đã
--   COMMIT của key đó, so fingerprint và replay hoặc báo 409.
--
-- PostgreSQL READ COMMITTED: khi request khác đang claim cùng
-- key, unique check có thể phải đợi request kia COMMIT/ROLLBACK.
-- Truy vấn SELECT sau đó là một statement mới.

-- Bước 2: chỉ thực thi nếu claim thành công.
INSERT INTO dq_demo_orders
    (tenant_id, order_id, customer_id, amount_vnd)
VALUES ('T1', 'O101', 'C01', 100000)
ON CONFLICT (tenant_id, order_id)
DO NOTHING
RETURNING tenant_id, order_id;

-- Nếu INSERT trả một dòng: CREATED / HTTP 201.
-- Nếu không trả dòng: BUSINESS_KEY_CONFLICT / HTTP 409.
-- Bước 3: lưu kết quả tương ứng vào receipt trước COMMIT.
UPDATE dq_demo_commands
SET result_code = 'CREATED',
    response_code = 201,
    completed_at = clock_timestamp()
WHERE tenant_id = 'T1'
  AND operation = 'CREATE_ORDER'
  AND idempotency_key = 'K01';

COMMIT;
~~~

**Cảnh báo quan trọng:** đoạn trên mô tả **nhánh tạo đơn thành công** cho một session chưa có O101. Nếu claim không thành công hoặc business insert bị conflict, ứng dụng phải **bỏ qua phần mutation/UPDATE của nhánh thành công** và xử lý nhánh thích hợp; không chạy các câu sau một cách mù quáng. Ví dụ Java ở mục 10 triển khai đầy đủ các nhánh.

Khi request khác gửi lại key đã được claim, chỉ đọc receipt **trong một truy vấn mới sau câu `INSERT ... DO NOTHING`**, so fingerprint rồi trả về **response_code / result_code / order_id** đã lưu. Với transaction isolation mặc định `READ COMMITTED`, câu truy vấn mới sau khi chờ unique conflict sẽ nhìn thấy kết quả đã commit. Nếu dùng isolation khác, cần kiểm tra semantics snapshot và thiết kế retry phù hợp.

~~~sql
-- Ví dụ nhánh claim không thành công, chạy bằng statement mới.
SELECT payload_fingerprint, result_code, response_code,
       response_order_id
FROM dq_demo_commands
WHERE tenant_id = 'T1'
  AND operation = 'CREATE_ORDER'
  AND idempotency_key = 'K01';
~~~

Nếu fingerprint khác payload retry → HTTP 409 **KEY_REUSE_MISMATCH**, **không** thay receipt đã tồn tại. Nếu giống → trả lại kết quả cũ. Nếu receipt chưa hoàn tất do dùng một kiến trúc **claim-then-commit** khác với bài này, phải có state/lease/timeout/recovery rõ ràng; không giả định mọi PENDING sẽ tự kết thúc.

### 9.2. Không nhầm UPSERT với idempotency

PostgreSQL có `INSERT ... ON CONFLICT DO UPDATE` (UPSERT), nhưng:

~~~sql
-- KHÔNG phải chính sách idempotency an toàn mặc định:
-- INSERT ...
-- ON CONFLICT (tenant_id, order_id)
-- DO UPDATE SET amount_vnd = EXCLUDED.amount_vnd;
~~~

Nếu retry với cùng key nhưng payload mới có số tiền khác, UPSERT có thể **ghi đè 100.000 bằng 150.000**; điều này phá hợp đồng “cùng ý định không đổi” và có thể tạo sai lệch tài chính. `DO NOTHING` cũng không tự đủ vì nếu **khóa mới nhưng cùng đơn** thì cần biết đó là **business conflict**, không báo “đã tạo” một cách giả.

Hãy tách rõ:

- **Uniqueness constraint:** bảo vệ các khóa của dữ liệu.
- **Idempotency ledger:** bảo vệ việc nhận và xử lý lại cùng request.
- **Business update semantics:** chỉ cho phép thay giá trị khi có thao tác UPDATE riêng, authorization và điều kiện phiên bản phù hợp.

## 10. Java 17 + JDBC: lặp request an toàn ở tầng database

Ví dụ dưới đây sử dụng **JDBC chuẩn của Java 17** và PostgreSQL. Cần cài **PostgreSQL JDBC driver** khi chạy thực tế, tạo hai bảng `dq_demo_orders`, `dq_demo_commands` ở mục 4 và 9 trong database thử nghiệm, và cung cấp URL kết nối qua biến môi trường `DQ_JDBC_URL`.

Mỗi lần gọi `createOrder` dùng một **transaction READ COMMITTED**, claim key bằng `ON CONFLICT DO NOTHING`, chèn đơn **chỉ khi claim thành công**, lưu kết quả rồi COMMIT. Ví dụ tính fingerprint SHA-256 từ các trường với **mã hóa có tiền tố độ dài** để không nhập nhằng khi ghép chuỗi; trong dịch vụ thật nên chuẩn hóa payload theo một schema/version thống nhất.

~~~java
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.HexFormat;
import java.util.List;

public final class IdempotentOrderService {
    record Result(
        String outcome, int httpStatus,
        String orderId, boolean replay
    ) {}

    static String fingerprint(
            String tenant, String order,
            String customer, long amount) {
        try {
            MessageDigest digest = MessageDigest.getInstance("SHA-256");
            for (String field : List.of(
                    "v1", tenant, "CREATE_ORDER",
                    order, customer, Long.toString(amount))) {
                byte[] bytes = field.getBytes(StandardCharsets.UTF_8);
                digest.update(
                    ByteBuffer.allocate(4).putInt(bytes.length).array());
                digest.update(bytes);
            }
            return HexFormat.of().formatHex(digest.digest());
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException("Missing SHA-256", e);
        }
    }

    static Result createOrder(
            Connection c, String tenant, String requestKey,
            String orderId, String customerId, long amount)
            throws SQLException {
        if (!c.getAutoCommit()) {
            throw new IllegalStateException(
                "A dedicated auto-commit connection is required");
        }
        if (amount < 0) {
            return new Result(
                "INVALID_AMOUNT", 422, orderId, false);
        }
        String hash = fingerprint(
            tenant, orderId, customerId, amount);

        c.setTransactionIsolation(
            Connection.TRANSACTION_READ_COMMITTED);
        c.setAutoCommit(false);
        try {
            int claimed;
            try (PreparedStatement ps = c.prepareStatement("""
                INSERT INTO dq_demo_commands
                    (tenant_id, operation, idempotency_key,
                     payload_fingerprint, response_order_id)
                VALUES (?, 'CREATE_ORDER', ?, ?, ?)
                ON CONFLICT
                    (tenant_id, operation, idempotency_key)
                DO NOTHING
                """)) {
                ps.setString(1, tenant);
                ps.setString(2, requestKey);
                ps.setString(3, hash);
                ps.setString(4, orderId);
                claimed = ps.executeUpdate();
            }

            // Không được ghi đơn nếu request này không claim được key.
            if (claimed == 0) {
                Result prior;
                try (PreparedStatement ps = c.prepareStatement("""
                    SELECT payload_fingerprint, result_code,
                           response_code, response_order_id
                    FROM dq_demo_commands
                    WHERE tenant_id = ?
                      AND operation = 'CREATE_ORDER'
                      AND idempotency_key = ?
                    """)) {
                    ps.setString(1, tenant);
                    ps.setString(2, requestKey);
                    try (ResultSet rs = ps.executeQuery()) {
                        if (!rs.next()) {
                            throw new SQLException(
                                "Claim lost: check isolation/retry");
                        }
                        if (!hash.equals(
                                rs.getString("payload_fingerprint"))) {
                            prior = new Result(
                                "KEY_REUSE_MISMATCH",
                                409, orderId, false);
                        } else {
                            String previousOutcome =
                                rs.getString("result_code");
                            int previousCode =
                                rs.getInt("response_code");
                            if (previousOutcome == null) {
                                throw new SQLException(
                                    "Unfinished receipt: needs recovery");
                            }
                            prior = new Result(
                                previousOutcome,
                                previousCode,
                                rs.getString("response_order_id"),
                                true);
                        }
                    }
                }
                c.commit();
                return prior;
            }

            int created;
            try (PreparedStatement ps = c.prepareStatement("""
                INSERT INTO dq_demo_orders
                    (tenant_id, order_id, customer_id, amount_vnd)
                VALUES (?, ?, ?, ?)
                ON CONFLICT (tenant_id, order_id) DO NOTHING
                """)) {
                ps.setString(1, tenant);
                ps.setString(2, orderId);
                ps.setString(3, customerId);
                ps.setLong(4, amount);
                created = ps.executeUpdate();
            }

            String outcome = created == 1
                ? "CREATED" : "BUSINESS_KEY_CONFLICT";
            int responseCode = created == 1 ? 201 : 409;

            // Receipt và business mutation commit cùng nhau.
            try (PreparedStatement ps = c.prepareStatement("""
                UPDATE dq_demo_commands
                SET result_code = ?, response_code = ?,
                    completed_at = clock_timestamp()
                WHERE tenant_id = ?
                  AND operation = 'CREATE_ORDER'
                  AND idempotency_key = ?
                """)) {
                ps.setString(1, outcome);
                ps.setInt(2, responseCode);
                ps.setString(3, tenant);
                ps.setString(4, requestKey);
                if (ps.executeUpdate() != 1) {
                    throw new SQLException(
                        "Receipt update mismatch");
                }
            }
            c.commit();
            return new Result(
                outcome, responseCode, orderId, false);
        } catch (SQLException | RuntimeException e) {
            c.rollback();
            throw e;
        } finally {
            c.setAutoCommit(true);
        }
    }

    public static void main(String[] args) throws SQLException {
        String url = System.getenv("DQ_JDBC_URL");
        if (url == null || url.isBlank()) {
            System.out.println(
                "Set DQ_JDBC_URL for a test PostgreSQL database.");
            return;
        }

        try (Connection c = DriverManager.getConnection(url)) {
            // Bảng phải được tạo trước, và dữ liệu thử nghiệm sạch.
            var inputs = List.of(
                new String[]{"T1","K01","O101","C01","100000"},
                new String[]{"T1","K01","O101","C01","100000"},
                new String[]{"T1","K01","O999","C99","900000"},
                new String[]{"T1","K02","O101","C01","100000"},
                new String[]{"T1","K03","O102","C02","200000"},
                new String[]{"T2","K01","O101","C99","150000"},
                new String[]{"T1","K03","O102","C02","200000"},
                new String[]{"T1","K04","O103","C03","300000"}
            );
            int n = 0;
            for (String[] in : inputs) {
                Result result = createOrder(
                    c, in[0], in[1], in[2], in[3],
                    Long.parseLong(in[4]));
                System.out.printf(
                    "A%d %s http=%d replay=%s order=%s%n",
                    ++n, result.outcome(), result.httpStatus(),
                    result.replay(), result.orderId());
            }
        }
    }
}
~~~

Kết quả mong đợi trong một **database thử nghiệm sạch**:

~~~text
A1 CREATED http=201 replay=false order=O101
A2 CREATED http=201 replay=true order=O101
A3 KEY_REUSE_MISMATCH http=409 replay=false order=O999
A4 BUSINESS_KEY_CONFLICT http=409 replay=false order=O101
A5 CREATED http=201 replay=false order=O102
A6 CREATED http=201 replay=false order=O101
A7 CREATED http=201 replay=true order=O102
A8 CREATED http=201 replay=false order=O103
~~~

**Lưu ý về `replay=true`:** API có thể trả **cùng mã HTTP và nội dung nghiệp vụ đã lưu** như lần đầu; `replay` là metadata/telemetry để hệ thống phân biệt cách xử lý, không phải một lần tạo đơn mới. Trong dịch vụ thật, nếu cần replay **chính xác body/headers** của phản hồi, hãy lưu bản phản hồi hoặc tham chiếu tới tài nguyên bất biến cùng phiên bản serializer trong receipt, không chỉ lưu `result_code` và `order_id`.

### 10.1. Những giới hạn của ví dụ JDBC

- Mỗi request được xử lý trong **một connection riêng hoặc connection chuyên trách**; ví dụ tuần tự dùng một connection để dễ quan sát. Không chia sẻ một `Connection` đang thực thi transaction cho nhiều thread.
- `READ COMMITTED` và unique index giúp một request đồng thời phải **đợi giao dịch đang claim cùng key**. Sau khi giao dịch kia COMMIT, câu SELECT tiếp theo có thể thấy receipt; sau ROLLBACK, request còn lại có thể claim.
- Transaction chỉ bao trùm **các thay đổi trong cùng PostgreSQL database**. Nếu trong transaction còn gọi cổng thanh toán hoặc dịch vụ email, **không** tự có tính nguyên tử xuyên hệ thống.
- Ví dụ không có **TTL, auth, rate limit, lease/recovery, audit log chi tiết**, không có phản hồi JSON hay transaction timeout. Chúng cần thiết trong sản xuất.
- Fingerprint dùng `v1` và trường có tiền tố độ dài. Nếu hợp đồng thay đổi chính sách chuẩn hóa, phải quản lý **phiên bản canonicalization** và kế hoạch đọc receipt cũ; không tự so fingerprint tính bằng thuật toán mới với fingerprint cũ.
- Nếu client thay request key mỗi lần retry, bảo vệ idempotency **không thể nhận ra cùng ý định**; business key hoặc unique event identity vẫn là tuyến phòng vệ bổ sung.
- Với nhiều thao tác trả kết quả bất đồng bộ, cần trạng thái `PROCESSING` có **lease/owner/generation** và cơ chế kết thúc an toàn; không sao chép mô hình claim-then-commit của bài sang hệ thống khác mà bỏ qua crash/recovery.

## 11. Inbox: chống xử lý lại cùng thông điệp ở consumer

Trong hệ thống có broker, một thông điệp đã xử lý xong có thể được phát lại nếu consumer chưa ACK kịp. Đây là hành vi thường gặp của **at-least-once delivery**, không nhất thiết là dữ liệu nguồn sai.

Để bảo vệ một **tác động DB** khỏi bị áp dụng nhiều lần:

1. Producer cấp `event_id` ổn định cho cùng một sự kiện.
2. Consumer xác định **consumer_id / handler version** theo contract.
3. Consumer mở transaction, thử ghi `(consumer_id, event_id)` vào **inbox** có primary key.
4. **Chỉ khi claim inbox thành công** mới thực hiện mutation nghiệp vụ trong **cùng transaction**.
5. COMMIT rồi ACK message; nếu crash sau COMMIT nhưng trước ACK, phát lại sẽ bị inbox chặn.

~~~sql
CREATE TABLE dq_demo_inbox (
    consumer_id TEXT NOT NULL,
    event_id TEXT NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (consumer_id, event_id)
);

-- Pseudocode điều phối: mỗi message được chạy trong một transaction.
BEGIN;

INSERT INTO dq_demo_inbox (consumer_id, event_id)
VALUES ('inventory-reservation-v1', 'EV-1001')
ON CONFLICT (consumer_id, event_id) DO NOTHING
RETURNING event_id;

-- CHỈ nếu INSERT trả một dòng:
--   Áp dụng thay đổi tồn kho, sổ cái... trong cùng transaction.
-- Nếu không trả dòng:
--   Không lặp mutation; có thể ACK sau khi xác minh receipt.

COMMIT;
~~~

**Điểm then chốt:** ghi inbox và cập nhật bảng nghiệp vụ phải **cùng một transaction DB**, không được commit inbox trước rồi xử lý nghiệp vụ ở transaction khác mà không có recovery. Nếu commit inbox trước, crash trước mutation có thể khiến thông điệp bị xem là xử lý xong dù **chưa có tác động** — lỗi completeness/consistency nghiêm trọng.

**Phạm vi inbox cũng phải đúng:** nếu hai consumer khác nhau hợp lệ đều cần xử lý một sự kiện, khóa chỉ `event_id` toàn cục trong một bảng chung có thể chặn nhầm consumer thứ hai. Vì vậy ví dụ dùng **`(consumer_id, event_id)`**.

### 11.1. Khi một sự kiện có nhiều tác động

Nếu handler cập nhật **hai bảng cùng database**, có thể ghi cả hai trong một transaction. Nếu handler còn gửi email hoặc gọi API bên ngoài, việc commit DB **không bảo đảm** email chỉ gửi một lần. Có thể:

- Dùng **idempotency key ở dịch vụ ngoài** nếu dịch vụ hỗ trợ.
- Ghi **outbox** để phát lệnh sau khi DB commit.
- Giữ `business_operation_id` và dùng đối soát/biện pháp bù trừ cho những hiệu ứng không thể xác nhận chắc chắn.

Không biến một bảo đảm **“mỗi hiệu ứng DB được commit tối đa một lần theo khóa inbox”** thành tuyên bố **“mọi hiệu ứng bên ngoài chạy đúng một lần”**.

## 12. Transactional outbox: không mất sự kiện sau khi ghi dữ liệu

Vấn đề ngược lại của duplicate là **lưu đơn thành công nhưng quên phát sự kiện** do service crash giữa hai thao tác:

1. Ghi `orders` vào database và COMMIT.
2. Gọi broker phát `OrderCreated`.
3. Service crash trước bước 2 → downstream không biết về đơn mới.

Nếu đảo thứ tự (phát trước, commit sau), có thể downstream thấy sự kiện **không có đơn tương ứng** khi transaction rollback. **Transactional outbox** khắc phục khoảng trống nguyên tử bằng cách ghi **business row và outbox row trong cùng transaction**.

~~~sql
CREATE TABLE dq_demo_outbox (
    event_id TEXT PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    aggregate_id TEXT NOT NULL,
    event_type TEXT NOT NULL,
    payload_json JSONB NOT NULL,
    published_at TIMESTAMPTZ
);

-- Bên tạo đơn: sau khi request đã claim idempotency key.
-- Trong CÙNG transaction với INSERT orders và UPDATE receipt:
INSERT INTO dq_demo_outbox (
    event_id, tenant_id, aggregate_id,
    event_type, payload_json
)
VALUES (
    'EV-O101-CREATED-v1', 'T1', 'O101', 'OrderCreated',
    '{"order_id":"O101","tenant_id":"T1"}'::jsonb
)
ON CONFLICT (event_id) DO NOTHING;
~~~

Một **outbox worker** đọc dòng chưa phát và gửi tới broker, rồi đánh dấu `published_at`. Nếu gửi thành công nhưng worker crash trước khi đánh dấu, cùng sự kiện có thể được gửi lần nữa. Vì vậy:

- **Outbox bảo đảm không bỏ quên ý định phát sau khi transaction commit**, nếu có relay/monitor đúng cách.
- **Outbox không tự loại bỏ duplicate delivery**.
- Consumer nên dùng **inbox** hoặc idempotency theo `event_id`.
- `event_id` phải **ổn định**, không phát sinh UUID mới mỗi lần retry cùng một business event.
- Hệ thống cần monitor backlog, tuổi dòng chưa publish, lỗi gửi, và khả năng phát lại.

Sơ đồ tổng thể:

~~~mermaid
flowchart LR
    A["Client retry: idempotency key"] --> B["API: DB transaction"]
    B --> C["UNIQUE business key"]
    B --> D["Idempotency receipt"]
    B --> E["Outbox event"]
    E --> F["Relay (có thể gửi lại)"]
    F --> G["Broker at-least-once"]
    G --> H["Consumer transaction"]
    H --> I["Inbox UNIQUE consumer + event"]
    H --> J["Downstream DB mutation"]
    C --> K["Metric uniqueness / conflict"]
    D --> K
    I --> K
~~~

### 12.1. “Exactly once” cần nói chính xác về phạm vi

Có hệ thống quảng bá *exactly-once processing* trong một engine hoặc một phạm vi transaction cụ thể. Nhưng khi đi qua **API, database, broker và dịch vụ ngoài**, không nên suy diễn thành **mọi hiệu ứng vật lý chắc chắn xảy ra đúng một lần**.

Các lớp bảo vệ đạt các bảo đảm khác nhau:

| Cơ chế | Bảo đảm có thể đạt | Không tự bảo đảm |
|---|---|---|
| `UNIQUE/PRIMARY KEY` | Không có hai row cùng business key trong bảng/phạm vi | Client không thử lại; hiệu ứng ngoài DB không bị lặp |
| Idempotency receipt + DB transaction | Cùng request key hợp lệ không tạo thêm DB mutation | Hai request key khác nhau không thể là cùng ý định |
| Inbox + DB transaction | Một consumer xử lý DB effect một lần theo event identity | Email/API ngoài DB đúng một lần |
| Outbox + relay | Business commit kèm ý định publish, hỗ trợ gửi lại | Broker không phát trùng |
| Provider idempotency + reconciliation | Giảm rủi ro lặp hiệu ứng ngoài và xác minh trạng thái | Bảo đảm tuyệt đối khi provider không có hợp đồng tương ứng |

Đặt mục tiêu **“tác động nghiệp vụ được thực hiện một lần theo định danh đã xác nhận, với khả năng replay và kiểm toán”** và mô tả **rõ ranh giới** của bảo đảm.

## 13. TTL, retry và xử lý trạng thái không rõ ràng

### 13.1. Nếu phản hồi HTTP bị mất sau COMMIT

Client không biết thao tác đã thành công hay chưa. Client nên **retry bằng cùng key và cùng payload**, để server trả receipt cũ. Nếu client tạo key mới sau mỗi timeout, hệ thống không thể nhận diện đó là cùng request; business uniqueness phải xử lý conflict hoặc có cơ chế xác minh trạng thái theo business ID.

### 13.2. Nếu transaction rollback

Nếu claim, mutation và receipt cùng transaction **chưa commit**, mọi thứ rollback. Retry với cùng key có thể claim lại và thực hiện an toàn. Không nên lưu “SUCCESS” trong cache rồi transaction DB rollback; cache và dữ liệu thật sẽ mâu thuẫn.

### 13.3. Nếu PENDING đã commit nhưng worker chết

Một số kiến trúc tách `CLAIM` và `EXECUTE` thành nhiều transaction để xử lý lâu. Khi đó cần:

- `lease_until`, `owner_id` hoặc fencing token/version.
- Quy tắc **chỉ một owner được thực hiện** tại một thời điểm, kể cả khi lease hết hạn.
- Quy trình khôi phục để xác định side effect đã xảy ra hay chưa.
- Giao dịch hoặc idempotency ở hệ thống downstream; không thử lại tác động không đảo ngược một cách mù quáng.

**Hết lease không chứng minh tác động cũ chưa xảy ra.** Với cổng thanh toán, cần truy vấn trạng thái bằng `payment_operation_id` trước khi quyết định có gọi lại hay không.

### 13.4. Khi idempotency key hết TTL

Nếu xóa receipt sau 24 giờ, một request retry sau 48 giờ có thể được coi là **request mới**. Điều này có thể nguy hiểm nếu thao tác tạo tác động không thể lặp. Một số hệ thống vẫn cần lưu **business ID, operation ID hoặc sổ cái đối soát lâu dài** để bảo vệ sau khi receipt hết hạn.

TTL phải xuất phát từ:

- Thời gian retry tối đa của client, queue, broker và workflow.
- Mức độ rủi ro của tác động nghiệp vụ.
- Khả năng truy vấn trạng thái giao dịch ở hệ thống nguồn/đối tác.
- Chính sách lưu trữ và bảo mật.

**Không đặt TTL rất ngắn chỉ để tiết kiệm dung lượng** rồi mặc định mọi lần lặp muộn là thao tác mới hợp lệ.

## 14. Kết hợp với data profiling và giám sát pipeline

Ngăn duplicate thành công không có nghĩa **chất lượng dữ liệu tổng thể đã hoàn hảo**. Ví dụ client gửi lại cùng key với amount khác phải bị từ chối; dữ liệu không được tạo trùng, nhưng đây vẫn là **lỗi hợp đồng idempotency** cần đo.

Một số chỉ số có thể đưa vào dashboard:

| Chỉ số | Công thức / đơn vị | Ý nghĩa |
|---|---|---|
| **Replay rate** | Số request replay đúng fingerprint / tổng request áp dụng | Tần suất retry được xử lý an toàn |
| **Idempotency key mismatch rate** | Số request dùng lại key với fingerprint khác / tổng request | Lỗi client hoặc hành vi bất thường |
| **Business key conflict count** | Số attempt mới đụng `UNIQUE` nghiệp vụ | Có thể là tạo trùng/nhầm khóa hoặc thao tác hợp lệ đã tồn tại |
| **Persisted key duplicate count** | Số nhóm business key lặp trong snapshot | Kỳ vọng bằng **0** tại bảng được ràng buộc đúng |
| **Receipt replay latency** | Thời gian lấy kết quả cũ so với SLA | Giám sát chất lượng API |
| **Inbox duplicate delivery count** | Số event bị inbox bỏ qua vì đã xử lý / số event nhận | Tần suất phát lại ở consumer |
| **Outbox pending age** | Thời gian dòng outbox chưa được publish | Phát hiện nguy cơ sự kiện chưa đến downstream |
| **Unknown/in-flight operation count** | Số operation chưa có kết luận sau hạn | Đo khả năng phục hồi và consistency |
| **Key evaluation coverage** | Số dòng có business key đủ điều kiện / số dòng thuộc phạm vi | Kết nối uniqueness với completeness |

Khi trình bày tỷ lệ, cần ghi **window, timezone, cohort/tenant, operation, `evaluated_at`, snapshot và phiên bản rule/idempotency policy**. Ví dụ 2/8 replay = 25% trong bộ dữ liệu minh họa, **không phải tỷ lệ mặc định hay ngưỡng cảnh báo chung**.

Một số cảnh báo mẫu:

- **CRITICAL:** phát hiện hai giao dịch đã quyết toán có cùng `payment_operation_id` nhưng hai hiệu ứng ghi nợ độc lập.
- **HIGH:** key mismatch tăng đột ngột sau phiên bản client mới; business-key conflict chưa có hướng xử lý.
- **WARNING:** replay rate hoặc inbox duplicate delivery tăng mạnh so với lịch sử cùng nguồn.
- **UNKNOWN:** có receipt PENDING quá hạn, không xác định được tác động ngoài hệ thống đã xảy ra chưa.

Không đánh dấu “đã xử lý” bằng cách **ẩn hoặc xóa log duplicate**. Cần giữ **bằng chứng ngăn trùng** để điều tra nguồn, hiệu quả retry và nguy cơ business event mất hoặc phát lại.

## 15. Chẩn đoán lỗi theo tầng

| Dấu hiệu | Giả thuyết ưu tiên | Hành động |
|---|---|---|
| `duplicate key value violates unique constraint` | Client dùng key khác cho cùng business entity, hoặc hai writer cạnh tranh | Kiểm tra grain, business ID, idempotency key và kết quả trước đó |
| Nhiều lần gọi cùng key cùng hash | Retry/re-delivery bình thường | Replay receipt, quan sát tỷ lệ và nguyên nhân retry |
| Cùng key khác hash | Client reuse key cho ý định mới, hoặc canonicalization thay đổi | Báo mismatch, không ghi đè; kiểm tra schema/version |
| Receipt lưu COMPLETED nhưng không có business row | Claim/receipt và mutation không cùng transaction, lỗi thao tác thủ công | Incident nhất quán, audit và khôi phục |
| Business row có nhưng không có outbox event | Outbox được ghi khác transaction hoặc thao tác cũ chưa được migrate | Đối soát và sửa transaction boundary |
| Outbox phát lặp tới broker | Relay retry sau timeout/crash | Inbox/idempotent consumer, đếm duplicate delivery |
| Inbox ghi rồi nhưng downstream DB không đổi | Inbox và mutation tách transaction hoặc handler xử lý lỗi | Kiểm tra rollback và recovery |
| Hết TTL rồi tái tạo hiệu ứng cũ | Không có bảo vệ business ID bền vững | Tăng chính sách bảo vệ hoặc đối soát lâu dài |
| `ON CONFLICT DO UPDATE` làm đổi số tiền khi retry | Đồng nhất upsert với idempotency | Tách thao tác tạo và cập nhật có phiên bản |
| `SELECT` rồi `INSERT` đôi khi tạo 2 dòng | Race condition, thiếu unique constraint | Bảo vệ bằng constraint/transaction |

**Đặc biệt:** một hệ thống có **0 duplicate row ở bảng cuối** nhưng **nhiều request sai hoặc mất sự kiện** vẫn có vấn đề DATA_QUALITY. Uniqueness tốt phải đi cùng **completeness của các thao tác**, consistency giữa receipt và hiệu ứng, accuracy của giá trị đã ghi và timeliness của xử lý.

## 16. Checklist triển khai trước khi bật bảo vệ trùng lặp

Một kế hoạch triển khai trong sản xuất nên có đủ các bước sau:

1. **Khảo sát grain và khóa**: có thực sự một dòng/đối tượng? Khóa nào ổn định qua retry?
2. **Data profiling**: đo khóa NULL, nhóm trùng, số dòng dư và xung đột payload trước khi thêm constraint.
3. **Chốt phạm vi khóa**: tenant/source/operation/time có phải thành phần định danh không?
4. **Định nghĩa normalization**: kiểu số, Unicode, khoảng trắng, đơn vị, trường default; lưu version của chính sách.
5. **Làm sạch dữ liệu lịch sử bằng chứng**: không tự xóa bản ghi xung đột chỉ dựa vào `ROW_NUMBER()=1`.
6. **Tạo constraint/index**: xem rủi ro lock, migration và hiệu suất trên bảng lớn; chọn chiến lược triển khai phù hợp.
7. **Thiết kế idempotency receipt**: fingerprint, result replay, mismatch 409, TTL, authorization, retention.
8. **Bảo vệ concurrency**: kiểm tra hai request cùng key đồng thời; một claim thành công, bên kia replay hoặc chờ.
9. **Thử lỗi/crash**: trước commit, sau commit trước response, sau publish trước ACK, hai consumer cùng event.
10. **Tích hợp outbox/inbox** nếu có broker hoặc tác động ngoài DB; xác định ranh giới atomicity.
11. **Đo metrics**: replay, mismatch, business conflict, missing key, inbox duplicate, outbox backlog.
12. **Kế hoạch rollback và incident**: owner, schema/operation version, audit, đối soát tác động đã phát sinh.

Tránh áp constraint mới lên dữ liệu production có lỗi mà không có kế hoạch di trú; khi migration thất bại, cần biết **nhóm nào trùng và vì sao** trước khi quyết định xóa hoặc hợp nhất.

## 17. Bài tập thực hành

Một API tạo phiếu nhập kho có hợp đồng:

- Một phiếu hiện hành có khóa nghiệp vụ **`(warehouse_id, receipt_no)`**.
- Idempotency key có phạm vi **`(tenant_id, operation, request_key)`**, operation = `CREATE_RECEIPT`.
- Fingerprint chứa **warehouse_id, receipt_no, supplier_id, quantity** sau canonicalization.
- Cùng key + fingerprint → replay kết quả cũ; cùng key nhưng khác fingerprint → **409**.
- Hai request key khác nhau vẫn không được tạo hai phiếu cùng business key.

Bộ request **theo thứ tự**:

| Lần | Tenant | request_key | warehouse_id | receipt_no | supplier_id | qty | Ghi chú |
|---|---|---|---|---|---|---:|---|
| B1 | T1 | K1 | W1 | N001 | S01 | 10 | Tạo lần đầu |
| B2 | T1 | K1 | W1 | N001 | S01 | 10 | Retry |
| B3 | T1 | K1 | W1 | N001 | S01 | 12 | Sửa quantity nhưng giữ key |
| B4 | T1 | K2 | W1 | N001 | S01 | 10 | Key mới, cùng business receipt |
| B5 | T1 | K3 | W2 | N001 | S01 | 10 | Kho khác |
| B6 | T2 | K1 | W1 | N001 | S02 | 7 | Tenant khác |
| B7 | T1 | K3 | W2 | N001 | S01 | 10 | Retry lần B5 |
| B8 | T1 | K4 | W1 | N002 | S01 | 15 | Phiếu mới |

Giả định `warehouse_id` được **quản lý toàn cục**, nên cùng `(warehouse_id, receipt_no)` chỉ được tạo **một lần trên toàn hệ thống**, không phụ thuộc tenant. Nếu hợp đồng thật coi kho W1 của T1 và W1 của T2 là hai kho khác nhau, phải sửa business key để bao gồm namespace/tenant trước khi chấm.

**Yêu cầu**

1. Gán cho mỗi lần B1–B8 kết quả `CREATED`, `REPLAY`, `KEY_REUSE_MISMATCH` hay `BUSINESS_KEY_CONFLICT`.
2. Sau tám request có **bao nhiêu phiếu nhập kho khác nhau**? Tính replay rate và business conflict rate.
3. Vì sao B3 không được coi là một **update hợp lệ** của B1?
4. B4 có idempotency key mới; vì sao hệ thống vẫn cần business UNIQUE constraint?
5. Viết DDL PostgreSQL cho business key và bảng idempotency key theo phạm vi đã cho.
6. Hai request B1 đồng thời đều `SELECT COUNT(*) = 0`. Điều gì có thể xảy ra nếu **không** có UNIQUE? Nếu có UNIQUE, còn phải xử lý gì ở API?
7. Consumer `inventory-v1` nhận `event_id=EV55` hai lần, consumer `reporting-v1` cũng nhận EV55. Inbox nên có khóa gì để không chặn nhầm reporting?
8. Khi API đã commit đơn/phiếu nhưng crash trước phát event, áp dụng mẫu nào để tránh mất ý định publish?
9. Nếu API nhận retry với **cùng key** sau khi receipt đã hết TTL, có thể an toàn mặc nhiên coi là thao tác mới không?
10. Nêu tối thiểu **tám trường metadata** cần lưu để điều tra và tái lập việc chống trùng.

### Đáp án gợi ý

1. **B1 CREATED; B2 REPLAY; B3 KEY_REUSE_MISMATCH; B4 BUSINESS_KEY_CONFLICT; B5 CREATED; B6 BUSINESS_KEY_CONFLICT; B7 REPLAY; B8 CREATED.** B6 có tenant khác nên idempotency key K1 không trùng trong phạm vi request, nhưng business key toàn cục `(W1,N001)` đã có từ B1.
2. Có **3 phiếu** được tạo: `W1/N001`, `W2/N001`, `W1/N002`. Replay rate = **2/8 = 25%**; business conflict rate = **2/8 = 25%**.
3. Vì cùng idempotency key phải đại diện cùng **ý định bất biến**; quantity đổi từ 10 thành 12 làm fingerprint đổi. Nếu muốn chỉnh số lượng, dùng **operation UPDATE_RECEIPT** riêng, có authorization và kiểm tra version.
4. Idempotency key chỉ so lặp cùng request key; B4 là **một yêu cầu mới** có key K2 nhưng cùng phiếu nhập kho N001 ở W1. Business UNIQUE bảo vệ bất biến đối tượng.
5. Ví dụ:

~~~sql
CREATE TABLE warehouse_receipts (
    warehouse_id TEXT NOT NULL,
    receipt_no TEXT NOT NULL,
    supplier_id TEXT NOT NULL,
    quantity BIGINT NOT NULL CHECK (quantity >= 0),
    PRIMARY KEY (warehouse_id, receipt_no)
);

CREATE TABLE receipt_commands (
    tenant_id TEXT NOT NULL,
    operation TEXT NOT NULL,
    request_key TEXT NOT NULL,
    fingerprint TEXT NOT NULL,
    result_code TEXT,
    response_code INTEGER,
    PRIMARY KEY (tenant_id, operation, request_key)
);
~~~

Cần **NOT NULL**, quyền truy cập, thời điểm, phiên bản, receipt result, transaction boundary và chính sách TTL trong triển khai thật.

6. **Không UNIQUE:** cả hai transaction có thể INSERT và commit, tạo duplicate. **Có UNIQUE:** một INSERT thành công, request còn lại gặp conflict hoặc `DO NOTHING`; API cần biết **cùng intent hay khác intent**, trả receipt cũ hoặc báo business conflict đúng quy tắc.
7. Khóa inbox là **`(consumer_id, event_id)`**: `inventory-v1/EV55` và `reporting-v1/EV55` là hai tác động độc lập hợp lệ, mỗi consumer chỉ thực hiện tác động của mình một lần.
8. Ghi **outbox event trong cùng transaction với business mutation**, rồi relay đọc và publish; consumer vẫn cần inbox vì relay có thể gửi lại sau crash.
9. **Không.** Có thể thao tác cũ đã tạo tác động; cần kiểm tra business ID/operation ID, retention/reconciliation và hợp đồng TTL. Không chỉ dựa vào việc receipt đã bị xóa.
10. Ví dụ: `tenant_id`, `operation`, `idempotency_key`, `payload_fingerprint`, `canonicalization_version`, `business_key`, `source_system`, `request_at`, `evaluated_at`, `result_code`, `response_code`, `receipt_version`, `attempt_id`, `retry_count`, `event_id`, `transaction_id`, `owner`, `reason_code`, `retention_expires_at`.

## 18. Ghi nhớ

- **UNIQUE/PRIMARY KEY** bảo vệ **dữ liệu đã lưu** theo grain và phạm vi khóa; **idempotency key** bảo vệ **cùng một ý định xử lý** khỏi tạo tác động nhiều lần.
- Dùng **business key** và **request key** đồng thời: cùng request key nhưng payload khác là **mismatch**, request key khác mà business key đã có là **business conflict**.
- **SELECT-then-INSERT không an toàn** trước race condition; dùng constraint, transaction và xử lý xung đột rõ ràng.
- Với thao tác chỉ ghi vào một DB, **claim + mutation + receipt trong cùng transaction** cho phép retry sau COMMIT đọc kết quả cũ, và retry sau ROLLBACK thực hiện lại.
- **Inbox** ngăn lặp tác động của consumer trong DB; **outbox** tránh mất ý định publish sau khi commit. Cả hai cần identity ổn định, retry và giám sát.
- **Không hứa exactly-once xuyên mọi hệ thống** nếu chưa có bằng chứng về phạm vi transaction và idempotency của từng hiệu ứng ngoài DB.
- Đo **replay, key mismatch, business conflict, key coverage, outbox backlog và inbox duplicate** với tử số, mẫu số, snapshot và phiên bản chính sách rõ ràng.

Trong **DATA_QUALITY**, phòng ngừa trùng lặp hiệu quả không chỉ là từ chối dòng thứ hai. Đó là việc **định danh đúng đối tượng và ý định**, bảo vệ bất biến ở nơi ghi dữ liệu, lưu kết quả có thể replay, xử lý retry/crash/đồng thời một cách có kiểm soát và giữ dấu vết để kiểm chứng tính đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời của toàn pipeline.
