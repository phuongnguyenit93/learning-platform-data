# Hợp, giao, hiệu và tính tương thích của các toán hạng

## Mục tiêu

Sau bài này, bạn có thể:

- Giải thích hợp, giao và hiệu trên các tập dữ liệu theo mô hình quan hệ.
- Xác định khi nào hai quan hệ hoặc hai kết quả truy vấn tương thích để áp dụng phép toán tập hợp.
- Phân biệt ngữ nghĩa tập hợp trong đại số quan hệ với ngữ nghĩa đa tập thường gặp trong SQL.
- Viết và đọc các phép UNION, INTERSECT, EXCEPT; nhận biết khi nào cần UNION ALL hoặc xử lý bằng anti-join.
- Hiểu cách các ngôn ngữ và API khác nhau biểu diễn phép hợp, giao, hiệu.
- Kiểm thử kết quả bằng các tính chất đại số, dữ liệu biên và quy tắc kiểu dữ liệu.

## 1. Phép toán tập hợp trong mô hình dữ liệu quan hệ

Một quan hệ trong mô hình quan hệ có thể được xem là một tập các bộ (*tuple*) cùng tuân theo một lược đồ (*schema*). Mỗi bộ chứa các giá trị cho một tập thuộc tính. Ví dụ, quan hệ SinhVien có lược đồ gồm mã sinh viên và họ tên:

```text
SinhVien(ma_sv, ho_ten)
```

Một quan hệ không chứa hai bộ trùng nhau theo đúng ngữ nghĩa tập hợp. Thứ tự các bộ cũng không phải một phần của quan hệ. Đây là nền tảng để định nghĩa các phép toán tập hợp.

Cho hai quan hệ R và S tương thích, ta có ba phép toán cơ bản:

- **Hợp** (*union*): lấy mọi bộ xuất hiện trong R hoặc S.
- **Giao** (*intersection*): lấy những bộ xuất hiện trong cả R và S.
- **Hiệu** (*difference*): lấy những bộ xuất hiện trong R nhưng không xuất hiện trong S.

Ký hiệu:

```text
R ∪ S   : hợp
R ∩ S   : giao
R − S   : hiệu
```

Các phép toán này kết hợp hai tập dữ liệu có cùng hình dạng. Chúng khác với phép **join**: hợp, giao và hiệu chọn hoặc kết hợp các hàng của những quan hệ tương thích; join ghép các hàng dựa trên quan hệ giữa chúng và thường tạo ra lược đồ có thêm thuộc tính.

### 1.1. Ví dụ trực quan

Giả sử có hai quan hệ:

**R — Sinh viên đăng ký môn Lập trình**

| ma_sv | ho_ten |
|---|---|
| SV01 | An |
| SV02 | Bình |

**S — Sinh viên đăng ký môn Cơ sở dữ liệu**

| ma_sv | ho_ten |
|---|---|
| SV02 | Bình |
| SV03 | Chi |

Ta nhận được:

**Hợp R ∪ S**

| ma_sv | ho_ten |
|---|---|
| SV01 | An |
| SV02 | Bình |
| SV03 | Chi |

SV02 chỉ xuất hiện một lần vì quan hệ được hiểu theo tập hợp.

**Giao R ∩ S**

| ma_sv | ho_ten |
|---|---|
| SV02 | Bình |

Chỉ bộ có mặt ở cả hai quan hệ được giữ lại.

**Hiệu R − S**

| ma_sv | ho_ten |
|---|---|
| SV01 | An |

Hiệu có hướng: R − S giữ bộ thuộc R mà không thuộc S. Đổi vị trí hai toán hạng sẽ cho kết quả khác.

### 1.2. Định nghĩa bằng điều kiện thành viên

Với mọi bộ t:

```text
t ∈ R ∪ S  khi và chỉ khi  t ∈ R hoặc t ∈ S
t ∈ R ∩ S  khi và chỉ khi  t ∈ R và t ∈ S
t ∈ R − S  khi và chỉ khi  t ∈ R và t ∉ S
```

Đây là mô tả theo quan hệ thành viên. Nó cho biết kết quả cần có, không quy định engine phải duyệt R trước hay S trước, dùng cấu trúc băm hay sắp xếp, hoặc lưu kết quả ở đâu.

## 2. Tính tương thích của các toán hạng

Không thể lấy hợp, giao hoặc hiệu của hai quan hệ bất kỳ. Hai toán hạng cần có cấu trúc tương thích để mỗi bộ ở quan hệ này có thể được so sánh với bộ ở quan hệ kia.

Trong đại số quan hệ cổ điển, điều kiện thường được gọi là **tương thích hợp** (*union compatibility*):

1. Hai quan hệ có cùng số thuộc tính, còn gọi là cùng bậc (*degree*).
2. Các thuộc tính ở vị trí tương ứng có miền giá trị tương thích.

Ví dụ, có thể thực hiện hợp giữa:

```text
SinhVien(ma_sv: Integer, ho_ten: String)
HocVien(ma_hv: Integer, ten_day_du: String)
```

nếu hai cột tương ứng có miền giá trị phù hợp và ý nghĩa dữ liệu có thể đặt chung trong một quan hệ kết quả. Tên cột khác nhau không tự động làm phép hợp mất hợp lệ; có thể đổi tên thuộc tính để biểu diễn rõ nghĩa.

Ngược lại, các quan hệ sau không tương thích trực tiếp:

```text
SinhVien(ma_sv, ho_ten)
DiemThi(ma_sv, mon_hoc, diem)
```

Một quan hệ có hai thuộc tính, quan hệ kia có ba. Muốn kết hợp, phải xác định rõ phép chiếu hoặc phép biến đổi nào tạo ra hai kết quả cùng cấu trúc. Không nên tự bỏ cột chỉ để câu lệnh chạy được nếu việc đó làm mất ý nghĩa nghiệp vụ.

### 2.1. Cùng số cột là điều kiện cần, chưa đủ

Xét hai kết quả:

```text
A(ma: Integer, ngay_sinh: Date)
B(ma: Integer, luong: Decimal)
```

Cả hai có hai cột, nhưng cột thứ hai biểu diễn hai khái niệm khác nhau. Ép kiểu để chúng cùng kiểu kỹ thuật không làm dữ liệu trở nên cùng ý nghĩa.

Tương thích cần được đánh giá ở hai cấp độ:

- **Tương thích cấu trúc**: số lượng, vị trí và kiểu dữ liệu của các thuộc tính có thể kết hợp.
- **Tương thích ngữ nghĩa**: các thuộc tính tương ứng biểu diễn cùng khái niệm hoặc một khái niệm tổng quát được xác định rõ.

Ví dụ, hai cột tiền tệ cùng kiểu Decimal nhưng một cột là VND và cột kia là USD vẫn không thể cộng hoặc gộp mà không có quy tắc quy đổi. Tương tự, mã định danh khách hàng ở hai hệ thống chỉ có thể kết hợp nếu quy tắc định danh và ánh xạ đã được xác định.

### 2.2. Vị trí thuộc tính và tên thuộc tính

Trong mô hình quan hệ cổ điển, lược đồ xác định thuộc tính và miền giá trị; khi trình bày phép hợp, cần căn chỉnh thuộc tính tương ứng. Trong SQL, các toán tử tập hợp ghép cột theo **vị trí trong danh sách SELECT**, không tự ghép theo tên alias.

Ví dụ:

```sql
SELECT student_id, full_name
FROM current_students

UNION

SELECT alumni_id, display_name
FROM alumni;
```

Cột thứ nhất của truy vấn thứ hai được ghép với cột thứ nhất của truy vấn đầu; cột thứ hai ghép với cột thứ hai. Các alias của truy vấn đầu thường quyết định tên cột kết quả. Vì vậy, thứ tự cột phải được viết có chủ đích.

Để tránh nhầm lẫn, hãy chọn và đặt alias nhất quán:

```sql
SELECT
    student_id AS id,
    full_name AS name
FROM current_students

UNION

SELECT
    alumni_id AS id,
    display_name AS name
FROM alumni;
```

Tên alias giúp người đọc hiểu kết quả, nhưng điều kiện ghép vẫn dựa trên vị trí và quy tắc tương thích kiểu của DBMS.

### 2.3. Kiểu dữ liệu và chuyển đổi kiểu

Các hệ quản trị cơ sở dữ liệu thường yêu cầu kiểu dữ liệu tương ứng phải giống nhau hoặc có thể quy về một kiểu chung. Quy tắc suy luận kiểu và ép kiểu ngầm phụ thuộc DBMS.

Ví dụ, một truy vấn trả về Integer và truy vấn còn lại trả về Decimal có thể được chuyển về kiểu chung. Nhưng không nên dựa vào ép kiểu ngầm khi dữ liệu có ý nghĩa hoặc độ chính xác quan trọng.

Có thể dùng CAST để làm rõ ý định:

```sql
SELECT CAST(product_id AS BIGINT) AS item_id
FROM products_a

UNION

SELECT CAST(item_id AS BIGINT) AS item_id
FROM products_b;
```

Với số thập phân, ngày giờ, chuỗi Unicode hoặc kiểu đặc thù của DBMS, cần kiểm tra quy tắc chuyển đổi, độ chính xác, múi giờ và collation. Một phép chuyển đổi có thể hợp lệ về cú pháp nhưng làm mất thông tin hoặc thay đổi cách so sánh.

### 2.4. Giá trị NULL và quy tắc so sánh

Trong SQL, NULL biểu thị giá trị chưa biết hoặc không có giá trị theo mô hình SQL. Biểu thức so sánh thông thường như NULL = NULL không cho kết quả TRUE; nó cho UNKNOWN.

Các phép toán tập hợp lại cần xác định khi nào hai hàng được xem là trùng để loại bỏ hoặc giữ lại. Trong ngữ cảnh xác định hàng trùng cho UNION, INTERSECT và EXCEPT, SQL sử dụng quy tắc tương đương kiểu “not distinct”: hai giá trị NULL ở vị trí tương ứng được xem là không phân biệt được cho mục đích so sánh hàng của phép toán tập hợp.

Điều này khác với điều kiện WHERE col = NULL. Muốn kiểm tra NULL trong điều kiện thông thường, dùng IS NULL hoặc IS NOT NULL.

## 3. Phép hợp, giao và hiệu có những tính chất nào?

Các phép toán tập hợp có các tính chất đại số hữu ích. Chúng giúp kiểm tra kết quả và biến đổi biểu thức khi điều kiện áp dụng được thỏa mãn.

### 3.1. Tính chất của hợp

- **Giao hoán**: R ∪ S = S ∪ R.
- **Kết hợp**: (R ∪ S) ∪ T = R ∪ (S ∪ T).
- **Lũy đẳng**: R ∪ R = R.
- **Phần tử trung hòa**: R ∪ ∅ = R.

Những tính chất này cho phép nhóm lại hoặc đổi thứ tự các phép hợp mà không làm thay đổi quan hệ kết quả.

### 3.2. Tính chất của giao

- **Giao hoán**: R ∩ S = S ∩ R.
- **Kết hợp**: (R ∩ S) ∩ T = R ∩ (S ∩ T).
- **Lũy đẳng**: R ∩ R = R.
- **Phần tử trung hòa**: R ∩ U = R nếu R là tập con của vũ trụ U đang xét.
- **Hấp thụ**: R ∩ (R ∪ S) = R.

Hợp và giao có quan hệ đối ngẫu. Nếu đổi vai trò của hợp và giao, nhiều đẳng thức vẫn giữ dạng tương ứng.

### 3.3. Tính chất của hiệu

Hiệu không giao hoán:

```text
R − S ≠ S − R   trong trường hợp tổng quát
```

Hiệu cũng không kết hợp theo cách có thể bỏ ngoặc tùy ý:

```text
(R − S) − T = R − (S ∪ T)
R − (S − T) có thể khác (R − S) − T
```

Một số đẳng thức hữu ích:

```text
R − ∅ = R
∅ − R = ∅
R − R = ∅
R ∩ (S − T) = (R ∩ S) − T
R − (S ∪ T) = (R − S) ∩ (R − T)
R − (S ∩ T) = (R − S) ∪ (R − T)
```

Nếu có một tập vũ trụ U, phần bù của R là U − R. Không có tập vũ trụ được xác định thì không nên dùng “phần bù” như thể mọi giá trị có thể có đều đã biết.

### 3.4. Kiểm tra bằng số lượng phần tử

Với các tập hữu hạn:

```text
|R ∪ S| = |R| + |S| − |R ∩ S|
|R − S| = |R| − |R ∩ S|
```

Đây là các công thức kiểm tra hữu ích trong mô hình tập hợp. Chúng không thể áp dụng trực tiếp cho số dòng SQL nếu truy vấn đang dùng ngữ nghĩa đa tập hoặc có phép nhân bản hàng.

## 4. Phép toán tập hợp trong SQL

SQL hỗ trợ các toán tử tập hợp phổ biến:

| Toán tử | Ý nghĩa | Loại bỏ hàng trùng? |
|---|---|---|
| UNION | Hợp hai kết quả truy vấn | Có, theo mặc định |
| UNION ALL | Nối tất cả hàng của hai kết quả | Không |
| INTERSECT | Hàng có mặt ở cả hai kết quả | Có, theo mặc định |
| EXCEPT | Hàng thuộc kết quả trái nhưng không thuộc kết quả phải | Có, theo mặc định |

Một số DBMS dùng tên MINUS thay cho EXCEPT. Khả năng hỗ trợ INTERSECT, EXCEPT, biến thể ALL và quy tắc kiểu cụ thể có thể khác nhau theo sản phẩm và phiên bản.

### 4.1. UNION và UNION ALL

Ví dụ lấy danh sách sinh viên hiện tại và cựu sinh viên:

```sql
SELECT student_id AS id, full_name AS name
FROM current_students

UNION

SELECT alumni_id AS id, display_name AS name
FROM alumni;
```

UNION trả về mỗi hàng khác biệt một lần. DBMS phải xử lý việc loại trùng; tùy kế hoạch, có thể dùng sắp xếp, băm hoặc cách khác.

Nếu nghiệp vụ muốn giữ mọi lần xuất hiện, dùng UNION ALL:

```sql
SELECT student_id AS id, full_name AS name
FROM current_students

UNION ALL

SELECT alumni_id AS id, display_name AS name
FROM alumni;
```

UNION ALL thường tránh được bước loại trùng và có thể ít tốn tài nguyên hơn. Nhưng lựa chọn phải dựa trên ý nghĩa dữ liệu: nếu một sinh viên xuất hiện trong cả hai nguồn, UNION ALL giữ cả hai hàng; UNION gộp các hàng trùng theo quy tắc so sánh của SQL.

### 4.2. INTERSECT

Để tìm các sinh viên có mặt trong cả hai danh sách:

```sql
SELECT student_id AS id
FROM current_students

INTERSECT

SELECT alumni_id AS id
FROM alumni;
```

INTERSECT theo mặc định trả về các giá trị chung và loại trùng. Nó hữu ích khi câu hỏi nghiệp vụ là “bản ghi nào có mặt trong cả hai tập kết quả?”.

Nếu cần số lần xuất hiện theo đa tập, hãy kiểm tra hỗ trợ INTERSECT ALL và xác định rõ ý nghĩa số lượng bản sao.

### 4.3. EXCEPT

Để tìm sinh viên hiện tại chưa xuất hiện trong danh sách cựu sinh viên:

```sql
SELECT student_id AS id
FROM current_students

EXCEPT

SELECT alumni_id AS id
FROM alumni;
```

EXCEPT có hướng. Kết quả lấy từ truy vấn bên trái rồi loại những giá trị có trong truy vấn bên phải. Đảo hai truy vấn sẽ trả lời một câu hỏi khác.

### 4.4. Thứ tự kết quả

Các phép toán tập hợp không tự bảo đảm thứ tự hàng. Nếu cần sắp xếp kết quả cuối, hãy dùng ORDER BY ở cấp truy vấn kết hợp:

```sql
SELECT student_id AS id
FROM current_students

UNION

SELECT alumni_id AS id
FROM alumni
ORDER BY id;
```

Cú pháp ORDER BY sau toán tử tập hợp thường áp dụng cho kết quả kết hợp. Một số DBMS có quy tắc hạn chế về tên cột hoặc biểu thức được dùng tại đây; nếu cần sắp xếp phức tạp, hãy bọc kết quả trong truy vấn ngoài.

## 5. SQL dùng đa tập: vì sao UNION khác UNION ALL?

Đại số quan hệ cổ điển xem quan hệ là tập hợp, nên một bộ chỉ xuất hiện một lần. Trong thực tế, SQL thường xử lý kết quả trung gian như **đa tập** (*bag* hoặc *multiset*), tức một hàng có thể xuất hiện nhiều lần.

Ví dụ, truy vấn nguồn có thể trả về:

| id |
|---|
| 1 |
| 1 |
| 2 |

Nếu dùng UNION với một kết quả khác:

| id |
|---|
| 2 |
| 3 |

kết quả UNION là:

| id |
|---|
| 1 |
| 2 |
| 3 |

Còn UNION ALL là:

| id |
|---|
| 1 |
| 1 |
| 2 |
| 2 |
| 3 |

Sự khác nhau quan trọng khi tính tổng, đếm, phân trang hoặc giữ số lần xuất hiện có ý nghĩa nghiệp vụ.

### 5.1. Số lượng bản sao với biến thể ALL

Giả sử một hàng t xuất hiện m lần trong A và n lần trong B. Với ngữ nghĩa đa tập tiêu chuẩn:

| Phép toán | Số lần t xuất hiện |
|---|---:|
| UNION ALL | m + n |
| INTERSECT ALL | min(m, n) |
| EXCEPT ALL | max(m − n, 0) |

Các toán tử không có ALL thường loại trùng và chỉ giữ tối đa một bản sao của hàng kết quả.

Hỗ trợ cú pháp ALL cho INTERSECT và EXCEPT không đồng nhất giữa các DBMS. Hãy xác nhận với hệ quản trị đang sử dụng trước khi dựa vào hành vi này.

### 5.2. Vì sao DISTINCT có thể tốn chi phí?

Để loại trùng, engine cần nhận diện các hàng tương đương. Nó có thể:

- Sắp xếp theo các cột kết quả rồi loại các hàng kề nhau.
- Xây dựng cấu trúc băm để nhận biết hàng đã gặp.
- Dùng chiến lược khác phù hợp với dữ liệu và kế hoạch.

Các bước này tiêu thụ CPU và bộ nhớ; có thể phát sinh I/O nếu dữ liệu lớn. UNION ALL không cần loại trùng, nhưng vẫn phải đọc và kết hợp các đầu vào.

Không nên mặc định UNION nhanh hơn UNION ALL hoặc ngược lại trong mọi tình huống. Điều quan trọng trước tiên là chọn đúng ngữ nghĩa; sau đó đo hiệu năng trên dữ liệu thực tế.

## 6. Khi nào dùng phép hiệu, NOT EXISTS hoặc anti-join?

Trong SQL, cùng một câu hỏi “có ở A nhưng không có ở B” có thể được biểu diễn bằng EXCEPT, NOT EXISTS hoặc anti-join. Chúng có thể tương đương trong một số điều kiện, nhưng cách xử lý NULL, hàng trùng và số cột có thể khác.

### 6.1. Dùng EXCEPT khi so sánh cả hàng kết quả

```sql
SELECT customer_id
FROM customers_active

EXCEPT

SELECT customer_id
FROM customers_blocked;
```

Cách này rõ ràng khi hai kết quả có cấu trúc tương thích và muốn thực hiện phép hiệu trên toàn bộ hàng được chọn.

### 6.2. Dùng NOT EXISTS khi kiểm tra quan hệ tồn tại

```sql
SELECT c.customer_id
FROM customers_active AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM customers_blocked AS b
    WHERE b.customer_id = c.customer_id
);
```

NOT EXISTS diễn đạt rằng không có hàng nào trong B thỏa điều kiện liên kết với hàng hiện tại của A. Đây là cách thường dùng cho anti-join theo khóa nghiệp vụ.

Nếu A có hàng trùng, NOT EXISTS có thể giữ các bản sao đó. EXCEPT mặc định loại trùng. Nếu cần cùng ngữ nghĩa, phải cân nhắc DISTINCT hoặc EXCEPT ALL tùy mục tiêu.

### 6.3. Cẩn thận với NOT IN và NULL

Ví dụ:

```sql
SELECT c.customer_id
FROM customers_active AS c
WHERE c.customer_id NOT IN (
    SELECT b.customer_id
    FROM customers_blocked AS b
);
```

Nếu tập con trả về chứa NULL, điều kiện NOT IN có thể trở thành UNKNOWN đối với các giá trị không khớp, khiến hàng bị loại ngoài dự kiến.

Khi khóa có thể chứa NULL hoặc dữ liệu nguồn không được ràng buộc NOT NULL, NOT EXISTS thường dễ kiểm soát hơn. Tuy nhiên, vẫn phải xác định rõ cách so sánh NULL có phù hợp với yêu cầu nghiệp vụ hay không.

## 7. Phép hợp, giao và hiệu khác gì với JOIN?

Hai nhóm phép toán thường bị nhầm vì đều nhận nhiều quan hệ làm đầu vào.

| Tiêu chí | UNION / INTERSECT / EXCEPT | JOIN |
|---|---|---|
| Mục đích | Chọn hoặc kết hợp các hàng tương thích | Ghép hàng giữa các quan hệ theo điều kiện |
| Điều kiện đầu vào | Cùng số cột và kiểu tương thích theo vị trí | Có điều kiện ghép hoặc quy tắc kết hợp |
| Hình dạng kết quả | Cùng hình dạng cột với các toán hạng | Thường có cột từ cả hai phía |
| Ví dụ | Danh sách ID của hai nguồn | Khách hàng ghép với đơn hàng |

Ví dụ, nếu muốn danh sách tất cả mã khách hàng từ hai hệ thống, dùng UNION. Nếu muốn hiển thị tên khách hàng cùng đơn hàng của họ, dùng JOIN.

Có thể dùng JOIN để mô phỏng giao hoặc hiệu theo khóa, nhưng phải xử lý trùng lặp và NULL đúng cách. Hãy chọn phép toán theo câu hỏi dữ liệu đang cần trả lời.

## 8. Biểu diễn trong Java và các API tập hợp

Trong Java, các kiểu Set như HashSet hoặc TreeSet biểu diễn tập phần tử và hỗ trợ các thao tác tương ứng:

```java
Set<Integer> a = Set.of(1, 2, 3);
Set<Integer> b = Set.of(2, 3, 4);

Set<Integer> union = new HashSet<>(a);
union.addAll(b);

Set<Integer> intersection = new HashSet<>(a);
intersection.retainAll(b);

Set<Integer> difference = new HashSet<>(a);
difference.removeAll(b);
```

Kết quả:

```text
union        = {1, 2, 3, 4}
intersection = {2, 3}
difference   = {1}
```

Các phương thức thay đổi tập nhận được kết quả, vì vậy ví dụ tạo bản sao trước khi gọi để giữ nguyên A và B. Nếu dùng trực tiếp a.retainAll(b), tập a sẽ bị thay đổi.

### 8.1. Dùng Stream để tạo tập kết quả

Có thể nối hai nguồn rồi loại trùng:

```java
Set<String> allEmails = Stream.concat(
        currentUsers.stream(),
        invitedUsers.stream())
    .map(User::email)
    .collect(Collectors.toSet());
```

Đây là cách diễn đạt pipeline, nhưng kết quả cuối được thu vào Set. Việc loại trùng dựa vào quy tắc bằng nhau của phần tử sau khi ánh xạ, ở đây là String email.

Với đối tượng tự định nghĩa, Set dựa vào equals và hashCode (đối với HashSet). Nếu hai đối tượng đại diện cùng một khách hàng nhưng không có quy tắc equals/hashCode theo mã khách hàng, tập có thể giữ cả hai đối tượng. Cần chọn khóa so sánh phù hợp với ý nghĩa nghiệp vụ.

### 8.2. Giao và hiệu trong Java

Có thể lọc theo membership:

```java
Set<String> common = a.stream()
    .filter(b::contains)
    .collect(Collectors.toSet());

Set<String> onlyInA = a.stream()
    .filter(value -> !b.contains(value))
    .collect(Collectors.toSet());
```

Với HashSet, kiểm tra contains trung bình thường nhanh. Nếu b là danh sách lớn, mỗi lần contains có thể tốn thời gian tuyến tính; chuyển b thành Set trước có thể cải thiện hiệu năng.

Lưu ý:

- Set không bảo đảm thứ tự duyệt như một danh sách. Nếu thứ tự là yêu cầu, chọn cấu trúc phù hợp như LinkedHashSet hoặc sắp xếp kết quả.
- TreeSet sử dụng quy tắc so sánh để xác định phần tử duy nhất; comparator không nhất quán với equals có thể tạo ra hành vi bất ngờ.
- Stream distinct dựa vào equals, còn việc thu kết quả vào Set còn phụ thuộc loại Set được chọn.
- Các ví dụ trên có ngữ nghĩa tập hợp. Nếu cần giữ số lần xuất hiện, phải dùng Collection/List hoặc mô hình đếm tần suất thay vì Set.

## 9. Quan hệ logic và ràng buộc

Trong lập trình logic, một quan hệ có thể được biểu diễn bằng các sự kiện hoặc vị từ. Nếu R(x) biểu diễn thành viên của R và S(x) biểu diễn thành viên của S, các phép toán tập hợp tương ứng với điều kiện logic:

```text
R ∪ S : R(x) OR S(x)
R ∩ S : R(x) AND S(x)
R − S : R(x) AND NOT S(x)
```

Đây là ánh xạ trực quan giữa đại số tập hợp và logic vị từ. Tuy nhiên, cách thực thi NOT phụ thuộc mô hình suy luận.

Trong hệ logic theo giả định thế giới đóng (*closed-world assumption*), một sự kiện không chứng minh được thường được xem là không đúng trong miền dữ liệu đang xét. Trong mô hình thế giới mở, không biết một sự kiện không đồng nghĩa với việc nó sai. Do đó, phép hiệu dựa trên phủ định cần xác định rõ miền và giả định suy luận.

Trong Datalog hoặc hệ luật có phủ định, có thể cần điều kiện như stratified negation để tránh các vòng phủ định không được xác định. Một truy vấn dạng “R nhưng không S” chỉ có ý nghĩa ổn định khi quy tắc đánh giá phủ định được xác định.

Với constraint solver, điều kiện thành viên có thể được biểu diễn bằng biến Boolean hoặc ràng buộc. Ví dụ, chọn các phần tử thuộc R nhưng không thuộc S tương ứng với điều kiện phần tử được chọn nếu nó thuộc R và không thuộc S. Solver xử lý các điều kiện này theo mô hình và miền biến, không nhất thiết xây dựng các tập vật lý riêng.

## 10. Tính tương thích trong DSL và cấu hình

Một DSL hoặc API có thể cung cấp các phép union, intersect và except cho truy vấn hoặc tập dữ liệu. Để dùng an toàn, cần hiểu API định nghĩa tính tương thích ra sao:

- Có yêu cầu cùng số cột không?
- Cột được ghép theo vị trí hay theo tên?
- Kiểu dữ liệu được suy luận, ép kiểu hay kiểm tra tĩnh?
- Hai cột có cần cùng ý nghĩa nghiệp vụ không?
- Kết quả có loại trùng hay giữ số lần xuất hiện?
- NULL và giá trị thiếu được so sánh thế nào?
- Thứ tự kết quả có được bảo đảm không?

Một số API typed có thể phát hiện lỗi cấu trúc ngay lúc biên dịch. API động hoặc query builder có thể chỉ phát hiện lỗi khi dựng truy vấn hoặc gửi truy vấn tới engine.

Đối với cấu hình desired-state, hợp và giao cũng có thể xuất hiện khi kết hợp danh sách tài nguyên, quyền hoặc selector. Nhưng cần xác định quy tắc hợp nhất: hợp danh sách có loại trùng không, khóa nào định danh một tài nguyên, hai cấu hình xung đột được giải quyết ra sao? Không nên đồng nhất thao tác nối hai mảng cấu hình với phép hợp tập hợp nếu chưa có quy tắc nhận diện phần tử trùng.

## 11. Kiểm thử các phép toán tập hợp

Kiểm thử nên bao gồm cả tính đúng đắn, cấu trúc toán hạng và ngữ nghĩa số lần xuất hiện.

### 11.1. Các trường hợp dữ liệu cơ bản

Dùng dữ liệu có phần tử chung, phần tử riêng, tập rỗng và tập giống nhau:

| Trường hợp | Kỳ vọng |
|---|---|
| R và S rời nhau | R ∩ S = ∅ |
| R và S giống nhau | R ∪ S = R; R ∩ S = R; R − S = ∅ |
| S rỗng | R ∪ S = R; R ∩ S = ∅; R − S = R |
| R rỗng | R ∪ S = S; R ∩ S = ∅; R − S = ∅ |
| R là tập con của S | R ∩ S = R; R − S = ∅ |

### 11.2. Kiểm thử tính tương thích

Hãy kiểm tra các trường hợp:

- Số cột khác nhau.
- Kiểu dữ liệu không tương thích.
- Kiểu có thể ép về kiểu chung nhưng có nguy cơ mất độ chính xác.
- Cột cùng kiểu nhưng khác ý nghĩa hoặc đơn vị.
- Thứ tự cột bị đảo.
- Tên cột khác nhau nhưng vị trí và miền giá trị tương thích.
- Chuỗi có collation hoặc quy tắc chuẩn hóa khác nhau.

Mục tiêu là phát hiện lỗi cấu trúc lẫn lỗi ngữ nghĩa. Một truy vấn chạy thành công vẫn có thể kết hợp sai hai loại dữ liệu.

### 11.3. Kiểm thử trùng lặp và NULL

Với SQL, cần tạo dữ liệu có hàng trùng, giá trị NULL và hàng gần giống nhau để kiểm tra:

- UNION có loại đúng hàng trùng không?
- UNION ALL có giữ đủ số bản sao không?
- INTERSECT và EXCEPT có hành vi đúng với hàng chứa NULL không?
- NOT IN có bị ảnh hưởng bởi NULL trong truy vấn con không?
- NOT EXISTS có giữ các hàng trùng của phía trái theo đúng yêu cầu không?

### 11.4. Kiểm tra bằng các đẳng thức

Có thể kiểm tra các tính chất sau trên dữ liệu mẫu:

```text
R ∪ S = S ∪ R
R ∩ S = S ∩ R
R ∪ R = R
R ∩ R = R
R − R = ∅
R − S = R ∩ (U − S)   nếu đã xác định vũ trụ U
```

Nếu hai biểu thức tương đương về toán học nhưng kết quả chương trình khác nhau, hãy kiểm tra kiểu dữ liệu, NULL, duplicate semantics, thứ tự hoặc tác dụng phụ của các hàm dùng trong biểu thức.

## 12. Những hiểu lầm thường gặp

**“Hai truy vấn có cùng số cột thì luôn UNION được.”** Chưa đủ. Kiểu dữ liệu tương ứng cần tương thích, và các cột phải có ý nghĩa phù hợp.

**“SQL UNION giữ tất cả các hàng.”** Không đúng. UNION mặc định loại hàng trùng. Muốn giữ mọi bản sao, dùng UNION ALL.

**“INTERSECT và EXCEPT chỉ là cách viết khác của JOIN.”** Không đúng. Chúng có ngữ nghĩa tập hợp và hình dạng kết quả khác JOIN.

**“Đổi thứ tự toán hạng không ảnh hưởng kết quả.”** Chỉ đúng với hợp và giao trong mô hình tập hợp. Hiệu có hướng, nên R − S thường khác S − R.

**“Tên alias quyết định cột nào ghép với nhau trong SQL.”** Không đúng. Các toán tử tập hợp ghép cột theo vị trí; alias chủ yếu đặt tên cho kết quả.

**“NULL luôn khác NULL trong mọi phép so sánh.”** So sánh thông thường với NULL cho UNKNOWN, nhưng phép toán tập hợp có quy tắc xác định hàng trùng riêng. Không được áp dụng máy móc quy tắc của WHERE cho UNION hoặc INTERSECT.

**“Set trong Java tự hiểu hai object có cùng mã nghiệp vụ là một.”** Không đúng. Việc nhận diện phần tử trùng dựa vào equals/hashCode hoặc comparator tùy cấu trúc tập. Phải thiết kế quy tắc bằng nhau phù hợp.

**“Nối hai danh sách cấu hình tương đương với phép hợp.”** Không nhất thiết. Nối danh sách thường giữ bản sao; phép hợp tập hợp loại trùng theo quy tắc thành viên.

## 13. Quy trình chọn và áp dụng phép toán

Khi kết hợp hai nguồn dữ liệu, hãy thực hiện theo trình tự:

1. **Xác định câu hỏi nghiệp vụ**: cần mọi phần tử, phần tử chung hay phần tử chỉ có ở nguồn bên trái?
2. **Chuẩn hóa cấu trúc**: chọn cột, thứ tự, kiểu dữ liệu và tên biểu diễn thống nhất.
3. **Kiểm tra ý nghĩa**: các thuộc tính tương ứng có cùng khái niệm, đơn vị và quy tắc định danh không?
4. **Chọn ngữ nghĩa trùng lặp**: dùng tập hợp hay đa tập; có cần giữ số lần xuất hiện không?
5. **Xác định quy tắc NULL và so sánh**: giá trị thiếu, collation, chuẩn hóa chuỗi và khóa nullable được xử lý thế nào?
6. **Chọn phép toán/API**: UNION, INTERSECT, EXCEPT, NOT EXISTS, Set hoặc pipeline phù hợp.
7. **Kiểm thử tính chất và dữ liệu biên**: tập rỗng, tập giống nhau, dữ liệu trùng, NULL và sai kiểu.
8. **Đánh giá chi phí**: loại trùng, băm, sắp xếp và truyền dữ liệu có ảnh hưởng đáng kể không?

## Kết luận

Hợp, giao và hiệu là các phép toán cơ bản để kết hợp hoặc so sánh những tập dữ liệu có cấu trúc tương thích. Điều kiện tương thích không chỉ liên quan đến số lượng và kiểu cột mà còn đến thứ tự thuộc tính, ý nghĩa nghiệp vụ và quy tắc so sánh.

Đại số quan hệ cổ điển dùng ngữ nghĩa tập hợp; SQL thường có ngữ nghĩa đa tập nên UNION khác UNION ALL và các biến thể ALL có quy tắc số lượng riêng. Java Set, Stream, hệ logic, DSL và cấu hình cũng có cách biểu diễn khác nhau, đặc biệt ở quy tắc bằng nhau, thứ tự và tác dụng phụ.

Trước khi áp dụng một phép toán, hãy chuẩn hóa lược đồ, xác nhận ý nghĩa của từng cột, quyết định cách xử lý trùng lặp và NULL, rồi kiểm thử bằng các tính chất đại số cùng dữ liệu biên. Làm rõ các điều kiện này giúp phép kết hợp dữ liệu giữ đúng ý nghĩa khi được engine thực thi và tối ưu.
