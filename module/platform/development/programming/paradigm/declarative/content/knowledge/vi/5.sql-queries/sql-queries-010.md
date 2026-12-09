# Truy vấn đệ quy và điều kiện kiểm soát quá trình mở rộng kết quả

Nhiều truy vấn SQL chỉ cần đọc và lọc một tập hàng có sẵn. Nhưng có những câu hỏi mà dữ liệu cần tìm được hình thành qua nhiều bước liên tiếp: tìm toàn bộ nhân viên nằm dưới một quản lý, xác định các thành phần phụ thuộc của một gói phần mềm, tìm những nút có thể đi tới trong đồ thị hoặc bung cấu trúc định mức nguyên vật liệu thành các thành phần con.

Nếu độ sâu quan hệ không cố định, việc viết nhiều phép `JOIN` lồng nhau cho từng cấp sẽ khó bảo trì và không đáp ứng được dữ liệu có độ sâu thay đổi. **Truy vấn đệ quy** cho phép một truy vấn dùng kết quả của chính nó để mở rộng kết quả ở vòng tiếp theo. Trong SQL hiện đại, cách viết phổ biến là *recursive common table expression* (recursive CTE).

Đệ quy làm cho truy vấn có thể khám phá quan hệ nhiều cấp, nhưng cũng đặt ra câu hỏi về điểm dừng, chu trình, số lượng kết quả và chi phí. Một truy vấn đúng cần xác định rõ dữ liệu bắt đầu, quy tắc mở rộng, điều kiện dừng và phạm vi được phép khám phá.

## 1. Vì sao cần truy vấn đệ quy?

Giả sử bảng `employees` lưu quan hệ quản lý:

| employee_id | employee_name | manager_id |
|---|---|---|
| 10 | Lan | NULL |
| 11 | Minh | 10 |
| 12 | Hoa | 10 |
| 13 | Nam | 11 |
| 14 | An | 13 |

Nếu cần tìm nhân viên báo cáo trực tiếp cho Lan, một phép join đơn giản là đủ. Nhưng nếu cần tìm tất cả cấp bên dưới Lan, ta phải theo quan hệ `manager_id` nhiều lần:

- Minh và Hoa báo cáo trực tiếp cho Lan.
- Nam báo cáo cho Minh.
- An báo cáo cho Nam.

Độ sâu có thể là hai cấp, mười cấp hoặc thay đổi theo dữ liệu. Một truy vấn đệ quy mô tả quy tắc chung: bắt đầu từ nhân viên có `manager_id` là người đang xét, sau đó tiếp tục tìm người báo cáo cho từng nhân viên vừa tìm được.

Đây là cách mô tả khai báo: câu truy vấn nêu tập gốc và quan hệ mở rộng; hệ quản trị lặp việc áp dụng quan hệ đó đến khi không còn hàng mới hoặc chạm điều kiện giới hạn.

## 2. Cấu trúc recursive CTE

Một recursive CTE thường có ba phần:

1. **Anchor member** (phần neo): tạo tập hàng ban đầu.
2. **Recursive member** (phần đệ quy): tham chiếu CTE để mở rộng từ kết quả đã có.
3. **Điều kiện kết thúc:** khi phần đệ quy không sinh thêm hàng, hoặc khi điều kiện kiểm soát không cho phép mở rộng tiếp.

Cú pháp khái quát:

```sql
WITH RECURSIVE cte_name (column1, column2, ...) AS (
    -- Anchor member
    SELECT ...

    UNION ALL

    -- Recursive member: tham chiếu lại cte_name
    SELECT ...
    FROM source_table s
    JOIN cte_name c ON ...
    WHERE ...
)
SELECT ...
FROM cte_name;
```

Trong nhiều hệ quản trị, `WITH RECURSIVE` là cú pháp chuẩn. SQL Server dùng `WITH` mà không có từ khóa `RECURSIVE`; cú pháp kiểm soát đệ quy cũng có khác biệt. Hãy kiểm tra dialect và phiên bản cơ sở dữ liệu đang triển khai.

Các ký hiệu `:root_id`, `:start_node` và `:max_depth` trong ví dụ là cách viết named parameter thường gặp ở framework hoặc query builder. JDBC thuần thường dùng `?`; PostgreSQL protocol có placeholder `$1`, `$2`; SQL Server thường dùng biến hoặc tham số dạng `@name`. Khi chạy thật, hãy dùng cú pháp bind parameter của driver, không nối giá trị vào SQL.

### 2.1. Ví dụ tìm toàn bộ cấp dưới của một nhân viên

```sql
WITH RECURSIVE org AS (
    -- Anchor: nhân viên gốc
    SELECT
        employee_id,
        employee_name,
        manager_id,
        0 AS depth
    FROM employees
    WHERE employee_id = :root_id

    UNION ALL

    -- Recursive member: tìm người báo cáo cho các hàng đã có
    SELECT
        e.employee_id,
        e.employee_name,
        e.manager_id,
        org.depth + 1
    FROM employees e
    JOIN org ON e.manager_id = org.employee_id
)
SELECT employee_id, employee_name, manager_id, depth
FROM org
WHERE depth > 0
ORDER BY depth, employee_id;
```

Với `root_id = 10`, phần neo đưa Lan vào kết quả ở độ sâu 0. Vòng tiếp theo tìm Minh và Hoa ở độ sâu 1. Vòng sau tìm Nam ở độ sâu 2; tiếp theo tìm An ở độ sâu 3. Khi không còn nhân viên nào báo cáo cho các hàng mới, truy vấn dừng.

Điều kiện `depth > 0` ở truy vấn ngoài chỉ ẩn nhân viên gốc khỏi kết quả trả về. Nó không ngăn nhân viên gốc được dùng làm điểm bắt đầu để mở rộng. Đây là khác biệt giữa điều kiện lọc kết quả cuối và điều kiện kiểm soát việc mở rộng trong phần đệ quy.

## 3. Cách quá trình đệ quy mở rộng kết quả

Có thể hình dung recursive CTE theo các vòng lặp. Tên gọi và chi tiết lưu trữ nội bộ tùy engine, nhưng mô hình tư duy sau hữu ích để hiểu ngữ nghĩa:

1. Anchor tạo tập kết quả ban đầu, thường gọi là vòng 0.
2. Recursive member đọc tập hàng vừa tìm được và áp dụng quan hệ nối để sinh hàng mới.
3. Hàng mới trở thành đầu vào cho vòng tiếp theo.
4. Quá trình tiếp tục cho đến khi một vòng không tạo hàng mới hoặc đạt giới hạn.

```mermaid
flowchart TD
    A[Anchor: tạo tập gốc] --> B[Recursive member: mở rộng từ tập hiện tại]
    B --> C{Có hàng mới?}
    C -->|Có| D[Thêm hàng mới vào kết quả]
    D --> B
    C -->|Không| E[Kết thúc và trả kết quả]
```

Trong mô hình đánh giá theo tập, mỗi vòng tạo thêm những quan hệ mới. Với truy vấn có `UNION`, các hàng trùng có thể bị loại theo toàn bộ danh sách cột của CTE. Với `UNION ALL`, các bản sao được giữ lại. Lựa chọn này ảnh hưởng trực tiếp đến khả năng dừng và ý nghĩa của kết quả.

Không nên suy ra thứ tự hàng được trả về từ thứ tự các vòng lặp. SQL không bảo đảm thứ tự đầu ra nếu truy vấn ngoài cùng không có `ORDER BY`. Nếu cần hiển thị theo cấp, đường đi hoặc thứ tự duyệt, hãy tạo cột thể hiện thứ tự và sắp xếp rõ ràng.

## 4. Quan hệ bắc cầu trong đồ thị

Một ví dụ kinh điển của recursive CTE là tìm các nút có thể đi tới từ một nút bắt đầu. Giả sử bảng `edges(from_node, to_node)` lưu các cạnh có hướng.

```sql
WITH RECURSIVE reachable(start_node, current_node) AS (
    -- Cạnh đi trực tiếp từ nút bắt đầu
    SELECT from_node, to_node
    FROM edges
    WHERE from_node = :start_node

    UNION

    -- Mở rộng thêm một cạnh từ nút hiện tại
    SELECT r.start_node, e.to_node
    FROM reachable r
    JOIN edges e ON e.from_node = r.current_node
)
SELECT start_node, current_node
FROM reachable
ORDER BY current_node;
```

Anchor lấy các nút kề trực tiếp với điểm bắt đầu. Recursive member nối `current_node` với `from_node` của cạnh kế tiếp để tìm nút xa hơn. `UNION` loại các cặp `(start_node, current_node)` đã xuất hiện.

Với một đồ thị hữu hạn, tập cặp này có giới hạn. Nếu CTE chỉ lưu hai cột ổn định như trên, `UNION` giúp không lặp lại cặp đã thấy, kể cả khi đồ thị có chu trình. Đây là cách tính quan hệ reachability, không phải liệt kê từng đường đi.

### 4.1. Reachability khác với liệt kê đường đi

Hai đường khác nhau có thể dẫn từ cùng điểm đầu đến cùng điểm cuối. Truy vấn reachability chỉ cần trả lời cặp điểm đầu-cuối có kết nối hay không; hai cách đi đến cùng đích được gộp thành một quan hệ.

Nếu cần liệt kê từng đường đi, kết quả phải giữ thêm thông tin như danh sách nút hoặc cạnh đã đi qua. Khi đó hai đường đến cùng đích là hai kết quả khác nhau. Trong đồ thị có chu trình, số đường đi có thể vô hạn nếu cho phép lặp nút tùy ý. Phải xác định có cho phép đi qua một nút nhiều lần hay chỉ liệt kê đường đi đơn.

## 5. UNION và UNION ALL: khác biệt về bản sao và điểm dừng

Hai lựa chọn kết hợp trong CTE có ngữ nghĩa khác nhau:

| Đặc điểm | `UNION` | `UNION ALL` |
|---|---|---|
| Bản sao | Loại hàng trùng theo toàn bộ cột kết quả | Giữ mọi hàng được sinh |
| Chi phí | Có thể cần cấu trúc để phát hiện trùng | Thường ít chi phí loại trùng hơn |
| Chu trình | Có thể giúp dừng nếu trạng thái lặp có cùng giá trị ở tất cả cột | Có thể tiếp tục sinh lặp vô hạn nếu không có điều kiện khác |
| Phù hợp | Tập quan hệ duy nhất, bao đóng bắc cầu | Cần giữ số lần xuất hiện hoặc từng nhánh mở rộng |

Ví dụ, trong đồ thị `A -> B`, `B -> A`, nếu CTE chỉ lưu `(start_node, current_node)` và dùng `UNION`, các cặp đã thấy sẽ không được thêm lại. Nhưng nếu CTE lưu thêm `depth`, chu trình có thể tạo `(A, A, 2)`, `(A, A, 4)`, `(A, A, 6)`... Các hàng này khác nhau vì `depth` khác nhau, nên `UNION` không loại được chúng như cùng một hàng.

Vì vậy, **UNION không phải cơ chế phát hiện chu trình phổ quát**. Nó chỉ loại các hàng trùng theo toàn bộ cột được chọn. Muốn kiểm soát chu trình khi giữ `depth`, `path` hoặc dữ liệu trạng thái khác, cần có điều kiện phát hiện chu trình hoặc giới hạn mở rộng phù hợp.

## 6. Giới hạn độ sâu và điều kiện dừng

Một cách kiểm soát đơn giản là lưu độ sâu hiện tại và giới hạn số cấp được mở rộng:

```sql
WITH RECURSIVE org AS (
    SELECT employee_id, manager_id, 0 AS depth
    FROM employees
    WHERE employee_id = :root_id

    UNION ALL

    SELECT e.employee_id, e.manager_id, org.depth + 1
    FROM employees e
    JOIN org ON e.manager_id = org.employee_id
    WHERE org.depth < :max_depth
)
SELECT employee_id, manager_id, depth
FROM org
ORDER BY depth, employee_id;
```

Nếu `max_depth = 3`, truy vấn không mở rộng từ hàng đã ở độ sâu 3. Các hàng ở độ sâu 0 đến 3 có thể xuất hiện, nhưng không có cấp 4.

### 6.1. Giới hạn độ sâu có ý nghĩa nghiệp vụ

Giới hạn độ sâu phù hợp khi bài toán thực sự chỉ quan tâm một số cấp, ví dụ hiển thị tối đa năm cấp danh mục hoặc khám phá phụ thuộc trong phạm vi ba tầng. Khi đó, giới hạn là một phần của đặc tả kết quả.

### 6.2. Giới hạn độ sâu như hàng rào an toàn

Đôi khi giới hạn chỉ nhằm bảo vệ hệ thống khỏi dữ liệu lỗi hoặc chu trình ngoài dự kiến. Cần phân biệt trường hợp này với kết quả đầy đủ. Nếu truy vấn dừng vì chạm giới hạn, dữ liệu trả về có thể chỉ là một phần của quan hệ thực tế.

Ứng dụng nên biết giới hạn có bị chạm hay không, ví dụ trả kèm cờ `truncated`, hoặc kiểm tra xem còn cạnh mở rộng nào từ tầng cuối. Không nên âm thầm coi kết quả bị cắt là toàn bộ kết quả.

### 6.3. Điều kiện dừng tự nhiên

Điều kiện dừng tự nhiên xảy ra khi recursive member không còn tạo hàng mới. Điều này có thể do:

- Không còn hàng nguồn nối được với hàng hiện tại.
- Các điều kiện nghiệp vụ trong `WHERE` không còn đúng.
- Mọi trạng thái có thể sinh ra đã được khám phá và bị loại trùng bởi `UNION`.

Một truy vấn đệ quy tốt nên có lý do dừng rõ ràng dựa trên cấu trúc dữ liệu và điều kiện mở rộng, thay vì chỉ trông chờ vào giới hạn mặc định của hệ quản trị.

## 7. Phát hiện và ngăn chu trình bằng đường đi đã thăm

Với đồ thị có chu trình, có thể lưu đường đi hiện tại và không mở rộng sang nút đã xuất hiện trong đường đó. Ví dụ sau minh họa bằng mảng trong PostgreSQL:

```sql
WITH RECURSIVE walk(node, depth, path) AS (
    SELECT
        :start_node::text,
        0,
        ARRAY[:start_node::text]

    UNION ALL

    SELECT
        e.to_node,
        w.depth + 1,
        w.path || e.to_node
    FROM walk w
    JOIN edges e ON e.from_node = w.node
    WHERE NOT (e.to_node = ANY(w.path))
      AND w.depth < :max_depth
)
SELECT node, depth, path
FROM walk
ORDER BY depth, node;
```

`path` lưu các nút đã đi qua. Điều kiện `NOT e.to_node = ANY(w.path)` ngăn một đường đi quay lại nút đã có trong chính đường đó. `max_depth` bổ sung giới hạn phòng vệ.

Đây là cú pháp đặc thù PostgreSQL (`ARRAY`, `ANY`, toán tử nối mảng và ép kiểu `::text`). Với hệ quản trị khác, có thể cần dùng chuỗi có delimiter, kiểu dữ liệu mảng riêng hoặc tính năng phát hiện chu trình tích hợp. Nếu dùng chuỗi, phải mã hóa delimiter an toàn để tên nút không gây trùng giả.

### 7.1. Đường đi đơn không đồng nghĩa chỉ tìm mỗi nút một lần toàn cục

Điều kiện trên chỉ cấm lặp nút trong cùng một đường đi. Hai nhánh khác nhau vẫn có thể đến cùng một nút bằng hai đường khác nhau. Điều này đúng nếu mục tiêu là liệt kê đường đi đơn, nhưng có thể tạo nhiều hàng khi đồ thị phân nhánh.

Nếu mục tiêu chỉ là tập nút có thể tới, có thể dùng một CTE reachability chỉ giữ khóa nút và `UNION` để loại kết quả lặp. Nếu mục tiêu là mọi đường đi đơn, phải chấp nhận khả năng số đường tăng rất nhanh và có chính sách giới hạn rõ ràng.

### 7.2. Cú pháp CYCLE ở các hệ quản trị hỗ trợ

Một số hệ quản trị hỗ trợ mệnh đề `CYCLE` để theo dõi chu trình trên các cột khóa trong recursive CTE. Ví dụ theo cú pháp PostgreSQL hiện đại:

```sql
WITH RECURSIVE walk(node, depth) AS (
    SELECT :start_node::text, 0
    UNION ALL
    SELECT e.to_node, w.depth + 1
    FROM walk w
    JOIN edges e ON e.from_node = w.node
)
CYCLE node SET is_cycle USING path
SELECT node, depth, is_cycle, path
FROM walk;
```

`CYCLE` đánh dấu hàng tạo chu trình và cung cấp đường đi theo cú pháp của hệ quản trị. Cách hàng chu trình được giữ hay bị ngăn mở rộng phụ thuộc ngữ nghĩa của tính năng. Cần đọc tài liệu phiên bản đang dùng trước khi dựa vào nó trong logic nghiệp vụ.

## 8. Điều kiện trong anchor, recursive member và truy vấn ngoài

Vị trí đặt điều kiện quyết định nó ảnh hưởng đến tập bắt đầu, quá trình mở rộng hay chỉ kết quả hiển thị.

| Vị trí | Vai trò | Ví dụ |
|---|---|---|
| Anchor `WHERE` | Chọn điểm bắt đầu hoặc tập gốc | `WHERE employee_id = :root_id` |
| Recursive member `WHERE` | Quyết định một hàng có được mở rộng tiếp hay không | `WHERE child.is_active = TRUE` |
| Recursive member `JOIN` | Xác định quan hệ được phép đi tiếp | `JOIN edges e ON e.from_node = walk.node` |
| Truy vấn ngoài `WHERE` | Lọc những hàng được trả về sau quá trình đệ quy | `WHERE depth > 0` |
| Truy vấn ngoài `ORDER BY` | Sắp xếp kết quả cuối | `ORDER BY depth, node` |

Ví dụ, nếu muốn chỉ đi qua nhân viên đang hoạt động, điều kiện phải nằm trong phần đệ quy:

```sql
...
SELECT e.employee_id, e.manager_id, org.depth + 1
FROM employees e
JOIN org ON e.manager_id = org.employee_id
WHERE e.is_active = TRUE
```

Nếu chỉ đặt `WHERE is_active = TRUE` ở truy vấn ngoài, nhân viên không hoạt động có thể vẫn được dùng làm trung gian để tìm cấp bên dưới, rồi chỉ bị ẩn khỏi kết quả cuối. Hai cách có ý nghĩa khác nhau:

- **Không đi xuyên qua nút không hoạt động:** lọc ngay trong recursive member.
- **Cho phép đi xuyên qua nhưng không hiển thị nút đó:** lọc ở truy vấn ngoài.

Hãy chọn theo quy tắc nghiệp vụ. Đặt điều kiện ở sai tầng có thể làm mất các kết quả hợp lệ hoặc cho phép mở rộng qua dữ liệu không được phép.

## 9. Kiểm soát phạm vi dữ liệu và quyền truy cập

Trong hệ thống nhiều khách hàng (*multi-tenant*) hoặc nhiều miền dữ liệu, truy vấn đệ quy phải giữ phạm vi xuyên suốt mọi vòng lặp. Ví dụ, nếu bảng `edges` có `tenant_id`, cả anchor và recursive member đều cần ràng buộc cùng tenant:

```sql
WITH RECURSIVE reachable(start_node, current_node) AS (
    SELECT from_node, to_node
    FROM edges
    WHERE tenant_id = :tenant_id
      AND from_node = :start_node

    UNION

    SELECT r.start_node, e.to_node
    FROM reachable r
    JOIN edges e ON e.from_node = r.current_node
    WHERE e.tenant_id = :tenant_id
)
SELECT start_node, current_node
FROM reachable;
```

Điều kiện ở anchor giới hạn cạnh xuất phát; điều kiện ở recursive member bảo đảm các bước tiếp theo không vượt sang dữ liệu tenant khác. Nếu chỉ lọc ở truy vấn ngoài, dữ liệu ngoài phạm vi vẫn có thể được dùng làm trung gian để sinh kết quả.

Các điều kiện về quyền truy cập, trạng thái bản ghi, ngày hiệu lực, loại quan hệ hoặc miền tổ chức cũng cần được đặt ở đúng vị trí. Nếu quyền thay đổi theo từng cạnh hoặc nút, phải xác định rõ quyền được kiểm tra tại mỗi bước hay chỉ ở điểm bắt đầu/kết thúc.

## 10. Kiểm soát sự bùng nổ số lượng kết quả

Truy vấn đệ quy có thể tạo rất nhiều hàng dù mỗi vòng chỉ thêm một bước. Nếu trung bình mỗi nút có (b) nút con và mở rộng đến độ sâu (d), số hàng ở các tầng có thể tăng gần theo cấp số nhân:

\[
1 + b + b^2 + \cdots + b^d
\]

Ví dụ, nếu mỗi nút có trung bình 5 nút con và mở rộng 6 tầng, số đường mở rộng tiềm năng đã có thể rất lớn. Trong đồ thị có nhiều đường đến cùng đích, số đường đi có thể tăng nhanh hơn số nút duy nhất.

Các cách kiểm soát gồm:

- Giới hạn độ sâu theo yêu cầu nghiệp vụ hoặc ngưỡng an toàn.
- Chỉ mở rộng qua các cạnh thỏa điều kiện cần thiết.
- Chọn anchor hẹp, tránh khởi đầu từ toàn bộ bảng khi chỉ cần một nút gốc.
- Chỉ giữ các cột cần thiết trong CTE để giảm kích thước hàng trung gian.
- Loại trùng theo khóa trạng thái phù hợp nếu chỉ cần quan hệ duy nhất.
- Dùng giới hạn thời gian truy vấn, bộ nhớ hoặc tài nguyên theo chính sách của hệ quản trị.
- Theo dõi số hàng mỗi tầng, thời gian thực thi và mức sử dụng tài nguyên.

Không nên chỉ thêm `LIMIT` ở truy vấn ngoài rồi cho rằng quá trình đệ quy đã được giới hạn. Tùy kế hoạch và hệ quản trị, engine có thể cần tạo hoặc sắp xếp phần lớn kết quả trung gian trước khi áp dụng giới hạn cuối. Hãy kiểm soát ngay trong phần đệ quy và dùng cơ chế giới hạn tài nguyên của DBMS.

## 11. Giới hạn đệ quy của hệ quản trị

Ngoài điều kiện do truy vấn khai báo, nhiều hệ quản trị cung cấp giới hạn bảo vệ để ngăn đệ quy chạy quá sâu hoặc không kết thúc.

| Hệ quản trị | Cơ chế thường gặp | Lưu ý |
|---|---|---|
| SQL Server | `OPTION (MAXRECURSION n)` | Có giá trị mặc định và giới hạn cấu hình; `0` có nghĩa không giới hạn theo tùy chọn này |
| PostgreSQL | Không có `MAXRECURSION` tương đương trong cú pháp truy vấn; có thể dùng điều kiện độ sâu, `CYCLE`, `statement_timeout` | Cần thiết kế điều kiện dừng trong truy vấn |
| Oracle | Hỗ trợ recursive subquery factoring và `CYCLE`; còn có cú pháp phân cấp `CONNECT BY` | Cú pháp và hành vi phụ thuộc phiên bản |
| MySQL | Có giới hạn độ sâu đệ quy cấu hình được, thường qua `cte_max_recursion_depth` | Cần kiểm tra cấu hình máy chủ và phiên bản |

Ví dụ SQL Server:

```sql
WITH org AS (
    SELECT employee_id, manager_id, 0 AS depth
    FROM employees
    WHERE employee_id = @root_id

    UNION ALL

    SELECT e.employee_id, e.manager_id, org.depth + 1
    FROM employees e
    JOIN org ON e.manager_id = org.employee_id
)
SELECT employee_id, manager_id, depth
FROM org
OPTION (MAXRECURSION 100);
```

`MAXRECURSION` là hàng rào bảo vệ engine, không thay thế việc mô hình hóa chu trình và điều kiện dừng. Khi đạt giới hạn, truy vấn có thể báo lỗi thay vì trả một kết quả đầy đủ. Ứng dụng cần xử lý trường hợp đó rõ ràng.

## 12. Ví dụ mở rộng: định mức nguyên vật liệu

Một sản phẩm có thể gồm nhiều thành phần; mỗi thành phần lại có thể là một cụm lắp ráp gồm các thành phần khác. Bảng `bom(parent_item, component_item, quantity)` lưu số lượng thành phần cần cho một đơn vị cha.

```sql
WITH RECURSIVE components(item, quantity_per_root, depth) AS (
    -- Thành phần trực tiếp của sản phẩm gốc
    SELECT
        component_item,
        quantity,
        1
    FROM bom
    WHERE parent_item = :root_item

    UNION ALL

    -- Mở rộng thành phần con; nhân số lượng theo từng cấp
    SELECT
        b.component_item,
        c.quantity_per_root * b.quantity,
        c.depth + 1
    FROM components c
    JOIN bom b ON b.parent_item = c.item
    WHERE c.depth < :max_depth
)
SELECT item, SUM(quantity_per_root) AS required_quantity
FROM components
GROUP BY item
ORDER BY item;
```

Nếu sản phẩm gốc cần 2 cụm A và mỗi cụm A cần 3 linh kiện X, truy vấn suy ra cần 6 linh kiện X cho một sản phẩm gốc. `SUM` ở truy vấn ngoài cộng các đường cấu thành khác nhau dẫn đến cùng linh kiện.

Trong mô hình BOM, một thành phần có thể được dùng ở nhiều nhánh. Đây không nhất thiết là chu trình; đó có thể là nhiều đường hợp lệ và số lượng cần được cộng. Ngược lại, nếu A chứa B và B lại chứa A, dữ liệu có chu trình và việc nhân số lượng có thể không có ý nghĩa hữu hạn. Cần kiểm tra chu trình riêng và định nghĩa chính sách dữ liệu trước khi tính nhu cầu.

## 13. Hiệu năng và chỉ mục cho phần mở rộng

Recursive CTE thường lặp lại một phép nối giữa kết quả hiện tại và bảng nguồn. Cột dùng để nối trong recursive member là ứng viên quan trọng cho chỉ mục.

Ví dụ:

- Cây nhân viên: chỉ mục trên `employees.manager_id`.
- Đồ thị: chỉ mục trên `edges.from_node`; nếu cần truy vấn ngược, cân nhắc `edges.to_node`.
- BOM: chỉ mục trên `bom.parent_item`.
- Phụ thuộc gói: chỉ mục trên khóa gói nguồn hoặc khóa quan hệ được dùng để mở rộng.

Các điểm cần xem khi đánh giá kế hoạch:

1. Anchor có lọc được hẹp đến tập gốc cần thiết không?
2. Recursive member có dùng chỉ mục trên khóa nối không?
3. Số hàng mỗi vòng tăng như thế nào?
4. Có nhiều hàng trùng bị sinh rồi loại bỏ không?
5. CTE có mang theo cột lớn như JSON hoặc văn bản dài không cần thiết không?
6. Có sort, hash hoặc materialize tốn bộ nhớ không?
7. Có độ lệch dữ liệu khiến một nhánh sâu hoặc rộng bất thường không?

Một truy vấn đệ quy đúng trên dữ liệu nhỏ chưa chắc chạy tốt trên dữ liệu sản xuất. Hãy đo với cây sâu, đồ thị phân nhánh lớn, nhiều cạnh trùng, nút cô lập và chu trình.

## 14. Kiểm thử truy vấn đệ quy

Một bộ kiểm thử nên bao gồm:

| Trường hợp | Dữ liệu | Điều cần xác minh |
|---|---|---|
| Chỉ có điểm gốc | Không có con hoặc cạnh đi ra | Trả đúng điểm gốc hoặc tập rỗng theo hợp đồng |
| Một cấp | Một quan hệ trực tiếp | Anchor và bước mở rộng đầu tiên đúng |
| Nhiều cấp | Chuỗi dài các quan hệ | Tìm đủ các cấp trong giới hạn |
| Nhiều nhánh | Một nút có nhiều con | Không bỏ sót nhánh |
| Nhiều đường đến cùng đích | Đồ thị hội tụ | Phân biệt reachability với liệt kê đường đi |
| Chu trình | A đến B, B đến A | Dừng hoặc báo trạng thái chu trình theo thiết kế |
| Tự liên kết | A đến A | Xử lý quan hệ tự thân đúng định nghĩa |
| Dữ liệu ngoài phạm vi | Cạnh khác tenant hoặc bản ghi không hoạt động | Không mở rộng qua dữ liệu bị cấm |
| Vượt độ sâu | Cây sâu hơn ngưỡng | Trả kết quả bị cắt hoặc lỗi đúng hợp đồng |
| Dữ liệu rỗng/NULL | Không có điểm gốc hoặc khóa thiếu | Không tạo kết quả sai hoặc mở rộng ngoài dự kiến |

Với mỗi truy vấn, kiểm tra cả tính đúng của kết quả lẫn hành vi khi giới hạn bị chạm. Nếu truy vấn phục vụ phân quyền hoặc dữ liệu đa tenant, cần kiểm thử dữ liệu nằm ngoài phạm vi để xác minh không có đường mở rộng vượt quyền.

## 15. Checklist thiết kế truy vấn đệ quy

1. Tập gốc được xác định bởi anchor member như thế nào?
2. Recursive member nối kết quả hiện tại với bảng nguồn bằng khóa nào?
3. Điều kiện nào cho phép mở rộng sang hàng tiếp theo?
4. Quá trình dừng tự nhiên khi nào?
5. Có chu trình hoặc tự liên kết không; dùng `UNION`, path tracking hay `CYCLE` ra sao?
6. Cần tính quan hệ reachability, liệt kê đường đi hay tổng hợp số lượng theo đường đi?
7. Giới hạn độ sâu là yêu cầu nghiệp vụ hay hàng rào an toàn?
8. Điều kiện lọc nên đặt ở anchor, recursive member hay truy vấn ngoài?
9. Phạm vi tenant, quyền truy cập, trạng thái và ngày hiệu lực có được áp dụng ở mọi vòng không?
10. Số hàng trung gian có thể bùng nổ theo nhánh và độ sâu không?
11. Cột nối đã có chỉ mục và CTE chỉ giữ các cột cần thiết chưa?
12. Giới hạn recursion, timeout và tài nguyên của DBMS đã được cấu hình phù hợp chưa?
13. Đã kiểm thử cây sâu, đồ thị phân nhánh, chu trình, nhiều đường và trường hợp vượt giới hạn chưa?

Truy vấn đệ quy mô tả cách mở rộng một tập kết quả từ các quan hệ đã biết. Anchor xác định nơi bắt đầu; recursive member định nghĩa bước tiếp theo; các điều kiện trong phần đệ quy kiểm soát phạm vi khám phá; cơ chế chống chu trình và giới hạn tài nguyên bảo vệ truy vấn khỏi lặp vô hạn hoặc bùng nổ kết quả. Khi tách rõ điều kiện mở rộng với điều kiện lọc đầu ra, ta có thể viết truy vấn nhiều cấp vừa đúng với nghiệp vụ vừa có thể kiểm soát khi vận hành.
