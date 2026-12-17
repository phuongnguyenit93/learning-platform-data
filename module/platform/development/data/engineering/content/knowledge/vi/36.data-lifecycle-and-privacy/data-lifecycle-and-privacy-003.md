# Lựa chọn masking, tokenization và ẩn danh theo nhu cầu

## Mục tiêu học tập

Trong hệ thống dữ liệu, việc một bảng không hiển thị tên người dùng **chưa đủ để kết luận bảng đó an toàn để chia sẻ**. Địa chỉ, thời điểm giao dịch, vị trí hoặc mã định danh ổn định có thể kết hợp với nguồn khác để nhận ra một cá nhân. Quyết định bảo vệ dữ liệu vì thế phải bắt đầu từ **mục đích xử lý, người được truy cập, khả năng liên kết hoặc khôi phục danh tính và vòng đời dữ liệu**.

Bài học thuộc chương **Vòng đời và riêng tư** của module **DATA_ENGINEERING**. Trong bối cảnh thiết kế kho dữ liệu/lakehouse, xây dựng luồng batch và real-time, điều phối tác vụ, kiểm tra chất lượng, lineage và vận hành bằng dbt, Spark, DataOps, người học cần chọn kỹ thuật phù hợp cho từng nơi dữ liệu được xử lý và phục vụ.

Sau bài này, người học có thể:

- Giải thích điểm khác biệt giữa **masking**, **tokenization**, **pseudonymization (thay thế định danh)** và **anonymization (ẩn danh)**.
- Lựa chọn giải pháp theo mục đích sử dụng, mức nhạy cảm, nhu cầu join, khả năng đảo ngược và đối tượng nhận dữ liệu.
- Thiết kế luồng bảo vệ dữ liệu từ ingestion tới lakehouse, dbt, Spark và lớp serving.
- Phân biệt masking động/tĩnh, token ngẫu nhiên/ổn định, dữ liệu tổng hợp và biện pháp giảm rủi ro tái nhận dạng.
- Đặt kiểm thử, phân quyền, logging, retention và xử lý yêu cầu xóa vào thiết kế thay vì chỉ thực hiện ở bước xuất dữ liệu.

## 1. Bối cảnh: cùng một nguồn, ba nhu cầu sử dụng

Một nền tảng thương mại điện tử có bảng hồ sơ và giao dịch:

| Trường | Ví dụ minh họa | Rủi ro/nhu cầu |
| --- | --- | --- |
| `customer_id` | `C-1001` | Định danh ổn định, dễ nối nhiều bảng |
| `full_name` | `Nguyễn An` | Định danh trực tiếp |
| `email` | `an@example.test` | Định danh trực tiếp; có thể dùng liên hệ |
| `phone` | `0900001234` | Định danh trực tiếp; đôi khi cần kiểm tra bốn số cuối |
| `birth_date` | `1994-05-18` | Thuộc tính có thể giúp tái nhận dạng khi kết hợp |
| `district` | `Quận A` | Vùng địa lý nhỏ có thể làm tăng khả năng nhận dạng |
| `order_time` | `2026-09-01 14:32` | Dấu vết hành vi, có thể liên kết nguồn ngoài |
| `order_total` | `850000` | Thông tin giao dịch; nhạy cảm theo ngữ cảnh |

Ba nhóm sử dụng có nhu cầu khác nhau:

1. **Nhân viên hỗ trợ khách hàng** cần tìm giao dịch, xác minh bằng một phần số điện thoại, nhưng không cần xem toàn bộ số và địa chỉ ở mọi màn hình.
2. **Đội phân tích gian lận** cần nối nhiều giao dịch thuộc cùng một khách hàng giữa các job Spark/dbt; một số quy trình điều tra được ủy quyền có thể cần truy xuất định danh gốc.
3. **Đội phân tích sản phẩm hoặc đối tác bên ngoài** chỉ cần xu hướng mua hàng theo tháng, vùng và nhóm tuổi, không có nhu cầu xác định một khách hàng cụ thể.

Áp dụng cùng một kỹ thuật cho cả ba nhóm thường tạo ra hai vấn đề: che quá ít làm lộ dữ liệu; che quá nhiều khiến pipeline không còn đáp ứng nghiệp vụ. Cần lựa chọn tại **từng điểm truy cập và sản phẩm dữ liệu**, đồng thời vẫn bảo vệ nguồn chứa thông tin nhận dạng gốc.

```mermaid
flowchart TD
    S["Nguồn chứa dữ liệu cá nhân"] --> I["Ingestion bảo vệ + phân loại"]
    I --> R["Vùng hạn chế truy cập"]
    R --> M["Masked view cho hỗ trợ"]
    R --> T["Tokenization / bảng xử lý có token"]
    T --> F["Phân tích gian lận có kiểm soát"]
    T --> A["Tổng hợp + đánh giá rủi ro ẩn danh"]
    A --> E["Báo cáo / dataset chia sẻ"]
    V["Kho ánh xạ token bảo vệ riêng"] -. quyền detokenize .-> F
    T -. dịch vụ token .-> V
```

Sơ đồ là thiết kế tham khảo. Trong triển khai thật cần xác định nguồn chân lý, vị trí vật lý, loại dữ liệu, quyền đọc/ghi, retention và phương thức quản lý định danh.

## 2. Hiểu đúng bốn khái niệm

### 2.1. Data masking: che hoặc biến đổi cách dữ liệu xuất hiện

**Masking** làm ẩn toàn bộ hay một phần giá trị khỏi người đọc hoặc bản sao dữ liệu. Ví dụ:

- Che toàn bộ: `an@example.test → [REDACTED]`.
- Che một phần: `0900001234 → ******1234`.
- Tổng quát hóa tuổi: `32 → 30–39`.
- Thay giá trị bằng dữ liệu giả dùng cho môi trường phát triển.

Có hai cách thường gặp:

| Kiểu masking | Cách hoạt động | Dùng khi | Giới hạn |
| --- | --- | --- | --- |
| **Dynamic masking** | Quy tắc ở lớp truy cập/view/engine quyết định giá trị nào người đọc nhìn thấy | Nhiều vai trò dùng cùng nguồn nhưng cần mức hiển thị khác nhau | Dữ liệu gốc vẫn tồn tại; nếu người dùng truy cập được bảng thô, export khác hoặc suy luận qua query, có thể vượt lớp che |
| **Static masking** | Tạo bản sao đã biến đổi giá trị và lưu thành dataset riêng | Sandbox, môi trường test, bản trích xuất có ít thông tin hơn | Bản sao có thể vẫn nhận dạng được; khó cập nhật đúng nếu schema thay đổi, dữ liệu mới đổ về hoặc còn bản thô tồn tại |

Masking chỉ mô tả **kỹ thuật che**, chưa khẳng định dữ liệu đã trở thành vô danh. Giữ bốn số cuối điện thoại, ngày sinh chi tiết và mã khách hàng ổn định có thể vẫn làm lộ danh tính qua kết hợp dữ liệu.

### 2.2. Tokenization: thay giá trị bằng mã đại diện

**Tokenization** thay giá trị nhạy cảm bằng một token. Quan hệ giữa token và giá trị gốc có thể được lưu trong một **token vault** hoặc triển khai qua một dịch vụ được thiết kế phù hợp. Ví dụ:

```text
email gốc             token dùng cho pipeline
an@example.test   ->   tok_q7M2s9...
binh@example.test ->   tok_b4R8d1...
```

Token không nên chứa trực tiếp email, số điện thoại hoặc chuỗi dễ đoán. Nếu một dịch vụ được phép **detokenize**, dịch vụ đó phải kiểm tra danh tính của caller, mục đích sử dụng và ghi audit.

Hai lựa chọn tác động lớn tới lineage và phép join:

| Kiểu token | Đặc điểm | Đánh đổi |
| --- | --- | --- |
| **Ổn định/consistent** trong một scope | Cùng giá trị gốc và scope có thể nhận cùng token; phù hợp join và deduplicate | Cho phép liên kết các bản ghi, tạo hồ sơ hành vi; cần giới hạn scope và quyền |
| **Ngẫu nhiên theo lần token hóa** | Cùng giá trị có thể sinh token khác; giảm liên kết mặc định | Muốn join phải có ánh xạ khác hoặc dịch vụ quản lý quan hệ |

Phải quy định rõ **scope**. Token ổn định của cùng email ở hai đối tác khác nhau nếu được dùng chung có thể cho phép họ kết nối dữ liệu ngoài dự kiến. Mỗi domain/tenant/environment có thể cần một phạm vi token hóa riêng.

Tokenization khác **mã hóa**: mã hóa chuyển dữ liệu qua thuật toán với khóa và có thể giải mã khi giữ khóa; tokenization thường cung cấp một mã tham chiếu và cơ chế ánh xạ/quản lý riêng. Một số sản phẩm dùng kỹ thuật mật mã để sinh token; tên gọi sản phẩm không thay thế việc kiểm tra mô hình đe dọa. **Hash không khóa** của email/số điện thoại không phải một biện pháp bảo vệ đáng tin: không gian đầu vào có thể đoán được và bị dò qua dictionary. HMAC có khóa bí mật có thể là cơ chế tạo pseudonym ổn định nếu được thiết kế và quản lý khóa đúng, nhưng **không tự động tương đương dịch vụ tokenization có khả năng khôi phục**.

### 2.3. Pseudonymization: thay định danh, vẫn có thể liên kết

**Pseudonymization** thay hoặc tách các thông tin nhận dạng trực tiếp để dữ liệu không được gắn ngay với người cụ thể nếu không có thông tin bổ sung. Ví dụ, bảng giao dịch giữ `customer_token` còn bảng ánh xạ `customer_token ↔ customer_id` được bảo vệ riêng.

Một dòng:

```text
customer_token=tok_q7M2s9, district=Quận A, order_time=14:32, order_total=850000
```

vẫn có thể bị liên kết qua nhiều giao dịch hoặc nhận dạng khi kết hợp dữ liệu ngoài. Vì vậy, **dữ liệu pseudonymized vẫn cần coi là dữ liệu cá nhân có thể nhận dạng theo ngữ cảnh và chính sách áp dụng**, đặc biệt khi tổ chức còn giữ bảng ánh xạ hoặc có phương tiện tái liên kết.

### 2.4. Anonymization: giảm khả năng nhận dạng trong bối cảnh chia sẻ

**Anonymization** hướng tới kết quả mà một cá nhân **không còn có thể được xác định một cách hợp lý** bằng các phương tiện dự kiến có thể được sử dụng, xét người nhận, dữ liệu bổ trợ, mục đích và thời điểm. Không có một thao tác “xóa cột tên” hoặc “băm ID” nào tự đảm bảo đạt mục tiêu này.

Các biện pháp hỗ trợ gồm:

- **Suppression:** loại bỏ trường/dòng/nhóm có rủi ro cao.
- **Generalization:** thay ngày sinh bằng khoảng tuổi, địa chỉ chi tiết bằng vùng lớn hơn.
- **Aggregation:** chỉ xuất thống kê nhóm thay vì bản ghi từng người.
- **Noise hoặc differential privacy:** kiểm soát đóng góp của từng người tới kết quả thống kê trong cơ chế được phân tích phù hợp.
- **Kiểm soát phát hành:** hạn chế số truy vấn, tập người nhận, mục đích sử dụng; đánh giá lại khi nguồn dữ liệu bổ trợ thay đổi.

Khả năng ẩn danh là **đánh giá rủi ro của dữ liệu đầu ra trong ngữ cảnh sử dụng**, không phải một nhãn sinh ra tự động khi chạy hàm transform.

### 2.5. Bảng so sánh nhanh

| Tiêu chí | Masking | Tokenization / pseudonymization | Anonymization |
| --- | --- | --- | --- |
| Mục tiêu chính | Giới hạn dữ liệu nhìn thấy | Dùng dữ liệu mà không lộ định danh trực tiếp tại phần lớn pipeline | Giảm rủi ro nhận dạng khi phân tích/chia sẻ |
| Có dữ liệu gốc/ánh xạ tồn tại? | Thường có | Thường có hoặc có cơ chế tái liên kết | Kết quả công bố không cần khả năng tái liên kết danh tính |
| Có thể khôi phục danh tính? | Có thể nếu còn bản thô/quyền | Có thể với vault hoặc dữ liệu phụ trợ | Mục tiêu là không thể nhận dạng một cách hợp lý trong ngữ cảnh đánh giá |
| Giữ khả năng join từng người? | Có thể, tùy mask | Có, nếu token ổn định cùng scope | Thường cần giảm/bỏ khả năng liên kết cá nhân |
| Điểm rủi ro | Bypass view, inference, bản export khác | Lộ vault, token có thể liên kết, dictionary nếu thiết kế kém | Nhóm nhỏ, đối chiếu dữ liệu ngoài, truy vấn lặp và thay đổi dữ liệu phụ trợ |
| Phù hợp | UI hỗ trợ, bản test, quyền xem cột | Pipeline gian lận, liên kết bản ghi có kiểm soát | Báo cáo thống kê, dữ liệu chia sẻ với nhu cầu nhận dạng tối thiểu |

## 3. Ra quyết định từ mục đích thay vì tên công cụ

Sơ đồ lựa chọn:

```mermaid
flowchart TD
    A["Bắt đầu: consumer cần làm gì?"] --> B{"Cần dữ liệu ở mức cá nhân?"}
    B -- Không --> C["Tổng hợp / giảm chi tiết / đánh giá ẩn danh"]
    C --> D{"Rủi ro nhận dạng còn cao?"}
    D -- Có --> C
    D -- Không, đã đánh giá --> R["Phát hành theo điều kiện sử dụng"]
    B -- Có --> E{"Cần dùng định danh gốc?"}
    E -- Chỉ xem một phần --> F["Masking + phân quyền"]
    E -- Cần phục hồi có phép --> G["Tokenization + vault + audit"]
    E -- Chỉ cần join / theo dõi --> H["Pseudonym ổn định theo scope"]
    H --> I["Giới hạn khả năng liên kết"]
    G --> I
    F --> J["Đánh giá kênh xuất / truy vấn khác"]
    I --> J
```

Các câu hỏi cần trả lời trong phiếu thiết kế:

1. **Mục đích:** Consumer muốn xem, liên hệ người dùng, đối soát, tìm gian lận hay chỉ tính chỉ số?
2. **Mức chi tiết tối thiểu:** Có cần từng bản ghi, từng người hay chỉ số tổng hợp là đủ?
3. **Khả năng đảo ngược:** Có ai được phép khôi phục danh tính? Theo quy trình nào? Có thể bỏ khả năng đó hoàn toàn không?
4. **Khả năng liên kết:** Join trong một bảng, nhiều pipeline cùng hệ thống hay giữa tổ chức khác nhau? Scope có thể thu hẹp không?
5. **Đối tượng truy cập:** Nhân viên nội bộ, service account, đối tác, môi trường phát triển, nhà phân tích hay công chúng?
6. **Đường dữ liệu đi qua:** Batch, streaming, CDC, snapshot, notebook, dashboard, log, backup và dữ liệu xuất file?
7. **Thời hạn giữ:** Bao lâu còn cần dữ liệu gốc, token/vault, bản tổng hợp? Yêu cầu xóa được truyền tới đâu?
8. **Mô hình đe dọa:** Người có quyền SELECT nhưng không có quyền kho dữ liệu gốc; đối tác có dữ liệu bổ trợ; người quản trị hệ thống; kẻ lấy được bản export?

Không nên chọn kỹ thuật chỉ dựa trên chữ “PII”. Một thuộc tính không trực tiếp chỉ tên người vẫn có thể trở nên nhạy cảm khi ghép với nhiều tập dữ liệu. Đồng thời, loại bỏ định danh phải đi kèm **giảm quyền truy cập nguồn gốc**, nếu không tuyến xử lý phụ vẫn có thể lộ toàn bộ dữ liệu.

### 3.1. Ma trận lựa chọn theo tình huống

| Nhu cầu | Cách tiếp cận phù hợp | Vì sao | Cần kiểm soát bổ sung |
| --- | --- | --- | --- |
| Nhân viên chỉ xem bốn số cuối điện thoại | Dynamic masking qua view/policy, hoặc trường dẫn xuất an toàn | Đủ cho tác vụ, không cần số đầy đủ | Phân quyền bảng gốc, chống inference; không dùng bốn số cuối làm yếu tố xác thực duy nhất |
| Tạo dataset demo/test | Static masking + dữ liệu tổng hợp/synthetic có đánh giá | Giảm sao chép dữ liệu thật | Kiểm tra độ hiếm, linkage, test fixture; dữ liệu giả từ dữ liệu thật vẫn có thể rò rỉ |
| Join giao dịch của cùng khách hàng giữa dbt/Spark | Token ổn định trong scope nội bộ | Giữ khóa liên kết mà không phát ID thật | Vault/khóa tách biệt, RBAC, hạn chế scope, retention |
| Điều tra có phê duyệt cần thông tin liên hệ gốc | Tokenization có luồng detokenize được kiểm soát | Giữ khả năng phục hồi danh tính có điều kiện | Approval theo mục đích, audit từng lần, access expiry |
| Báo cáo xu hướng cho đối tác | Tổng hợp, generalization, suppression; kiểm tra ẩn danh | Người nhận không cần từng khách hàng | Kiểm tra nhóm nhỏ, dữ liệu ngoài, differencing, quy định công bố |
| Dashboard cá nhân theo tài khoản đăng nhập | Quyền theo hàng/cột, mask theo ngữ cảnh | Dữ liệu vẫn thuộc người cụ thể | Xác thực, RLS/CLS, chống truy cập chéo tenant |
| Dataset công khai | Đánh giá ẩn danh chặt, có thể thêm kiểm soát nhiễu và đóng góp | Không kiểm soát được mọi người nhận | Review độc lập, mô hình tái nhận dạng, không xuất microdata không cần thiết |

Masking và tokenization **không thay thế** encryption at rest/in transit, quản lý danh tính, kiểm soát truy cập, ghi log hay bảo vệ secret. Các kiểm soát này luôn là nền tảng.

## 4. Thiết kế masking ở lớp truy cập và bản sao

### 4.1. Dynamic masking qua view hoặc policy

Với nhu cầu hỗ trợ khách hàng, một view được thiết kế riêng có thể chỉ trả token, trạng thái đơn hàng và bốn số cuối điện thoại. Ví dụ SQL:

```sql
-- Ví dụ cú pháp SQL phổ biến; xác minh với dialect đang dùng.
CREATE VIEW serving.customer_support AS
SELECT
    customer_token,
    CONCAT('******', RIGHT(phone, 4)) AS phone_hint,
    order_status
FROM secure.customer_profile;
```

View giảm số trường hiển thị; nó **không thực thi phân quyền** chỉ bằng việc tồn tại. Trong hệ thống thật phải:

1. Chỉ cấp quyền SELECT view cho vai trò hỗ trợ phù hợp, giới hạn các hàng họ có thể xem.
2. Không cấp đường đọc trực tiếp tới `secure.customer_profile` hoặc các bản sao khác cho vai trò đó.
3. Kiểm tra cơ chế quyền của view: definer/invoker, row-level security, policy engine và hành vi của truy vấn có thể khác theo nền tảng.
4. Xem xét khả năng suy luận qua lọc, join, thống kê, lỗi truy vấn, cache, export và query history.
5. Dùng audit và ngưỡng truy cập bất thường; bốn số cuối điện thoại chỉ là gợi ý hiển thị, không phải bí mật đủ mạnh.

Một số data warehouse hỗ trợ **dynamic data masking policy** trực tiếp trên cột, dựa trên role hoặc ngữ cảnh phiên đăng nhập. Cú pháp và ngữ nghĩa policy khác nhau theo engine; cần kiểm tra tài liệu của engine và test bằng tài khoản thật của từng vai trò.

### 4.2. Static masking trước khi đưa vào môi trường ít tin cậy

Trong non-production, nên tạo tập dữ liệu mới đã bỏ hoặc thay các trường nhạy cảm trước khi đội phát triển tiếp cận. Ví dụ PySpark tạo một bản chiết xuất **chỉ dùng để thử luồng xử lý**, giữ mã token có sẵn và một ít trường tổng quát:

```python
from pyspark.sql import functions as F

# input_df nằm trong vùng truy cập hạn chế; customer_token do
# dịch vụ tokenization đã sinh trong bước ingestion trước đó.
demo_df = (
    input_df
    .withColumn("email", F.lit(None).cast("string"))
    .withColumn("phone", F.lit(None).cast("string"))
    .withColumn(
        "age_band",
        F.when(F.col("age").isNull(), F.lit("unknown"))
         .when(F.col("age") < 18, F.lit("under_18"))
         .when(F.col("age") < 30, F.lit("18_29"))
         .when(F.col("age") < 40, F.lit("30_39"))
         .otherwise(F.lit("40_plus"))
    )
    .drop("full_name", "birth_date", "age", "exact_address")
)

# Chỉ ghi ra môi trường cho phép sau khi duyệt danh sách cột,
# phân quyền đích và đánh giá rủi ro liên kết còn sót.
```

Ví dụ này **chưa tạo dữ liệu vô danh**: `customer_token` giữ khả năng nối hành vi; `district`, thời gian mua hàng hoặc thuộc tính hiếm còn trong input có thể làm tăng rủi ro. Tốt hơn hết, với test thuần kỹ thuật có thể dùng dữ liệu synthetic được kiểm soát và fixture dựng độc lập; nếu sinh synthetic từ dữ liệu thật phải kiểm thử rò rỉ bản ghi hiếm và nguy cơ tái tạo mẫu gốc.

Lựa chọn static masking cũng yêu cầu một cơ chế làm mới dữ liệu: ETL mới, snapshot, backup hoặc export khác có thể đưa cột gốc trở lại ngoài ý muốn. Kiểm thử schema/column allowlist cần chạy mỗi lần phát hành.

## 5. Thiết kế tokenization và quản lý khả năng đảo ngược

### 5.1. Kiến trúc tham khảo

```mermaid
flowchart LR
    P["Producer / CDC"] --> I["Ingestion gateway"]
    I --> Z["Secure raw zone"]
    I --> T["Tokenization service"]
    T --> V["Vault / mapping store được bảo vệ"]
    T --> S["Silver: events với customer_token"]
    S --> G["dbt / Spark / Gold marts"]
    G --> C["Consumer có quyền theo vai trò"]
    A["Dịch vụ detokenize có phê duyệt"] --> V
    A --> U["Người nhận được phép xem thông tin gốc"]
```

Thiết kế tách biệt vùng dữ liệu gốc, vùng dùng token, vault và luồng khôi phục định danh. Service tokenization và vault nên có kiểm soát truy cập riêng, lưu trữ mã hóa, audit và cơ chế phục hồi khi sự cố. Không đưa bảng ánh xạ token ↔ định danh gốc vào cùng mart với token.

Một API minh họa:

```text
POST /tokenize
  authenticated_service: ingest-orders
  purpose: operational-analytics
  scope: prod.orders.customer
  plaintext: customer-1001

Response:
  token: tok_8f1...
  scope: prod.orders.customer

POST /detokenize
  authenticated_service: approved-investigation
  purpose: case-CASE-123
  scope: prod.orders.customer
  token: tok_8f1...

Response:
  original_value: customer-1001  # Chỉ nếu được phép
```

Đây là **giao thức giả lập để giải thích**, không phải endpoint hay định dạng chuẩn. Trong thực tế không nên ghi plaintext vào access log, APM span hoặc error trace. Yêu cầu qua TLS, xác thực service, authorization theo mục đích, giới hạn tốc độ, giảm khả năng bulk detokenize và ghi dấu quyết định mà không log giá trị nhạy cảm.

### 5.2. Các quyết định kỹ thuật cần chốt

| Quyết định | Câu hỏi bắt buộc |
| --- | --- |
| Cấp token | Sinh token ngẫu nhiên, deterministic hay định dạng bảo toàn một phần? Có yêu cầu giữ định dạng/thứ tự/độ dài không? |
| Scope | Token dùng được trong một pipeline, domain, tenant hay tổ chức? Có vô tình liên kết dữ liệu liên tổ chức không? |
| Khóa và vault | Ai giữ khóa, ánh xạ, bản sao lưu? Rotate/rekey thế nào? Có kiểm soát truy cập độc lập không? |
| Collision/uniqueness | Token có đủ entropy/chiều dài và kiểm tra trùng khi cần không? |
| Idempotency | Khi retry một batch/event, có nhận lại token phù hợp mà không nhân bản bản ghi không? |
| Detokenize | Ai được phép gọi, vì mục đích gì, trong bao lâu, có approval/break-glass và audit không? |
| Hiệu năng | Batch triệu bản ghi hoặc streaming cần cache, partition, quota, backpressure hay dịch vụ token cục bộ có quản lý? |
| Retention và xóa | Khi nào xóa mapping, khóa, token và dữ liệu suy dẫn? Có ảnh hưởng quyền khôi phục hợp lệ không? |
| Thay đổi phiên bản | Khi đổi scope/token service/key, làm sao ánh xạ join và migration mà không lộ dữ liệu gốc? |

**Không dùng phép hash thường** như `SHA256(email)` làm giải pháp thay thế “an toàn” cho tokenization: email, điện thoại hoặc ID có miền giá trị đoán được có thể bị dò. Nếu dùng HMAC khóa bí mật, cần tách khóa khỏi code/config công khai, quản lý vòng đời và bảo vệ kết quả khỏi liên kết vượt phạm vi. Token có định dạng giống giá trị thật cũng có thể lộ loại dữ liệu, độ dài hoặc cấu trúc; nếu giá trị rất ít khả năng xảy ra, token ổn định vẫn tiết lộ tần suất.

### 5.3. Vận hành tokenization trong dbt và Spark

Một pattern thực tế:

1. **Tại ingestion**, xác thực dữ liệu, phân loại trường nhạy cảm, gọi cơ chế tokenization và xuất cặp token–sự kiện vào vùng được phép. Bản gốc nếu cần vẫn nằm trong vùng restricted với retention riêng.
2. **Ở silver layer**, dbt và Spark chỉ dùng `customer_token` cho join nội bộ đã phê duyệt. Các model không cần định danh thì bỏ token trước khi lên gold.
3. **Ở consumer layer**, giới hạn quyền truy cập token vì nó vẫn cho phép xây dựng hồ sơ về một cá nhân.
4. **Khi detokenize**, gọi dịch vụ tách biệt trong workflow được phê duyệt; không tạo UDF dbt/Spark cho phép mọi người tự khôi phục hàng loạt.

Chú ý khi hệ thống chứa nhiều bản ghi cùng một customer: token ổn định có thể giống nhau ở nhiều hàng, điều đó **không phải lỗi trùng token**. Kiểm tra uniqueness phải áp dụng cho **mã định danh của entity hoặc khóa bản ghi thích hợp**, không áp cho một cột token trong bảng sự kiện nhiều dòng.

## 6. Khi mục tiêu là ẩn danh: xử lý dữ liệu ở mức tập hợp

Ẩn danh là một yêu cầu khắt khe hơn che trường hay thay ID. Cần đánh giá cả **định danh trực tiếp** và **quasi-identifiers**: những trường tưởng vô hại nhưng khi ghép với nhau có thể nhận ra một người.

Ví dụ, một bản ghi không có tên vẫn chứa `age=97`, `district=Quận A`, `purchase_time=2026-09-01 14:32:00`, `order_total=850000`; nếu khách hàng ở độ tuổi đó rất hiếm và thông tin mua hàng có thể được đối chiếu bên ngoài, bản ghi có rủi ro cao.

### 6.1. Generalization, suppression, aggregation

Ví dụ biến đổi:

| Trường chi tiết | Biến đổi tham khảo | Rủi ro còn lại |
| --- | --- | --- |
| Ngày sinh `1994-05-18` | Nhóm tuổi `30–39` (tại mốc phân tích đã chốt) | Kết hợp vùng và hành vi hiếm vẫn có thể nhận dạng |
| Địa chỉ cụ thể | Vùng địa lý rộng | Vùng rất thưa dân có thể còn hiếm |
| Thời điểm mua đến giây | Tháng mua | Khi chỉ có một người trong nhóm vẫn có rủi ro |
| Customer ID / token | Loại bỏ khỏi bản phát hành | Các trường khác vẫn có thể tạo liên kết |
| Mọi giao dịch từng người | Tổng hợp theo vùng/tháng | Query chồng lấn có thể suy ra số liệu cá nhân |

Ví dụ SQL tổng hợp cho phân tích nội bộ:

```sql
-- Cú pháp DATE_TRUNC có thể khác theo SQL engine.
-- Ví dụ này CHƯA đủ để tuyên bố dataset đã ẩn danh.
SELECT
    DATE_TRUNC('month', order_time) AS order_month,
    broad_region,
    COUNT(*) AS order_count,
    COUNT(DISTINCT customer_token) AS distinct_customers,
    SUM(order_total) AS total_revenue
FROM restricted.orders_tokenized
GROUP BY DATE_TRUNC('month', order_time), broad_region
HAVING COUNT(DISTINCT customer_token) >= 20;
```

Điều kiện “ít nhất 20 khách hàng” ở đây là **ngưỡng minh họa cho bài học**, không phải chuẩn bảo đảm ẩn danh. Ngưỡng đó còn có thể để lộ dữ liệu nếu một khách hàng chiếm phần lớn doanh thu hoặc người nhận truy vấn nhiều tập con khác nhau để suy ra hiệu số. Cần xem phân bố đóng góp, độ hiếm, truy vấn lặp và dữ liệu phụ trợ trước khi cho phép xuất.

### 6.2. k-anonymity và giới hạn

**k-anonymity** là tính chất mà, với tập các quasi-identifier đã chọn, mỗi bản ghi không thể phân biệt với ít nhất `k−1` bản ghi khác theo các thuộc tính đó. Chẳng hạn nếu chọn độ tuổi nhóm và vùng, mỗi tổ hợp xuất hiện ít nhất năm người thì dữ liệu thỏa điều kiện `k=5` **theo bộ thuộc tính đã chọn**.

Nhưng k-anonymity có các giới hạn:

- Nếu cả năm người trong một nhóm đều có cùng thuộc tính nhạy cảm, người nhận vẫn suy ra thuộc tính đó (*homogeneity attack*).
- Người nhận có thêm thông tin nền có thể thu hẹp nhóm (*background knowledge attack*).
- Việc chọn thiếu quasi-identifier có thể bỏ lọt khả năng liên kết.
- Các bản phát hành lặp ở nhiều thời điểm hoặc bộ lọc giao nhau có thể tiết lộ thêm.

Các khái niệm **l-diversity** và **t-closeness** được đề xuất để kiểm soát thêm phân bố thuộc tính nhạy cảm, nhưng cũng cần đánh giá giả định, mức tiện ích và tình huống tấn công cụ thể; không xem một chỉ số đơn lẻ là chứng nhận an toàn.

### 6.3. Differential privacy dùng khi nào?

**Differential privacy (DP)** là khung toán học giới hạn mức thay đổi của phân phối kết quả khi thêm/bỏ dữ liệu của một cá nhân theo mô hình lân cận đã định nghĩa. DP thường dùng cho thống kê hoặc cơ chế học máy có quản lý đóng góp, nhiễu và **privacy budget**.

Điểm cần nhớ:

- DP **không tương đương** với việc chỉ thêm số ngẫu nhiên bằng tay; cơ chế phải được thiết kế và phân tích với tham số phù hợp, như `ε` và có thể `δ`.
- Khi cho phép nhiều truy vấn hay nhiều lần phát hành, mức rò rỉ thông tin có thể tích lũy; cần tính toán thành phần (*composition*) và quản lý ngân sách.
- DP bảo đảm theo định nghĩa và giả định của cơ chế; việc giới hạn quyền truy cập, bảo vệ dữ liệu gốc và đánh giá mục đích sử dụng vẫn cần thiết.
- DP không tự chứng minh một bản dữ liệu chi tiết đã vô danh chỉ vì các thống kê được tính với nhiễu.

Không có một kỹ thuật hay ngưỡng phổ quát cho mọi bộ dữ liệu. Đối với việc công bố dữ liệu ra ngoài, cần đánh giá rủi ro tái nhận dạng có tài liệu và phê duyệt của vai trò chịu trách nhiệm.

## 7. Đưa lựa chọn bảo vệ vào kiến trúc lakehouse

### 7.1. Mỗi lớp dữ liệu có mức truy cập khác nhau

| Lớp | Nội dung | Kiểm soát phù hợp |
| --- | --- | --- |
| Ingestion/landing | Dữ liệu producer gửi, có thể còn plaintext | TLS, xác thực nguồn, schema validation, gắn nhãn nhạy cảm; tránh log PII |
| Raw/Bronze restricted | Dữ liệu gốc phục vụ kiểm toán hoặc reprocessing có thẩm quyền | Mã hóa, quyền cực hẹp, retention, audit, khóa quản lý riêng |
| Refined/Silver | Chuẩn hóa ID, giao dịch, join; có thể dùng token | Tokenization/pseudonymization theo scope; quality tests; giới hạn truy cập |
| Serving/Gold | Metric, mart, view theo đối tượng | Mask, row/column access control; loại token khi không cần |
| External share/export | Báo cáo, API, file cấp cho đối tác hoặc công khai | Data minimization, ẩn danh có đánh giá, chính sách chia sẻ và truy xuất |
| Metadata/log/backup | Query text, job args, event, checkpoint, snapshot | Redaction, quyền, retention riêng; kiểm tra không vô tình mang plaintext |

Tổ chức có thể dùng tên layer khác. Điều quan trọng là đánh dấu **điểm chuyển mức tin cậy**. Nếu một file Parquet có PII bị sao chép từ raw sang notebook cá nhân, việc gold mart đã mask không bảo vệ được file đó.

### 7.2. Batch, streaming và CDC cần cùng chính sách

**Batch:** dữ liệu có thể đi qua job tạm, staging table, file intermediate và bản backfill. Kiểm tra các bước ghi trung gian, partition mới và quyền truy cập job. Một pipeline dbt chỉ áp chính sách ở model cuối nhưng để PII trong bảng staging mở rộng quyền vẫn có rủi ro.

**Streaming/CDC:** sự kiện có thể chứa cả giá trị trước/sau thay đổi, delete event, key/value trong topic, dead-letter queue và message replay. Tokenize/redact trước khi đẩy sang các topic ít tin cậy; xác định cách xử lý rename field, retry, ordering và consumer dùng cùng khóa join. Nếu dịch vụ tokenization bị lỗi, chính sách phải quyết định **dừng xử lý, retry hoặc đưa event vào vùng cách ly**, thay vì lặng lẽ ghi plaintext ra sink.

**Spark/dbt lineage:** lineage giúp xác định tất cả downstream của một trường nhạy cảm và đánh giá tác động trước khi đổi kỹ thuật bảo vệ. Tuy nhiên, lineage có thể thiếu custom UDF, export tay hoặc job ngoài catalog; cần kết hợp quan sát runtime, dữ liệu phân loại và xác nhận từ owner.

### 7.3. Vòng đời xóa và thời hạn giữ dữ liệu

Masking hay tokenization **không thay thế deletion/retention**. Khi chính sách hoặc yêu cầu hợp lệ đòi xóa dữ liệu, cần xác định dữ liệu ở:

- Bảng nguồn và raw files, bao gồm partition/tombstone và dữ liệu lịch sử.
- Silver/gold mart, model dbt materialized, feature store và kết quả caching.
- Topic streaming, dead-letter queue, checkpoint/state, CDC log.
- Time travel snapshot, data versioning, bản sao, backup và kho lưu trữ dài hạn.
- Vault token, mapping table, khóa, log truy cập và các bản export gửi cho bên khác.

Xóa mapping token có thể làm mất khả năng detokenize nhưng **không chứng minh** mọi bản sao giao dịch có token đã biến mất, cũng không tự làm chúng vô danh. Một bảng có mã token ổn định và hành vi hiếm vẫn có thể liên kết. Ngược lại, xóa thông tin khỏi bảng hiện tại trong lakehouse có versioning chưa chắc xóa ngay khỏi bản snapshot cũ hoặc backup: thời gian thu hồi vật lý phụ thuộc cơ chế retention, vacuum, lifecycle và chính sách lưu giữ hợp lệ.

Một quy trình xử lý yêu cầu xóa nên có **ID yêu cầu, phạm vi đối tượng, hệ thống nhận lệnh, thời điểm xử lý, trạng thái từng nguồn và bằng chứng đối soát**, đồng thời nêu ngoại lệ lưu giữ cần thiết nếu có. Không tuyên bố hoàn tất trước khi xác định các hệ thống bắt buộc đã xử lý hoặc ghi rõ giới hạn.

## 8. Kiểm thử và giám sát trong DataOps

### 8.1. Kiểm thử chức năng và an toàn

| Kiểm thử | Câu hỏi xác minh | Ví dụ tiêu chí đạt |
| --- | --- | --- |
| Access control | Vai trò chỉ xem view có đọc được bảng gốc không? | Bị từ chối SELECT trực tiếp tới nguồn nhạy cảm |
| Masking | Vai trò hỗ trợ có thấy đúng hint không? | Không trả full phone/email từ view/API đã công bố |
| Schema drift | Producer thêm cột nhạy cảm mới thì sao? | Export allowlist hoặc policy CI chặn cột ngoài danh sách |
| Token consistency | Một định danh trong cùng scope qua retry có nối được không? | Cùng chủ thể giữ join behavior như thiết kế |
| Isolation | Token ở các scope khác nhau có bị nối ngoài ý muốn không? | Không dùng cùng định danh liên miền nếu policy cấm |
| Vault access | Caller không có quyền có detokenize được không? | Request bị chặn, có audit, không lộ plaintext |
| Secret handling | Giá trị gốc có lọt vào log/trace/job args? | Bộ kiểm tra log và cấu hình không thấy plaintext ngoài vùng cho phép |
| Data quality | Token/null/mapping làm hỏng join hoặc số liệu không? | Chênh lệch theo ngưỡng đã thỏa thuận |
| Anonymization review | Nhóm hiếm, truy vấn chồng lấn và nguồn ngoài có làm lộ người không? | Báo cáo đánh giá và quyết định phát hành có bằng chứng |
| Deletion propagation | Khi xóa chủ thể, hệ thống nào còn bản ghi? | Theo dõi được trạng thái và bằng chứng từ từng hệ thống |

Kiểm thử phải dùng dữ liệu giả an toàn hoặc nguồn được cấp phép. Không đưa PII thật vào log kiểm thử, screenshot hoặc issue tracker để chứng minh masking.

### 8.2. Chỉ số vận hành

Theo dõi tỷ lệ dataset/column đã được phân loại, số truy cập bị từ chối, khối lượng detokenize theo vai trò và mục đích, tokenization latency/error rate, số lần fail-open (mục tiêu là không có trong luồng hạn chế plaintext), trường nhạy cảm chưa được áp policy, độ trễ xử lý xóa và số ngoại lệ retention còn mở.

Cần diễn giải số liệu theo ngữ cảnh: tỷ lệ “100% cột đã mask” không bảo đảm an toàn nếu service account còn quyền đọc raw hoặc query log chứa dữ liệu gốc. Với hệ thống streaming, alert về dịch vụ tokenization phải gắn với backpressure và trạng thái sink để tránh mất hoặc rò event khi retry.

## 9. Tình huống thực hành: thiết kế ba sản phẩm dữ liệu

### 9.1. Đề bài

Một công ty bán lẻ có dữ liệu sau trong vùng restricted:

| Field | Mẫu giá trị |
| --- | --- |
| `customer_id` | `C-1001` |
| `email` | `an@example.test` |
| `phone` | `0900001234` |
| `district` | `Quận A` |
| `age` | `32` |
| `order_id` | `O-501` |
| `order_time` | `2026-09-01 14:32:00` |
| `order_total` | `850000` |

Có ba yêu cầu độc lập nhưng cùng đọc nguồn trên:

**A. Customer Support:** cần tra một `order_id` và xem *bốn số cuối điện thoại* nhằm hỗ trợ đối thoại; không cần xem email hay điện thoại đầy đủ.

**B. Fraud Analytics:** cần gom toàn bộ giao dịch cùng khách hàng qua dbt/Spark trong nội bộ để phát hiện bất thường; việc khôi phục danh tính chỉ được thực hiện bởi nhóm điều tra đã phê duyệt.

**C. Product Insights:** gửi cho đối tác bảng thống kê theo tháng và vùng lớn, không cần record cá nhân; nhóm quá nhỏ có nguy cơ nhận dạng.

Hãy thiết kế cho từng sản phẩm:

1. Những trường được phép xuất và trường cần loại bỏ/biến đổi.
2. Kỹ thuật masking, tokenization/pseudonymization hoặc xử lý hướng tới ẩn danh; giải thích tại sao.
3. Quyền truy cập, khóa/ánh xạ, cách audit và retention.
4. Hai kiểm thử chất lượng hoặc an toàn cần chạy khi phát hành.
5. Cách xử lý khi một yêu cầu xóa hợp lệ ảnh hưởng dữ liệu còn nằm ở snapshot, topic hay vault.

### 9.2. Gợi ý tự đối chiếu

| Sản phẩm | Phương án gợi ý | Bằng chứng kiểm tra |
| --- | --- | --- |
| A – Support | View có `order_id` và `phone_hint` hiển thị bốn số cuối; nếu không cần thì loại email và số đầy đủ | Test bằng role support: SELECT view thành công, SELECT raw thất bại; kiểm tra export/log |
| B – Fraud | `customer_token` ổn định theo scope nội bộ; vault riêng và detokenize có approval | Retry không đổi hành vi join; caller ngoài nhóm điều tra không thể detokenize |
| C – Insights | Nhóm tuổi/vùng/tháng, tổng hợp theo nhóm, loại ID/token; đánh giá rủi ro nhóm nhỏ, differencing và dữ liệu ngoài trước khi xuất | Review số nhóm hiếm, tác động của cắt lát và truy vấn lặp; phê duyệt phát hành |

Điểm quan trọng: dữ liệu B **vẫn liên kết được** theo khách hàng nên không gọi là ẩn danh; dữ liệu A được masking nhưng vẫn có thể nhận dạng khi support kết hợp với thông tin đơn hàng; dữ liệu C chỉ có thể được đánh giá là đủ giảm nguy cơ nhận dạng **sau** khi xem bối cảnh và threat model. Cần cập nhật retention, snapshot, CDC và log của từng sản phẩm khi chính sách xử lý/xóa áp dụng.

## 10. Các lỗi thiết kế thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Xóa tên/email rồi gọi dữ liệu là anonymous | Quasi-identifier và hành vi vẫn cho phép tái nhận dạng | Đánh giá rủi ro ở mức tập dữ liệu, dữ liệu ngoài và người nhận |
| Hash email bằng thuật toán không khóa | Dễ dò dictionary khi miền đầu vào đoán được | Dùng cơ chế token/pseudonym có quản lý khóa và phạm vi phù hợp |
| Dùng cùng token trên mọi tenant/đối tác | Cho phép liên kết người dùng xuyên phạm vi | Tách scope và kiểm soát khả năng mapping |
| Chỉ mask UI nhưng backend/export mở dữ liệu thô | Quyền truy cập ngoài UI tiết lộ PII | Rà soát mọi đường đọc, RBAC/RLS/CLS và audit |
| Đặt cả vault và bảng token trong mart phổ biến | Người có quyền mart có thể tái nhận dạng | Phân tách hệ thống, owner, secret và quyền detokenize |
| Cho phép fail-open khi token service lỗi | Plaintext có thể rơi vào vùng không được phép | Retry/quarantine/fail-closed theo thiết kế đã phê duyệt |
| Chỉ đặt ngưỡng số dòng rồi công bố “ẩn danh” | Dễ lộ từ nhóm hiếm, dominance, truy vấn chồng lấn | Phân tích đóng góp, liên kết, threat model, kiểm soát phát hành |
| Xóa mapping rồi coi dữ liệu đã bị xóa | Token, snapshot và bản export vẫn tồn tại | Truy vết lineage, deletion propagation, retention và đối soát |
| Cho phép toàn bộ analyst detokenize bằng UDF | Mất ranh giới ủy quyền/kiểm toán | Service riêng, phê duyệt theo mục đích, rate limit và audit |
| Không kiểm tra schema drift | Cột nhạy cảm mới lộ qua `SELECT *` hoặc export | Allowlist, CI policy, kiểm tra classification khi thay schema |

## 11. Checklist đưa vào vận hành

- [ ] Xác định mục đích và người nhận của từng data product; chỉ giữ trường cần thiết.
- [ ] Lập danh mục trường nhạy cảm và quasi-identifier; xét cả dữ liệu kết hợp.
- [ ] Phân biệt yêu cầu hiển thị hạn chế, liên kết bản ghi, khôi phục danh tính và phát hành ẩn danh.
- [ ] Chọn masking động/tĩnh và kiểm soát mọi đường truy cập tới bảng gốc.
- [ ] Nếu tokenization: chốt scope, consistency, vault, khóa, detokenize, audit và retry.
- [ ] Nếu hướng tới anonymization: đánh giá tập dữ liệu, nhóm hiếm, dữ liệu ngoài, truy vấn lặp và người nhận.
- [ ] Áp dụng kiểm soát tại điểm chuyển vùng tin cậy giữa ingestion, bronze/silver/gold và export.
- [ ] Kiểm tra CI/pipeline khi schema thay đổi; có tiêu chí fail-closed cho luồng nhạy cảm.
- [ ] Kiểm soát plaintext trong log, query history, dead-letter, snapshot, checkpoint và backup.
- [ ] Có chính sách retention và quy trình xử lý xóa theo từng nơi dữ liệu tồn tại.
- [ ] Ghi tài liệu quyết định, giới hạn, chủ sở hữu, bằng chứng kiểm thử và ngày đánh giá lại.

## Kết luận

**Masking** phù hợp khi consumer cần thấy ít thông tin hơn; **tokenization** phù hợp khi pipeline cần tiếp tục xử lý hoặc liên kết dữ liệu mà hạn chế dùng định danh gốc; **anonymization** là mục tiêu giảm khả năng nhận dạng cần được đánh giá ở mức dữ liệu đầu ra và bối cảnh sử dụng. Pseudonym có thể hữu ích trong dbt/Spark nhưng vẫn mang rủi ro liên kết và không tự trở thành dữ liệu ẩn danh.

Trong một kiến trúc lakehouse được vận hành tốt, lựa chọn này phải đi cùng phân loại dữ liệu, quyền truy cập, chất lượng, lineage, kiểm toán, vòng đời lưu giữ và khả năng xử lý xóa. Chỉ khi thiết kế theo nhu cầu cụ thể và xác minh cả đường đi dữ liệu, đội Data Engineering mới có thể duy trì giá trị phân tích mà kiểm soát được rủi ro riêng tư.
