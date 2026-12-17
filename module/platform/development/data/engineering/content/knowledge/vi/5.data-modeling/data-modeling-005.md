# Quản lý khóa tự nhiên, khóa thay thế và định danh giữa các nguồn

Hai hệ thống có thể cùng chứa khách hàng mang mã `17` nhưng đó là hai người khác nhau. Ngược lại, một người có thể mang mã `17` ở ứng dụng và `C314` trong CRM. Nếu nối dữ liệu chỉ theo phần mã, báo cáo có thể gộp nhầm người; nếu coi mọi mã nguồn là khách hàng toàn doanh nghiệp riêng biệt, số khách hàng lại có thể bị đếm cao hơn thực tế.

Quản lý khóa là quản lý cả phạm vi định danh và ý nghĩa của quan hệ. Trong Data Engineering, các quyết định này ảnh hưởng tới mô hình kho dữ liệu hoặc lakehouse, nạp theo lô và theo luồng, chống trùng, chọn phiên bản, kiểm tra chất lượng và lineage. dbt, Spark và các thực hành DataOps giúp triển khai, kiểm chứng và duy trì quy tắc; chúng không tự quyết định hai bản ghi có đại diện cho cùng một thực thể hay không.

## 1. Kết quả cần đạt sau bài học

Sau bài học, bạn có thể:

- Phân biệt khóa tự nhiên, khóa nguồn, khóa thay thế và định danh chuẩn dùng chung.
- Xác định đúng namespace của một khóa trước khi join hoặc chống trùng.
- Chọn cơ chế tạo và quản lý khóa thay thế phù hợp với thử lại và xử lý song song.
- Thiết kế bảng ánh xạ định danh giữa các nguồn, bao gồm hiệu lực theo thời gian.
- Nhận diện rủi ro từ mã bị đổi, tái sử dụng, gộp hoặc tách thực thể.
- Kiểm tra việc ánh xạ không gây ghi đè, mất liên kết hoặc nhân bản fact.

## 2. Những loại khóa cần phân biệt

| Khái niệm | Vai trò | Ví dụ |
|---|---|---|
| Khóa tự nhiên — natural key | Thuộc tính nghiệp vụ hoặc tổ hợp được dùng để nhận diện thực thể trong phạm vi xác định | Mã sản phẩm do nghiệp vụ quản lý trong một danh mục |
| Khóa nguồn — source key | Định danh mà hệ thống nguồn cung cấp | `customer_id = 17` trong ứng dụng A |
| Khóa ứng viên — candidate key | Tập thuộc tính thỏa điều kiện nhận diện duy nhất của quan hệ | Một trong những khóa hợp lệ có thể chọn làm khóa chính |
| Khóa chính — primary key | Khóa được chọn để nhận diện dòng trong một quan hệ | `(source_system, tenant_id, customer_id)` |
| Khóa thay thế — surrogate key | Định danh kỹ thuật được tạo cho mô hình, không mang nghĩa nghiệp vụ cần diễn giải | `customer_key = 10001` |
| Định danh chuẩn — canonical entity identifier | Định danh dùng chung cho thực thể sau quá trình liên kết hoặc quản lý chủ | Một mã khách hàng chuẩn liên kết các hồ sơ đã xác nhận cùng người |
| Khóa phiên bản | Nhận diện một phiên bản hoặc trạng thái lịch sử cụ thể | Khóa của từng phiên bản dimension khách hàng |

Khóa nguồn có thể vốn là khóa tự tăng bên trong ứng dụng. Khi đưa vào nền tảng dữ liệu, nó vẫn là định danh nguồn; không tự trở thành định danh toàn doanh nghiệp.

Một khóa thay thế có thể được dùng làm định danh chuẩn nếu mô hình và quy trình quy định như vậy. Nhưng chỉ cấp một số mới cho mỗi dòng nguồn không đồng nghĩa đã liên kết thực thể giữa nguồn.

## 3. Đánh giá khóa tự nhiên bằng phạm vi và vòng đời

### 3.1. Những câu hỏi cần làm rõ

1. Khóa duy nhất ở cấp nào: toàn hệ thống, tenant, chi nhánh, năm hay loại đối tượng?
2. Có cho phép null hoặc giá trị chưa xác định không?
3. Khóa có thể đổi khi người dùng sửa thông tin không?
4. Mã cũ có thể được cấp lại cho thực thể mới không?
5. Có khác biệt chữ hoa/thường, dấu cách, số 0 đầu hoặc quy tắc so sánh không?
6. Khóa có mang dữ liệu nhạy cảm hoặc bị hạn chế sử dụng không?
7. Nguồn có định danh kỹ thuật ổn định hơn đi kèm không?
8. Nếu nguồn được di chuyển hoặc hợp nhất, khóa có được giữ không?

Duy nhất trong một mẫu dữ liệu không chứng minh duy nhất trong toàn vòng đời. Phải có xác nhận hoặc bằng chứng phù hợp về phạm vi và quy tắc nguồn.

### 3.2. Không chọn email hoặc số điện thoại làm khóa toàn cục một cách mặc định

Email và số điện thoại có thể thay đổi, được dùng chung, thiếu, sai hoặc được cấp lại. Chúng có thể là tín hiệu đối sánh trong một quy trình phù hợp, nhưng không tự là định danh duy nhất và bất biến của con người.

Chuẩn hóa cũng có giới hạn. Xóa ký tự, chuyển toàn bộ về chữ thường hoặc bỏ phần địa chỉ có thể làm hai giá trị khác nhau bị gộp. Chỉ áp dụng quy tắc được nguồn hoặc nghiệp vụ xác nhận, giữ khả năng giải thích và tuân theo quyền sử dụng dữ liệu.

### 3.3. Giữ đúng kiểu biểu diễn của mã

Mã `0017` có thể khác `17`. Chuyển mã sang số nguyên sẽ làm mất số 0 đầu nếu chúng có nghĩa. Một mã dài cũng có thể vượt giới hạn kiểu số hoặc mất chính xác khi đi qua định dạng khác.

Không nên chọn kiểu dữ liệu chỉ vì mẫu hiện tại toàn chữ số. Hãy xác định mã là số để tính toán hay chuỗi định danh. Kiểu, độ dài và quy tắc so sánh phải nhất quán qua các kết nối và lớp lưu trữ.

## 4. Namespace ngăn các mã giống nhau bị hiểu thành cùng đối tượng

### 4.1. Khóa đầy đủ có thể là khóa ghép

Giả sử mỗi nguồn và tenant có hệ khách hàng riêng. Định danh hồ sơ nguồn có thể là:

```text
(source_system, tenant_id, source_customer_id)
```

Hai dòng:

```text
(web, tenant_a, 17)
(app, tenant_a, 17)
```

chưa có quan hệ cùng khách hàng chỉ vì cùng phần `17`. Tương tự, hai tenant trong cùng ứng dụng có thể dùng cùng mã cho hai đối tượng khác nhau.

Phạm vi namespace phải được xác định từ hợp đồng nguồn. Không thêm hoặc bỏ tenant một cách tùy tiện. Nếu một nguồn không có tenant, có thể dùng một giá trị namespace được quy định thay vì để các thành phần khóa mơ hồ.

### 4.2. Phạm vi khóa phải được giữ trong mọi quan hệ

Nếu khóa đơn là `(source_system, order_id)` nhưng bảng dòng hàng chỉ giữ `order_id`, việc join có thể nối nhầm đơn cùng mã ở nguồn khác. Cần giữ đủ định danh hoặc một khóa thay thế đã ánh xạ đúng.

Cùng nguyên tắc áp dụng cho chống trùng và hợp nhất. `MERGE` theo riêng `order_id` có thể ghi đè dữ liệu của nguồn khác dù bảng đích có nhiều nguồn.

### 4.3. Không ghép chuỗi thiếu quy tắc

Nối các thành phần không có dấu phân cách làm `(ab, c)` và `(a, bc)` cùng thành `abc`. Dùng dấu phân cách cũng chưa đủ nếu giá trị có thể chứa chính dấu đó hoặc nếu null và chuỗi rỗng bị đồng nhất.

Nếu cần tạo một chuỗi hoặc hash từ khóa ghép, phải có cách mã hóa rõ về kiểu, độ dài, ký tự, null và chuẩn hóa. Giữ các thành phần nguồn khi cần truy vết; một chuỗi ghép không nên là nơi duy nhất chứa ý nghĩa của khóa.

## 5. Khóa thay thế giải quyết điều gì và không giải quyết điều gì?

### 5.1. Lợi ích có thể có

Khóa thay thế có thể:

- Cung cấp khóa tham chiếu gọn và ổn định trong mô hình.
- Tách cấu trúc mô hình khỏi mã nghiệp vụ có thể đổi.
- Nhận diện riêng các phiên bản của dimension lịch sử.
- Giúp quản lý ánh xạ từ nhiều namespace nguồn.
- Tránh đưa một số mã nghiệp vụ trực tiếp vào mọi bảng downstream.

Lợi ích thực tế về dung lượng hoặc hiệu năng phụ thuộc nền tảng và kiểu khóa. Không mặc định số nguyên luôn nhanh hơn đủ để bù mọi chi phí quản lý.

### 5.2. Những điều khóa thay thế không tự làm được

Nó không tự phát hiện hai hồ sơ là cùng người, không sửa khóa nghiệp vụ sai và không bảo đảm một bản ghi chỉ được nạp một lần. Nếu mỗi lần thử lại đều tạo số mới, một hồ sơ nguồn có thể nhận nhiều khóa thay thế.

Cần ràng buộc hoặc kiểm tra ánh xạ phù hợp với grain: một hồ sơ nguồn hiện tại được ánh xạ thế nào, khi nào có phiên bản mới và ai được tạo khóa.

### 5.3. Cơ chế tạo khóa phải an toàn khi song song

Các lựa chọn có thể gồm identity/sequence do hệ thống quản lý, định danh phân tán hoặc cơ chế cấp khóa tập trung. Chọn theo khả năng của nền tảng, mức đồng thời, yêu cầu di chuyển và phạm vi duy nhất.

Không dùng cách đơn giản:

```text
khóa mới = MAX(khóa hiện tại) + 1
```

cho nhiều bên ghi đồng thời mà không có cơ chế đồng bộ phù hợp. Hai bên có thể đọc cùng giá trị lớn nhất và cấp cùng khóa.

Sequence có thể có khoảng trống do giao dịch bị hủy hoặc cách cấp phát. Khoảng trống không tự là mất dữ liệu. Số khóa lớn hơn cũng không tự chứng minh sự kiện nghiệp vụ xảy ra sau hoặc đã commit sau.

### 5.4. Khóa thực thể khác khóa phiên bản dimension

Một khách hàng chuẩn có thể có nhiều phiên bản dimension do nhóm, địa chỉ hoặc thuộc tính có hiệu lực thay đổi. Khi đó:

```text
customer_entity_id → nhận diện khách hàng chuẩn
customer_version_key → nhận diện một phiên bản dimension
```

Fact cần khóa phiên bản phù hợp nếu muốn phân tích theo thuộc tính tại thời điểm sự kiện. Dùng chung một khóa thay thế cho cả “người” và “phiên bản người” mà không nói rõ có thể gây join nhiều dòng hoặc mất lịch sử.

## 6. Hash và định danh xác định

Hash từ một khóa nguồn có namespace có thể tạo định danh lặp lại được khi đầu vào và cách mã hóa không đổi. Điều này hữu ích trong một số kiến trúc phân tán hoặc khi cần tính khóa ổn định mà không gọi một nơi cấp số cho từng dòng.

Tuy nhiên, phải hiểu giới hạn:

- Hash cùng mã `17` từ hai nguồn mà không thêm namespace vẫn gộp nhầm chúng.
- Hash từ email không biến email thành một định danh con người bất biến.
- Đầu vào đổi hoặc quy tắc chuẩn hóa đổi làm khóa đổi.
- Khác thuật toán, mã hóa hoặc cách biểu diễn null có thể tạo kết quả khác.
- Va chạm phải được đánh giá theo thuật toán và quy mô; không coi xác suất bằng không.
- Hash không tự làm dữ liệu cá nhân trở thành ẩn danh. Giá trị đầu vào có không gian nhỏ hoặc có thể đoán vẫn có thể bị đối chiếu.

Cần quản lý phiên bản cách tạo khóa và kiểm tra sự nhất quán qua engine. Không thay thuật toán hoặc quy tắc chuẩn hóa dưới cùng hợp đồng mà không có kế hoạch chuyển đổi các quan hệ tham chiếu.

Một hash là cơ chế biểu diễn định danh, không phải bằng chứng hai hồ sơ thuộc cùng thực thể.

## 7. Định danh giữa nhiều nguồn cần một quy trình riêng

### 7.1. Phân biệt hợp nhất dữ liệu với đối sánh thực thể

**Tích hợp dữ liệu** đưa các nguồn về cấu trúc và quy ước chung. **Entity resolution — liên kết hoặc đối sánh thực thể** xác định những hồ sơ nào đại diện cho cùng đối tượng trong phạm vi yêu cầu.

Có thể hợp nhất schema khách hàng của hai nguồn nhưng vẫn giữ hai hồ sơ độc lập nếu chưa đủ bằng chứng chúng cùng người. Việc giữ trạng thái chưa xác định tốt hơn việc gộp nhầm chỉ để giảm số dòng.

### 7.2. Các dạng bằng chứng

| Bằng chứng | Cách dùng | Điều cần kiểm soát |
|---|---|---|
| Mã chung đáng tin do hệ thống chủ cấp | Liên kết xác định trong phạm vi được xác nhận | Phạm vi duy nhất, khả năng đổi hoặc tái sử dụng |
| Bảng ánh xạ được nguồn cung cấp | Tạo crosswalk đã xác nhận | Chủ sở hữu, phiên bản và tính đầy đủ |
| Nhiều thuộc tính đối sánh | Đề xuất ứng viên hoặc liên kết theo quy tắc | Sai dương, sai âm và chất lượng từng thuộc tính |
| Xác nhận thủ công hoặc quy trình quản lý chủ | Xử lý trường hợp khó hoặc ngoại lệ | Quyền phê duyệt, bằng chứng và khả năng truy vết |

Một điểm tin cậy cao không tự thay thế quy tắc chấp nhận. Cần đo lỗi trên dữ liệu phù hợp và xem hậu quả gộp nhầm so với bỏ sót liên kết. Ngưỡng có thể khác theo sản phẩm; không chọn một ngưỡng chung chỉ vì thuận tiện.

### 7.3. Tách ứng viên khỏi ánh xạ được chấp nhận

Nên phân biệt hồ sơ đề xuất, đang xem xét, đã chấp nhận và bị bác bỏ. Chỉ đưa những ánh xạ đáp ứng chính sách vào đường liên kết chính thức.

Nếu một hồ sơ nguồn có hai ứng viên khách hàng chuẩn, join trực tiếp cả hai sẽ nhân fact. Cần giải quyết hoặc giữ trạng thái chưa xác định, thay vì tạo hai khóa ngoại cho một quan hệ vốn được định nghĩa một-một tại thời điểm hiệu lực.

## 8. Crosswalk: bảng ánh xạ có phạm vi và hiệu lực

### 8.1. Bối cảnh ví dụ

Giả sử có các hồ sơ sau, tên và mã đều là dữ kiện giả định:

| Hồ sơ nguồn | Bằng chứng được chấp nhận | Khách hàng chuẩn |
|---|---|---:|
| `(web, tenant_a, 17)` | Liên kết qua mã chung do hệ thống chủ xác nhận | 1001 |
| `(crm, tenant_a, C314)` | Cùng mã chung với hồ sơ web trên | 1001 |
| `(app, tenant_a, 17)` | Xác nhận là một khách hàng khác | 2002 |

Khách hàng chuẩn 1001 có hai hồ sơ nguồn. Mã `17` của app không được gộp với `17` của web.

### 8.2. Mô hình bảng minh họa

DDL sau dùng PostgreSQL. Bảng ánh xạ chỉ chứa những liên kết đã được chấp nhận; bảng ứng viên và quy trình xét duyệt là phần riêng nếu dự án cần.

```sql
CREATE TABLE customer_entity (
    customer_key BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY
);

CREATE TABLE source_customer_map (
    mapping_key BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    source_system VARCHAR(50) NOT NULL,
    tenant_id VARCHAR(100) NOT NULL,
    source_customer_id VARCHAR(100) NOT NULL,
    customer_key BIGINT NOT NULL REFERENCES customer_entity(customer_key),
    valid_from TIMESTAMPTZ NOT NULL,
    valid_to TIMESTAMPTZ,
    match_method VARCHAR(50) NOT NULL,
    evidence_ref VARCHAR(200) NOT NULL,
    UNIQUE (
        source_system, tenant_id, source_customer_id, valid_from
    ),
    CHECK (valid_to IS NULL OR valid_to > valid_from)
);
```

Trong ví dụ này, `valid_from` và `valid_to` quy định khoảng hiệu lực của ánh xạ trên dòng thời gian nghiệp vụ, dùng khoảng `[valid_from, valid_to)`. `valid_to` null nghĩa là chưa có mốc kết thúc trong hồ sơ hiện tại.

Nếu cần biết “nền tảng đã tin ánh xạ nào vào một thời điểm trước đây”, có thể cần thêm lịch sử thời điểm ghi nhận hoặc phiên bản quyết định. Một cặp thời gian hiệu lực không tự trả lời cả thời gian nghiệp vụ và thời gian hệ thống biết.

### 8.3. Không cho khoảng hiệu lực chồng lấn ngoài chính sách

Khóa duy nhất trong DDL chưa ngăn hai khoảng có mốc bắt đầu khác nhau chồng lấn. Với yêu cầu mỗi hồ sơ nguồn chỉ thuộc một khách hàng chuẩn tại một thời điểm, cần kiểm tra hoặc cơ chế cưỡng chế phù hợp.

Truy vấn phát hiện các cặp chồng lấn:

```sql
SELECT
    a.mapping_key AS mapping_a,
    b.mapping_key AS mapping_b
FROM source_customer_map AS a
JOIN source_customer_map AS b
    ON a.source_system = b.source_system
   AND a.tenant_id = b.tenant_id
   AND a.source_customer_id = b.source_customer_id
   AND a.mapping_key < b.mapping_key
   AND (b.valid_to IS NULL OR a.valid_from < b.valid_to)
   AND (a.valid_to IS NULL OR b.valid_from < a.valid_to);
```

Kết quả kỳ vọng không có cặp vi phạm. Hai khoảng liền nhau có điểm cuối bằng điểm đầu không bị coi chồng lấn theo quy tắc nửa mở.

Chạy kiểm tra sau khi mọi bên đã ghi xung đột chưa đủ để bảo đảm không có thời gian công bố sai. Trong triển khai, cần điều phối bên ghi, giao dịch hoặc ràng buộc phù hợp với nền tảng, cùng cổng kiểm tra trước công bố.

### 8.4. Liên kết fact theo thời điểm đã chọn

Giả sử đơn cần khách hàng chuẩn theo ánh xạ có hiệu lực khi đặt:

```sql
SELECT
    o.source_system,
    o.tenant_id,
    o.order_id,
    o.ordered_at,
    m.customer_key,
    CASE
        WHEN o.source_customer_id IS NULL THEN 'guest_or_missing'
        WHEN m.mapping_key IS NULL THEN 'unresolved'
        ELSE 'resolved'
    END AS identity_resolution_status
FROM source_orders AS o
LEFT JOIN source_customer_map AS m
    ON m.source_system = o.source_system
   AND m.tenant_id = o.tenant_id
   AND m.source_customer_id = o.source_customer_id
   AND o.ordered_at >= m.valid_from
   AND (m.valid_to IS NULL OR o.ordered_at < m.valid_to);
```

Truy vấn chỉ giữ một dòng/đơn nếu mỗi đơn duy nhất ở đầu vào và ánh xạ không chồng lấn theo hợp đồng. Cần kiểm tra cardinality đầu ra.

Trạng thái `guest_or_missing` trong ví dụ là nhóm cần giải thích thêm. Trong sản phẩm thật, nên phân biệt khách không đăng nhập hợp lệ với lỗi mất mã nếu nguồn cung cấp thông tin để phân biệt.

Nếu nhu cầu là phân tích theo ánh xạ chuẩn hiện tại thay vì tại thời điểm đặt, cách liên kết sẽ khác. Đây là quyết định về ngữ nghĩa, không chỉ tối ưu join.

## 9. Mã đổi, được tái sử dụng, gộp và tách thực thể

### 9.1. Mã nguồn đổi nhưng thực thể không đổi

Nếu nguồn xác nhận một khách hàng đổi mã từ `A17` sang `B92`, cả hai mã có thể liên kết cùng khách hàng chuẩn trong những phạm vi phù hợp. Cần giữ dấu vết mã cũ và mốc chuyển để dữ liệu lịch sử vẫn liên kết đúng.

Không tự tạo khách hàng chuẩn mới chỉ vì mã nguồn đổi, cũng không tự giữ cùng khách hàng nếu chưa có bằng chứng về quan hệ đổi mã.

### 9.2. Mã được cấp lại

Nếu mã `A17` sau này được cấp cho người khác, namespace tĩnh chưa đủ để phân biệt toàn bộ lịch sử. Cần định danh bất biến khác từ nguồn hoặc hiệu lực theo thời gian có bằng chứng.

Một phép join dùng ánh xạ hiện tại cho mọi đơn cũ có thể gán dữ liệu người cũ cho người mới. Cần xác định đúng thời điểm của fact và semantics của ánh xạ.

### 9.3. Gộp hai định danh chuẩn

Sau khi phát hiện hai hồ sơ chuẩn thực ra cùng một thực thể, nhóm cần quy tắc mã tồn tại tiếp hoặc một lớp alias chuyển tới định danh chuẩn mới. Không nên tái sử dụng mã cũ cho người khác.

Cần quyết định lịch sử fact giữ liên kết đã biết khi công bố hay được quy lại theo định danh chuẩn hiện tại. Có thể giữ provenance và một lớp diễn giải hiện tại để không mất khả năng giải thích kết quả cũ.

Số khách hàng distinct và các chỉ số theo khách hàng có thể thay đổi sau gộp. Không chỉ cập nhật crosswalk mà bỏ qua sản phẩm downstream.

### 9.4. Tách một định danh đã gộp nhầm

Tách khó hơn đảo một mã vì phải biết từng hồ sơ và giao dịch thuộc thực thể nào. Nếu đã xóa mất khóa nguồn hoặc bằng chứng, có thể không phân bổ lại chính xác.

Do đó cần giữ provenance, phiên bản quyết định và cách sửa dữ liệu ảnh hưởng. Những trường hợp không đủ bằng chứng phải được đánh dấu để xử lý, không tự chia giao dịch ngẫu nhiên cho hai thực thể mới.

## 10. Chống trùng, thử lại và xử lý song song

### 10.1. Định danh thực thể không thay định danh sự kiện

Cùng một khách hàng có thể tạo nhiều đơn và cùng một đơn có nhiều sự kiện. Dùng `customer_key` để chống trùng sự kiện sẽ làm mất các hành vi hợp lệ.

Cần phân biệt:

```text
Định danh thực thể → đó là ai hoặc đối tượng nào?
Định danh sự kiện → lần phát sinh nào?
Khóa phiên bản → trạng thái hoặc phiên bản nào?
Mã lần chạy → lần thực thi kỹ thuật nào?
```

Mỗi loại phục vụ một mục đích. Mã lần chạy mới cho mỗi lần thử lại không phải khóa chống trùng của dữ liệu nghiệp vụ.

### 10.2. Tạo khóa phải giữ ánh xạ ổn định qua retry

Trước khi tạo khách hàng thay thế mới cho một hồ sơ nguồn, cần tra hoặc hợp nhất qua khóa namespace theo cơ chế đồng thời được hỗ trợ. Nếu hai worker cùng xử lý một hồ sơ, phải tránh cấp hai ánh xạ hiện tại không hợp lệ.

Cơ chế có thể là ràng buộc duy nhất với xử lý xung đột, điều phối một bên ghi hoặc dịch vụ cấp định danh. Phải kiểm chứng cả lỗi sau tạo khóa nhưng trước xác nhận tiến độ. Tạo thêm một số mới rồi bỏ mặc số cũ có thể làm downstream phân mảnh.

### 10.3. Bản ghi chưa ánh xạ cần đường xử lý rõ

Có thể giữ fact với khóa chuẩn null và trạng thái chưa xác định, hoặc dùng một thành viên “chưa xác định” được thiết kế trong dimension. Nếu dùng khóa quy ước như 0, phải có hàng tương ứng và không va chạm với khóa thật.

Không dùng cùng trạng thái cho mọi trường hợp: khách vãng lai hợp lệ, mã nguồn lỗi và ánh xạ đang chờ xác minh có tác động khác nhau. Khi dimension hoặc ánh xạ đến sau, cần chính sách cập nhật hoặc diễn giải fact đã công bố.

## 11. Kiểm tra và vận hành định danh

| Nhóm kiểm tra | Ví dụ |
|---|---|
| Phạm vi khóa nguồn | Không thiếu thành phần namespace; định dạng không bị mất số 0 đầu |
| Duy nhất | Không có nhiều dòng hiện tại cho cùng khóa grain ngoài hợp đồng |
| Ánh xạ | Một hồ sơ nguồn có tối đa một liên kết được chấp nhận tại một thời điểm theo chính sách |
| Hiệu lực | Khoảng kết thúc sau bắt đầu; không chồng lấn; không có khoảng trống ngoài mong đợi |
| Tham chiếu | Khóa chuẩn trong ánh xạ tồn tại; fact liên kết đúng hoặc có trạng thái chưa xác định |
| Cardinality | Bổ sung định danh không nhân dòng fact |
| Thử lại | Cùng hồ sơ không được cấp thêm liên kết hiện tại chỉ do retry |
| Thay đổi | Gộp/tách hoặc đổi mã có bằng chứng và phạm vi ảnh hưởng |
| Quan sát | Theo dõi tỷ lệ unresolved, xung đột, thay đổi mapping và trễ xử lý |
| Bảo vệ | Quyền đọc bằng chứng và thuộc tính đối sánh phù hợp với phân loại |

Một tỷ lệ unresolved tăng không tự là lỗi thuật toán: có thể nguồn mới được mở rộng hoặc dữ liệu nguồn bị thiếu. Cần xem theo nhóm nguồn, tenant và kỳ quan sát, cùng số tuyệt đối và mẫu số.

Trong dbt, các kiểm tra duy nhất và tham chiếu giúp kiểm soát giao diện mô hình. Trong Spark, bước join hoặc hợp nhất phải giữ namespace và điều kiện phiên bản. Bộ điều phối cần quản lý kiểm tra, phê duyệt liên quan và nạp bù khi ánh xạ thay đổi. Lineage cùng metadata chỉ ra những báo cáo bị tác động bởi một quyết định gộp hoặc tách.

## 12. Bài tập thực hành

### 12.1. Đề bài

Một doanh nghiệp có các hồ sơ nguồn giả định sau:

| Nguồn | Tenant | Mã khách nguồn | Thông tin đã xác nhận |
|---|---|---|---|
| web | A | 0017 | Cùng thực thể với CRM/C314 |
| crm | A | C314 | Cùng thực thể với web/0017 |
| app | A | 0017 | Một thực thể khác |
| web | B | 0017 | Chưa đủ bằng chứng liên kết với các hồ sơ trên |

Một kỹ sư đề xuất:

1. Chuyển mọi mã thành chữ số nếu có thể để bỏ số 0 đầu.
2. Tạo hash từ riêng mã nguồn rồi dùng làm khóa khách hàng toàn doanh nghiệp.
3. Mỗi lần nạp tạo một khóa tự tăng mới cho mỗi dòng nhận.
4. Dùng email trùng để tự gộp tất cả hồ sơ chưa ánh xạ, không có quy tắc khác.
5. Join fact lịch sử với mapping hiện tại, dù nguồn có thể tái sử dụng mã.

Hãy:

- Viết khóa namespace đầy đủ của hồ sơ nguồn.
- Xác định những liên kết chuẩn nào có thể chấp nhận từ dữ kiện và trường hợp nào phải giữ chưa xác định.
- Phân tích rủi ro của từng đề xuất.
- Đề xuất grain và các kiểm tra chính của crosswalk theo thời gian.
- Nêu thông tin cần giữ để có thể sửa một quyết định gộp nhầm sau này.

### 12.2. Phần tự đối chiếu

Khóa hồ sơ nguồn cần có `(source_system, tenant_id, source_customer_id)` theo phạm vi của đề. Dữ kiện cho phép web/A/0017 và crm/A/C314 cùng một khách hàng chuẩn; app/A/0017 thuộc khách hàng chuẩn khác. web/B/0017 chưa có bằng chứng liên kết với những thực thể đó. Có thể quản lý một hồ sơ hoặc định danh tạm theo chính sách, nhưng không tuyên bố đã xác nhận cùng thực thể.

**Đề xuất 1:** Có thể làm mất nghĩa của mã, chẳng hạn `0017` và `17`. Giữ kiểu và quy tắc nguồn, chỉ chuẩn hóa khi đã xác nhận an toàn.

**Đề xuất 2:** Hash thiếu namespace khiến cùng mã ở app và web có cùng đầu vào dù khác thực thể. Thêm namespace chỉ phân biệt hồ sơ; nó vẫn không tự liên kết web/0017 với CRM/C314.

**Đề xuất 3:** Retry hoặc gửi lại tạo nhiều khóa cho cùng hồ sơ, làm phân mảnh định danh. Cần cơ chế tạo/tra ánh xạ ổn định có kiểm soát đồng thời.

**Đề xuất 4:** Email có thể thay đổi hoặc dùng chung. Cần quy tắc đối sánh, bằng chứng, ngưỡng và quy trình xử lý ngoại lệ phù hợp. Không đủ dữ kiện để chấp nhận mọi hồ sơ có cùng email.

**Đề xuất 5:** Nếu mã được tái sử dụng, fact cũ có thể bị gán cho thực thể mới. Cần định danh nguồn bất biến hoặc mapping có hiệu lực và quy tắc chọn thời điểm đúng. Nếu chủ đích báo cáo theo định danh chuẩn hiện tại, phải nói rõ và vẫn giải quyết tái sử dụng mã bằng bằng chứng phù hợp.

Grain crosswalk có thể là một liên kết được chấp nhận cho một hồ sơ nguồn trong một khoảng hiệu lực. Kiểm tra thành phần khóa, khoảng hợp lệ, không chồng lấn ngoài chính sách, khóa chuẩn tồn tại và join không nhân fact. Muốn sửa gộp nhầm, cần khóa nguồn gốc trên giao dịch hoặc liên kết truy vết tương đương, bằng chứng, phiên bản quyết định và thời điểm áp dụng.

## 13. Câu hỏi tự kiểm tra

- Tại sao cùng một mã không chứng minh cùng thực thể, và khác mã không chứng minh khác thực thể?
- Một khóa thay thế ổn định khác một khóa sinh mới cho mỗi lần nhận dữ liệu thế nào?
- Khi nào cần cả định danh thực thể chuẩn và khóa phiên bản dimension?
- Vì sao hash đầu vào không đúng vẫn cho định danh sai dù thuật toán không có va chạm quan sát được?
- Một mapping có khóa duy nhất theo mốc bắt đầu đã đủ ngăn khoảng chồng lấn chưa?
- Những báo cáo nào có thể đổi khi hai khách hàng chuẩn được gộp, và nhóm cần lưu bằng chứng gì?

Quản lý khóa tốt bắt đầu từ phạm vi định danh, vòng đời và grain. Khóa thay thế, hash và crosswalk là các cơ chế hỗ trợ; tính đúng của liên kết vẫn phụ thuộc bằng chứng và quy tắc được quản lý. Giữ provenance và hiệu lực rõ ràng giúp nền tảng tích hợp nhiều nguồn mà vẫn giải thích và sửa được những quyết định định danh theo thời gian.