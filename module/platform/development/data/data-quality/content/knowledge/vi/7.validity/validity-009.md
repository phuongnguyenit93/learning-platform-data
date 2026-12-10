# Kiểm tra trạng thái và chuyển trạng thái nghiệp vụ hợp lệ

## Mục tiêu học tập

Trong chương **Tính hợp lệ** của module **DATA_QUALITY**, trạng thái nghiệp vụ không chỉ cần thuộc danh sách giá trị cho phép mà còn phải **được tạo ra đúng trình tự và đúng điều kiện**. Một đơn hàng có trạng thái **PAID** là giá trị hợp lệ về mặt từ vựng; nhưng nếu đơn vừa ở **CREATED** và chưa từng xác nhận, việc chuyển thẳng sang **PAID** có thể vi phạm quy trình.

Bài này hướng dẫn đánh giá cả **validity theo miền giá trị (state/domain validity)** và **validity của chuyển trạng thái (transition validity)**. Đây là một phần trong đánh giá chất lượng dữ liệu theo **độ đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời**; người học sẽ thực hành data profiling, quy tắc và chỉ số, phát hiện bất thường, xử lý bản ghi lỗi và giám sát pipeline bằng SQL/Java.

Sau bài học, người học có thể:

1. Phân biệt trạng thái **đúng kiểu/đúng danh sách** với chuyển trạng thái **đúng trình tự, vai trò và điều kiện nghiệp vụ**.
2. Mô hình hóa vòng đời một đối tượng bằng **state machine**, bảng các cạnh chuyển, trạng thái bắt đầu và kết thúc.
3. Phân tích log sự kiện để phát hiện **bước nhảy không được phép**, sự kiện lặp, lịch sử thiếu, sự kiện đến sai thứ tự và các điều kiện bảo vệ chưa thỏa.
4. Thiết kế **tử số, mẫu số, tập đủ điều kiện** cho chỉ số state validity và transition validity; phân loại PASS, FAIL, UNKNOWN.
5. Sử dụng **PostgreSQL** để profiling chuỗi trạng thái và **Java 17** để tái dựng trạng thái được chấp nhận.
6. Đề xuất cách quarantine, giám sát, replay có idempotency và bảo vệ quyết định nghiệp vụ.

> **Điểm mấu chốt:** **Mọi trạng thái trong một chuỗi đều có thể hợp lệ nhưng cả chuỗi vẫn sai.** Kiểm tra miền giá trị là điều kiện cần; kiểm tra chuyển trạng thái và điều kiện nghiệp vụ mới giúp đánh giá vòng đời đối tượng.

## 1. Vì sao kiểm tra danh sách trạng thái là chưa đủ?

Một bảng order_snapshot có trường **order_state**, nhận các giá trị CREATED, CONFIRMED, PAID, FULFILLING, DELIVERED, COMPLETED, CANCELLED, REFUND_REQUESTED, REFUNDED.

Kiểm tra sau chỉ xác nhận **giá trị hiện tại nằm trong tập cho phép**:

~~~sql
SELECT order_id, order_state
FROM order_snapshot
WHERE order_state IS NULL
   OR order_state NOT IN (
       'CREATED', 'CONFIRMED', 'PAID', 'FULFILLING',
       'DELIVERED', 'COMPLETED', 'CANCELLED',
       'REFUND_REQUESTED', 'REFUNDED'
   );
~~~

Giả sử kết quả truy vấn rỗng. Điều đó **không chứng minh** đơn hàng đã đi qua quy trình hợp lệ. Ví dụ:

| Diễn biến | Từng trạng thái hợp lệ? | Chuyển trạng thái hợp lệ? |
|---|---|---|
| CREATED → CONFIRMED → PAID | Có | Có, theo quy tắc mẫu trong bài |
| CREATED → PAID | Có | **Không**, bỏ qua CONFIRMED |
| CREATED → CANCELLED → CONFIRMED | Có | **Không**, rời trạng thái kết thúc CANCELLED |
| CREATED → CONFIRMED → PAID → PAID | Có | **Không**, nếu log biểu diễn các lần *đổi* trạng thái khác nhau |
| CREATED → CONFIRMED → PAID → REFUND_REQUESTED → REFUNDED | Có | Có, nếu đủ điều kiện hoàn tiền |

Các trường hợp này minh họa một **hợp đồng nghiệp vụ giả định**. Một hệ thống thực tế có thể cho phép chuyển thẳng CREATED → PAID, tái mở đơn CANCELLED hoặc cho phép tự chuyển trạng thái khi ghi lại snapshot. Vì vậy, **không được suy quy tắc từ ví dụ hoặc chỉ từ tần suất đã quan sát**; cần chủ nghiệp vụ xác nhận phiên bản state machine có hiệu lực.

### 1.1. Phân biệt trạng thái và sự kiện

- **State (trạng thái):** thuộc tính hiện tại của đối tượng tại một thời điểm, ví dụ đơn đang PAID.
- **Transition (chuyển trạng thái):** hành động/biến cố biến trạng thái trước thành trạng thái sau, ví dụ CONFIRMED → PAID.
- **Event (sự kiện):** bản ghi về sự thay đổi hoặc ý định thay đổi; nên có event_id, order_id, thời điểm, sequence/version và metadata nguồn.
- **Command (yêu cầu hành động):** đề nghị chuyển trạng thái; có thể **bị từ chối** vì vi phạm guard hoặc quyền.
- **Snapshot:** ảnh trạng thái tại một mốc; chỉ có trạng thái cuối **không đủ để suy toàn bộ lịch sử**.

Ví dụ, client gửi lệnh thanh toán **hai lần**. Hệ thống có thể xử lý lệnh thứ hai theo cách idempotent, **không sinh thêm một chuyển trạng thái**, dù khách hàng gửi trùng yêu cầu. Đó là tình huống khác với hai event_id khác nhau cùng tuyên bố chuyển PAID → PAID trong log chuyển trạng thái.

## 2. Thiết kế state machine nghiệp vụ

Một state machine được mô tả bởi:

- **S:** tập trạng thái được chấp nhận.
- **S₀:** trạng thái khởi tạo hợp lệ; trong ví dụ là CREATED.
- **T:** tập cạnh chuyển có hướng **(from_state, to_state)** được cho phép.
- **F:** tập trạng thái kết thúc, ví dụ COMPLETED, CANCELLED, REFUNDED.
- **Guard:** điều kiện bổ sung, ví dụ đã có bằng chứng thanh toán, người dùng đủ quyền hoặc yêu cầu hoàn tiền được chấp thuận.
- **Action/side effect:** công việc chỉ được thực hiện sau chuyển trạng thái hợp lệ, ví dụ phát lệnh giao, ghi nhận thanh toán, hoàn tiền.

### 2.1. State machine ví dụ của đơn hàng

~~~mermaid
flowchart LR
    A["CREATED"] --> B["CONFIRMED"]
    A --> X["CANCELLED"]
    B --> C["PAID"]
    B --> X
    C --> D["FULFILLING"]
    D --> E["DELIVERED"]
    E --> F["COMPLETED"]
    C --> R["REFUND_REQUESTED"]
    E --> R
    R --> Z["REFUNDED"]
~~~

Trong mô hình minh họa này, **COMPLETED, CANCELLED và REFUNDED là trạng thái kết thúc**; không có cạnh đi ra. Không có cạnh PAID → PAID; cùng một trạng thái lặp lại chỉ chấp nhận được nếu loại dữ liệu là **snapshot/heartbeat** hoặc sự kiện trùng được xử lý theo hợp đồng riêng.

| From | To hợp lệ | Điều kiện nghiệp vụ thường phải xem xét |
|---|---|---|
| CREATED | CONFIRMED, CANCELLED | Đơn tồn tại, chưa bị xử lý và người thao tác được phép |
| CONFIRMED | PAID, CANCELLED | Đủ bằng chứng thanh toán khi sang PAID |
| PAID | FULFILLING, REFUND_REQUESTED | Đã chốt tiền; đáp ứng điều kiện giao/hoàn |
| FULFILLING | DELIVERED | Có xác nhận giao hàng đáng tin cậy |
| DELIVERED | COMPLETED, REFUND_REQUESTED | Kết thúc hợp lệ hoặc mở quy trình hoàn |
| REFUND_REQUESTED | REFUNDED | Kết quả hoàn tiền được xác minh |
| CANCELLED, COMPLETED, REFUNDED | Không có | Kết thúc vòng đời trong phiên bản quy tắc này |

Bảng trên là **quy tắc v1 của bài học**, không phải quy định chung cho ngành thương mại điện tử. Hệ thống có luồng xử lý đổi trả một phần, thất bại khi giao, hủy sau thanh toán, sửa đơn hoặc giao nhiều kiện sẽ cần các trạng thái, guard và quy tắc riêng.

### 2.2. Một cạnh hợp lệ vẫn có thể thiếu điều kiện bảo vệ

CONFIRMED → PAID xuất hiện trong đồ thị nhưng **chưa đủ để khẳng định chuyển đổi hợp lệ**. Có thể cần xác minh:

- Giao dịch thanh toán có **bằng chứng từ nguồn đáng tin**, số tiền, đơn vị tiền tệ và order_id có khớp không?
- Người hoặc dịch vụ phát lệnh có quyền thao tác với đối tượng này không?
- Phiên bản trạng thái hiện tại có còn là CONFIRMED khi lệnh được xử lý không?
- Sự kiện có bị phát lại hoặc bị gửi bởi một nguồn đã lỗi thời không?
- Đã tới hạn hoặc đáp ứng điều kiện thời gian của chuyển trạng thái chưa?

**Validity của cạnh**, **validity của guard**, **accuracy của bằng chứng thanh toán** và **tính kịp thời** liên quan với nhau nhưng là các phép kiểm tra khác nhau. Không được xem status = PAID hoặc cờ verified=true do chính payload không đáng tin tự khai báo là bằng chứng đã thu tiền.

## 3. Định nghĩa dữ liệu cần có để kiểm tra lịch sử

Một bảng sự kiện cần cung cấp đủ thông tin để biết **“trạng thái trước”** và **“trạng thái sau”**, hoặc đủ dữ liệu để tái dựng chúng.

| Trường | Ý nghĩa | Vì sao cần? |
|---|---|---|
| order_id | Định danh đối tượng nghiệp vụ | Phân hoạch lịch sử đúng từng đơn |
| event_id | Định danh duy nhất của sự kiện | Phát hiện và xử lý lại sự kiện trùng |
| sequence_no / aggregate_version | Số phiên bản tăng đơn điệu theo đối tượng | Xác lập thứ tự logic và phát hiện khoảng trống |
| from_state, to_state | Trạng thái trước/sau, nếu nguồn có cung cấp | Đối soát điều kiện trước với trạng thái thực tế |
| event_at | Thời gian sự kiện phát sinh | Phân tích độ trễ và trình tự thời gian |
| ingested_at | Thời điểm hệ thống nhận sự kiện | Nhận diện sự kiện đến muộn/khác thứ tự |
| command_id / correlation_id | Liên kết yêu cầu hoặc workflow | Phân biệt retry, hành động mới và chuỗi liên quan |
| actor, source_service | Ai/hệ thống nào yêu cầu thay đổi | Kiểm tra quyền, nguồn tin cậy và trách nhiệm |
| rule_version | Phiên bản state machine có hiệu lực | Đánh giá đúng quy tắc tại thời điểm sự kiện |
| evidence_reference | Liên kết chứng từ/giao dịch đã kiểm chứng | Thực thi guard và điều tra sự cố |

Một hệ thống chỉ lưu **status hiện tại** thường **không đủ bằng chứng** để xác nhận mọi chuyển trạng thái quá khứ. Không thể nội suy “đã qua CONFIRMED” chỉ từ trạng thái PAID hiện tại. Khi lịch sử thiếu, cần kết quả **UNKNOWN_HISTORY** hoặc kiểm tra trên nguồn authoritative thay vì tự kết luận toàn bộ hợp lệ.

### 3.1. Thứ tự sự kiện và dữ liệu đến muộn

Không nên mặc nhiên sắp xếp chuỗi bằng **ingested_at**: event số 3 có thể đến trước event số 2 qua mạng. Nếu có **sequence_no** hoặc version tăng đơn điệu đáng tin cậy, có thể dùng nó để xác định thứ tự nghiệp vụ, rồi so sánh event_at để nhận diện lỗi đồng hồ hoặc điều kiện thời gian.

- **Thiếu sequence:** ví dụ 1, 2, 4, có thể đã mất event 3. Không nên suy trực tiếp rằng chuyển 2 → 4 là sai nếu trạng thái trung gian chưa tới; báo **UNKNOWN_GAP**.
- **Trùng event_id:** có thể là redelivery hợp lệ; dedup theo khóa và idempotency trước khi kiểm tra cạnh. Nếu cùng event_id nhưng nội dung khác nhau, đó là xung đột cần điều tra.
- **Trùng sequence nhưng khác event_id:** có thể là tranh chấp phiên bản hoặc sự kiện nguồn sai, không được tự chọn một bản tùy ý.
- **Event đến muộn:** chờ watermark/grace period theo chính sách; kết quả trước thời điểm chốt có thể là PROVISIONAL.
- **Sự kiện sửa/correction:** cần version/chuỗi hiệu lực và dấu vết điều chỉnh; không xóa âm thầm lịch sử.
- **Đổi phiên bản workflow:** phải áp state machine có hiệu lực cho từng event hoặc triển khai migration được phê duyệt.

## 4. Định nghĩa chỉ số hợp lệ cho trạng thái và chuyển trạng thái

Một chỉ số DQ cần công bố **đơn vị đếm, scope, tập đủ điều kiện, tử số, mẫu số và các nhóm không đủ bằng chứng**.

### 4.1. State/domain validity

Đơn vị đếm là **event hoặc snapshot** có trạng thái cần kiểm tra, không phải mặc định một đơn hàng.

~~~text
E_state = sự kiện/snapshot thuộc kỳ và phiên bản quy tắc phải có trạng thái
D_state = số phần tử E_state
P_state = số phần tử có trạng thái thuộc tập S theo đúng phiên bản

State validity = 100 × P_state / D_state
~~~

NULL hoặc trạng thái ngoài danh sách có thể là FAIL nếu trạng thái là trường bắt buộc. Bản ghi không có trường để biết có thuộc scope không phải được tách **UNKNOWN_SCOPE**, tránh loại khỏi báo cáo.

### 4.2. Initial-state validity

Giả định lịch sử bắt đầu từ thời điểm tạo đối tượng và đã đủ sự kiện:

~~~text
E_initial = các đối tượng có lịch sử khởi tạo đầy đủ trong kỳ
D_initial = số đối tượng trong E_initial
P_initial = số đối tượng có event đầu tiên đưa vào CREATED

Initial-state pass rate = 100 × P_initial / D_initial
~~~

Nếu bắt đầu tiêu thụ log giữa vòng đời hoặc thiếu event đầu, **không được tính trạng thái đầu quan sát là khởi tạo sai chắc chắn**. Đưa đối tượng vào **UNKNOWN_HISTORY**, tìm snapshot baseline hoặc log nguồn trước đó để xác minh.

### 4.3. Transition validity

Với mỗi cặp hai **sự kiện đổi trạng thái liên tiếp của cùng đối tượng**, có thứ tự logic đầy đủ, dùng trạng thái trước/sau làm đơn vị đánh giá.

~~~text
E_transition = các cặp (state trước, state sau) có lịch sử đủ
D_transition = số cặp trong E_transition
P_transition = số cặp thuộc danh sách cạnh T và đủ guard được kiểm chứng
F_transition = số cặp chắc chắn vi phạm
Q_transition = số cặp chưa đủ bằng chứng (mất lịch sử, thiếu guard, thiếu version)

Nếu E đã xác định:
D_transition = P_transition + F_transition + Q_transition
Strict pass rate = 100 × P_transition / D_transition
Unknown rate     = 100 × Q_transition / D_transition
~~~

Có hai chỉ số nên phân biệt khi thiết kế báo cáo:

- **Graph transition validity:** cạnh có tồn tại trong T hay không, dựa trên cặp trạng thái quan sát và rule version.
- **Business transition validity:** cạnh đúng **và guard được xác thực**. Nếu không có bằng chứng guard, không được xem business transition là PASS.

Một số đơn vị **không áp dụng**: bản ghi snapshot cùng trạng thái lặp lại khi không có event đổi trạng thái; hoặc event không thuộc luồng trạng thái đang đo. Chúng không nên tự được tính như một chuyển trạng thái PASS.

### 4.4. Đo tỷ lệ theo đối tượng hay theo sự kiện?

| Metric | Mẫu số | Dùng khi nào? |
|---|---|---|
| Tỷ lệ **cặp chuyển hợp lệ** | Số cặp chuyển đủ điều kiện | Theo dõi chất lượng luồng sự kiện |
| Tỷ lệ **đơn có toàn bộ vòng đời hợp lệ** | Số đơn có lịch sử đủ để đánh giá | Đánh giá tỷ lệ đối tượng hoàn toàn sạch |
| Tỷ lệ **đơn có ít nhất một vi phạm** | Số đơn có lịch sử đủ để đánh giá | Ước lượng số đối tượng cần điều tra |
| Tỷ lệ **event có state trong domain** | Số event phải có trạng thái | Phát hiện sai miền giá trị |

Một đơn phát sinh 100 lần chuyển không nên có trọng số giống một đơn chỉ có 2 lần nếu đang đo **tỷ lệ chuyển**; nhưng khi đo **tỷ lệ đơn bị ảnh hưởng**, mỗi đơn nên được tính một lần. Cần đặt tên metric phản ánh đúng đơn vị, không gọi chung là “trạng thái hợp lệ 99%”.

## 5. Thực hành PostgreSQL: tìm chuyển trạng thái bất thường

Ví dụ này dùng **PostgreSQL** và các bảng tạm. Dữ liệu mô phỏng **event log đủ lịch sử từ lúc tạo đơn**, không phải tập snapshot, và **event_id** phân biệt một sự kiện với bản sao gửi lại.

### 5.1. Tạo danh mục và bảng cạnh được phép

~~~sql
CREATE TEMP TABLE state_catalog (
    state_code  text PRIMARY KEY,
    is_terminal boolean NOT NULL
);

INSERT INTO state_catalog VALUES
('CREATED', false),
('CONFIRMED', false),
('PAID', false),
('FULFILLING', false),
('DELIVERED', false),
('REFUND_REQUESTED', false),
('COMPLETED', true),
('CANCELLED', true),
('REFUNDED', true);

CREATE TEMP TABLE allowed_transitions (
    from_state text NOT NULL REFERENCES state_catalog (state_code),
    to_state   text NOT NULL REFERENCES state_catalog (state_code),
    PRIMARY KEY (from_state, to_state)
);

INSERT INTO allowed_transitions VALUES
('CREATED', 'CONFIRMED'),
('CREATED', 'CANCELLED'),
('CONFIRMED', 'PAID'),
('CONFIRMED', 'CANCELLED'),
('PAID', 'FULFILLING'),
('PAID', 'REFUND_REQUESTED'),
('FULFILLING', 'DELIVERED'),
('DELIVERED', 'COMPLETED'),
('DELIVERED', 'REFUND_REQUESTED'),
('REFUND_REQUESTED', 'REFUNDED');
~~~

Một trạng thái kết thúc không có cạnh xuất phát trong bảng. Để thay đổi quy trình thực tế, cần **phê duyệt và phiên bản hóa bảng cạnh**, không tự thêm cạnh chỉ vì dữ liệu xấu xuất hiện thường xuyên.

### 5.2. Tạo log sự kiện giả lập

~~~sql
CREATE TEMP TABLE order_state_events (
    order_id    text NOT NULL,
    event_id    text PRIMARY KEY,
    sequence_no integer NOT NULL,
    to_state    text,
    event_at    timestamptz NOT NULL,
    ingested_at timestamptz NOT NULL,
    UNIQUE (order_id, sequence_no)
);

INSERT INTO order_state_events (
    order_id, event_id, sequence_no,
    to_state, event_at, ingested_at
)
SELECT
    v.order_id,
    v.event_id,
    v.sequence_no,
    v.to_state,
    TIMESTAMPTZ '2026-11-05 08:00:00+07'
        + v.sequence_no * interval '1 minute',
    TIMESTAMPTZ '2026-11-05 08:00:00+07'
        + v.sequence_no * interval '1 minute'
        + interval '30 seconds'
FROM (VALUES
    ('O101', 'O101-1', 1, 'CREATED'),
    ('O101', 'O101-2', 2, 'CONFIRMED'),
    ('O101', 'O101-3', 3, 'PAID'),
    ('O101', 'O101-4', 4, 'FULFILLING'),
    ('O101', 'O101-5', 5, 'DELIVERED'),
    ('O101', 'O101-6', 6, 'COMPLETED'),

    ('O102', 'O102-1', 1, 'CREATED'),
    ('O102', 'O102-2', 2, 'PAID'),

    ('O103', 'O103-1', 1, 'CREATED'),
    ('O103', 'O103-2', 2, 'CANCELLED'),
    ('O103', 'O103-3', 3, 'CONFIRMED'),

    ('O104', 'O104-1', 1, 'CREATED'),
    ('O104', 'O104-2', 2, 'CONFIRMED'),
    ('O104', 'O104-3', 3, 'PAID'),
    ('O104', 'O104-4', 4, 'PAID'),

    ('O105', 'O105-1', 1, 'CREATED'),
    ('O105', 'O105-2', 2, 'CONFIRMED'),
    ('O105', 'O105-3', 3, 'PAID'),
    ('O105', 'O105-4', 4, 'REFUND_REQUESTED'),
    ('O105', 'O105-5', 5, 'REFUNDED'),

    ('O106', 'O106-1', 1, 'PAID'),

    ('O107', 'O107-1', 1, 'CREATED'),
    ('O107', 'O107-2', 2, 'CONFIRMED'),
    ('O107', 'O107-3', 3, 'PAID'),
    ('O107', 'O107-4', 4, 'REFUND_REQUESTED'),
    ('O107', 'O107-5', 5, 'COMPLETED')
) AS v(order_id, event_id, sequence_no, to_state);
~~~

Tổng cộng **26 sự kiện của 7 đơn**. Tất cả to_state trong bộ mẫu đều thuộc danh mục trạng thái, nhưng có một số chuyển không được phép.

Bảng tạm có khóa duy nhất để làm rõ ví dụ. Với dữ liệu đầu vào thực, **raw landing cần giữ cả các bản ghi trùng/xung đột** để profiling; không nên chỉ kiểm tra bảng đã loại hết lỗi bởi ràng buộc database. Sau khi xác minh nguồn, xây dựng tập sự kiện canonical mới áp dụng điều kiện uniqueness.

### 5.3. Kiểm tra miền trạng thái

~~~sql
SELECT
    count(*) AS total_events,
    count(c.state_code) AS known_state_events,
    count(*) - count(c.state_code) AS invalid_or_null_state_events,
    round(
        100.0 * count(c.state_code) / nullif(count(*), 0), 2
    ) AS state_domain_validity_pct
FROM order_state_events AS e
LEFT JOIN state_catalog AS c
  ON c.state_code = e.to_state;
~~~

Kết quả **26/26 = 100%**. Con số này chỉ chứng minh các sự kiện ghi trạng thái có **giá trị thuộc domain**, chưa chứng minh đường chuyển trạng thái hợp lệ.

### 5.4. So sánh từng event với trạng thái trước

Tạo view phân loại, dùng **sequence_no** để sắp xếp lịch sử của từng đơn. **LAG** lấy trạng thái quan sát liền trước; **ROW_NUMBER** phân biệt event đầu.

~~~sql
CREATE TEMP VIEW assessed_event_transitions AS
WITH ordered AS (
    SELECT
        e.*,
        lag(e.to_state) OVER (
            PARTITION BY e.order_id
            ORDER BY e.sequence_no
        ) AS from_state,
        row_number() OVER (
            PARTITION BY e.order_id
            ORDER BY e.sequence_no
        ) AS row_no
    FROM order_state_events AS e
)
SELECT
    e.order_id,
    e.event_id,
    e.sequence_no,
    e.row_no,
    e.from_state,
    e.to_state,
    CASE
        WHEN e.row_no = 1 AND e.to_state = 'CREATED'
            THEN 'PASS_INITIAL'
        WHEN e.row_no = 1
            THEN 'FAIL_INITIAL'
        WHEN next_state.state_code IS NULL
            THEN 'FAIL_UNKNOWN_TARGET'
        WHEN prev_state.state_code IS NULL
            THEN 'UNKNOWN_PREVIOUS_STATE'
        WHEN t.to_state IS NOT NULL
            THEN 'PASS_TRANSITION'
        ELSE 'FAIL_TRANSITION'
    END AS verdict
FROM ordered AS e
LEFT JOIN state_catalog AS next_state
  ON next_state.state_code = e.to_state
LEFT JOIN state_catalog AS prev_state
  ON prev_state.state_code = e.from_state
LEFT JOIN allowed_transitions AS t
  ON t.from_state = e.from_state
 AND t.to_state = e.to_state;
~~~

Xem các trường hợp cần điều tra:

~~~sql
SELECT order_id, event_id, from_state, to_state, verdict
FROM assessed_event_transitions
WHERE verdict NOT IN ('PASS_INITIAL', 'PASS_TRANSITION')
ORDER BY order_id, sequence_no;
~~~

Kết quả mong đợi:

| Đơn | Event | Từ | Sang | Phát hiện |
|---|---|---|---|---|
| O102 | O102-2 | CREATED | PAID | FAIL_TRANSITION: bỏ qua CONFIRMED |
| O103 | O103-3 | CANCELLED | CONFIRMED | FAIL_TRANSITION: rời trạng thái kết thúc |
| O104 | O104-4 | PAID | PAID | FAIL_TRANSITION: tự chuyển khi log phải ghi thay đổi |
| O106 | O106-1 | Không có | PAID | FAIL_INITIAL: không khởi tạo CREATED trong **bộ lịch sử đầy đủ được giả định** |
| O107 | O107-5 | REFUND_REQUESTED | COMPLETED | FAIL_TRANSITION: không có cạnh hợp lệ |

**O106 cần giải thích đúng:** chỉ có thể gọi FAIL_INITIAL khi nguồn bảo đảm đây là **lịch sử đầy đủ từ lúc tạo đơn**. Nếu đây là dữ liệu CDC bắt đầu giữa vòng đời hoặc thiếu sự kiện trước thời điểm thu thập, kết luận phù hợp là **UNKNOWN_HISTORY**. Không áp một quy tắc khởi tạo sai cho dữ liệu chỉ là một lát cắt.

### 5.5. Tính tỷ lệ riêng cho trạng thái đầu và các bước chuyển

~~~sql
SELECT
    count(*) AS total_events,
    count(*) FILTER (WHERE row_no = 1) AS initial_checks,
    count(*) FILTER (
        WHERE verdict = 'PASS_INITIAL'
    ) AS initial_pass,
    count(*) FILTER (WHERE row_no > 1) AS transition_checks,
    count(*) FILTER (
        WHERE verdict = 'PASS_TRANSITION'
    ) AS transition_pass,
    count(*) FILTER (
        WHERE verdict = 'FAIL_TRANSITION'
    ) AS transition_fail,
    round(
        100.0 * count(*) FILTER (
            WHERE verdict = 'PASS_INITIAL'
        )
        / nullif(count(*) FILTER (WHERE row_no = 1), 0), 2
    ) AS initial_pass_pct,
    round(
        100.0 * count(*) FILTER (
            WHERE verdict = 'PASS_TRANSITION'
        )
        / nullif(count(*) FILTER (WHERE row_no > 1), 0), 2
    ) AS transition_pass_pct
FROM assessed_event_transitions;
~~~

Kết quả từ bộ mẫu:

| Tổng sự kiện | Kiểm tra khởi tạo | Khởi tạo đạt | Kiểm tra cặp chuyển | Cặp chuyển đạt | Cặp chuyển lỗi |
|---:|---:|---:|---:|---:|---:|
| 26 | 7 | 6 | 19 | 15 | 4 |

**Initial pass = 6/7 = 85,71%**; **graph transition pass = 15/19 = 78,95%**. Trong khi đó, state/domain validity là **100%**. Đây là lý do cần cả hai cấp kiểm tra.

Bảng mẫu không có sequence gap, target state lạ hay thiếu guard; truy vấn trên chỉ đo **cạnh đồ thị**. Khi mở rộng sang nguồn thật, phải tách các trường hợp không đủ bằng chứng thành UNKNOWN và tính **D = PASS + FAIL + UNKNOWN** để tránh làm đẹp tỷ lệ bằng cách loại các event không thể kết luận.

### 5.6. Phát hiện lịch sử có lỗ hổng hoặc timestamp bất thường

~~~sql
WITH ordered AS (
    SELECT
        e.*,
        lag(sequence_no) OVER (
            PARTITION BY order_id ORDER BY sequence_no
        ) AS previous_sequence,
        lag(event_at) OVER (
            PARTITION BY order_id ORDER BY sequence_no
        ) AS previous_event_at
    FROM order_state_events AS e
)
SELECT
    order_id, event_id, sequence_no, previous_sequence,
    event_at, previous_event_at,
    CASE
        WHEN previous_sequence IS NULL AND sequence_no <> 1
            THEN 'MISSING_INITIAL_SEQUENCE'
        WHEN previous_sequence IS NOT NULL
         AND sequence_no <> previous_sequence + 1
            THEN 'SEQUENCE_GAP'
        WHEN previous_event_at IS NOT NULL
         AND event_at < previous_event_at
            THEN 'EVENT_TIME_REVERSAL'
    END AS anomaly
FROM ordered
WHERE (previous_sequence IS NULL AND sequence_no <> 1)
   OR (previous_sequence IS NOT NULL
       AND sequence_no <> previous_sequence + 1)
   OR (previous_event_at IS NOT NULL
       AND event_at < previous_event_at)
ORDER BY order_id, sequence_no;
~~~

Với dữ liệu giả lập, truy vấn **không trả dòng nào**. Trong thực tế, event_at đảo chiều có thể do đồng hồ lệch hoặc dữ liệu sửa, cần xác minh; không mặc nhiên sắp xếp lại theo thời gian đến hệ thống. Trường hợp có gap phải kiểm tra nguồn và watermark trước khi đánh giá cặp trạng thái hai bên khoảng trống.

**Giới hạn kỹ thuật của mẫu SQL:** Đây là phép profiling trên **hai trạng thái quan sát liền nhau**, không phải bộ thực thi workflow. Nếu một event vi phạm đã được ghi vào log, event tiếp theo có thể khớp cạnh từ trạng thái sai đó, trong khi state machine có khả năng **đã từ chối event vi phạm và không cập nhật trạng thái thực**. Muốn bảo vệ hệ thống, cần validate **trước khi commit**, dựa trên trạng thái đã chấp nhận và guard; Java bên dưới minh họa hướng tiếp cận này.

## 6. Kiểm soát chuyển trạng thái bằng Java 17

Khi xử lý lệnh hoặc sự kiện, ứng dụng cần phân biệt **trạng thái dự kiến được chấp nhận** với **to_state do event tự khai báo**. Ví dụ sau duyệt theo sequence_no, từ chối cạnh không được phép, không cập nhật trạng thái khi bị từ chối và không cố suy diễn một lịch sử có gap.

~~~java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

public final class OrderTransitionInspector {
    enum State {
        CREATED, CONFIRMED, PAID, FULFILLING, DELIVERED,
        COMPLETED, CANCELLED, REFUND_REQUESTED, REFUNDED
    }

    private static final Map<State, Set<State>> EDGES = Map.of(
        State.CREATED, Set.of(State.CONFIRMED, State.CANCELLED),
        State.CONFIRMED, Set.of(State.PAID, State.CANCELLED),
        State.PAID, Set.of(State.FULFILLING, State.REFUND_REQUESTED),
        State.FULFILLING, Set.of(State.DELIVERED),
        State.DELIVERED, Set.of(State.COMPLETED, State.REFUND_REQUESTED),
        State.REFUND_REQUESTED, Set.of(State.REFUNDED)
    );

    public record Event(
        String orderId,
        String eventId,
        int sequenceNo,
        String toState,
        boolean trustedPaymentVerified
    ) {}

    public record Finding(
        String eventId,
        String acceptedFromState,
        String requestedToState,
        String result
    ) {}

    // Gọi cho các event của một order_id, từ đầu vòng đời.
    public static List<Finding> inspectOrder(List<Event> events) {
        List<Event> ordered = new ArrayList<>(events);
        ordered.sort(Comparator.comparingInt(Event::sequenceNo));

        List<Finding> findings = new ArrayList<>();
        Set<String> processedEventIds = new HashSet<>();
        State accepted = null;
        int expectedSequence = 1;
        boolean completeHistory = true;

        for (Event event : ordered) {
            String from = accepted == null ? null : accepted.name();

            // Cùng event_id được phát lại: ghi nhận và bỏ qua khi replay.
            // Production còn phải xác minh payload khớp với event gốc.
            if (event.eventId() == null
                    || !processedEventIds.add(event.eventId())) {
                findings.add(new Finding(event.eventId(), from,
                        event.toState(), "DUPLICATE_OR_MISSING_EVENT_ID"));
                continue;
            }

            if (event.sequenceNo() != expectedSequence) {
                completeHistory = false;
                expectedSequence = event.sequenceNo() + 1;
                findings.add(new Finding(event.eventId(), from,
                        event.toState(), "UNKNOWN_SEQUENCE_GAP"));
                continue;
            }
            expectedSequence++;

            if (!completeHistory) {
                findings.add(new Finding(event.eventId(), from,
                        event.toState(), "UNKNOWN_HISTORY"));
                continue;
            }

            State requested;
            try {
                requested = State.valueOf(event.toState());
            } catch (IllegalArgumentException | NullPointerException ex) {
                findings.add(new Finding(event.eventId(), from,
                        event.toState(), "FAIL_UNKNOWN_STATE"));
                continue;
            }

            if (accepted == null) {
                if (requested == State.CREATED) {
                    accepted = requested;
                    findings.add(new Finding(event.eventId(), null,
                            event.toState(), "PASS_INITIAL"));
                } else {
                    completeHistory = false;
                    findings.add(new Finding(event.eventId(), null,
                            event.toState(), "FAIL_INITIAL"));
                }
                continue;
            }

            if (!EDGES.getOrDefault(accepted, Set.of())
                    .contains(requested)) {
                findings.add(new Finding(event.eventId(), from,
                        event.toState(), "FAIL_TRANSITION"));
                continue; // Không cập nhật trạng thái được chấp nhận.
            }

            // Ví dụ guard: giá trị phải do dịch vụ thanh toán đáng tin xác minh.
            if (requested == State.PAID
                    && !event.trustedPaymentVerified()) {
                findings.add(new Finding(event.eventId(), from,
                        event.toState(), "FAIL_PAYMENT_GUARD"));
                continue;
            }

            accepted = requested;
            findings.add(new Finding(event.eventId(), from,
                    event.toState(), "PASS_TRANSITION"));
        }
        return findings;
    }
}
~~~

**Những điều cần hiểu khi dùng ví dụ:**

- Hàm này giả định input là **các event của đúng một order_id**, đã thu thập đầy đủ từ lúc tạo. Nên validate order_id, event_id, sequence_no và version ở đầu pipeline trước khi gọi.
- **trustedPaymentVerified** phải do một thành phần đáng tin kiểm tra dựa trên **chứng cứ thanh toán độc lập**, không lấy nguyên cờ boolean do client tự gửi. Code chỉ minh họa kết quả của bước kiểm chứng đó.
- Một event bị từ chối **không thay đổi accepted state**. Event tiếp theo phải đánh giá so với trạng thái đã chấp nhận. Nếu đang **phân tích log đã ghi sai** và không biết hệ thống có thực sự từ chối event, phải so sánh với nhật ký trạng thái authoritative thay vì khẳng định đây là thực trạng.
- Khi lịch sử có gap, code trả UNKNOWN cho các event còn lại; không tự cho phép nhảy cóc. Nếu có snapshot trạng thái **đã được xác minh** và version phù hợp, có thể khôi phục điểm bắt đầu và tiếp tục replay.
- Bản sao cùng event_id nên được xử lý idempotent; nếu **payload của hai bản cùng event_id khác nhau**, phải báo xung đột, không âm thầm bỏ qua.
- Trong production, lệnh đổi trạng thái cần **giao dịch atomic/optimistic locking**, đặc biệt khi hai request cạnh tranh cùng một trạng thái. Ví dụ kiểm tra phiên bản trước khi cập nhật:

~~~sql
-- Minh họa cho bảng trạng thái hiện tại trong hệ thống thực.
-- Chỉ thành công nếu đơn vẫn ở CONFIRMED và version vẫn bằng 7.
UPDATE order_current_state
SET order_state = 'PAID',
    version = version + 1
WHERE order_id = 'O101'
  AND order_state = 'CONFIRMED'
  AND version = 7
RETURNING order_id, order_state, version;
~~~

Truy vấn UPDATE chỉ là **bước cập nhật có điều kiện**, không tự xác minh thanh toán hoặc quyền thao tác. Quy trình ứng dụng phải kiểm tra guard trước, ghi sự kiện và cập nhật trạng thái nhất quán trong transaction hoặc qua cơ chế transactional outbox phù hợp. Nếu UPDATE không trả dòng nào, trạng thái/version đã đổi hoặc khóa không tồn tại; cần đọc lại và xử lý xung đột, **không ép ghi đè**.

## 7. Phát hiện bất thường và xử lý dữ liệu lỗi

### 7.1. Phân loại mã lỗi theo nguyên nhân

| Mã lỗi | Dấu hiệu | Cách xử lý gợi ý |
|---|---|---|
| INVALID_STATE_DOMAIN | Trạng thái NULL/ngoài danh sách | Quarantine payload, xác minh mapping hoặc version |
| INVALID_INITIAL_STATE | Event đầu đã xác minh đầy đủ lịch sử nhưng không vào trạng thái khởi tạo | Chặn chuyển, kiểm tra nguồn tạo đơn |
| INVALID_TRANSITION | Cạnh from → to không thuộc bảng T | Giữ nguyên trạng thái được chấp nhận, ghi sự cố |
| GUARD_NOT_VERIFIED | Cạnh hợp lệ nhưng thiếu xác thực thanh toán/ủy quyền | Giữ request để xác minh, không thực thi side effect |
| UNKNOWN_HISTORY | Không có lịch sử đầy đủ hoặc không biết trạng thái trước | Đối soát snapshot/log nguồn, không ép kết luận FAIL |
| SEQUENCE_GAP | Thiếu event hoặc version giữa hai bước | Yêu cầu replay từ nguồn, chờ watermark nếu còn trong SLA |
| DUPLICATE_EVENT_ID | Event được nhận lại | Idempotency; kiểm tra payload có nhất quán |
| SEQUENCE_CONFLICT | Hai event khác nhau cùng version | Cách ly và xử lý tranh chấp/nguồn phát |
| TERMINAL_STATE_REOPEN | Có lệnh ra khỏi trạng thái kết thúc mà không có quy tắc | Chặn hoặc yêu cầu workflow phiên bản khác |
| EVENT_TIME_REVERSAL | Thời điểm sự kiện đảo chiều so với version | Điều tra clock skew, timezone và nguồn |

**Quarantine không có nghĩa xóa sự kiện khỏi các chỉ số chất lượng.** Luồng xử lý có thể không cho event sai tác động tới trạng thái nghiệp vụ, nhưng cần giữ **số lượng lỗi, mã lỗi, version, nguồn, thời điểm** và tham chiếu bản gốc để truy vết. Tránh đưa dữ liệu nhạy cảm vào log không có kiểm soát truy cập.

### 7.2. Phản ứng theo tác động nghiệp vụ

- **Đơn chuẩn bị giao nhưng trạng thái PAID chưa được kiểm chứng:** giữ lệnh giao, liên hệ nguồn xác thực và chủ vận hành; không tự gán PAID.
- **Đơn đã CANCELLED nhận event CONFIRMED:** cảnh báo luồng trạng thái; không tái mở đơn nếu quy trình hiện hành không cho phép.
- **Sự kiện sequence 4 đến trước sequence 3:** buffer/chờ theo giới hạn được duyệt; nếu hết hạn vẫn thiếu, chuyển UNKNOWN_HISTORY và yêu cầu replay.
- **Retry cùng event_id đã được xử lý:** trả kết quả idempotent, không phát lại side effect giao hàng/hoàn tiền.
- **Sửa quy trình nghiệp vụ có hiệu lực từ một ngày cụ thể:** áp đúng rule_version theo kỳ hiệu lực; không đánh dấu toàn bộ lịch sử trước đó là lỗi khi quy tắc thay đổi.

### 7.3. Tránh làm mất khả năng kiểm toán

Không xóa các event “xấu” chỉ để tỷ lệ transition validity tăng. Thay vào đó:

1. Giữ sự kiện raw và provenance (nguồn, version, event_id, thời điểm, payload hash).
2. Ghi kết quả kiểm tra và hành động được phép: accepted, rejected, quarantined, duplicate, pending verification.
3. Duy trì trạng thái canonical đã chấp nhận theo quy tắc, có lịch sử thay đổi.
4. Khi cần sửa nguồn, thêm correction/replay có định danh và version, lưu liên kết sự cố.
5. Đánh giá lại chỉ số theo đúng cửa sổ sau backfill; giữ cả kết quả ban đầu và kết quả sửa.

## 8. Giám sát tính hợp lệ của vòng đời trong pipeline

Một dashboard Data Quality cần có các chỉ số độc lập thay vì gộp hết thành “validity 99%”.

| Chỉ số | Tử số / mẫu số | Mục đích |
|---|---|---|
| **State/domain pass rate** | Event có to_state thuộc danh mục / event cần có trạng thái | Phát hiện giá trị sai hoặc mapping lạ |
| **Graph transition pass rate** | Cặp chuyển có cạnh được phép / tổng cặp đủ điều kiện | Phát hiện thứ tự chuyển không hợp lệ |
| **Business transition pass rate** | Cặp có cạnh đúng và guard được xác thực / tổng cặp phải xác thực | Phát hiện workflow sai, thiếu quyền/bằng chứng |
| **Initial-state pass rate** | Đối tượng khởi tạo đúng / đối tượng có lịch sử khởi tạo đầy đủ | Phát hiện sự kiện đầu sai |
| **Unknown-history rate** | Đối tượng/cặp chưa đủ lịch sử / tổng đối tượng/cặp cần đánh giá | Chỉ ra khả năng kết luận bị suy giảm |
| **Duplicate/conflict event count** | Số event_id lặp, số version cạnh tranh | Kiểm soát idempotency và tính duy nhất |
| **Late/out-of-order count** | Số sự kiện đến sau SLA hoặc đảo thứ tự nhận | Chẩn đoán tính kịp thời |
| **Affected order count** | Số order_id có ít nhất một lỗi / tổng order_id đủ điều kiện | Đo tác động theo đối tượng nghiệp vụ |

Các nhóm cần phân tích theo **source_service, order_type, workflow_version, kênh, cửa sổ thời gian và loại chuyển (from → to)**. Ví dụ một nguồn tích hợp có tỷ lệ FAIL_TRANSITION cao bất thường có thể do triển khai workflow mới nhưng mapping ở bên nhận chưa cập nhật.

Khi cảnh báo, nên cân nhắc cả **tỷ lệ lỗi, số lỗi tuyệt đối và độ nghiêm trọng**. Một giao dịch bất hợp lệ liên quan tới hoàn tiền có thể cần chặn ngay dù tỷ lệ tổng vẫn thấp. Nếu batch không có sự kiện, mẫu số bằng 0 phải ghi **N/A**, không báo “100% hợp lệ”.

### 8.1. Lưu lịch sử để so sánh công bằng

Mỗi lần đánh giá nên lưu ít nhất:

- **metric_id, metric_version, workflow_rule_version**, data product và nguồn.
- **Cửa sổ [start, end), timezone, snapshot_id, watermark, thời điểm đánh giá**.
- **Grain, scope, tập eligible, PASS/FAIL/UNKNOWN/N/A** và số quarantine/replay.
- **Tác động**: số đơn bị ảnh hưởng, mức nghiêm trọng, quyết định bị chặn hoặc trì hoãn.
- **Trạng thái công bố**: PROVISIONAL/FINAL và revision nếu tính lại.

Nếu rule v1 cho phép CREATED → CONFIRMED nhưng rule v2 mở thêm CREATED → PAID theo một điều kiện xác thực mới, không nên nối hai tỷ lệ transition validity thành một chuỗi xu hướng không ghi chú. Có thể cần tính lại các kỳ bằng cùng version **khi dữ liệu và chủ nghiệp vụ cho phép**; nếu không, hiển thị chuỗi theo version riêng.

### 8.2. Ví dụ hợp đồng quy tắc

~~~yaml
metric_id: ORDER_TRANSITION_VALIDITY
metric_version: 1
workflow_rule_version: 1
data_product: order_state_events
grain: "one accepted state-change event per order_id and sequence_no"
initial_state: CREATED
terminal_states: [COMPLETED, CANCELLED, REFUNDED]
eligible: "adjacent events in complete ordered histories"
pass_condition: "allowed edge and independently verified guards"
failure: "invalid edge or violated guard with sufficient evidence"
unknown: "history gap, missing baseline, or unavailable guard evidence"
action_on_failure: "reject state mutation, quarantine, notify owner"
owner: "Order Operations and Data Platform"
~~~

Đây là **mẫu mô tả quy tắc cho bài học**; ngưỡng, tập trạng thái và quyền xử lý phải được xác nhận cho hệ thống thật. Đừng lưu một cờ “valid=true” mà không lưu phiên bản, trạng thái trước/sau hoặc căn cứ kiểm chứng.

## 9. Bài tập tình huống

### Bài 1. Đúng miền nhưng sai đường chuyển

Cho phép các cạnh: CREATED → CONFIRMED, CREATED → CANCELLED, CONFIRMED → PAID, CONFIRMED → CANCELLED, PAID → FULFILLING. Hãy đánh giá:

1. CREATED → PAID.
2. CREATED → CANCELLED → CONFIRMED.
3. CREATED → CONFIRMED → PAID → FULFILLING.
4. CREATED → CONFIRMED → PAID → PAID nếu đây là log **state-change event** với các event_id khác nhau.

Hãy giải thích tại sao phép kiểm tra **IN (...)** trên từng trạng thái không phát hiện cả bốn vấn đề.

### Bài 2. Phân tích số liệu mẫu

Dùng bảng sự kiện ở mục 5. Tính:

1. Tỷ lệ trạng thái thuộc domain.
2. Tỷ lệ khởi tạo hợp lệ khi giả định lịch sử đầy đủ.
3. Tỷ lệ cặp chuyển có cạnh hợp lệ.
4. Danh sách event bất thường và số **order_id** có ít nhất một lỗi.

### Bài 3. Lịch sử chưa đủ

Một consumer chỉ nhận các event có sequence_no **11, 12, 13**. Sự kiện 11 là PAID, 12 là FULFILLING, 13 là DELIVERED. Có được đánh dấu khởi tạo sai chỉ vì event đầu quan sát là PAID? Cần thêm bằng chứng nào?

### Bài 4. Sự kiện lặp và xung đột

Event_id E100 được nhận hai lần với **cùng nội dung**. Một ngày sau có bản tin khác cũng ghi event_id E100 nhưng **to_state khác**. Cách xử lý hai trường hợp cần khác nhau ra sao?

### Bài 5. Guard và độ chính xác

Có cạnh CONFIRMED → PAID nhưng payload do client gửi ghi **paymentVerified=true**. Có đủ điều kiện cho chuyển trạng thái không? Hãy xác định một nguồn bằng chứng đáng tin và luồng xử lý khi chưa thể xác minh.

### Bài 6. Thiết kế câu lệnh kiểm soát concurrency

Hai yêu cầu song song đều đọc order_state = CONFIRMED, version = 7, cùng yêu cầu chuyển sang PAID. Nêu cách dùng version/atomic update để tránh hai chuyển trạng thái và hai side effect thanh toán.

### Gợi ý đáp án

1. Các trường hợp **1, 2, 4** sai theo đồ thị được giao; **3** đúng về cạnh. IN chỉ kiểm tra giá trị từng trạng thái, không biết trạng thái trước hoặc quy trình.
2. Domain: **26/26 = 100%**. Initial: **6/7 = 85,71%**. Cặp chuyển: **15/19 = 78,95%**. Event lỗi: **O102-2, O103-3, O104-4, O106-1, O107-5**; có **5 đơn** bị ảnh hưởng. Kết quả không bao gồm kiểm chứng guard.
3. **Không.** Đây là lịch sử được quan sát từ giữa vòng đời; cần log trước đó, snapshot baseline có version hoặc bằng chứng completeness từ nguồn, nếu không ghi **UNKNOWN_HISTORY**.
4. Trùng event_id cùng payload: xử lý idempotent, không ghi trạng thái/side effect lại. Trùng event_id nhưng payload khác: **xung đột dữ liệu**, quarantine và điều tra nguồn.
5. **Chưa đủ.** Cần đối soát với hệ thống thanh toán/chứng từ tin cậy, kiểm tra số tiền, order_id và kết quả xác nhận. Khi chưa có bằng chứng, **không phát lệnh giao/ghi PAID**, chuyển sang chờ xác minh.
6. Cập nhật có điều kiện **WHERE order_state='CONFIRMED' AND version=7**, tăng version atomically; chỉ một request thành công. Bên còn lại đọc lại trạng thái, xử lý retry/idempotency, không phát side effect trùng.

## 10. Checklist áp dụng vào dự án

- [ ] Đã xác định **consumer, quyết định, workflow version và chủ quy tắc nghiệp vụ**.
- [ ] Có danh mục trạng thái, **trạng thái khởi tạo/kết thúc** và bảng cạnh chuyển được phê duyệt.
- [ ] Đã mô tả **guard, quyền thao tác, điều kiện thời gian và bằng chứng độc lập**.
- [ ] Phân biệt **snapshot, command, event và accepted state**.
- [ ] Có **order_id, event_id, sequence/version, event_at, ingested_at, nguồn và version**.
- [ ] Đã kiểm tra **domain**, **khởi tạo**, **cạnh**, **guard** và các nhóm UNKNOWN riêng.
- [ ] Đã xử lý **sequence gap, late arrivals, event trùng, version xung đột và lịch sử thiếu** trước khi kết luận.
- [ ] Đã xác định **tử số, mẫu số, grain, scope, PASS/FAIL/UNKNOWN/NOT_APPLICABLE**.
- [ ] Có cơ chế **không cập nhật trạng thái khi event bị từ chối**, concurrency control và idempotent side effect.
- [ ] Có **quarantine, mã lỗi, lưu raw, cảnh báo owner, khôi phục/replay và audit**.
- [ ] Đã theo dõi **tỷ lệ lỗi theo cạnh/nguồn, số đơn ảnh hưởng và lịch sử rule version**.
- [ ] Đã xác nhận **trạng thái hợp lệ không đủ chứng minh tính chính xác, nhất quán hay kịp thời** của dữ liệu.

**Kết luận:** Một quy tắc hợp lệ cho dữ liệu trạng thái cần trả lời cả **“giá trị này có nằm trong danh mục không?”** và **“đối tượng có được phép đi từ trạng thái trước sang trạng thái sau dưới các điều kiện hiện tại không?”**. Kết hợp state machine, log đầy đủ, kiểm tra SQL/Java, giám sát và xử lý event lỗi giúp DATA_QUALITY phát hiện sai lệch mà việc kiểm tra định dạng đơn thuần bỏ sót, đồng thời giữ cho các quyết định nghiệp vụ được thực hiện trên trạng thái đáng tin cậy.
